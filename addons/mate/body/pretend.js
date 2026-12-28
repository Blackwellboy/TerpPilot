'use strict'
/* A small made-up world to try the thinking in: seeds, tool rules, day and night, lava, water, sand that falls, one skeleton, one creeper, digging that never comes back, and for the evening cows, sheep, a furnace, chests, beds and doors.
   It counts what was mined and every death itself, so nobody has to believe the body. It is not Minecraft and proves nothing about playing it.
   A body in the real game takes the place of this file: the same look, report, find, route, begin and cancel. */
const { named, FROM, RECIPES, ANY, makeable, best, fuel } = require('./plan'), { FLAG, house } = require('./house')

const W = 40, H = 34, TICKS = 20, DAY = 24000
const AIR = 0, DIRT = 1, STONE = 2, LOG = 3, COAL = 4, IRON = 5, LAVA = 6, WATER = 7, SAND = 8, ROCK = 9, COBBLE = 10, TABLE = 11, TORCH = 12, PLANK = 13, FURNACE = 14, CHEST = 15, BED = 16, DOOR = 17, AJAR = 18, WOOL = 19
const NAMES = ['air', 'dirt', 'stone', 'log', 'coal_ore', 'iron_ore', 'lava', 'water', 'sand', 'bedrock', 'cobblestone', 'crafting_table', 'torch', 'planks', 'furnace', 'chest', 'bed', 'door', 'open_door', 'wool']
const CODE = Object.fromEntries(NAMES.map((n, i) => [n, i]))
const OPEN = NAMES.map((_, i) => i === AIR || i === LAVA || i === WATER || i === TORCH || i === AJAR)
const WHAT = NAMES.map((_, i) => (OPEN[i] ? FLAG.OPEN : 0) | (i === AIR || i === WATER ? FLAG.FREE : 0) | (i === LAVA ? FLAG.LAVA : i === WATER ? FLAG.WATER : i === SAND ? FLAG.FALLS : 0) | ([DIRT, STONE, COAL, IRON, SAND].includes(i) ? FLAG.WILD : 0) | (i === DOOR || i === AJAR ? FLAG.DOOR | FLAG.NOFLOOR : 0))          // for the house
const DROPS = { [DIRT]: 'dirt', [STONE]: 'cobblestone', [LOG]: 'log', [COAL]: 'coal', [IRON]: 'raw_iron', [SAND]: 'sand', [COBBLE]: 'cobblestone', [TABLE]: 'crafting_table', [TORCH]: 'torch', [PLANK]: 'planks', [FURNACE]: 'furnace', [CHEST]: 'chest', [BED]: 'bed', [DOOR]: 'door', [AJAR]: 'door', [WOOL]: 'wool' }
const HARD = { [STONE]: [150, 23, 12], [COBBLE]: [200, 30, 15], [COAL]: [300, 45, 23], [IRON]: [300, 45, 23], [LOG]: [60, 60, 60], [TABLE]: [50, 50, 50], [PLANK]: [60, 60, 60], [TORCH]: [1, 1, 1], [FURNACE]: [350, 53, 26], [CHEST]: [75, 75, 75], [BED]: [6, 6, 6], [DOOR]: [90, 90, 90], [AJAR]: [90, 90, 90], [WOOL]: [24, 24, 24] }       // ticks: by hand, with wood, with stone
const USES = { wooden_pickaxe: 59, stone_pickaxe: 131, stone_sword: 131, iron_pickaxe: 250, iron_sword: 250 }
const SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]]
const ROUND = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]
const at = (x, y, z) => x + W * (z + W * y)
const cell = i => ({ x: i % W, y: Math.floor(i / (W * W)), z: Math.floor(i / W) % W })
const far = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
const dice = seed => () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296 }
const compass = (a, b) => { const x = b.x - a.x, z = b.z - a.z, y = b.y - a.y, turn = Math.round(Math.atan2(x, -z) / Math.PI * 4 + 8) % 8; return Math.hypot(x, z) < 1.5 ? (y > 0 ? 'above' : y < 0 ? 'below' : 'here') : ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'][turn] }

class World {
  /* hang: how often a dig never comes back, or a function that says so for an action. sloppy: how often a way leads past lava, over a cliff or straight down. */
  constructor ({ seed = 1, hang = 0.02, sloppy = 0.08, mobs = true, clock, evening = false } = {}) {
    this.r = dice(seed * 7919 + 13); this.hang = hang; this.sloppy = sloppy
    this.time = clock ?? Math.floor(this.r() * 12000); this.age = 0
    this.map = new Uint8Array(W * W * H); this.hot = new Uint8Array(W * W * H); this.where = Object.fromEntries([LOG, COAL, IRON, LAVA, WATER, TABLE, TORCH, FURNACE, CHEST, BED].map(c => [c, new Set()]))
    this.mined = {}; this.deaths = 0; this.killed = 0; this.how = ''; this.due = []; this.call = null; this.evening = evening; this.placed = new Set(); this.given = new Set(); this.oven = null; this.house = null; this.sleeping = false; this.chests = {}; this.kept = {}
    this.make()
    this.me = { ...this.spawn, hp: 20, food: 20, air: 20, fire: 0 }; this.fell = 0; this.bag = {}; this.left = {}
    this.him = { ...this.spawn, x: this.spawn.x + 2, hp: 20, got: {} }; this.him.y = this.top(this.him.x, this.him.z) + 1
    this.names = 0; this.mobs = mobs ? [this.wake('creeper'), this.wake('skeleton')] : []
    this.beasts = mobs === null ? [] : ['cow', 'cow', 'cow', 'cow', 'sheep', 'sheep', 'sheep', 'sheep', 'sheep', 'sheep', 'sheep'].map((name, k) => { const x = 2 + Math.floor(this.r() * (W - 4)), z = 2 + Math.floor(this.r() * (W - 4)); return { id: 1000 + k, name, x, z, y: this.top(x, z) + 1, hp: 2 } })
    this.cost = new Float32Array(W * W * H); this.from = new Int32Array(W * W * H); this.mark = new Uint32Array(W * W * H); this.turn = 0
  }

  get (x, y, z) { return x < 0 || z < 0 || y < 0 || x >= W || z >= W ? ROCK : y >= H ? AIR : this.map[at(x, y, z)] }
  open (x, y, z) { return OPEN[this.get(x, y, z)] }
  put (x, y, z, c) {
    const i = at(x, y, z), was = this.map[i]
    this.where[was]?.delete(i); this.map[i] = c; this.where[c]?.add(i); if (c === AIR || c === WATER) { this.placed.delete(i); this.given.delete(`${x},${y},${z}`) }
    if (was === LAVA || c === LAVA) for (const [a, b, d] of ROUND) if (y + b >= 0 && y + b < H) this.hot[at(x + a, y + b, z + d)] += (c === LAVA) - (was === LAVA)
    if (this.age && c === AIR) {                            // what was behind it comes down or in
      if (this.get(x, y + 1, z) === SAND) this.due.push([this.age + 4, 'fall', x, y + 1, z])
      if ([[0, 1, 0], ...SIDES.map(([a, b]) => [a, 0, b])].some(([a, b, d]) => this.get(x + a, y + b, z + d) === LAVA)) this.due.push([this.age + 30, 'flow', x, y, z])
    }
  }

  top (x, z) { for (let y = H - 1; y > 0; y--) if (!this.open(x, y, z)) return y; return 0 }
  sky (x, y, z) { for (let j = y; j < H; j++) if (!this.open(x, j, z)) return false; return true }

  // ---- how it is made ---------------------------------------------------
  make () {
    const r = this.r, n = (a, b) => a + Math.floor(r() * (b - a + 1)), p = [r() * 6, r() * 6, r() * 6, r() * 6]
    const high = (x, z) => 21 + Math.round(1.6 * Math.sin(x / 7 + p[0]) + 1.4 * Math.sin(z / 6 + p[1]) + .8 * Math.sin((x + z) / 4 + p[2]))
    for (let x = 0; x < W; x++) for (let z = 0; z < W; z++) { const h = high(x, z); for (let y = 0; y <= h; y++) this.put(x, y, z, y === 0 ? ROCK : y > h - 4 ? DIRT : STONE) }
    const blob = (x, y, z, size, c, only) => { for (let a = -size; a <= size; a++) for (let b = -size; b <= size; b++) for (let d = -size; d <= size; d++) if (a * a + b * b + d * d <= size * size + .5 && y + b > 0 && this.get(x + a, y + b, z + d) !== ROCK && only(this.get(x + a, y + b, z + d), b)) this.put(x + a, y + b, z + d, c) }
    for (let k = 0; k < 3; k++) {                           // tunnels in the dark
      let x = n(6, W - 7), y = n(6, 14), z = n(6, W - 7), turn = r() * 6.3
      for (let s = 0; s < 34; s++) { blob(Math.round(x), Math.round(y), Math.round(z), 1, AIR, c => c === STONE); turn += r() - .5; x = Math.min(W - 4, Math.max(3, x + Math.cos(turn))); z = Math.min(W - 4, Math.max(3, z + Math.sin(turn))); y = Math.min(15, Math.max(4, y + (r() - .5) * .8)) }
    }
    for (let k = 0; k < 6; k++) blob(n(3, W - 4), n(3, 9), n(3, W - 4), n(1, 2), LAVA, (c, b) => (c === STONE || c === AIR) && b <= 0)
    const vein = (c, count, low, up) => { for (let k = 0; k < count; k++) { let x = n(2, W - 3), y = n(low, up), z = n(2, W - 3); for (let s = n(3, 7); s > 0; s--) { if (this.get(x, y, z) === STONE) this.put(x, y, z, c); const d = n(0, 5); x += d === 0 ? 1 : d === 1 ? -1 : 0; y += d === 2 ? 1 : d === 3 ? -1 : 0; z += d === 4 ? 1 : d === 5 ? -1 : 0 } } }
    vein(COAL, 14, 6, 17); vein(IRON, 10, 3, 14)
    const pool = (size, deep, c) => {                       // a pond, or lava in the open
      const x = n(6, W - 7), z = n(6, W - 7), all = []
      for (let a = -size - 1; a <= size + 1; a++) for (let b = -size - 1; b <= size + 1; b++) all.push([x + a, z + b, a * a + b * b <= size * size])
      const level = Math.min(...all.map(([a, b]) => this.top(a, b)))
      for (const [a, b, inside] of all) if (inside) { for (let y = level + 1; y < H; y++) this.put(a, y, b, AIR); for (let y = level; y > level - deep; y--) this.put(a, y, b, c) }
    }
    pool(4, 3, WATER); pool(1, 1, LAVA)
    const x = n(6, W - 7), z = n(6, W - 7)
    for (let a = -3; a <= 3; a++) for (let b = -3; b <= 3; b++) { const y = this.top(x + a, z + b); if (this.get(x + a, y, z + b) === DIRT) { this.put(x + a, y, z + b, SAND); this.put(x + a, y - 1, z + b, SAND) } }
    const free = (x, z) => { const y = this.top(x, z); return this.get(x, y, z) === DIRT && this.get(x, y + 1, z) === AIR ? y : 0 }
    for (let k = 0, tries = 0; k < 11 && tries < 400; tries++) { const x = n(2, W - 3), z = n(2, W - 3), y = free(x, z); if (y) { k++; for (let j = 1; j <= 4; j++) this.put(x, y + j, z, LOG) } }
    for (let k = 0; !this.spawn; k++) { const x = n(10, W - 11), z = n(10, W - 11), y = free(x, z); if (y && free(x + 2, z)) this.spawn = { x, y: y + 1, z } }
  }

  /* A new one, in the dark or, for a creeper, in the open as well: out of sight, but never so far that they do not meet. */
  wake (name) {
    const me = this.me, down = !this.sky(me.x, me.y + 2, me.z), x = { id: ++this.names, name, hp: 20, wait: 0, fuse: 0 }
    for (let k = 0; k < 6000; k++) {
      const a = 1 + Math.floor(this.r() * (W - 2)), c = 1 + Math.floor(this.r() * (W - 2)), top = this.top(a, c) + 1, y = name === 'creeper' && !down ? top : 3 + Math.floor(this.r() * 14), d = far({ x: a, y, z: c }, me)
      if (d > 13 && d < (k < 4000 ? 24 : 99) && this.get(a, y, c) === AIR && this.get(a, y + 1, c) === AIR && !this.open(a, y - 1, c)) return Object.assign(x, { x: a, y, z: c })
    }
    return Object.assign(x, { x: 1, y: this.top(1, 1) + 1, z: 1 })
  }

  // ---- what can be seen -------------------------------------------------
  sees (a, b) {                                             // from eye to eye
    const d = far(a, b), n = Math.ceil(d * 6)
    for (let k = 1; k < n; k++) if (!this.open(Math.floor(a.x + (b.x - a.x) * k / n + .5), Math.floor(a.y + (b.y - a.y) * k / n + 1.5), Math.floor(a.z + (b.z - a.z) * k / n + .5))) return false
    return true
  }

  ways (p, archer) {
    const out = []
    for (const [a, b] of SIDES) {
      const x = p.x + a, z = p.z + b
      let y = p.y
      if (x < 1 || z < 1 || x > W - 2 || z > W - 2) continue                  // the edge of the world
      if (!this.open(x, y, z)) { y++; if (!this.open(p.x, p.y + 2, p.z)) continue }
      if (!this.open(x, y, z) || !this.open(x, y + 1, z)) continue
      let drop = 0
      while (y > 0 && this.get(x, y, z) !== WATER && this.get(x, y, z) !== LAVA && this.open(x, y - 1, z)) { y--; drop++ }
      const c = { x, y, z, drop, lava: this.get(x, y, z) === LAVA || this.get(x, y + 1, z) === LAVA, water: this.get(x, y, z) === WATER, loose: this.get(x, y + 2, z) === SAND && this.due.some(d => d[1] === 'fall' && d[2] === x && d[4] === z) }
      c.seen = !!archer && this.sees(archer, c); out.push(c)
    }
    if (this.get(p.x, p.y + 1, p.z) === WATER) out.push({ x: p.x, y: p.y + 1, z: p.z, drop: 0, lava: false, water: true, loose: false, seen: false, up: true })
    return out
  }

  /* How far away from it one can get in a few steps, beginning with this one and without coming close to it. A corner is no way out. */
  out (from, m) {
    const seen = new Set([this.key(from)]); let edge = [from], best = 0
    for (let k = 0; k < 9 && edge.length; k++) {
      const more = []
      for (const c of edge) {
        const d = far(c, m)
        if (d < 2.4) continue
        best = Math.max(best, d - k / 5)                    // sooner is better, or it goes to and fro between two ways that are equally good
        for (const w of this.ways(c)) if (!w.lava && !w.water && w.drop <= 3 && !seen.has(this.key(w))) { seen.add(this.key(w)); more.push(w) }
      }
      edge = more
    }
    return best
  }

  holds (b) { return this.hot[at(b.x, b.y, b.z)] > 0 }          // is there lava on a side of it
  nearest (c, p = this.me) { let b = null, d = 1e9; for (const i of this.where[c]) { const q = cell(i), e = far(p, q); if (e < d) { d = e; b = q } } return b && { ...b, far: d } }
  free () { return 36 - Object.values(this.bag).reduce((a, n) => a + Math.ceil(n / 64), 0) }
  night () { const t = this.time % DAY; return t >= 13000 && t < 23000 }

  /* What the reflexes need, ten times a second. */
  look () {
    const m = this.me, here = this.get(m.x, m.y, m.z), head = this.get(m.x, m.y + 1, m.z), tool = best(this.bag, ANY), sky = this.sky(m.x, m.y + 2, m.z)
    const mobs = this.mobs.filter(x => !x.gone).map(x => ({ id: x.id, name: x.name, x: x.x, y: x.y, z: x.z, far: far(m, x), sees: far(m, x) < 16 && this.sees(x, m) })), archer = mobs.find(x => x.name === 'skeleton' && x.sees)
    const torch = this.nearest(TORCH), ways = this.ways(m, archer), hiss = mobs.find(x => x.name === 'creeper' && x.far < 6)
    if (hiss) for (const w of ways) w.out = this.out(w, hiss)
    return {
      me: { x: m.x, y: m.y, z: m.z, hp: m.hp, food: m.food, air: m.air, wet: head === WATER, lava: here === LAVA || head === LAVA, fire: m.fire > 0 },
      ways, mobs, sky, night: this.night(), light: torch && torch.far < 7 ? 12 : sky ? (this.night() ? 4 : 15) : 0,
      open: SIDES.flatMap(([a, b]) => [0, 1].filter(j => this.open(m.x + a, m.y + j, m.z + b)).map(j => ({ x: m.x + a, y: m.y + j, z: m.z + b }))).concat(this.open(m.x, m.y + 2, m.z) ? [{ x: m.x, y: m.y + 2, z: m.z }] : []),
      above: this.due.some(d => d[1] === 'fall' && d[2] === m.x && d[4] === m.z && d[3] > m.y), water: here === WATER ? null : this.nearest(WATER),
      bag: this.bag, tool: tool ? { name: tool, left: this.left[tool] } : null, free: this.free(), table: this.nearest(TABLE), furnace: this.nearest(FURNACE), hidden: this.housed(), him: this.him
    }
  }

  // ---- for the evening ----------------------------------------------------
  flag (x, y, z) { return WHAT[this.get(x, y, z)] }
  name (p) { return NAMES[this.get(p.x, p.y, p.z)] }
  floor (x, y, z) { return !(this.flag(x, y, z) & (FLAG.OPEN | FLAG.NOFLOOR)) }
  wet (x, y, z) { const c = this.get(x, y, z); return c === LAVA || c === WATER }
  shut (p) { return this.get(p.x, p.y, p.z) === DOOR }
  may (x, y, z) { return !this.ours(x, y, z) }
  dusk () { const t = this.time % DAY; return this.night() ? 0 : (t < 13000 ? 13000 - t : DAY + 13000 - t) / TICKS }
  own (kind) { let hit = null; for (const i of this.placed) { const p = cell(i); if (this.map[i] === CODE[kind] && !(hit && hit.far <= far(this.me, p))) hit = { ...p, far: far(this.me, p) } } return hit }
  stock (what) { return this.bag[what] || 0 }
  hisChest () { return [...this.where[CHEST]].filter(i => !this.placed.has(i)).map(cell).filter(p => far(p, this.him) <= 5)[0] || null }
  block (of) { const c = CODE[named(of)]; return c > 0 && !OPEN[c] && ![TABLE, FURNACE, CHEST, BED, DOOR].includes(c) }
  /* Where he looks: him.look is a place over the ground. Without one it is eight steps to the east. */
  gaze () { const h = this.him, l = h.look || { x: Math.min(W - 3, h.x + 8), z: h.z }, y = l.y ?? this.top(l.x, l.z) + 1, a = l.x - h.x, b = l.z - h.z; return { at: l.at || { x: l.x, y: y - 1, z: l.z }, free: { x: l.x, y, z: l.z }, way: h.way || (Math.abs(a) >= Math.abs(b) ? [Math.sign(a) || 1, 0] : [0, Math.sign(b)]) } }
  stock (of) { return this.bag[of] || 0 }
  fits (p, what) { return OPEN[this.get(p.x, p.y, p.z)] && !(/^(crafting_table|furnace|chest)$/.test(what) && this.plot?.has(`${p.x},${p.y},${p.z}`)) && (!this.wet(p.x, p.y, p.z) || this.plot?.has(`${p.x},${p.y},${p.z}`)) && ROUND.some(([a, b, c]) => !this.open(p.x + a, p.y + b, p.z + c)) && (what !== 'chest' || !SIDES.some(([a, b]) => this.get(p.x + a, p.y, p.z + b) === CHEST)) }
  taken (p) { return [this.him, ...this.beasts].some(e => !e.gone && e.x === p.x && e.z === p.z && (e.y === p.y || e.y + 1 === p.y)) }
  prey (kind, skip) { return this.beasts.filter(e => !e.gone && !e.kept && (kind !== 'wool' || e.name === 'sheep' && (!this.only || (e.dye || 'white') === this.only)) && !skip.has('a' + e.id)).map(e => ({ id: e.id, x: e.x, y: e.y, z: e.z, far: far(this.me, e) })).sort((a, b) => a.far - b.far)[0] || null }
  foe (skip) { return this.mobs.filter(x => !x.gone && x.name !== 'creeper' && !skip.has('a' + x.id) && far(x, this.him) < 12 && this.sees(x, this.him)).map(x => ({ id: x.id, x: x.x, y: x.y, z: x.z, far: far(x, this.me) }))[0] || null }
  bed () { return this.own('bed') }
  lie () { const m = this.me; for (const [a, b] of SIDES) { const at = { x: m.x + a, y: m.y, z: m.z + b }, head = { x: m.x + 2 * a, y: m.y, z: m.z + 2 * b }; if ([at, head].every(p => this.get(p.x, p.y, p.z) === AIR && this.floor(p.x, p.y - 1, p.z))) return { at, head } } return null }

  /* The nearest block of a kind that is not on the list of those that went wrong. */
  find (what, skip = new Set()) {
    const c = CODE[what], m = this.me
    if (c === undefined) return null
    let hit = null, d = 1e9
    const look = (i, q) => { const e = far(m, q) + (what === 'log' ? 2 * Math.max(0, q.y - m.y - 1) : 0); if (e < d && !skip.has(i) && !this.ours(q.x, q.y, q.z) && !this.holds(q)) { d = e; hit = q } }
    if (this.where[c]) for (const i of this.where[c]) look(i, cell(i))
    else for (let y = Math.max(1, m.y - 9); y <= m.y + 3; y++) for (let x = Math.max(0, m.x - 7); x <= Math.min(W - 1, m.x + 7); x++) for (let z = Math.max(0, m.z - 7); z <= Math.min(W - 1, m.z + 7); z++) if (this.get(x, y, z) === c && !(x === m.x && z === m.z)) look(at(x, y, z), { x, y, z })
    return hit
  }

  /* The way there as single steps and digs, or null. to: {touch: a block to get next to} or {near: a place, within}. Now and then it is a careless one, as the real ones are. */
  route (to, shun = []) {
    const goal = to.touch || to.near, sloppy = this.r() < this.sloppy, kind = this.kind(), m = this.me, turn = ++this.turn
    const there = to.touch ? (x, y, z) => Math.abs(x - goal.x) + Math.abs(z - goal.z) === 1 && goal.y - y >= -1 && goal.y - y <= 2 && (goal.y >= y || this.open(goal.x, y, goal.z)) && (goal.y <= y + 1 || this.open(x, y + 2, z)) : to.ok || ((x, y, z) => Math.hypot(x - goal.x, y - goal.y, z - goal.z) <= to.within)
    const dig = (x, y, z) => { const c = this.get(x, y, z); return to.clean && !OPEN[c] && c !== DOOR ? 1e6 : OPEN[c] ? (c === LAVA ? (sloppy ? 5 : 1e6) : 0) : c === DOOR ? 5 : c === ROCK || c === TABLE || c >= FURNACE || this.ours(x, y, z) ? 1e6 : !sloppy && (this.holds({ x, y, z }) || this.get(x, y + 1, z) === SAND) ? 1e6 : (HARD[c]?.[kind] || 15) + 2 }
    const bad = (x, y, z) => (sloppy ? 0 : this.holds({ x, y, z }) || this.holds({ x, y: y + 1, z }) ? 1e6 : 0) + (shun.some(s => Math.hypot(s.x - x, s.y - y, s.z - z) < s.r) ? 200 : 0)
    const guess = (x, y, z) => 14 * (Math.max(0, Math.abs(x - goal.x) + Math.abs(z - goal.z) - 1) + Math.max(0, Math.abs(y - goal.y) - 2))       // more than the shortest way could cost, so it finds a good one soon and not the best one late
    const heap = [], push = (f, i) => { let k = heap.length; heap.push([f, i]); while (k) { const q = k - 1 >> 1; if (heap[q][0] <= f) break; heap[k] = heap[q]; k = q } heap[k] = [f, i] }
    const pop = () => { const best = heap[0], last = heap.pop(); if (heap.length) { let k = 0; for (;;) { let q = 2 * k + 1; if (q >= heap.length) break; if (q + 1 < heap.length && heap[q + 1][0] < heap[q][0]) q++; if (heap[q][0] >= last[0]) break; heap[k] = heap[q]; k = q } heap[k] = last } return best }
    const start = at(m.x, m.y, m.z); this.cost[start] = 0; this.from[start] = -1; this.mark[start] = turn; push(guess(m.x, m.y, m.z), start)
    for (let seen = 0; heap.length && seen < (to.clean ? 3000 : 12000); seen++) {
      const [f, i] = pop(), { x, y, z } = cell(i), g = this.cost[i]
      if (f > g + guess(x, y, z) + 1e-3) continue
      if (there(x, y, z)) return this.steps(i, start)
      const reach = (a, b, c, price) => { if (price >= 1e6) return; const j = at(a, b, c), n = g + price; if (this.mark[j] !== turn || n < this.cost[j] - 1e-3) { this.mark[j] = turn; this.cost[j] = n; this.from[j] = i; push(n + guess(a, b, c), j) } }
      for (const [a, b] of SIDES) {
        const p = x + a, q = z + b, wet = this.get(p, y, q) === WATER ? 10 : 0
        if (p < 1 || q < 1 || p >= W - 1 || q >= W - 1) continue
        const flat = dig(p, y, q) + dig(p, y + 1, q)
        if (!this.open(p, y - 1, q) || wet) reach(p, y, q, 5 + wet + flat + bad(p, y, q))
        if (!this.open(p, y, q) && y + 2 < H) reach(p, y + 1, q, 7 + dig(x, y + 2, z) + dig(p, y + 1, q) + dig(p, y + 2, q) + bad(p, y + 1, q))
        if (y > 2 && !this.open(p, y - 2, q) && !wet) reach(p, y - 1, q, 7 + flat + dig(p, y - 1, q) + bad(p, y - 1, q))
        if (flat === 0 && !wet) { let d = 0; while (y - d > 1 && this.open(p, y - d - 1, q) && this.get(p, y - d, q) !== WATER && this.get(p, y - d, q) !== LAVA) d++; if (d > 1 && d <= (sloppy ? 7 : 3)) reach(p, y - d, q, 6 + 2 * d + bad(p, y - d, q)) }
      }
      if (sloppy && y > 2 && !this.open(x, y - 1, z) && !this.open(x, y - 2, z)) reach(x, y - 1, z, 5 + dig(x, y - 1, z))
    }
    return null
  }

  steps (i, start) {
    const cells = []
    for (; i !== start; i = this.from[i]) cells.unshift(cell(i))
    const out = [], gone = new Set(); let p = cell(start)
    let c
    const clear = (x, y, z, stair) => { if (this.get(x, y, z) === DOOR) { if (y === c.y) out.push({ do: 'door', at: { x, y: this.get(x, y - 1, z) === DOOR ? y - 1 : y, z } }) } else if (!this.open(x, y, z) && !gone.has(at(x, y, z))) { gone.add(at(x, y, z)); out.push({ do: 'dig', at: { x, y, z }, ...(stair && { stair }) }) } }
    for (c of cells) {
      if (c.y > p.y) clear(p.x, p.y + 2, p.z, true)
      if (c.x === p.x && c.z === p.z) clear(c.x, c.y, c.z)                                      // straight down, which nobody should do
      else for (let y = Math.max(c.y, p.y) + 1; y >= c.y; y--) clear(c.x, y, c.z)
      if (c.x !== p.x || c.z !== p.z) out.push({ do: 'step', to: c })
      p = c
    }
    return out
  }

  // ---- what can be done -------------------------------------------------
  hit (id) { return this.mobs.find(x => x.id === id && !x.gone && far(this.me, x) <= 3.5) }

  /* Starts one thing. What comes of it stands in the call: done, ok, why. A new one ends the one before. */
  begin (a) {
    const m = this.me, bag = this.bag, eye = { x: m.x, y: m.y + 1, z: m.z }, near = p => !!p && far(eye, p) <= 4.6
    const call = this.call = { act: a, done: false, ok: false, why: '', left: { place: 4, rise: 12, craft: 4, give: 4, eat: 32, hit: 12, hunt: 12, bake: 20, fetch: 10, store: 20, take: 20, sleep: 5, door: 3 }[a.do] || 10, never: false }
    const no = why => Object.assign(call, { done: true, why })
    if (a.do === 'step') {
      call.to = this.ways(m).find(w => w.x === a.to.x && w.y === a.to.y && w.z === a.to.z)
      if (!call.to) return no('blocked')
      call.left = call.to.water ? 9 : 5
    } else if (a.do === 'dig') {
      const c = this.get(a.at.x, a.at.y, a.at.z)
      if (OPEN[c]) return Object.assign(no(''), { ok: true })                                    // somebody was faster
      if (c === ROCK || !near(a.at)) return no(c === ROCK ? 'bedrock' : 'out of reach')
      call.left = HARD[c]?.[this.kind()] || 15
      call.never = typeof this.hang === 'function' ? this.hang(a, NAMES[c]) : this.r() < this.hang
    } else if (a.do === 'place') {
      const inside = a.what !== 'torch' && a.at.x === m.x && a.at.z === m.z && (a.at.y === m.y || a.at.y === m.y + 1)
      if (!near(a.at) || inside || this.taken(a.at) && a.what !== 'torch' || !this.open(a.at.x, a.at.y, a.at.z) || !bag[a.what]) return no('no room for it')
    } else if (a.do === 'rise') {
      if (!bag[a.what] || !this.open(m.x, m.y + 2, m.z)) return no('no room for it')
    } else if (a.do === 'craft' && !makeable(bag, { table: near(this.nearest(TABLE)) }, a.what)) return no('the material is not there')
    else if (['door', 'bake', 'fetch', 'store', 'take', 'sleep'].includes(a.do) && !near(a.at)) return no('out of reach')
    else if (a.do === 'hunt' && !this.beasts.some(x => x.id === a.id && !x.gone && far(m, x) <= 3.4)) return no('out of reach')
    else if (a.do === 'bake' && (this.oven || !bag[a.what] || fuel(bag) < 1)) return no('the material is not there')
    else if (a.do === 'sleep' && !this.night()) return no('it is not night')
    else if (a.do === 'eat' && !bag[a.what]) return no('nothing to eat')
    else if (a.do === 'hit' && !this.hit(a.id)) return no('out of reach')
    else if (a.do === 'give' && (far(m, this.him) > 4 || !bag[a.what])) return no('he is not here')
    this.sleeping = false; call.takes = call.left
    return call
  }

  swing (p, c) { for (const y of [p.y, p.y + 1]) this.put(p.x, y, p.z, c) }
  cancel () { this.call = null }
  key (p) { return at(p.x, p.y, p.z) }
  kind () { return { stone_pickaxe: 2, wooden_pickaxe: 1 }[best(this.bag, ANY)] || 0 }
  take (what, n = 1) { this.bag[what] = (this.bag[what] || 0) + n; if (!this.bag[what]) delete this.bag[what] }

  finish (a, call) {
    const { bag, me: m } = this
    call.done = call.ok = true
    if (a.do === 'step') Object.assign(m, { x: call.to.x, y: call.to.y + call.to.drop, z: call.to.z })          // over an edge it falls by itself
    if (a.do === 'dig') this.dug(a.at)
    if (a.do === 'place') { for (const p of [a.at, ...(a.head ? [a.head] : []), ...(a.what === 'door' ? [{ ...a.at, y: a.at.y + 1 }] : [])]) { this.put(p.x, p.y, p.z, CODE[a.what]); this.placed.add(at(p.x, p.y, p.z)) } this.take(a.what, -1) }
    if (a.do === 'rise') { this.put(m.x, m.y, m.z, CODE[a.what]); this.placed.add(at(m.x, m.y, m.z)); this.take(a.what, -1); m.y++ }
    if (a.do === 'door') { this.swing(a.at, AJAR); this.due.push([this.age + 16, 'shut', a.at.x, a.at.y, a.at.z]) }
    if (a.do === 'bake') { const n = Math.min(a.n, bag[a.what], Math.floor(fuel(bag))); let k = n; for (const [x, each] of [['coal', 8], ['planks', 1.5], ['log', 1.5]]) { const u = Math.min(bag[x] || 0, Math.ceil(Math.max(0, k) / each)); if (u) this.take(x, -u); k -= u * each } this.take(a.what, -n); this.oven = { at: { ...a.at }, what: a.makes, n, ready: this.age + 200 * n } }
    if (a.do === 'fetch' && this.oven?.ready <= this.age) { this.take(this.oven.what, this.oven.n); this.oven = null }
    if (a.do === 'store' || a.do === 'take') { const c = this.chests[at(a.at.x, a.at.y, a.at.z)] ??= {}, all = Object.values(c).reduce((x, y) => x + y, 0), went = Math.abs(a.had - this.stock(a.what)), n = a.do === 'store' ? Math.min(a.n - went, bag[a.what] || 0) : Math.max(0, Math.min(a.n - went, c[a.what] || 0, a.his ? all - 1 : 1e9)); c[a.what] = (c[a.what] || 0) + (a.do === 'store' ? n : -n); if (n) this.take(a.what, a.do === 'store' ? -n : n); call.got = went + n }
    if (a.do === 'sleep') this.sleeping = true
    if (a.do === 'hunt') { const x = this.beasts.find(x => x.id === a.id); if (!--x.hp) { x.gone = true; this.take('meat', 2); if (x.name === 'sheep') this.take('wool') } }
    if (a.do === 'craft') {
      for (const [x, n] of Object.entries(RECIPES[a.what].of)) this.take(x, -n)
      this.take(a.what, RECIPES[a.what].makes)
      if (USES[a.what]) this.left[a.what] = USES[a.what]
    }
    if (a.do === 'eat') { this.take(a.what, -1); m.food = Math.min(20, m.food + 4) }
    if (a.do === 'give') { const n = Math.min(a.n || 1, bag[a.what]); this.take(a.what, -n); this.him.got[a.what] = (this.him.got[a.what] || 0) + n }
    if (a.do === 'drop') this.take(a.what, -Math.min(64, bag[a.what] || 0))
    if (a.do === 'hit' && this.hit(a.id)) {
      const t = this.hit(a.id)
      t.hp -= bag.stone_sword ? 5 : 1 + this.kind()
      if (t.hp <= 0) { t.gone = this.age + 1200; this.killed++; return }
      const back = this.ways(t).filter(w => !w.water && far(w, m) > far(t, m)).sort((a, b) => far(b, m) - far(a, m))[0]      // it is pushed back a step
      if (back) { t.x = back.x; t.y = back.y; t.z = back.z }
    }
  }

  /* A block is out. Only the right tool gets something from it, and only that counts as mined. */
  dug (b) {
    const c = this.get(b.x, b.y, b.z), what = DROPS[c], tool = best(this.bag, ANY), only = Object.values(FROM).find(f => CODE[f.block] === c)?.tools
    this.put(b.x, b.y, b.z, AIR)
    if (what && (!only || only.includes(tool)) && this.free() > 0) { this.take(what); this.mined[what] = (this.mined[what] || 0) + 1 }
    if (tool && only && --this.left[tool] <= 0) { this.take(tool, -1); delete this.left[tool] }
    if (c === LOG && this.r() < .3) this.take('apple')
  }

  /* Somebody else puts something into the bag. It counts as had, never as mined. */
  hand (what, n) { this.take(what, n) }

  hurt (n, by) {
    if ((this.me.hp -= n) > 0) return
    this.deaths++; this.how = by; this.call = null; this.bag = {}; this.left = {}; this.fell = 0
    Object.assign(this.me, this.spawn, { y: this.top(this.spawn.x, this.spawn.z) + 1, hp: 20, food: 20, air: 20, fire: 0 })
  }

  // ---- time -------------------------------------------------------------
  tick () {
    this.time++; const t = ++this.age, m = this.me
    for (const d of this.due.filter(d => d[0] <= t)) {
      const [, what, x, y, z] = d
      this.due.splice(this.due.indexOf(d), 1)
      if (what === 'shut') { if (m.x === x && m.z === z) this.due.push([t + 10, 'shut', x, y, z]); else if (this.get(x, y, z) === AJAR) this.swing({ x, y, z }, DOOR) } else if (what === 'flow') { if (this.get(x, y, z) === AIR) this.put(x, y, z, LAVA) } else if (this.get(x, y, z) === SAND && this.open(x, y - 1, z)) {
        this.put(x, y, z, AIR); this.put(x, y - 1, z, SAND)
        if (this.open(x, y - 2, z)) this.due.push([t + 2, 'fall', x, y - 1, z])
      }
    }
    if (this.sleeping && this.him.asleep && (this.rest = (this.rest || 0) + 1) > 100) { this.time += DAY - this.time % DAY; this.sleeping = this.him.asleep = false; this.rest = 0 }
    if (t % 40 === 0) for (const x of this.beasts) if (!x.gone && this.r() < .3) { const w = this.ways(x).filter(w => !w.lava && !w.water && w.drop < 2 && !this.ours(w.x, w.y, w.z)); if (w.length) Object.assign(x, (({ x, y, z }) => ({ x, y, z }))(w[Math.floor(this.r() * w.length)])) }
    const call = this.call
    if (call && !call.done && !call.never && --call.left <= 0) this.finish(call.act, call)
    const here = this.get(m.x, m.y, m.z)
    if (here !== WATER && here !== LAVA && this.open(m.x, m.y - 1, m.z)) { m.y--; this.fell++ } else if (this.fell) {
      const deep = this.fell
      this.fell = 0
      if (here !== WATER && deep > 3) this.hurt(deep - 3, 'a fall')
    }
    const head = this.get(m.x, m.y + 1, m.z)
    if (here === LAVA || head === LAVA) { m.fire = 160; if (t % 10 === 0) this.hurt(4, 'lava') } else if (here === WATER) m.fire = 0
    if (m.fire > 0) { m.fire--; if (t % 20 === 0) this.hurt(1, 'fire') }
    if (head === WATER) { m.air = Math.max(0, m.air - 1 / 15); if (!m.air && t % 20 === 0) this.hurt(2, 'water') } else m.air = Math.min(20, m.air + 1)
    if (!this.open(m.x, m.y + 1, m.z) && t % 10 === 0) this.hurt(1, 'sand')
    if (t % 800 === 0) m.food = Math.max(0, m.food - 1)
    if (t % 80 === 0) { if (m.food >= 18) m.hp = Math.min(20, m.hp + 1); else if (!m.food && m.hp > 1) this.hurt(1, 'hunger') }
    for (const [k, x] of this.mobs.entries()) x.gone ? x.gone < t && (this.mobs[k] = this.wake(x.name)) : this.mob(x, t)
  }

  mob (x, t) {
    const m = this.me, d = far(x, m)
    if ((d > 26 || !(t - x.knows < 600)) && t % 600 === 0) return Object.assign(x, this.wake(x.name))
    if (d > 18) return
    const seen = this.sees(x, m), creeper = x.name === 'creeper'
    if (creeper) {
      const lit = seen && d < (x.fuse ? 7 : 3)              // as in the game: once lit it stands still, and goes out again when he is seven away or out of sight
      x.fuse = lit ? x.fuse + 1 : Math.max(0, x.fuse - 1)
      if (x.fuse >= 30) {
        x.gone = t + 1200
        for (let a = -2; a <= 2; a++) for (let b = -1; b <= 1; b++) for (let c = -2; c <= 2; c++) { const g = this.get(x.x + a, x.y + b, x.z + c); if (g !== ROCK && !OPEN[g]) this.put(x.x + a, x.y + b, x.z + c, AIR) }
        const k = Math.max(0, 1 - d / 6); return this.hurt(Math.round((k * k + k) * 21), 'a creeper')           // as in the game: 28 from a step and a half away, 16 from three
      }
      if (lit) return
    } else if (seen && d < 15 && ++x.wait >= 40) { x.wait = 0; if (this.r() < .8) this.hurt(4, 'an arrow') }
    if (t % (creeper ? 7 : 9) || creeper && d < 1.5 || !creeper && seen && d < 7) return
    if (seen) x.knows = t
    const ways = this.ways(x)
    if (!(t - x.knows < 60)) {                              // it has lost him, and strolls about
      const w = ways[Math.floor(this.r() * ways.length * 4)]
      if (w && !w.lava && !w.water && w.drop <= 1) { x.x = w.x; x.y = w.y; x.z = w.z }
      return
    }
    let best = null
    for (const w of ways) if (!w.lava && !w.water && w.drop <= 3 && far(w, m) >= 1 && (!best || far(w, m) < far(best, m))) best = w
    if (best && far(best, m) < d) { x.x = best.x; x.y = best.y; x.z = best.z }
  }

  /* What it tells about itself once a second. */
  report () {
    const m = this.me, s = this.look(), clock = this.time % DAY, spot = (name, b, n) => b && b.far < 32 && { name, n, far: Math.round(b.far), dir: compass(m, b) }
    return {
      world: 'pretend', day: Math.floor(this.time / DAY) + 1, clock: Math.floor((clock / 1000 + 6) % 24 * 60), dark: this.night() ? 0 : Math.round(((clock < 13000 ? 13000 : DAY + 13000) - clock) / TICKS / 60), light: s.light,
      me: { x: m.x, y: m.y, z: m.z, hp: Math.ceil(m.hp), food: m.food, air: Math.round(m.air), wet: s.me.wet, fire: s.me.fire || s.me.lava, hand: s.tool?.name || '', left: s.tool ? Math.round(100 * s.tool.left / USES[s.tool.name]) : 0 },
      him: { far: Math.round(far(m, this.him)), dir: compass(m, this.him), hp: this.him.hp }, bag: { ...this.bag }, free: s.free,
      blocks: [IRON, COAL, LOG, LAVA, WATER, TABLE].map(c => spot(NAMES[c], this.nearest(c), this.where[c].size)).filter(Boolean).sort((a, b) => a.far - b.far),
      mobs: s.mobs.filter(x => x.far < 32).map(x => ({ name: x.name, far: Math.round(x.far), dir: compass(m, x), sees: x.sees })).sort((a, b) => a.far - b.far)
    }
  }
}

Object.assign(World.prototype, house)

/* Did it really happen? Only what the world counted decides, never what the body says. */
function judge (world, said, n, what = 'raw_iron') {
  const mined = world.mined[what] || 0, wrong = []
  if (said !== 'done') wrong.push(`it says ${said || 'nothing'}`)
  if (mined < n) wrong.push(`only ${mined} of ${n} were mined`)
  if ((world.bag[what] || 0) < n) wrong.push(`only ${world.bag[what] || 0} are in the bag`)
  if (world.deaths) wrong.push(`it died: ${world.how}`)
  return { ok: !wrong.length, why: wrong.join(', ') }
}

module.exports = { World, judge, TICKS, far, compass, CODE, at }
