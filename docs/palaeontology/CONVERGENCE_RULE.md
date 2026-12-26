# Optimiser acceptance and retry rule

Fixed on 24 December 2026, before any fit was run under it. It applies to every penalised-likelihood fit in phases 3 to 7 and in the figures. It concerns the optimiser only. A converged fit can still be poorly identified, and posterior sampling has its own checks.

1. **Starts.** Nelder-Mead runs from the default point and from seeded, jittered copies of it (`n_starts`; at most 4000 iterations each; tolerances 1e-4 on log parameters and 1e-6 on the objective).
2. **Valid point.** Parameters and objective are finite, the objective is below the 1e9 error plateau, and every log parameter is within five penalty standard deviations of zero. Anything else is invalid.
3. **Converged.** The lowest valid objective over all starts belongs to a run that the optimiser itself reports as finished (`success` true). A converged run with a worse objective never replaces a better unfinished one.
4. **Retry.** If the lowest valid point is unfinished, or no start is valid, up to three further runs are made. Each starts from the lowest valid point, or from a new seeded jitter if there is none. The first one that satisfies 2 and 3 is accepted and labelled `retry_recovered`.
5. **Otherwise** the fit is `nonconverged` (a valid point exists) or `invalid` (none does). Its estimates are not used. In phase 4 it counts as a failure in the denominator of its condition. In the other phases the script stops, because each of those fits is reported individually.

Samples with fewer than three animals are `underfilled`, and exceptions are `error`; both count as failures.

Recorded for each fit: status, optimiser code and message, starts, starts that finished, starts within 0.01 of the best objective, retries, optimiser seed, data seed, requested n, realised n, and objective.
