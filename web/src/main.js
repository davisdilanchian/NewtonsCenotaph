import * as THREE from 'three';
import { loadWorld, groundHeight, CENTER, SUN } from './world.js';
import { Player, RADIUS, WALK, RUN } from './player.js';
import { clamp, lerp, SCALE, cryptPlan, passageDepth } from './util.js';
import { makeSound } from './sound.js';
import { makePost } from './post.js';

const $ = (id) => document.getElementById(id);
const debug = new URLSearchParams(location.search).has('debug');
const touch = matchMedia('(pointer: coarse)').matches;
if (touch) document.body.classList.add('touch');

// three.js softens shadow edges by turning its samples a different way at every pixel, which prints a
// fine hatch across every soft edge. Nine fixed, overlapping samples give the same softness, smooth.
// Each sample is compared at the depth the surface itself has there, not the depth at the pixel: a wall
// the sun only grazes slopes steeply away through the map, and judged flat it shadows itself in stripes.
THREE.ShaderChunk.shadowmap_pars_fragment = THREE.ShaderChunk.shadowmap_pars_fragment.replace(
  /float phi = interleavedGradientNoise\( gl_FragCoord\.xy \) \* PI2;\s*shadow = \([\s\S]*?\) \* 0\.2;/,
  `vec3 sx = dFdx( shadowCoord.xyz ), sy = dFdy( shadowCoord.xyz );
   float det = sx.x * sy.y - sx.y * sy.x;
   vec2 slope = abs( det ) > 1e-14 ? vec2( sy.y * sx.z - sx.y * sy.z, sx.x * sy.z - sy.x * sx.z ) / det : vec2( 0.0 );
   float lean = min( dot( abs( slope ), texelSize ), 0.002 );      // and a texel's worth of that slope toward the sun, since each texel holds one depth for its whole width
   shadow = 0.0;
   for ( int i = -1; i <= 1; i ++ ) for ( int j = -1; j <= 1; j ++ ) {
     vec2 o = vec2( float( i ), float( j ) ) * radius * 0.7;
     shadow += texture( shadowMap, vec3( shadowCoord.xy + o, shadowCoord.z + lean + clamp( dot( slope, o ), -0.002, 0.002 ) ) );
   }
   shadow /= 9.0;`);

// the scene is drawn to a floating-point image where the machine allows, and smoothed there; otherwise straight to the screen
const floats = !!document.createElement('canvas').getContext('webgl2')?.getExtension('EXT_color_buffer_float');
const renderer = new THREE.WebGLRenderer({ antialias: !floats, stencil: true, reversedDepthBuffer: true, powerPreference: 'high-performance', preserveDrawingBuffer: debug });

renderer.setSize(innerWidth, innerHeight);
renderer.toneMapping = THREE.NeutralToneMapping;
renderer.toneMappingExposure = 0.75;
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.shadowMap.autoUpdate = false;
document.body.prepend(renderer.domElement);
const post = makePost(renderer);
const canvas = renderer.domElement;

let FOV = 55;                                   // vertical; [ and ] change it
try { FOV = clamp(+localStorage.getItem('fov') || FOV, 35, 100); } catch { /* storage can be blocked */ }
const camera = new THREE.PerspectiveCamera(FOV, innerWidth / innerHeight, 0.07, 24000);
camera.layers.enable(1);                        // layer 1 is what only the eye sees, not the basin's reflection
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  post.setSize();
});

const DAY = 2400;                               // seconds for the sun to cross the sky
const metres = (v) => `${Math.round(v)} m`;

