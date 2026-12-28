'use strict'
/* The teammate's body: takes goals as JSON lines, does them by itself, and says what came of them. mate/link.py is at the other end.

   in    {"t":"goal","id":7,"do":"get","what":"iron","n":10}   {"t":"halt","id":8}   {"t":"leave"}   {"t":"tell","id":7,"yes":true,"rev":1} or {"t":"tell","id":7,"how":"higher","n":1}: about the goal that is running
   out   {"t":"hello","world","can":[]}   {"t":"state", ...} once a second   {"t":"event","id":7,"is":"progress|done|failed|danger|died|halted", ...}

   It ends when its input closes, so it never stays behind in a world when TerpPilot is gone.
     node main.js --seed 3 --speed 1        speed: how many times faster than a real clock the made-up world runs
     node main.js --port 25571 --version 26.1.2 --parts FOLDER/node_modules        a real world on this PC. FOLDER is where mineflayer is */
const { reflex, ANGRY, away } = require('./reflex')
const plan = require('./plan')
const { World, TICKS } = require('./pretend')
const evening = require('./evening'), building = require('./build')

const CAN = ['get', 'craft', 'give', 'go', 'come', 'follow', 'stay', 'shelter', 'eat', 'light', 'find', 'leave'], EVENING = ['smelt', 'store', 'take', 'house', 'sleep', 'guard', 'night'], BUILDS = ['build', 'copy', 'raze', 'remake', 'change'], can = w => [...CAN, ...BUILDS, ...(w.evening ? EVENING : [])]
const LIMIT = { step: 3, dig: 5, place: 2, craft: 2, eat: 4, hit: 2, give: 2, drop: 2, still: 2 }        // seconds after which a call will not come back any more. A dig gets the time it needs on top
const WITH_HIM = ['come', 'follow', 'give', 'guard', 'house', 'night'], TO_HIM = ['come', 'follow', 'give']
const EACH = 4            // it decides this often: every so many ticks, five times a second
const same = (a, b) => !!a && !!b && JSON.stringify(a) === JSON.stringify(b)
const bare = ({ rule, name, why, ...act }) => act

class Body {
  constructor (world, tell = () => {}) {
    this.w = world; this.tell = tell; this.id = 0; this.halted = false; this.saw = {}; this.near = new Map(); this.lately = []; this.looks = []; this.spare = new Set(); this.perch = this.draft = null; this.nobed = -1e9; this.trail = []; this.drop(null)
  }

  drop (goal) {
    if (this.goal?.plan) this.keeps(this.goal)
    this.goal = goal; this.w.plot = null; this.todo = []; this.aim = null; this.call = null; this.since = 0; this.skip = new Set(); this.shun = []; this.by = 0
    this.fails = 0; this.tries = 0; this.driven = 0; this.round = 0; this.met = {}; this.moved = this.w.age; this.told = 0; this.began = this.w.age; this.deaths = this.w.deaths; this.resting = false; this.legs = 0; this.routed = 0; this.extra = 0; this.at = ''; this.packed = 0; this.lost = 0; this.back = false; this.backs = 0; this.napping = false
  }

  event (is, more = {}) { this.lately = [...this.lately.slice(-4), is + (more.why ? ': ' + more.why : '')]; this.tell({ t: 'event', id: this.id, is, ...more }) }

  /* A new goal ends the one before. Numbers are cut to what makes sense here as well, whoever sent them. */
  take (m) {
    this.id = m.id; this.halted = false; this.w.cancel()
    const what = plan.named(m.what), goal = { do: String(m.do), what, said: String(m.what || what).slice(0, 30), n: plan.single(what) ? 1 : plan.clamp(m.n ?? (m.do === 'smelt' || m.do === 'store' ? 64 : 1)) }
    this.drop(goal)
    if (!can(this.w).includes(goal.do)) return this.end('failed', { why: `cannot ${goal.do.slice(0, 20)} yet` })
    if ((goal.do === 'get' || goal.do === 'craft') && !plan.known(what)) return this.end('failed', { why: 'does not know what that is' })
    if (goal.do === 'smelt') {
      const makes = Object.keys(plan.BAKED).find(x => x === what || plan.BAKED[x] === what), raw = plan.BAKED[makes]
      if (!raw) return this.end('failed', { why: 'cannot be baked' })
      if (!plan.count(this.w.bag, raw) && this.w.oven?.what !== makes) return this.end('failed', { why: 'has none of it' })
      goal.had = plan.count(this.w.bag, makes); goal.what = makes; goal.to_ = goal.had + Math.max(this.w.oven?.what === makes ? this.w.oven.n : 0, Math.min(goal.n, plan.count(this.w.bag, raw)))
    }
    if (goal.do === 'store' || goal.do === 'take') { goal.chest = m.chest === 'his' ? 'his' : 'own' }
    if (goal.do === 'house' || goal.do === 'night') { goal.miss = new Map(); goal.gave = {} }
    if (goal.do === 'go') { goal.to = ['x', 'y', 'z'].map(k => Number(m[k])); if (!goal.to.every(Number.isFinite)) return this.end('failed', { why: 'does not know where that is' }) }
    if (BUILDS.includes(goal.do)) { const why = this.plans(goal, m); if (why) return this.end('failed', { why }) }
  }

