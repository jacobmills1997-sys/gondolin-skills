"""Composite a transformed, tone-matched, elliptically-masked source layer onto a base image.

Runs INSIDE GIMP:
  SWAP_CFG=/abs/cfg.json gimp-console -idfs -c --batch-interpreter python-fu-eval \
    -b "exec(open('/abs/gimp_composite.py').read())" --quit

libgimp wrappers return False on a PDB calling error instead of raising, so every
call is checked. GIMP also treats "no selection" as "the whole drawable", which
means an empty selection would fill the ENTIRE layer mask white and silently
export a completely unmasked composite; that is guarded explicitly.
"""
import gi, json, os, sys, math
gi.require_version('Gimp','3.0')
from gi.repository import Gimp, Gio

CFG = json.load(open(os.environ['SWAP_CFG']))
def log(*a): print('[swap]',*a); sys.stdout.flush()

def ok(v, what):
    if v is False: raise RuntimeError(f'GIMP call failed: {what}')
    return v

def run(name, **kw):
    proc = Gimp.get_pdb().lookup_procedure(name)
    if proc is None: raise RuntimeError('no procedure '+name)
    c = proc.create_config()
    for k,v in kw.items(): c.set_property(k,v)
    res = proc.run(c)
    if res.index(0) != Gimp.PDBStatusType.SUCCESS:
        raise RuntimeError(f'{name} failed: {res.index(0)} :: '
                           f'{[res.index(i) for i in range(1,res.length())]}')
    return res

# ---- validate the config before touching any pixels
m = CFG['matrix']
if len(m) != 9 or not all(isinstance(v,(int,float)) and math.isfinite(v) for v in m):
    raise ValueError(f'matrix must be 9 finite numbers, got {m}')
if [round(v,9) for v in m[6:]] != [0.0,0.0,1.0]:
    raise ValueError(f'matrix bottom row must be 0,0,1 for an affine, got {m[6:]}')
ex,ey,ew,eh = CFG['ellipse']
if ew <= 0 or eh <= 0: raise ValueError(f'ellipse must have positive size, got {ew}x{eh}')
if not 0.0 < float(CFG['quality']) <= 1.0:
    raise ValueError(f"quality must be in (0,1], got {CFG['quality']}")
for k,(g,off) in CFG['corr'].items():
    if not (math.isfinite(g) and math.isfinite(off)):
        raise ValueError(f'non-finite tone correction for {k}: gain={g} offset={off}')

# ---- a failed run must not leave a previous success in place for a verifier to pass
for p in (CFG['out'], CFG['xcf']):
    if os.path.exists(p): os.remove(p)

img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(CFG['base']))
IW, IH = img.get_width(), img.get_height()
log('base', IW, IH)
if not (0 <= ex and 0 <= ey and ex+ew <= IW and ey+eh <= IH):
    raise ValueError(f'ellipse {ex},{ey} {ew}x{eh} lies outside the {IW}x{IH} base image')

src = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(CFG['src']))
slayers = src.get_layers()
if len(slayers) != 1:
    raise ValueError(f'source has {len(slayers)} layers; expected a single flat layer. '
                     f'Flatten it first, or OpenCV measured a composite GIMP will not reproduce.')
srcdrw = slayers[0]
if (srcdrw.get_width(), srcdrw.get_height()) != (src.get_width(), src.get_height()) \
   or tuple(srcdrw.get_offsets()[1:]) != (0,0):
    raise ValueError('source layer is not full-canvas at offset 0,0')

lay = Gimp.Layer.new_from_drawable(srcdrw, img)
lay.set_name('face-source')
ok(img.insert_layer(lay, None, 0), 'insert_layer')
ok(lay.set_offsets(0, 0), 'set_offsets')

# ---- geometric alignment. Interpolation chosen by whether we scale down or up.
det = m[0]*m[4] - m[1]*m[3]
interp = Gimp.InterpolationType.LOHALO if abs(det) < 1.0 else Gimp.InterpolationType.NOHALO
Gimp.context_push()
try:
    ok(Gimp.context_set_interpolation(interp), 'set_interpolation')
    ok(Gimp.context_set_transform_resize(Gimp.TransformResize.ADJUST), 'set_transform_resize')
    # the matrix is source->target, so a BACKWARD context would apply its inverse
    ok(Gimp.context_set_transform_direction(Gimp.TransformDirection.FORWARD), 'set_transform_direction')
    lay = lay.transform_matrix(m[0],m[1],m[2], m[3],m[4],m[5], m[6],m[7],m[8])
    if lay is None: raise RuntimeError('transform_matrix returned None')
finally:
    Gimp.context_pop()
log(f'transform: det={det:.4f} interp={interp.value_nick} size', lay.get_width(), lay.get_height(),
    'offs', lay.get_offsets()[1:])

# ---- tonal match to the base shot, per channel
CH = {'R':Gimp.HistogramChannel.RED,'G':Gimp.HistogramChannel.GREEN,'B':Gimp.HistogramChannel.BLUE}
for name,(gain,off) in CFG['corr'].items():
    pts=[]
    for i in range(9):
        x=i/8.0
        pts += [x, min(1.0, max(0.0, gain*x+off))]
    ok(lay.curves_spline(CH[name], pts), f'curves_spline {name}')
log('curves applied')

# ---- feathered elliptical face mask. MUST come after the transform: ADJUST resized the layer.
mask = lay.create_mask(Gimp.AddMaskType.BLACK)
if mask is None: raise RuntimeError('create_mask returned None')
ok(lay.add_mask(mask), 'add_mask')
ok(img.select_ellipse(Gimp.ChannelOps.REPLACE, float(ex), float(ey), float(ew), float(eh)),
   f'select_ellipse {ex},{ey} {ew}x{eh}')
ok(Gimp.Selection.feather(img, float(CFG['feather'])), 'feather')

# Gimp.Selection.bounds() returns SIX values: (success, non_empty, x1, y1, x2, y2).
# success is True even for an empty selection, and the bounds then report the FULL canvas,
# so is_empty() is the only unambiguous test. Getting this wrong silently disables the guard.
if Gimp.Selection.is_empty(img):
    raise RuntimeError(f'selection is EMPTY for ellipse {CFG["ellipse"]}. GIMP treats no selection '
                       f'as "the whole drawable", so edit_fill would paint the ENTIRE mask white '
                       f'and export a completely unmasked composite as a success.')
_, non_empty, x1, y1, x2, y2 = Gimp.Selection.bounds(img)
if not non_empty:
    raise RuntimeError('Selection.bounds reports empty')
if (x2-x1) >= IW and (y2-y1) >= IH:
    raise RuntimeError('selection covers the entire canvas; the mask would not confine anything')
log(f'selection bounds {x1},{y1}..{x2},{y2}')
ok(mask.edit_fill(Gimp.FillType.WHITE), 'edit_fill mask')
ok(Gimp.Selection.none(img), 'selection none')
log('mask filled', CFG['ellipse'], 'feather', CFG['feather'])

img.set_file(Gio.File.new_for_path(CFG['xcf']))
run('gimp-xcf-save', run_mode=Gimp.RunMode.NONINTERACTIVE, image=img,
    file=Gio.File.new_for_path(CFG['xcf']))
ok(img.flatten(), 'flatten')
run('file-jpeg-export', run_mode=Gimp.RunMode.NONINTERACTIVE, image=img,
    file=Gio.File.new_for_path(CFG['out']), quality=float(CFG['quality']))
if not os.path.exists(CFG['out']): raise RuntimeError('export produced no file')
log('WROTE', CFG['out'])
