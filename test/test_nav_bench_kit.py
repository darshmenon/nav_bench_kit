import json
import numpy as np
import pytest

from nav_bench_kit import compare, guard
from nav_bench_kit.pgm import frontier_clusters, map_stats, read_pgm


def write_pgm(path, arr):
    h, w = arr.shape
    path.write_bytes(b'P5\n%d %d\n255\n' % (w, h) + arr.astype(np.uint8).tobytes())


def room(unknown_gap=False):
    a = np.full((20, 20), 205, np.uint8)
    a[2:18, 2:18] = 254
    a[1, 1:19] = a[18, 1:19] = a[1:19, 1] = a[1:19, 18] = 0     # closed wall ring
    if unknown_gap:
        a[1, 8:12] = 205                                         # wall opening -> frontier
    return a


def test_read_and_stats(tmp_path):
    write_pgm(tmp_path / 'm.pgm', room())
    assert read_pgm(tmp_path / 'm.pgm').shape == (20, 20)
    s = map_stats(tmp_path / 'm.pgm', res=0.1)
    assert s['free_cells'] == 256 and s['free_area_m2'] == pytest.approx(2.56)


def test_closed_room_has_no_frontier_open_room_has_one(tmp_path):
    write_pgm(tmp_path / 'closed.pgm', room())
    write_pgm(tmp_path / 'open.pgm', room(unknown_gap=True))
    assert frontier_clusters(tmp_path / 'closed.pgm', min_cells=2) == 0
    assert frontier_clusters(tmp_path / 'open.pgm', min_cells=2) == 1


def test_compare_skips_invalid_and_flags_failed(tmp_path):
    res, maps = tmp_path / 'res', tmp_path / 'maps'
    for d in ('a_s1', 'a_s1_invalid1', 'b_s1'):
        (res / d).mkdir(parents=True)
    (res / 'a_s1' / 'summary.json').write_text(json.dumps(
        {'final_coverage_pct': 40.0, 'coverage_true_pct': 55.0, 'coverage_timeline': [{'t': 3, 'coverage_true_pct': 60.0}]}))
    (res / 'a_s1_invalid1' / 'summary.json').write_text('{}')
    (res / 'b_s1' / 'summary.json').write_text(json.dumps({'failed': True, 'reason': 'boot'}))
    maps.mkdir()
    write_pgm(maps / 'a_s1.pgm', room(unknown_gap=True))
    rows = compare.collect(str(res), str(maps))
    assert [r['trial'] for r in rows] == ['a_s1', 'b_s1']
    assert rows[0]['true_pct'] == 55.0 and rows[0]['t50'] == 3 and rows[0]['pgm']
    assert 'FAILED: boot' in compare.to_markdown(rows)


def test_seed_of():
    assert compare.seed_of('builtin_s3') == 3 and compare.seed_of('x') == 0


def test_guard_waits_then_runs(monkeypatch):
    loads = iter([12.0, 9.0, 3.0])
    monkeypatch.setattr(guard, 'load1', lambda: next(loads))
    waited = []
    assert guard.wait_for_load(8.0, sleep=waited.append, log=lambda m: None) is True
    assert len(waited) == 2


def test_guard_times_out(monkeypatch):
    monkeypatch.setattr(guard, 'load1', lambda: 50.0)
    t = iter(range(0, 1000, 100))
    assert guard.wait_for_load(8.0, timeout_s=150, sleep=lambda s: None, now=lambda: next(t), log=lambda m: None) is False
    assert guard.run_when_idle(['true'], max_load=8.0, poll_s=0, timeout_s=0) == 75


def test_markdown_shows_na_instead_of_none():
    from nav_bench_kit.compare import to_markdown
    md = to_markdown([{'trial': 'a_s1', 'true_pct': None, 'box_pct': 33.9, 'free_m2': 85.3, 'clusters': None}])
    assert 'None' not in md and 'n/a' in md and 'coverage_true_pct' in md


def test_guard_runs_the_command_once_the_load_drops():
    from nav_bench_kit import guard
    loads = iter([9.9, 8.3, 2.0])
    real = guard.load1
    guard.load1 = lambda: next(loads)
    try:
        code = guard.run_when_idle(['true'], max_load=8.0, poll_s=0.0)
    finally:
        guard.load1 = real
    assert code == 0


def test_by_arm_and_csv():
    rows = [{'trial': 'a_s1', 'true_pct': 50.0, 't90': 100}, {'trial': 'a_s2', 'true_pct': 70.0, 't90': None},
            {'trial': 'b_s1', 'failed': 'x'}]
    arms = compare.by_arm(rows)
    assert len(arms) == 1 and arms[0]['arm'] == 'a' and arms[0]['true_pct_mean'] == 60.0
    assert arms[0]['t90_mean'] == 100 and arms[0]['t90_std'] is None
    csv_text = compare.to_csv(rows)
    assert csv_text.splitlines()[0].startswith('trial,') and 'a_s1' in csv_text


def test_time_to_90():
    tl = [{'t': 10.2, 'coverage_true_pct': 50}, {'t': 20.4, 'coverage_true_pct': 91}]
    assert compare.time_to(tl, 90.0) == 20 and compare.time_to(tl, 99.0) is None