  halt (id) { this.w.cancel(); this.drop(null); this.halted = true; this.id = id ?? this.id; this.event('halted') }

  end (is, more = {}) {
    const g = this.goal || {}
    if (is === 'failed' && (!this.goal || this.napping && g.do !== 'sleep')) {          // it was only on its way to bed: what it does for him goes on
      this.nobed = this.w.age; this.napping = false; this.w.cancel(); this.call = null; this.todo = []; this.fails = this.tries = 0; return
    }
    if (is === 'failed' && g.miss && this.at) {          // one part of a big goal: written down, and on without it
      g.miss.set(this.at, more.why || ''); this.at = ''; this.w.cancel(); this.call = null; this.todo = []; this.skip.clear(); this.fails = this.tries = this.round = this.legs = 0; return
    }
    this.w.cancel()
    this.event(is, { do: g.do, what: g.said, n: g.n, have: this.have(), met: { ...this.met }, ...more })
    this.drop(null)
  }

  have () { return this.goal ? plan.count(this.w.bag, this.goal.what) : 0 }

  /* One tick of the world. It looks five times a second, and at once when the last thing is done: whoever stops to think after each step is caught. */
  live () { this.w.tick(); if (this.w.age % EACH === 0 || this.call?.done) this.tick() }

  tick () {
    const w = this.w, s = w.look(), c = this.call, step = this.trail.length ? away(s.me, this.trail.at(-1)) : 99; this.watches()
    if (step >= 4) { if (step > 40) this.trail = []; this.trail.push({ x: s.me.x, y: s.me.y, z: s.me.z }); if (this.trail.length > 600) this.trail.shift() }          // where it has been. More than forty at once: it died, and starts elsewhere
    if (w.deaths > this.deaths) { this.deaths = w.deaths; this.goal ? this.end('died', { why: w.how }) : this.event('died', { why: w.how }); return }
    const next = c && !c.done && !this.by ? c.act : this.todo[0]
    s.next = next && { ...next, holds: next.do === 'dig' && w.holds(next.at), leaf: next.do === 'dig' && (!!next.down || !!w.leafy?.(next.at)), inside: this.inside(), him: WITH_HIM.includes(this.goal?.do) }
    s.out = WITH_HIM.includes(this.goal?.do) && !this.goal.miss?.has('house'); s.guard = this.goal?.do === 'guard'; s.halt = this.halted; s.resting = this.resting; s.idle = this.goal && this.goal.do !== 'follow' && this.goal.do !== 'stay' && this.goal.do !== 'guard' ? (w.age - this.moved - (c && !c.done && c.act.do === 'dig' ? c.takes : 0)) / TICKS : 0          // stone by hand takes ten seconds: that is no standing about
    s.makes = Object.keys(w.left).filter(t => plan.makeable(w.bag, { table: s.table && s.table.far < 4 }, t))
    if (!s.me.wet) this.dry = { x: s.me.x, y: s.me.y, z: s.me.z }
    else if (s.me.air <= 8 && this.dry) s.back = w.route({ near: this.dry, within: .5 })?.[0]          // rock over it: back to where there was air
    const act = reflex(s)
    this.watch(s, act)
    if (act?.do === 'again') { this.moved = w.age; return this.again(act.why, act.rule === 11) }
    if (act) {
      this.moved = w.age; this.resting = act.rule === 5 || act.rule === 10 || this.resting && s.me.hp < 14
      if (c && !c.done && !this.late(c) && (same(c.act, bare(act)) || this.by === act.rule && c.act.do === 'step')) return        // a step that has begun is taken: whoever changes his mind in the middle of each one stays where he is
      if (!this.by) {                                       // it stands somewhere else afterwards, so the way is looked for again. Driven off three times: something else first
        this.todo = []
        if (this.aim && [4, 5, 6].includes(act.rule) && ++this.driven % 3 === 0) this.skip.add(this.aim.key)
      }
      return this.start(bare(act), act.rule)
    }
    this.resting = false
    if (c && !c.done) { if (!this.late(c)) return; this.trace?.(c.act, 99, { done: true, why: 'it hung ' + (w.standing?.() || '') }); w.cancel(); this.call = null; if (c.act.do === 'step') this.hung = w.age; return this.by ? null : this.fail('it hung') }          // it catches on a corner in a long run: one step at a time for a while
    if (c && !this.by) {
      this.call = null
      if (!c.ok) return this.again(c.why)
      this.moved = w.age; if (c.got !== undefined && this.goal) this.goal.got = c.got
      if (['dig', 'hunt'].includes(c.act.do) || c.act.do === 'step' && WITH_HIM.includes(this.goal?.do) && !(this.stuck && away(this.w.me, this.stuck) < 9)) this.fails = 0
    }
    this.by = 0
    if (!this.halted && (this.goal || this.naps(s))) this.work(s)
  }

