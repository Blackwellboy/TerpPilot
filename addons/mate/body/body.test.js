'use strict'
/* The body's thinking, tried without Minecraft: node --test. The made-up world counts iron and deaths, not the body. SEEDS=20 is a quick look. */
const test = require('node:test'), assert = require('node:assert')
const { reflex, NAMES } = require('./reflex'), plan = require('./plan'), { World, judge, TICKS } = require('./pretend'), { Body, run, CAN } = require('./main')

// ---- the reflexes, one by one and side by side -----------------------------
const way = (x, more) => ({ x, y: 10, z: 0, drop: 0, lava: false, water: false, loose: false, seen: false, ...more })
const calm = more => ({ me: { x: 0, y: 10, z: 0, hp: 20, food: 20, air: 20, wet: false, lava: false, fire: false }, ways: [way(1), way(-1)], open: [{ x: 1, y: 10, z: 0 }, { x: -1, y: 10, z: 0 }], mobs: [], bag: { cobblestone: 20, apple: 2, torch: 3 }, tool: { name: 'stone_pickaxe', left: 80 }, free: 20, sky: false, night: false, light: 12, idle: 0, halt: false, makes: [], water: null, above: false, next: null, ...more })
const me = more => ({ me: { ...calm().me, ...more } }), mob = (name, x, more) => ({ id: 1, name, x, y: 10, z: 0, far: Math.abs(x), sees: true, ...more })
// what brings each one on by itself, and what it must do then
const CASES = [null,
  [{ me: { wet: true, air: 5 }, ways: [way(0, { y: 11, up: true, water: true })] }, a => a.do === 'step' && a.to.y === 11],
  [{ me: { lava: true, fire: true }, ways: [way(1, { lava: true }), way(-1), way(0, { z: 1, water: true })] }, a => a.do === 'step' && a.to.z === 1],
  [{ next: { do: 'dig', at: { x: 0, y: 9, z: 0 } } }, a => a.do === 'again' && a.why === 'straight down'],
  [{ mobs: [mob('creeper', 4)] }, a => a.do === 'step' && a.to.x === -1],
  [{ me: { hp: 7, food: 19 }, open: [] }, a => a.do === 'eat'],
  [{ mobs: [mob('skeleton', 9)], ways: [way(1, { seen: true }), way(-1)] }, a => a.do === 'step' && a.to.x === -1],
  [{ halt: true }, a => a.do === 'still'],
  [{ mobs: [mob('zombie', 2)] }, a => a.do === 'hit'],
  [{ me: { food: 13 } }, a => a.do === 'eat' && a.what === 'apple'],
  [{ night: true, sky: true }, a => a.do === 'place'],
  [{ idle: 11 }, a => a.do === 'again'],
  [{ free: 0 }, a => a.do === 'drop' && a.what === 'cobblestone'],
  [{ light: 0 }, a => a.do === 'place' && a.what === 'torch']
]
const state = (...parts) => {               // both things at once, and nothing of either is lost
  const s = calm()
  for (const p of parts) for (const [k, v] of Object.entries(p)) if (k === 'me') s.me = { ...s.me, ...v }; else if (k === 'mobs') s.mobs = [...s.mobs, ...v]; else s[k] = v
  return s
}

test('nothing happens when nothing presses', () => assert.equal(reflex(calm()), null))
for (let n = 1; n < CASES.length; n++) {
  test(`reflex ${n}, ${NAMES[n]}, alone`, () => { const a = reflex(state(CASES[n][0])); assert.equal(a?.rule, n); assert.ok(CASES[n][1](a), JSON.stringify(a)) })
  if (n > 1) test(`${NAMES[n - 1]} comes before ${NAMES[n]}`, () => assert.equal(reflex(state(CASES[n][0], CASES[n - 1][0]))?.rule, n - 1))
}
test('his halt: only 1 to 6 still move it', () => {
  for (let n = 1; n < CASES.length; n++) assert.equal(reflex(state(CASES[n][0], { halt: true })).rule, Math.min(n, 7))
})
test('under a rock in the water it goes back to where it had air, and only then', () => {
  const back = { do: 'step', to: { x: -1, y: 10, z: 0 } }, under = air => ({ ...calm(me({ wet: true, air })), ways: [way(1, { water: true })], back })
  assert.deepEqual(reflex(under(5)), { ...back, rule: 1, name: NAMES[1] }); assert.notEqual(reflex(under(15))?.rule, 1)
  assert.notEqual(reflex({ ...under(5), back: undefined })?.rule, 1)
})

