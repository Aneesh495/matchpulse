"""Recompute held-out model outputs and scores without importing training or model code."""
from __future__ import annotations
from bisect import bisect_left, bisect_right
import hashlib
import json
import math
from pathlib import Path


def require(condition,message):
    if not condition:raise ValueError(message)


def logistic(x):
    return (1/(1+math.exp(-x))) if x>=0 else math.exp(x)/(1+math.exp(x))


def recurrent(model,sequence):
    n,h=model['inputs'],model['hidden'];p=model['parameters']
    r=n*h;b=r+h*h;v=b+h;c=v+2*h;state=[0.]*h
    for x in sequence:
        updated=[]
        for j in range(h):
            total=p[b+j]
            total+=sum(w*value for w,value in zip(p[j*n:(j+1)*n],x))
            total+=sum(p[r+j*h+k]*state[k] for k in range(h))
            updated.append(math.tanh(total))
        state=updated
    return [logistic(p[c+k]+sum(p[v+k*h+j]*state[j] for j in range(h))) for k in range(2)]


def dense(model,x):
    n,h,o=model['inputs'],model['hidden'],model['outputs'];p=model['parameters']
    b=n*h;v=b+h;c=v+h*o
    hidden=[math.tanh(p[b+j]+sum(p[j*n+i]*x[i] for i in range(n))) for j in range(h)]
    return [p[c+k]+sum(p[v+k*h+j]*hidden[j] for j in range(h)) for k in range(o)]


def likelihood(mu,log_sigma,lower,upper):
    sigma=math.exp(max(-5,min(5,log_sigma)))
    if lower==upper:
        return math.log(sigma)+.5*((lower-mu)/sigma)**2+.5*math.log(2*math.pi)
    lo=(lower-mu)/sigma if lower is not None else -math.inf
    hi=(upper-mu)/sigma if upper is not None else math.inf
    if lo>0:prob=.5*math.erfc(lo/math.sqrt(2))-.5*math.erfc(hi/math.sqrt(2))
    else:prob=.5*math.erfc(-hi/math.sqrt(2))-.5*math.erfc(-lo/math.sqrt(2))
    return -math.log(max(1e-14,prob))


def role_calibration_audit(rows):
    """Independent fixed-bin calibration of the held-out first rating target.

    Role-level bins retain exact counts; the cancellation gap is descriptive,
    not evidence of significance, especially with only ten examples per role.
    """
    require(bool(rows), "empty role calibration rows")
    by_role = {}
    pooled = [[] for _ in range(5)]
    for p, y, role in rows:
        require(math.isfinite(p) and 0 <= p <= 1 and y in (0, 1)
                and type(role) is int and 0 <= role < 8, "invalid role calibration row")
        bucket = min(4, int(p*5))
        by_role.setdefault(str(role), [[] for _ in range(5)])[bucket].append((p, y))
        pooled[bucket].append((p, y))
    def report(groups):
        return [dict(lower=i/5, upper=(i+1)/5, n=len(values),
                     prediction=math.fsum(p for p,y in values)/len(values) if values else None,
                     frequency=math.fsum(y for p,y in values)/len(values) if values else None)
                for i, values in enumerate(groups)]
    def mass(groups):
        return math.fsum(abs(math.fsum(y-p for p,y in values)) for values in groups)
    pooled_ece = mass(pooled)/len(rows)
    role_ece = math.fsum(mass(groups) for groups in by_role.values())/len(rows)
    return dict(pooled_ece=pooled_ece, role_weighted_ece=role_ece,
                gap=max(0., role_ece-pooled_ece),
                roles={name: report(groups) for name, groups in sorted(by_role.items())})


