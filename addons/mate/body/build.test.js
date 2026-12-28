'use strict'
/* Building, tried without Minecraft: node --test. What stands there is counted from the made-up world, against cells written down here by hand, not against the body's own plan. */
const test = require('node:test'), assert = require('node:assert')
const { World, TICKS, CODE } = require('./pretend'), { Body } = require('./main'), shapes = require('./shapes')

/* A flat field in the made-up world: grass at 21, he at 14/22/20, it beside him, trees and stone round it. river: water from x 19 to 23. */
const FLAT = 21, NAMES = Object.keys(CODE)
function field (w, river) {
  for (let x = 11; x <= 37; x++) for (let z = 8; z <= 32; z++) { for (let y = 12; y <= FLAT; y++) w.put(x, y, z, y > FLAT - 3 ? CODE.dirt : CODE.stone); for (let y = FLAT + 1; y < 34; y++) w.put(x, y, z, CODE.air) }
  if (river) for (let x = 19; x <= 23; x++) for (let z = 8; z <= 32; z++) for (const y of [FLAT, FLAT - 1]) w.put(x, y, z, CODE.water)
  Object.assign(w.him, { x: 14, y: FLAT + 1, z: 20 }); Object.assign(w.me, { x: 13, y: FLAT + 1, z: 18 }); w.beasts = []
}
function play (seed, goal, { before = () => {}, on = () => {}, each = () => {}, minutes = 25, bag = { cobblestone: 200, planks: 200, dirt: 60, door: 2 }, yes = true, river } = {}) {
  const said = [], w = new World({ seed, mobs: false, hang: 0, sloppy: 0, clock: 0 }), b = new Body(w, m => { if (m.t !== 'event') return; said.push(m); if (m.what === 'ask' && yes !== null) b.hears({ id: m.id, yes, rev: m.rev }); on(m, w, b) })
  field(w, river); for (const k in bag) w.hand(k, bag[k])
  before(w, b); for (let i = 0; i < TICKS; i++) b.live()
  const wild = new Map(); w.map.forEach((c, i) => wild.set(i, c))
  const go = (g, id = 1) => { b.take({ id, ...g }); for (let t = 0; t < minutes * 60 * TICKS && b.goal; t++) { each(w, b, t); b.live() } return said.at(-1) }
  return { w, b, said, go, last: go(goal), what: (x, y, z) => NAMES[w.get(x, y, z)], stages: said.map(m => m.what || m.is) }
}
const count = (r, x, y, z, name) => { let n = 0; for (let a = x[0]; a <= x[1]; a++) for (let b = y[0]; b <= y[1]; b++) for (let c = z[0]; c <= z[1]; c++) n += r.what(a, b, c) === name; return n }
const Y = FLAT + 1, leaves = (m, w) => { if (m.what === 'aside') Object.assign(w.him, { x: 12, z: 25 }) }
const HOUSE = [{ walls: [0, 0, 0, 4, 2, 4], of: 'cobblestone' }, { door: [2, 0, 0] }, { box: [0, 3, 0, 4, 3, 4], of: 'planks' }]

test('a wall from him to where he looks, three high, and he stands in the way of it', () => {
  const r = play(4, { do: 'build', shape: 'wall', high: 3 }, { before: w => { w.him.look = { x: 22, z: 20 } }, on: leaves })
  assert.equal(r.last.is, 'done'); assert.equal(count(r, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone'), 27); assert.equal(r.last.n, 27); assert.ok(!r.last.miss)
  assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'cobblestone') + count(r, [11, 37], [Y, 33], [8, 32], 'dirt'), 27, 'nothing else is left standing')
  assert.ok(r.stages.includes('aside') && !r.stages.includes('ask'))
  const still = play(4, { do: 'build', shape: 'wall', high: 3 }, { before: w => { w.him.look = { x: 22, z: 20 } } })          // and if he does not go
  assert.equal(still.last.miss, 2); assert.equal(still.last.why, 'stood'); assert.equal(still.what(14, Y, 20), 'air'); assert.equal(still.what(14, Y + 1, 20), 'air')
})