  start (act, by = 0) {
    if (act.do === 'place' && this.w.leaning?.(act.at)) act = { do: 'step', mid: true, to: { x: this.w.me.x, y: this.w.me.y, z: this.w.me.z } }          // half of it stands in there: to the middle of its own place first
    if ((by || /^(crafting_table|furnace)$/.test(act.what)) && act.do === 'place' && act.what !== 'torch' && this.goal?.plan) this.spare.add(`${act.at.x},${act.at.y},${act.at.z}`)          // its cover for the night and its table are no part of the building
    this.by = by; this.extra = 0; this.since = this.w.age; this.call = this.w.begin([4, 5, 6].includes(by) && act.do === 'step' ? { ...act, fast: true } : act); this.trace?.(act, by, this.call)
  }

  late (c) { return this.w.age - this.since > this.extra + TICKS * (this.w.limit?.[c.act.do] || LIMIT[c.act.do] || 2) + (c.act.do === 'dig' ? 1.5 * c.takes : 0) }

  inside () { const a = this.aim; return !!a && !this.w.sky(a.x, a.y + 1, a.z) }

  /* This way does not work: another one, and after three that came to nothing it says so. */
  again (why, count = false) {
    this.w.cancel(); this.call = null; this.todo = []
    if (count) return this.fail(why)
    if (this.aim && ++this.tries % 6 === 0) this.skip.add(this.aim.key)
    if (this.tries > 60) this.end('failed', { why: why || 'no way there' })
  }

  fail (why) {
    this.todo = []; this.tries++
    if (this.aim) this.skip.add(this.aim.key)
    this.stuck = { x: this.w.me.x, y: this.w.me.y, z: this.w.me.z }          // a few steps back and forth are no progress
    if (++this.fails >= 3) this.end('failed', { why })
  }

  /* What he may want to hear about, once for each time it begins. */
  watch (s, act) {
    const now = act && [1, 2, 4, 5].includes(act.rule) ? act.name : ''
    for (const m of s.mobs) if (ANGRY.has(m.name) && m.sees && m.far < 12 && !(this.w.age - this.saw[m.name] < 30 * TICKS)) this.met[m.name] = (this.met[m.name] || 0) + 1
    for (const m of s.mobs) if (ANGRY.has(m.name) && m.sees && m.far < 12) this.saw[m.name] = this.w.age
    if (now && !(this.w.age - this.saw['!' + now] < 30 * TICKS)) this.event('danger', { what: now })
    if (now) this.saw['!' + now] = this.w.age
    if (act?.rule === 10 && this.goal?.plan && !this.goal.dark) { this.goal.dark = true; this.event('danger', { what: 'dark' }) }          // he waits for his house: say why nothing happens now
    for (const m of s.mobs) if (ANGRY.has(m.name) && (m.sees || m.far < 6)) this.near.set(m.id, { x: m.x, y: m.y, z: m.z, r: m.name === 'creeper' ? 6 : 7, at: this.w.age })
    this.shun = [...this.near.values()].filter(m => this.w.age - m.at < 60 * TICKS)       // ways keep away from where one was a minute ago
  }

