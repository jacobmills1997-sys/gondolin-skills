"""darktable 5.6.1 iop param builders, sidecar writer with custom module order, and export.

Structs come from the release-5.6.1 source (src/iop/<module>.c). Every blob is length-checked,
because darktable-cli accepts a wrong-length blob, exits 0 and renders garbage. Lengths for
exposure v7 and sigmoid v3 are confirmed against blobs darktable itself wrote on this machine.
"""
import struct, binascii, base64, zlib, math, os, re, shutil, subprocess, fcntl, time, tempfile
import contextlib
from xml.sax.saxutils import quoteattr

# ---------------------------------------------------------------- process cap
# Every darktable-cli call goes through _slot(): at most DT_MAX_PROCS run at once across ALL
# Python processes (file locks in DT_SLOT_DIR), and none starts while MemAvailable is below
# DT_MIN_AVAIL_GB. At darktable's default resource level each process may take half of RAM
# before tiling; one needs 1.5-2 GB on a 50 MP DNG. 32 at once OOM-killed the terminal
# running this work on 2026-09-30 00:17.
MAX_PROCS = int(os.environ.get('DT_MAX_PROCS', '2'))
MIN_AVAIL_GB = float(os.environ.get('DT_MIN_AVAIL_GB', '6'))
SLOT_DIR = os.environ.get('DT_SLOT_DIR', os.path.join(
    os.environ.get('XDG_CACHE_HOME', os.path.expanduser('~/.cache')), 'filmgrain1', 'dtslots'))

def mem_available_gb():
    with open('/proc/meminfo') as fh:
        for line in fh:
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) / 1048576
    return float('inf')

@contextlib.contextmanager
def _slot():
    os.makedirs(SLOT_DIR, exist_ok=True)
    fh = None
    while fh is None:
        for i in range(MAX_PROCS):
            f = open(os.path.join(SLOT_DIR, f'slot{i}'), 'w')
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fh = f
                break
            except BlockingIOError:
                f.close()
        if fh is None:
            time.sleep(0.3)
    try:
        while mem_available_gb() < MIN_AVAIL_GB:
            time.sleep(1.0)
        yield
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()

# ---------------------------------------------------------------- codec
def enc(raw: bytes) -> str:
    comp = zlib.compress(raw, 9)
    if len(comp) < len(raw):
        return f'gz{min(99, max(1, len(raw) // len(comp) + 1)):02d}' + base64.b64encode(comp).decode()
    return binascii.hexlify(raw).decode()

def dec(blob: str) -> bytes:
    return zlib.decompress(base64.b64decode(blob[4:])) if blob.startswith('gz') \
        else binascii.unhexlify(blob)

SIZES = {('exposure', 7): 28, ('sigmoid', 3): 56, ('rgbcurve', 1): 516, ('grain', 2): 16,
         ('primaries', 1): 32, ('colorequal', 4): 128, ('colorbalancergb', 5): 132,
         ('hazeremoval', 3): 16, ('splittoning', 1): 24, ('vignette', 4): None, ('blurs', 1): 36, ('nlmeans', 2): 16, ('toneequal', 2): 72, ('sharpen', 1): 12, ('colorzones', 5): 520}

def _chk(name, v, lo, hi):
    if not (isinstance(v, (int, float)) and math.isfinite(v)):
        raise ValueError(f'{name} must be finite, got {v!r}')
    if not lo <= v <= hi:
        raise ValueError(f'{name}={v} outside darktable range [{lo}, {hi}]')
    return v

def mod(op, ver, raw, enabled=1, name='', prio=0, opacity=None, blend_cst=4, mask_L=None, blend_mode=None,
        mask_C=None):
    """opacity (0-100) blends the module uniformly over its input; blend_cst 4 is RGB scene
    (develop/blend.h), right for scene-referred modules."""
    want = SIZES.get((op, ver))
    if want is not None and len(raw) != want:
        raise ValueError(f'{op} v{ver}: packed {len(raw)} bytes, darktable 5.6.1 expects {want}')
    if any(c in name for c in '"&<'):
        raise ValueError(f'multi_name {name!r} must be XML-attribute safe')
    m = dict(op=op, v=ver, p=enc(raw), en=int(bool(enabled)), name=name, prio=int(prio))
    if opacity is not None or mask_L is not None or blend_mode is not None or mask_C is not None:
        m['blend'] = blend_params(100.0 if opacity is None else opacity, blend_cst, mask_L,
                                  BLEND_NORMAL if blend_mode is None else blend_mode, mask_C=mask_C)
    return m