test('a bridge over the water: from bank to bank, two wide, and "higher" and "wider" go on from there', () => {
  let once = 0
  const r = play(4, { do: 'build', shape: 'bridge' }, { river: true })
  assert.equal(r.last.is, 'done'); assert.equal(count(r, [19, 23], [FLAT, FLAT], [20, 21], 'planks'), 10); assert.equal(count(r, [11, 37], [12, 33], [8, 32], 'planks'), 10)
  const wide = play(4, { do: 'build', shape: 'bridge' }, { river: true, each: (w, b, t) => { if (t === 60 && !once++) b.hears({ id: 1, how: 'wider', n: 1 }) } })
  assert.equal(count(wide, [19, 23], [FLAT, FLAT], [19, 21], 'planks'), 15); assert.equal(count(wide, [11, 37], [12, 33], [8, 32], 'planks'), 15)
  assert.equal(play(4, { do: 'build', shape: 'bridge' }).last.why, 'there is nothing to bridge')
})

test('a house out of boxes: nothing of it before his yes when it is over a hundred, and then all of it', () => {
  const big = [{ walls: [0, 0, 0, 6, 3, 5], of: 'cobblestone' }, { door: [3, 0, 0] }, { roof: [0, 4, 0, 6, 8, 5], of: 'planks' }], look = w => { w.him.look = { x: 26, z: 20 } }; let before = -1
  const r = play(4, { do: 'build', parts: big }, { before: look, on: (m, w) => { if (m.what === 'ask') before = w.placed.size } })
  assert.equal(r.last.is, 'done', r.last.why); assert.ok(!r.last.miss, JSON.stringify(r.last)); assert.ok(before >= 3 && before <= 4, `${before} blocks before he was asked`)
  const walls = count(r, [11, 37], [Y, 33], [8, 32], 'cobblestone'), roof = count(r, [11, 37], [Y, 33], [8, 32], 'planks'); assert.equal(walls, 4 * 22 - 2); assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'door'), 2, 'both halves of it')
  assert.equal(roof, 22 + 18 + 14, 'a ring of 7 by 6, one of 7 by 4, two rows of 7'); assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'dirt'), 0, 'its pillars are gone')
  const no = play(4, { do: 'build', parts: big }, { before: look, yes: false }); assert.equal(no.last.why, 'he said no'); assert.equal(count(no, [11, 37], [Y, 33], [8, 32], 'air'), 27 * 25 * 12, 'the corners are gone again')
  const none = play(4, { do: 'build', parts: big }, { before: look, yes: null, minutes: 3 }); assert.ok(none.w.placed.size <= 4); assert.equal(none.stages.filter(x => x === 'ask').length, 1, 'asked once')
})

test('the four corners count towards the hundred blocks too', () => {
  const r = play(4, { do: 'build', parts: [{ box: [0, 0, 0, 5, 0, 16], of: 'dirt' }] }, { before: w => { w.him.look = { x: 24, z: 20 } }, yes: null, minutes: 3, bag: { dirt: 150 } })
  assert.equal(r.stages.filter(x => x === 'ask').length, 1, JSON.stringify(r.last)); assert.ok(r.w.placed.size <= 4)
})

test('the four corners still count when he asks for it one lower instead of saying yes', () => {
  const lower = n => play(4, { do: 'build', parts: [{ box: [0, 0, 0, 5, 1, n - 1], of: 'dirt' }] }, { before: w => { w.him.look = { x: 24, z: 20 } }, yes: null, minutes: 3, bag: { dirt: 250 }, on: (m, w, b) => { if (m.what === 'ask' && m.rev === 1) b.hears({ id: 1, how: 'lower', n: 1 }) } })
  const big = lower(17), small = lower(16)
  assert.deepEqual(big.said.filter(m => m.what === 'ask').map(m => m.n), [204, 102]); assert.ok(big.w.placed.size <= 4)
  assert.equal(small.last.is, 'done'); assert.equal(small.last.n, 96)
})