def calibration_refinement_audit(rows):
    """Observe the absolute residual mass as a fixed score grid is refined.

    Construct all coarser buckets from the finest grid so they are nested.
    The triangle inequality guarantees nondecreasing empirical ECE, but
    smaller occupied supports make fine estimates noisier, not truer.
    """
    require(bool(rows), "empty calibration rows")
    finest = [[] for _ in range(40)]
    for p, y, _role in rows:
        require(math.isfinite(p) and 0 <= p <= 1 and y in (0, 1),
                "invalid calibration row")
        finest[min(39, int(p * 40))].append(y - p)
    # Aggregate the same underlying signed residuals, not rounded means.
    masses = [math.fsum(values) for values in finest]
    counts = [len(values) for values in finest]
    result = []
    for bins in (5, 10, 20, 40):
        step = 40 // bins
        support = [sum(counts[i:i+step]) for i in range(0, 40, step)]
        ece = math.fsum(abs(math.fsum(masses[i:i+step]))
                        for i in range(0, 40, step)) / len(rows)
        occupied = [n for n in support if n]
        result.append(dict(bins=bins, observations=len(rows),
                           occupied_bins=len(occupied),
                           minimum_occupied_support=min(occupied), ece=ece))
    return result


def rank_discrimination_audit(rows):
    """Threshold AP and half-credit AUC, invariant to order within score ties.

    Compare exact scores with two deliberate decimal quantizations to expose
    dependence on precision. The quantized values are diagnostics, not model
    predictions or calibrated probabilities for downstream decisions.
    """
    require(bool(rows), "empty ranking rows")
    for p, y, _role in rows:
        require(math.isfinite(p) and 0 <= p <= 1 and y in (0, 1), "invalid ranking row")
    positives = sum(int(y) for _, y, _ in rows)
    negatives = len(rows) - positives
    reports = []
    for decimals in (None, 2, 1):
        groups = {}
        for p, y, _ in rows:
            score = p if decimals is None else round(p, decimals)
            group = groups.setdefault(score, [0, 0])
            group[int(y)] += 1
        seen, hits, doubled_wins, ties = 0, 0, 0, 0
        ap_terms = []
        for score in sorted(groups, reverse=True):
            n, p = groups[score]
            below_negatives = negatives - (seen - hits) - n
            doubled_wins += p * (2 * below_negatives + n)
            ties += p * n
            seen += n + p
            hits += p
            if positives:
                ap_terms.append(p / positives * hits / seen)
        reports.append(dict(decimals=decimals, distinct_scores=len(groups),
                            observations=len(rows), positives=positives,
                            positive_negative_ties=ties,
                            threshold_ap=math.fsum(ap_terms) if positives else None,
                            roc_auc=doubled_wins / (2 * positives * negatives)
                            if positives and negatives else None))
    return reports


def role_rank_decomposition(rows):
    """Exact pooled rank AUC split into within-role and cross-role pairs.

    A role-specific score shift can change cross-role comparisons without
    changing discrimination within any role. Unsupported pairs are null.
    This describes the saved synthetic scores, not a role performance claim.
    """
    require(bool(rows), "empty role ranking rows")
    groups = {}
    for p, y, role in rows:
        require(math.isfinite(p) and 0 <= p <= 1 and y in (0, 1)
                and type(role) is int and 0 <= role < 8, "invalid role ranking row")
        groups.setdefault(role, [[], []])[int(y)].append(p)
    for negative, _positive in groups.values():
        negative.sort()
    matrix = []
    within_pairs = cross_pairs = within_wins = cross_wins = 0
    for role, (_, positives) in sorted(groups.items()):
        for other, (negatives, _) in sorted(groups.items()):
            pairs = len(positives) * len(negatives)
            wins = sum(bisect_left(negatives, p) + bisect_right(negatives, p)
                       for p in positives)
            matrix.append(dict(positive_role=role, negative_role=other,
                               pairs=pairs, doubled_wins=wins,
                               auc=wins / (2 * pairs) if pairs else None))
            if role == other:
                within_pairs += pairs
                within_wins += wins
            else:
                cross_pairs += pairs
                cross_wins += wins
    total = within_pairs + cross_pairs
    return dict(pooled_auc=(within_wins + cross_wins) / (2 * total) if total else None,
                within_role_auc=within_wins / (2 * within_pairs) if within_pairs else None,
                cross_role_auc=cross_wins / (2 * cross_pairs) if cross_pairs else None,
                within_pairs=within_pairs, cross_pairs=cross_pairs, role_pairs=matrix)


