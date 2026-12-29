"""Chronological group splits and proper scores never use test labels for fitting."""
from __future__ import annotations
from collections import defaultdict
import math
import random
from .contracts import ContractError,instant


def rolling_split(records:list[dict],train_end:str,validation_end:str,test_end:str,held_out_clubs:set[str]|None=None)->dict[str,list[dict]]:
    bounds=list(map(instant,[train_end,validation_end,test_end]))
    if bounds!=sorted(bounds) or len(set(bounds))!=3:raise ContractError("split boundaries must increase")
    result={"train":[],"validation":[],"test":[],"excluded":[]}
    held_out_clubs=held_out_clubs or set()
    for record in records:
        feature=instant(record["feature_known_at"]);label=instant(record["label_known_at"])
        if label<feature:raise ContractError("label predates forecast")
        window=instant(record["window_end"])
        if window<=bounds[0] and label<=bounds[0] and record["club"] not in held_out_clubs:
            result["train"].append(record)
        elif bounds[0]<window<=bounds[1] and label<=bounds[1] and record["club"] not in held_out_clubs:
            result["validation"].append(record)
        elif bounds[1]<window<=bounds[2] and label<=bounds[2]:
            result["test"].append(record)
        else:result["excluded"].append(record)
    return result


def brier(probabilities:list[float],targets:list[float])->float:
    if not probabilities or len(probabilities)!=len(targets):raise ContractError("empty or mismatched evaluation")
    if any(not math.isfinite(p) or not 0<=p<=1 for p in probabilities):raise ContractError("invalid probability")
    if any(not math.isfinite(y) or not 0<=y<=1 for y in targets):raise ContractError("invalid target: expected a finite value in [0, 1]")
    return sum((p-y)**2 for p,y in zip(probabilities,targets))/len(targets)


def log_loss(probabilities:list[float],targets:list[float])->float:
    brier(probabilities,targets)
    return -sum(y*math.log(max(p,1e-12))+(1-y)*math.log(max(1-p,1e-12)) for p,y in zip(probabilities,targets))/len(targets)


def calibration(probabilities:list[float],targets:list[float],bins:int=5)->list[dict]:
    brier(probabilities,targets)
    result=[]
    for i in range(bins):
        ids=[j for j,p in enumerate(probabilities) if min(bins-1,int(p*bins))==i]
        result.append(dict(lower=i/bins,upper=(i+1)/bins,n=len(ids),prediction=sum(probabilities[j] for j in ids)/len(ids) if ids else None,frequency=sum(targets[j] for j in ids)/len(ids) if ids else None))
    return result


def threshold_transition_audit(original:list[float], revised:list[float],
                               labels:list[int], threshold:float=.5)->dict:
    """Account for changed decisions on frozen paired binary observations.

    This is an exact descriptive identity, not a proposed decision rule,
    a model comparison significance test, or a fitted threshold.
    """
    brier(original, labels)
    brier(revised, labels)
    if any(y not in (0, 1) for y in labels) or not math.isfinite(threshold) or not 0<=threshold<=1:
        raise ContractError("expected binary labels and finite threshold")
    up = [0, 0]
    down = [0, 0]
    old_correct = new_correct = old_selected = new_selected = 0
    for a, b, y in zip(original, revised, labels, strict=True):
        label = int(y)
        old, new = a >= threshold, b >= threshold
        old_correct += old == y
        new_correct += new == y
        old_selected += old
        new_selected += new
        if not old and new:
            up[label] += 1
        elif old and not new:
            down[label] += 1
    return dict(rows=len(labels), threshold=threshold,
                upward=dict(negative=up[0],positive=up[1]),
                downward=dict(negative=down[0],positive=down[1]),
                unchanged=len(labels)-sum(up)-sum(down),
                original_selected=old_selected,revised_selected=new_selected,
                original_correct=old_correct,revised_correct=new_correct,
                net_correct_change=up[1]+down[0]-up[0]-down[1],
                scope="fixed paired binary decisions, descriptive only")