test('a yes counts only for the plan he was asked about', () => {
  let rev = 0
  const r = play(4, { do: 'build', parts: [{ box: [0, 0, 0, 5, 3, 5], of: 'cobblestone' }] }, { yes: null, minutes: 6, before: w => { w.him.look = { x: 24, z: 20 } }, on: (m, w, b) => { if (m.what !== 'ask') return; if (!rev) { rev = m.rev; b.hears({ id: 1, how: 'higher', n: 1 }); b.hears({ id: 1, yes: true, rev }) } else assert.ok(m.rev > rev && m.n > 150) } })
  assert.equal(r.stages.filter(x => x === 'ask').length, 2); assert.ok(r.w.placed.size <= 4); assert.ok(!r.b.goal.yes)
  r.b.hears({ id: 9, yes: true, rev: r.b.goal.rev }); assert.ok(!r.b.goal.yes, 'an answer to another job')
})

test('"higher", "not there" and "stop" while it builds', () => {
  let at = 0
  const wall = { do: 'build', shape: 'wall', high: 2 }, look = w => { w.him.look = { x: 22, z: 20 } }
  const high = play(4, wall, { before: look, on: leaves, each: (w, b) => { if (!at && b.goal.laid.size >= 6) { at = 1; b.hears({ id: 1, how: 'higher', n: 2 }) } } })
  assert.equal(count(high, [14, 22], [Y, Y + 3], [20, 20], 'cobblestone'), 36); assert.equal(count(high, [11, 37], [Y, 33], [8, 32], 'cobblestone'), 36)
  at = 0
  const there = play(4, { do: 'build', parts: HOUSE }, { before: w => { w.him.look = { x: 22, z: 20 } }, each: (w, b, t) => {
    if (!at && b.goal.laid.size >= 10) { at = t; b.hears({ id: 1, how: 'not there' }); w.him.look = { x: 30, z: 26 } }
    if (at > 0 && t === at + 100) { assert.ok(b.goal.off); b.hears({ id: 1, how: 'there' }); at = -1 }
  } })
  assert.equal(there.last.is, 'done', there.last.why); assert.equal(count(there, [28, 32], [Y, Y + 2], [24, 28], 'cobblestone'), 46); assert.equal(count(there, [28, 32], [Y + 3, Y + 3], [24, 28], 'planks'), 25)
  assert.equal(count(there, [11, 37], [Y, 33], [8, 32], 'cobblestone'), 46, 'nothing is left where he did not want it')
  at = 0
  const stop = play(4, wall, { before: look, each: (w, b) => { if (!at && b.goal.laid.size >= 5) { at = 1; b.halt(1) } } }), n = stop.w.placed.size
  for (let i = 0; i < 200; i++) stop.b.live(); assert.equal(stop.w.placed.size, n)
  const more = stop.go({ do: 'change', how: 'lower', n: 1 }, 2); assert.equal(more.is, 'done'); assert.equal(count(stop, [11, 37], [Y, 33], [8, 32], 'cobblestone'), 9 - 1, 'only where he stands there is none')
})

