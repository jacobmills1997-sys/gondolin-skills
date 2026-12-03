#!/usr/bin/env python3
"""Recolour a person's irises in TARGET to the eye colour measured in REF (a photo of the same person
where the eyes look right). Lightness is kept, so texture, pupil and catchlights stay the target's own
pixels; only a*/b* move, inside a soft iris mask. GIMP composites the result through feathered
ellipses (iris_gimp.py), then the edit is verified for containment and colour.

Usage:
  iris_match.py TARGET --ref REF [--ref REF2] --out OUT.jpg [--face N] [--ref-face N]
                [--strength 0.8] [--mode absolute|relative] [--quality 0.97]

--face / --ref-face pick a face by position, 0 = leftmost (default: the largest face).
--mode relative (default): the reference iris colour measured against its own sclera, re-based on
the target's sclera, so the target's light stays (in warm light the iris stays warm). absolute: the
reference iris colour as measured, whatever the light. If the planned shift is under --min-shift
(3 a*b*), the iris already matches the reference for this light and nothing is written.
Writes OUT, OUT.xcf (layers and mask, editable in GIMP), OUT.iris.json and OUT.iris_sheet.png.
"""
import os, sys, json, time, argparse, subprocess, tempfile
import cv2, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, 'filmgrain-1', 'scripts'))       # YuNet model, fetched and SHA-checked
import faces as _faces
VERIFY = os.path.join(SKILLS, 'gimp-image-editing', 'scripts', 'verify_edit.py')
R_FRAC = 0.040                      # iris radius / YuNet face-box width (measured 0.038-0.040, 2026-09-30)

def load(path):
    try:
        from PIL import Image
        o = Image.open(path).getexif().get(274, 1)
    except Exception:
        o = 1
    if o not in (1, None):
        sys.exit(f'{path}: EXIF Orientation {o}. GIMP ignores it and OpenCV applies it (gimp-image-editing '
                 f'RULE 5). Make an upright copy first: magick {path} -auto-orient COPY.jpg')
    im = cv2.imread(path, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None: sys.exit(f'cannot read {path}')
    return im

def to_lab(im): return cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)

def detect(im, max_side=1400):
    h, w = im.shape[:2]; s = min(1.0, max_side / max(h, w))
    small = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA) if s < 1 else im
    det = cv2.FaceDetectorYN.create(_faces.model_path(), '', (small.shape[1], small.shape[0]), 0.6, 0.3, 5000)
    _, f = det.detect(small)
    out = [dict(box=(r[:4] / s).astype(float), eyes=[r[4:6] / s, r[6:8] / s], score=float(r[-1]))
           for r in (f if f is not None else [])]
    out = [o for o in out if o['box'][2] >= 0.03 * min(h, w)]              # drop tiny false positives
    return sorted(out, key=lambda o: o['box'][0])

def pick(faces, idx, what):
    if not faces: sys.exit(f'no face found in the {what}')
    if idx is None: return max(faces, key=lambda o: o['box'][2])
    if not 0 <= idx < len(faces): sys.exit(f'--face {idx}: the {what} has {len(faces)} faces (0 = leftmost)')
    return faces[idx]

def _darkest(L, cx, cy, win, k):
    """Centre of the darkest disc of radius k within +-win of (cx, cy)."""
    H, Wd = L.shape
    x0, y0 = max(0, int(cx) - win - k), max(0, int(cy) - win - k)
    x1, y1 = min(Wd, int(cx) + win + k + 1), min(H, int(cy) + win + k + 1)
    ker = np.zeros((2 * k + 1, 2 * k + 1), np.float32); cv2.circle(ker, (k, k), k, 1, -1); ker /= ker.sum()
    dark = cv2.filter2D(L[y0:y1, x0:x1], -1, ker, borderType=cv2.BORDER_REPLICATE)
    sx0, sy0 = int(cx) - win - x0, int(cy) - win - y0
    sub = dark[max(0, sy0):sy0 + 2 * win + 1, max(0, sx0):sx0 + 2 * win + 1]
    dy, dx = np.unravel_index(np.argmin(sub), sub.shape)
    return x0 + max(0, sx0) + dx, y0 + max(0, sy0) + dy

