# Changelog

## Unreleased
- `compare` has a new column, coverage AUC over distance: area under the true-coverage-versus-distance curve divided by the path length (also `auc_dist_pct` in the CSV and per-arm JSON). It needs a cumulative `path_length_m` on each `coverage_timeline` entry and reads `n/a` without it.
- `fill-truth RESULTS MAPS --truth truth.yaml`: writes the missing `coverage_true_pct` into summary.json by scoring each saved map with nav_explore_eval (`--align/--rotate`, `--dry-run`, `--force`). Unit-tested; the end-to-end test needs nav_explore_eval importable.
- `compare --layout TEMPLATE` (for example `{trial}.json` or `{arm}/seed{seed}/metrics.json`) and `--field KEY=dotted.path` read other result layouts. Unit-tested.
- `frontier_clusters` uses connected-component labelling (scipy if installed, numpy fallback): 1500x1500 map in 0.15 s versus 5.4 s before, same counts as the old code on random maps.

## 0.1.1
- `compare --csv` also writes `<out>.csv` and `<out>_arms.json` (mean and standard deviation across seeds per arm); rows carry time to 90% and 99% true coverage. Unit-tested.
- `compare` prints `n/a` instead of `None` when a summary has no `coverage_true_pct`, and says why. `python3 -m nav_bench_kit` now works. Tests for the table and for `guard` running its command after the load drops. Found by the rosnav project trying the tool on 8 trials.

## 0.1.0
- `compare`: table (true vs map-box coverage, free area, frontier clusters left) and map montage for a directory of trials; skips `_invalid*` trials and flags failed ones.
- `guard`: wait for the 1-minute load average to drop below a limit, then run a command (exit 75 on timeout).