test('what somebody else set there stays, and what he takes away twice stays away', () => {
  const mine = [16, Y, 20], look = w => { w.him.look = { x: 22, z: 20 } }; let took = 0
  const r = play(4, { do: 'build', shape: 'wall', high: 3 }, { on: leaves, before: w => { look(w); w.put(...mine, CODE.chest) } })
  assert.equal(r.what(...mine), 'chest'); assert.equal(r.last.why, 'foreign'); assert.equal(r.last.miss, 1); assert.equal(count(r, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone'), 26)
  const t = play(4, { do: 'build', shape: 'wall', high: 3 }, { before: look, on: leaves, each: w => { if (w.get(18, Y, 20) === CODE.cobblestone) { w.put(18, Y, 20, CODE.air); took++ } } })
  assert.equal(took, 2); assert.equal(t.what(18, Y, 20), 'air'); assert.equal(t.last.is, 'done'); assert.equal(t.last.miss, 1)
})

/* A hut that he built himself: three high, a flat roof, a door on his side. */
const hut = (w, x, z) => { for (let a = 0; a < 5; a++) for (let b = 0; b < 5; b++) { const edge = a % 4 === 0 || b % 4 === 0; for (let y = 0; y < 3; y++) if (edge) w.put(x + a, Y + y, z + b, CODE.cobblestone); w.put(x + a, Y + 3, z + b, CODE.planks) } w.put(x + 2, Y + 1, z, CODE.air); w.put(x + 2, Y, z, CODE.door) }

test('a house like that one, over there; that one stays as it is', () => {
  const r = play(4, { do: 'copy' }, { before: (w, b) => { hut(w, 18, 12); w.him.look = { x: 20, z: 12, y: Y + 1, at: { x: 20, y: Y + 2, z: 12 } }; for (let i = 0; i < 30; i++) b.live(); w.him.look = { x: 28, z: 24 } } })
  assert.equal(r.last.is, 'done', r.last.why); assert.ok(!r.last.miss, JSON.stringify(r.last))
  for (const [x, z] of [[18, 12], [26, 22]]) { assert.equal(count(r, [x, x + 4], [Y, Y + 2], [z, z + 4], 'cobblestone'), 46); assert.equal(count(r, [x, x + 4], [Y + 3, Y + 3], [z, z + 4], 'planks'), 25); assert.equal(r.what(x + 2, Y, z), 'door') }
})

test('tear that down, or another roof on it: he is asked first even when it is small, because it is not its own', () => {
  const look = w => { hut(w, 20, 18); w.him.look = { x: 20, z: 20, y: Y + 1, at: { x: 20, y: Y + 1, z: 20 } } }
  const r = play(4, { do: 'raze' }, { before: look }); assert.equal(r.last.is, 'done'); assert.ok(r.stages.includes('ask')); assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'air'), 27 * 25 * 12)
  const no = play(4, { do: 'raze' }, { before: look, yes: false }); assert.equal(count(no, [20, 24], [Y, Y + 3], [18, 22], 'cobblestone'), 46)
  const roof = play(4, { do: 'remake', part: 'roof', of: 'cobblestone' }, { before: look }); assert.equal(roof.last.is, 'done'); assert.equal(count(roof, [20, 24], [Y + 3, Y + 3], [18, 22], 'cobblestone'), 25); assert.equal(count(roof, [20, 24], [Y, Y + 2], [18, 22], 'cobblestone'), 46)
  const box = play(4, { do: 'raze' }, { before: w => { look(w); w.put(21, Y, 19, CODE.chest) } }); assert.equal(box.what(21, Y, 19), 'chest'); assert.equal(box.last.kept, 1)
  assert.equal(play(4, { do: 'raze' }).last.why, 'does not see what he means')
})

test('other walls of something it neither has nor finds: his old ones stay where they are', () => {
  const r = play(4, { do: 'remake', part: 'walls', of: 'birch_planks' }, { before: w => { hut(w, 20, 18); w.him.look = { x: 20, z: 20, y: Y + 1, at: { x: 20, y: Y + 1, z: 20 } } }, minutes: 12 })
  assert.ok(r.stages.includes('ask')); assert.notEqual(r.last.is, 'done'); assert.equal(count(r, [20, 24], [Y, Y + 2], [18, 22], 'cobblestone'), 46)
})

