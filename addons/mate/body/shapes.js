'use strict'
/* What he wants built, as single blocks. Everything here only reads the world and gives back a plan: {cells: Map of "x,y,z" to {x, y, z, of}}. of is a block's name, "door", or "air" for what has to be empty.
   The planner writes boxes round a point he looks at: x to his right, y up from the ground, z away from him. */
const { FLAG, PLANT } = require('./house')
const { OPEN, LAVA, WATER, WILD, LEAF, FREE, DOOR } = FLAG, SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]]
const MOST = 1500, WIDE = 48            // blocks, and how far from one end to the other
const WOODS = 'oak spruce birch jungle acacia dark_oak mangrove cherry pale_oak bamboo crimson warped'.split(' ')
const SAID = { wood: 'planks', plank: 'planks', boards: 'planks', wooden: 'planks', wooden_planks: 'planks', wood_planks: 'planks', stone: 'cobblestone', cobble: 'cobblestone', logs: 'log', earth: 'dirt', grass: 'dirt', grass_block: 'dirt', window: 'glass', windows: 'glass', nothing: 'air', empty: 'air' }
const SOIL = /^(dirt|grass_block|podzol|mycelium|coarse_dirt|rooted_dirt)$/, KEEPS = /chest$|^barrel$|shulker_box$|furnace$|^smoker$|_bed$|^(hopper|dropper|dispenser|brewing_stand|lectern|jukebox|spawner|beacon)$/          // with something in it, or somebody's place to sleep
const PANE = /glass(_pane)?$|_bars$/, ROOM = /_table$|shelf$|anvil$|cauldron$|lantern$|carpet$|candle$|cake$|campfire$|chain$|_rod$|_gate$|^(loom|stonecutter|grindstone|composter|crafter|bell|beehive|note_block)$/          // windows, and what stands or hangs in a room: no wall, floor or roof
const LAND = /^(bedrock|obsidian|dirt_path|farmland|(packed_|blue_)?ice|pumpkin|melon|cactus|sugar_cane|bamboo|kelp.*|bee_nest|mossy_cobblestone|infested_.*|amethyst.*|budding_.*|.*_amethyst_bud|pointed_dripstone|cocoa|hanging_roots|glow_lichen|sculk.*|.*_mushroom_block|mushroom_stem|cave_vines.*|big_dripleaf.*|small_dripleaf|spore_blossom|azalea|flowering_azalea|moss_carpet|sweet_berry_bush|cobweb|lily_pad|sea_pickle|.*seagrass|.*coral.*|magma_block|creaking_heart|resin_clump|(red_|brown_)?terracotta)$/
const id = (x, y, z) => `${x},${y},${z}`, whole = (n, or = 0) => { n = Math.trunc(Number(n)); return Number.isFinite(n) ? Math.max(-WIDE, Math.min(WIDE, n)) : or }
const fail = why => { throw new Error(why) }

/* A block's name, however he or the planner calls it. */
function stuff (what) {
  const w = String(what || '').toLowerCase().trim().replace(/[ -]+/g, '_').replace(/[^a-z_]/g, '').slice(0, 40)
  const tree = w.replace(/_(wood|planks?|boards)$/, '')
  return WOODS.includes(tree) ? tree + '_planks' : SAID[w] || (/_logs$/.test(w) ? w.slice(0, -1) : w)
}
const same = (name, of) => name === of || of === 'dirt' && SOIL.test(name) || of === 'planks' && /_planks$/.test(name) || of === 'log' && /_log$/.test(name) || of === 'wool' && /_wool$/.test(name)

// ---- boxes and lines ---------------------------------------------------------
const span = a => { if (!Array.isArray(a) || a.length < 3) fail('does not understand the plan'); const n = [0, 1, 2, 3, 4, 5].map(i => whole(a[i] ?? a[i - 3])); return [0, 1, 2].flatMap(i => [Math.min(n[i], n[i + 3]), Math.max(n[i], n[i + 3])]) }
/* From one cell to another, every one of them side by side with the next: a corner holds nothing up. */
function line (a, b) {
  const out = [{ x: a.x, y: a.y, z: a.z }], n = Math.max(...['x', 'y', 'z'].map(k => Math.abs(b[k] - a[k]))); let p = out[0]
  for (let i = 1; i <= n; i++) for (const k of ['x', 'z', 'y']) { const to = Math.round(a[k] + (b[k] - a[k]) * i / n); if (to !== p[k]) out.push(p = { ...p, [k]: to }) }
  return out
}