// Places, as feet position and what you face on arrival.
const PLACES = [
  { name: 'The approach', note: `Reflecting basin, ${metres(730)} out`, at: [0, 0, 731], look: [0, 60, 0] },
  { name: 'The main stair', note: `${metres(42)} wide`, at: [0, 0, 172], look: [0, 40, 0] },
  { name: 'The arch', note: `The way in: ${metres(104)} level to the sarcophagus`, at: [0, 5.5, 118], look: [0, 12, 0] },
  { name: 'Inside the sphere', note: 'The sky at Newton’s birth, cut through the vault', at: [7, 14, 19], look: [0, 17, 0] },
  { name: 'The bridge', note: `${metres(46.5)} up, before the front stair block`, at: [-20, 46.5, 104], look: [0, 50, 0] },
  { name: 'The drum terrace', note: 'Four rows of cypress', at: [-66, 46.5, 64], look: [-94, 47, 0] },
  { name: 'The upper tier', note: `${metres(64)} up, against the sphere`, at: [-49, 64, 58.4], look: [40, 66, 70] },
  { name: 'The long passage', note: `${metres(119)} from the east side to the sarcophagus`, at: [123, 5.5, 0], look: [0, 7, 0] },
];

// Boullée's six sheets on the title screen.
const SHEETS = [
  { file: 'perspective', name: 'Perspective', alt: 'The sphere rising above its cypress-ringed terraces under a dark sky' },
  { file: 'elevation', name: 'Elevation', alt: 'Front elevation of the sphere on a stepped circular base ringed with cypresses' },
  { file: 'plan', name: 'Plan', alt: 'Plan from above, with the rings of cypresses around the sphere' },
  { file: 'section-day', name: 'Section by day', alt: 'Section through the sphere, its dark vault pierced with stars' },
  { file: 'section-night', name: 'Section by night', alt: 'Section through the sphere, lit by a blazing armillary sphere hung at its centre' },
  { file: 'interior', name: 'Interior', alt: 'The starry vault seen from inside, with tiny figures at the sarcophagus' },
];
let sheetTimer = 0;
// Only the drawing on show is fetched while the cenotaph loads; the others follow once it has.
const fetchSheet = (img) => { if (!img.src) img.src = img.dataset.src; };
const sheetsLater = () => document.querySelectorAll('#sheet img').forEach(fetchSheet);

function showSheets() {
  const pictures = [], thumbs = [];
  const pick = (n) => {
    fetchSheet(pictures[n]);
    pictures.forEach((img, i) => img.classList.toggle('on', i === n));
    thumbs.forEach((b, i) => b.setAttribute('aria-pressed', i === n));
    $('sheetName').textContent = SHEETS[n].name;
    current = n;
  };
  let current = 0;
  SHEETS.forEach((s, i) => {
    const img = new Image();
    img.alt = s.alt;
    img.dataset.src = `assets/sheets/${s.file}.jpg`;
    $('sheet').append(img); pictures.push(img);
    const b = document.createElement('button');
    b.setAttribute('aria-label', s.name);
    b.innerHTML = `<img src="assets/sheets/small/${s.file}.webp" alt="">`;
    b.addEventListener('click', () => { clearInterval(sheetTimer); pick(i); });
    $('thumbs').append(b); thumbs.push(b);
  });
  pick(0);
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
    sheetTimer = setInterval(() => pick((current + 1) % SHEETS.length), 6000);
}

let world, player, dayClock = 0.2, shadowClock = 0, wasInVoid = false, shaftLight = 0;
const lightProbe = { color: new THREE.Color(), intensity: 1 };
const shadowSun = new THREE.Vector3();
const keys = new Set();
const input = { x: 0, y: 0, run: false, jump: false };
const touchMove = { x: 0, y: 0 };
const EYE = 1.63 / SCALE;
const sound = makeSound();
let pace = 0, footfall = false, landing = 0;
let time = 0, stride = 0, bob = 0, started = false;


