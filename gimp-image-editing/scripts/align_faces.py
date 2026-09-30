#!/usr/bin/env python3
"""ECC-align a face from SOURCE onto TARGET, tonal-match on skin, emit the GIMP config.

  align_faces.py --target p3.jpg --source p2.jpg \
      --patch TX TY W H --guess DX DY \
      --exclude X Y W H [--exclude ...] \
      --ellipse EX EY EW EH [--feather 16] \
      --out result.jpg --cfg cfg.json

--patch    region of TARGET around the head. --exclude boxes are PATCH-LOCAL.
--guess    initial translation target->source, i.e. source_xy = target_xy + guess
--exclude  X Y W H, patch-local, ignored when fitting (eyes, mouth). Repeatable.
--ellipse  face mask in TARGET image coords.

All box arguments are X Y W H. Origins must be non-negative and boxes must lie
wholly inside their frame; negative values are rejected rather than allowed to
wrap round the far edge of the array.
"""
import argparse, json, math, sys, os
import cv2, numpy as np

MIN_SKIN_PX = 500

def load(path):
    """Read in the STORED pixel frame. cv2 silently applies EXIF Orientation and
    GIMP's noninteractive loader does not, so an oriented JPEG would put every
    coordinate in this config into a frame GIMP never sees."""
    try:
        from PIL import Image
        o = Image.open(path).getexif().get(274, 1)
    except Exception:
        o = 1
    if o != 1:
        sys.exit(f'{path}: EXIF Orientation={o}. GIMP noninteractive ignores it and cv2 does not, '
                 f'so coordinates would not match. Normalise first:\n'
                 f'  magick "{path}" -auto-orient "{path}"')
    im = cv2.imread(path, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None: sys.exit(f'cannot read {path}')
    return im

def box_ok(x, y, w, h, W, H, what):
    if w <= 0 or h <= 0: sys.exit(f'{what}: width/height must be positive, got {w}x{h}')
    if x < 0 or y < 0:   sys.exit(f'{what}: origin must be non-negative, got {x},{y}')
    if x + w > W or y + h > H:
        sys.exit(f'{what}: {x},{y} {w}x{h} runs outside the {W}x{H} frame')

ap = argparse.ArgumentParser()
ap.add_argument('--target', required=True); ap.add_argument('--source', required=True)
ap.add_argument('--patch', nargs=4, type=int, required=True, metavar=('TX','TY','W','H'))
ap.add_argument('--guess', nargs=2, type=int, default=[0,0], metavar=('DX','DY'))
ap.add_argument('--exclude', nargs=4, type=int, action='append', default=[], metavar=('X','Y','W','H'))
ap.add_argument('--ellipse', nargs=4, type=int, required=True, metavar=('EX','EY','EW','EH'))
ap.add_argument('--feather', type=float, default=16.0)
ap.add_argument('--out', required=True); ap.add_argument('--cfg', required=True)
ap.add_argument('--xcf', default=None)
ap.add_argument('--quality', type=float, default=0.95, help='0 < q <= 1')
ap.add_argument('--min-cc', type=float, default=0.85, help='reject fits weaker than this')
ap.add_argument('--clip-frac', type=float, default=0.10)
a = ap.parse_args()

if not 0.0 < a.quality <= 1.0:
    sys.exit(f'--quality must be in (0,1], got {a.quality} (GIMP silently ignores out-of-range and uses 0.9)')

t, s = load(a.target), load(a.source)
tH, tW = t.shape[:2]; sH, sW = s.shape[:2]
TX,TY,W,H = a.patch
box_ok(TX,TY,W,H,tW,tH,'--patch (in target)')
SX,SY = TX+a.guess[0], TY+a.guess[1]
box_ok(SX,SY,W,H,sW,sH,'--patch + --guess (in source)')
EX,EY,EW,EH = a.ellipse
box_ok(EX,EY,EW,EH,tW,tH,'--ellipse (in target)')
for i,(x,y,w,h) in enumerate(a.exclude):
    box_ok(x,y,w,h,W,H,f'--exclude #{i+1} (patch-local)')

tg = cv2.cvtColor(t, cv2.COLOR_BGR2GRAY).astype(np.float32)/255.
sg = cv2.cvtColor(s, cv2.COLOR_BGR2GRAY).astype(np.float32)/255.
T = tg[TY:TY+H, TX:TX+W].copy(); S = sg[SY:SY+H, SX:SX+W].copy()

# Exclusions are authored in the TARGET patch frame, but cv2.findTransformECC's
# inputMask belongs to inputImage (= S, the source patch). Fit once to learn the
# residual, warp the mask into the source frame, then refit with it aligned.
maskT = np.full((H,W), 255, np.uint8)
for x,y,w,h in a.exclude: maskT[y:y+h, x:x+w] = 0

crit = (cv2.TERM_CRITERIA_EPS|cv2.TERM_CRITERIA_COUNT, 4000, 1e-9)
try:
    cc, Wm = cv2.findTransformECC(T, S, np.eye(2,3,dtype=np.float32),
                                  cv2.MOTION_AFFINE, crit, maskT, 5)
    maskS = cv2.warpAffine(maskT, Wm, (W,H), flags=cv2.INTER_NEAREST,
                           borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    if maskS.mean() < 20:
        sys.exit('exclusion boxes leave almost nothing to fit on; widen --patch or shrink --exclude')
    cc, Wm = cv2.findTransformECC(T, S, Wm.copy(), cv2.MOTION_AFFINE, crit, maskS, 5)
except cv2.error as e:
    sys.exit(f'ECC failed to converge: {e}')

if not np.isfinite(Wm).all(): sys.exit('ECC returned a non-finite matrix')
sx = math.hypot(Wm[0,0], Wm[1,0]); det = Wm[0,0]*Wm[1,1]-Wm[0,1]*Wm[1,0]
if sx < 1e-6 or det <= 0:
    sys.exit(f'degenerate transform (scaleX={sx:.4g}, det={det:.4g}); a reflection or collapse, not a face')
sy = det/sx
rot = math.degrees(math.atan2(Wm[1,0], Wm[0,0]))
shear = math.degrees(math.atan2(Wm[0,0]*Wm[0,1]+Wm[1,0]*Wm[1,1], sx*sx))
print(f'ECC cc={cc:.5f}  scaleX={sx:.4f} scaleY={sy:.4f} rot={rot:.3f}deg shear={shear:.3f}deg')
if cc < a.min_cc:
    sys.exit(f'correlation {cc:.4f} below --min-cc {a.min_cc}; refusing to emit a config. '
             f'Tighten --patch onto the head, or pass --min-cc to override deliberately.')
if not 0.5 <= sx <= 2.0 or not 0.5 <= sy <= 2.0:
    sys.exit(f'implausible scale ({sx:.3f},{sy:.3f}) for two frames of one scene')
if abs(shear) > 1.5 or abs(rot) > 2.0:
    print(f'WARNING: large shear/rotation, fit may be overfitting')

# target-image coords -> source-image coords
M = np.zeros((2,3)); M[:, :2] = Wm[:, :2]
M[:, 2] = [Wm[0,2]+SX-Wm[0,0]*TX-Wm[0,1]*TY, Wm[1,2]+SY-Wm[1,0]*TX-Wm[1,1]*TY]
Mf = M.astype(np.float32)
warp = cv2.warpAffine(s, Mf, (tW,tH), flags=cv2.INTER_LANCZOS4|cv2.WARP_INVERSE_MAP,
                      borderMode=cv2.BORDER_CONSTANT, borderValue=(0,0,0))
# Which target pixels are actually backed by real source pixels? GIMP's layer has
# nothing outside the source extent, so tone must not be fitted on invented edge pixels.
cover = cv2.warpAffine(np.full((sH,sW), 255, np.uint8), Mf, (tW,tH),
                       flags=cv2.INTER_NEAREST|cv2.WARP_INVERSE_MAP,
                       borderMode=cv2.BORDER_CONSTANT, borderValue=0) > 127

m = np.zeros((tH,tW), np.uint8)
cv2.ellipse(m, (EX+EW//2, EY+EH//2), (EW//2, EH//2), 0, 0, 360, 255, -1)
for x,y,w,h in a.exclude:                      # patch-local -> target-image, slice semantics
    m[TY+y:TY+y+h, TX+x:TX+x+w] = 0
base = (m > 0) & cover
if not base.any(): sys.exit('face ellipse has no overlap with the warped source; check --ellipse')

gt, gw = t[:,:,1].astype(float), warp[:,:,1].astype(float)
skin = base & (gt>130)&(gt<248)&(gw>130)&(gw<248)
n = int(skin.sum())
print(f'skin px for tonal match: {n}')
corr = {}
for i, ch in enumerate('BGR'):
    A = t[:,:,i][skin].astype(float); B = warp[:,:,i][skin].astype(float)
    clip = max((t[:,:,i][base] >= 250).mean(), (warp[:,:,i][base] >= 250).mean())
    if n < MIN_SKIN_PX or B.std() < 1.0:
        g, off = 1.0, (A.mean()-B.mean()) if n else 0.0
        print(f'{ch}: only {n} usable px (or flat source) -> offset-only {off:+.2f}')
    elif clip > a.clip_frac:
        g, off = 1.0, A.mean()-B.mean()
        print(f'{ch}: clipped {clip:.1%} -> offset-only {off:+.2f}')
    else:
        g = A.std()/B.std(); off = A.mean()-g*B.mean()
        g = min(2.0, max(0.5, g))
        print(f'{ch}: gain={g:.4f} off={off:+.2f}')
    if not (math.isfinite(g) and math.isfinite(off)):
        sys.exit(f'{ch}: tonal fit is not finite (gain={g}, offset={off}); refusing to emit')
    corr[ch] = (float(g), float(off)/255.0)

INV = np.linalg.inv(np.vstack([M, [0,0,1]]))      # source -> target, what GIMP applies
if not np.isfinite(INV).all(): sys.exit('transform is not invertible')
cfg = {'base': os.path.abspath(a.target), 'src': os.path.abspath(a.source),
       'matrix': [float(v) for v in INV.flatten()],
       'ellipse': list(a.ellipse), 'feather': a.feather,
       'corr': {k: list(corr[k]) for k in 'RGB'},
       'out': os.path.abspath(a.out),
       'xcf': os.path.abspath(a.xcf or (os.path.splitext(a.out)[0] + '.xcf')),
       'quality': a.quality}
with open(a.cfg,'w') as fh: json.dump(cfg, fh, indent=1, allow_nan=False)
print('wrote', a.cfg)
