"""Minimal PGM (P5) reader and map statistics for Nav2 map_saver output (trinary: 0 occupied, 254 free, 205 unknown)."""
import re
from collections import deque

import numpy as np


def read_pgm(path):
    """Return a (h, w) uint8 array, row 0 = top of the image."""
    raw = open(path, 'rb').read()
    m = re.match(rb'P5\s+(?:#[^\n]*\n\s*)*(\d+)\s+(\d+)\s+(\d+)\s', raw)
    if not m:
        raise ValueError(f'{path}: not a binary PGM (P5)')
    w, h = int(m[1]), int(m[2])
    return np.frombuffer(raw[m.end():m.end() + w * h], np.uint8).reshape(h, w)


def classify(px):
    """Boolean masks (free, unknown, occupied) from trinary pixel values."""
    return px >= 250, (px >= 190) & (px <= 220), px < 50


def map_stats(path, res=0.05):
    px = read_pgm(path)
    free, unk, occ = classify(px)
    return {'free_cells': int(free.sum()), 'unknown_cells': int(unk.sum()), 'occupied_cells': int(occ.sum()),
            'free_area_m2': round(float(free.sum()) * res * res, 2)}


def frontier_clusters_py(path, min_cells=8):
    """Count frontier clusters (free cells touching unknown) in the largest free region.
    A map with 0 clusters has nothing left to explore; many clusters means it is far from complete.
    Plain-Python reference version, kept to cross-check `frontier_clusters`."""
    px = read_pgm(path)
    free, unk, _ = classify(px)
    h, w = free.shape
    seen = np.zeros_like(free, bool)
    best = []
    for s in zip(*np.nonzero(free)):
        if seen[s]:
            continue
        comp, q = [], deque([s])
        seen[s] = True
        while q:
            y, x = q.popleft()
            comp.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and free[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        if len(comp) > len(best):
            best = comp
    region = np.zeros_like(free)
    for y, x in best:
        region[y, x] = True
    padded = np.pad(unk, 1)
    near_unknown = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    front = region & near_unknown
    seen2 = np.zeros_like(front, bool)
    n = 0
    for s in zip(*np.nonzero(front)):
        if seen2[s]:
            continue
        size, q = 0, deque([s])
        seen2[s] = True
        while q:
            y, x = q.popleft()
            size += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and front[ny, nx] and not seen2[ny, nx]:
                        seen2[ny, nx] = True
                        q.append((ny, nx))
        if size >= min_cells:
            n += 1
    return n


def _label(mask, structure):
    """(labels, n) connected components. scipy.ndimage when installed, else a vectorised numpy fallback."""
    try:
        from scipy import ndimage
        return ndimage.label(mask, structure=structure)
    except ImportError:
        return _label_numpy(mask, structure)


def _label_numpy(mask, structure):
    """Union-find over neighbour pairs, with numpy doing the pair extraction (no per-cell Python deque)."""
    h, w = mask.shape
    idx = np.arange(h * w).reshape(h, w)
    parent = np.arange(h * w)
    pairs = []
    offsets = [(0, 1), (1, 0)] + ([(1, 1), (1, -1)] if structure.sum() == 9 else [])
    for dy, dx in offsets:
        ys, ye = 0, h - dy
        xs, xe = (0, w - dx) if dx >= 0 else (-dx, w)
        a = (slice(ys, ye), slice(xs, xe))
        b = (slice(ys + dy, ye + dy), slice(xs + dx, xe + dx))
        ok = mask[a] & mask[b]
        pairs.append(np.stack([idx[a][ok], idx[b][ok]], axis=1))
    pairs = np.concatenate(pairs) if pairs else np.empty((0, 2), int)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for a_, b_ in pairs:
        ra, rb = find(a_), find(b_)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    flat = mask.ravel()
    roots = np.array([find(i) for i in np.nonzero(flat)[0]], dtype=int)
    labels = np.zeros(h * w, int)
    uniq, inv = np.unique(roots, return_inverse=True)
    labels[np.nonzero(flat)[0]] = inv + 1
    return labels.reshape(h, w), len(uniq)


FOUR = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]])
EIGHT = np.ones((3, 3), int)


def frontier_clusters(path, min_cells=8):
    """Same result as `frontier_clusters_py`, using connected-component labelling (fast on big maps)."""
    px = read_pgm(path)
    free, unk, _ = classify(px)
    lab, n = _label(free, FOUR)
    if n == 0:
        return 0
    sizes = np.bincount(lab.ravel())[1:]
    region = lab == (int(np.argmax(sizes)) + 1)
    padded = np.pad(unk, 1)
    near_unknown = padded[:-2, 1:-1] | padded[2:, 1:-1] | padded[1:-1, :-2] | padded[1:-1, 2:]
    flab, fn = _label(region & near_unknown, EIGHT)
    if fn == 0:
        return 0
    return int((np.bincount(flab.ravel())[1:] >= min_cells).sum())