function compile (parts) {
  const cells = new Map(), put = (x, y, z, of) => { cells.set(id(x, y, z), { x, y, z, of }); if (cells.size > 6 * MOST) fail('too big') }
  if (!Array.isArray(parts) || !parts.length) fail('does not understand the plan')
  for (const p of parts.slice(0, 60)) {
    const kind = p && ['box', 'walls', 'roof', 'line', 'air', 'door'].find(k => k in p), of = stuff(p?.of || 'planks')
    if (!kind || !of) fail('does not understand the plan')
    if (kind === 'line') { const a = span(p.line) && p.line.map(n => whole(n)); for (const c of line({ x: a[0], y: a[1], z: a[2] }, { x: a[3] ?? a[0], y: a[4] ?? a[1], z: a[5] ?? a[2] })) put(c.x, c.y, c.z, of); continue }
    const [x1, x2, y1, y2, z1, z2] = span(p[kind])
    if (kind === 'door') { put(x1, y1, z1, 'door'); continue }
    if (kind === 'roof') {               // two slopes up to a ridge along the longer side, with both ends closed
      const deep = z2 - z1 <= x2 - x1, [u1, u2, v1, v2] = deep ? [x1, x2, z1, z2] : [z1, z2, x1, x2]
      for (let i = 0; v1 + i <= v2 - i; i++) for (let u = u1; u <= u2; u++) for (let v = v1 + i; v <= v2 - i; v++) if (v === v1 + i || v === v2 - i || u === u1 || u === u2) deep ? put(u, y1 + i, v, of) : put(v, y1 + i, u, of)
      continue
    }
    for (let x = x1; x <= x2; x++) for (let y = y1; y <= y2; y++) for (let z = z1; z <= z2; z++) {
      const edge = x === x1 || x === x2 || z === z1 || z === z2
      put(x, y, z, kind === 'air' || kind === 'walls' && !edge ? 'air' : of)
    }
  }
  return check([...cells.values()])
}

const bounds = cells => { const b = { x: [1e9, -1e9], y: [1e9, -1e9], z: [1e9, -1e9] }; for (const c of cells) for (const k of ['x', 'y', 'z']) b[k] = [Math.min(b[k][0], c[k]), Math.max(b[k][1], c[k])]; return b }
const solid = cells => cells.filter(c => c.of !== 'air')
function check (cells) {
  const all = solid(cells); if (!all.length) fail('does not understand the plan')
  const b = bounds(all); if (all.length > MOST || [b.x, b.z, b.y].some(([lo, hi]) => hi - lo >= WIDE)) fail('too big')
  return cells
}

/* Higher, wider, longer: the slice that is most like the one beside it is there once more, or once less. So a door stays a door and a roof a roof. */
function stretch (cells, axis, n) {
  for (let k = Math.min(12, Math.abs(n)); k > 0; k--) {
    const [lo, hi] = bounds(solid(cells))[axis], [p, q] = ['x', 'y', 'z'].filter(a => a !== axis), slice = new Map()
    for (const c of cells) { if (!slice.has(c[axis])) slice.set(c[axis], new Map()); slice.get(c[axis]).set(c[p] + ',' + c[q], c.of) }
    const differs = i => { const a = slice.get(i) || new Map(), b = slice.get(i + 1) || new Map(); let d = 0; for (const x of new Set([...a.keys(), ...b.keys()])) d += a.get(x) !== b.get(x); return d }
    if (n < 0 && hi === lo) break
    let at = lo, best = 1e9
    for (let i = lo; i < hi; i++) { const d = differs(i) + Math.abs(i - (lo + hi) / 2) / 1000; if (d < best) { best = d; at = i } }
    cells = n > 0 ? cells.flatMap(c => c[axis] > at ? [{ ...c, [axis]: c[axis] + 1 }] : c[axis] === at ? [c, { ...c, [axis]: at + 1 }] : [c]) : cells.flatMap(c => c[axis] > at + 1 ? [{ ...c, [axis]: c[axis] - 1 }] : c[axis] === at + 1 ? [] : [c])
  }
  return check(cells)
}