def locate(L, eye, W):
    """Pupil centre in two stages: the darkest iris-sized disc near YuNet's eye point (which can miss
    by about one iris radius), then the darkest pupil-sized disc near that (lashes and lid shadow pull
    the first stage sideways; 2026-09-30 it landed 8 px off). Limbus radius where lightness rises
    fastest within 25 deg of horizontal (squinting lids cover the rest)."""
    R0 = R_FRAC * W; H, Wd = L.shape
    cx, cy = _darkest(L, float(eye[0]), float(eye[1]), int(1.4 * R0), max(2, int(round(0.7 * R0))))
    cx, cy = _darkest(L, cx, cy, int(0.6 * R0), max(1, int(round(0.25 * R0))))
    radii = np.arange(0.5 * R0, 1.6 * R0, 0.5)
    angs = np.radians(np.concatenate([np.arange(-25, 26, 5), np.arange(155, 206, 5)]))
    prof = np.array([L[np.clip((cy + r * np.sin(angs)).astype(int), 0, H - 1),
                       np.clip((cx + r * np.cos(angs)).astype(int), 0, Wd - 1)].mean() for r in radii])
    g = np.gradient(cv2.GaussianBlur(prof.reshape(1, -1).astype(np.float32), (0, 0), 1.0).ravel())
    ok = (radii >= 0.7 * R0) & (radii <= 1.3 * R0)
    R = float(radii[ok][np.argmax(g[ok])]) if ok.any() else R0
    return float(cx), float(cy), R

def iris_region(lab, cx, cy, R):
    """Soft iris mask: similarity (Mahalanobis in L*a*b*) to the iris body, sampled on an annulus
    0.45-0.85 R within 50 deg of horizontal, so lids, sclera, pupil and catchlights drop out; full
    inside the limbus, fading over 1.5 px outside it. Returns crop box, weights, body samples."""
    pad = int(R * 1.3) + 3; H, W = lab.shape[:2]
    x0, y0, x1, y1 = max(0, int(cx) - pad), max(0, int(cy) - pad), min(W, int(cx) + pad + 1), min(H, int(cy) + pad + 1)
    sub = lab[y0:y1, x0:x1].astype(np.float64)
    yy, xx = np.mgrid[y0:y1, x0:x1]; rr = np.hypot(xx - cx, yy - cy)
    ang = np.degrees(np.arctan2(yy - cy, xx - cx))
    # body samples near the pupil and near horizontal: in a squint, wider sectors reach the lids, and
    # under warm light lid skin and iris share a*/b*, so the mask learnt skin and left a grey halo
    # on the lids (2026-09-30); only lightness separates them there
    core = (rr >= 0.35 * R) & (rr <= 0.75 * R) & ((np.abs(ang) <= 25) | (np.abs(ang) >= 155))
    s = sub[core]
    if len(s) < 20: raise RuntimeError(f'iris at ({cx:.0f}, {cy:.0f}) has only {len(s)} body samples')
    s = s[(s[:, 0] > np.percentile(s[:, 0], 10)) & (s[:, 0] < np.percentile(s[:, 0], 90))]
    mu = s.mean(0); inv = np.linalg.inv(np.cov(s.T) + np.diag([4.0, 1.0, 1.0]))
    d = sub - mu; m2 = np.einsum('...i,ij,...j->...', d, inv, d)
    w = np.clip(1.0 - (m2 - 3.0) / 9.0, 0.0, 1.0) * np.clip((R + 1.5 - rr) / 1.5, 0.0, 1.0)
    w *= np.clip((np.percentile(s[:, 0], 90) + 10.0 - sub[..., 0]) / 4.0, 0.0, 1.0)   # nothing clearly brighter than the iris
    w = cv2.GaussianBlur(w.astype(np.float32), (0, 0), max(0.6, 0.05 * R))
    return (x0, y0, x1, y1), w, s

def sclera_ab(lab, cx, cy, R, iris_L):
    """Median a*/b* of bright, low-chroma pixels 1.15-1.7 R from the pupil within 20 deg of horizontal."""
    pad = int(1.8 * R) + 2; H, W = lab.shape[:2]
    x0, y0, x1, y1 = max(0, int(cx) - pad), max(0, int(cy) - pad), min(W, int(cx) + pad + 1), min(H, int(cy) + pad + 1)
    sub = lab[y0:y1, x0:x1]; yy, xx = np.mgrid[y0:y1, x0:x1]; rr = np.hypot(xx - cx, yy - cy)
    ang = np.degrees(np.arctan2(yy - cy, xx - cx))
    m = (rr >= 1.15 * R) & (rr <= 1.7 * R) & ((np.abs(ang) <= 20) | (np.abs(ang) >= 160)) & (sub[..., 0] > iris_L + 15)
    if m.sum() < 8: return None
    return np.median(sub[..., 1][m]), np.median(sub[..., 2][m])