def role_holdout_sensitivity(rows):
    """Delete each role's incident rank pairs once, without refitting.

    This is a descriptive stress test of a fixed score corpus, not an
    independence assumption or uncertainty interval. Missing class support
    after deletion yields null rather than a chance-level score.
    """
    report = role_rank_decomposition(rows)
    matrix = report["role_pairs"]
    roles = sorted({cell["positive_role"] for cell in matrix})
    pooled = report["pooled_auc"]
    results = []
    for role in roles:
        retained = [cell for cell in matrix
                    if role not in (cell["positive_role"], cell["negative_role"])]
        pairs = sum(cell["pairs"] for cell in retained)
        wins = sum(cell["doubled_wins"] for cell in retained)
        auc = wins / (2 * pairs) if pairs else None
        delta = auc - pooled if auc is not None and pooled is not None else None
        results.append(dict(role=role, remaining_pairs=pairs, auc=auc, delta=delta,
                            crosses_half=((auc < .5 < pooled or pooled < .5 < auc)
                                          if delta is not None else None)))
    return dict(pooled_auc=pooled, without_role=results,
                max_absolute_change=max((abs(row["delta"]) for row in results
                                         if row["delta"] is not None), default=None))


def threshold_prevalence_audit(rows):
    """Reweight observed threshold rates, holding class-conditional rates fixed.

    Precision and selected share depend on the event prior even when true-
    and false-positive rates are unchanged. Hypothetical priors are stress
    controls, not estimated transfer or rating odds.
    """
    require(bool(rows), "empty threshold audit rows")
    positives = negatives = tp = fp = 0
    for p, y, _role in rows:
        require(math.isfinite(p) and 0 <= p <= 1 and y in (0, 1),
                "invalid threshold audit row")
        if y == 1:
            positives += 1
            tp += p >= .5
        else:
            negatives += 1
            fp += p >= .5
    tpr = tp / positives if positives else None
    fpr = fp / negatives if negatives else None
    scenarios = []
    for prior in (.1, .5, .9):
        if tpr is None or fpr is None:
            selection = precision = None
        else:
            selection = prior*tpr + (1-prior)*fpr
            precision = prior*tpr / selection if selection > 0 else None
        scenarios.append(dict(prevalence=prior, selection_rate=selection, precision=precision))
    return dict(threshold=.5, positives=positives, negatives=negatives,
                true_positive_rate=tpr, false_positive_rate=fpr, scenarios=scenarios)