// On a phone the screen is a window into the space: turn to look, and walk for real to move.
// A web page can't track a phone's position, but it can feel each step and which way it faces.
const gyro = { on: false, align: false, alpha: 0, beta: 0, gamma: 0, offset: 0 };
const DEG = Math.PI / 180, tilt = new THREE.Euler(), held = new THREE.Quaternion(), roll = new THREE.Quaternion(), turn = new THREE.Quaternion(), facing = new THREE.Vector3();
const flat = new THREE.Quaternion(-Math.SQRT1_2, 0, 0, Math.SQRT1_2), UP = new THREE.Vector3(0, 1, 0), OUT = new THREE.Vector3(0, 0, 1);
// Each real step sets the pace from the time since the last one, and you keep walking at that pace
// for as long as the steps keep coming. When they stop, you slow to a halt over half a second.
const STRIDE = 1.1;                                  // model units a step carries you, about 3 m
// The on-screen stick and real steps never drive at once: while a thumb is on the stick, and for a
// moment after it lets go, the stick alone moves you, and the shake of holding and pressing the phone
// is not taken for footsteps.
const steps = { last: -1e9, gap: 0.7, speed: 0, stickUntil: -1e9 };
const onStick = (now) => now < steps.stickUntil;
function stepTaken(now) {
  if (onStick(now)) return;
  const since = (now - steps.last) / 1000;
  if (since < 1.6) steps.gap += (clamp(since, 0.35, 1.2) - steps.gap) * 0.5;
  steps.last = now; footfall = true;
}
function stepPace(dt) {
  if (onStick(performance.now())) { steps.speed = 0; steps.last = -1e9; return 0; }
  const since = (performance.now() - steps.last) / 1000, going = since < steps.gap * 1.4 + 0.15;
  steps.speed += ((going ? STRIDE / steps.gap : 0) - steps.speed) * (1 - Math.exp(-dt * (going ? 4 : 3)));
  if (steps.speed < 0.02) steps.speed = 0;
  return steps.speed;
}

function startPhoneSensors() {
  const listenTurn = () => addEventListener('deviceorientation', (e) => {
    if (e.alpha === null) return;
    Object.assign(gyro, { alpha: e.alpha, beta: e.beta, gamma: e.gamma });
    if (!gyro.on) { gyro.on = gyro.align = true; $('phone').classList.add('on'); setTimeout(() => $('phone').classList.remove('on'), 15000); }
  });
  const listenSteps = () => {
    let level = 9.8, smooth = 9.8, armed = true, last = 0;
    addEventListener('devicemotion', (e) => {
      const a = e.accelerationIncludingGravity;
      if (!a || a.x === null) return;
      const size = Math.hypot(a.x, a.y, a.z), now = performance.now();
      smooth += (size - smooth) * 0.35;              // steady the hand's jitter, so one step isn't counted twice
      level += (size - level) * 0.04;
      const rise = smooth - level;
      if (armed && rise > 1.0 && now - last > 280) { stepTaken(now); last = now; armed = false; } else if (rise < 0.2) armed = true;
    });
  };
  const askTurn = window.DeviceOrientationEvent?.requestPermission, askSteps = window.DeviceMotionEvent?.requestPermission;   // iPhones ask first, and only from a tap
  if (askTurn) askTurn.call(DeviceOrientationEvent).then((state) => { if (state === 'granted') listenTurn(); }).catch(() => {}); else listenTurn();
  if (askSteps) askSteps.call(DeviceMotionEvent).then((state) => { if (state === 'granted') listenSteps(); }).catch(() => {}); else listenSteps();
  setTimeout(() => { if (!gyro.on) document.body.classList.add('no-sensors'); }, 2500);   // no sensors: fall back to the on-screen stick
}

function gyroView() {
  const screenAngle = (screen.orientation?.angle ?? window.orientation ?? 0) * DEG;
  tilt.set(gyro.beta * DEG, gyro.alpha * DEG, -gyro.gamma * DEG, 'YXZ');
  held.setFromEuler(tilt).multiply(flat).multiply(roll.setFromAxisAngle(OUT, -screenAngle));
  if (gyro.align) {                                  // keep looking where the arrival faces, however the phone is held
    facing.set(0, 0, -1).applyQuaternion(held);
    gyro.offset = player.yaw - Math.atan2(-facing.x, -facing.z);
    gyro.align = false;
  }
  camera.quaternion.copy(turn.setFromAxisAngle(UP, gyro.offset)).multiply(held);
  facing.set(0, 0, -1).applyQuaternion(camera.quaternion);
  player.yaw = Math.atan2(-facing.x, -facing.z);     // you walk the way the phone faces
  player.pitch = Math.asin(clamp(facing.y, -1, 1));
}