BLEND_NORMAL, BLEND_LIGHTEN, BLEND_DARKEN = 0x18, 0x02, 0x03       # develop/blend.h
LAB_C_SCALE = 128.0 * math.sqrt(2.0)   # develop/blends/blendif_lab.c: C is compared as C / (128 sqrt 2)
def blend_params(opacity=100.0, cst=4, mask_L=None, mode=BLEND_NORMAL, mask_C=None):
    """darktable's default blend blob (v14, 420 bytes) with a uniform or parametric mask.
    Offsets from dt_develop_blend_params_t: mask_mode @0 (1 = on, +4 = parametric), blend_cst @4
    (2 = Lab, 4 = RGB scene), opacity @16, blendif channel bitmask @28, blendif_parameters
    @68 (4 floats per channel). mask_L = (off_lo, on_lo, on_hi, off_hi) on Lab L_in / 100:
    a trapezoid, 0 below off_lo, full between on_lo and on_hi, 0 above off_hi (develop/blend.c).
    mask_C = the same trapezoid on Lab chroma C_in (channel 8, parameters @196), given in C* units
    and scaled here; it needs cst=2 (Lab blending).
    The default blob has mask_mode 0, which ignores all of this."""
    _chk('opacity', opacity, 0, 100)
    raw = bytearray(dec(BLEND_P))
    if len(raw) != 420: raise RuntimeError('blend params changed size: re-derive offsets')
    mode_bits, bits = 1, 0
    if mask_L is not None:
        if len(mask_L) != 4 or list(mask_L) != sorted(mask_L): raise ValueError('mask_L must be 4 ascending values')
        bits |= 1 << 0                                          # DEVELOP_BLENDIF_L_in
        struct.pack_into('<4f', raw, 68, *[float(v) for v in mask_L])
    if mask_C is not None:
        if cst != 2: raise ValueError('mask_C is a Lab channel: use cst=2 (Lab blending)')
        if len(mask_C) != 4 or list(mask_C) != sorted(mask_C): raise ValueError('mask_C must be 4 ascending values')
        bits |= 1 << 8                                          # DEVELOP_BLENDIF_C_in
        struct.pack_into('<4f', raw, 68 + 16 * 8, *[float(v) / LAB_C_SCALE for v in mask_C])
    if bits:
        mode_bits |= 4                                          # parametric mask on
        struct.pack_into('<I', raw, 28, bits)
    struct.pack_into('<iii', raw, 0, mode_bits, cst, int(mode))
    struct.pack_into('<f', raw, 16, float(opacity))
    return enc(bytes(raw))

def blurs(radius=4, type=2, **kw):
    """blurs v1; type 2 = gaussian, sigma = (radius - 1) / (2 sqrt 2) px at full resolution."""
    _chk('radius', radius, 4, 256)
    return mod('blurs', 1, struct.pack('<iiiffffff', int(type), int(radius), 5, 1.0, 1.0, 0.0,
                                         0.0, 0.0, 0.0), **kw)

# ---------------------------------------------------------------- builders
def exposure(ev=0.0, black=0.0, compensate_bias=False, compensate_hilite=False, **kw):
    _chk('ev', ev, -18, 18); _chk('black', black, -1, 1)
    return mod('exposure', 7, struct.pack('<iffffii', 0, black, ev, 50.0, -4.0,
                                          int(compensate_bias), int(compensate_hilite)), **kw)

