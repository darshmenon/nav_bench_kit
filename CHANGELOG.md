# Changelog

## 0.1.1
- `compare --csv` also writes `<out>.csv` and `<out>_arms.json` (mean and standard deviation across seeds per arm); rows carry time to 90% and 99% true coverage. Unit-tested.
- `compare` prints `n/a` instead of `None` when a summary has no `coverage_true_pct`, and says why. `python3 -m nav_bench_kit` now works. Tests for the table and for `guard` running its command after the load drops. Found by the rosnav project trying the tool on 8 trials.

## 0.1.0
- `compare`: table (true vs map-box coverage, free area, frontier clusters left) and map montage for a directory of trials; skips `_invalid*` trials and flags failed ones.
- `guard`: wait for the 1-minute load average to drop below a limit, then run a command (exit 75 on timeout).