function arrive(p) {
  player.place({ x: p.at[0], y: p.at[1], z: p.at[2] }, { x: p.look[0], z: p.look[2] });
  player.pitch = 0.16;
  gyro.align = true;
  show(p);
}

function teleport(i) {
  arrive(PLACES[i]);
}

function show(p) { $('whereName').textContent = p.name; $('whereNote').textContent = p.note; }

// in the passages: the four of them, each as it climbs under the dais
function underground() {
  const { x, z } = player.pos;
  return player.feet < 13.9 && passageDepth(x, z) > 2;
}

// the crypt inside the dais, under the sarcophagus, and its four ways out to the doorways
function inCrypt() {
  const { x, z } = player.pos;
  return player.feet > 13.5 && player.feet < 17 && cryptPlan(x, z, 0.1) && Math.max(Math.abs(x), Math.abs(z)) < 15.4;
}

// what is underfoot, from the plan: paving and stairs, the gravel walks, or the meadow
function surface() {
  const { x, z } = player.pos, feet = player.feet, ax = Math.abs(x);
  if (inSphere() || underground()) return 'stone';
  if (feet > 63.5) return 'gravel';
  if (feet > 47) return 'stone';
  if (feet > 44) return ax < 45 && z > 95 ? 'stone' : 'gravel';
  if (feet > 0.6) return 'stone';
  if (ax < 40 && z > 157 && z < 205 || ax > 22 && ax < 30 && z > 205 && z < 720 || ax < 40 && z > 720 && z < 745) return 'gravel';
  return ax >= 20 && ax <= 22 && z > 205 && z < 720 ? 'stone' : 'grass';
}

// a footfall for each step taken, one for each real step on a phone, and a heavier one on landing
function footsteps(dt) {
  if (!started) return;
  if (player.airTime > 0.25) landing = Math.max(landing, player.airTime);
  else if (landing && player.airTime === 0) { sound.step(surface(), clamp(0.8 + landing, 1, 1.6)); landing = 0; pace = 0; }
  if (footfall) { footfall = false; sound.step(surface(), 0.9); return; }
  if (steps.speed > 0 || player.airTime > 0.12 || player.speed < 0.2 * WALK) { pace = 0.5; return; }
  pace += dt * Math.min((player.speed * SCALE) / 1.5, 3.4);     // a pace of about 1.5 m, at most 3.4 a second
  if (pace >= 1) { pace -= 1; sound.step(surface(), clamp(0.6 + (0.4 * player.speed) / RUN, 0.6, 1)); }
}

// in the void: anywhere above the floor inside the shell, right out to its foot
function inSphere() { return player.pos.distanceTo(CENTER) < 67 && !underground(); }

function placeLabel(feet) {
  const r = Math.hypot(player.pos.x, player.pos.z);
  if (inCrypt()) return { name: 'Beneath the sarcophagus', note: 'Four stairs come up here from the four passages; a doorway leads out through each face of the dais' };
  if (inSphere()) return PLACES[3];
  if (underground()) return PLACES[2];
  if (feet > 60) return PLACES[6];
  if (feet > 44) return r > 105 || Math.abs(player.pos.x) > 45 ? PLACES[5] : PLACES[4];
  if (feet > 4.5 && r < 160) return { name: 'The ground terrace', note: `Ø${metres(315)}, four rows of cypress` };
  if (player.pos.z > 200 && Math.abs(player.pos.x) < 45) return PLACES[0];
  return { name: 'The meadow', note: `${metres(r)} from the sphere` };
}

function look(dx, dy) {
  if (gyro.on) { gyro.offset -= dx * 0.0022; return; }
  player.yaw -= dx * 0.0022;
  player.pitch = clamp(player.pitch - dy * 0.0022, -1.5, 1.5);
}

function readInput() {
  const k = (...c) => c.some((v) => keys.has(v));
  input.y = (k('KeyW', 'ArrowUp') ? 1 : 0) - (k('KeyS', 'ArrowDown') ? 1 : 0) + touchMove.y;
  input.x = (k('KeyD', 'ArrowRight') ? 1 : 0) - (k('KeyA', 'ArrowLeft') ? 1 : 0) + touchMove.x;
  input.run = k('ShiftLeft', 'ShiftRight') || Math.hypot(touchMove.x, touchMove.y) > 0.92;
}

