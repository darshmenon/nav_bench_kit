"""Fill `coverage_true_pct` in summary.json files by scoring each saved map with nav_explore_eval.

Older trial sets saved maps but never scored them against the world truth. This adds the missing field, and
only that field, so `compare` can print true coverage for them. Needs nav_explore_eval (pip install nav_explore_eval).
"""
import json
import os
import tempfile

from . import compare


def _score_fn(truth_yaml, align=False, rotate=False, max_shift=3.0, max_yaw=15.0, tol=0.10):
    from nav_explore_eval.mapio import load_yaml_map
    from nav_explore_eval.runreport import Scorer
    return load_yaml_map, Scorer(load_yaml_map(truth_yaml), do_align=align or rotate, rotate=rotate,
                                 max_shift=max_shift, max_yaw=max_yaw, tol=tol)


def _map_yaml(pgm, res, origin, workdir):
    """Path of a map YAML for `pgm`: its sibling .yaml when present, else a temporary one (Nav2 trinary defaults)."""
    sib = os.path.splitext(pgm)[0] + '.yaml'
    if os.path.isfile(sib):
        return sib
    path = os.path.join(workdir, os.path.basename(pgm) + '.yaml')
    with open(path, 'w') as f:
        f.write(f'image: {os.path.abspath(pgm)}\nresolution: {res}\norigin: [{origin[0]}, {origin[1]}, 0.0]\n'
                'negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.196\n')
    return path


def fill(results_dir, maps_dir, truth_yaml, res=0.05, origin=(0.0, 0.0), layout=compare.DEFAULT_LAYOUT,
         force=False, dry_run=False, scorer=None, loader=None, **score_opts):
    """Returns [(trial, status, value)] where status is filled, kept, no-map, failed-trial or error.
    `scorer(grid) -> dict with coverage_pct` and `loader(yaml) -> grid` can be injected (tests)."""
    if scorer is None:
        loader, scorer = _score_fn(truth_yaml, **score_opts)
    out = []
    with tempfile.TemporaryDirectory() as tmp:
        for trial, f in compare.discover(results_dir, layout):
            s = json.load(open(f))
            if s.get('failed'):
                out.append((trial, 'failed-trial', None))
                continue
            if s.get('coverage_true_pct') is not None and not force:
                out.append((trial, 'kept', s['coverage_true_pct']))
                continue
            pgm = os.path.join(maps_dir, trial + '.pgm')
            if not os.path.isfile(pgm):
                out.append((trial, 'no-map', None))
                continue
            try:
                pct = round(float(scorer(loader(_map_yaml(pgm, res, origin, tmp)))['coverage_pct']), 2)
            except (ValueError, OSError, KeyError) as e:
                out.append((trial, 'error', str(e)))
                continue
            if not dry_run:
                s['coverage_true_pct'] = pct
                tmp_f = f + '.tmp'
                with open(tmp_f, 'w') as fh:
                    json.dump(s, fh, indent=2)
                os.replace(tmp_f, f)
            out.append((trial, 'filled', pct))
    return out