def measure_face(im, face):
    lab = to_lab(im); W = face['box'][2]; eyes = []
    for e in face['eyes']:
        cx, cy, R = locate(lab[..., 0], e, W)
        box, w, s = iris_region(lab, cx, cy, R)
        il = float(np.median(s[:, 0]))
        eyes.append(dict(cx=cx, cy=cy, R=R, box=box, w=w, L=il, ab=np.median(s[:, 1:], 0), sd=s[:, 1:].std(0),
                         sclera=sclera_ab(lab, cx, cy, R, il)))
    return lab, eyes

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('target'); ap.add_argument('--ref', action='append', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--face', type=int); ap.add_argument('--ref-face', type=int)
    ap.add_argument('--strength', type=float, default=0.8)
    ap.add_argument('--mode', choices=('absolute', 'relative'), default='relative',
                    help='relative (default): the reference colour against its sclera, re-based on the target sclera, so the '
                         'scene light stays; absolute: the reference colour as measured (2026-09-30: unnatural in sunset light)')
    ap.add_argument('--min-shift', type=float, default=3.0, help='a*b* distance below which the iris already matches: write nothing')
    ap.add_argument('--quality', type=float, default=0.97); ap.add_argument('--feather', type=float, default=2.0)
    ap.add_argument('--min-iris-L', type=float, default=20.0, help='skip eyes whose iris body is darker (L*); '
                    'a shaded eye has too little contrast for the mask (2026-09-30: it spilled over the whole opening)')
    ap.add_argument('--all-eyes', action='store_true', help='recolour every eye, however dark')
    a = ap.parse_args()
    if not 0.0 < a.strength <= 1.0: sys.exit('--strength must be in (0, 1]')
    tgt_path, out = os.path.abspath(a.target), os.path.abspath(a.out)
    if out == tgt_path: sys.exit('--out must differ from the target: never overwrite the original')
    # reference colour: every iris in every reference, pooled
    ref_ab, ref_sd, ref_scl = [], [], []
    for rp in a.ref:
        rim = load(rp); rf = pick(detect(rim), a.ref_face, f'reference {rp}')
        for e in measure_face(rim, rf)[1]:
            ref_ab.append(e['ab']); ref_sd.append(e['sd'])
            if e['sclera'] is not None: ref_scl.append(np.array(e['sclera']) - e['ab'])
    ref_ab, ref_sd = np.median(ref_ab, 0), np.median(ref_sd, 0)
    tim = load(tgt_path); tf = pick(detect(tim), a.face, 'target')
    tlab, teyes = measure_face(tim, tf)
    donor = tim.copy(); log = dict(target=tgt_path, refs=a.ref, mode=a.mode, strength=a.strength,
                                   ref_iris_ab=[round(float(v), 2) for v in ref_ab], eyes=[])
    skipped = [e for e in teyes if e['L'] < a.min_iris_L and not a.all_eyes]
    for e in skipped: print(f"skipping the eye at ({e['cx']:.0f}, {e['cy']:.0f}): iris L* {e['L']:.1f} < {a.min_iris_L} (use --all-eyes)")
    teyes = [e for e in teyes if e not in skipped]
    if not teyes: sys.exit('no eye bright enough to recolour; see --min-iris-L / --all-eyes')
    for e in teyes:
        if a.mode == 'relative':
            if e['sclera'] is None or not ref_scl: sys.exit('relative mode needs a measurable sclera in target and reference')
            goal = np.array(e['sclera']) - np.median(ref_scl, 0)       # ref iris - ref sclera, re-based on target sclera
        else:
            goal = ref_ab
        x0, y0, x1, y1 = e['box']; sub = tlab[y0:y1, x0:x1].astype(np.float64); w = e['w'][..., None]
        ratio = np.clip(ref_sd / np.maximum(e['sd'], 0.5), 0.5, 1.5)
        new_ab = goal + (sub[..., 1:] - e['ab']) * ratio
        sub[..., 1:] += a.strength * w * (new_ab - sub[..., 1:])
        bgr = np.clip(cv2.cvtColor(sub.astype(np.float32), cv2.COLOR_Lab2BGR) * 255 + 0.5, 0, 255).astype(np.uint8)
        keep = e['w'] > 0.003
        donor[y0:y1, x0:x1][keep] = bgr[keep]
        log['eyes'].append(dict(pupil=[round(e['cx'], 1), round(e['cy'], 1)], radius=round(e['R'], 1),
                                iris_ab_before=[round(float(v), 2) for v in e['ab']], goal_ab=[round(float(v), 2) for v in goal],
                                mask_px=int((e['w'] > 0.5).sum())))
    shift = max(a.strength * float(np.hypot(*(np.array(le['goal_ab']) - np.array(le['iris_ab_before'])))) for le in log['eyes'])
    if shift < a.min_shift:
        log['action'] = f'none: planned shift {shift:.1f} < {a.min_shift} a*b*, the iris already matches the reference for this light'
        json.dump(log, open(os.path.splitext(out)[0] + '.iris.json', 'w'), indent=1)
        print(json.dumps(log, indent=1)); print(log['action']); return
    tmp = tempfile.mkdtemp(prefix='iris_', dir=os.path.dirname(out))
    donor_png = os.path.join(tmp, 'donor.png'); cv2.imwrite(donor_png, donor)
    ells = [[int(e['cx'] - e['R'] - 4), int(e['cy'] - e['R'] - 4), int(2 * e['R'] + 9), int(2 * e['R'] + 9)] for e in teyes]
    cfg = dict(base=tgt_path, src=donor_png, ellipses=ells, feather=a.feather, quality=a.quality,
               xcf=os.path.splitext(out)[0] + '.xcf', out=out)
    cfg_path = os.path.join(tmp, 'cfg.json'); json.dump(cfg, open(cfg_path, 'w'))
    t0 = time.time()
    r = subprocess.run(['gimp-console', '-idfs', '-c', '--batch-interpreter', 'python-fu-eval',
                        '-b', f"exec(open('{os.path.join(HERE, 'iris_gimp.py')}').read())", '--quit'],
                       env=dict(os.environ, IRIS_CFG=cfg_path), capture_output=True, text=True, timeout=600)
    both = r.stdout + r.stderr
    if 'Traceback' in both or 'calling error' in both or not os.path.exists(out) or os.path.getmtime(out) < t0:
        sys.exit('GIMP composite failed:\n' + both[-2500:])
    # verification: containment, then colour
    x0 = min(e[0] for e in ells) - 4; y0 = min(e[1] for e in ells) - 4
    x1 = max(e[0] + e[2] for e in ells) + 4; y1 = max(e[1] + e[3] for e in ells) + 4
    # --thresh 18: re-encoding a q95 JPEG at q0.97 moved untouched pixels by up to 15 levels (2026-09-30)
    v = subprocess.run([sys.executable, VERIFY, tgt_path, out, '--box', str(x0), str(y0), str(x1 - x0), str(y1 - y0),
                        '--min-changed', '20', '--max-outside', '1.0', '--thresh', '18',
                        '--map', os.path.splitext(out)[0] + '.iris_changes.png'],
                       capture_output=True, text=True)
    log['verify'] = (v.stdout + v.stderr).strip().splitlines()[-3:]; log['verify_ok'] = v.returncode == 0
    olab = to_lab(cv2.imread(out, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION))
    for e, le in zip(teyes, log['eyes']):
        x0_, y0_, x1_, y1_ = e['box']; m = e['w'] > 0.5
        le['iris_ab_after'] = [round(float(np.median(olab[y0_:y1_, x0_:x1_][..., c][m])), 2) for c in (1, 2)]
    # review sheet: each eye before / after at 4x, plus the reference colour swatch
    tiles = []
    for e in teyes:
        x0_, y0_, x1_, y1_ = e['box']
        for src in (tim, cv2.imread(out)):
            tiles.append(cv2.resize(src[y0_:y1_, x0_:x1_], None, fx=4, fy=4, interpolation=cv2.INTER_NEAREST))
    h = max(t.shape[0] for t in tiles)
    sw = np.full((h, 60, 3), 0, np.uint8)
    sw[:] = np.clip(cv2.cvtColor(np.array([[[float(np.median([e['L'] for e in teyes])), *ref_ab]]], np.float32), cv2.COLOR_Lab2BGR) * 255, 0, 255).astype(np.uint8)
    row = [cv2.copyMakeBorder(t, 0, h - t.shape[0], 0, 6, cv2.BORDER_CONSTANT, value=(255, 255, 255)) for t in tiles] + [sw]
    cv2.imwrite(os.path.splitext(out)[0] + '.iris_sheet.png', np.hstack(row))
    json.dump(log, open(os.path.splitext(out)[0] + '.iris.json', 'w'), indent=1)
    import shutil; shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps(log, indent=1))
    if not log['verify_ok']: sys.exit('verification FAILED: see the change map')

if __name__ == '__main__':
    main()