def sigmoid(contrast=1.5, skew=0.0, white=100.0, black=0.0152, per_channel=True,
            hue_preservation=100.0, insets=(0, 0, 0), rotations=(0, 0, 0), purity=0.0,
            base_primaries=0, **kw):
    _chk('contrast', contrast, 0.1, 10); _chk('skew', skew, -1, 1)
    _chk('white', white, 20, 1600); _chk('black', black, 0, 15)
    _chk('hue_preservation', hue_preservation, 0, 100); _chk('purity', purity, 0, 1)
    for i in insets: _chk('inset', i, 0, 0.99)
    for r in rotations: _chk('rotation', r, -0.4, 0.4)
    raw = struct.pack('<4fi8fi', contrast, skew, white, black, 0 if per_channel else 1,
                      hue_preservation, insets[0], rotations[0], insets[1], rotations[1],
                      insets[2], rotations[2], purity, int(base_primaries))
    return mod('sigmoid', 3, raw, **kw)

CUBIC_SPLINE, CATMULL_ROM, MONOTONE_HERMITE = 0, 1, 2
def rgbcurve(curves, independent=True, ctype=MONOTONE_HERMITE, compensate_middle_grey=False,
             preserve_colors=0, **kw):
    """curves: 3 lists (R, G, B) of (x, y) in the module's linear 0..1 domain, 2..20 nodes each.
    With independent=False only curves[0] is used, as the linked RGB curve."""
    if len(curves) != 3: raise ValueError('need three node lists')
    vals, counts = [], []
    for c in curves:
        if not 2 <= len(c) <= 20: raise ValueError(f'{len(c)} nodes; rgbcurve takes 2..20')
        xs = [p[0] for p in c]
        if any(b <= a for a, b in zip(xs, xs[1:])): raise ValueError('node x must increase')
        for x, y in c: _chk('node x', x, 0, 1); _chk('node y', y, 0, 1)
        pad = list(c) + [(0.0, 0.0)] * (20 - len(c))
        for x, y in pad: vals += [x, y]
        counts.append(len(c))
    raw = struct.pack('<120f', *vals) + struct.pack('<3i', *counts) + \
        struct.pack('<3i', ctype, ctype, ctype) + \
        struct.pack('<3i', 1 if independent else 0, int(compensate_middle_grey), preserve_colors)
    return mod('rgbcurve', 1, raw, **kw)

GRAIN_SCALE_FACTOR = 213.2
def grain(iso=1600.0, strength=25.0, midtones_bias=100.0, channel=2, **kw):
    """iso is the GUI 'coarseness' value; the stored param is iso / 213.2."""
    _chk('iso', iso, 20, 6400); _chk('strength', strength, 0, 100)
    _chk('midtones_bias', midtones_bias, 0, 100)
    return mod('grain', 2, struct.pack('<ifff', channel, iso / GRAIN_SCALE_FACTOR, strength,
                                       midtones_bias), **kw)

def primaries(tint_hue=0.0, tint_purity=0.0, red_hue=0.0, red_purity=1.0, green_hue=0.0,
              green_purity=1.0, blue_hue=0.0, blue_purity=1.0, **kw):
    """hues in radians (the GUI shows degrees); purity 1.0 = unchanged."""
    for n, v in (('tint_hue', tint_hue), ('red_hue', red_hue), ('green_hue', green_hue),
                 ('blue_hue', blue_hue)): _chk(n, v, -math.pi, math.pi)
    _chk('tint_purity', tint_purity, 0, 0.99)
    for n, v in (('red_purity', red_purity), ('green_purity', green_purity),
                 ('blue_purity', blue_purity)): _chk(n, v, 0.01, 5)
    return mod('primaries', 1, struct.pack('<8f', tint_hue, tint_purity, red_hue, red_purity,
                                           green_hue, green_purity, blue_hue, blue_purity), **kw)