function updateCamera(dt) {
  const p = player.pos, grounded = player.airTime < 0.12;
  stride = lerp(stride, grounded ? Math.min(1, player.speed / WALK) : 0, Math.min(1, dt * 10));
  bob += dt * Math.min(player.speed * SCALE, 9.5) * 2.1;
  camera.position.set(
    p.x + Math.cos(player.yaw) * Math.cos(bob) * 0.012 / SCALE * stride,
    p.y - RADIUS + EYE + Math.abs(Math.sin(bob)) * 0.04 / SCALE * stride - player.dip,
    p.z - Math.sin(player.yaw) * Math.cos(bob) * 0.012 / SCALE * stride);
  if (gyro.on) gyroView(); else camera.rotation.set(player.pitch, player.yaw, 0, 'YXZ');
  const fov = FOV + clamp((player.speed - WALK * 2) / (RUN - WALK * 2), 0, 1) * 4.8;
  if (Math.abs(camera.fov - fov) > 0.05) { camera.fov = lerp(camera.fov, fov, Math.min(1, dt * 6)); camera.updateProjectionMatrix(); }
}

// Nothing is assumed about the machine. Four levels of picture, from a phone with no real graphics
// chip to a desktop card; the page guesses one from what the browser says of the hardware, then
// watches its own frame rate: it steps down as soon as it can't hold 45 a second, and tries a step up
// only after a long steady run, never back to a level it has already fallen from. Q sets it by hand.
const QUALITY = [
  { name: 'Lowest', ratio: 0.75, post: false, glow: false, samples: 0, shadow: 1024, step: 0.08, mirror: 0, near: 16, shafts: 250, casts: false },
  { name: 'Low', ratio: 1, post: true, glow: false, samples: 0, shadow: 2048, step: 0.03, mirror: 256, near: 24, shafts: 600, casts: true },
  { name: 'Medium', ratio: 1.25, post: true, glow: true, samples: 4, shadow: 2048, step: 0.015, mirror: 512, near: 34, shafts: 1600, casts: true },
  { name: 'High', ratio: 1.75, post: true, glow: true, samples: 4, shadow: 4096, step: 0.01, mirror: 1024, near: 45, shafts: 1600, casts: true },
];
function guessQuality() {
  let chip = '';
  try {
    const gl = document.createElement('canvas').getContext('webgl2'), info = gl?.getExtension('WEBGL_debug_renderer_info');
    chip = (info && gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) || '';
  } catch { /* some browsers hide it */ }
  const cores = navigator.hardwareConcurrency || 4, memory = navigator.deviceMemory || 4;
  if (/swiftshader|llvmpipe|software|basic render/i.test(chip)) return 0;          // no graphics chip at all
  if (touch) return /apple/i.test(chip) || (cores >= 8 && memory >= 6) ? 2 : 1;
  if (/nvidia|geforce|rtx|gtx|radeon (rx|pro)|apple m\d|arc\b/i.test(chip)) return 3;
  return cores <= 2 || memory <= 2 ? 1 : 2;                                           // built-in graphics, or nobody's telling
}
const forced = new URLSearchParams(location.search).get('q');
let chosen = null;                               // set by hand, or null while the page looks after it
try { const v = localStorage.getItem('quality'); if (v !== null && v !== '') chosen = clamp(+v, 0, 3); } catch { /* storage can be blocked */ }
if (forced !== null) chosen = clamp(+forced || 0, 0, 3);
let quality = chosen ?? guessQuality(), ceiling = 3, ratio = 1, trim = 1, TREES_NEAR = 45, SHADOW_STEP = 0.0002;
function setQuality(level) {
  quality = level;
  const q = QUALITY[level];
  ratio = Math.min(devicePixelRatio, q.ratio) * trim;
  renderer.setPixelRatio(ratio);
  post.set(q.post, q.glow, q.samples);
  TREES_NEAR = q.near; SHADOW_STEP = THREE.MathUtils.degToRad(q.step);
  world?.setQuality(q);
  shadowClock = 0;
  if ($('quality')) $('quality').firstChild.textContent = `◐ ${chosen === null ? 'Auto' : q.name}`;
}
function cycleQuality() {                        // Auto, then each level from the best down
  chosen = chosen === null ? 3 : chosen === 0 ? null : chosen - 1;
  try { localStorage.setItem('quality', chosen ?? ''); } catch { /* storage can be blocked */ }
  trim = 1; ceiling = 3; steady = 0;
  setQuality(chosen ?? guessQuality());
  $('whereNote').textContent = chosen === null ? `Picture quality: automatic (now ${QUALITY[quality].name.toLowerCase()})` : `Picture quality: ${QUALITY[quality].name.toLowerCase()}`;
}

