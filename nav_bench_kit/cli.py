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
    g = sub.add_parser('guard', help='wait for low load, then run a command')
    g.add_argument('--max-load', type=float, default=8.0)
    g.add_argument('--timeout', type=float, default=None, help='give up after N seconds (exit 75)')
    g.add_argument('command', nargs=argparse.REMAINDER)
    a = p.parse_args(argv)
    if a.cmd == 'compare':
        rows = compare.collect(a.results, a.maps, a.res)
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
    cmd = [x for x in a.command if x != '--']
    if not cmd:
        p.error('guard needs a command after --')
    return guard.run_when_idle(cmd, a.max_load, timeout_s=a.timeout)


if __name__ == '__main__':
    sys.exit(main())