CE_NODES = ['red', 'orange', 'yellow', 'green', 'cyan', 'blue', 'lavender', 'magenta']
def colorequal(sat=None, hue=None, bright=None, threshold=0.1, smoothing_hue=1.0, contrast=0.0,
               white_level=1.0, chroma_size=1.5, param_size=1.0, use_filter=True, hue_shift=0.0, **kw):
    """sat/bright: dict node -> multiplier (1 = unchanged, 0..2). hue: dict node -> degrees."""
    sat, hue, bright = sat or {}, hue or {}, bright or {}
    for d in (sat, hue, bright):
        bad = set(d) - set(CE_NODES)
        if bad: raise KeyError(f'unknown colorequal nodes {sorted(bad)}')
    S = [_chk('sat_' + n, float(sat.get(n, 1.0)), 0, 2) for n in CE_NODES]
    H = [_chk('hue_' + n, float(hue.get(n, 0.0)), -180, 180) for n in CE_NODES]
    B = [_chk('bright_' + n, float(bright.get(n, 1.0)), 0, 2) for n in CE_NODES]
    _chk('threshold', threshold, 0, 0.3); _chk('smoothing_hue', smoothing_hue, 0.05, 2)
    _chk('contrast', contrast, -1, 1); _chk('white_level', white_level, -2, 16)
    _chk('chroma_size', chroma_size, 1, 10); _chk('param_size', param_size, 1, 128)
    _chk('hue_shift', hue_shift, -23, 23)
    raw = struct.pack('<6fi', threshold, smoothing_hue, contrast, white_level, chroma_size,
                      param_size, int(use_filter)) + struct.pack('<24f', *S, *H, *B) + \
        struct.pack('<f', hue_shift)
    return mod('colorequal', 4, raw, **kw)

CB_FIELDS = ['shadows_Y', 'shadows_C', 'shadows_H', 'midtones_Y', 'midtones_C', 'midtones_H',
             'highlights_Y', 'highlights_C', 'highlights_H', 'global_Y', 'global_C', 'global_H',
             'shadows_weight', 'white_fulcrum', 'highlights_weight', 'chroma_shadows',
             'chroma_highlights', 'chroma_global', 'chroma_midtones', 'saturation_global',
             'saturation_highlights', 'saturation_midtones', 'saturation_shadows', 'hue_angle',
             'brilliance_global', 'brilliance_highlights', 'brilliance_midtones',
             'brilliance_shadows', 'mask_grey_fulcrum', 'vibrance', 'grey_fulcrum', 'contrast']
CB_DEFAULTS = {'shadows_weight': 1.0, 'highlights_weight': 1.0, 'mask_grey_fulcrum': 0.1845,
               'grey_fulcrum': 0.1845}
CB_RANGES = {'_H': (0.0, 360.0), 'hue_angle': (-180., 180.), 'white_fulcrum': (-16., 16.),
             'shadows_weight': (0., 3.), 'highlights_weight': (0., 3.),
             'mask_grey_fulcrum': (0., 1.), 'grey_fulcrum': (0., 1.)}
def colorbalancergb(saturation_formula=1, name='', prio=0, enabled=1, blend_cst=4, mask_C=None, **kw):
    bad = set(kw) - set(CB_FIELDS)
    if bad: raise KeyError(f'unknown colorbalancergb fields: {sorted(bad)}')
    vals = []
    for f in CB_FIELDS:
        v = float(kw.get(f, CB_DEFAULTS.get(f, 0.0)))
        lo, hi = CB_RANGES.get(f) or CB_RANGES.get(f[-2:]) or (-1.0, 1.0)
        vals.append(_chk(f, v, lo, hi))
    return mod('colorbalancergb', 5, struct.pack('<32fi', *vals, saturation_formula),
               name=name, prio=prio, enabled=enabled, blend_cst=blend_cst, mask_C=mask_C)

def nlmeans(radius=2.0, strength=50.0, luma=0.0, chroma=1.0, **kw):
    """astrophoto denoise (non-local means, Lab). luma 0 / chroma 1 = colour noise only."""
    _chk('radius', radius, 0, 10); _chk('strength', strength, 0, 100000)
    _chk('luma', luma, 0, 1); _chk('chroma', chroma, 0, 1)
    return mod('nlmeans', 2, struct.pack('<4f', radius, strength, luma, chroma), **kw)

TE_BANDS = ['noise', 'ultra_deep_blacks', 'deep_blacks', 'blacks', 'shadows', 'midtones',
            'highlights', 'whites', 'speculars']      # -8 .. 0 EV below display white