let frames = 0, fpsClock = 0, settle = 2, steady = 0, age = 0;
function adapt(dt) {
  frames++; fpsClock += dt; age += dt;
  if (fpsClock < (age < 8 ? 1 : 2)) return;      // quick to judge at first, when a wrong guess hurts most
  const fps = frames / fpsClock;
  if (debug) window.walk.fps = fps;
  frames = 0; fpsClock = 0;
  if (debug || document.hidden) return;
  if (settle > 0) { settle--; return; }          // the moment after a change is spent compiling, and proves nothing
  if (fps < 45) {
    steady = 0; settle = 1;
    if (chosen === null && quality > 0) { ceiling = quality - 1; setQuality(quality - 1); }
    else if (fps < 30 && trim > 0.55) { trim = Math.max(0.55, trim - 0.15); setQuality(quality); }      // nothing left to give up but sharpness
  } else if (chosen === null && fps > 57 && quality < ceiling && ++steady >= 6) { steady = 0; settle = 2; setQuality(quality + 1); }
}

let hold = false;                               // the test hooks can stop the clock and step it themselves
const timer = new THREE.Timer();
function frame() {
  requestAnimationFrame(frame);
  timer.update();
  wall = Math.min(timer.getDelta(), 0.5);
  if (!hold) tick(Math.min(wall, 0.05));
}

function simulate(dt) {
  readInput();
  const paced = stepPace(dt);
  if (paced > 0) { input.y = 1; input.speed = paced; } else input.speed = undefined;
  player.update(dt, input);
}

let wall = 0, sunRuns = false;                  // the time really gone by since the last frame, and whether T has set the sun running
function tick(dt, draw = true) {
  time += dt;
  if (started) simulate(dt);
  updateCamera(dt);
  footsteps(dt);

  const p = player.pos;
  // the sun crosses the sky and back; holding T hurries it along
  dayClock += (sunRuns ? Math.max(dt, wall) * 120 : dt) / DAY;   // by the clock, so a slow machine sees the same day
  const leg = dayClock % 2;
  world.setSun(leg < 1 ? leg : 2 - leg);

  const inVoid = inSphere();
  sound.setRoom(underground() || inCrypt() ? 'passage' : inVoid ? 'void' : 'open');
  if (inVoid !== wasInVoid) { wasInVoid = inVoid; shadowClock = 0; }
  world.shadowsClose(inVoid);
  world.showVault(inVoid || shaftLight > 0 || underground() || inCrypt());
  world.hazy(!(inVoid || underground() || inCrypt()));
  // the bores' light rises and falls over a second and a half, seen from the passage as well as inside
  const near = inVoid || (underground() && Math.hypot(p.x, p.z) < 90);
  shaftLight = clamp(shaftLight + (near ? dt : -dt) / 1.5, 0, 1);
  world.shafts.fade.value = shaftLight * shaftLight * (3 - 2 * shaftLight);
  world.shafts.mesh.visible = shaftLight > 0;
  if (shaftLight > 0) {
    lightProbe.color.copy(world.sun.color); lightProbe.intensity = world.sunStrength();
    world.tomb.intensity = world.shafts.update(SUN, lightProbe) * 14 * world.shafts.fade.value;
  } else world.tomb.intensity = 0;
  // outdoors the sun's shadows follow it, redrawn whenever it has moved a fraction of one of their texels
  if (!inVoid && (shadowClock <= 0 || SUN.angleTo(shadowSun) > SHADOW_STEP)) { shadowClock = 1; shadowSun.copy(SUN); world.refresh(); }

  world.water.material.uniforms.time.value = time;
  world.lamps.material.uniforms.t.value = time;
  world.shafts.scale.value = renderer.domElement.height / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
  world.birds.focal.value = world.shafts.scale.value;
  world.lamps.material.uniforms.scale.value = renderer.domElement.height / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
  world.sky.material.uniforms.time.value = time;
  world.sky.clouds.update(SUN, time);
  world.fire.update(dt, time, camera);
  world.birds.update(dt, time);
  world.visitors.update(dt, camera, { x: p.x, z: p.z, feet: player.feet });

  camera.updateMatrixWorld();
  world.trees.update(camera, p.x, p.z, TREES_NEAR, underground() || inCrypt());

  const label = placeLabel(player.feet);
  if ($('whereName').textContent !== label.name) show(label);
  if (draw) { post.render(world.scene, camera, time); world.trees.castShadows(false); }
  adapt(dt);
}

