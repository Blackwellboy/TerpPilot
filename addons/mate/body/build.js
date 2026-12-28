'use strict'
/* How the body builds what he asks for, on top of main.js: a wall from here to there, a bridge, anything out of boxes, the same house once more, tear it down, a roof of something else. shapes.js says which blocks; this fetches them,
   shows him the corners, asks once when it is much or when it is not its own, lays block after block, and climbs on a pillar of dirt where it cannot reach. These are methods of Body.
   Never a block into somebody, never one in the place of something that was set there, unless he said so. What he takes away again twice stays away. */
const plan_ = require('./plan'), { away } = require('./reflex'), { TICKS } = require('./pretend'), shapes = require('./shapes'), { FLAG } = require('./house')
const { id, stuff, same, natural, built, KEEPS, SIDES } = shapes, { OPEN, FREE, DOOR } = FLAG

const MANY = 100, REACH = 4.2, PILLAR = ['dirt', 'cobblestone', 'planks']
const STONY = /stone|brick|ore$|andesite|diorite|granite|tuff|concrete$|terracotta|prismarine|blackstone|basalt|quartz|furnace/          // with bare hands it would take minutes and give nothing
const HELP = /^(dirt|grass_block|cobblestone|crafting_table|furnace|door)$|planks$/          // what it stands on or walls itself in with. What he put in its place stays
const LOOSE = /^(sand|red_sand|gravel)$|concrete_powder$/          // falls when nothing is under it
const SHEEP = /^(white|black|gray|light_gray|brown|pink)$/          // the colours they come in. The others would have to be dyed
const middle = (p, c) => Math.hypot(c.x - p.x, c.y + .5 - p.y - 1.62, c.z - p.z)          // from its eyes, when it stands at p, to the middle of that block