def toneequal(bands=(0,) * 9, blending=5.0, smoothing=math.sqrt(2.0), feathering=1.0,
              quantization=0.0, contrast_boost=0.0, exposure_boost=0.0, details=4, method=4,
              iterations=1, **kw):
    """tone equalizer v2: exposure gain (EV) per luminance band, applied through an edge-aware
    mask (details 4 = EIGF, method 4 = RGB euclidean norm: darktable's defaults)."""
    if len(bands) != 9: raise ValueError('toneequal takes 9 band gains, -8 EV .. 0 EV')
    for n, v in zip(TE_BANDS, bands): _chk(n, v, -2, 2)
    _chk('blending', blending, 0.01, 100); _chk('feathering', feathering, 0.01, 10000)
    raw = struct.pack('<15f3i', *bands, blending, smoothing, feathering, quantization,
                      contrast_boost, exposure_boost, int(details), int(method), int(iterations))
    return mod('toneequal', 2, raw, **kw)

def sharpen(radius=2.0, amount=0.5, threshold=0.5, **kw):
    """sharpen v1 (unsharp mask on Lab L)."""
    _chk('radius', radius, 0, 99); _chk('amount', amount, 0, 2); _chk('threshold', threshold, 0, 100)
    return mod('sharpen', 1, struct.pack('<3f', radius, amount, threshold), **kw)

def colorzones(L=None, C=None, h=None, curve_type=CATMULL_ROM, strength=0.0, **kw):
    """color zones v5, selected by Lab hue (display-referred, after the tone curve in v5.0 order).
    L, C, h: lists of (x, y) nodes, x = Lab hue / 360 (periodic), y = 0.5 for no change.
    Per pixel (colorzones.c process_v3): L *= 2^(4 (y_L - 0.5)); C *= 2 y_C; hue += (y_h - 0.5) turns;
    L and hue changes fade out for low chroma by (1 - C/128)^2, chroma changes do not."""
    curves = []
    for nodes in (L, C, h):
        nodes = sorted(nodes) if nodes else [(0.25, 0.5), (0.75, 0.5)]
        if not 2 <= len(nodes) <= 20: raise ValueError('colorzones takes 2..20 nodes per curve')
        for x, y in nodes: _chk('node x', x, 0, 1); _chk('node y', y, 0, 1)
        curves.append(nodes)
    vals, counts = [], []
    for nodes in curves:
        pad = list(nodes) + [(0.0, 0.0)] * (20 - len(nodes))
        for x, y in pad: vals += [x, y]
        counts.append(len(nodes))
    raw = struct.pack('<i', 2) + struct.pack('<120f', *vals) + struct.pack('<3i', *counts) + \
        struct.pack('<3i', curve_type, curve_type, curve_type) + struct.pack('<fii', strength, 0, 1)
    return mod('colorzones', 5, raw, **kw)

def hazeremoval(strength=0.2, distance=0.2, adaptive=True, **kw):
    _chk('strength', strength, -1, 1); _chk('distance', distance, 0, 1)
    return mod('hazeremoval', 3, struct.pack('<ffii', strength, distance, 0, int(adaptive)), **kw)

# ---------------------------------------------------------------- module order
_here = os.path.dirname(os.path.abspath(__file__))
def v50_order():
    import ast
    txt = open(os.path.join(_here, 'v50_order.txt')).read().split('\n', 1)[1]
    return ast.literal_eval(txt)

def custom_order(after=None, instances=None, placed=None):
    """after: {op: anchor_op} moves op to sit immediately after anchor_op.
    instances: {op: n} adds instances 1..n-1 right after instance 0.
    Returns the serialized darktable iop_order_list ('op,instance,op,instance,...')."""
    order = [(op, 0) for op in v50_order()]
    for op, anchor in (after or {}).items():
        order.remove((op, 0))
        i = order.index((anchor, 0))
        order.insert(i + 1, (op, 0))
    for op, n in (instances or {}).items():
        i = order.index((op, 0))
        for k in range(1, n):
            order.insert(i + k, (op, k))
    for op, k, anchor in (placed or []):          # extra instance k of op, right after anchor (op, 0)
        order.insert(order.index((anchor, 0)) + 1, (op, k))
    return ','.join(f'{op},{k}' for op, k in order)

