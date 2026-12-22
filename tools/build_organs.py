"""Build models/organs.glb and models/organs.json from BodyParts3D 3.0 STL files.

Usage: python build_organs.py CACHE_DIR   (needs numpy, fast-simplification and meshoptimizer)
"""
import json, struct, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from pack import pack

SOURCE = ('https://raw.githubusercontent.com/Kevin-Mattheus-Moerman/BodyParts3D/'
          'f0eeb6e843380cfe6b83797cf8c3e1af74de5e61/assets/BodyParts3D_data/stl/')
CREDIT = ('BodyParts3D, © The Database Center for Life Science licensed under '
          'CC Attribution-Share Alike 2.1 Japan')
# Same transform as skeleton.glb, so organs sit correctly inside the bones.
CENTER = np.array([-0.667999267578125, -109.74665069580078, 817.0244853496552])
SCALE = 0.0025

PINK, DEEP, GREY = '#d9a5a0', '#b98a96', '#cdbfae'
def pair(right, left, name, group, color, triangles, common=''):
    return [(f'FMA{right}', f'Right {name}', group, color, triangles, common),
            (f'FMA{left}', f'Left {name}', group, color, triangles, common)]

# (source files joined by "+", name, group, color, triangle budget, common name)
REGIONS = {
    'Brain': [
        *pair(72653, 72654, 'superior frontal gyrus', 'Frontal lobe', PINK, 4000),
        *pair(72655, 72656, 'middle frontal gyrus', 'Frontal lobe', '#cf9891', 3000),
        *pair(72661, 72662, 'precentral gyrus', 'Frontal lobe', '#e0b0a6', 3000, 'primary motor cortex'),
        ('BP51', 'Orbital and straight gyri', 'Frontal lobe', '#cf9891', 3000, ''),
        *pair(72665, 72666, 'postcentral gyrus', 'Parietal lobe', '#d3a08f', 3000, 'primary somatosensory cortex'),
        ('BP50', 'Right superior parietal lobule and precuneus', 'Parietal lobe', PINK, 3000, ''),
        ('BP49', 'Left superior parietal lobule and precuneus', 'Parietal lobe', PINK, 3000, ''),
        *pair(72667, 72668, 'supramarginal gyrus', 'Parietal lobe', '#cf9891', 2000),
        *pair(72669, 72670, 'angular gyrus', 'Parietal lobe', '#e0b0a6', 2000),
        ('FMA72800+FMA72804', 'Right superior temporal gyrus', 'Temporal lobe', PINK, 3000, ''),
        ('FMA72801+FMA72805', 'Left superior temporal gyrus', 'Temporal lobe', PINK, 3000, ''),
        *pair(72685, 72686, 'middle temporal gyrus', 'Temporal lobe', '#cf9891', 2000),
        *pair(72687, 72688, 'inferior temporal gyrus', 'Temporal lobe', '#e0b0a6', 2000),
        *pair(72689, 72690, 'fusiform gyrus', 'Temporal lobe', PINK, 1500),
        *pair(72975, 72976, 'occipital lobe', 'Occipital lobe', '#d3a08f', 3500, 'visual cortex'),
        *pair(72977, 72978, 'insula', 'Insula', DEEP, 1500),
        *pair(72717, 72718, 'cingulate gyrus', 'Limbic structures', DEEP, 2000),
        *pair(72705, 72706, 'parahippocampal gyrus', 'Limbic structures', DEEP, 1000),
        *pair(72713, 72714, 'hippocampus', 'Limbic structures', '#c98f5f', 1000),
        *pair(72832, 72833, 'amygdala', 'Limbic structures', '#a86f7c', 600),
        ('FMA61822', 'Cerebral white matter', 'Deep structures', '#e3dccb', 10000, ''),
        ('FMA86464', 'Corpus callosum', 'Deep structures', '#e3dccb', 3000, ''),
        *pair(258714, 258716, 'thalamus', 'Deep structures', '#a87f8d', 1000),
        *pair(72826, 72827, 'caudate nucleus', 'Deep structures', '#9c7b86', 1200),
        *pair(72828, 72829, 'putamen', 'Deep structures', '#9c7b86', 1500),
        ('FMA62008nsn', 'Hypothalamus', 'Deep structures', '#c98f5f', 1200, ''),
        ('FMA61993nsn', 'Midbrain', 'Brainstem', GREY, 2500, ''),
        ('FMA67943', 'Pons', 'Brainstem', GREY, 2500, ''),
        ('FMA62004', 'Medulla oblongata', 'Brainstem', GREY, 2000, ''),
        ('FMA67944', 'Cerebellum', 'Cerebellum', '#b9837b', 9000, ''),
    ],
    'Eyes': [('FMA12513', 'Eyeballs', '', '#e9ece9', 3000, '')],
    'Heart': [
        ('FMA7274', 'Heart wall', 'Heart', '#b5483f', 18000, 'heart muscle'),
        ('FMA7234', 'Tricuspid valve', 'Heart valves', '#e8cfa5', 2500, ''),
        ('FMA7246', 'Pulmonary valve', 'Heart valves', '#e8cfa5', 1500, ''),
        ('FMA7235', 'Mitral valve', 'Heart valves', '#e8cfa5', 1500, 'bicuspid valve'),
    ],
    'Respiratory system': [
        ('FMA55099', 'Thyroid cartilage', 'Larynx', '#a9c2bd', 2000, "Adam's apple"),
        ('FMA7394', 'Trachea', 'Airways', '#a9c2bd', 4000, 'windpipe'),
        ('FMA7409', 'Bronchi', 'Airways', '#a9c2bd', 14000, ''),
        ('FMA7333', 'Right lung, upper lobe', 'Lungs', '#d99a94', 5000, ''),
        ('FMA7383', 'Right lung, middle lobe', 'Lungs', '#cf8d88', 4000, ''),
        ('FMA7337', 'Right lung, lower lobe', 'Lungs', '#c5827f', 6000, ''),
        ('FMA7370', 'Left lung, upper lobe', 'Lungs', '#d99a94', 6000, ''),
        ('FMA7371', 'Left lung, lower lobe', 'Lungs', '#c5827f', 6000, ''),
    ],
    'Digestive system': [
        ('FMA7131', 'Esophagus', '', '#c98d78', 2000, 'food pipe, oesophagus'),
        ('FMA7148', 'Stomach', '', '#d08a6e', 4000, ''),
        ('FMA7206', 'Duodenum', 'Small intestine', '#dba77f', 3000, ''),
        ('FMA7207', 'Jejunum', 'Small intestine', '#d99f86', 10000, ''),
        ('FMA7208', 'Ileum', 'Small intestine', '#cf9079', 10000, ''),
        ('FMA14543nsn', 'Colon', 'Large intestine', '#b87862', 10000, 'large bowel'),
        ('FMA14542', 'Appendix', 'Large intestine', '#d8b46a', 600, ''),
        ('FMA14544', 'Rectum', 'Large intestine', '#a86a58', 2000, ''),
        ('FMA7197', 'Liver', 'Accessory organs', '#8a4436', 6000, ''),
        ('FMA7202', 'Gallbladder', 'Accessory organs', '#6f9154', 2000, ''),
        ('FMA7198nsn', 'Pancreas', 'Accessory organs', '#d9b271', 3500, ''),
    ],
    'Urinary system': [
        *pair(7204, 7205, 'kidney', '', '#96463f', 4000),
        *pair(15571, 15572, 'ureter', '', '#d8b46a', 1000),
        ('FMA15900', 'Urinary bladder', '', '#d5b98a', 2000, ''),
    ],
    'Glands and lymphatic organs': [
        ('FMA13889', 'Pituitary gland', 'Endocrine glands', '#d8a24a', 1000, 'hypophysis'),
        ('FMA62033', 'Pineal gland', 'Endocrine glands', '#d8a24a', 600, 'pineal body'),
        *pair(15629, 15630, 'adrenal gland', 'Endocrine glands', '#d8a24a', 1500, 'suprarenal gland'),
        ('FMA71194', 'Right lobe of thymus', 'Lymphatic organs', '#cbb193', 2500, ''),
        ('FMA71195', 'Left lobe of thymus', 'Lymphatic organs', '#cbb193', 2500, ''),
        ('FMA7196', 'Spleen', 'Lymphatic organs', '#7d3b4c', 3000, ''),
    ],
    'Reproductive system': [
        ('FMA9600', 'Prostate', '', '#c79a80', 1500, ''),
        *pair(19387, 19388, 'seminal vesicle', '', '#d2ad8c', 800),
        *pair(7211, 7212, 'testis', '', '#d9c0a8', 800, 'testicle'),
    ],
}