module.exports = {
  // ---- where he means ---------------------------------------------------------
  /* What he looks at is written down all the time: until a sentence has become a goal he looks somewhere else. */
  watches () { const g = this.w.gaze?.(); if (g) { this.looks.push({ ...g, t: this.w.age }); if (this.looks.length > 150) this.looks.shift() } },

  /* What he looks at, or looked at last for half a second. of: only such a block counts. */
  looked (of = () => true) {
    let run = null, last = null
    for (let i = this.looks.length - 1; i >= 0 && this.w.age - this.looks[i].t < 20 * TICKS; i--) {
      const x = this.looks[i]
      if (!x.at || !of(x.at)) { run = null; continue }
      last ??= x
      if (!run || away(run.at, x.at) > 2.5) run = x
      if (run.t - x.t >= TICKS / 2) return run
    }
    return last
  },
  facing () { const way = this.looks.at(-1)?.way || [1, 0]; return { away: way, right: [-way[1], way[0]] } },

  // ---- the plan -----------------------------------------------------------------
  /* From what he said to the single blocks. p: what was asked, with everything he changed since. */
  draw (p, laid) {
    const w = this.w, note = {}; let cells; w.ignore = laid          // what it laid itself is not the ground
    const like = x => { const of = stuff(x); return of === 'planks' || of === 'log' ? (p.wood ??= w.wood?.(this.shun) || '') + (p.wood ? '_' : '') + of : of }
    if (p.kind === 'wall') cells = shapes.wall(w, { ...p, of: like(p.of || 'cobblestone') })
    if (p.kind === 'bridge') cells = shapes.bridge(w, { ...p, of: like(p.of || 'planks') })
    if (p.kind === 'parts') cells = shapes.settle(w, this.bigger(shapes.compile(p.parts), p).map(c => ({ ...c, of: like(c.of) })), p)
    if (p.kind === 'copy') { const c = shapes.copy(p.old); note.left = c.left.length; cells = shapes.settle(w, this.bigger(c.cells, p), p) }
    if (p.kind === 'mirror') cells = shapes.mirror(w, p.old, p.him)
    if (p.kind === 'raze') { cells = p.old.filter(c => !KEEPS.test(c.name)).map(c => ({ ...c, of: 'air', all: true })); note.kept = p.old.length - cells.length; if (!cells.length) throw new Error('nothing there') }
    if (p.kind === 'remake') { const of = like(p.of); cells = shapes.part(p.old, p.part).filter(c => !same(c.name, of)).map(c => ({ ...c, of })); if (!cells.length) throw new Error('it is like that already') }
    const all = new Map(); for (const air of [true, false]) for (const c of cells) if ((c.of === 'air') === air) all.set(id(c.x, c.y, c.z), c)
    for (const c of cells) if (c.of === 'door') all.set(id(c.x, c.y + 1, c.z), { x: c.x, y: c.y + 1, z: c.z, of: 'air', top: true })          // where its upper half comes
    return { cells: all, down: p.kind === 'raze', told: p.old && p.kind !== 'copy' && p.kind !== 'mirror' ? new Set(all.keys()) : new Set(), ...note }
  },
  bigger (cells, p) { for (const k of ['x', 'y', 'z']) if (p.grow?.[k]) cells = shapes.stretch(cells, k, p.grow[k]); return cells },

  /* A new goal: what he means by here, there, this and that. Gives why it cannot be, or nothing. */
  plans (g, m) {
    const w = this.w, him = w.him, of = m.of ? stuff(m.of) : undefined, num = (x, or) => Number.isFinite(Number(x)) && x !== null && x !== undefined ? Math.trunc(Number(x)) : or
    if (g.do === 'change') {
      if (!this.draft) return 'nothing to change'
      Object.assign(g, this.draft); if (g.plan.told.size) g.agreed = 0          // his yes to tearing down or changing something was for that once
      if (g.p.kind === 'raze') g.p = { ...g.p, old: g.p.old.filter(c => w.name(c) === c.name) }          // what still stands there of it
      return this.change(m, g)
    }
    if (him.gone) return 'he is not near'
    if (!this.looks.length) this.watches()          // it has only just come into the world
    const feet = { x: him.x, y: him.y, z: him.z }, face = this.facing(), there = this.looked()?.free, p = { of, him: feet, ...face }
    // what he looked at last, or right beside it: a hill in front of a house does not make it another house. A copy goes to where he looks last, so there it has to be the thing itself
    const thing = () => { const near = q => built(w, q) ? q : this.nextTo(q, 2), hit = g.do === 'copy' && !m.mirror && this.looked(q => built(w, q)) || this.looked(near), at = hit ? near(hit.at) : this.nextTo(feet); if (!at) throw new Error('does not see what he means'); return shapes.scan(w, at) }
    try {
      if (g.do === 'build' && m.shape === 'bridge') Object.assign(p, { kind: 'bridge', a: feet, way: face.away, wide: num(m.wide, 2) })
      else if (g.do === 'build' && m.shape === 'wall') {
        const n = num(m.long, 0); if (!n && !there) return 'does not see where he looks'
        const b = n ? { x: feet.x + face.away[0] * (n - 1), y: feet.y, z: feet.z + face.away[1] * (n - 1) } : there; Object.assign(p, { kind: 'wall', a: feet, b, high: num(m.high, 3), wide: num(m.wide, 1) })
      } else if (g.do === 'build') { if (!there) return 'does not see where he looks'; Object.assign(p, { kind: 'parts', parts: m.parts, at: there }) } else if (g.do === 'copy' && m.mirror) Object.assign(p, { kind: 'mirror', old: thing() })
      else if (g.do === 'copy') {
        const old = thing(), b = shapes.bounds(old), land = this.looked(q => !(q.x >= b.x[0] - 1 && q.x <= b.x[1] + 1 && q.z >= b.z[0] - 1 && q.z <= b.z[1] + 1))?.free; if (!land) return 'does not see where he looks'
        const outside = shapes.ground(w, b.x[0] - 1, b.z[0] - 1, b.y[0]); Object.assign(p, { kind: 'copy', old, at: land, right: [1, 0], away: [0, 1], base: outside ? Math.max(b.y[0], Math.min(b.y[0] + 3, outside.y)) : b.y[0] })
      } else Object.assign(p, { kind: g.do, old: thing(), part: m.part })
      if (g.do === 'remake' && !(of === 'air' || of && w.block(of))) return 'does not know what that is'          // coal is no block: his old roof would be gone and nothing in its place
      return this.sets(g, p, { laid: new Map(), marked: new Set() })
    } catch (e) { return e.message }
  },
  nextTo (p, most = 4) { for (let r = 1; r <= most; r++) for (let x = -r; x <= r; x++) for (let z = -r; z <= r; z++) for (const y of [0, 1]) { const q = { x: p.x + x, y: p.y + y, z: p.z + z }; if (built(this.w, q)) return q } return null },

  /* The plan is what is built from now on, and what is to be changed later. */
  sets (g, p, more) {
    const drawn = this.draw(p, more.laid); Object.assign(g, more, { p, plan: drawn, rev: (this.draft?.rev || 0) + 1, left: new Set(), hard: new Set(), twice: false, lost: {}, tried: {}, foreign: new Set(), held: 0, off: false, asked: 0, dug: new Set() }); g.miss = new Map(); this.at = ''; this.todo = []
    g.yes = g.agreed > 0 && drawn.cells.size <= 1.5 * g.agreed          // what he changes himself is not asked again, unless it becomes much more than he said yes to
    this.draft = { p, plan: drawn, laid: g.laid, marked: g.marked, rev: g.rev, agreed: g.agreed }; this.w.plot = this.plot(drawn.cells)
  },

  /* What is not for digging meanwhile: the place itself, and the ground under it and two steps round it. Else it gets its stone from under the door. */
  plot (cells) {
    const low = new Map(), all = new Set(cells.keys()); for (const c of cells.values()) { const k = c.x + ',' + c.z; if (!(low.get(k)?.y <= c.y)) low.set(k, c) }
    for (const c of low.values()) for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) for (let y = c.y - 3; y < c.y; y++) all.add(id(c.x + a, y, c.z + b))
    return all
  },

  /* What it built for him is not for digging afterwards either, neither for a way nor for stone. Its pillars and the corners that were only there to show him are. */
  keeps (g) { const w = this.w; for (const [k, c] of g.plan.cells) if (c.of !== 'air' && (g.laid.has(k) && !g.marked.has(k) || this.is(c) && w.placed.has(w.key(c)))) w.given.add(k) },

  /* "Higher", "not there", "a bit to the left": the same thing, only so. What stands already and has no place in it any more goes away again. Gives why it cannot be, or nothing. */
  change (m, g = this.goal) {
    const w = this.w, how = String(m.how), stop = () => { w.cancel(); this.call = null; this.todo = [] }
    if (how === 'on' && g.off) { g.off = false; return }
    if (how === 'not there') { stop(); Object.assign(g, { off: true, fetch: false, since: w.age, asked: 0 }); this.event('stage', { what: 'where' }); return }
    if (how !== 'on' && ['raze', 'remake', 'mirror'].includes(g.p.kind)) return 'nothing to change'
    try {
      const p = { ...g.p, grow: { ...g.p.grow } }, n = Math.max(1, Math.min(16, Math.trunc(Number(m.n)) || 1)), axis = { wider: 'x', narrower: 'x', longer: 'z', shorter: 'z', higher: 'y', lower: 'y' }[how], off = g.off && !!axis
      if (axis) this.resize(p, axis, /^(narrower|shorter|lower)$/.test(how) ? -n : n); else if (how !== 'on') this.shift(p, how, n)
      this.sets(g, p, { laid: g.laid, marked: g.marked }); stop(); g.off = off          // he has not said yet where
    } catch (e) { return e.message }
  },
  resize (p, axis, n) {
    if (p.kind === 'wall' && axis === 'z') { const l = Math.hypot(p.b.x - p.a.x, p.b.z - p.a.z) || 1, to = Math.max(0, l + n) / l; p.b = { ...p.b, x: Math.round(p.a.x + (p.b.x - p.a.x) * to), z: Math.round(p.a.z + (p.b.z - p.a.z) * to) } }
    else if (p.kind === 'wall') { const k = axis === 'y' ? 'high' : 'wide'; p[k] = Math.max(1, p[k] + n) }
    else if (p.kind === 'bridge') { if (axis === 'z') throw new Error('nothing to change'); if (axis === 'y') p.lift = Math.max(0, (p.lift || 0) + n); else p.wide = Math.max(1, p.wide + n) }
    else p.grow[axis] = (p.grow[axis] || 0) + n
  },
  shift (p, how, n) {
    const { away: fwd, right } = this.facing(), him = this.w.him, by = { left: right.map(x => -x * n), right: right.map(x => x * n), further: fwd.map(x => x * n), closer: fwd.map(x => -x * n) }[how]
    if (by) { for (const q of ['at', 'a', 'b', 'from']) if (p[q]) p[q] = { ...p[q], x: p[q].x + by[0], z: p[q].z + by[1] }; return }
    const feet = him.gone ? null : { x: him.x, y: him.y, z: him.z }, to = how === 'here' ? feet : how === 'there' ? this.looked()?.free : null
    if (!to || p.kind === 'bridge' && !feet) throw new Error('does not see where he looks')
    if (p.kind === 'wall') p.b = to; else if (p.kind === 'bridge') Object.assign(p, { a: feet, way: fwd, span: null }); else Object.assign(p, { at: to, from: null })
  },

  /* What comes from TerpPilot about the goal that is running: his answer, which counts only for the plan he was asked about, or what is to be different. */
  hears (m) {
    const g = this.goal
    if (m.id !== this.id || !g || !g.plan) return
    if (typeof m.yes === 'boolean') { if (m.rev === g.rev && g.asked === g.rev) { if (m.yes) { g.yes = true; g.agreed = this.draft.agreed = g.plan.cells.size } else g.no = true } return }
    const why = this.change(m); if (why) this.event('stage', { what: 'cannot', why, off: g.off })
  },

  // ---- building ----------------------------------------------------------------
  raise (s, g) {
    const w = this.w
    if (g.off) { this.moved = w.age; if (w.age - g.since > 180 * TICKS) this.end('failed', { why: 'he named no place' }); return }
    const { main, spare } = this.undone(g)
    if (g.no) return this.lays(s, g, [...g.marked].map(k => k.split(',').map(Number)).filter(p => !(w.flag(...p) & FREE) && !g.left.has(id(...p)) && HELP.test(w.name({ x: p[0], y: p[1], z: p[2] }))).map(([x, y, z]) => ({ do: 'dig', at: { x, y, z }, k: id(x, y, z) }))) || this.lays(s, g, spare) || this.comes(s) || this.end('failed', { why: 'he said no' })
    if (!g.yes) {
      const strange = g.p.kind === 'raze' || [...g.plan.told].some(k => !w.placed.has(w.key(g.plan.cells.get(k))))          // tearing down is always asked, also its own: he may have looked at another one
      const shown = [...g.marked].filter(k => { const c = g.plan.cells.get(k); return c && c.of !== 'air' && this.is(c) }).length          // corners from the last plan can fit this one too
      if (!strange && main.length + shown <= MANY && g.corners?.rev !== g.rev) g.yes = true; else {
        if (this.marks(s, g)) return
        this.moved = w.age
        if (g.asked !== g.rev) { g.asked = g.rev; this.event('stage', { what: 'ask', rev: g.rev, ...this.about(g) }) }
        return
      }
    }
    if (!s.tool && !this.perch && main.some(j => j.do === 'dig' && STONY.test(w.name(j.at))) && this.want(s, 'stone_pickaxe', 1)) return
    if (g.fetch && (g.fetch = this.supply(s, g, main, g.fetch))) return          // once on its way it brings all of that, not one block. Then it lays what it has before it goes for the next thing: he sees it grow
    if (this.lays(s, g, main) || (g.fetch = this.supply(s, g, main)) || this.lays(s, g, spare) || this.comes(s)) return
    if ((g.hard.size || g.miss.size && g.laid.size) && !g.twice) { g.twice = true; for (const k of g.hard) g.left.delete(k); g.hard.clear(); g.miss.clear(); this.skip.clear(); g.tried = {}; return }          // now that the rest stands there may be a way, and what it did not find once may be found from here
    this.at = ''          // this is the end of the whole thing, not of a part of it
    const all = [...g.plan.cells.values()], want = all.filter(c => c.all || c.of !== 'air'), good = want.filter(c => this.is(c)).length, miss = want.length - good
    const why = g.foreign.size ? 'foreign' : g.miss.size ? 'material' : g.stood ? 'stood' : g.gone ? 'gone' : 'reach'
    this.end(good ? 'done' : 'failed', { kind: g.p.kind, n: good, ...(miss && { miss, why: good ? why : why === 'material' ? 'has nothing to build with' : 'no way there', of: [...g.miss.keys()].slice(0, 3) }), ...(g.plan.left && { left: g.plan.left }), ...(g.plan.kept && { kept: g.plan.kept }) })
  },

  /* For the question: how big, how much, of what, and where it is from him. */
  about (g) {
    const all = [...g.plan.cells.values()], some = all.filter(c => c.of !== 'air'), count = some.length ? some : all, n = count.length, b = shapes.bounds(count), size = k => b[k][1] - b[k][0] + 1, him = this.w.him, mid = { x: Math.round((b.x[0] + b.x[1]) / 2), y: b.y[0], z: Math.round((b.z[0] + b.z[1]) / 2) }
    return { kind: g.p.kind, n, w: Math.max(size('x'), size('z')), d: Math.min(size('x'), size('z')), h: size('y'), of: g.p.of || '', ...(him.gone ? {} : { far: Math.round(away(him, mid)), dir: require('./pretend').compass(him, mid) }) }
  },

  is (c) { const f = this.w.flag(c.x, c.y, c.z); return c.of === 'air' ? (f & FREE) > 0 || c.top && (f & DOOR) > 0 || !c.all && (f & OPEN) > 0 && !(f & DOOR) : c.of === 'door' ? (f & DOOR) > 0 : same(this.w.name(c), c.of) },

  /* What there is still to do, in its order: what has no place in the plan any more, then layer by layer from the ground up, or from the top down when something comes away. spare: what was only there to help. */
  undone (g) {
    const w = this.w, me = w.me, main = [], spare = [], job = (c, what, layer) => ({ do: what, at: { x: c.x, y: c.y, z: c.z }, of: c.of, layer, far: Math.hypot(c.x - me.x, c.z - me.z) + Math.abs(c.y - me.y) / 4, k: id(c.x, c.y, c.z) })
    for (const [k, was] of g.laid) if (!g.plan.cells.has(k)) { const [x, y, z] = k.split(',').map(Number), c = { x, y, z, of: 'air' }; if (w.flag(x, y, z) & FREE || !w.placed.has(w.key(c)) || !same(w.name(c), was)) g.laid.delete(k); else if (!g.left.has(k)) main.push(job(c, 'dig', -1000 - y)) }
    for (const [k, c] of g.plan.cells) {
      if (g.left.has(k)) continue
      if (this.is(c)) { if (c.of !== 'air' && w.placed.has(w.key(c))) g.laid.set(k, w.name(c)); continue }
      if (c.of === 'air' && this.spare.has(k)) continue          // it stands on that: it goes when it has served
      const f = w.flag(c.x, c.y, c.z)
      if (f & FREE && g.laid.delete(k) && !g.dug.delete(k) && (g.lost[k] = (g.lost[k] || 0) + 1) > 1) { g.left.add(k); g.gone = true; continue }          // he took it away, and once more
      const layer = (g.plan.down ? -c.y : c.y) * 2
      if (f & FREE) main.push(job(c, 'place', layer))
      else if (g.plan.told.has(k) && w.name(c) === c.name && !KEEPS.test(c.name) || w.placed.has(w.key(c)) || natural(w, c)) main.push(job(c, 'dig', layer + (c.of !== 'air')))
      else { g.left.add(k); g.foreign.add(k) }
    }
    for (const k of this.spare) { const [x, y, z] = k.split(',').map(Number), c = { x, y, z, of: 'air' }; if (w.flag(x, y, z) & FREE || !w.placed.has(w.key(c)) || !HELP.test(w.name(c)) || g.laid.has(k)) this.spare.delete(k); else if (!g.left.has(k)) spare.push(job(c, 'dig', -y)) }
    const order = (a, b) => a.layer - b.layer || a.far - b.far
    return { main: main.sort(order), spare: spare.sort(order) }
  },

  /* A block on every corner, of whatever it has, so that he sees where it will be and how big. */
  marks (s, g) {
    const w = this.w
    if (!['wall', 'parts', 'copy'].includes(g.p.kind) || g.shown === g.rev) return false
    if (!g.corners || g.corners.rev !== g.rev) {
      const low = new Map(); for (const c of g.plan.cells.values()) { const k = c.x + ',' + c.z; if (c.of !== 'air' && !(low.get(k)?.y <= c.y)) low.set(k, c) }
      const foot = [...low.values()], b = shapes.bounds(foot), pick = new Set(); for (const x of b.x) for (const z of b.z) pick.add(foot.reduce((a, c) => Math.hypot(c.x - x, c.z - z) < Math.hypot(a.x - x, a.z - z) ? c : a))
      g.corners = { rev: g.rev, all: [...pick] }
    }
    const old = this.undone(g).main.filter(j => j.layer < -900), jobs = [...old, ...g.corners.all.filter(c => w.flag(c.x, c.y, c.z) & FREE && !g.left.has(id(c.x, c.y, c.z))).map(c => ({ do: 'place', at: { x: c.x, y: c.y, z: c.z }, any: true, of: '', layer: 0, far: away(s.me, c), k: id(c.x, c.y, c.z) }))]
    if (jobs.some(j => j.any) && !PILLAR.some(x => w.stock(x) > 0) && this.want(s, 'dirt', 4)) return true
    if (this.lays(s, g, jobs)) return true
    g.shown = g.rev; return false
  },

  /* Starts the next one of these, or the way to it. False when none of them can be done as things are. */
  lays (s, g, jobs) {
    const w = this.w, me = s.me
    if (this.perch && (me.x !== this.perch.x || me.z !== this.perch.z)) this.perch = null
    const item = j => j.any ? PILLAR.find(x => w.stock(x) > 0) : j.of !== 'air' && w.stock(j.of) > 0 && j.of
    const drops = j => LOOSE.test(j.of) && w.open(j.at.x, j.at.y - 1, j.at.z)
    const owes = j => j.of && j.of !== 'air' && g.plan.told.has(j.k) && (!w.stock(j.of) || drops(j) || g.sour)          // his old wall stays until it has what the new one is made of, where that would fall, and when one before it could not be put back
    const can = j => j.do === 'dig' ? !w.holds(j.at) && !owes(j) : item(j) && w.fits(j.at, item(j)) && !drops(j)
    const able = jobs.filter(can), free = able.filter(j => j.do === 'dig' || !w.taken(j.at)), next = free.find(j => j.k === g.next) || free[0]          // one after the other: which is nearest changes with every step
    if (!able.length) return false
    this.part('building')
    if (g.miss.delete('building')) { g.left.add(g.next); g.hard.add(g.next); g.next = ''; return true }          // whatever it tried, it did not get to that one
    if (!next) {                                  // somebody stands in every place that is left: he will go, when he knows
      this.moved = w.age; if (++g.held === 10) this.event('stage', { what: 'aside' })
      if (g.held > 600) for (const j of able) { g.left.add(j.k); g.stood = true }
      return true
    }
    g.held = 0; g.next = next.k
    const mine = j => j.at.x === me.x && j.at.z === me.z && (j.do === 'dig' || j.at.y >= me.y && j.at.y <= me.y + 1), here = free.find(j => !mine(j) && middle(me, j.at) <= REACH && (j.of !== 'door' || j.do === 'dig' || this.front(j.at).some(p => p.x === me.x && p.y === me.y && p.z === me.z)))
    if (!here) return this.goes(s, g, next, free)
    if ((g.tried[here.k] = (g.tried[here.k] || 0) + 1) > 6) { g.left.add(here.k); if (here.do === 'place' && g.plan.told.has(here.k)) g.sour = true; return true }
    this.aim = { ...here.at, key: this.key(here.at) }; this.tries = this.fails = 0
    if (here.do === 'dig') { g.dug.add(here.k); this.start({ do: 'dig', at: here.at, house: true, told: g.plan.told.has(here.k) || natural(w, here.at) }) } else { if (here.any) { g.laid.set(here.k, item(here)); g.marked.add(here.k) } this.start({ do: 'place', at: here.at, what: item(here) }) }
    return true
  },

  /* A door hangs the way one looks: from straight in front of it, on either side, also from a step below or above. */
  front (at) { const w = this.w, shut = ([a, b]) => !w.open(at.x + a, at.y, at.z + b), [a, b] = shut(SIDES[0]) && shut(SIDES[1]) ? SIDES[2] : SIDES[0]; return [1, -1].map(k => ({ x: at.x + a * k, y: at.y, z: at.z + b * k })).flatMap(p => [p, { ...p, y: p.y - 1 }, { ...p, y: p.y + 1 }]) },

  /* To where it can reach that one: from outside if it can be, and without digging. Up on a pillar if not. */
  goes (s, g, j, all) {
    const w = this.w, me = s.me, fronts = j.of === 'door' && j.do === 'place' && this.front(j.at)
    if (this.perch) {
      const y = [1, 2, 3, 4, 5, 6, 7, 8].map(k => me.y + k).find(y => middle({ ...me, y }, j.at) <= REACH), what = PILLAR.find(x => w.stock(x) > 0)
      if (y && what && !this.perch.down && w.open(me.x, me.y + 2, me.z)) return this.climb(me, what)
      if (this.perch.k === j.k) this.off(g, j)
      this.perch.down = true; if (this.comes(s)) return true
    }
    const at = (x, y, z) => g.plan.cells.get(id(x, y, z)), inTheWay = c => c && c.of !== 'air' && !this.is(c)
    const ok = (x, y, z) => fronts ? fronts.some(p => p.x === x && p.y === y && p.z === z) : middle({ x, y, z }, j.at) <= REACH - .1 && !(x === j.at.x && z === j.at.z) && !inTheWay(at(x, y, z)) && !inTheWay(at(x, y + 1, z)), out = (x, y, z) => ok(x, y, z) && !at(x, y, z) && !at(x, y - 1, z)
    const near = way => way?.length && (!way.part || away(me, j.at) > 12) ? way : null, to = { near: j.at, within: 0 }
    let way = near(w.route({ ...to, ok: out, clean: true }, this.shun)) || near(w.route({ ...to, ok, clean: true }, this.shun))
    if (!way && !fronts) { const up = this.pillar(g, j, all); if (up === true) return true; way = up }
    way ||= near(w.route({ ...to, ok }, this.shun))
    if (!way) { this.off(g, j); this.moved = w.age; return true }
    this.aim = { ...j.at, key: this.key(j.at) }; this.todo = way; return true
  },

  /* That one did not work out from here. After a few times it stays as it is. */
  off (g, j) { g.next = ''; if ((g.tried[j.k] = (g.tried[j.k] || 0) + 2) > 6) { g.left.add(j.k); g.hard.add(j.k) } return false },

  /* A place beside it from which it can be reached when it stands high enough, and as many of the others as can be. Gives the way there, true when it climbs, or nothing. */
  pillar (g, j, all) {
    const w = this.w, me = w.me, spots = []
    for (let a = -3; a <= 3; a++) for (let b = -3; b <= 3; b++) {
      const x = j.at.x + a, z = j.at.z + b; if (!a && !b) continue
      let top = j.at.y + 1; while (top > j.at.y - 4 && middle({ x, y: top - 1, z }, j.at) <= REACH - .3) top--
      if (middle({ x, y: top, z }, j.at) > REACH - .2) continue
      let y = top; if (!w.open(x, y, z) || !w.open(x, y + 1, z)) continue
      while (y > top - 24 && w.open(x, y - 1, z)) y--
      if (y === top || w.wet(x, y, z) || !w.floor(x, y - 1, z)) continue
      let clash = 0; for (let k = y; k <= top + 1; k++) { const c = g.plan.cells.get(id(x, k, z)); if (c && c.of !== 'air') clash++ }
      const more = all.filter(o => o.at.y > y + 4 && middle({ x, y: top, z }, o.at) <= REACH && !(o.at.x === x && o.at.z === z)).length
      if (!clash) spots.push({ x, y, z, top, cost: 3 * (top - y) - 2 * more + Math.hypot(a, b) + Math.hypot(x - me.x, z - me.z) / 3 + (g.plan.cells.has(id(x, y, z)) ? 3 : 0) })
    }
    spots.sort((a, b) => a.cost - b.cost)
    for (const [p, clean] of [...spots.slice(0, 3).map(p => [p, true]), ...spots.slice(0, 1).map(p => [p, false])]) {          // digging only if there is no other way, out of its own mine for one
      const n = p.top - p.y, have = PILLAR.filter(x => w.stock(x) > 0)
      if (have.reduce((k, x) => k + w.stock(x), 0) < n) { if (g.miss.has('dirt') || !this.want(w.look(), 'dirt', w.stock('dirt') + n + 2)) return null; return true }
      if (p.x === me.x && p.y === me.y && p.z === me.z) { this.perch = { x: p.x, z: p.z, k: j.k }; return this.climb(me, have[0]) }
      const way = w.route({ near: p, within: .1, clean }, this.shun); if (way?.length && (!way.part || !clean)) return way
    }
    return null
  },
  climb (me, what) { this.spare.add(id(me.x, me.y, me.z)); this.start({ do: 'rise', what }); return true },

  /* Down from its pillar again, block by block, and it takes them along. True while it is on the way. */
  comes (s) {
    const w = this.w, me = s.me, p = this.perch, under = { x: me.x, y: me.y - 1, z: me.z }
    if (!p) return false
    if (p.x !== me.x || p.z !== me.z || !this.spare.has(id(under.x, under.y, under.z)) || !w.placed.has(w.key(under))) { this.perch = null; return false }
    this.start({ do: 'dig', at: under, house: true, down: true }); return true
  },

  // ---- what it needs ---------------------------------------------------------------
  /* Fetches what is missing in its bag for the rest, and gives the name of it. Empty when there is nothing it could fetch. only: nothing but that. */
  supply (s, g, jobs, only) {
    const w = this.w, need = {}
    for (const j of jobs) if (j.of && j.of !== 'air') need[j.of] = (need[j.of] || 0) + 1
    for (const [of, all] of Object.entries(need).sort((a, b) => b[1] - a[1])) {
      const n = Math.min(all, 192), have = w.stock(of)
      if (have >= n || only && of !== only) continue
      if (g.miss.has(of)) { if (of !== 'planks' || !w.stock('log')) continue; this.start({ do: 'craft', what: of }); return of }          // what logs it has still become planks
      if (this.comes(s)) return of
      if (!g.wanted?.has(of)) { (g.wanted ??= new Set()).add(of); this.event('stage', { what: 'fetch', of, n: all - have }) }
      const kind = of.match(/^(.+)_(planks|log)$/)?.[1]
      if (!kind) {
        const dye = of.match(/^(.+)_wool$/)?.[1]; if (!plan_.known(of) || dye && !SHEEP.test(dye)) { g.miss.set(of, 'does not know how'); continue }
        if (dye) {          // counted as wool of any kind in the bag, but only sheep of that colour have it
          w.only = dye; const on = this.want(s, 'wool', plan_.count(s.bag, 'wool') + n - have); w.only = ''
          if (on) return of
          g.miss.delete('wool'); g.miss.set(of, 'there is none near'); continue
        }
        if (this.want(s, of, plan_.count(s.bag, of) + n - have)) return of
        continue
      }
      const logs = w.stock(kind + '_log'), left = of.endsWith('_log') ? n - have : Math.ceil((n - have) / 4) - logs
      if (left > 0 && !g.miss.has(kind)) {
        w.only = kind; const on = this.want(s, 'log', plan_.count(s.bag, 'log') + left); w.only = ''
        if (on) return of
        g.miss.delete('log'); g.miss.set(kind, 'there is none near')
      }
      if (of.endsWith('_planks') && logs) { this.start({ do: 'craft', what: of }); return of }
      g.miss.set(of, 'there is none near')
    }
    return ''
  }
}
