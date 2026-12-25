import argparse
import sys

from . import __version__, compare, guard


def main(argv=None):
    p = argparse.ArgumentParser(prog='nav_bench_kit', description="Helpers for repeatable navigation benchmarks.")
    p.add_argument('--version', action='version', version=__version__)
    sub = p.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('compare', help='table (+ montage) for a directory of trials')
    c.add_argument('results')
    c.add_argument('maps')
    c.add_argument('--out', default='compare', help='output prefix (.md and .png)')
    c.add_argument('--res', type=float, default=0.05)
    c.add_argument('--csv', action='store_true', help='also write <out>.csv and <out>_arms.json (mean/std per arm)')
    c.add_argument('--layout', default=compare.DEFAULT_LAYOUT,
                   help='summary path template under RESULTS: {trial} or {arm} with {seed} (default %(default)s)')
    c.add_argument('--field', action='append', default=[], metavar='KEY=DOTTED.PATH',
                   help='read KEY (coverage_true_pct, final_coverage_pct, coverage_timeline) from another JSON path')
    f = sub.add_parser('fill-truth', help='write coverage_true_pct into summary.json files by scoring saved maps')
    f.add_argument('results')
    f.add_argument('maps')
    f.add_argument('--truth', required=True, help='truth map YAML (nav_explore_eval truth-from-world)')
    f.add_argument('--res', type=float, default=0.05, help='map resolution when a map has no sibling .yaml')
    f.add_argument('--origin', type=float, nargs=2, default=(0.0, 0.0), metavar=('X', 'Y'))
    f.add_argument('--layout', default=compare.DEFAULT_LAYOUT)
    f.add_argument('--align', action='store_true')
    f.add_argument('--rotate', action='store_true')
    f.add_argument('--max-shift', type=float, default=3.0)
    f.add_argument('--max-yaw', type=float, default=15.0)
    f.add_argument('--tol', type=float, default=0.10)
    f.add_argument('--force', action='store_true', help='overwrite an existing coverage_true_pct')
    f.add_argument('--dry-run', action='store_true')
    g = sub.add_parser('guard', help='wait for low load, then run a command')
    g.add_argument('--max-load', type=float, default=8.0)
    g.add_argument('--timeout', type=float, default=None, help='give up after N seconds (exit 75)')
    g.add_argument('command', nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    if a.cmd == 'compare':
        fields = dict(x.split('=', 1) for x in a.field)
        rows = compare.collect(a.results, a.maps, a.res, a.layout, fields)
        md = compare.to_markdown(rows)
        open(a.out + '.md', 'w').write(md)
        print(md, end='')
        if a.csv:
            import json
            open(a.out + '.csv', 'w').write(compare.to_csv(rows))
            json.dump(compare.by_arm(rows), open(a.out + '_arms.json', 'w'), indent=2)
            print(f'wrote {a.out}.csv and {a.out}_arms.json')
        if compare.montage(rows, a.out + '.png'):
            print(f'wrote {a.out}.png')
        return 0
    if a.cmd == 'fill-truth':
        from . import fill_truth
        try:
            res = fill_truth.fill(a.results, a.maps, a.truth, a.res, tuple(a.origin), a.layout, a.force, a.dry_run,
                                  align=a.align, rotate=a.rotate, max_shift=a.max_shift, max_yaw=a.max_yaw, tol=a.tol)
        except ImportError:
            print('fill-truth needs nav_explore_eval: pip install nav_explore_eval', file=sys.stderr)
            return 2
        for trial, status, v in res:
            print(f'{trial}: {status}' + ('' if v is None else f' {v}'))
        return 1 if any(s == 'error' for _, s, _ in res) else 0
    cmd = [x for x in a.command if x != '--']
    if not cmd:
        p.error('guard needs a command after --')
    return guard.run_when_idle(cmd, a.max_load, timeout_s=a.timeout)


if __name__ == '__main__':
    sys.exit(main())
