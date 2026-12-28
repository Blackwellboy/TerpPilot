'use strict'
/* The first evening, tried without Minecraft: node --test. The made-up world counts what he has, what stands there and who lives, not the body. NIGHTS=60 is a long look. */
const test = require('node:test'), assert = require('node:assert')
const plan = require('./plan'), { World, TICKS, CODE, at } = require('./pretend'), { Body, run } = require('./main'), { reflex } = require('./reflex')

function play (seed, { goal, world = {}, before = () => {}, minutes = 20 }) {
  const said = [], w = new World({ seed, evening: true, clock: 0, ...world }), b = new Body(w, m => m.t === 'event' && said.push(m))
  before(w, b); b.take({ id: 1, n: 1, ...goal }); run(b, minutes); return { w, b, said, last: said.at(-1) }
}
const calm = { mobs: false, hang: 0, sloppy: 0 }, sum = c => Object.values(c || {}).reduce((x, y) => x + y, 0)
/* A chest of his beside him, with things in it, and the body next to it. */
const chest = (w, inside) => { const p = { x: w.him.x + 1, z: w.him.z }; p.y = w.top(p.x, p.z) + 1; w.put(p.x, p.y, p.z, CODE.chest); const c = w.chests[at(p.x, p.y, p.z)] = inside; return { p, c } }

test('the way to an iron sword: raw iron, a furnace, fuel, and nothing before what it needs', () => {
  const bag = { left: {} }, did = []
  for (let k = 0; k < 200; k++) {
    const p = plan.next(bag, { table: true, furnace: !!bag.stood, coal: false, oven: bag.oven }, 'iron_sword', 1); if (!p) break
    did.push(`${p.do} ${p.what}`)
    if (p.do === 'mine') { const x = { stone: 'cobblestone', iron_ore: 'raw_iron', coal_ore: 'coal' }[p.what] || p.what; bag[x] = (bag[x] || 0) + 1 }
    else if (p.do === 'craft') { for (const [x, n] of Object.entries(plan.RECIPES[p.what].of)) { bag[x] -= n; assert.ok(bag[x] >= 0, `${p.what} without ${x}`) } bag[p.what] = (bag[p.what] || 0) + (plan.RECIPES[p.what].makes || 1); if (/pickaxe/.test(p.what)) bag.left[p.what] = 99 }
    else if (p.do === 'place') { bag[p.what]--; bag.stood = true }
    else if (p.do === 'bake') { assert.ok(bag.stood && plan.fuel(bag) >= 1 && bag[p.what] >= p.n); bag[p.what] -= p.n; bag.oven = { what: p.makes, n: p.n } }
    else if (p.do === 'fetch') { bag[bag.oven.what] = (bag[bag.oven.what] || 0) + bag.oven.n; bag.oven = null }
    else assert.fail(JSON.stringify(p))
  }
  assert.equal(bag.iron_sword, 1, did.join(', ')); assert.ok(did.indexOf('craft stone_pickaxe') < did.indexOf('mine iron_ore') && did.some(x => x.startsWith('bake')))
})

const N = Number(process.env.NIGHTS || 12)
test(`${N} evenings: a closed house, iron tools and food for him, and both see the morning`, t => {
  let ready = 0, given = 0, alive = 0, woke = 0
  for (let seed = 1; seed <= N; seed++) {
    const said = [], w = new World({ seed, evening: true, clock: 0 }); let up = 0
    const b = new Body(w, m => { if (m.t !== 'event') return; said.push(m); if (m.what === 'aside' && w.house) { const q = w.spot(w.house, [5, 0]); if (w.open(q.x, q.y, q.z)) Object.assign(w.him, q) } if (m.what === 'ready') up = w.time })
    b.take({ id: 1, do: 'night', n: 1 })
    while (w.time < 24000) { b.live(); if (up && w.time > 12500 && w.house && !w.inside(w.him)) Object.assign(w.him, w.spot(w.house, [2, 0])); if (up && w.time > 13100 && w.bed() && !w.him.asleep) w.him.asleep = true }
    if (up && up < 13000 && !w.missing().filter(a => a.what !== 'door' || !w.shut(a.at)).length) ready++
    if (w.him.got.iron_sword && w.him.got.iron_pickaxe && w.him.got.food) given++
    if (!w.deaths) alive++
    if (said.some(m => m.is === 'done')) woke++
  }
  t.diagnostic(`ready before dark ${ready}, sword, pickaxe and food for him ${given}, without a death ${alive}, said done ${woke}, of ${N}`)
  assert.ok(ready >= .85 * N && given >= .85 * N && alive >= .95 * N && woke >= .95 * N, JSON.stringify({ ready, given, alive, woke }))
})