// ---- in the world ------------------------------------------------------------
const trunk = (w, x, y, z) => /(^|_)log$/.test(w.name({ x, y, z })) && !w.placed.has(w.key({ x, y, z })) && (!w.tree || w.tree({ x, y, z }))
/* Does it belong to the land? Then it may be dug away for a building. What anybody set there is not. */
function natural (w, p) { const f = w.flag(p.x, p.y, p.z), n = w.name(p); return !w.placed.has(w.key(p)) && ((f & (WILD | LEAF | FREE | WATER | LAVA)) > 0 || PLANT.test(n) || LAND.test(n) || trunk(w, p.x, p.y, p.z)) }
const built = (w, p) => w.placed.has(w.key(p)) ? !(w.flag(p.x, p.y, p.z) & FREE) : !natural(w, p)

/* The ground at that place, as somebody would find it who walks there from the height y: the cell his feet would be in. Trees do not count. */
function ground (w, x, z, y) {
  const firm = j => { const f = w.flag(x, j, z); return !w.ignore?.has(id(x, j, z)) && !(f & (OPEN | LEAF)) && !trunk(w, x, j, z) && !KEEPS.test(w.name({ x, y: j, z })) }
  if (firm(y)) { for (let j = y + 1; j <= y + 6; j++) if (!firm(j)) return { x, y: j, z }; return null }
  for (let j = y - 1; j >= y - 8; j--) { if (w.flag(x, j, z) & (WATER | LAVA)) return { x, y: j + 1, z, wet: true }; if (firm(j)) return { x, y: j + 1, z } }
  return null
}

/* From a to b over the ground, so many high everywhere. Almost straight is meant straight: where somebody looks comes over the wire in steps of more than one degree. */
function wall (w, { a, b, high = 3, wide = 1, of }) {
  high = Math.max(1, Math.min(24, high)); wide = Math.max(1, Math.min(5, wide))
  const cells = [], long = Math.abs(b.x - a.x) >= Math.abs(b.z - a.z), [far, aside] = long ? ['x', 'z'] : ['z', 'x']; let y = a.y
  if (Math.abs(b[aside] - a[aside]) <= Math.max(1, Math.abs(b[far] - a[far]) / 8)) b = { ...b, [aside]: a[aside] }
  if (Math.hypot(b.x - a.x, b.z - a.z) >= WIDE) fail('too big')
  for (const c of line({ ...a, y: 0 }, { ...b, y: 0 })) for (let k = 0; k < wide; k++) {
    const x = c.x + (long ? 0 : k), z = c.z + (long ? k : 0), g = ground(w, x, z, y)
    if (g && !k) y = g.y
    for (let j = 0; j < high; j++) cells.push({ x, y: (g?.y ?? y) + j, z, of })
  }
  return check(cells)
}

/* From where he stands, the way he looks: over the water or the drop to the first firm ground behind it. p.span keeps what it found, for when it is to be wider or higher. */
function bridge (w, p) {
  const { a, way, wide: broad = 2, lift: high = 0, of } = p
  const at = (i, y, k = 0) => [a.x + way[0] * i - way[1] * k, y, a.z + way[1] * i + way[0] * k], cells = [], wide = Math.max(1, Math.min(7, broad)), lift = Math.max(0, Math.min(6, high))
  let { y, from, to } = p.span || { y: a.y, from: -1, to: -1 }
  for (let i = 1; i <= 12 && from < 0; i++) { const g = ground(w, ...at(i, 0).filter((_, n) => n !== 1), y); if (!g || g.wet || g.y < y - 1) from = i; else y = g.y }
  if (from < 0) fail('there is nothing to bridge')
  for (let i = from + 1; i <= from + 40 && to < 0; i++) { const [x, , z] = at(i), g = ground(w, x, z, y); if (g && !g.wet && g.y >= y - 1 && g.y <= y + 2) to = i }
  if (to < 0) fail('no other side')
  p.span = { y, from, to }
  for (let k = -((wide - 1) >> 1); k <= wide >> 1; k++) {
    let i1 = from, i2 = to - 1; const gap = i => { const [x, , z] = at(i, 0, k); return (w.flag(x, y - 1, z) & OPEN) > 0 || !!w.ignore?.has(id(x, y - 1, z)) }
    for (let n = 0; n < 4 && gap(i1 - 1); n++) i1--
    for (let n = 0; n < 4 && gap(i2 + 1); n++) i2++
    for (let i = i1, was = y - 1; i <= i2; i++) {
      const h = y - 1 + Math.min(lift, i - i1 + 1, i2 - i + 1) * (lift > 0), next = y - 1 + Math.min(lift, i - i1 + 2, i2 - i) * (lift > 0)
      for (let j = Math.max(y - 1, Math.min(h, was, next)); j <= h; j++) { const [x, , z] = at(i, 0, k); cells.push({ x, y: j, z, of }) }
      for (const j of [1, 2]) { const [x, , z] = at(i, 0, k); cells.push({ x, y: h + j, z, of: 'air' }) }
      was = h
    }
  }
  return check(cells)
}

