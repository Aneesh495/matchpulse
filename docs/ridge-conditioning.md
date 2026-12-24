# Numerical conditioning of the plus-minus estimator

The ridge objective is unchanged: minimize squared prediction residuals plus
a positive penalty on the coefficient norm. Forming the normal equations
squares the condition number and can erase a small contrast between nearly
parallel columns. A streaming Givens QR factorization instead starts with
the square root of the penalty on the diagonal and folds in each observation.
It needs quadratic storage and quadratic work per row, with no dense
observation-by-observation matrix or numerical runtime dependency.

A controlled two-column design [a+z, a-z] with balanced z and response z has
the analytical coefficients [k,-k], where k = sum(z²)/(2 sum(z²)+lambda).
The independent regression checks these coefficients and predictions across
common offsets up to 10^10, and exactly collinear player indicator columns
with small positive penalties. The synthetic offsets are numerical stress
tests, not a claim about the scale or performance of the actual football model.

## Exact lineup alias diagnostics

Two identical (or opposite) activity columns cannot identify their individual
player coefficients from the observed design. Ridge makes the optimization
unique but does not create independent evidence. For k signed-copy columns
representing one combined effect b, minimizing the squared coefficients under
that combined-effect constraint gives b²/k. Hence the effective directional
penalty is lambda/k. With x=(-2,-1,1,2), y=x and lambda=10, the independent
scalar solution is 0.5, 0.667, 0.8 and 0.889 for 1, 2, 4 and 8 copies, despite
unchanged rank one. `ridge_plus_minus_report` exposes combined signed effects,
exact groups and unobserved columns without changing the solver or claiming
causal attribution. This does not diagnose every possible linear dependency.
