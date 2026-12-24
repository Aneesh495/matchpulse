# Experiment protocol v1

Frozen before the first diagnostic campaign on 2026-11-11. Data identity: `authored-generator-v1`, seeds 11, 29 and 47. All observations in this profile are synthetic. No result establishes football rating reliability or transfer forecast quality.

The diagnostic endpoint is finite analytic gradients, changed random-initialized parameters, reproducible held-out inference, resumable optimizer state, and baseline comparisons with retained misses. Temporal targets are sampled from a declared synthetic causal process. Fee targets use a separate synthetic move hazard and log1p consideration generator. Interval-censored labels omit exact latent amounts from the training loss. Feature masks are part of the input. Test groups use separate generator seeds and are never used to select epochs.

Budget: 180 training sequences, 60 validation sequences and 80 test sequences per seed, 8 temporal steps, 6 fixed epochs. Fee training uses 300 records, 100 validation records and 120 test records per seed, 8 fixed epochs. One CPU process, no GPU, no downloads, 200 MB peak target, 120 second stop. Artifacts capped at 10 MB per seed. Checkpoint after each completed model. Save parameters, optimizer, sampler RNG, configuration, feature definition and generated input bytes. Resume incomplete campaigns only from a saved checkpoint; never overwrite completed run directories.

Rating reference: training-only marginal outcome probability, plus a context opportunity reference reported separately. Transfer reference: training-only marginal move probability and conditional mean log1p fee. Primary diagnostic scores: Bernoulli log loss and Brier for scoring and move probability, observed conditional Gaussian NLL for fees. Bootstrap complete sequence/player groups with 200 resamples and seed 29. No superiority gate is asserted on synthetic data. Learning failure is nonfinite output, unchanged parameters, zero gradient or a loss that fails to decrease on the training objective.

Full protocol remains blocked pending rights and acquisition. Required independent units are complete matches and linked players across transfer windows. Minimum inputs: 1,000 distinct complete actual matches and 2,000 distinct linked transactions. Full splits must be frozen by actual window, label-publication delay, repeated-player cluster, and held-out club/league before training. A practical superiority margin must be preregistered against frozen context/persistence and budget-matched learned references after dataset piloting, before viewing test outcomes. No diagnostic threshold can replace that decision.

Engineering profile: 16 interleaved synthetic fixtures, all 37 event envelopes including retractions, one duplicate each, durable restart, 20x event-clock replay, concurrent clients and SSE reconnect. Measure normalization-to-commit processing separately from upstream freshness. p95 processing budget: 250 ms per normalized delivery. Acquisition freshness has no configured SLO because no licensed live feed is acquired. Full and diagnostic status are distinct.

Engineering addendum: epoch checkpoints and exact resume were added without changing generators, targets, split identities, seeds, model shapes, epoch counts or scoring. Fault-injected and uninterrupted artifacts must match byte-for-byte. Timing instrumentation now records queue, journal/read, reduction and durable commit separately. The same 16 callers, 592 deliveries and 250 ms gate remain in place; earlier misses remain retained. New context and comparison paths use authored source assertions and cannot satisfy real-data acquisition gates.

### Score-grid refinement diagnostic

At verification time the held-out first rating target is reported on nested
5, 10, 20 and 40-bin grids. The absolute signed residual mass is monotone
under refinement by the triangle inequality. On a synthetic control with
100 forecasts at 0.21 (50 positives) and 100 at 0.29 (no positives), five
and ten bins report zero ECE; twenty bins report 0.29. A calibrated control
at the same two scores remains zero. Occupied counts and minimum support
accompany each estimate because finer grids can be noisier. This is a
descriptive diagnostic, not a claim of population calibration.