def verify_training(path:Path)->dict:
    config=json.loads((path/'CONFIG.json').read_text());require(config['mode']=='synthetic','training data mode changed')
    summary=[]
    for seed in config['seeds']:
        raw=(path/f'inputs-{seed}.json').read_bytes();inputs=json.loads(raw)
        frozen=json.dumps(inputs,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
        sets=[{r['id'] for r in inputs[k]} for k in ['rating_train','rating_validation','rating_test','fee_train','fee_validation','fee_test']]
        for i,left in enumerate(sets):
            for right in sets[i+1:]:require(left.isdisjoint(right),'training split identity overlap')
        rating=json.loads((path/f'rating-{seed}.json').read_text());fee=json.loads((path/f'fee-{seed}.json').read_text())
        for saved in [rating,fee]:
            require(saved['input_hash']==hashlib.sha256(frozen).hexdigest(),'training input identity changed')
            require(saved['model']['parameters']!=saved['training_initial'],'parameters unchanged')
            require(saved['model']['optimizer']['step']>0,'optimizer made no steps')
            require(all(math.isfinite(x) for x in saved['model']['parameters']),'nonfinite saved parameters')
            require(saved['report']['gradient_max']>0,'no gradient observed')
            require(saved['report']['training_loss'][-1]<saved['report']['training_loss'][0],'training did not improve')
        predictions=rating['predictions'];require(len(predictions)==80,'held-out rating workload incomplete')
        squared=[];losses=[];role_rows=[]
        for row,prediction in zip(inputs['rating_test'],predictions):
            require(row['id']==prediction['id'] and row['role']==prediction['role']
                    and row['targets']==prediction['targets'], 'rating held-out identity, role or target mismatch')
            actual=recurrent(rating['model'],row['sequence'])
            require(max(abs(a-b) for a,b in zip(actual,prediction['probabilities']))<1e-10,'saved temporal inference mismatch')
            p,y=actual[0],row['targets'][0];squared.append((p-y)**2);losses.append(-y*math.log(max(p,1e-12))-(1-y)*math.log(max(1-p,1e-12)))
            role_rows.append((p,y,row['role']))
        role_audit=role_calibration_audit(role_rows)
        require(set(role_audit['roles'])==set(rating['report']['by_role']), 'rating role report identity mismatch')
        for role, bins in role_audit['roles'].items():
            reported=rating['report']['by_role'][role]['calibration']
            require(len(reported)==len(bins), 'rating role calibration bin count mismatch')
            for expected, actual_bin in zip(bins, reported):
                for key in ('lower','upper','n','prediction','frequency'):
                    a,b=expected[key],actual_bin[key]
                    require((a is None and b is None) or (a is not None and b is not None
                            and abs(a-b)<1e-10), 'rating role calibration summary mismatch')
        require(abs(sum(squared)/len(squared)-rating['report']['test']['brier'])<1e-10,'rating Brier summary mismatch')
        require(abs(sum(losses)/len(losses)-rating['report']['test']['log_loss'])<1e-10,'rating log-loss summary mismatch')
        conditionals=[];hazards=[]
        require(len(fee['predictions'])==120,'held-out transaction workload incomplete')
        for row,prediction in zip(inputs['fee_test'],fee['predictions']):
            require(row['id']==prediction['id'],'fee test identity mismatch')
            output=dense(fee['model'],row['features']);prob=logistic(output[0])
            require(abs(prob-prediction['probability'])<1e-10 and abs(output[1]-prediction['mu'])<1e-10,'saved fee inference mismatch')
            hazards.append((prob-row['move'])**2)
            if row['move']:
                nll=likelihood(output[1],output[2],row['lower'],row['upper']);conditionals.append(nll)
                require(abs(nll-prediction['conditional_nll'])<1e-10,'censoring likelihood mismatch')
            else:require(prediction['conditional_nll'] is None,'non-move received fee label')
        require(abs(sum(hazards)/len(hazards)-fee['report']['move']['brier'])<1e-10,'hazard summary mismatch')
        require(abs(sum(conditionals)/len(conditionals)-fee['report']['conditional_nll'])<1e-10,'conditional NLL summary mismatch')
        summary.append(dict(seed=seed,rating_brier=sum(squared)/len(squared),fee_nll=sum(conditionals)/len(conditionals),
                            role_calibration=role_audit,
                            score_grid_calibration=calibration_refinement_audit(role_rows),
                            rank_discrimination=rank_discrimination_audit(role_rows),
                            role_rank_decomposition=role_rank_decomposition(role_rows),
                            role_holdout_sensitivity=role_holdout_sensitivity(role_rows),
                            threshold_prior_sensitivity=threshold_prevalence_audit(role_rows)))
    return dict(status='passed',profile='synthetic-diagnostic',seeds=summary,full_acceptance='blocked')


if __name__=='__main__':
    import sys
    try:print(json.dumps(verify_training(Path(sys.argv[1])),sort_keys=True))
    except (ValueError,KeyError,OSError) as exc:print(str(exc),file=sys.stderr);sys.exit(1)
