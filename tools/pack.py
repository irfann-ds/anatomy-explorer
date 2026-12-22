"""Compress GLB files in place (needs numpy and meshoptimizer). Already packed files are skipped.

Usage: python pack.py FILE.glb ...

Positions become 16-bit (about 0.03 mm steps), normals are dropped because the viewer recomputes
them, materials are dropped because the viewer sets its own, and buffers use EXT_meshopt_compression.
"""
import json, struct, sys
from pathlib import Path
import meshoptimizer as mo
import numpy as np

EXTENSIONS = ['EXT_meshopt_compression', 'KHR_mesh_quantization']
LIMIT = 2.1  # half-size of the coordinate range, slightly larger than the body

def read(path):
    data = Path(path).read_bytes()
    size = struct.unpack_from('<I', data, 12)[0]
    return json.loads(data[20:20 + size]), data[28 + size:]

def pack(path):
    gltf, blob = read(path)
    if 'extensionsRequired' in gltf:
        return
    mo.encode_vertex_version(0)  # the version EXT_meshopt_compression defines
    mo.encode_index_version(1)
    def array(accessor, dtype, width):
        a = gltf['accessors'][accessor]
        view = gltf['bufferViews'][a['bufferView']]
        start = view.get('byteOffset', 0) + a.get('byteOffset', 0)
        stride = view.get('byteStride', dtype().itemsize * width)
        raw = np.frombuffer(blob, np.uint8)[start:start + stride * (a['count'] - 1) + dtype().itemsize * width]
        rows = np.lib.stride_tricks.sliding_window_view(raw, dtype().itemsize * width)[::stride]
        return np.ascontiguousarray(rows).view(dtype).reshape(-1, width)
    out, views, accessors, meshes, fallback = b'', [], [], [], 0
    for mesh in gltf['meshes']:
        primitive, = mesh['primitives']
        position = array(primitive['attributes']['POSITION'], np.float32, 3)
        kind = {5123: np.uint16, 5125: np.uint32}[gltf['accessors'][primitive['indices']]['componentType']]
        index = array(primitive['indices'], kind, 1).ravel().astype(np.uint32)
        assert np.abs(position).max() < LIMIT
        ordered = np.zeros_like(index)
        mo.optimize_vertex_cache(ordered, index, vertex_count=len(position))
        vertex = np.zeros((len(position), 4), np.int16)
        vertex[:, :3] = np.round(position / LIMIT * 32767)
        # number vertices in the order triangles use them, which compresses best
        _, first = np.unique(ordered, return_index=True)
        order = ordered[np.sort(first)]
        rank = np.zeros(len(position), np.uint32)
        rank[order] = np.arange(len(order))
        vertex, ordered = np.ascontiguousarray(vertex[order]), rank[ordered]
        size = 2 if len(vertex) <= 65535 else 4
        for encoded, count, stride, mode, target in (
                (mo.encode_vertex_buffer(vertex, len(vertex), 8), len(vertex), 8, 'ATTRIBUTES', 34962),
                (mo.encode_index_buffer(ordered, len(ordered), len(vertex)), len(ordered), size, 'TRIANGLES', 34963)):
            out += b'\0' * (-len(out) % 4)
            view = {'buffer': 1, 'byteOffset': fallback, 'byteLength': count * stride, 'target': target,
                    'extensions': {EXTENSIONS[0]: {'buffer': 0, 'byteOffset': len(out), 'byteLength': len(encoded),
                                                   'byteStride': stride, 'count': count, 'mode': mode}}}
            if mode == 'ATTRIBUTES':
                view['byteStride'] = stride
            views.append(view)
            out += encoded
            fallback += count * stride + -(count * stride) % 4
        xyz = vertex[:, :3]
        accessors += [
            {'bufferView': len(views) - 2, 'componentType': 5122, 'normalized': True, 'count': len(vertex),
             'type': 'VEC3', 'min': xyz.min(0).tolist(), 'max': xyz.max(0).tolist()},
            {'bufferView': len(views) - 1, 'componentType': 5123 if size == 2 else 5125, 'count': len(ordered), 'type': 'SCALAR'}]
        meshes.append({'primitives': [{'attributes': {'POSITION': len(accessors) - 2}, 'indices': len(accessors) - 1}]})
    out += b'\0' * (-len(out) % 4)
    nodes = gltf['nodes']
    assert not any(k in n for n in nodes for k in ('matrix', 'scale', 'translation', 'rotation', 'children'))
    root = {'name': 'body', 'scale': [LIMIT] * 3, 'children': list(range(len(nodes)))}
    head = json.dumps({
        'asset': gltf['asset'], 'extensionsUsed': EXTENSIONS, 'extensionsRequired': EXTENSIONS,
        'scene': 0, 'scenes': [{'nodes': [len(nodes)]}], 'nodes': nodes + [root], 'meshes': meshes,
        'accessors': accessors, 'bufferViews': views,
        'buffers': [{'byteLength': len(out)}, {'byteLength': fallback, 'extensions': {EXTENSIONS[0]: {'fallback': True}}}],
    }, separators=(',', ':'), ensure_ascii=False).encode()
    head += b' ' * (-len(head) % 4)
    before = Path(path).stat().st_size
    Path(path).write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(head) + len(out))
                           + struct.pack('<I4s', len(head), b'JSON') + head + struct.pack('<I4s', len(out), b'BIN\0') + out)
    print(f'{path}: {before:,} -> {Path(path).stat().st_size:,} bytes')

if __name__ == '__main__':
    for name in sys.argv[1:]:
        pack(name)
