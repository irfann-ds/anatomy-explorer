"""Build the vessels and nerves layers from the official BodyParts3D archives.

Usage: python build_vessels.py DIR3 DIR4   (needs numpy, scipy and fast-simplification)
  DIR3: BodyParts3D_3.0_obj_99.zip, parts_list_e.txt        from .../bodyparts3d/20110915/
  DIR4: isa_BP3D_4.0_obj_99.zip, isa_element_parts.txt      from .../bodyparts3d/LATEST/

The bones, muscles and organs shown here are release 3.0. That release has the vessels of the
heart and trunk only, so the rest come from release 4.0, whose body has different proportions.
Parts found in both releases are aligned one by one, and the movement they show is
interpolated to carry each 4.0 vessel into the 3.0 body. Positions are therefore approximate.
"""
import re, sys, tempfile, zipfile
from collections import defaultdict
from pathlib import Path
import fast_simplification
import numpy as np
from scipy.interpolate import RBFInterpolator
from scipy.spatial import cKDTree
from build_muscles import CREDIT, read_obj, write_stl
from build_organs import build

ARTERY, VEIN, NERVE = '#d6362c', '#4a76bd', '#e6c653'
KEEP = 10**9  # already simplified here, so build() must not simplify again

# Exact release 3.0 vessels: files, name, group, color, common name
HEART = [
    ('FMA3736+FMA3768+FMA3784', 'Aorta', 'Arteries', ARTERY, ''),
    ('FMA66326', 'Pulmonary arteries', 'Arteries', VEIN, 'carry low-oxygen blood, so shown in blue'),
    ('FMA3802+FMA3818+FMA76994+FMA3840nsn+FMA71669', 'Right coronary artery', 'Arteries', ARTERY, 'RCA'),
    ('FMA4685+FMA3862nsn+FMA3895+FMA71670', 'Left coronary artery', 'Arteries', ARTERY, 'LCA'),
    ('FMA66643', 'Pulmonary veins', 'Veins', ARTERY, 'carry oxygen-rich blood, so shown in red'),
    ('FMA4720', 'Superior vena cava', 'Veins', VEIN, 'SVC'),
    ('FMA10951', 'Inferior vena cava', 'Veins', VEIN, 'IVC'),
    ('FMA4706+FMA4707+FMA4713+FMA71567+FMA76751', 'Cardiac veins', 'Veins', VEIN, ''),
]
# Release 4.0 parts already covered by HEART
COVERED = re.compile(r'pulmonary|coronary|cardiac vein|aorta|vena cava|\bbasal\b|lingular|interventricular|'
                     r'vein of left ventricle|marginal vein|conus artery|ventricular branch|lobar artery|'
                     r'(apical|anterior|posterior|superior|lateral|medial|inferior) segmental (artery|vein)')
VESSEL = re.compile(r'\b(artery|arteries|arterial|vein|veins|venous)\b')
NERVES = re.compile(r'\bnerve|ganglion|optic (chiasm|tract)')
RENAME = [
    (r'^amygdala$|^anterior choroidal artery to .*', 'anterior choroidal artery'),
    (r'^middle cerebral artery to .*', 'middle cerebral artery'),
    (r'^nasociliary nerve with .*', 'nasociliary nerve'),
    (r'.*hepatic artery.*', 'hepatic arteries'),
    (r'.*portal vein$', 'hepatic portal vein'),
    (r'.*hepatic vein$', 'hepatic veins'),
    (r'^celiac artery$', 'celiac trunk'),
    (r'^dorsal metacarpal vein$', 'dorsal metatarsal vein'),  # mislabelled in the source: it lies in the foot
]
COMMON = {'great saphenous vein': 'long saphenous vein', 'small saphenous vein': 'short saphenous vein',
          'internal jugular vein': 'jugular', 'optic nerve': 'cranial nerve II', 'oculomotor nerve': 'cranial nerve III',
          'trochlear nerve': 'cranial nerve IV', 'ophthalmic nerve': 'cranial nerve V1', 'celiac trunk': 'coeliac trunk'}
ARM = re.compile(r'axillary|brachial|humeral|scapular|thoracodorsal|\bcephalic|basilic|cubital|radial|ulnar|palmar')

NECK = re.compile(r'carotid|jugular|cervical|thyroid')
PELVIS = re.compile(r'iliac|penis|pudendal|gluteal|sacral|obturator')

class Archive:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        self.members = {Path(n).stem: n for n in self.zip.namelist() if n.endswith('.obj')}
    def mesh(self, name):
        return read_obj(self.zip.read(self.members[name]).decode('latin1'))

def align(source, target):
    """Move source points onto target with rotation, shift and uniform scale (trimmed ICP)."""
    tree, x = cKDTree(target), source + target.mean(0) - source.mean(0)
    for _ in range(40):
        d, i = tree.query(x)
        near = d <= np.quantile(d, .9)
        p, q = source[near], target[i[near]]
        a, b = p - p.mean(0), q - q.mean(0)
        u, s, vt = np.linalg.svd(b.T @ a)
        flip = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
        scale = np.clip((s * np.diag(flip)).sum() / (a ** 2).sum(), .85, 1.15)
        x = scale * (source - p.mean(0)) @ (u @ flip @ vt).T + q.mean(0)
    return x, np.median(tree.query(x)[0])

