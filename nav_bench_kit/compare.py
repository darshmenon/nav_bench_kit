"""Table + map montage for a directory of benchmark trials.

Layout expected: <results>/<arm>_s<seed>/summary.json (benchmark.py report) and <maps>/<arm>_s<seed>.pgm.
"""
import json
import os
import re

from .pgm import frontier_clusters, map_stats, read_pgm

COLUMNS = ['trial', 'true coverage %', 'map-box coverage %', 'free m2', 'frontier clusters left']


def time_to(timeline, pct, key='coverage_true_pct'):
    for e in timeline:
        v = e.get(key)
        if v is not None and v >= pct:
            return round(e['t'])
    return None


def collect(results_dir, maps_dir, res=0.05):
    rows = []
    for d in sorted(os.listdir(results_dir)):
        f = os.path.join(results_dir, d, 'summary.json')
        if '_invalid' in d or not os.path.isfile(f):
            continue
        s = json.load(open(f))
        if s.get('failed'):
            rows.append({'trial': d, 'failed': s.get('reason', 'failed')})
            continue
        pgm = os.path.join(maps_dir, d + '.pgm')
        row = {'trial': d, 'true_pct': s.get('coverage_true_pct'), 'box_pct': s.get('final_coverage_pct'),
               'free_m2': None, 'clusters': None, 'pgm': pgm if os.path.exists(pgm) else None,
               't50': time_to(s.get('coverage_timeline', []), 50.0)}
        if row['pgm']:
            row['free_m2'] = map_stats(pgm, res)['free_area_m2']
            row['clusters'] = frontier_clusters(pgm)
        rows.append(row)
    return rows


def to_markdown(rows):
    lines = ['| ' + ' | '.join(COLUMNS) + ' |', '|' + '---|' * len(COLUMNS)]
    for r in rows:
        if r.get('failed'):
            lines.append(f"| {r['trial']} | FAILED: {r['failed']} | | | |")
        else:
            cells = [('n/a' if v is None else v) for v in (r['true_pct'], r['box_pct'], r['free_m2'], r['clusters'])]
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