test('other walls: his windows and what stands in the room stay, and a house of glass is meant as it stands', () => {
  const old = [], names = (cells, which) => [...new Set(shapes.part(cells, which).map(c => c.name))].sort().join(' '), of = name => old.map(c => ({ ...c, name: c.name === 'oak_planks' ? name : c.name }))
  for (let x = 0; x < 6; x++) for (let z = 0; z < 6; z++) for (let y = 0; y < 5; y++) if (y % 4 === 0 || x % 5 === 0 || z % 5 === 0) old.push({ x, y, z, name: y === 2 && z === 2 && x === 0 ? 'glass_pane' : y === 2 && z === 3 && x === 5 ? 'iron_bars' : 'oak_planks' })
  for (const [i, name] of ['bookshelf', 'crafting_table', 'enchanting_table', 'chipped_anvil', 'red_carpet', 'lantern', 'loom', 'chest'].entries()) old.push({ x: 1 + i % 4, y: 1, z: 1 + (i >> 2), name })
  for (const which of ['walls', 'floor', 'roof', undefined]) assert.equal(names(old, which), 'oak_planks', which)
  assert.equal(shapes.part(old, 'walls').length, 3 * 20 - 2); assert.equal(names(of('glass'), 'walls'), 'glass glass_pane iron_bars'); assert.equal(names([{ x: 0, y: 0, z: 0, name: 'bookshelf' }]), 'bookshelf')
})

test('tearing down is asked every time, also its own, and that yes is only for what stood there then', () => {
  const asks = r => r.stages.concat(r.said.slice(r.stages.length).map(m => m.what)).filter(x => x === 'ask').length
  const r = play(4, { do: 'build', shape: 'wall', high: 2 }, { before: w => { w.him.look = { x: 22, z: 20 } }, on: (m, w) => { leaves(m, w); if (m.kind === 'raze') { w.put(20, Y, 20, CODE.air); w.put(20, Y, 20, CODE.planks) } } })          // while it asks, he puts another block there
  assert.equal(r.last.is, 'done'); assert.equal(asks(r), 0)
  r.w.him.look = { x: 18, z: 21, y: Y, at: { x: 18, y: Y, z: 20 } }; for (let i = 0; i < 30; i++) r.b.live()
  const gone = r.go({ do: 'raze' }, 2); assert.equal(asks(r), 1, 'it is small and its own, and he may have looked at the wrong one')
  assert.equal(gone.why, 'foreign'); assert.equal(gone.miss, 1); assert.equal(r.what(20, Y, 20), 'planks'); assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'cobblestone'), 0)
  assert.equal(r.go({ do: 'change', how: 'on' }, 3).why, 'nothing there'); assert.equal(r.what(20, Y, 20), 'planks')
  let half = 0; const s = play(4, { do: 'raze' }, { before: w => { hut(w, 20, 18); w.him.look = { x: 20, z: 20, y: Y + 1, at: { x: 20, y: Y + 1, z: 20 } } }, each: (w, b) => { if (!half && count({ what: (...c) => NAMES[w.get(...c)] }, [20, 24], [Y + 3, Y + 3], [18, 22], 'planks') < 20) { half = 1; b.halt(1) } } })
  s.go({ do: 'change', how: 'on' }, 2); assert.equal(asks(s), 2, 'after a stop he is asked again'); assert.equal(count(s, [11, 37], [Y, 33], [8, 32], 'air'), 27 * 25 * 12)
})

test('"not there", and then "higher": it still waits to hear where', () => {
  let at = 0, laid = 0
  const r = play(4, { do: 'build', shape: 'wall', high: 2 }, { minutes: 1, before: w => { w.him.look = { x: 22, z: 20 } }, on: leaves, each: (w, b) => { if (!at && b.goal.laid.size >= 5) { at = 1; b.hears({ id: 1, how: 'not there' }); b.hears({ id: 1, how: 'higher', n: 1 }); laid = w.placed.size } } })
  assert.ok(r.b.goal.off); assert.equal(r.w.placed.size, laid); assert.equal(r.b.goal.p.high, 3)
})