  // ---- the goal -----------------------------------------------------------
  work (s) {
    if (this.naps(s) || this.w.sleeping && s.night) return this.nap(s)
    if (this.napping) { this.napping = false; this.todo = [] }
    if (this.perch && !this.goal?.plan && this.comes(s)) return
    const g = this.goal, him = this.w.him, close = away(s.me, him), to = TO_HIM.includes(g.do) && !him.gone
    if (to && this.todo.length && this.w.age - this.routed > TICKS && away(him, this.aim) > Math.max(3, close / 3)) this.todo = []          // he went on: to where he is now
    if (this.todo.length) {
      const calm = this.w.age - this.hung < 10 * TICKS, n = !calm && this.w.run?.(this.todo, this.shun) || 0, act = this.todo.splice(0, 1 + n).at(-1)          // several steps over open ground are one
      this.start(to && close > 6 && !calm && act.do === 'step' ? { ...act, fast: true } : act); this.extra = 8 * n; return
    }
    if (!him.gone) this.last = { x: him.x, y: him.y, z: him.z }
    else if (TO_HIM.includes(g.do) || g.do === 'guard') return this.last && away(s.me, this.last) > 6 ? this.walk({ near: this.last, within: 5 }, this.last) : this.end('failed', { why: 'he is not near' })          // too far to see him: to where he was last
    if (g.do === 'get' || g.do === 'craft') return this.toward(s, g)
    if (g.plan) return this.raise(s, g)
    if (g.do === 'smelt') return this.toward(s, { do: 'get', what: g.what, n: g.to_ })
    if (g.do === 'store' || g.do === 'take') return this.chest(s, g)
    if (g.do === 'guard') return this.guard(s, him)
    if (g.do === 'night') return this.night(s, g)
    if (g.do === 'house') return this.build(s, him.gone ? s.me : him) || !this.goal || this.indoors() ? undefined : g.miss.has('house') ? this.end('failed', { why: g.miss.get('house') }) : this.end('done', { safe: !this.w.missing().length, ...this.where_(him) })
    if (g.do === 'sleep') return this.slept > this.began ? this.end('done') : s.night ? this.nap(s) : this.end('failed', { why: 'it is not night' })
    if (g.do === 'come') return close <= 3 ? this.end('done') : this.walk({ near: him, within: 2.9 }, him)
    if (g.do === 'follow') return close <= 4 ? null : this.walk({ near: him, within: 3 }, him)
    if (g.do === 'go') { const [x, y, z] = g.to; return Math.hypot(s.me.x - x, s.me.y - y, s.me.z - z) <= 1.5 ? this.end('done') : this.walk({ near: { x, y, z }, within: 1.5 }, { x, y, z }) }
    if (g.do === 'give') { const r = this.give(s, g); return r && this.end(r.n ? 'done' : 'failed', r) }
    if (g.do === 'eat') { const food = ['bread', 'apple', 'food'].find(x => s.bag[x]); return g.ate ? this.end('done') : food ? (g.ate = true, this.start({ do: 'eat', what: food })) : this.end('failed', { why: 'has nothing to eat' }) }
    if (g.do === 'light') return g.lit ? this.end('done') : s.bag.torch ? (g.lit = true, this.start({ do: 'place', what: 'torch', at: { x: s.me.x, y: s.me.y, z: s.me.z } })) : this.end('failed', { why: 'has no torch' })
    if (g.do === 'shelter') {
      const what = ['cobblestone', 'dirt', 'planks'].find(x => s.bag[x])
      return !s.open.length ? this.end('done') : what ? this.start({ do: 'place', what, at: s.open[0] }) : this.end('failed', { why: 'has nothing to build with' })
    }
    if (g.do === 'find') {
      const hit = this.w.find(plan.FROM[g.what]?.block || g.what)
      return hit ? this.end('done', { far: Math.round(away(s.me, hit)), at: [hit.x, hit.y, hit.z] }) : this.end('failed', { why: 'there is none near' })
    }
    if (g.do === 'leave') this.end('done')
  }