test('footing: up, lava, a drop, sand, and headroom for a step', () => {
  const next = (next, more) => reflex(calm({ next, ...more }))?.why
  assert.equal(next({ do: 'dig', at: { x: 0, y: 12, z: 0 } }), 'straight up'); assert.equal(next({ do: 'dig', at: { x: 0, y: 12, z: 0 }, stair: true }), undefined); assert.equal(next({ do: 'dig', at: { x: 0, y: 9, z: 0 }, stair: true }), 'straight down')
  assert.equal(next({ do: 'dig', at: { x: 0, y: 9, z: 0 }, leaf: true }), undefined); assert.equal(next({ do: 'dig', at: { x: 0, y: 8, z: 0 }, leaf: true }), 'straight down')
  assert.equal(next({ do: 'dig', at: { x: 1, y: 10, z: 0 }, holds: true }), 'lava behind it')
  const step = { do: 'step', to: { x: 1, y: 6, z: 0 } }
  assert.equal(next(step, { ways: [way(1, { y: 6, drop: 4 })] }), 'a drop'); assert.equal(next(step, { ways: [way(1, { y: 6, drop: 3 })] }), undefined); assert.equal(next(step, { ways: [way(1, { y: 6, drop: 5, water: true })] }), undefined); assert.equal(next(step, { ways: [way(1, { y: 6, lava: true })] }), 'lava')
})
test('it changes nothing it is given', () => { for (const c of CASES.slice(1)) { const s = state(c[0]), was = JSON.stringify(s); reflex(s); assert.equal(JSON.stringify(s), was) } })

// ---- the plan --------------------------------------------------------------
test('the way to iron, one step after the other', () => {
  const bag = { left: {} }, near = { table: false }, seen = []
  for (let k = 0; k < 200; k++) {
    const p = plan.next(bag, near, 'iron', 10)
    if (!p) break
    const name = `${p.do} ${p.what}`; if (seen.at(-1) !== name) seen.push(name)
    if (p.do === 'place') { bag[p.what]--; near.table = true } else if (p.do === 'craft') {
      for (const [x, n] of Object.entries(plan.RECIPES[p.what].of)) { bag[x] -= n; assert.ok(bag[x] >= 0, `${p.what} without ${x}`) }
      bag[p.what] = (bag[p.what] || 0) + plan.RECIPES[p.what].makes; bag.left[p.what] = 60
    } else { const got = Object.keys(plan.FROM).find(x => plan.FROM[x].block === p.what); bag[got] = (bag[got] || 0) + 1 }
  }
  assert.equal(bag.raw_iron, 10)
  const at = x => { const i = seen.indexOf(x); assert.ok(i >= 0, `${x} is not in ${seen}`); return i }
  const order = ['mine log', 'place crafting_table', 'craft wooden_pickaxe', 'mine stone', 'craft stone_pickaxe', 'mine iron_ore'].map(at)
  assert.deepEqual(order, [...order].sort((a, b) => a - b))
})
test('any bag: no iron with a wooden pickaxe, nothing made without the material', () => {
  const r = (seed => () => (seed = Math.imul(seed, 48271) >>> 0) / 4294967296)(7), some = n => Math.floor(r() * n)
  for (let k = 0; k < 20000; k++) {
    const bag = { left: {} }
    for (const x of ['log', 'planks', 'stick', 'crafting_table', 'cobblestone', 'raw_iron', 'coal', 'wooden_pickaxe', 'stone_pickaxe']) if (r() < .4) bag[x] = /pickaxe/.test(x) ? 1 : some(9)
    for (const x of ['wooden_pickaxe', 'stone_pickaxe']) if (bag[x]) bag.left[x] = some(12)
    const near = { table: r() < .5 }, want = ['iron', 'stone', 'coal', 'wood', 'torch', 'stone_sword', 'planks'][some(7)], p = plan.next(bag, near, want, 1 + some(12)), about = JSON.stringify({ bag, near, want, p })
    if (!p) { assert.ok(plan.count(bag, plan.named(want)) >= 1, about); continue }
    assert.notEqual(p.do, 'cannot', about)
    if (p.what === 'iron_ore') assert.ok(bag.stone_pickaxe && bag.left.stone_pickaxe > plan.WORN, about)
    if (p.what === 'stone' || p.what === 'coal_ore') assert.ok(plan.ANY.some(t => bag[t] && bag.left[t] > plan.WORN), about)
    if (p.do === 'craft') { assert.ok(!plan.RECIPES[p.what].table || near.table, about); for (const [x, n] of Object.entries(plan.RECIPES[p.what].of)) assert.ok((bag[x] || 0) >= n, about) }
    if (p.do === 'place') assert.ok(bag[p.what] > 0, about)
  }
})
test('numbers out of range are cut, and strange names are not taken', () => {
  assert.deepEqual([-5, 0, 9999, 3.7, 'x', NaN, null, Infinity].map(plan.clamp), [1, 1, 64, 3, 1, 1, 1, 1])
  assert.ok(!plan.known('constructor') && !plan.known('__proto__') && !plan.known('') && plan.known('Iron') && plan.known('crafting table'))
})