def convert(job):
    import fast_simplification
    files, budget, cache = job
    points = []
    for name in files:
        data = (Path(cache) / f'{name}.stl').read_bytes()
        count = struct.unpack_from('<I', data, 80)[0]
        assert len(data) == 84 + count * 50, f'bad STL: {name}'
        facets = np.frombuffer(data, dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')], offset=84)
        points.append(facets['v'].reshape(-1, 3))
    vertices, index = np.unique(np.concatenate(points), axis=0, return_inverse=True)
    faces = index.reshape(-1, 3).astype(np.int32)
    source = len(faces)
    if budget is None:  # proportional to size, like the skeleton
        budget = int(np.clip(np.linalg.norm(np.ptp(vertices, axis=0)) * 7, 300, 14000))
    if source > budget:
        vertices, faces = fast_simplification.simplify(vertices.astype(np.float32), faces, target_count=budget)
    used, index = np.unique(faces, return_inverse=True)
    p = (vertices[used] - CENTER) * SCALE
    return np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1).astype('<f4'), index.astype('<u4').ravel(), source

def build(regions, output, cache, credit=CREDIT):
    parts = [(region, *part) for region, group in regions.items() for part in group]
    names = [f for part in parts for f in part[1].split('+')]
    assert len(names) == len(set(names)), 'a source file is used twice'
    cache.mkdir(parents=True, exist_ok=True)
    missing = [f for f in names if not (cache / f'{f}.stl').exists()]
    if missing:
        subprocess.run(['curl', '-sSf', '--fail-early', '--retry', '3', '--parallel', '--parallel-max', '8',
                        '--remote-name-all', *(f'{SOURCE}{f}.stl' for f in missing)], cwd=cache, check=True)
    with ProcessPoolExecutor(4) as pool:
        meshes = list(pool.map(convert, [(p[1].split('+'), p[5], str(cache)) for p in parts]))

    blob, views, accessors, gltf_meshes, nodes, info = b'', [], [], [], [], {}
    for (region, files, name, group, color, _, common), (pos, idx, _) in zip(parts, meshes):
        for array, target, kind, comp in ((pos, 34962, 'VEC3', 5126), (idx, 34963, 'SCALAR', 5125)):
            views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': array.nbytes, 'target': target})
            accessor = {'bufferView': len(views) - 1, 'componentType': comp, 'count': len(array), 'type': kind}
            if kind == 'VEC3':
                accessor |= {'min': array.min(0).tolist(), 'max': array.max(0).tolist()}
            accessors.append(accessor)
            blob += array.tobytes()
        gltf_meshes.append({'primitives': [{'attributes': {'POSITION': len(accessors) - 2}, 'indices': len(accessors) - 1}]})
        nodes.append({'name': files, 'mesh': len(nodes), 'extras': {'fma': files}})
        info[files] = {'name': name, 'region': region, 'group': group, 'common': common, 'color': color}
    head = json.dumps({
        'asset': {'version': '2.0', 'copyright': credit}, 'scene': 0, 'scenes': [{'nodes': list(range(len(nodes)))}],
        'nodes': nodes, 'meshes': gltf_meshes, 'accessors': accessors, 'bufferViews': views,
        'buffers': [{'byteLength': len(blob)}]}).encode()
    head += b' ' * (-len(head) % 4)
    out = Path(__file__).resolve().parent.parent / 'models'
    (out / f'{output}.glb').write_bytes(
        struct.pack('<4sII', b'glTF', 2, 28 + len(head) + len(blob))
        + struct.pack('<I4s', len(head), b'JSON') + head + struct.pack('<I4s', len(blob), b'BIN\0') + blob)
    (out / f'{output}.json').write_text(json.dumps(info, ensure_ascii=False, indent=0))
    pack(out / f'{output}.glb')
    print(len(parts), 'parts,', sum(m[2] for m in meshes), '->', sum(len(m[1]) // 3 for m in meshes),
          'triangles,', (out / f'{output}.glb').stat().st_size, 'bytes')

if __name__ == '__main__':
    build(REGIONS, 'organs', Path(sys.argv[1]))