  /* The next step towards so many of something. The plan is asked again after every single one, so what is lost or given on the way counts as well. */
  toward (s, g) {
    const w = this.w, have = plan.count(w.bag, g.what), this_ = this
    if (g === this.goal && g.do === 'get' && g.n > 3 && have >= g.n / 2 && have < g.n && !this.told) { this.told = have; this.event('progress', { do: g.do, what: g.said, n: g.n, have }) }
    const lost = w.loot?.()                    // in the real game things fall on the ground first
    const there = lost && w.route({ near: lost, within: 1 }, this.shun)
    if (there?.length && !there.part) { this.aim = { ...lost, key: this.key(lost) }; this.todo = there; return }          // out of reach, up in a tree: it stays there
    const p = plan.next({ ...w.bag, left: w.left }, { table: s.table && s.table.far < 24 && !(w.age < this.apart), furnace: s.furnace?.far < 24 && !this.skip.has(this.key(s.furnace)), oven: w.oven, get coal () { const c = w.find('coal_ore', this_.skip); return !!c && away(c, s.me) < 24 } }, g.what, g.n)
    if (!p) { if (g.sub || this.pack(s)) return; const g_ = this.goal; return this.end('done', g_.do === 'smelt' ? { n: have - g_.had } : {}) }
    if (p.do === 'cannot') return this.end('failed', { why: 'does not know how' })
    if (p.do === 'craft') {
      if (plan.RECIPES[p.what].table && s.table.far > 4) {
        const way = w.route({ near: s.table, within: 2.9 }, this.shun)
        if (!way) { this.apart = w.age + 120 * TICKS; return }             // no way back to the table: it makes another one
        this.aim = { ...s.table, key: this.key(s.table) }; this.todo = way; return
      }
      return this.start(p)
    }
    if (p.do === 'hunt') return this.hunt(p.what)
    if (p.do === 'bake' || p.do === 'fetch') return this.bakery(s, p)
    if (p.do === 'place') {
      const spot = s.open.find(o => o.y === s.me.y && (!w.fits || w.fits(o, p.what)))
      if (spot) return this.start({ ...p, at: spot })
      const side = [[1, 0], [-1, 0], [0, 1], [0, -1]].map(([a, b]) => ({ x: s.me.x + a, y: s.me.y, z: s.me.z + b })).find(b => !w.holds(b) && (!w.fits || w.may(b.x, b.y, b.z)))
      return side ? this.start({ do: 'dig', at: side }) : this.aside() || this.fail('no room for a table')
    }
    let hit = w.find(p.what, this.skip)
    if (!hit && this.skip.size && ++this.round < 4) { this.skip.clear(); hit = w.find(p.what) }          // all of them went wrong once: by now it may be quiet there
    if (!hit && this.roam(p.what)) return                       // none as far as it can see
    if (!hit) return this.end('failed', { why: `no ${p.what.replace('_ore', '').replace('_', ' ')} near` })
    this.legs = Math.max(0, this.legs - .01)
    if (this.walk({ touch: hit }, hit)) this.todo.push({ do: 'dig', at: hit })
  }

  /* Back the way it came, a few steps of it: over a river valley the way finder sees no end, but it did get here. Nothing when that brings it no nearer. */
  retrace (aim, run) {
    const T = this.trail, m = this.w.me, near = p => T.reduce((k, t, i) => away(t, p) < away(T[k], p) ? i : k, 0), j = T.length ? near(aim) : 0
    if (!this.back && ++this.backs > 3) return null          // not round and round
    this.back = T.length > 2 && away(m, aim) > 16 && away(T[j], aim) < away(m, aim) - 8
    if (!this.back) return null
    let i = -1; T.forEach((t, k) => { if (away(t, m) < 5 && (i < 0 || Math.abs(k - j) < Math.abs(i - j))) i = k })
    const way = i >= 0 && i !== j && [3, 2, 1, 5].map(n => T[i + Math.sign(j - i) * Math.min(n, Math.abs(j - i))]).reduce((w, t) => w || this.w.route({ near: t, within: 1.5 }, this.shun, run), null)
    this.back = !!way?.length; return this.back ? way : null
  }