function bindControls() {
  addEventListener('keydown', (e) => {
    if (e.repeat) return;
    keys.add(e.code);
    if (e.code === 'Space') { input.jump = true; e.preventDefault(); }
    if (e.code === 'KeyR') teleport(0);
    if (e.code === 'KeyM') toggleMusic();
    if (e.code === 'KeyT') { sunRuns = !sunRuns; $('whereNote').textContent = sunRuns ? 'The sun is running: a day in twenty seconds. T stops it' : 'The sun at its own pace again'; }
    if (e.code === 'KeyQ') cycleQuality();
    if (e.code === 'BracketLeft' || e.code === 'BracketRight') {
      FOV = clamp(FOV + (e.code === 'BracketRight' ? 5 : -5), 35, 100);
      $('whereNote').textContent = `Field of view ${FOV}°`;
      try { localStorage.setItem('fov', FOV); } catch { /* storage can be blocked */ }
    }
    const n = +e.key;
    if (n >= 1 && n <= PLACES.length) teleport(n - 1);
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());

  // mouse: pointer lock when offered, plain drag otherwise
  let dragging = false;
  canvas.addEventListener('mousedown', () => { dragging = true; if (!touch && document.pointerLockElement !== canvas) canvas.requestPointerLock?.()?.catch?.(() => {}); });
  addEventListener('mouseup', () => { dragging = false; });
  addEventListener('mousemove', (e) => { if (document.pointerLockElement === canvas || dragging) look(e.movementX, e.movementY); });

  // touch: left stick, drag anywhere else to look
  const stick = $('stick'), nub = stick.firstElementChild;
  let stickId = null, lookId = null, lx = 0, ly = 0;
  const moveNub = (t) => {
    const r = stick.getBoundingClientRect(), max = r.width / 2;
    let x = t.clientX - r.left - max, y = t.clientY - r.top - max; const l = Math.hypot(x, y);
    if (l > max) { x *= max / l; y *= max / l; }
    nub.style.transform = `translate(${x}px,${y}px)`;
    touchMove.x = x / max; touchMove.y = -y / max;
    steps.stickUntil = Infinity;
  };
  stick.addEventListener('touchstart', (e) => { stickId = e.changedTouches[0].identifier; moveNub(e.changedTouches[0]); e.preventDefault(); }, { passive: false });
  canvas.addEventListener('touchstart', (e) => { const t = e.changedTouches[0]; lookId = t.identifier; lx = t.clientX; ly = t.clientY; }, { passive: true });
  addEventListener('touchmove', (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === stickId) moveNub(t);
      if (t.identifier === lookId) { look((t.clientX - lx) * 2.2, (t.clientY - ly) * 2.2); lx = t.clientX; ly = t.clientY; }
    }
  }, { passive: true });
  const lift = (e) => {                             // a touch let go, or taken away by the system
    for (const t of e.changedTouches) {
      if (t.identifier === stickId) { stickId = null; touchMove.x = touchMove.y = 0; nub.style.transform = ''; steps.stickUntil = performance.now() + 900; }
      if (t.identifier === lookId) lookId = null;
    }
  };
  addEventListener('touchend', lift); addEventListener('touchcancel', lift);
  $('jump').addEventListener('touchstart', (e) => { input.jump = true; e.preventDefault(); }, { passive: false });

  $('music').addEventListener('click', toggleMusic);
  $('quality').addEventListener('click', cycleQuality);
  showMusic();
  const openPlaces = (open) => { $('places').classList.toggle('open', open); $('placesBtn').setAttribute('aria-expanded', open); };
  $('placesBtn').addEventListener('click', () => openPlaces(!$('places').classList.contains('open')));
  PLACES.forEach((p, i) => {
    const b = document.createElement('button');
    b.innerHTML = `${p.name}<kbd>${i + 1}</kbd>`;
    b.addEventListener('click', () => { teleport(i); openPlaces(false); });
    $('places').append(b);
  });
  // full screen where the browser allows it; an iPhone instead runs full screen from the home screen
  const root = document.documentElement, request = root.requestFullscreen ?? root.webkitRequestFullscreen;
  if (request) {
    $('full').hidden = false;
    $('full').addEventListener('click', () => (document.fullscreenElement || document.webkitFullscreenElement) ? (document.exitFullscreen ?? document.webkitExitFullscreen).call(document) : fullScreen());
  }
}

