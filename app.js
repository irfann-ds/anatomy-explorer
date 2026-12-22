import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const $ = (id) => document.getElementById(id);
const canvas = $('view');

const BONE = '#e6d9bd';
const CARTILAGE = '#8fb4b8';
const materials = {
  selected: new THREE.MeshStandardMaterial({ color: 0xff8a5c, roughness: 0.55, side: THREE.DoubleSide }),
  context: new THREE.MeshStandardMaterial({ color: 0xc9d6d0, transparent: true, opacity: 0.1, depthWrite: false }),
  ghost: new THREE.MeshStandardMaterial({ color: 0xc9d6d0, transparent: true, opacity: 0.06, depthWrite: false }),
};

const parts = []; // { mesh (null until its layer has loaded), button, material, layer, name, region, group, common, text }
const layers = { muscles: 1, bones: 1, organs: 1, vessels: 1, nerves: 1 }; // opacity of each layer; 0 hides it
let selected = null;

// Each view shows the parts that pass its test. Views other than the skeleton add faint bones for orientation.
const inRegion = (...regions) => (p) => regions.includes(p.region);
const systems = [
  { id: 'body', name: 'Whole body', has: () => true },
  { id: 'skeleton', name: 'Skeleton', has: (p) => p.layer === 'bones' },
  { id: 'muscles', name: 'Muscles', has: (p) => p.layer === 'muscles' },
  { id: 'heart', name: 'Heart and vessels', has: (p) => p.layer === 'vessels' || p.region === 'Heart' },
  { id: 'brain', name: 'Brain and nerves', has: (p) => p.layer === 'nerves' || p.region === 'Brain' || p.region === 'Eyes' },
  { id: 'breathing', name: 'Breathing', has: (p) => p.region === 'Respiratory system' || p.name === 'Diaphragm' },
  { id: 'digestion', name: 'Digestion', has: inRegion('Digestive system') },
  { id: 'urinary', name: 'Urinary', has: inRegion('Urinary system') },
  { id: 'glands', name: 'Glands and immune', has: inRegion('Glands and lymphatic organs') },
  { id: 'reproductive', name: 'Reproductive', has: inRegion('Reproductive system') },
];
const fromHash = () => systems.find((s) => s.id === location.hash.slice(1)) ?? systems[0];
let system = fromHash();
let content = { systems: {}, parts: {}, groups: {}, sources: {} }; // descriptions and their sources, from content.json
let moved = false; // whether the visitor has moved the camera since the view was last framed

const BODY = new THREE.Box3(new THREE.Vector3(-0.81, -2.05, -0.3), new THREE.Vector3(0.81, 2.05, 0.3));

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
} catch (error) {
  $('status').textContent = 'This browser could not start WebGL, which the 3D view needs.';
  throw error;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x14201f);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment()).texture;
scene.environmentIntensity = 0.45;
const camera = new THREE.PerspectiveCamera(30, 1, 0.01, 100);
const light = new THREE.DirectionalLight(0xfff4e2, 2);
light.position.set(-1, 1.5, 2);
camera.add(light); // the light follows the viewer, so no side is ever dark
scene.add(camera);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;

// Camera: fly to frame a box from a given direction.
let flight = null;
function frame(box, direction, { padding = 1, instant = false } = {}) {
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  const vertical = THREE.MathUtils.degToRad(camera.fov / 2);
  const half = Math.min(vertical, Math.atan(Math.tan(vertical) * camera.aspect));
  const distance = (sphere.radius * padding) / Math.sin(half);
  const position = sphere.center.clone().addScaledVector(direction.clone().normalize(), distance);
  if (instant || matchMedia('(prefers-reduced-motion: reduce)').matches) {
    flight = null;
    camera.position.copy(position);
    controls.target.copy(sphere.center);
    return;
  }
  flight = { start: performance.now(), p0: camera.position.clone(), t0: controls.target.clone(), p1: position, t1: sphere.center };
}
controls.addEventListener('start', () => { flight = null; moved = true; });

const front = new THREE.Vector3(0, 0, 1);
function frameSystem(instant) {
  moved = false;
  const box = new THREE.Box3();
  if (system.id !== 'body') for (const p of parts) if (p.mesh && system.has(p)) box.expandByObject(p.mesh);
  if (box.isEmpty()) box.copy(BODY);
  frame(box, front, { padding: box.equals(BODY) ? 1 : 1.1, instant });
}

function paint() {
  for (const p of parts) {
    const opacity = layers[p.layer];
    p.material.opacity = opacity;
    p.material.transparent = opacity < 1;
    p.material.depthWrite = opacity === 1;
    if (!p.mesh) continue;
    const shown = system.has(p);
    p.mesh.material = p === selected ? materials.selected : selected ? materials.ghost : shown ? p.material : materials.context;
    // A part picked from the list shows even if its layer is hidden.
    p.mesh.visible = p === selected || (shown ? opacity > 0 : p.layer === 'bones');
  }
}