test('this side also on the other side', () => {
  const r = play(4, { do: 'copy', mirror: true }, { before: w => { for (let x = 18; x <= 26; x++) w.put(x, Y, 24, CODE.cobblestone); for (let y = 1; y < 4; y++) w.put(18, Y + y, 24, CODE.planks); w.put(19, Y + 1, 24, CODE.planks); w.him.look = { x: 18, z: 24, y: Y + 1, at: { x: 18, y: Y + 1, z: 24 } } } })
  assert.equal(r.last.is, 'done', r.last.why); assert.equal(count(r, [26, 26], [Y + 1, Y + 3], [24, 24], 'planks'), 3); assert.equal(r.what(25, Y + 1, 24), 'planks'); assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'planks'), 8)
})

test('what it does not have it fetches, and what there is not it says before the end', () => {
  const look = w => { w.him.look = { x: 20, z: 20 } }
  const r = play(4, { do: 'build', shape: 'wall', high: 2 }, { bag: {}, before: look, on: leaves }); assert.equal(r.last.is, 'done', r.last.why); assert.equal(count(r, [14, 20], [Y, Y + 1], [20, 20], 'cobblestone'), 14); assert.ok(r.stages.includes('fetch'))
  const g = play(4, { do: 'build', shape: 'wall', high: 2, of: 'diamond_block' }, { bag: {}, before: look }); assert.equal(g.last.is, 'failed'); assert.equal(g.last.why, 'has nothing to build with')
})

test('"tear that down", and a bump in the ground hides the foot of it: that one all the same, not the one he looked at before', () => {
  const r = play(4, { do: 'raze' }, { before: (w, b) => { hut(w, 18, 10); hut(w, 28, 20); w.him.look = { x: 20, z: 14, y: Y + 1, at: { x: 20, y: Y + 1, z: 14 } }; for (let i = 0; i < 30; i++) b.live(); w.him.look = { x: 27, z: 22, y: Y, at: { x: 27, y: Y - 1, z: 22 } } } })
  assert.equal(count(r, [28, 32], [Y, Y + 3], [20, 24], 'air'), 100); assert.equal(count(r, [18, 22], [Y, Y + 3], [10, 14], 'cobblestone'), 46)
})