/* Where the blocks go when he looks there: as level as it gets, a few steps aside when something stands in the way. Under what would hang in the air there is a footing.
   base: which height of the plan lies on the ground. p.from keeps the place, for when the same thing is to be higher or a little to the left. */
function settle (w, cells, p, aside = 8) {
  const { right, away, base = 0, him } = p, turned = cells.map(c => ({ ...c, x: c.x * right[0] + c.z * away[0], z: c.x * right[1] + c.z * away[1], y: c.y - base })), low = new Map()
  for (const c of solid(turned)) { const k = c.x + ',' + c.z; if (!(low.get(k)?.y <= c.y)) low.set(k, c) }
  const feet = [...low.values()].filter(c => c.y <= 1)
  if (!p.from) {
    const b = bounds(solid(turned)), at = { x: p.at.x - Math.round((b.x[0] + b.x[1]) / 2), y: p.at.y, z: p.at.z - Math.round((b.z[0] + b.z[1]) / 2) }, spots = []; let hit = null
    for (let x = -aside; x <= aside; x++) for (let z = -aside; z <= aside; z++) spots.push([x, z, Math.hypot(x, z)])
    for (const [dx, dz, off] of spots.sort((a, b) => a[2] - b[2])) {
      if (hit && 3 * off >= hit.cost) break
      const highs = feet.map(c => ground(w, at.x + dx + c.x, at.z + dz + c.z, at.y)); if (!highs.length || highs.some(g => !g)) continue
      const sorted = highs.map(g => g.y).sort((a, b) => a - b), y = sorted[sorted.length >> 1]
      let cost = 3 * off; for (const g of highs) cost += Math.abs(g.y - y) + (g.wet ? 8 : 0)
      if (hit && cost >= hit.cost) continue
      for (const c of turned) { const q = { x: at.x + dx + c.x, y: y + c.y, z: at.z + dz + c.z }; if (built(w, q) && !w.ignore?.has(id(q.x, q.y, q.z))) { cost = Infinity; break } if (him && q.x === him.x && q.z === him.z) cost += 4 }
      if (cost < Infinity && (!hit || cost < hit.cost)) hit = { cost, x: at.x + dx, y, z: at.z + dz }
    }
    if (!hit) fail('no place for it')
    p.from = { x: hit.x, y: hit.y, z: hit.z }
  }
  const { x: ox, y: oy, z: oz } = p.from, out = turned.map(c => ({ ...c, x: ox + c.x, y: oy + c.y, z: oz + c.z }))
  for (const c of feet) for (let y = oy + c.y - 1; c.of !== 'door' && y >= oy - 4 && (w.flag(ox + c.x, y, oz + c.z) & OPEN || w.ignore?.has(id(ox + c.x, y, oz + c.z))); y--) out.push({ x: ox + c.x, y, z: oz + c.z, of: c.of })
  return check(out)
}