# ---------------------------------------------------------------- sidecars
BLEND_V = 14
BLEND_P = 'gz10eJxjYIAACQYYOOHEgAZY0QUYGBgYsYgxMDTYQ/BI5VMX/P///z+IBgBqch0F'
ANCHOR = '    </rdf:Seq>\n   </darktable:history>'

def make_base(img, workdir, cfgdir):
    """Copy img into workdir (reflink when possible) and let darktable write its own default
    sidecar and a no-edit render. Returns (image_copy, base_xmp, probe_jpg)."""
    os.makedirs(workdir, exist_ok=True)
    dst = os.path.join(workdir, os.path.basename(img))
    if os.path.abspath(os.path.dirname(img)) == os.path.abspath(workdir):
        raise ValueError('workdir must not be the image\'s own directory')
    if not os.path.exists(dst):
        r = subprocess.run(['cp', '--reflink=auto', img, dst])
        if r.returncode: shutil.copy2(img, dst)
    base, probe, gen = dst + '.base.xmp', dst + '.probe.jpg', dst + '.xmp'
    # one builder per image: parallel sweeps otherwise race on the same sidecar
    with open(dst + '.lock', 'w') as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        if not (os.path.exists(base) and os.path.exists(probe)):
            if os.path.exists(gen): os.remove(gen)
            os.makedirs(cfgdir, exist_ok=True)
            tmpcfg = tempfile.mkdtemp(prefix='base_', dir=cfgdir)   # private: see export()
            lib = os.path.join(tmpcfg, 'lib.db')
            with _slot():
                r = subprocess.run(['darktable-cli', dst, probe, '--width', '1600', '--height', '1600',
                                    '--core', '--configdir', tmpcfg, '--library', lib,
                                    '--conf', 'write_sidecar_files=TRUE'],
                                   capture_output=True, text=True, timeout=900)
            shutil.rmtree(tmpcfg, ignore_errors=True)
            if not os.path.exists(gen) or not os.path.exists(probe):
                raise RuntimeError('darktable wrote no sidecar/probe:\n' + r.stdout[-1500:] + r.stderr[-1500:])
            shutil.move(gen, base)
    return dst, base, probe

def write_xmp(base_xmp, mods, out_xmp, iop_order_list=None):
    if os.path.abspath(base_xmp) == os.path.abspath(out_xmp):
        raise ValueError('refusing to overwrite the pristine base sidecar')
    s = open(base_xmp).read()
    m = re.search(r'darktable:history_end="(\d+)"', s)
    if not m: raise RuntimeError(f'no history_end in {base_xmp}')
    n = int(m.group(1))
    if s.count(ANCHOR) != 1:
        raise RuntimeError(f'history anchor found {s.count(ANCHOR)} times (expected 1)')
    items = []
    for i, md in enumerate(mods):
        items.append(f'''     <rdf:li
      darktable:num="{n + i}"
      darktable:operation="{md['op']}"
      darktable:enabled="{md['en']}"
      darktable:modversion="{md['v']}"
      darktable:params="{md['p']}"
      darktable:multi_name={quoteattr(md.get('name', ''))}
      darktable:multi_name_hand_edited="{1 if md.get('name') else 0}"
      darktable:multi_priority="{md.get('prio', 0)}"
      darktable:blendop_version="{BLEND_V}"
      darktable:blendop_params="{md.get('blend', BLEND_P)}"/>''')
    out = s.replace(ANCHOR, '\n'.join(items) + '\n' + ANCHOR, 1)
    out = re.sub(r'darktable:history_end="\d+"', f'darktable:history_end="{n + len(mods)}"', out)
    out = re.sub(r'\s*darktable:history_(basic|current|auto)_hash="[^"]*"', '', out)
    if iop_order_list:
        if 'darktable:iop_order_list=' in out:
            out = re.sub(r'darktable:iop_order_list="[^"]*"',
                         f'darktable:iop_order_list="{iop_order_list}"', out)
        out = re.sub(r'darktable:iop_order_version="\d+"',
                     f'darktable:iop_order_version="0"\n   darktable:iop_order_list="{iop_order_list}"',
                     out, count=1)
    with open(out_xmp, 'w') as fh:
        fh.write(out)
    if len(re.findall(r'darktable:operation="', out)) != len(re.findall(r'darktable:operation="', s)) + len(mods):
        raise RuntimeError('operation count mismatch after injection')
    return out_xmp

