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


def test_frontier_numpy_fallback_matches_reference(tmp_path, monkeypatch):
    from nav_bench_kit import pgm
    rng = np.random.default_rng(3)
    for k in range(4):
        a = rng.choice([0, 205, 254], size=(40, 50), p=[.2, .3, .5]).astype(np.uint8)
        write_pgm(tmp_path / f'r{k}.pgm', a)
        ref = [pgm.frontier_clusters_py(tmp_path / f'r{k}.pgm', m) for m in (1, 4)]
        assert [pgm.frontier_clusters(tmp_path / f'r{k}.pgm', m) for m in (1, 4)] == ref
        monkeypatch.setattr(pgm, '_label', pgm._label_numpy)
        assert [pgm.frontier_clusters(tmp_path / f'r{k}.pgm', m) for m in (1, 4)] == ref
        monkeypatch.undo()


def test_frontier_on_empty_and_closed_maps(tmp_path):
    write_pgm(tmp_path / 'e.pgm', np.full((10, 10), 205, np.uint8))
    assert frontier_clusters(tmp_path / 'e.pgm') == 0


def _tree(tmp_path, layout):
    for rel in layout:
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({'metrics': {'cov': 42.0}, 'final_coverage_pct': 10.0}))


def test_discover_layouts(tmp_path):
    _tree(tmp_path, ['a_s1/summary.json', 'a_s1_invalid1/summary.json'])
    assert [t for t, _ in compare.discover(str(tmp_path))] == ['a_s1']
    flat = tmp_path / 'flat'
    _tree(flat, ['x_s2.json', 'y_s1_invalid.json'])
    assert [t for t, _ in compare.discover(str(flat), '{trial}.json')] == ['x_s2']
    nested = tmp_path / 'nested'
    _tree(nested, ['armA/seed3/metrics.json', 'armA/seed3/other.json'])
    assert [t for t, _ in compare.discover(str(nested), '{arm}/seed{seed}/metrics.json')] == ['armA_s3']
    with pytest.raises(ValueError):
        compare.discover(str(tmp_path), 'summary.json')
    with pytest.raises(ValueError):
        compare.discover(str(tmp_path), '{trial}/{arm}.json')


def test_collect_with_layout_and_field_remap(tmp_path):
    _tree(tmp_path / 'r', ['armA/seed3/metrics.json'])
    rows = compare.collect(str(tmp_path / 'r'), str(tmp_path / 'm'), layout='{arm}/seed{seed}/metrics.json',
                           fields={'coverage_true_pct': 'metrics.cov', 'nope': 'a.b'})
    assert rows[0]['trial'] == 'armA_s3' and rows[0]['true_pct'] == 42.0 and rows[0]['box_pct'] == 10.0
    assert compare.dig({'a': {'b': 1}}, 'a.b') == 1 and compare.dig({'a': 1}, 'a.b') is None


def test_cli_compare_accepts_layout_and_field(tmp_path, capsys):
    from nav_bench_kit.cli import main
    _tree(tmp_path / 'r', ['x_s1.json'])
    (tmp_path / 'm').mkdir()
    assert main(['compare', str(tmp_path / 'r'), str(tmp_path / 'm'), '--out', str(tmp_path / 'o'),
                 '--layout', '{trial}.json', '--field', 'coverage_true_pct=metrics.cov']) == 0
    assert '42.0' in capsys.readouterr().out