for (const layer of Object.keys(layers)) {
  $(layer).value = layers[layer] * 100;
  $(layer).addEventListener('input', () => {
    layers[layer] = $(layer).value / 100;
    paint();
  });
}

function flyTo(part) {
  frame(new THREE.Box3().setFromObject(part.mesh), camera.position.clone().sub(controls.target), { padding: 2.2 });
}

// The text for a part, or for the group it belongs to. Left and right share one text.
function describe(part) {
  const key = (text) => text.replace(/\b(right|left) /gi, '').toLowerCase();
  const own = content.parts[key(part.name)];
  const group = content.groups[key(`${part.region}/${part.group}`)];
  if (!own || own.more) return own ?? group;
  // Smaller parts have one line of their own, followed by what applies to their whole group.
  return {
    text: own.text,
    more: [['About this group', group.text], ...group.more],
    sources: [...new Set([...own.sources, ...group.sources])],
  };
}

function showInfo() {
  $('name').textContent = selected ? selected.name : system.name;
  $('common').textContent = selected?.common ? `Also called: ${selected.common}` : '';
  $('place').textContent = selected ? [selected.region, selected.group].filter(Boolean).join(', ') : '';
  const about = selected ? describe(selected) : content.systems[system.id];
  $('text').textContent = about?.text ?? '';
  $('more').replaceChildren(...(about?.more ?? []).flatMap(([title, text]) => {
    const heading = document.createElement('h3');
    heading.textContent = title;
    const paragraph = document.createElement('p');
    paragraph.textContent = text;
    return [heading, paragraph];
  }));
  $('sources').replaceChildren(...(about?.sources ?? []).map((id) => {
    const item = document.createElement('li');
    const link = document.createElement('a');
    link.href = content.sources[id].url;
    link.textContent = content.sources[id].title;
    item.append(link);
    return item;
  }));
  $('about').hidden = !about?.sources.length;
  for (const id of ['common', 'place', 'text']) $(id).hidden = !$(id).textContent;
  $('info').scrollTop = 0;
}

function select(part, { fly = false } = {}) {
  selected = part;
  if (part && !system.has(part)) {
    const next = systems.find((s) => s.id !== 'body' && s.has(part));
    history.pushState(null, '', `#${next.id}`);
    setSystem(next, { move: false });
  }
  paint();
  showInfo();
  for (const p of parts) p.button.setAttribute('aria-pressed', String(p === part));
  if (!part) return;
  part.button.closest('details').open = true;
  part.button.scrollIntoView({ block: 'nearest' });
  if (fly && part.mesh) flyTo(part);
}

function setSystem(next, { move = true } = {}) {
  system = next;
  if (move) $('search').value = '';
  if (selected && !system.has(selected)) selected = null;
  for (const link of $('systems').children) link.toggleAttribute('aria-current', link.dataset.id === system.id);
  $('systems').querySelector('[aria-current]').scrollIntoView({ block: 'nearest', inline: 'nearest' });
  document.title = system.id === 'body' ? 'Anatomy Explorer' : `${system.name} | Anatomy Explorer`;
  for (const layer of Object.keys(layers)) {
    const used = parts.some((p) => p.layer === layer && system.has(p));
    $(layer).hidden = $(layer).previousElementSibling.hidden = !used;
  }
  refreshList();
  paint();
  showInfo();
  for (const p of parts) p.button.setAttribute('aria-pressed', String(p === selected));
  if (move) frameSystem();
}

for (const { id, name } of systems) {
  const link = document.createElement('a');
  link.href = `#${id}`;
  link.dataset.id = id;
  link.textContent = name;
  $('systems').append(link);
}
addEventListener('hashchange', () => setSystem(fromHash()));

// A click selects; a drag only rotates.
let down = null;
canvas.addEventListener('pointerdown', (e) => { down = e.isPrimary ? { x: e.clientX, y: e.clientY } : null; });
canvas.addEventListener('pointerup', (e) => {
  if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) > 5) return;
  const r = canvas.getBoundingClientRect();
  const point = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2);
  const raycaster = new THREE.Raycaster();
  raycaster.setFromCamera(point, camera);
  const hits = raycaster
    .intersectObjects(parts.filter((p) => p.mesh?.visible && system.has(p)).map((p) => p.mesh), false)
    .map((hit) => parts.find((p) => p.mesh === hit.object));
  // Click through a faded layer to the more solid one behind it.
  select(hits.find((p) => layers[p.layer] >= 0.5) ?? hits[0] ?? null);
});