// ---- the whole body in the made-up world -----------------------------------
function play (seed, { goal = {}, world = {}, first = () => {}, minutes = 60, before = () => {} } = {}) {
  const said = [], w = new World({ seed, ...world }), b = new Body(w, m => said.push(m))
  before(w, b); b.take({ id: 1, do: 'get', what: 'iron', n: 10, ...goal }); first(w, b); run(b, minutes)
  return { w, b, said, last: said.at(-1) }
}
const SEEDS = Number(process.env.SEEDS || 100)
test(`${SEEDS} worlds: ten iron without a death in at least 95 of 100`, t => {
  const bad = [], times = []
  for (let seed = 1; seed <= SEEDS; seed++) { const { w, last } = play(seed), j = judge(w, last?.is, 10); times.push(w.age / TICKS / 60); if (!j.ok) bad.push(`seed ${seed}: ${j.why}`) }
  t.diagnostic(`${SEEDS - bad.length} of ${SEEDS}, the middle one took ${times.sort((a, b) => a - b)[SEEDS >> 1].toFixed(1)} minutes in there. ${bad.join('; ')}`)
  assert.ok(SEEDS - bad.length >= .95 * SEEDS, bad.join('\n'))
})
test('the same worlds without the reflexes are deadly, so those are what keeps it alive', t => {
  const real = require.cache[require.resolve('./reflex')].exports.reflex, path = require.resolve('./main')
  require.cache[require.resolve('./reflex')].exports.reflex = () => null; delete require.cache[path]
  const Reckless = require('./main').Body
  require.cache[require.resolve('./reflex')].exports.reflex = real
  let deaths = 0
  for (let seed = 1; seed <= 30; seed++) { const w = new World({ seed }), b = new Reckless(w); b.take({ id: 1, do: 'get', what: 'iron', n: 10 }); run(b, 60); deaths += w.deaths > 0 }
  t.diagnostic(`${deaths} of 30 died`); assert.ok(deaths >= 5, `only ${deaths} died`)
})

