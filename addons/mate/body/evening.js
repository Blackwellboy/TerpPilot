'use strict'
/* What the body does about the evening, on top of what main.js does: hunt, bake, chests, a house for two, sleep, guard, and "get us ready for the night", which is all of it in order.
   These are methods of Body. The world (home.js, or the made-up one) says what is there, and does the single things. */
const plan = require('./plan'), { away } = require('./reflex'), { TICKS } = require('./pretend')

const HIS = ['iron_sword', 'iron_pickaxe', 'food']          // what he gets, and what it keeps for itself as well
const has = (bag, what) => bag[what] || 0

module.exports = {
  // ---- animals ------------------------------------------------------------
  hunt (kind) {
    const w = this.w, p = w.prey(kind, this.skip)
    if (!p) return this.roam('log') || this.end('failed', { why: 'no animal near' })
    this.aim = { x: p.x, y: p.y, z: p.z, key: 'a' + p.id }; this.legs = Math.max(0, this.legs - .02)
    if (p.far <= 2.8) return this.start({ do: 'hunt', id: p.id })
    const way = w.route({ near: p, within: 1.9 }, this.shun, true)
    if (!way || way.filter(a => a.do === 'dig').length > 2) { this.skip.add('a' + p.id); return }
    this.todo = way.slice(0, 10)                     // it does not stand still, so not all of the way at once
  },

  /* On to where it has not looked yet. */
  roam (what) {
    if (this.legs >= 14) return false
    for (const to of this.w.further?.(what) || []) {
      const way = this.w.route({ near: to, within: 5 }, this.shun)
      if (way?.length > 4) { this.legs++; this.aim = { ...to, key: this.key(to) }; this.todo = way; return true }
    }
    return false
  },

  /* A few steps away, where there may be room for something. */
  aside () {
    const m = this.w.me
    for (const [a, b] of [[4, 0], [0, 4], [-4, 0], [0, -4], [7, 7], [-7, -7]]) { const to = { x: m.x + a, y: m.y, z: m.z + b }, way = ++this.tries < 60 && this.w.route({ near: to, within: 2.5 }, this.shun); if (way?.length > 1) { this.aim = { ...to, key: this.key(to) }; this.todo = way; return true } }
    return false
  },

  // ---- the furnace ----------------------------------------------------------
  bakery (s, p) {
    const w = this.w, o = w.oven, at = p.do === 'fetch' ? o.at : s.furnace
    if (p.do === 'fetch' && o.ready > w.age && away(s.me, at) < 8) { this.moved = w.age; return }          // it waits beside it
    if (away(s.me, at) <= 3.4) return this.start(p.do === 'fetch' ? { do: 'fetch', at } : { ...p, at: { x: at.x, y: at.y, z: at.z } })
    if (!this.walk({ near: at, within: 2.9 }, at) && p.do === 'fetch' && this.skip.has(this.key(at)) && ++this.lost > 3) w.oven = null          // no way back to it
  },

  /* Its own furnace comes along again. */
  pack (s) {
    const w = this.w, o = w.own?.('furnace')
    if (this.packed && !s.bag.furnace && w.age - this.packed < 8 * TICKS) {          // it lies on the ground in a moment, and not always where it stood
      const at = w.lying?.('furnace'), way = at && away(s.me, at) > .9 && w.route({ near: at, within: .5 }, this.shun); this.moved = w.age
      if (way) { this.aim = { ...at, key: this.key(at) }; this.todo = way }
      if (way || w.age - this.packed < 3 * TICKS) return true
    }
    if (!o || w.oven || o.far > 24 || w.ours?.(o.x, o.y, o.z) || this.skip.has(this.key(o)) || !plan.best({ ...w.bag, left: w.left }, plan.ANY)) return false
    if (o.far > 3.4) { this.walk({ touch: o }, o); return !!this.goal }
    this.packed = w.age; this.aim = { ...o, key: this.key(o) }; this.start({ do: 'dig', at: { x: o.x, y: o.y, z: o.z } }); return true
  },

  // ---- chests -----------------------------------------------------------------
  chest (s, g) {
    const w = this.w, own = g.chest !== 'his'
    if (g.got !== undefined) return g.got ? this.end('done', { n: g.got }) : this.end('failed', { why: g.do === 'take' ? 'it is not in there' : 'the chest is full' })
    if (g.do === 'store' && !has(s.bag, g.what)) return this.end('failed', { why: 'has none of it' })
    g.steps ??= 0; g.from ??= { x: s.me.x, y: s.me.y, z: s.me.z }
    if (!g.at) {
      const hit = own ? w.own('chest') : w.hisChest()
      if (hit?.two) return this.end('failed', { why: 'two chests there' })
      if (!hit && (!own || g.do === 'take')) return this.end('failed', { why: 'no chest there' })
      if (hit) g.at = { x: hit.x, y: hit.y, z: hit.z }
      else if (!has(s.bag, 'chest')) return this.toward(s, { do: 'get', what: 'chest', n: 1 })
      else {
        const back = away(s.me, g.from) > 6 && ++g.steps < 40 && w.route({ near: g.from, within: 4 }, this.shun)          // the wood for it was somewhere else: the chest goes where he asked for it
        if (back) { this.aim = { ...g.from, key: this.key(g.from) }; this.todo = back; return }
        const at = s.open.find(o => o.y === s.me.y && w.fits(o, 'chest')); return at ? this.start({ do: 'place', what: 'chest', at }) : this.roam('log') || this.end('failed', { why: 'no room for a chest' })
      }
    }
    if (away(s.me, g.at) > 3.4) return this.walk({ near: g.at, within: 2.9 }, g.at)
    this.aim = { ...g.at, key: this.key(g.at) }
    g.had ??= w.stock(g.what)          // had: so many before the first try. One that broke off in the middle is not done over, only its rest
    this.start({ do: g.do, at: g.at, what: g.what, n: g.n, had: g.had, his: !own })
  },

  // ---- to him --------------------------------------------------------------------
  /* Gives him so many. What falls beside him it picks up and hands over once more, three times. Nothing while it is at it, then what came of it. */
  give (s, g) {
    const w = this.w, him = w.him, have = plan.count(s.bag, g.what)
    if (g.left === undefined) { g.left = Math.min(g.n, have); g.base = have - g.left; g.tries = g.looks = 0; g.had = w.took?.[g.what] || 0 }
    if (!g.left) return { why: 'has none of it' }
    if (!g.tries && this.deep(him)) return { why: 'he is in the water' }          // it would sink, and nobody gets it back
    if (have > g.base && g.tries < 4) {
      if (away(s.me, him) > (g.tries ? 1.5 : 2)) { this.walk({ near: him, within: g.tries ? 1.1 : 1.6 }, him); return }
      g.tries++; this.start({ do: 'give', what: g.what, n: have - g.base }); return
    }
    const at = w.lies && w.lying(g.what)
    if (!at || ++g.looks > 40) {
      const gone = g.left - Math.max(0, have - g.base), n = at || !w.took ? gone : Math.min(gone, (w.took[g.what] || 0) - g.had)
      return { n, ...(at && { lies: true }), ...(!n && { why: 'it fell out of reach' }) }
    }
    this.moved = w.age
    if (away(s.me, at) > .9) this.walk({ near: at, within: .5 }, at)
  },

  deep (p) { const w = this.w; return !!w.wet?.(p.x, p.y, p.z) && w.wet(p.x, p.y - 1, p.z) },

  // ---- part of a goal ----------------------------------------------------------------
  /* What it is working on now. What went wrong with the last one does not count against this one. */
  part (name) { if (this.at !== name) { this.at = name; this.fails = this.tries = this.round = this.legs = 0 } },

  /* True while it is getting so many of something. What it cannot get is written down, and the rest goes on without it. */
  want (s, what, n) {
    const g = this.goal
    if (g.miss.has(what) || plan.count(s.bag, what) >= n) return false
    this.part(what); this.toward(s, { do: 'get', what, n, sub: true })
    return !g.miss.has(what)
  },

  // ---- a house for two ---------------------------------------------------------------
  /* True while there is something to do on it. */
  build (s, home) {
    const w = this.w, g = this.goal, b = s.bag
    if (g.miss.has('house')) return false
    if (!w.house || away(w.house, home) > 32) { w.house = w.site(home) || w.site(home, 18); if (!w.house) { this.part('house'); this.end('failed', { why: 'no place for a house' }); return !g.miss.has('house') } this.event('stage', { what: 'house' }) }
    const all = w.missing(), later = [], can = what => !what || has(b, what) > 0
    if (!all.length) return false
    const blocks = has(b, 'cobblestone') + has(b, 'dirt'), need = all.filter(a => a.do === 'place' && a.what !== 'door').length
    if (blocks < need) {
      const pick = plan.best({ ...b, left: w.left }, plan.ANY), what = pick ? 'cobblestone' : 'dirt', n = Math.min(64, need + 9 + has(b, what) - blocks)
      if (this.want(s, what, n) || pick && this.want(s, 'dirt', n)) return true
    }
    for (const what of ['crafting_table', 'furnace', 'door']) if (all.some(a => a.what === what) && !has(b, what) && (what !== 'furnace' || s.table?.far < 6) && (what !== 'door' || all.length === 1) && this.want(s, what, 1)) return true
    const last = !all.some(a => a.do === 'dig' || !a.what || can(a.what))          // only what it has no table, furnace or door for: a plain block then
    if (last && all.some(a => a.what !== 'door')) w.house.plain = true
    for (const a of all) {
      if (a.do === 'place' && a.what && a.what !== 'door' && this.skip.has(this.key(a.at))) w.house.plain = true          // it would not stay there: a plain block then
      const what = a.do === 'dig' ? '' : can(a.what) && (a.what === 'door' || !w.house.plain) && a.what || (!a.what || (last || w.house.plain) && a.what !== 'door') && ['cobblestone', 'dirt'].find(x => has(b, x)), reach = Math.hypot(a.at.x - s.me.x, a.at.y - s.me.y - 1.1, a.at.z - s.me.z) <= 4.4
      if (a.do === 'place' && (!what || !w.fits(a.at, what) || a.at.x === s.me.x && a.at.z === s.me.z && (a.at.y === s.me.y || a.at.y === s.me.y + 1)) || !w.inside() && a.do === 'place') continue
      if (!reach || w.taken(a.at) && a.do === 'place') { later.push(a); continue }
      this.part('house'); const front = w.spot(w.house, [2, 0])
      if (a.what === 'door' && away(s.me, front) > .5) { this.walk({ near: front, within: .5 }, front); return !g.miss.has('house') }          // a door faces the way one looks: from straight in front of it
      this.aim = { ...a.at, key: this.key(a.at) }
      this.start(a.do === 'dig' ? { do: 'dig', at: a.at, house: true } : { do: 'place', at: a.at, what }); return true
    }
    if (!w.inside()) { const to = w.open(...Object.values(w.stand())) ? w.stand() : w.doorstep(); this.part('house'); this.walk({ near: to, within: .5 }, to); return !g.miss.has('house') }
    if (later.length && (g.held = (g.held || 0) + 1) < 30 * TICKS) {          // somebody stands in the way: he will go, when he knows
      this.moved = w.age; if (g.held === 40 && !w.him.gone && later.some(a => away(w.him, a.at) < 2)) this.event('stage', { what: 'aside' })
      return true
    }
    if (all.every(a => a.what === 'door')) return false                    // no wood for a door
    this.part('house'); this.end('failed', { why: 'could not finish the house' }); return false
  },

  /* In through its own door, and there it stays. */
  indoors () { const w = this.w; this.moved = w.age; if (w.house && !w.inside() && !this.goal.miss.has('the way in')) { const to = w.stand(); this.part('the way in'); this.walk({ near: to, within: .5 }, to); return true } return false },

  // ---- ready for the night --------------------------------------------------------------
  /* While there is light: tools, animals near it, iron, coal and stone. In time back to him, a house with a door, the iron through the furnace, meat, beds, his half to him. */
  night (s, g) {
    if (g.hand) { const r = this.give(s, g.hand); if (!r) return; g.gave[g.hand.what] = (g.gave[g.hand.what] || 0) + (r.n || 0); if (r.lies) g.lies = true; if (!r.n) g.miss.set('his ' + g.hand.what, r.why || ''); g.hand = null }          // before anything else is made, or it counts wrong what it still has
    const w = this.w, b = s.bag, him = w.him, o = w.oven, all = x => has(b, x) + (g.gave[x] || 0), light = w.dusk()
    if (!him.gone && !w.house) g.home = { x: him.x, y: him.y, z: him.z }
    g.home ??= { x: s.me.x, y: s.me.y, z: s.me.z }
    const beds = has(b, 'bed') + (w.house ? w.bedAt().filter(p => /(^|_)bed$/.test(w.name(p.at))).length : 0), baking = x => o?.what === x ? o.n : 0, meals = all('food') + has(b, 'meat') + baking('food')
    const ingots = Math.max(0, 3 * (2 - all('iron_pickaxe')) + 2 * (2 - all('iron_sword')) - has(b, 'iron_ingot') - has(b, 'raw_iron') - baking('iron_ingot'))
    if (!g.late && light < 100 + away(s.me, g.home) / 2.5) { g.late = true; this.todo = [] }
    const near = (kind, far) => { const p = !g.miss.has(kind) && w.prey(kind, this.skip); return p && p.far < far }
    const beasts = far => meals < 8 && near('meat', far) && this.want(s, 'meat', Math.min(64, has(b, 'meat') + 8 - meals)) || beds < 2 && has(b, 'wool') < 3 * (2 - beds) && near('wool', far) && this.want(s, 'wool', 3 * (2 - beds))
    if (!g.back) {
      if (!g.late) {
        if (this.want(s, 'stone_pickaxe', 1) || !all('iron_sword') && this.want(s, 'stone_sword', 1) || !g.wood && this.want(s, 'log', 7)) return
        g.wood = true
        if (beasts(48)) return
        if (ingots && this.want(s, 'raw_iron', Math.min(64, has(b, 'raw_iron') + ingots))) return
        const coal = w.find('coal_ore')
        if (coal && away(coal, s.me) < 20 && this.want(s, 'coal', 3) || this.want(s, 'cobblestone', Math.max(1, Math.min(64, 48 - has(b, 'dirt'))))) return
      }
      g.back = true; this.event('stage', { what: 'home' })
    }
    const burns = o && away(s.me, o.at) < 48
    if (burns && o.ready <= w.age) { this.part('oven'); return this.bakery(s, { do: 'fetch', what: o.what }) }
    const raw = has(b, 'raw_iron') ? 'raw_iron' : has(b, 'meat') && all('food') < 8 ? 'meat' : '', fuel = plan.fuel(b) >= Math.min(has(b, raw), 8), oven = raw && !o && s.furnace?.far < 24 && !g.miss.has('oven'), f = s.furnace
    if (!(oven && fuel && w.house && w.ours(f.x, f.y, f.z)) && this.build(s, g.home)) return          // the furnace stands first, and burns while it builds the rest
    if (oven) {
      if (!fuel && this.want(s, 'log', 4)) return
      this.part('oven'); return this.bakery(s, { do: 'bake', what: raw, makes: raw === 'meat' ? 'food' : 'iron_ingot', n: raw === 'meat' ? Math.min(has(b, raw), 8 - all('food')) : has(b, raw) })          // eight meals are enough for tonight, however many sheep it took for the beds
    }
    if (raw && !o && (g.miss.has('house') || w.house?.plain) && !g.miss.has('oven') && this.want(s, raw === 'meat' ? 'food' : 'iron_ingot', Math.min(64, has(b, raw) + has(b, raw === 'meat' ? 'food' : 'iron_ingot')))) return          // no house, so a furnace somewhere
    for (const [what, k, of] of [['iron_sword', 1, 2], ['iron_pickaxe', 1, 3], ['iron_sword', 2, 2], ['iron_pickaxe', 2, 3]]) if (all(what) < k && has(b, 'iron_ingot') >= of && this.want(s, what, has(b, what) + 1)) return
    if (has(b, 'wool') >= 3 && beds < 2 && this.want(s, 'bed', has(b, 'bed') + 1)) return
    if (has(b, 'bed') && w.house) {
      const free = w.bedAt().find(p => w.fits(p.at, 'bed') && w.fits(p.head, 'bed') && !w.taken(p.at) && !w.taken(p.head))
      if (free && !g.miss.has('beds')) {
        this.part('beds')
        if (away(s.me, free.from) > .5) return this.walk({ near: free.from, within: .5 }, free.from)
        this.aim = { ...free.at, key: this.key(free.at) }; return this.start({ do: 'place', what: 'bed', at: free.at, head: free.head })
      }
    }
    // his half
    const come = !him.gone && !this.deep(him) && (w.inside(him) || away(s.me, him) < (light ? 60 : 5)), due = HIS.filter(x => !g.gave[x] && has(b, x) && !g.miss.has('his ' + x) && (x !== 'food' || !o && !raw))
    if (due.length && come) { const what = due[0]; this.part('his ' + what); g.hand = { what, n: what === 'food' ? Math.max(1, Math.ceil(has(b, 'food') / 2)) : 1 }; return }
    if (!g.late && light > 150 && beasts(70)) return
    if (!g.late && light > 130 && beds < 2 && has(b, 'wool') < 3 * (2 - beds) && this.want(s, 'wool', 3 * (2 - beds))) return          // it looks for sheep further away while there is time
    if (this.indoors()) return
    if (!g.told && w.house && !g.miss.has('house')) { g.told = w.age; this.event('stage', { what: 'ready', ...this.where_(him) }) }
    if (burns || due.length && !(w.age - (g.told || w.age) > 90 * TICKS && !light)) { this.moved = w.age; return }          // the furnace still burns, or he is not here yet
    this.end('done', { gave: { ...g.gave }, beds, miss: [...g.miss.keys()], safe: !!w.house && !w.missing().length, kept: due, lies: !!g.lies, dark: !light, ...this.where_(him) })
  },

  where_ (him) { const w = this.w; return w.house && !him.gone ? { far: Math.round(away(him, w.house)), dir: w.inside(him) ? 'here' : require('./pretend').compass(him, w.stand()) } : {} },

  // ---- guard ----------------------------------------------------------------------------
  /* Beside him, and at whatever attacks him. It hits monsters only: the world lets it hit nothing else. */
  guard (s, him) {
    const w = this.w, foe = w.foe?.(this.skip, this.foe); this.foe = foe?.id
    if (foe && s.me.hp > 8) {
      this.moved = w.age
      if (foe.far <= 3) return this.start({ do: 'hit', id: foe.id })
      const way = foe.far < 16 && w.route({ near: foe, within: 2 }, [], true)
      if (way && !way.some(a => a.do === 'dig')) { this.aim = { ...foe, key: 'a' + foe.id }; this.todo = way.slice(0, 3); return }
      this.skip.add('a' + foe.id)
    } else if (w.age % 400 < 4) this.skip.clear()
    if (away(s.me, him) > 3.5) this.walk({ near: him, within: 2.5 }, him)
  },

  // ---- sleep ------------------------------------------------------------------------------
  /* He lies in his bed, so it goes to its own: the night passes only when everybody sleeps. */
  naps (s) { return !this.halted && s.night && !!this.w.bed && !(this.w.age - this.nobed < 120 * TICKS) && (this.goal?.do === 'sleep' || !!s.him.asleep && [undefined, 'follow', 'stay', 'guard', 'night'].includes(this.goal?.do)) },

  nap (s) {
    const w = this.w, g = this.goal
    if (w.sleeping) { this.moved = w.age; this.slept = w.age; return }
    if (!this.napping) { this.todo = []; this.napping = true }
    if (this.todo.length) return this.start(this.todo.shift())
    const at = w.bed()
    if (at) { if (away(s.me, at) <= 2.4) { this.aim = { ...at, key: this.key(at) }; return this.start({ do: 'sleep', at: { x: at.x, y: at.y, z: at.z } }) } if (this.walk({ near: at, within: 2.3 }, at) !== false || this.todo.length) return }
    else if (has(s.bag, 'bed')) { const spot = w.lie(); if (spot) return this.start({ do: 'place', what: 'bed', ...spot }) }
    this.nobed = w.age; this.napping = false
    if (!(w.age - this.moaned < 600 * TICKS)) { this.moaned = w.age; this.event('danger', { what: 'nobed' }) }          // once a night is enough
    if (g?.do === 'sleep') this.end('failed', { why: 'has no bed' })
  }
}