function buildList() {
  const regions = parts.reduce((m, p) => m.set(p.region, [...(m.get(p.region) ?? []), p]), new Map());
  let section = null;
  for (const [region, members] of regions) {
    if (section?.dataset.layer !== members[0].layer) {
      section = document.createElement('section');
      section.dataset.layer = members[0].layer;
      const heading = document.createElement('h2');
      heading.textContent = members[0].layer;
      section.append(heading);
      $('list').append(section);
    }
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    const count = document.createElement('span');
    count.textContent = members.length;
    summary.append(region, ' ', count);
    details.append(summary);
    for (const part of members) {
      part.button = document.createElement('button');
      part.button.type = 'button';
      part.button.textContent = part.name;
      part.button.onclick = () => select(part, { fly: true });
      details.append(part.button);
    }
    section.append(details);
  }
  const empty = document.createElement('p');
  empty.id = 'empty';
  empty.textContent = 'Nothing matches. Try part of a name, like “lung”, “rib” or “biceps”.';
  empty.hidden = true;
  $('list').append(empty);
}

function matches() {
  const words = $('search').value.toLowerCase().split(/\s+/).filter(Boolean);
  return parts.filter((p) => words.every((w) => p.text.includes(w)));
}
// Lists the current system's parts, or matches from the whole body while searching.
function refreshList() {
  const searching = $('search').value.trim() !== '';
  const found = new Set(searching ? matches() : parts.filter((p) => system.has(p)));
  for (const p of parts) p.button.hidden = !found.has(p);
  for (const details of $('list').querySelectorAll('details')) {
    const visible = details.querySelectorAll('button:not([hidden])').length;
    details.hidden = visible === 0;
    details.open = searching || found.size <= 30;
    details.querySelector('span').textContent = visible;
  }
  for (const section of $('list').querySelectorAll('section')) {
    section.hidden = !section.querySelector('details:not([hidden])');
  }
  $('empty').hidden = found.size > 0;
}
$('search').addEventListener('input', refreshList);
$('search').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && $('search').value.trim() && matches()[0]) select(matches()[0], { fly: true });
});

$('reset').onclick = () => {
  select(null);
  frameSystem();
};

new ResizeObserver(() => {
  const { clientWidth: w, clientHeight: h } = canvas.parentElement;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}).observe(canvas.parentElement);

renderer.setAnimationLoop((now) => {
  if (flight) {
    const t = Math.min((now - flight.start) / 700, 1);
    const k = t < 0 ? 0 : 1 - (1 - t) ** 3;
    camera.position.lerpVectors(flight.p0, flight.p1, k);
    controls.target.lerpVectors(flight.t0, flight.t1, k);
    if (t === 1) flight = null;
  }
  controls.update();
  renderer.render(scene, camera);
});

async function loadModel(layer) {
  const { scene: root } = await loader.loadAsync(`models/${layer}.glb`);
  root.traverse((mesh) => {
    if (!mesh.isMesh) return;
    mesh.geometry.computeVertexNormals();
    byId.get(layer + mesh.userData.fma).mesh = mesh;
  });
  scene.add(root);
  paint();
}

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const byId = new Map(); // layer + FMA id -> part
try {
  const order = Object.keys(layers);
  const texts = fetch('content.json').then((r) => r.json());
  const names = order.map((layer) => fetch(`models/${layer}.json`).then((r) => r.json()));
  for (const [i, layer] of order.entries()) {
    for (const [fma, { color, ...data }] of Object.entries(await names[i])) {
      const material = new THREE.MeshStandardMaterial({
        color: color ?? (/cartilage|disc /i.test(data.name) ? CARTILAGE : BONE),
        roughness: 0.65,
        side: THREE.DoubleSide,
      });
      const part = { ...data, layer, mesh: null, material, text: Object.values(data).join(' ').toLowerCase() };
      parts.push(part);
      byId.set(layer + fma, part);
    }
  }
  buildList();
  content = await texts;
  controls.minDistance = 0.13;
  controls.maxDistance = 18;
  setSystem(system);
  frameSystem(true);

  const pending = [...order];
  while (pending.length) {
    // What the current view needs comes first, then the bones it is placed against, then the rest.
    const layer = pending.find((l) => parts.some((p) => p.layer === l && system.has(p)))
      ?? pending.find((l) => l === 'bones') ?? pending[0];
    if (pending.length < order.length) $('status').textContent = `Loading ${layer}…`;
    await loadModel(layer);
    pending.splice(pending.indexOf(layer), 1);
    $('status').classList.add('more');
    if (selected?.layer === layer) flyTo(selected); // picked from the list before its model arrived
    else if (!selected && !moved && system.id !== 'body') frameSystem(true);
  }
  $('status').textContent = '';
} catch (error) {
  $('status').textContent = 'Part of the model could not be loaded. Check your connection and reload the page.';
  throw error;
}