# darktable 5.6.1 prints its pipeline diagnostics to STDOUT and exits 0 (common/darktable.c); scan both streams.
BAD_OUTPUT = ('cannot get iop-order', 'legacy', 'corrupt', 'not supported', 'failed', 'version mismatch',
              'is not installed')
def export(img, xmp, out, cfgdir, width=0, height=0, quality=95, conf=(), check_against=None,
           strip_metadata=False, hq=True):
    """hq=False processes at the output size instead of full resolution then downscaling:
    far faster and lighter, for low-resolution probes only (grain and local contrast change)."""
    if os.path.exists(out): os.remove(out)
    # One configdir per darktable process: concurrent runs sharing one die on the data.db lock
    # ("can't acquire database lock, aborting") even with --library :memory:.
    os.makedirs(cfgdir, exist_ok=True)
    with _slot():   # temp dir made inside the slot, so queued threads leave nothing behind if killed
        run = tempfile.mkdtemp(prefix='run_', dir=cfgdir)
        try:
            return _export(img, xmp, out, run, width, height, quality, conf, check_against,
                           strip_metadata, hq)
        finally:
            shutil.rmtree(run, ignore_errors=True)

def _export(img, xmp, out, cfgdir, width, height, quality, conf, check_against, strip_metadata, hq):
    cmd = ['darktable-cli', img, xmp, out]
    if width: cmd += ['--width', str(width)]
    if height: cmd += ['--height', str(height)]
    if not hq: cmd += ['--hq', 'false']
    cmd += ['--core', '--configdir', cfgdir, '--library', ':memory:',
            '--conf', f'plugins/imageio/format/jpeg/quality={quality}']
    if strip_metadata:
        # no exif (so no GPS) and no darktable history in the exported file
        cmd += ['--conf', 'plugins/lighttable/export/metadata_flags=0']
    for c in conf: cmd += ['--conf', c]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode != 0 or not os.path.exists(out):
        raise RuntimeError(f'darktable-cli failed ({r.returncode}):\n{r.stdout[-1500:]}{r.stderr[-1500:]}')
    low = ((r.stdout or '') + (r.stderr or '')).lower()
    for bad in BAD_OUTPUT:
        if bad in low:
            raise RuntimeError(f'darktable reported "{bad}" while exiting 0:\n{r.stdout[-1500:]}{r.stderr[-1500:]}')
    if check_against:
        import cv2, numpy as np
        a, b = cv2.imread(out), cv2.imread(check_against)
        if a is not None and b is not None and a.shape == b.shape:
            if float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean()) < 0.5:
                raise RuntimeError('export is pixel-identical to the reference render: the stack did NOT apply')
    return out

# ---------------------------------------------------------------- working profile
COLORSPACE = {'lin_rec2020': 4, 'lin_rec709': 3, 'prophoto': 21, 'srgb': 1}
def colorin_workprofile(base_xmp, work='prophoto'):
    """Override the pipeline working profile by re-emitting darktable's own colorin blob from
    the base sidecar with type_work changed (struct: type, filename[512], intent, normalize,
    blue_mapping, type_work @528, filename_work[512]; 1044 bytes in 5.6.1)."""
    s = open(base_xmp).read()
    m = re.search(r'darktable:operation="colorin"\s+darktable:enabled="1"\s+'
                  r'darktable:modversion="(\d+)"\s+darktable:params="([^"]*)"', s)
    if not m: raise RuntimeError('no colorin entry in base sidecar')
    ver, raw = int(m.group(1)), bytearray(dec(m.group(2)))
    if ver != 7 or len(raw) != 1044:
        raise RuntimeError(f'colorin v{ver} with {len(raw)} bytes: struct changed, re-derive offsets')
    struct.pack_into('<i', raw, 528, COLORSPACE[work])
    raw[532:1044] = b'\0' * 512
    return dict(op='colorin', v=7, p=enc(bytes(raw)), en=1, name='', prio=0)

