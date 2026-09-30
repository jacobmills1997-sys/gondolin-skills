"""Introspect GIMP 3 procedures/enums. Run:
gimp-console -idfs -c --batch-interpreter python-fu-eval \
  -b "exec(open('.../gimp_probe.py').read())" --quit
Set PROBE_PROCS env var to a comma-separated list to override the defaults."""
import gi, os
gi.require_version('Gimp','3.0')
from gi.repository import Gimp
names = os.environ.get('PROBE_PROCS','gimp-item-transform-matrix,gimp-image-select-ellipse,'
    'gimp-selection-feather,gimp-layer-create-mask,gimp-layer-add-mask,gimp-drawable-edit-fill,'
    'file-jpeg-export,file-png-export,gimp-xcf-save').split(',')
pdb = Gimp.get_pdb()
for n in names:
    p = pdb.lookup_procedure(n.strip())
    print(f'--- {n.strip()}: {"YES" if p else "MISSING"}')
    if p:
        for a in p.get_arguments(): print(f'      {a.name}: {a.value_type.name}')
print('context_set_*:', [x for x in dir(Gimp) if x.startswith('context_set_')])
for e in ['InterpolationType','TransformResize','AddMaskType','FillType','ChannelOps','HistogramChannel']:
    print(e+':', [x for x in dir(getattr(Gimp,e)) if x.isupper()])