def fit(old, new, names, elements):
    """Return a function that moves release 4.0 points into the release 3.0 body."""
    rng = np.random.default_rng(0)
    pick = lambda v, n: v if len(v) <= n else v[rng.choice(len(v), n, replace=False)]
    here, there = [], []
    for fma in old.members:
        if len(elements.get(fma, ())) != 1 or fma == 'FMA7163':  # not in both, or the skin
            continue
        source = pick(new.mesh(next(iter(elements[fma])))[0], 500)
        target = pick(old.mesh(fma)[0], 4000)
        moved, error = align(source, target)
        if VESSEL.search(names[fma]) and np.median(cKDTree(moved).query(pick(target, 300))[0]) > 8:
            continue  # the two releases show different lengths of this vessel
        if error < 4:
            i = rng.choice(len(source), min(20, len(source)), replace=False)
            here.append(source[i]); there.append(moved[i])
    here, there = np.concatenate(here), np.concatenate(there)
    here = here + rng.normal(0, 1e-3, here.shape)  # avoid exact duplicates
    print(len(here), 'landmarks')
    shift = RBFInterpolator(here, there - here, neighbors=60, kernel='linear', smoothing=50)
    return lambda v: v + shift(v)

def parse(label):
    side = 'Right' if re.search(r'\bright\b', label) else 'Left' if re.search(r'\bleft\b', label) else ''
    name = re.sub(r'\b(right|left) |^set of ', '', re.sub(r'^set of ', '', label))
    name = re.sub(r'^.*\b(branch|branches|division|tributary|trunk|part|segment) of ', '', name)
    for pattern, new in RENAME:
        if re.match(pattern, name):
            return '' if new.startswith('hepatic') else side, new
    return side, name

def region(name, x, z):
    if NECK.search(name): return 'Head and neck vessels'
    if PELVIS.search(name): return 'Abdomen and pelvis vessels'
    if ARM.search(name) or (x > 150 and z < 1400): return 'Arm and hand vessels'
    if z > 1420: return 'Head and neck vessels'
    if z < 860: return 'Leg and foot vessels'
    return 'Abdomen and pelvis vessels' if z < 1150 else 'Chest vessels'

def main(dir3, dir4):
    old, new = Archive(dir3 / 'BodyParts3D_3.0_obj_99.zip'), Archive(dir4 / 'isa_BP3D_4.0_obj_99.zip')
    names = dict(l.split('\t')[:2] for l in (dir3 / 'parts_list_e.txt').read_text().splitlines()[1:])
    elements, concepts = defaultdict(set), defaultdict(list)
    rows = [l.split('\t') for l in (dir4 / 'isa_element_parts.txt').read_text().splitlines()[1:]]
    for fma, _, element in rows:
        elements[fma].add(element)
    for fma, label, element in rows:
        concepts[element].append((len(elements[fma]), label))
    move = fit(old, new, names, elements)

    meshes, groups = {}, defaultdict(list)
    for element, labels in sorted(concepts.items()):
        label = min(labels)[1]  # the most specific name
        if not any(VESSEL.search(n) or NERVES.search(n) for _, n in labels) or COVERED.search(label):
            continue
        v, f = new.mesh(element)
        v, i = np.unique(v, axis=0, return_inverse=True)
        f = i.ravel()[f]
        budget = max(120, int(len(f) * .2))
        if len(f) > budget:
            v, f = fast_simplification.simplify(v.astype('f4'), f.astype('i4'), target_count=budget)
        meshes[element] = v, f
        groups[parse(label)].append(element)
    for side, name in [k for k in groups if not k[0]]:  # unlabelled pieces of a left/right pair
        if ('Right', name) in groups or ('Left', name) in groups:
            for e in groups.pop((side, name)):
                groups['Right' if meshes[e][0][:, 0].mean() < 0 else 'Left', name].append(e)

    vessels, nerves = defaultdict(list), []
    order = {'Right': 0, 'Left': 1, '': 2}
    for side, name in sorted(groups, key=lambda k: (k[1], order[k[0]])):
        parts = groups[side, name]
        title = f'{side} {name}' if side else name[0].upper() + name[1:]
        common = COMMON.get(name, '')
        if NERVES.search(name):
            nerves.append(('+'.join(parts), title, 'Nerves of the eye', NERVE, KEEP, common))
            continue
        both = np.concatenate([meshes[e][0] for s in order for e in groups.get((s, name), [])])
        where = region(name, np.abs(both[:, 0]).mean(), both[:, 2].mean())
        vein = re.search(r'\bvein|venous', name)
        vessels[where].append(('+'.join(parts), title, 'Veins' if vein else 'Arteries', VEIN if vein else ARTERY, KEEP, common))
    table = {'Heart and lung vessels': [(f, n, g, c, 12000 if 'Pulmonary' in n else 5000, a) for f, n, g, c, a in HEART]}
    for where in ('Head and neck', 'Chest', 'Abdomen and pelvis', 'Arm and hand', 'Leg and foot'):
        table[f'{where} vessels'] = sorted(vessels[f'{where} vessels'], key=lambda p: p[2])

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        moved = move(np.concatenate([v for v, _ in meshes.values()]))
        ends = np.cumsum([len(v) for v, _ in meshes.values()])[:-1]
        for (element, (_, f)), v in zip(meshes.items(), np.split(moved, ends)):
            write_stl(v, f, tmp / f'{element}.stl')
        for part in HEART:
            for fma in part[0].split('+'):
                write_stl(*old.mesh(fma), tmp / f'{fma}.stl')
        build(table, 'vessels', tmp, CREDIT)
        build({'Cranial nerves': nerves}, 'nerves', tmp, CREDIT)

if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
