# nav_bench_kit

Small helpers for repeatable ROS 2 navigation and exploration benchmarks on a **shared machine**. Read-only, no ROS runtime needed.

```bash
# wait until the machine is quiet (load < 8), then run the trials
nav_bench_kit guard --max-load 8 -- ./benchmark_explore_trials.sh

# table + map montage for <results>/<arm>_s<seed>/summary.json and <maps>/<arm>_s<seed>.pgm
nav_bench_kit compare results/ maps/ --out compare
```

`compare` reports, per trial: true coverage (`coverage_true_pct` in the report, free area over the world's explorable area), the old map-box coverage, free area in m², and how many frontier clusters a saved map still has (0 = nothing left to explore). Trials named `*_invalid*` (reruns of a run where the robot never moved) are skipped.

**Why two coverage numbers:** the map-box percentage divides by the current map's bounding box, which grows as the robot explores, so it is not comparable across runs. Use the true coverage whenever you know the explorable area (for example from [nav_explore_eval](https://github.com/darshmenon/nav_explore_eval) `truth-from-world`).

## Limits
- Frontier counting runs on saved `.pgm` maps (Nav2 trinary: 205 = unknown) in plain Python; it is slow on very large maps.
- Written for the layout above; other layouts need a small adapter.

See [QUALITY_DECLARATION.md](QUALITY_DECLARATION.md) (Quality Level 5).
