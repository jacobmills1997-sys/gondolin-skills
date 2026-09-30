"""darktable iop param builders.

modversions are verified against the INSTALLED darktable's shipped styles
(/usr/share/darktable/styles), not GitHub master, which runs ahead of the release.
Every blob is length-checked: darktable-cli accepts a wrong-length parameter blob,
exits 0, and renders garbage, so the length assertion is the only cheap guard.
"""
import struct, binascii, base64, zlib, math

# (operation, modversion) -> exact byte length, from blobs decoded out of the installed styles
SIZES = {('exposure',6):24, ('sharpen',1):12, ('bilat',3):20, ('colorbalancergb',5):132}

def _enc(raw: bytes) -> str:
    comp = zlib.compress(raw, 9)
    if len(comp) < len(raw):
        return f'gz{min(99,max(1,len(raw)//len(comp)+1)):02d}' + base64.b64encode(comp).decode()
    return binascii.hexlify(raw).decode()

def _dec(blob: str) -> bytes:
    return zlib.decompress(base64.b64decode(blob[4:])) if blob.startswith('gz') \
           else binascii.unhexlify(blob)

def _finite(**kw):
    for k,v in kw.items():
        if not math.isfinite(v):
            raise ValueError(f'{k} must be finite, got {v}')

def _rng(name, v, lo, hi):
    if not lo <= v <= hi:
        raise ValueError(f'{name}={v} outside darktable range [{lo}, {hi}]')
    return v

def mod(op, ver, raw, enabled=1, name=''):
    want = SIZES.get((op, ver))
    if want is not None and len(raw) != want:
        raise ValueError(f'{op} v{ver}: packed {len(raw)} bytes, darktable expects {want}. '
                         f'A wrong length renders garbage while darktable-cli still exits 0.')
    if '"' in name or '&' in name or '<' in name:
        raise ValueError(f'multi_name {name!r} must be XML-attribute safe')
    return dict(op=op, v=ver, p=_enc(raw), en=int(bool(enabled)), name=name)

def exposure(ev=0.0, black=-0.000244140625):
    _finite(ev=ev, black=black)
    _rng('ev', ev, -18.0, 18.0); _rng('black', black, -1.0, 1.0)
    return mod('exposure', 6, struct.pack('<iffffi', 0, black, ev, 50.0, -4.0, 1))

def sharpen(radius=2.0, amount=0.5, threshold=0.5):
    _finite(radius=radius, amount=amount, threshold=threshold)
    _rng('radius', radius, 0.0, 99.0); _rng('amount', amount, 0.0, 2.0)
    _rng('threshold', threshold, 0.0, 100.0)
    return mod('sharpen', 1, struct.pack('<fff', radius, amount, threshold))

def bilat(detail=0.25, sigma_r=0.5, sigma_s=0.5, midtone=0.5, mode=1):
    """local contrast. mode 1 = local laplacian. Field order mode,sigma_r,sigma_s,detail,midtone
    confirmed: the installed styles' blob decodes under '<iffff' to exactly the declared
    defaults (1, 0.5, 0.5, 0.25, 0.5); read as '<fffff' the first field is a denormal."""
    _finite(detail=detail, sigma_r=sigma_r, sigma_s=sigma_s, midtone=midtone)
    _rng('detail', detail, -1.0, 4.0); _rng('midtone', midtone, 0.001, 1.0)
    _rng('sigma_r', sigma_r, 0.0, 100.0); _rng('sigma_s', sigma_s, 0.0, 100.0)
    if mode not in (0,1): raise ValueError(f'bilat mode must be 0 or 1, got {mode}')
    return mod('bilat', 3, struct.pack('<iffff', mode, sigma_r, sigma_s, detail, midtone))

# colorbalancergb: 32 floats + 1 int. Order and defaults from src/iop/colorbalancergb.c,
# cross-checked against an installed 5.4.1 blob (slots 12,14 = 1.0; 28,30 = 0.1845; 32 = 1).
CB_FIELDS = ['shadows_Y','shadows_C','shadows_H','midtones_Y','midtones_C','midtones_H',
    'highlights_Y','highlights_C','highlights_H','global_Y','global_C','global_H',
    'shadows_weight','white_fulcrum','highlights_weight','chroma_shadows','chroma_highlights',
    'chroma_global','chroma_midtones','saturation_global','saturation_highlights',
    'saturation_midtones','saturation_shadows','hue_angle','brilliance_global',
    'brilliance_highlights','brilliance_midtones','brilliance_shadows','mask_grey_fulcrum',
    'vibrance','grey_fulcrum','contrast']
CB_DEFAULTS = {'shadows_weight':1.0,'highlights_weight':1.0,
               'mask_grey_fulcrum':0.1845,'grey_fulcrum':0.1845}   # white_fulcrum default IS 0.0
CB_RANGES = {'_H':(0.0,360.0),'hue_angle':(-180.,180.),'white_fulcrum':(-16.,16.),
             'shadows_weight':(0.,3.),'highlights_weight':(0.,3.),
             'mask_grey_fulcrum':(0.,1.),'grey_fulcrum':(0.,1.)}

def colorbalancergb(saturation_formula=1, **kw):
    bad = set(kw) - set(CB_FIELDS)
    if bad: raise KeyError(f'unknown colorbalancergb fields: {sorted(bad)}')
    vals = []
    for f in CB_FIELDS:
        v = float(kw.get(f, CB_DEFAULTS.get(f, 0.0)))
        _finite(**{f: v})
        lo, hi = CB_RANGES.get(f) or CB_RANGES.get(f[-2:]) or (-1.0, 1.0)
        _rng(f, v, lo, hi)
        vals.append(v)
    if saturation_formula not in (0,1,2):
        raise ValueError(f'saturation_formula must be 0..2, got {saturation_formula}')
    return mod('colorbalancergb', 5, struct.pack('<32fi', *vals, saturation_formula))