test('caught: a body that says done at six', () => {
  const { w } = play(3, { goal: { n: 6 } })
  assert.equal(judge(w, 'done', 6).ok, true); assert.match(judge(w, 'done', 10).why, /only 6 of 10 were mined/)
})
test('caught: iron that somebody gave it', () => {
  const { w, last } = play(3, { before: w => w.hand('raw_iron', 10) })
  assert.equal(last.is, 'done'); assert.match(judge(w, last.is, 10).why, /only 0 of 10 were mined/)
})
test('caught: a death, and it says so itself', () => {
  const { w, last } = play(3, { first: w => { for (let k = 0; k < 60; k++) w.tick(); w.hurt(99, 'a creeper') } })
  assert.equal(last.is, 'died'); assert.equal(last.why, 'a creeper'); assert.match(judge(w, 'done', 10).why, /it died: a creeper/)
})
test('caught: digging that never comes back ends the goal after three times', () => {
  const { w, last } = play(3, { world: { hang: (a, name) => name === 'iron_ore' } })
  assert.equal(last.is, 'failed'); assert.equal(last.why, 'it hung'); assert.equal(judge(w, last.is, 10).ok, false); assert.ok(w.age < 15 * 60 * TICKS, 'it took too long to give up')
  let n = 0; const once = play(3, { world: { hang: () => n++ < 2 } })
  assert.equal(once.last.is, 'done', 'two in a row are not the end')
})
test('a goal with n = -5 is one, with 9999 it is 64', () => {
  for (const [n, want] of [[-5, 1], [9999, 64]]) { const b = new Body(new World({ seed: 3 })); b.take({ id: 1, do: 'get', what: 'iron', n }); assert.equal(b.goal.n, want) }
})
test('what it cannot do, or does not know, it says at once', () => {
  for (const [goal, why] of [[{ do: 'smelt' }, /cannot smelt yet/], [{ what: 'diamonds' }, /does not know/], [{ do: 'give', what: 'iron' }, /none of it/], [{ do: 'go' }, /where that is/]]) { const { last } = play(3, { goal }); assert.equal(last.is, 'failed'); assert.match(last.why, why) }
})
test('going to coordinates: the right place on the wrong floor is not there yet', () => {
  const goal = { do: 'go' }
  const { last, w } = play(4, { goal, world: { mobs: false, hang: 0, sloppy: 0 }, before: w => Object.assign(goal, { x: w.me.x, y: w.me.y - 4, z: w.me.z }) })
  assert.equal(last.is, 'done'); assert.ok(Math.abs(w.me.y - goal.y) <= 1.5, `at ${w.me.y} instead of ${goal.y}`)
})
test('come, follow, give, shelter, light, craft', () => {
  const near = (w, d) => Math.hypot(w.me.x - w.him.x, w.me.y - w.him.y, w.me.z - w.him.z) <= d
  const walk = w => { const x = w.him.x < 20 ? 34 : 5; Object.assign(w.him, { x, y: w.top(x, w.him.z) + 1 }) }
  const calmly = { mobs: false, hang: 0 }
  const come = play(4, { goal: { do: 'come' }, world: calmly, before: walk }); assert.equal(come.last.is, 'done'); assert.ok(near(come.w, 3))
  const follow = play(4, { goal: { do: 'follow' }, world: calmly, before: walk, minutes: 1 }); assert.equal(follow.said.length, 0); assert.ok(near(follow.w, 4))
  walk(follow.w); run(follow.b, 1); assert.ok(near(follow.w, 4), 'it lost him')
  const give = play(4, { goal: { do: 'give', what: 'coal', n: 5 }, world: calmly, before: w => { w.hand('coal', 3); walk(w) } }); assert.equal(give.last.is, 'done'); assert.equal(give.w.him.got.coal, 3); assert.equal(give.last.n, 3)
  const hut = play(4, { goal: { do: 'shelter' }, world: calmly, before: w => w.hand('dirt', 12) }); assert.equal(hut.last.is, 'done'); assert.equal(hut.w.look().open.length, 0)
  const made = play(4, { goal: { do: 'craft', what: 'torches', n: 4 }, world: calmly }); assert.equal(made.last.is, 'done'); assert.ok(made.w.bag.torch >= 4)
  assert.deepEqual(CAN.filter(d => !['get', 'craft', 'give', 'go', 'come', 'follow', 'stay', 'shelter', 'eat', 'light', 'find', 'leave'].includes(d)), [])
})
test('halt: it lets go at once and stays where it is', () => {
  const said = [], w = new World({ seed: 5, mobs: false }), b = new Body(w, m => said.push(m))
  b.take({ id: 1, do: 'get', what: 'iron', n: 10 }); for (let k = 0; k < 400; k++) b.live()
  b.halt(2); assert.equal(w.call, null); assert.deepEqual(said.at(-1), { t: 'event', id: 2, is: 'halted' })
  while (w.fell) w.tick()
  const at = JSON.stringify([w.me.x, w.me.y, w.me.z]), mined = JSON.stringify(w.mined)
  for (let k = 0; k < 600; k++) b.live()
  assert.equal(JSON.stringify([w.me.x, w.me.y, w.me.z]), at); assert.equal(JSON.stringify(w.mined), mined)
})