// ---- what stands there already --------------------------------------------------
/* All of the building that this block belongs to: {x, y, z, name}. */
function scan (w, from) {
  const all = new Map([[id(from.x, from.y, from.z), from]]); let edge = [from]
  while (edge.length) {
    const more = []
    for (const c of edge) for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let d = -1; d <= 1; d++) {
      const p = { x: c.x + a, y: c.y + b, z: c.z + d }, k = id(p.x, p.y, p.z)
      if (!all.has(k) && Math.abs(p.x - from.x) < WIDE && Math.abs(p.z - from.z) < WIDE && built(w, p)) { all.set(k, p); more.push(p) }
    }
    if (all.size > MOST) fail('too big')
    edge = more
  }
  return [...all.values()].map(p => ({ x: p.x, y: p.y, z: p.z, name: w.name(p) }))
}

/* What to put for a block of another building, or nothing. Stairs and slabs become the whole block they are made of. */
function copied (name) {
  if (/_door$|^door$/.test(name)) return 'door'
  const cut = name.match(/^(.+)_(stairs|slab)$/)?.[1]
  if (cut) return WOODS.includes(cut) ? cut + '_planks' : /(brick|tile)$/.test(cut) ? cut + 's' : cut
  return SOIL.test(name) ? 'dirt' : KEEPS.test(name) || /torch$|sign$|banner$|_button$|lever$|rail$|ladder$|_trapdoor$|_plate$|_head$|wire$|repeater$|comparator$|piston.*|_pot$|^potted_/.test(name) ? '' : name
}

const upper = (c, old) => copied(c.name) === 'door' && old.some(d => d.x === c.x && d.z === c.z && d.y === c.y - 1 && copied(d.name) === 'door')          // the other half of a door comes by itself

/* The same once more, to be set up somewhere else. What is under its roof has to be empty there as well. */
function copy (old) {
  const b = bounds(old), out = new Map(), left = []
  for (const c of old) { const of = copied(c.name); if (upper(c, old)) continue; if (of) out.set(id(c.x, c.y, c.z), { x: c.x, y: c.y, z: c.z, of }); if (!of || /_(stairs|slab)$/.test(c.name)) left.push(c.name) }
  for (const c of old) for (let y = c.y - 1; y >= b.y[0]; y--) { const k = id(c.x, y, c.z); if (!out.has(k)) out.set(k, { x: c.x, y, z: c.z, of: 'air' }) }
  return { cells: check([...out.values()]), left }
}

/* This side also on the other side: what stands on the half he is on, in the mirror, where the other half has nothing. */
function mirror (w, old, him) {
  const b = bounds(old), off = k => (him[k] - (b[k][0] + b[k][1]) / 2) / (b[k][1] - b[k][0] + 1)
  for (const k of Math.abs(off('x')) >= Math.abs(off('z')) ? ['x', 'z'] : ['z', 'x']) {
    const sum = b[k][0] + b[k][1], out = old.filter(c => (2 * c[k] - sum) * off(k) > 0 && copied(c.name) && !upper(c, old)).map(c => ({ x: c.x, y: c.y, z: c.z, [k]: sum - c[k], of: copied(c.name) })).filter(p => natural(w, p) && !same(w.name(p), p.of))
    if (out.length) return check(out)
  }
  fail('both sides are the same')
}

/* The part of a building that he names: its roof is the highest block of every column, its floor the lowest layer, its walls the rest. Windows and what stands in the rooms stay, unless there is nothing else. */
function part (old, which) {
  const b = bounds(old), top = new Map()
  for (const c of old) { const k = c.x + ',' + c.z; if (!(top.get(k) >= c.y)) top.set(k, c.y) }
  const roof = c => top.get(c.x + ',' + c.z) === c.y && c.y >= Math.min(b.y[0] + 2, b.y[1])
  const all = old.filter(c => !KEEPS.test(c.name) && copied(c.name) && copied(c.name) !== 'door' && (which === 'roof' ? roof(c) : which === 'floor' ? c.y === b.y[0] : which === 'walls' ? !roof(c) && c.y > b.y[0] : true)), bare = all.filter(c => !ROOM.test(c.name)), rest = bare.filter(c => !PANE.test(c.name))
  return rest.length ? rest : bare.length ? bare : all
}

module.exports = { MOST, id, stuff, same, line, compile, bounds, solid, stretch, natural, built, ground, wall, bridge, settle, scan, copy, copied, mirror, part, KEEPS, SOIL, SIDES }