def _exact_cluster_distribution(sums:list[float],counts:list[int])->dict|None:
    """Compress ordered draws by occupancy; retain exact multinomial mass."""
    k = len(sums)
    if k > 8:
        return None
    distribution = []
    def visit(i, remaining, multiplicity, occupancy):
        if i == k-1:
            picks = occupancy + [remaining]
            value = math.fsum(sums[j] for j, n in enumerate(picks) for _ in range(n))
            denominator = sum(n*counts[j] for j, n in enumerate(picks))
            distribution.append((value/denominator, multiplicity))
            return
        for n in range(remaining+1):
            visit(i+1, remaining-n, multiplicity*math.comb(remaining,n), occupancy+[n])
    visit(0,k,1,[])
    total = k**k
    if sum(mass for _, mass in distribution) != total:
        raise AssertionError("multinomial bootstrap mass mismatch")
    distribution.sort()
    ranks = (total//40, min(total-1,39*total//40))
    quantiles = []
    cumulative = 0
    for value, mass in distribution:
        cumulative += mass
        while len(quantiles) < 2 and ranks[len(quantiles)] < cumulative:
            quantiles.append(value)
        if len(quantiles) == 2:
            break
    return dict(resamples=total, lower=quantiles[0], upper=quantiles[1],
                occupancy_patterns=len(distribution))


def cluster_bootstrap(differences:list[float],groups:list[str],seed:int=29,repetitions:int=200)->dict:
    if len(differences)!=len(groups) or not differences:raise ContractError("invalid bootstrap units")
    grouped=defaultdict(list)
    for d,g in zip(differences,groups):
        if not math.isfinite(d):raise ContractError("nonfinite comparison")
        grouped[g].append(d)
    units=sorted(grouped)
    if len(units)<2:raise ContractError("bootstrap needs at least two independent groups")
    rng=random.Random(seed);estimates=[]
    for _ in range(repetitions):
        samples=[rng.choice(units) for _ in units]
        values=[d for unit in samples for d in grouped[unit]]
        estimates.append(sum(values)/len(values))
    estimates.sort()
    # Complementary estimands: resampling whole groups is not the same as
    # weighting each retained group equally. Exclusion sensitivity is a
    # deterministic diagnostic, not an independent confidence interval.
    counts = [len(grouped[u]) for u in units]
    sums = [math.fsum(grouped[u]) for u in units]
    total_n = sum(counts)
    pooled = math.fsum(sums)/total_n
    prefix = [0.0]
    for value in sums:
        prefix.append(math.fsum((prefix[-1], value)))
    suffix = [0.0]*(len(units)+1)
    for i in range(len(units)-1,-1,-1):
        suffix[i] = math.fsum((sums[i], suffix[i+1]))
    omit = {u: math.fsum((prefix[i],suffix[i+1]))/(total_n-counts[i])
            for i,u in enumerate(units)}
    exact = _exact_cluster_distribution(sums, counts)
    leverage = dict(equal_group_mean=math.fsum(v/n for v,n in zip(sums,counts))/len(units),
                    largest_row_share=max(counts)/total_n,
                    largest_group_omission_probability=(1-1/len(units))**len(units),
                    leave_one_out=omit,
                    sign_reversal_without_group=any((pooled<0<v) or (v<0<pooled) for v in omit.values()),
                    exact_bootstrap=exact)
    return dict(mean=sum(differences)/len(differences),lower=estimates[int(.025*repetitions)],upper=estimates[min(repetitions-1,int(.975*repetitions))],groups=len(units),repetitions=repetitions,seed=seed,cluster_leverage=leverage)


def ridge_plus_minus(designs:list[list[float]],outcomes:list[float],penalty:float=10)->list[float]:
    """Solve the augmented ridge system with streaming Givens QR.

    Start with sqrt(penalty)*I and zero RHS, then rotate each observation
    into the triangular factor. The objective is still ||Xb-y||²+penalty||b||²,
    but without forming XᵀX (which squares the condition number).
    Memory is O(n²); work is O(rows*n²), as for the original Gram formation.
    """
    if not designs or len(designs)!=len(outcomes) or not math.isfinite(penalty) or penalty<=0:
        raise ContractError("invalid ridge design")
    n=len(designs[0])
    if not 0<n<=100 or any(len(row)!=n for row in designs):
        raise ContractError("bounded consistent plus-minus design required")
    if any(not math.isfinite(v) for row in designs for v in row) or any(not math.isfinite(y) for y in outcomes):
        raise ContractError("nonfinite ridge design")
    regularizer=math.sqrt(penalty)
    r=[[regularizer if i==j else 0.0 for j in range(n)] for i in range(n)]
    rhs=[0.0]*n
    for design,outcome in zip(designs,outcomes):
        row=list(design)
        y=outcome
        for j in range(n):
            norm=math.hypot(r[j][j],row[j])
            if not math.isfinite(norm) or norm==0:
                raise ContractError("unrepresentable regularized design")
            c,s=r[j][j]/norm,row[j]/norm
            r[j][j]=norm
            for k in range(j+1,n):
                old=r[j][k]
                r[j][k]=c*old+s*row[k]
                row[k]=-s*old+c*row[k]
            old_rhs=rhs[j]
            rhs[j]=c*old_rhs+s*y
            y=-s*old_rhs+c*y
    result=[0.0]*n
    for j in range(n-1,-1,-1):
        result[j]=(rhs[j]-math.fsum(r[j][k]*result[k] for k in range(j+1,n)))/r[j][j]
    if any(not math.isfinite(v) for v in result):
        raise ContractError("unrepresentable regularized solution")
    return result


def ridge_plus_minus_report(designs:list[list[float]],outcomes:list[float],penalty:float=10)->dict:
    """Fit as usual and expose exact signed lineup aliases, not causal player effects.

    If k columns are identical up to sign, their signed combined effect is
    identifiable along that direction, but the individual coefficients are not.
    Their minimum squared penalty is penalty/k times that combined effect squared.
    General linear dependencies are outside this exact alias diagnostic.
    """
    coefficients = ridge_plus_minus(designs, outcomes, penalty)
    columns = list(zip(*designs))
    unobserved = [i for i, col in enumerate(columns) if all(v == 0 for v in col)]
    consumed = set(unobserved)
    groups = []
    for i, column in enumerate(columns):
        if i in consumed:
            continue
        indices, signs = [i], [1]
        consumed.add(i)
        opposite = tuple(-v for v in column)
        for j in range(i+1, len(columns)):
            if j in consumed:
                continue
            if columns[j] == column:
                sign = 1
            elif columns[j] == opposite:
                sign = -1
            else:
                continue
            indices.append(j)
            signs.append(sign)
            consumed.add(j)
        if len(indices) > 1:
            groups.append(dict(columns=indices, signs=signs,
                               combined_effect=math.fsum(coefficients[j]*s for j,s in zip(indices,signs)),
                               effective_penalty=penalty/len(indices)))
    return dict(scope='exact-signed-column-aliases-only', coefficients=coefficients,
                unobserved_columns=unobserved, alias_groups=groups)