test('night falls while it builds: it says so once, and the rest stands in the morning', () => {
  const r = play(4, { do: 'build', shape: 'wall', high: 3 }, { on: leaves, before: w => { w.him.look = { x: 22, z: 20 }; w.time = 12900 } })
  assert.equal(r.stages.filter(x => x === 'dark').length, 1); assert.equal(r.last.is, 'done'); assert.equal(count(r, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone'), 27)
  assert.equal(count(r, [11, 37], [Y, 33], [8, 32], 'dirt'), 0, 'and its cover for the night is gone')
  const stone = play(4, { do: 'build', shape: 'wall', high: 3 }, { on: leaves, bag: { cobblestone: 60 }, before: w => { w.him.look = { x: 22, z: 20 }; w.time = 12900 } })          // nothing but stone, and no pickaxe: ten seconds for each of them, and out it comes
  assert.equal(stone.last.is, 'done'); assert.equal(count(stone, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone'), 27); assert.equal(count(stone, [11, 37], [Y, 33], [8, 32], 'cobblestone'), 27)
})

test('it gets nowhere, whatever it tries: it comes to an end and says so', () => {
  const r = play(4, { do: 'build', shape: 'wall', high: 1 }, { before: w => { w.him.look = { x: 20, z: 20 }; const begin = w.begin.bind(w); w.begin = a => a.do === 'step' ? { act: a, done: true, ok: false, why: 'a drop' } : begin(a) }, on: leaves, minutes: 15 })
  assert.equal(r.last.is, r.last.n ? 'done' : 'failed'); assert.ok(r.last.why === 'reach' || r.last.why === 'no way there', r.last.why)
})

test('what it built for him stays whole when it goes somewhere afterwards, also when he stopped it halfway or it died since', () => {
  const across = { before: w => { w.him.look = { x: 22, z: 20 } }, on: leaves }, wall = { do: 'build', shape: 'wall', high: 3 }
  const come = r => { Object.assign(r.w.him, { x: 18, z: 15 }); Object.assign(r.w.me, { x: 18, y: Y, z: 24 }); const had = count(r, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone'); for (let x = 0; x < 40; x++) for (let y = 0; y < 34; y++) if (r.what(x, y, 20) !== 'cobblestone') r.w.put(x, y, 20, CODE.bedrock)          // the only way is through it
    r.go({ do: 'come' }, 2); return [had, count(r, [14, 22], [Y, Y + 2], [20, 20], 'cobblestone')] }
  assert.deepEqual(come(play(4, wall, across)), [27, 27])
  let at = 0; const half = come(play(4, wall, { ...across, each: (w, b) => { if (!at && b.goal.laid.size >= 9) { at = 1; b.halt(1) } } })); assert.ok(half[0] >= 9 && half[0] < 27); assert.equal(half[1], half[0])
  const r = play(4, wall, across); r.w.placed.clear(); assert.ok(r.w.ours(18, Y, 20)); r.w.put(18, Y, 20, CODE.air); assert.ok(!r.w.ours(18, Y, 20), 'he took it away: what comes there next is not its own')
  assert.ok(!r.w.ours(18, Y, 21) && r.w.may(18, Y - 1, 24))
})

test('another roof that cannot stay up there, or that is no block at all: his old one is not taken away for it', () => {
  const look = w => { hut(w, 20, 18); w.him.look = { x: 20, z: 20, y: Y + 1, at: { x: 20, y: Y + 1, z: 20 } } }, roof = (r, name) => count(r, [20, 24], [Y + 3, Y + 3], [18, 22], name), bag = { sand: 60, coal: 60, cobblestone: 200, dirt: 60 }
  const sand = play(4, { do: 'remake', part: 'roof', of: 'sand' }, { before: look, bag }); assert.equal(roof(sand, 'air'), 0); assert.equal(roof(sand, 'sand'), 16, 'over the walls it stays'); assert.equal(roof(sand, 'planks'), 9); assert.equal(sand.last.miss, 9)
  for (const of of ['coal', 'torch', 'door', 'chest', 'nonsense']) { const r = play(4, { do: 'remake', part: 'roof', of }, { before: look, bag }); assert.equal(r.last.why, 'does not know what that is', of); assert.equal(roof(r, 'planks'), 25) }
  const never = play(4, { do: 'remake', part: 'roof', of: 'cobblestone' }, { bag, before: w => { look(w); const begin = w.begin.bind(w); w.begin = a => a.do === 'place' && a.at.y === Y + 3 ? { act: a, done: true, ok: false, why: 'no room for it' } : begin(a) } })
  assert.ok(roof(never, 'planks') >= 24, `${roof(never, 'air')} holes`); assert.ok(never.last.miss >= 24)
  const off = play(4, { do: 'remake', part: 'roof', of: 'nothing' }, { before: look, bag }); assert.equal(roof(off, 'air'), 25, 'take the roof off')
  const { Home } = require('./home'), R = { blocksByName: { coal_block: { minStateId: 1 }, torch: { minStateId: 2 }, oak_door: { minStateId: 3 }, lava: { minStateId: 1 }, white_bed: { minStateId: 1 } }, itemsByName: { coal_block: 1, coal: 1, torch: 1, oak_door: 1, white_bed: 1 } }, real = of => Home.prototype.block.call({ R, flags: [0, 0, 1, 512] }, of)
  assert.deepEqual(['coal_block', 'planks', 'wool', 'coal', 'torch', 'oak_door', 'lava', 'white_bed', 'constructor'].map(real), [true, true, true, false, false, false, false, false, false])
})

test('a wall of wool: it knows its own blocks again, gets all of it, and kills no sheep for a colour they do not have', () => {
  const real = w => {          // as in the game: every wool has a colour, and "wool" is only what the bag calls all of it
    const name = w.name.bind(w), stock = w.stock.bind(w), begin = w.begin.bind(w); w.name = p => name(p) === 'wool' ? 'white_wool' : name(p); w.stock = of => of === 'white_wool' ? stock('wool') : stock(of)
    w.begin = a => { if (a.do === 'dig' && w.get(a.at.x, a.at.y, a.at.z) === CODE.wool) w.dugWool = (w.dugWool || 0) + 1; return begin(a.what === 'white_wool' ? { ...a, what: 'wool' } : a) }
    w.him.look = { x: 20, z: 20 }; w.beasts = Array.from({ length: 40 }, (_, k) => ({ id: 1000 + k, name: 'sheep', dye: k < 20 ? 'black' : 'white', x: 24 + k % 8, y: Y, z: 9 + (k >> 3) * 4, hp: 2 }))
  }, wall = of => ({ do: 'build', shape: 'wall', high: 2, of }), dead = (r, dye) => r.w.beasts.filter(e => e.gone && e.dye === dye).length
  const any = play(4, wall('wool'), { bag: { wool: 30, dirt: 60 }, before: real, on: leaves }); assert.equal(any.last.is, 'done'); assert.equal(count(any, [14, 20], [Y, Y + 1], [20, 20], 'wool'), 14); assert.ok(!any.w.dugWool)
  const white = play(4, wall('white_wool'), { bag: { dirt: 60 }, before: real, on: leaves }); assert.ok(!white.last.miss, JSON.stringify(white.last)); assert.equal(count(white, [14, 20], [Y, Y + 1], [20, 20], 'wool'), 14); assert.equal(dead(white, 'white'), 14); assert.equal(dead(white, 'black'), 0)
  for (const of of ['red_wool', 'brown_wool']) { const r = play(4, wall(of), { bag: { dirt: 60 }, before: real }); assert.equal(r.last.why, 'has nothing to build with'); assert.equal(dead(r, 'white') + dead(r, 'black'), 0, of) }
  const { Home } = require('./home'), sheep = (id, dye, x) => ({ id, name: 'sheep', position: { x }, metadata: { 9: dye } }), field = { one: { black_wool: 5 }, bot: { entities: [sheep(1, 15, 3), sheep(2, 0, 5), sheep(3, 16, 1)] }, fleece: 9, called: 7, young: 8, led: new Set(), me: { x: 0, y: 0, z: 0 }, cell: p => ({ x: p.x, y: 0, z: 0 }), wet: () => false, kept: () => false }, prey = only => Home.prototype.prey.call({ ...field, only }, 'wool')?.id
  assert.deepEqual([prey(''), prey('white'), prey('black'), prey('red')], [1, 2, 1, undefined])
})

test('nonsense from the planner ends in a word, never in a crash', () => {
  const bad = [{}, { parts: 3 }, { parts: [] }, { parts: [null] }, { parts: [{ box: 'x' }] }, { parts: [{ box: [0, 0] }] }, { parts: [{ box: [0, 0, 0, 900, 900, 900] }] }, { parts: [{ ball: [1, 2, 3] }] }, { shape: 'wall', high: 'many', long: 1e9 }, { parts: [{ air: [0, 0, 0, 3, 3, 3] }] }]
  for (const x of bad) { const r = play(4, { do: 'build', ...x }, { minutes: .2, yes: null }); assert.ok(r.b.goal || r.last.is === 'failed' && r.last.why, JSON.stringify(x)) }
  assert.equal(play(4, { do: 'change', how: 'higher' }).last.why, 'nothing to change')
  for (const [x, y] of [['spruce wood', 'spruce_planks'], ['Spruce', 'spruce_planks'], ['stone bricks', 'stone_bricks'], ['wood', 'planks'], ['stone', 'cobblestone'], ['dark oak planks', 'dark_oak_planks'], ['oak logs', 'oak_log']]) assert.equal(shapes.stuff(x), y)
})
