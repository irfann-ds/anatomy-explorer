"""Build models/muscles.glb and models/muscles.json from the official BodyParts3D 3.0 archive.

Usage: python build_muscles.py DIR   (needs numpy and fast-simplification)
DIR must contain these files from https://dbarchive.biosciencedbc.jp/data/bodyparts3d/20110915/
  BodyParts3D_3.0_obj_99.zip and parts_list_e.txt
"""
import re, struct, sys, tempfile, zipfile
from collections import defaultdict
from pathlib import Path
import numpy as np
from build_organs import build

CREDIT = ('BodyParts3D, © The Database Center for Life Science licensed under '
          'CC Attribution 4.0 International')

# region -> group -> muscles, as "source name" or "source name = common name"
MUSCLES = {
    'Head muscles': {
        'Scalp': ['frontalis', 'occipitalis', 'temporoparietalis', 'aponeurosis of epicranius'],
        'Facial expression': [
            'orbicularis oculi', 'orbicularis oris', 'corrugator supercilii', 'procerus', 'nasalis',
            'depressor septi nasi', 'levator labii superioris alaeque nasi', 'levator labii superioris',
            'levator anguli oris', 'zygomaticus major', 'zygomaticus minor', 'risorius', 'buccinator',
            'depressor labii inferioris', 'depressor anguli oris', 'mentalis'],
        'Chewing': ['masseter', 'temporalis', 'medial pterygoid', 'lateral pterygoid'],
    },
    'Neck muscles': {
        'Front and side of the neck': ['platysma', 'sternocleidomastoid = SCM', 'scalenus anterior',
                                       'scalenus medius', 'scalenus posterior'],
        'Around the hyoid bone': ['digastric', 'stylohyoid', 'mylohyoid', 'geniohyoid', 'sternohyoid',
                                  'omohyoid', 'sternothyroid', 'thyrohyoid'],
        'Deep neck': ['longus colli', 'longus capitis', 'rectus capitis anterior', 'rectus capitis lateralis',
                      'rectus capitis posterior major', 'rectus capitis posterior minor',
                      'obliquus capitis superior', 'obliquus capitis inferior'],
    },
    'Chest muscles': {
        'Front of the chest': ['pectoralis major = pecs', 'pectoralis minor', 'subclavius', 'serratus anterior'],
        'Breathing': ['diaphragm', 'external intercostal', 'internal intercostal', 'innermost intercostal',
                      'transversus thoracis', 'levatores costarum longi', 'levatores costarum breves',
                      'serratus posterior superior', 'serratus posterior inferior'],
    },
    'Abdominal muscles': {
        'Abdominal wall': ['rectus abdominis = abs, six-pack', 'external oblique', 'internal oblique',
                           'transversus abdominis', 'pyramidalis', 'linea alba', 'quadratus lumborum'],
    },
    'Back muscles': {
        'Superficial back': ['trapezius = traps', 'latissimus dorsi = lats', 'rhomboid major', 'rhomboid minor',
                             'levator scapulae'],
        'Erector spinae': ['iliocostalis lumborum', 'iliocostalis thoracis', 'iliocostalis cervicis',
                           'longissimus thoracis', 'longissimus cervicis', 'longissimus capitis',
                           'spinalis thoracis', 'spinalis cervicis'],
        'Deep back': ['splenius capitis', 'splenius cervicis', 'semispinalis thoracis', 'semispinalis cervicis',
                      'semispinalis capitis', 'multifidus', 'lumbar rotator', 'thoracic rotator',
                      'cervical rotator', 'interspinales lumborum', 'interspinales thoracis',
                      'interspinales cervicis', 'anterior cervical intertransversarii',
                      'posterior cervical intertransversarii', 'lateral lumbar intertransversarius',
                      'medial lumbar intertransversarius'],
    },
    'Pelvic floor muscles': {
        'Pelvic floor': ['pubococcygeus', 'puborectalis', 'iliococcygeus', 'coccygeus', 'external anal sphincter'],
    },
    'Shoulder muscles': {
        'Shoulder': ['deltoid = delts', 'teres major'],
        'Rotator cuff': ['supraspinatus', 'infraspinatus', 'teres minor', 'subscapularis'],
    },
    'Arm muscles': {
        'Upper arm': ['biceps brachii = biceps', 'triceps brachii = triceps', 'brachialis', 'coracobrachialis',
                      'anconeus'],
        'Front of the forearm': ['pronator teres', 'pronator quadratus', 'flexor carpi radialis', 'flexor carpi ulnaris',
                                 'palmaris longus', 'flexor digitorum superficialis', 'flexor digitorum profundus',
                                 'flexor pollicis longus'],
        'Back of the forearm': ['brachioradialis', 'supinator', 'extensor carpi radialis longus',
                                'extensor carpi radialis brevis', 'extensor carpi ulnaris', 'extensor digitorum',
                                'extensor digiti minimi', 'extensor indicis', 'extensor pollicis longus',
                                'extensor pollicis brevis', 'abductor pollicis longus'],
    },
    'Hand muscles': {
        'Thumb': ['abductor pollicis brevis', 'flexor pollicis brevis', 'opponens pollicis', 'adductor pollicis'],
        'Little finger': ['abductor digiti minimi (hand)', 'flexor digiti minimi brevis (hand)',
                          'opponens digiti minimi (hand)'],
        'Palm': ['lumbricals (hand)', 'palmar interossei (hand)', 'dorsal interossei (hand)'],
    },
    'Hip muscles': {
        'Hip flexors': ['psoas major', 'iliacus'],
        'Buttock': ['gluteus maximus = glutes', 'gluteus medius', 'gluteus minimus', 'tensor fasciae latae = TFL'],
        'Deep hip rotators': ['piriformis', 'obturator internus', 'obturator externus', 'gemellus superior',
                              'gemellus inferior', 'quadratus femoris'],
    },
    'Thigh muscles': {
        'Quadriceps (quads)': ['rectus femoris', 'vastus lateralis', 'vastus medialis', 'vastus intermedius'],
        'Hamstrings': ['biceps femoris', 'semitendinosus', 'semimembranosus'],
        'Adductors (inner thigh)': ['adductor longus', 'adductor brevis', 'adductor magnus', 'adductor minimus',
                                    'gracilis', 'pectineus'],
        'Other': ['sartorius', 'iliotibial tract = IT band'],
    },
    'Lower leg muscles': {
        'Calf': ['gastrocnemius', 'soleus', 'plantaris', 'calcaneal tendon = Achilles tendon'],
        'Front of the leg': ['tibialis anterior', 'extensor digitorum longus', 'extensor hallucis longus',
                             'fibularis tertius'],
        'Side of the leg': ['fibularis longus = peroneus longus', 'fibularis brevis = peroneus brevis'],
        'Deep calf': ['popliteus', 'tibialis posterior', 'flexor digitorum longus', 'flexor hallucis longus'],
    },
    'Foot muscles': {
        'Top of the foot': ['extensor digitorum brevis', 'extensor hallucis brevis', 'dorsal interossei (foot)'],
        'Sole of the foot': ['abductor hallucis', 'flexor digitorum brevis', 'abductor digiti minimi (foot)',
                             'flexor accessorius = quadratus plantae', 'lumbricals (foot)', 'flexor hallucis brevis',
                             'adductor hallucis', 'flexor digiti minimi brevis (foot)',
                             'opponens digiti minimi (foot)', 'plantar interossei (foot)'],
    },
}
REDS = ['#a8453d', '#b8574b', '#9a3d38', '#c06555']
PALE = '#ddd3bd'  # tendons and aponeuroses
BUDGETS = {'external oblique': 14000}  # so thin that the default detail lets the inner face poke through

