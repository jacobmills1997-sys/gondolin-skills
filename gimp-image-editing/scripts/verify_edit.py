#!/usr/bin/env python3
"""Prove a GIMP edit touched only what it was supposed to, and actually touched it.

Exits non-zero on failure so it can gate automation. "No pixels changed" is a
FAILURE, not a silent pass: a composite whose mask never got filled produces
exactly that, and a run that died before export leaves the previous good file in place.

Note what this cannot catch: a correct-looking but wrong-DIRECTION transform is
just as localized as a correct one. Only a synthetic known-affine round trip
catches that.

Usage: verify_edit.py ORIG RESULT [--box X Y W H] [--thresh 12] [--map out.png]
"""
import argparse, sys, cv2, numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('orig'); ap.add_argument('result')
ap.add_argument('--box', nargs=4, type=int, metavar=('X','Y','W','H'))
ap.add_argument('--thresh', type=int, default=12)
ap.add_argument('--min-changed', type=int, default=1, help='fail if fewer pixels changed')
ap.add_argument('--max-outside', type=float, default=1.0,
                help='percent of changed pixels allowed outside --box')
ap.add_argument('--map', default=None)
a = ap.parse_args()

o = cv2.imread(a.orig, cv2.IMREAD_UNCHANGED | cv2.IMREAD_IGNORE_ORIENTATION)
r = cv2.imread(a.result, cv2.IMREAD_UNCHANGED | cv2.IMREAD_IGNORE_ORIENTATION)
if o is None: sys.exit(f'cannot read {a.orig}')
if r is None: sys.exit(f'cannot read {a.result}')
if o.shape != r.shape: sys.exit(f'FAIL shape mismatch {o.shape} vs {r.shape}')

d = cv2.absdiff(o, r)
if d.ndim == 3: d = d.max(axis=2)
ch = d > a.thresh
n = int(ch.sum())
print(f'changed px: {n} of {d.size} ({100*n/d.size:.4f}%)')

fail = []
if n < a.min_changed:
    fail.append(f'NO EDIT: {n} changed pixels (< --min-changed {a.min_changed}). '
                f'A mask that never got filled, or a stale output file, looks exactly like this.')
else:
    ys, xs = np.where(ch)
    print(f'bbox: x {xs.min()}-{xs.max()}  y {ys.min()}-{ys.max()}')
    if a.box:
        X, Y, W, H = a.box
        if W <= 0 or H <= 0 or X < 0 or Y < 0 or X+W > d.shape[1] or Y+H > d.shape[0]:
            sys.exit(f'FAIL --box {X},{Y} {W}x{H} is not wholly inside {d.shape[1]}x{d.shape[0]}')
        box = np.zeros(d.shape, bool); box[Y:Y+H, X:X+W] = True
        inside = int((ch & box).sum()); outside = n - inside
        pct_out = 100.0 * outside / n
        print(f'inside box: {inside} ({100-pct_out:.2f}%)  outside: {outside} ({pct_out:.2f}%)')
        if inside < a.min_changed:
            fail.append(f'NO EDIT INSIDE BOX: only {inside} changed pixels within {a.box}')
        if pct_out > a.max_outside:
            fail.append(f'LEAKED: {pct_out:.2f}% of changes outside the box '
                        f'(> --max-outside {a.max_outside}%)')
if a.map and n:
    m = (ch * 255).astype(np.uint8)
    scale = 1400.0 / max(m.shape)
    m = cv2.resize(m, (max(1,int(m.shape[1]*scale)), max(1,int(m.shape[0]*scale))),
                   interpolation=cv2.INTER_NEAREST)      # aspect preserved; NEAREST keeps lone pixels
    if not cv2.imwrite(a.map, m): sys.exit(f'FAIL could not write {a.map}')
    print('change map ->', a.map)

if fail:
    for f in fail: print('FAIL:', f)
    sys.exit(1)
print('VERDICT: ok' + (' (localized)' if a.box else ''))