# ---------------------------------------------------------------- white balance (colour calibration)
def colorcal_read(base_xmp):
    """darktable's own channelmixerrgb (colour calibration) v3 blob from a base sidecar:
    (raw, illuminant, x, y, temperature). Struct: 24 floats, 6 ints, illuminant @120, illum_fluo,
    illum_led, adaptation, x @136, y @140, temperature @144, gamut, clip, version; 160 bytes."""
    s = open(base_xmp).read()
    m = re.search(r'darktable:operation="channelmixerrgb"\s+darktable:enabled="1"\s+'
                  r'darktable:modversion="(\d+)"\s+darktable:params="([^"]*)"', s)
    if not m: raise RuntimeError('no enabled channelmixerrgb in base sidecar')
    ver, raw = int(m.group(1)), dec(m.group(2))
    if ver != 3 or len(raw) != 160:
        raise RuntimeError(f'channelmixerrgb v{ver} with {len(raw)} bytes: struct changed, re-derive offsets')
    ill, = struct.unpack_from('<i', raw, 120); x, y, t = struct.unpack_from('<3f', raw, 136)
    return raw, ill, x, y, t

def _xy_daylight(t):          # common/illuminants.h CCT_to_xy_daylight, valid 4000-25000 K
    if 4000.0 <= t <= 7000.0: x = ((-4.6070e9 / t + 2.9678e6) / t + 0.09911e3) / t + 0.244063
    elif 7000.0 < t <= 25000.0: x = ((-2.0064e9 / t + 1.9018e6) / t + 0.24748e3) / t + 0.237040
    else: return 0.0, 0.0
    return x, (-3.0 * x + 2.87) * x - 0.275

def _xy_blackbody(t):         # common/illuminants.h CCT_to_xy_blackbody, valid 1667-25000 K
    if 1667.0 <= t <= 4000.0: x = ((-0.2661239e9 / t - 0.2343589e6) / t + 0.8776956e3) / t + 0.179910
    elif 4000.0 < t <= 25000.0: x = ((-3.0258469e9 / t + 2.1070379e6) / t + 0.2226347e3) / t + 0.240390
    else: return 0.0, 0.0
    if t <= 2222.0: y = ((-1.1063814 * x - 1.34811020) * x + 2.18555832) * x - 0.20219683
    elif t <= 4000.0: y = ((-0.9549476 * x - 1.37418593) * x + 2.09137015) * x - 0.16748867
    else: y = ((3.0817580 * x - 5.87338670) * x + 3.75112997) * x - 0.37001483
    return x, y

def illuminant_xy(ill, x, y, t):
    """The x/y darktable 5.6.1 applies for a colour calibration illuminant (illuminants.h,
    illuminant_to_xy): daylight (2) uses the daylight locus, falling back to black body outside
    4000-25000 K; black body (6) the Planckian locus; custom (7) and others the stored x/y."""
    if ill == 2:
        xx, yy = _xy_daylight(t)
        if xx and yy: return xx, yy
        ill = 6
    if ill == 6:
        xx, yy = _xy_blackbody(t)
        if xx and yy: return xx, yy
    return x, y

def colorcal_custom(base_xmp, x, y):
    """Colour calibration with a custom illuminant x/y (type 7), everything else as darktable set it."""
    raw = bytearray(colorcal_read(base_xmp)[0])
    struct.pack_into('<i', raw, 120, 7); struct.pack_into('<2f', raw, 136, float(x), float(y))
    return dict(op='channelmixerrgb', v=3, p=enc(bytes(raw)), en=1, name='', prio=0)