def parse(label):
    """'long head of right biceps brachii' -> ('Right', 'biceps brachii')"""
    side = next((s.title() for s in ('right', 'left') if re.search(rf'\b{s}\b', label)), '')
    name = re.sub(r'\b(right|left) ', '', label)
    name = re.sub(r'^set of ', '', name)
    name = re.sub(r'^.*\b(head|part|belly) of ', '', name)
    name = re.sub(r' muscles?$', '', name)
    name = re.sub(r'^(first|second|third|fourth) lumbrical\b', 'lumbricals', name)
    name = re.sub(r'^(first|second|third) plantar interosseous\b', 'plantar interossei', name)
    return side, re.sub(r' of (hand|foot)$', r' (\1)', name)

def regions(parts_list, available):
    files = defaultdict(list)
    for line in parts_list.read_text().splitlines()[1:]:
        fma, label = line.split('\t')[:2]
        if fma in available:
            files[parse(label)].append(fma)
    out, n = {}, 0
    for region, groups in MUSCLES.items():
        out[region] = []
        for group, entries in groups.items():
            for entry in entries:
                name, _, common = entry.partition(' = ')
                found = [s for s in ('Right', 'Left', '') if (s, name) in files]
                assert found in (['Right', 'Left'], ['']), f'{name}: found {found}'
                pale = re.search('tendon|tract|linea|aponeurosis', name)
                for side in found:
                    title = f'{side} {name}' if side else name[0].upper() + name[1:]
                    out[region].append(('+'.join(files.pop((side, name))), title, group,
                                        PALE if pale else REDS[n % 4], BUDGETS.get(name), common))
                n += 1
    return out

def read_obj(text):
    lines = text.splitlines()
    points = np.array([l.split()[1:4] for l in lines if l.startswith('v ')], dtype='<f4')
    faces = np.array([[c.split('/')[0] for c in l.split()[1:]] for l in lines if l.startswith('f ')], dtype=int) - 1
    return points, faces

def write_stl(points, faces, path):
    """Write the binary STL that build_organs reads."""
    facets = np.zeros(len(faces), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    facets['v'] = points[faces]
    path.write_bytes(bytes(80) + struct.pack('<I', len(faces)) + facets.tobytes())

if __name__ == '__main__':
    source = Path(sys.argv[1])
    with zipfile.ZipFile(source / 'BodyParts3D_3.0_obj_99.zip') as archive, tempfile.TemporaryDirectory() as tmp:
        members = {Path(n).stem: n for n in archive.namelist() if n.endswith('.obj')}
        table = regions(source / 'parts_list_e.txt', members)
        for part in (p for parts in table.values() for p in parts):
            for fma in part[0].split('+'):
                write_stl(*read_obj(archive.read(members[fma]).decode('latin1')), Path(tmp) / f'{fma}.stl')
        build(table, 'muscles', Path(tmp), CREDIT)
