#!/usr/bin/env python3
"""Apply the Filmgrain_1 look to raw files with darktable-cli.

Usage:
  apply.py RAW [RAW ...] --out DIR [--ev auto|EV] [--width PX] [--jobs 2] [--workdir DIR]
           [--params '{"contrast": 1.4}'] [--keep-xmp]

For each raw: copy it into a scratch workdir (never touching the original folder), let
darktable write its own default sidecar, pick exposure (auto: faces first, else highlights),
build the stack sized for the export, and export a JPEG. --width 0 (the default) exports full
resolution; a smaller width sets grain for that output size.
Raw files only: the stack includes a scene-referred tone mapper (sigmoid), wrong for JPEGs.
"""
import os, sys, json, argparse, subprocess, tempfile, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dt56, filmgrain1

JPEG_EXT = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.webp'}

def dims(path):
    out = subprocess.run(['magick', 'identify', '-format', '%w %h', path + '[0]'],
                         capture_output=True, text=True, check=True).stdout.split()
    return int(out[0]), int(out[1])

def parse_wb(spec):
    """'asshot' -> None; 'auto[:S]' -> (None, S); 'X,Y[,R][:S]' -> ((X, Y, R), S). X, Y, R are fractions
    of the frame (R of the short side); S is the strength toward neutral, 0-1 (default 0.5)."""
    if spec in (None, '', 'asshot'): return None
    body, _, st = spec.partition(':'); strength = float(st) if st else 0.5
    if not 0.0 <= strength <= 1.0: raise ValueError('--wb strength must be 0-1')
    if body == 'auto': return None, strength
    v = [float(t) for t in body.split(',')]
    if len(v) not in (2, 3) or not all(0.0 <= t <= 1.0 for t in v): raise ValueError('--wb X,Y[,R] takes fractions 0-1')
    return (v[0], v[1], v[2] if len(v) == 3 else 0.005), strength

def one(raw, a, params):
    if os.path.splitext(raw)[1].lower() in JPEG_EXT:
        raise ValueError(f'{raw}: Filmgrain_1 takes raw files (see the skill: JPEG is untested)')
    stem = os.path.splitext(os.path.basename(raw))[0]
    work = os.path.join(a.workdir, stem)
    cfg = os.path.join(a.workdir, '_cfg')
    img, base, probe = dt56.make_base(os.path.abspath(raw), work, cfg)
    w, h = dims(raw)
    short = min(w, h)
    if a.width:                         # grain is set for the size actually exported
        short = round(short * min(1.0, a.width / max(w, h)))
    p = dict(params); p['short_side'] = short; p['full_short_side'] = min(w, h)
    info = {}
    wb = parse_wb(a.wb)
    if wb is not None:                  # per-photo white balance first: exposure is judged on the balanced render
        neutral, strength = wb
        p['wb_xy'], wb_info = filmgrain1.auto_wb(img, base, cfg, neutral=neutral, strength=strength, probe=probe,
                                                workdir=work, debug_png=os.path.join(a.out, stem + '.wb.png'))
        info_wb = wb_info
    if a.ev == 'auto':
        p['ev'], info = filmgrain1.auto_ev(img, base, cfg, p, probe=probe)
        if 'shadow_lift' in info: p['shadow_lift'] = info['shadow_lift']   # shaded-face rescue
        if 'highlight_hold' in info: p['highlight_hold'] = info['highlight_hold']   # landscapes: snow detail
    else:
        p['ev'] = float(a.ev)
    if wb is not None: info['wb'] = info_wb
    mods, order = filmgrain1.stack(base, p)
    xmp = os.path.join(a.out, stem + '.xmp') if a.keep_xmp else os.path.join(work, stem + '.look.xmp')
    dt56.write_xmp(base, mods, xmp, iop_order_list=order)
    out = os.path.join(a.out, stem + '.jpg')
    dt56.export(img, xmp, out, cfg, width=a.width, height=a.width, quality=a.quality,
                check_against=None, strip_metadata=a.strip)
    return stem, p['ev'], info, short

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('raws', nargs='+')
    ap.add_argument('--out', required=True)
    ap.add_argument('--ev', default='auto', help="'auto' or exposure in EV (darktable's default is 0.7)")
    ap.add_argument('--wb', default='asshot', help="white balance: 'asshot' (darktable's default), 'X,Y[,R][:S]' a neutral in the main light as frame fractions with strength S (default 0.5), or 'auto[:S]' (experimental; writes OUT/<name>.wb.png to review)")
    ap.add_argument('--width', type=int, default=0, help='max output size in px; 0 = full resolution')
    ap.add_argument('--quality', type=int, default=95)
    ap.add_argument('--params', default='{}', help='JSON overrides of filmgrain1.DEFAULTS')
    ap.add_argument('--jobs', type=int, default=2, help='images in parallel; darktable is capped machine-wide anyway')
    ap.add_argument('--workdir', default='', help='scratch dir (default: OUT/.filmgrain1_work; not /tmp, which is RAM on Fedora)')
    ap.add_argument('--keep-xmp', action='store_true', help='also write the sidecar next to each JPEG')
    ap.add_argument('--strip', action='store_true', help='strip metadata (EXIF incl. GPS) from the JPEGs')
    ap.add_argument('--keep-work', action='store_true', help='keep the scratch workdir (raw copies, base sidecars)')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    own_workdir = not a.workdir
    a.workdir = a.workdir or os.path.join(a.out, '.filmgrain1_work')
    os.makedirs(a.workdir, exist_ok=True)
    params = json.loads(a.params)
    unknown = set(params) - set(filmgrain1.DEFAULTS)
    if unknown:
        sys.exit(f'unknown params: {sorted(unknown)}')
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for stem, ev, info, short in ex.map(lambda r: one(r, a, params), a.raws):
            print(f'{stem}: ev {ev:+.2f} {info if info else ""} grain sized for short side {short}', flush=True)
    if own_workdir and not a.keep_work:
        import shutil
        shutil.rmtree(a.workdir, ignore_errors=True)
    else:
        print(f'workdir: {a.workdir}')