def test_fill_truth_fills_only_missing_and_keeps_existing(tmp_path):
    from nav_bench_kit import fill_truth
    res, maps = tmp_path / 'res', tmp_path / 'maps'
    maps.mkdir()
    for d, extra in (('a_s1', {}), ('a_s2', {'coverage_true_pct': 77.0}), ('a_s3', {}), ('a_s4', {'failed': True})):
        (res / d).mkdir(parents=True)
        (res / d / 'summary.json').write_text(json.dumps(extra))
    for t in ('a_s1', 'a_s2'):
        write_pgm(maps / (t + '.pgm'), room())
    seen = []

    def scorer(g):
        seen.append(g)
        return {'coverage_pct': 61.234}
    out = dict((t, (s, v)) for t, s, v in fill_truth.fill(str(res), str(maps), 'unused', scorer=scorer, loader=lambda y: y))
    assert out['a_s1'] == ('filled', 61.23) and out['a_s2'] == ('kept', 77.0)
    assert out['a_s3'][0] == 'no-map' and out['a_s4'][0] == 'failed-trial'
    assert json.load(open(res / 'a_s1' / 'summary.json'))['coverage_true_pct'] == 61.23
    assert json.load(open(res / 'a_s2' / 'summary.json'))['coverage_true_pct'] == 77.0
    assert len(seen) == 1 and seen[0].endswith('a_s1.pgm.yaml')          # temporary YAML wrapped the bare pgm
    # dry run and force
    (res / 'b_s1').mkdir()
    (res / 'b_s1' / 'summary.json').write_text('{}')
    write_pgm(maps / 'b_s1.pgm', room())
    fill_truth.fill(str(res), str(maps), 'u', dry_run=True, scorer=scorer, loader=lambda y: y)
    assert 'coverage_true_pct' not in json.load(open(res / 'b_s1' / 'summary.json'))
    fill_truth.fill(str(res), str(maps), 'u', force=True, scorer=lambda g: {'coverage_pct': 5.0}, loader=lambda y: y)
    assert json.load(open(res / 'a_s2' / 'summary.json'))['coverage_true_pct'] == 5.0


def test_fill_truth_end_to_end_with_nav_explore_eval(tmp_path):
    pytest.importorskip('nav_explore_eval')
    from nav_bench_kit import fill_truth
    maps, res = tmp_path / 'maps', tmp_path / 'res'
    maps.mkdir()
    write_pgm(maps / 'truth.pgm', room())
    (maps / 'truth.yaml').write_text('image: truth.pgm\nresolution: 0.1\norigin: [0.0, 0.0, 0.0]\nnegate: 0\n'
                                     'occupied_thresh: 0.65\nfree_thresh: 0.196\n')
    (res / 't_s1').mkdir(parents=True)
    (res / 't_s1' / 'summary.json').write_text('{}')
    write_pgm(maps / 't_s1.pgm', room())
    out = fill_truth.fill(str(res), str(maps), str(maps / 'truth.yaml'), res=0.1)
    assert out == [('t_s1', 'filled', 100.0)]


def test_auc_over_distance_column(tmp_path):
    tl = [{'t': 0, 'path_length_m': 0.0, 'coverage_true_pct': 0.0},
          {'t': 1, 'path_length_m': 2.0, 'coverage_true_pct': 50.0},
          {'t': 2, 'path_length_m': 2.0, 'coverage_true_pct': 60.0},     # standing still adds no area
          {'t': 3, 'path_length_m': 10.0, 'coverage_true_pct': 100.0}]
    assert compare.auc_over_distance(tl) == 69.0                          # (2*25 + 8*80) / 10
    assert compare.auc_over_distance([{'t': 0, 'coverage_true_pct': 5.0}] * 3) is None      # no distance logged
    assert compare.auc_over_distance(tl[1:3]) is None                     # never moved
    assert compare.auc_over_distance(tl[::-1]) is None                    # distance goes backwards
    (tmp_path / 'a_s1').mkdir()
    (tmp_path / 'a_s1' / 'summary.json').write_text(json.dumps({'coverage_timeline': tl}))
    rows = compare.collect(str(tmp_path), str(tmp_path))
    assert rows[0]['auc_dist_pct'] == 69.0
    md = compare.to_markdown(rows).splitlines()
    assert 'AUC over distance' in md[0] and '| 69.0 |' in md[2]
    assert 'auc_dist_pct' in compare.to_csv(rows).splitlines()[0]
    assert compare.by_arm(rows)[0]['auc_dist_pct_mean'] == 69.0