test('smelt: all it has, and its furnace comes along again', () => {
  const { w, last } = play(4, { goal: { do: 'smelt', what: 'iron', n: 64 }, world: calm, before: w => { w.hand('raw_iron', 5); w.hand('furnace', 1); w.hand('log', 5) } })
  assert.equal(last.is, 'done'); assert.equal(w.bag.iron_ingot, 5); assert.ok(!w.bag.raw_iron); assert.equal(last.n, 5)
  for (const [what, why] of [['iron', /none of it/], ['dirt', /cannot be baked/]]) { const r = play(4, { goal: { do: 'smelt', what, n: 5 }, world: calm }); assert.equal(r.last.is, 'failed'); assert.match(r.last.why, why) }
})
test('its own chest: put away, take out, and the world counts', () => {
  const { w, b, last } = play(4, { goal: { do: 'store', what: 'dirt', n: 7 }, world: calm, before: w => { w.hand('dirt', 9); w.hand('chest', 1) } })
  assert.equal(last.is, 'done'); assert.equal(last.n, 7); assert.equal(sum(Object.values(w.chests)[0]), 7); assert.equal(w.bag.dirt, 2)
  b.take({ id: 2, do: 'take', what: 'dirt', n: 3 }); run(b, 3); assert.equal(w.bag.dirt, 5); assert.equal(sum(Object.values(w.chests)[0]), 4)
  assert.equal(play(4, { goal: { do: 'store', what: 'coal', n: 7 }, world: calm }).last.why, 'has none of it')
})
test('its own chest stands where he asked for it, not where the wood for it grew', () => {
  let far = 0, went = 0
  for (let seed = 1; seed <= 8; seed++) { let from; const r = play(seed, { goal: { do: 'store', what: 'dirt', n: 7 }, world: calm, before: w => { w.hand('dirt', 9); from = { ...w.me } } }); assert.equal(r.last.is, 'done', r.last.why); const c = r.b.trail.reduce((m, t) => Math.max(m, Math.hypot(t.x - from.x, t.z - from.z)), 0); if (c > 9) went++; far = Math.max(far, Math.hypot(r.w.me.x - from.x, r.w.me.z - from.z)) }
  assert.ok(went, 'the wood grew beside it every time, so this showed nothing'); assert.ok(far < 9, `${far} blocks away`)
})
test('his chest: only when he names it, only what he names, and never empty', () => {
  let c
  const before = (w, b) => { c = chest(w, { iron_ingot: 4, dirt: 1 }).c }
  let r = play(4, { goal: { do: 'take', what: 'iron_ingot', n: 2, chest: 'his' }, world: calm, before }); assert.equal(r.last.is, 'done', r.last.why); assert.deepEqual(c, { iron_ingot: 2, dirt: 1 })
  const all = w => { c = chest(w, { iron_ingot: 4 }).c }
  r = play(4, { goal: { do: 'take', what: 'iron_ingot', n: 64, chest: 'his' }, world: calm, before: all }); assert.equal(c.iron_ingot, 1)
  r = play(4, { goal: { do: 'take', what: 'iron_ingot', n: 2 }, world: calm, before }); assert.equal(r.last.is, 'failed'); assert.deepEqual(c, { iron_ingot: 4, dirt: 1 }, 'it went to his chest without being told')
})
test('meat: only of animals nobody keeps', () => {
  const { w, last } = play(4, { goal: { do: 'get', what: 'meat', n: 3 }, world: calm }); assert.equal(last.is, 'done'); assert.ok(w.bag.meat >= 3)
  const r = play(4, { goal: { do: 'get', what: 'meat', n: 3 }, world: calm, before: w => w.beasts.forEach(x => { x.kept = true }) }); assert.equal(r.last.is, 'failed'); assert.ok(!r.w.beasts.some(x => x.gone))
})
test('guard: beside him, and no animal is hurt', () => {
  let away = 0, k = 0
  const said = [], w = new World({ seed: 6, evening: true, clock: 13500, hang: 0 }), b = new Body(w, m => said.push(m)); w.hand('stone_sword', 1); w.hand('cobblestone', 20); b.take({ id: 1, do: 'guard', n: 1 })
  for (let t = 0; t < 120 * TICKS; t++) { b.live(); if (t > 200) { k++; if (Math.hypot(w.me.x - w.him.x, w.me.z - w.him.z) > 8) away++ } }
  assert.ok(away < k / 4, `${away} of ${k}`); assert.ok(!w.beasts.some(x => x.gone || x.hp < 2))
})
test('in its closed house it builds no wall round itself at night, outside it does', () => {
  const s = { me: { x: 0, y: 10, z: 0, hp: 20, food: 20, air: 20 }, ways: [], open: [{ x: 1, y: 10, z: 0 }], mobs: [], bag: { cobblestone: 9 }, night: true, sky: true, light: 9, free: 9, idle: 0 }
  assert.equal(reflex(s)?.do, 'place'); assert.equal(reflex({ ...s, hidden: true }), null)
})
test('sleep: only with a bed of its own, and only at night', () => {
  const put = w => w.hand('bed', 1)
  assert.equal(play(4, { goal: { do: 'sleep' }, world: { ...calm, clock: 1000 }, before: put, minutes: 1 }).last.why, 'it is not night')
  assert.equal(play(4, { goal: { do: 'sleep' }, world: { ...calm, clock: 14000 }, minutes: 1 }).last.why, 'has no bed')
  const r = play(4, { goal: { do: 'sleep' }, world: { ...calm, clock: 14000 }, before: w => { put(w); w.him.asleep = true }, minutes: 2 }); assert.equal(r.last.is, 'done', r.last.why); assert.ok(r.w.time >= 24000)
})
test('follow: a bed it cannot get to or lie in does not end it', () => {
  for (const broken of ['walk', 'sleep']) {
    const r = play(4, { goal: { do: 'follow' }, world: { ...calm, clock: 14000 }, before: (w, b) => { const p = { x: w.me.x + 6, z: w.me.z }; p.y = w.top(p.x, p.z) + 1; w.put(p.x, p.y, p.z, CODE.bed); w.placed.add(at(p.x, p.y, p.z)); w.him.asleep = true; const way = w.route.bind(w), begin = w.begin.bind(w); if (broken === 'walk') w.route = (to, ...more) => (to.near || to.touch).x === p.x ? null : way(to, ...more); else w.begin = a => a.do === 'sleep' ? Object.assign(begin({ do: 'still' }), { act: a, done: true, ok: false, why: 'monsters near' }) : begin(a) }, minutes: 2 })
    assert.ok(!r.said.some(m => m.is === 'failed') && r.b.goal?.do === 'follow', broken + ': ' + JSON.stringify(r.said))
  }
})
test('give: given is what he picked up, not what it threw', () => {
  const r = play(4, { goal: { do: 'give', what: 'dirt', n: 2 }, world: calm, before: w => { w.hand('dirt', 3); w.took = {} }, minutes: 2 })
  assert.equal(r.last.is, 'failed'); assert.equal(r.last.why, 'it fell out of reach')
  assert.equal(play(4, { goal: { do: 'give', what: 'dirt', n: 2 }, world: calm, before: w => w.hand('dirt', 3), minutes: 2 }).last.is, 'done')
})
test('give: not while he swims, it would sink', () => {
  const r = play(4, { goal: { do: 'give', what: 'dirt', n: 2 }, world: calm, before: w => { w.hand('dirt', 3); w.wet = () => true }, minutes: 2 })
  assert.equal(r.last.why, 'he is in the water'); assert.equal(r.w.bag.dirt, 3)
})
test('come: where the way finder sees no end it goes back the way it came', () => {
  const w = new World({ seed: 4, evening: true, clock: 0, ...calm }), said = [], b = new Body(w, m => m.t === 'event' && said.push(m)), to = { x: w.him.x + 20, z: w.him.z + 20 }, off = () => Math.hypot(w.me.x - w.him.x, w.me.z - w.him.z); to.y = w.top(to.x, to.z) + 1
  const ask = (id, more) => { b.take({ id, ...more }); run(b, 4); return said.at(-1) }
  assert.equal(ask(1, { do: 'go', ...to }).is, 'done', said.at(-1).why); assert.ok(off() > 20, `only ${off()} away`)
  const real = w.route.bind(w); w.route = (to, ...more) => { const p = to.near || to.touch; return Math.hypot(w.me.x - p.x, w.me.z - p.z) > 16 ? null : real(to, ...more) }
  const trail = b.trail; b.trail = []; assert.equal(ask(2, { do: 'come' }).why, 'no way there'); b.trail = trail; assert.equal(ask(3, { do: 'come' }).is, 'done', said.at(-1).why); assert.ok(off() < 5)
})