  walk (to, aim) {
    this.aim = { x: aim.x, y: aim.y, z: aim.z, key: this.key(aim) }; this.routed = this.w.age
    const run = WITH_HIM.includes(this.goal?.do) && !to.touch && away(this.w.me, aim) > 6, way = !to.touch && this.back && this.retrace(aim, run) || this.w.route(to, this.shun, run) || !to.touch && this.shun.length && this.w.route(to, [], run) || !to.touch && this.retrace(aim, run)          // around the monster is too far: then past it
    if (!way) this.trace?.({ way: to }, 98, { done: true, why: 'no way ' + (this.w.standing?.() || '') })
    if (!way && to.touch) for (let k = 0; k < 27; k++) this.skip.add(this.key({ x: aim.x + k % 3 - 1, y: aim.y + (k / 3 | 0) % 3 - 1, z: aim.z + (k / 9 | 0) - 1 }))          // what touches it cannot be reached either
    if (!way) { this.skip.add(this.aim.key); if (!to.touch || ++this.tries > 60) this.end('failed', { why: 'no way there' }); return false }
    this.todo = way
    return !way.part              // only the first part of it: what comes at the end of the way has to wait
  }

  key (p) { return this.w.key(p) }

  /* The line for TerpPilot, once a second. */
  state () {
    const g = this.goal, c = this.call
    return { t: 'state', id: this.id, ...this.w.report(), can: can(this.w), halted: this.halted, lately: this.lately, job: g && { do: g.do, what: g.said, n: g.n, have: this.have(), now: c && !c.done ? `${c.act.do} ${c.act.what || this.aim && this.goal.what || ''}`.trim() : '', took: Math.round((this.w.age - this.began) / TICKS), fails: this.fails } }
  }
}

Object.assign(Body.prototype, evening, building)

/* The made-up world as fast as the PC can, until the goal has ended or so many minutes in there are over. */
function run (body, minutes = 60) {
  for (let t = 0; t < minutes * 60 * TICKS && body.goal; t++) body.live()
}

async function main () {
  const word = (name, or) => { const i = process.argv.indexOf('--' + name); return i > 0 ? process.argv[i + 1] : or }, arg = (name, or) => Number(word(name, or))
  const say = m => process.stdout.write(JSON.stringify(m) + '\n'), speed = Math.max(1, arg('speed', 1))
  const leave = () => process.exit(0), lines = require('readline').createInterface({ input: process.stdin }), early = [], real = !!word('port')
  process.stdout.on('error', leave); lines.on('close', leave); lines.on('line', x => early.push(x))        // a goal may come before the world is there
  const soon = setInterval(() => say({ t: 'joining' }), 2000)          // it is alive, only not there yet
  let world
  try { world = real ? await require('./home').Home.join({ port: arg('port'), name: word('name', 'TerpPilot'), version: word('version'), parts: word('parts') }) : new World({ seed: arg('seed', 1) }) } catch (e) {
    const id = early.map(x => { try { return JSON.parse(x).id } catch { return 0 } }).pop() || 0
    say({ t: 'event', id, is: 'failed', why: 'no world there', more: e.message }); return setTimeout(leave, 100)
  }
  clearInterval(soon)
  const body = new Body(world, m => { say(body.state()); say(m) })          // before each event the bag as it is right then, so TerpPilot can count for itself
  say({ t: 'hello', world: real ? 'yours' : 'pretend', can: can(world) }); say(body.state())
  if (process.argv.includes('--trace')) body.trace = (a, by, c) => console.error(`${world.age} ${world.key(world.me)} hp ${world.me.hp} ${by ? 'reflex ' + by + ' ' : ''}${JSON.stringify(a)} ${c.done && !c.ok ? 'NO: ' + c.why : ''}`)
  if (real) {
    world.bot.on('physicsTick', () => { const t = performance.now(); body.live(); const ms = performance.now() - t; if (body.trace && ms > 60) console.error(`${world.age} thought for ${Math.round(ms)} ms: ${body.goal?.what || body.goal?.do || ''}`) })
    world.bot.on('end', () => { body.event('failed', { why: 'the world is gone' }); setTimeout(leave, 100) })
  } else setInterval(() => { for (let k = 0; k < speed; k++) body.live() }, 1000 / TICKS)
  setInterval(() => say(body.state()), 1000)
  const take = line => {
    let m
    try { m = JSON.parse(line) } catch { return }
    if (m?.t === 'goal' && Number.isInteger(m.id)) { if (m.do === 'leave') { body.id = m.id; body.event('done', { do: 'leave' }); setTimeout(leave, 50) } else body.take(m) } else if (m?.t === 'halt') body.halt(m.id); else if (m?.t === 'tell') body.hears(m); else if (m?.t === 'leave') leave()
  }
  lines.removeAllListeners('line'); lines.on('line', take); early.forEach(take)
}

if (require.main === module) main()
module.exports = { Body, run, CAN }