function fullScreen() {
  const root = document.documentElement, request = root.requestFullscreen ?? root.webkitRequestFullscreen;
  try { request?.call(root, { navigationUI: 'hide' })?.catch?.(() => {}); } catch { /* refused: carry on in the page */ }
}

function showMusic() { $('music').setAttribute('aria-pressed', sound.musicOn); }
function toggleMusic() {
  const on = sound.toggleMusic();
  showMusic();
  $('whereNote').textContent = on ? 'Music: Haydn, The Creation, “Chaos” and “Let there be light”' : 'Music off';
}

async function start() {
  const bar = $('bar'), shown = (f) => { const pc = Math.round(f * 100); bar.firstElementChild.style.width = `${pc}%`; bar.querySelector('b').textContent = `${pc}%`; bar.setAttribute('aria-valuenow', pc); };
  world = await loadWorld(renderer, shown);
  player = new Player({ bvh: world.bvh, groundHeight, treeHash: world.trees.hash });
  bindControls();

  arrive(PLACES[0]);
  world.fire.update(0.016, 0, camera);
  renderer.shadowMap.needsUpdate = true;
  setQuality(quality);
  renderer.setRenderTarget(post.on ? post.target : null);
  await renderer.compileAsync(world.scene, camera);
  updateCamera(0.016);
  camera.updateMatrixWorld();
  world.trees.update(camera, player.pos.x, player.pos.z, TREES_NEAR, false);
  post.render(world.scene, camera);
  world.trees.castShadows(false);
  if (debug) window.walk = { THREE, player, keys, input, world, camera, teleport, renderer, post, fps: 0, PLACES, simulate, tick, look, gyro, sound, surface, step: () => stepTaken(performance.now()), steps,
    hold: (on) => { hold = on; }, setDay: (u) => { dayClock = u; }, setFov: (v) => { FOV = v; camera.fov = v; camera.updateProjectionMatrix(); } };
  frame();

  world.loadDetail();
  sheetsLater();
  $('bar').style.display = 'none';
  const enter = $('enter');
  enter.hidden = false;
  enter.focus({ preventScroll: true });
  enter.addEventListener('click', () => {
    clearInterval(sheetTimer);
    $('intro').classList.add('gone');
    $('hud').classList.add('on');
    started = true;
    setTimeout(() => $('keys').classList.add('faded'), 15000);   // the controls stay up for a quarter of a minute, whatever is pressed
    sound.start();
    if (touch) { fullScreen(); startPhoneSensors(); }
    else canvas.requestPointerLock?.()?.catch?.(() => {});
  });
}

showSheets();
start().catch((e) => {
  console.error(e);
  const box = $('err');
  box.hidden = false;
  box.textContent = 'This page needs WebGL 2. It could not start in this browser.';
});
