"""Composite a recoloured donor image over the base through feathered ellipses, one per iris.

Runs INSIDE GIMP:
  IRIS_CFG=/abs/cfg.json gimp-console -idfs -c --batch-interpreter python-fu-eval \
    -b "exec(open('/abs/iris_gimp.py').read())" --quit

Adapted from gimp-image-editing/scripts/gimp_composite.py (identity geometry, no tone curves,
several ellipses). Its guards stay: libgimp wrappers return False instead of raising, so every
call is checked; an empty selection would fill the WHOLE mask white, so emptiness and
full-canvas selections are refused; stale outputs are removed before anything runs.
"""
import gi, json, os, sys, math
gi.require_version('Gimp', '3.0')
from gi.repository import Gimp, Gio

CFG = json.load(open(os.environ['IRIS_CFG']))
def log(*a): print('[iris]', *a); sys.stdout.flush()
def ok(v, what):
    if v is False: raise RuntimeError(f'GIMP call failed: {what}')
    return v
def run(name, **kw):
    proc = Gimp.get_pdb().lookup_procedure(name)
    if proc is None: raise RuntimeError('no procedure ' + name)
    c = proc.create_config()
    for k, v in kw.items(): c.set_property(k, v)
    res = proc.run(c)
    if res.index(0) != Gimp.PDBStatusType.SUCCESS:
        raise RuntimeError(f'{name} failed: {res.index(0)} :: {[res.index(i) for i in range(1, res.length())]}')
    return res

ells = CFG['ellipses']
if not ells: raise ValueError('no ellipses')
for e in ells:
    if len(e) != 4 or not all(isinstance(v, (int, float)) and math.isfinite(v) for v in e) or e[2] <= 0 or e[3] <= 0:
        raise ValueError(f'bad ellipse {e}')
if not 0.0 < float(CFG['quality']) <= 1.0: raise ValueError('quality must be in (0,1]')
for p in (CFG['out'], CFG['xcf']):
    if os.path.exists(p): os.remove(p)

img = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(CFG['base']))
IW, IH = img.get_width(), img.get_height()
for ex, ey, ew, eh in ells:
    if not (0 <= ex and 0 <= ey and ex + ew <= IW and ey + eh <= IH):
        raise ValueError(f'ellipse {ex},{ey} {ew}x{eh} lies outside the {IW}x{IH} base')
src = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(CFG['src']))
sl = src.get_layers()
if len(sl) != 1 or (sl[0].get_width(), sl[0].get_height()) != (IW, IH):
    raise ValueError('donor must be one flat layer the size of the base')
lay = Gimp.Layer.new_from_drawable(sl[0], img); lay.set_name('iris-recoloured')
ok(img.insert_layer(lay, None, 0), 'insert_layer'); ok(lay.set_offsets(0, 0), 'set_offsets')

mask = lay.create_mask(Gimp.AddMaskType.BLACK)
if mask is None: raise RuntimeError('create_mask returned None')
ok(lay.add_mask(mask), 'add_mask')
for i, (ex, ey, ew, eh) in enumerate(ells):
    op = Gimp.ChannelOps.REPLACE if i == 0 else Gimp.ChannelOps.ADD
    ok(img.select_ellipse(op, float(ex), float(ey), float(ew), float(eh)), f'select_ellipse {i}')
ok(Gimp.Selection.feather(img, float(CFG['feather'])), 'feather')
if Gimp.Selection.is_empty(img):
    raise RuntimeError('selection is EMPTY: edit_fill would paint the entire mask white')
_, non_empty, x1, y1, x2, y2 = Gimp.Selection.bounds(img)
if not non_empty or ((x2 - x1) >= IW and (y2 - y1) >= IH):
    raise RuntimeError('selection empty or covering the whole canvas')
log(f'selection bounds {x1},{y1}..{x2},{y2}')
ok(mask.edit_fill(Gimp.FillType.WHITE), 'edit_fill mask'); ok(Gimp.Selection.none(img), 'selection none')

img.set_file(Gio.File.new_for_path(CFG['xcf']))
run('gimp-xcf-save', run_mode=Gimp.RunMode.NONINTERACTIVE, image=img, file=Gio.File.new_for_path(CFG['xcf']))
ok(img.flatten(), 'flatten')
run('file-jpeg-export', run_mode=Gimp.RunMode.NONINTERACTIVE, image=img,
    file=Gio.File.new_for_path(CFG['out']), quality=float(CFG['quality']))
if not os.path.exists(CFG['out']): raise RuntimeError('export produced no file')
log('WROTE', CFG['out'])
