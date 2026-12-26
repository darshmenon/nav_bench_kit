"""Table + map montage for a directory of benchmark trials.

Layout expected: <results>/<arm>_s<seed>/summary.json (benchmark.py report) and <maps>/<arm>_s<seed>.pgm.
"""
import json
import os
import re

from .pgm import frontier_clusters, map_stats, read_pgm

COLUMNS = ['trial', 'true coverage %', 'map-box coverage %', 'free m2', 'frontier clusters left',
           'coverage AUC over distance %']


def time_to(timeline, pct, key='coverage_true_pct'):
    for e in timeline:
        v = e.get(key)
        if v is not None and v >= pct:
            return round(e['t'])
    return None


def auc_over_distance(timeline, key='coverage_true_pct', dist_key='path_length_m'):
    """Area under the coverage-vs-distance curve (trapezoid) divided by the path length it spans, so the result is the
    mean coverage % per metre driven along the run. Each timeline entry needs `key` and the cumulative distance
    `dist_key`; entries missing either are skipped. None with under two usable entries, no motion, or a distance that
    goes backwards."""
    pts = [(e[dist_key], e[key]) for e in timeline if e.get(dist_key) is not None and e.get(key) is not None]
    if len(pts) < 2 or any(b[0] < a[0] for a, b in zip(pts, pts[1:])):
        return None
    span = pts[-1][0] - pts[0][0]
    if span <= 0:
        return None
    area = sum((b[0] - a[0]) * (a[1] + b[1]) / 2 for a, b in zip(pts, pts[1:]))
    return round(area / span, 2)


DEFAULT_LAYOUT = '{trial}/summary.json'


def discover(results_dir, layout=DEFAULT_LAYOUT):
    """[(trial, summary_path)] for a results tree. `layout` is a path template relative to `results_dir` with
    `{trial}` (default `{trial}/summary.json`), or `{arm}` and `{seed}` (trial becomes `<arm>_s<seed>`), for example
    `{trial}.json` (flat files) or `{arm}/seed{seed}/metrics.json`. Trials with `_invalid` in the name are skipped."""
    parts = re.split(r'(\{trial\}|\{arm\}|\{seed\})', layout)
    if not any(p in ('{trial}', '{arm}') for p in parts):
        raise ValueError('layout must contain {trial} or {arm}')
    if '{trial}' in parts and ('{arm}' in parts or '{seed}' in parts):
        raise ValueError('use {trial}, or {arm} with {seed}, not both')
    pat = ''.join({'{trial}': r'(?P<trial>[^/]+)', '{arm}': r'(?P<arm>[^/]+?)', '{seed}': r'(?P<seed>\d+)'}.get(p, re.escape(p))
                  for p in parts)
    rx = re.compile('^' + pat + '$')
    found = []
    for root, _dirs, files in os.walk(results_dir):
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), results_dir).replace(os.sep, '/')
            m = rx.match(rel)
            if not m:
                continue
            g = m.groupdict()
            trial = g['trial'] if 'trial' in g else f"{g['arm']}_s{g['seed']}"
            if '_invalid' in trial:
                continue
            found.append((trial, os.path.join(results_dir, rel)))
    return sorted(found)


def dig(obj, path):
    """Value at a dotted path such as `metrics.coverage`, or None when any step is missing."""
    for k in path.split('.'):
        if not isinstance(obj, dict) or k not in obj:
            return None
        obj = obj[k]
    return obj


def remap(summary, fields):
    """Copy values found at dotted paths into the keys compare reads. `fields` is {key: dotted.path}."""
    out = dict(summary)
    for key, path in (fields or {}).items():
        v = dig(summary, path)
        if v is not None:
            out[key] = v
    return out


