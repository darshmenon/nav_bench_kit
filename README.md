# nav_bench_kit

Small helpers for repeatable ROS 2 navigation and exploration benchmarks on a **shared machine**. Read-only, no ROS runtime needed.

## Install

```bash
pip install nav-bench-kit
```

`fill-truth` also needs [nav_explore_eval](https://github.com/darshmenon/nav_explore_eval) (`pip install nav_explore_eval`).

```bash
# wait until the machine is quiet (load < 8), then run the trials
nav_bench_kit guard --max-load 8 -- ./benchmark_explore_trials.sh

# table + map montage for <results>/<arm>_s<seed>/summary.json and <maps>/<arm>_s<seed>.pgm
nav_bench_kit compare results/ maps/ --out compare
nav_bench_kit fill-truth results/ maps/ --truth truth.yaml   # add missing coverage_true_pct (needs nav_explore_eval)
```

`compare` reports, per trial: true coverage (`coverage_true_pct` in the report, free area over the world's explorable area), the old map-box coverage, free area in m², and how many frontier clusters a saved map still has (0 = nothing left to explore). It also reports the coverage AUC over distance: the area under the true-coverage-versus-distance curve divided by the path length, so higher means more coverage earlier along the path. This needs a cumulative `path_length_m` on every `coverage_timeline` entry; a summary with only a final path length reads `n/a`. Trials named `*_invalid*` (reruns of a run where the robot never moved) are skipped.

**Why two coverage numbers:** the map-box percentage divides by the current map's bounding box, which grows as the robot explores, so it is not comparable across runs. Use the true coverage whenever you know the explorable area (for example from [nav_explore_eval](https://github.com/darshmenon/nav_explore_eval) `truth-from-world`).

## Tested on

- 2026-12-18: `compare` on two sets of saved Gazebo maze trials from the [rosnav](https://github.com/darshmenon/rosnav) project, `local/bench/full_maze` (8 trials) and `full2_maze` (builtin explorer, 2 trials), with their saved maps. It printed the table and the montage. The older `full_maze` summaries have no `coverage_true_pct`, so its true-coverage column read `n/a`, as designed.
- Not run: `guard` on a real benchmark (unit-tested only), and any layout other than the one above.

## Limits
- Frontier counting runs on saved `.pgm` maps (Nav2 trinary: 205 = unknown); it is fast with scipy installed and uses a slower numpy fallback without it.
- The default layout is the one above; `compare --layout` and `--field` cover other file layouts and JSON key paths, but not a different map naming (maps must be `<trial>.pgm`).
- `fill-truth` needs nav_explore_eval and a truth map; maps saved in another frame need `--align --rotate` with a wide `--max-shift`/`--max-yaw`.

See [QUALITY_DECLARATION.md](QUALITY_DECLARATION.md) (Quality Level 5).

## Works well with

| Repo | How |
|---|---|
| [nav_explore_eval](https://github.com/darshmenon/nav_explore_eval) | scoring |
| [run_hygiene](https://github.com/darshmenon/run_hygiene) | pass rules |
| [rosnav](https://github.com/darshmenon/rosnav) | what gets benchmarked |

More robotics tools and stacks: [github.com/darshmenon](https://github.com/darshmenon?tab=repositories). If this helps you, a star on the repos you use is appreciated.