def collect(results_dir, maps_dir, res=0.05, layout=DEFAULT_LAYOUT, fields=None):
    rows = []
    for d, f in discover(results_dir, layout):
        s = remap(json.load(open(f)), fields)
        if s.get('failed'):
            rows.append({'trial': d, 'failed': s.get('reason', 'failed')})
            continue
        pgm = os.path.join(maps_dir, d + '.pgm')
        row = {'trial': d, 'true_pct': s.get('coverage_true_pct'), 'box_pct': s.get('final_coverage_pct'),
               'free_m2': None, 'clusters': None, 'pgm': pgm if os.path.exists(pgm) else None,
               't50': time_to(s.get('coverage_timeline', []), 50.0),
               't90': time_to(s.get('coverage_timeline', []), 90.0),
               't99': time_to(s.get('coverage_timeline', []), 99.0),
               'auc_dist_pct': auc_over_distance(s.get('coverage_timeline', []))}
        if row['pgm']:
            row['free_m2'] = map_stats(pgm, res)['free_area_m2']
            row['clusters'] = frontier_clusters(pgm)
        rows.append(row)
    return rows


def to_markdown(rows):
    lines = ['| ' + ' | '.join(COLUMNS) + ' |', '|' + '---|' * len(COLUMNS)]
    for r in rows:
        if r.get('failed'):
            lines.append(f"| {r['trial']} | FAILED: {r['failed']} |" + ' |' * (len(COLUMNS) - 2))
        else:
            cells = [('n/a' if v is None else v) for v in (r['true_pct'], r['box_pct'], r['free_m2'], r['clusters'],
                                                           r.get('auc_dist_pct'))]
            lines.append(f"| {r['trial']} | " + ' | '.join(str(c) for c in cells) + ' |')
    if rows and all(r.get('true_pct') is None for r in rows if not r.get('failed')):
        lines.append('\n`true coverage %` is n/a: the summary.json files have no `coverage_true_pct` '
                     '(see nav_explore_eval `truth-from-world`).')
    return '\n'.join(lines) + '\n'


def montage(rows, out_png, cols=4):
    from PIL import Image, ImageDraw
    tiles = []
    for r in rows:
        if r.get('pgm'):
            im = Image.fromarray(read_pgm(r['pgm'])).convert('L')
            ImageDraw.Draw(im).text((6, 6), r['trial'], fill=0)
            tiles.append(im)
    if not tiles:
        return False
    w, h = max(t.width for t in tiles), max(t.height for t in tiles)
    rows_n = (len(tiles) + cols - 1) // cols
    sheet = Image.new('L', (cols * w, rows_n * h), 128)
    for k, t in enumerate(tiles):
        sheet.paste(t, ((k % cols) * w, (k // cols) * h))
    sheet.save(out_png)
    return True


def seed_of(tag):
    m = re.search(r'_s(\d+)$', tag)
    return int(m.group(1)) if m else 0


def arm_of(tag):
    return re.sub(r'_s\d+$', '', tag)


def by_arm(rows):
    """Mean and standard deviation across seeds per arm, for the numeric columns. Failed trials are skipped."""
    import statistics
    arms = {}
    for r in rows:
        if r.get('failed'):
            continue
        arms.setdefault(arm_of(r['trial']), []).append(r)
    out = []
    for arm, rs in sorted(arms.items()):
        row = {'arm': arm, 'n': len(rs)}
        for key in ('true_pct', 'box_pct', 'free_m2', 'clusters', 't90', 't99', 'auc_dist_pct'):
            vals = [r[key] for r in rs if r.get(key) is not None]
            row[key + '_mean'] = round(statistics.mean(vals), 2) if vals else None
            row[key + '_std'] = round(statistics.stdev(vals), 2) if len(vals) > 1 else None
        out.append(row)
    return out


def to_csv(rows):
    import csv
    import io
    keys = ['trial', 'true_pct', 'box_pct', 'free_m2', 'clusters', 't50', 't90', 't99', 'auc_dist_pct', 'failed']
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=keys, extrasaction='ignore', lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()
