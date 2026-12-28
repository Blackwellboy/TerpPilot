'use strict'
/* What the real body can do about the evening: furnace, chests, animals, beds, doors, and a small house for two. Everything else is in real.js.
   Animals only where nobody keeps them, chests only the one he named or its own, and it hits nothing but what attacks. */
const { Real, plain, MOBS } = require('./real'), { FLAG, house } = require('./house')
const { far, TICKS } = require('./pretend')

const { OPEN, WILD, NOFLOOR, FREE, DOOR } = FLAG, SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]]
const MEAT = new Set(['cow', 'pig', 'sheep', 'chicken', 'rabbit', 'mooshroom'])
const KEPT = /fence|_wall$|glass|_planks$|_door$|bricks|hay_block|water_cauldron|_slab$|_stairs$/              // where an animal can walk up to one of these, it may be somebody's
const DYES = ['white', 'orange', 'magenta', 'light_blue', 'yellow', 'lime', 'pink', 'gray', 'light_gray', 'cyan', 'purple', 'blue', 'brown', 'green', 'red', 'black']          // as the game numbers them
const nap = ms => new Promise(resolve => setTimeout(resolve, ms))

class Home extends Real {
  constructor (bot, Vec3) {
    super(bot, Vec3)
    this.evening = true; this.oven = null; this.house = null; this.others = new Set(); this.led = new Set(); this.ajar = null
    bot._client.on('attach_entity', p => p.vehicleId > 0 ? this.led.add(p.entityId) : this.led.delete(p.entityId))          // on a lead
    this.took = {}          // what others picked up, by the game's own word: thrown at him is not yet given to him
    bot._client.on('collect', p => {
      const who = bot.entities[p.collectorEntityId], what = plain(bot.entities[p.collectedEntityId]?.getDroppedItem?.()?.name || '')
      if (who?.type === 'player' && who !== bot.entity && what) this.took[what] = (this.took[what] || 0) + (p.pickupItemCount || 1)
    })
    this.only = ''; Object.assign(this.limit, { rise: 6, bake: 25, fetch: 15, store: 25, take: 25, sleep: 8, door: 4, hunt: 2 })
    const keys = name => bot.registry.entitiesByName[name]?.metadataKeys || []
    this.pose = keys('player').indexOf('pose'); this.called = keys('cow').indexOf('custom_name'); this.young = keys('cow').indexOf('baby'); this.fleece = keys('sheep').indexOf('wool')
  }

  name (p) { this.flag(p.x, p.y, p.z); return this.R.blocksByStateId[this.state]?.name || '' }
  /* The nearest thing of a kind that it put there itself. */
  own (kind) { let hit = null; for (const k of this.placed) { const [x, y, z] = k.split(',').map(Number), p = { x, y, z }; if (this.is(kind, p) && (!hit || far(this.me, p) < hit.far)) hit = { ...p, far: far(this.me, p) } } return hit }
  get sleeping () { return !!this.bot.isSleeping }
  get him () {
    const h = super.him
    if (!h.gone && this.pose >= 0) h.asleep = Object.values(this.bot.players).some(p => p.entity && p.username !== this.bot.username && p.entity.metadata?.[this.pose] === 2 && far(this.cell(p.entity.position), h) < 1)
    return h
  }

  /* What he looks at: the block his eyes meet, the free cell before it, and which way he faces. */
  gaze () {
    const m = this.me, all = Object.values(this.bot.players).filter(p => p.entity && p.username !== this.bot.username).map(p => p.entity).sort((a, b) => far(a.position, m) - far(b.position, m)), e = all[0]
    if (!e) return null
    const yaw = e.headYaw ?? e.yaw, pitch = e.pitch, x = -Math.sin(yaw), z = -Math.cos(yaw), flat = Math.cos(pitch), up = Math.sin(pitch), way = Math.abs(x) >= Math.abs(z) ? [Math.sign(x) || 1, 0] : [0, Math.sign(z)], p = e.position, eye = p.y + 1.62; let free = null
    for (let d = 0; d < 64; d += .08) {
      const c = { x: Math.floor(p.x + x * flat * d), y: Math.floor(eye + up * d), z: Math.floor(p.z + z * flat * d) }
      if (free && c.x === free.x && c.y === free.y && c.z === free.z) continue
      const f = this.flag(c.x, c.y, c.z); if (f & NOFLOOR && !this.col) break          // the end of what is loaded
      if (!(f & OPEN)) return { at: c, free: free || c, way }
      free = c
    }
    return { at: null, free: null, way }
  }

  /* How many it has of exactly that. */
  stock (of) { this.count(); return this.one[of] || (this.R.itemsByName[of] ? 0 : this.sum.bag[of] || 0) }
  /* Can that be set down and stay, as a wall or a roof? of: a block's name, or planks, log, wool of any kind. */
  block (of) { const R = this.R, b = R.blocksByName[of]; return /^(planks|log|wool)$/.test(of) || Object.hasOwn(R.blocksByName, of) && Object.hasOwn(R.itemsByName, of) && !(this.flags[b.minStateId] & (OPEN | DOOR)) && !/_(bed|door|trapdoor)$|^(crafting_table|furnace|chest)$/.test(of) }
  kindOf (p) { return this.name(p).replace(/^stripped_|_(log|wood|planks|stem|hyphae)$/g, '') }
  /* The wood it has most of, or that of the nearest tree. */
  wood () { this.count(); const all = Object.entries(this.one).filter(([k]) => /_(planks|log)$/.test(k)).map(([k, n]) => [k.replace(/^stripped_|_(planks|log)$/g, ''), k.endsWith('_log') ? 4 * n : n]).sort((a, b) => b[1] - a[1])[0]; if (all?.[1] >= 8) return all[0]; const p = this.find('log'); return p ? this.kindOf(p) : all?.[0] || 'oak' }

  /* Seconds until monsters come out. */
  dusk () { const t = this.bot.time.timeOfDay ?? 0; return this.night() ? 0 : (t < 13000 ? 13000 - t : 37000 - t) / TICKS }

  look () {
    const s = super.look()
    let oven = null
    for (const p of this.all('furnace')) { const e = far(this.me, p); if (this.is('furnace', p) && !this.others.has(this.key(p)) && (!oven || e < oven.far)) oven = { ...p, far: e } }
    s.furnace = oven; s.hidden = this.housed(); s.sky = s.sky && !this.inside()          // leaves can be its roof too
    if (s.hidden) s.mobs = s.mobs.filter(m => m.sees)          // what is outside and cannot see it is nothing to run from
    return s
  }

  may (x, y, z) { return !this.ours(x, y, z) && super.may(x, y, z) }          // its own house is not for digging
  wild (p) { return super.may(p.x, p.y, p.z) }

  // ---- animals --------------------------------------------------------------
  /* The nearest one that nobody keeps: grown up, without a name, on no lead, not under a saddle, and with no fence, wall or house where it can walk. */
  prey (kind, skip = new Set()) {
    const all = [], colour = Object.entries(this.one || {}).filter(([k]) => /_wool$/.test(k)).sort((a, b) => b[1] - a[1])[0]?.[0]
    for (const e of Object.values(this.bot.entities)) {
      if (!(kind === 'wool' ? e.name === 'sheep' : MEAT.has(e.name)) || skip.has('a' + e.id)) continue
      const m = e.metadata || [], c = this.cell(e.position), f = far(this.me, c), dye = e.name === 'sheep' ? m[this.fleece] ?? 0 : 0
      if (f > 90 || m[this.called] || m[this.young] === true || this.led.has(e.id) || e.vehicle || e.passengers?.length || e.equipment?.some(Boolean) || this.wet(c.x, c.y, c.z) || kind === 'wool' && (dye & 16 || this.only && DYES[dye & 15] !== this.only)) continue
      all.push({ id: e.id, ...c, far: f, cost: f + (kind === 'wool' && colour && !colour.startsWith(DYES[dye & 15] + '_') ? 40 : 0) })
    }
    return all.sort((a, b) => a.cost - b.cost).slice(0, 8).find(p => !this.kept(p)) || null
  }

  kept (p) {
    let edge = [p], n = 0; const seen = new Set([this.key(p)])
    while (edge.length && n < 500) {
      const more = []
      for (const c of edge) for (const [a, b] of SIDES) {
        for (const y of [0, 1]) { const f = this.flag(c.x + a, c.y + y, c.z + b); if (!(f & (OPEN | WILD)) && KEPT.test(this.R.blocksByStateId[this.state]?.name)) return true }
        let y = c.y; const x = c.x + a, z = c.z + b
        if (!this.open(x, y, z)) y++
        if (!this.open(x, y, z)) continue
        while (y > c.y - 3 && this.open(x, y - 1, z)) y--
        const k = `${x},${y},${z}`
        if (!seen.has(k) && !this.wet(x, y, z)) { seen.add(k); more.push({ x, y, z }); n++ }
      }
      edge = more
    }
    return n < 60          // a small hole, natural or not: it stays in there
  }

  // ---- doors ----------------------------------------------------------------
  /* A click on a block without turning the head to it. */
  use (p) { const b = this.bot; b._client.write('block_place', { location: new this.Vec3(p.x, p.y, p.z), direction: 1, hand: 0, cursorX: .5, cursorY: 1, cursorZ: .5, insideBlock: false, sequence: b._nextSequence(), worldBorderHit: false }); b.swingArm() }
  shut (p) { const f = this.flag(p.x, p.y, p.z); return (f & DOOR) > 0 && !(f & OPEN) }
  /* What it opened it closes again as soon as it is through. */
  close () {
    const d = this.ajar
    if (!d || this.age < d.next) return
    const f = far(this.bot.entity.position, { x: d.x + .5, y: d.y, z: d.z + .5 })
    if (this.shut(d) || !(this.flag(d.x, d.y, d.z) & DOOR) || f > 5.5) { this.ajar = null; return }
    const to = this.call && !this.call.done && this.call.act.do === 'step' && this.call.to
    if (f < 1.05 || to && to.x === d.x && to.z === d.z || !d.in && this.age < d.next + 60) { if (f < .6) d.in = true; return }
    this.use(d); d.next = this.age + 12
  }

  tick () { super.tick(); this.close() }

  /* Does somebody stand in that cell? */
  taken (p) { return Object.values(this.bot.entities).some(e => e !== this.bot.entity && !['item', 'experience_orb', 'arrow'].includes(e.name) && Math.abs(e.position.x - p.x - .5) < .5 + (e.width || .6) / 2 && Math.abs(e.position.z - p.z - .5) < .5 + (e.width || .6) / 2 && e.position.y < p.y + 1 && e.position.y + (e.height || 1.8) > p.y) }

  /* Its bed: one of its own that nobody lies in. */
  bed () {
    let hit = null
    for (const k of this.placed) { const [x, y, z] = k.split(',').map(Number), p = { x, y, z }; if (!this.is('bed', p)) continue; const meta = this.bot.parseBedMetadata(this.bot.blockAt(new this.Vec3(x, y, z))); if (!meta.occupied && far(this.me, p) < 48 && (!hit || far(this.me, p) < hit.far)) hit = { ...p, far: far(this.me, p) } }
    return hit
  }

  /* Room for a bed in the open: two cells in a row beside it. */
  lie () { const m = this.me; for (const [a, b] of SIDES) { const at = { x: m.x + a, y: m.y, z: m.z + b }, head = { x: m.x + 2 * a, y: m.y, z: m.z + 2 * b }; if ([at, head].every(p => this.flag(p.x, p.y, p.z) & FREE && !this.wet(p.x, p.y, p.z) && this.floor(p.x, p.y - 1, p.z))) return { at, head } } return null }

  // ---- chests --------------------------------------------------------------------
  /* The one he stands at. Two of them about as near: it does not guess. */
  hisChest () {
    const him = this.him; if (him.gone) return null
    const l = this.all('chest').filter(p => this.is('chest', p) && far(p, him) <= 5 && !this.placed.has(this.key(p))).sort((a, b) => far(a, him) - far(b, him))
    return l[1] && far(l[1], him) - far(l[0], him) < 1 && far(l[0], l[1]) > 1 ? { two: true } : l[0] || null          // two in a row are one big one
  }

  fits (p, what) { return super.fits(p, what) && !(/^(crafting_table|furnace|chest)$/.test(what) && this.plot?.has(this.key(p))) && (what !== 'chest' || this.open(p.x, p.y + 1, p.z) && !SIDES.some(([a, b]) => this.name({ x: p.x + a, y: p.y, z: p.z + b }) === 'chest')) }          // beside his chest it would become one with it

  /* Who attacks him right now: a monster beside him or one that sees him. Nothing that only stands somewhere, no player, no animal. */
  foe (skip = new Set(), last) {          // last: the one it was after, and stays after: going for another every second only costs blood
    const him = this.him; let hit = null
    if (him.gone) return null
    for (const e of Object.values(this.bot.entities)) {
      const name = MOBS[e.name]
      if (!name || name === 'creeper' || skip.has('a' + e.id) || name === 'spider' && !this.night()) continue
      const c = this.cell(e.position), d = far(c, him), f = far(c, this.me)
      if ((d < 3 || d < 12 && this.sees(c, him)) && !this.wet(c.x, c.y, c.z) && (!hit || e.id === last || d < hit.d && hit.id !== last)) hit = { id: e.id, name, ...c, d, far: f }
    }
    return hit
  }

  // ---- hands ------------------------------------------------------------------------
  async window (at, kind) {
    const b = this.bot, block = b.blockAt(new this.Vec3(at.x, at.y, at.z)), opened = this.answer('windowOpen')
    opened.catch(() => {}); if (block?.name !== kind) throw new Error(`the ${kind} is gone`)
    await b.lookAt(block.position.offset(.5, .5, .5), true); this.use(at)
    return opened
  }

  /* So many of one kind from some places of a window to others. Whole stacks go with one click. */
  async move (win, [lo, hi], [to, end], what, n, still) {
    let left = n
    for (let i = lo; i < hi && left > 0; i++) {
      const it = win.slots[i]
      if (!it || plain(it.name) !== what) continue
      if (!still()) throw new Error('something else first')
      const had = it.count, k = Math.min(left, had)
      if (k === had) await this.click(i, 0, 1)
      else {
        let t = -1; for (let j = to; j < end && t < 0; j++) if (!win.slots[j]) t = j
        if (t < 0) break
        await this.click(i)
        try { for (let j = 0; j < k; j++) { if (!still()) throw new Error('something else first'); await this.click(t, 1) } } finally { await this.click(i) }          // the rest goes back where it was, also when he says stop: closing the window would put it into the bag, all of his iron for one piece
      }
      const now = win.slots[i], went = had - (now && now.type === it.type ? now.count : 0)
      left -= went; if (!went) break
    }
  }

  /* Coal first, then boards, then logs: enough for so many things. */
  async feed (win, k, still) {
    const there = win.slots[1]; let need = k - (there ? there.count * (/coal$/.test(there.name) ? 8 : 1.5) : 0)
    for (const [re, each] of [[/^(char)?coal$/, 8], [/_planks$/, 1.5], [/_log$/, 1.5]]) {
      if (need <= 0) break
      const i = win.slots.findIndex((s, at) => at >= win.inventoryStart && s && re.test(s.name) && (!win.slots[1] || win.slots[1].type === s.type))
      if (i < 0) continue
      const n = Math.min(win.slots[i].count, Math.ceil(need / each)); if (!still()) throw new Error('something else first')
      await this.click(i); for (let j = 0; j < n; j++) await this.click(1, 1)
      if (win.selectedItem) await this.click(i)
      need -= n * each
    }
    if (need >= k) throw new Error('nothing to burn')
  }

  more (a, call, { run, no, near, still }) {
    const b = this.bot
    if (a.do === 'door') { if (!this.shut(a.at)) return no('', true); return near(a.at) ? run(async () => { this.use(a.at); for (let i = 0; i < 30 && this.shut(a.at) && still(); i++) await nap(50); if (this.shut(a.at)) throw new Error('the door stays shut'); this.ajar = { ...a.at, next: this.age } }) : no('out of reach') }
    if (a.do === 'rise') {                  // up by one: it jumps and puts the block under its feet
      const m = this.me, item = this.item(a.what), cell = [m.x, m.y, m.z]
      if (!item || !this.open(m.x, m.y + 2, m.z) || !this.floor(m.x, m.y - 1, m.z)) return no('no room for it')
      return run(async () => {
        await this.hold(item); b.look(b.entity.yaw, -Math.PI / 2, true); await nap(60)
        if (!still() || !b.entity.onGround) throw new Error('something else first')
        b.setControlState('jump', true)
        for (let i = 0; i < 60 && still() && b.entity.position.y < m.y + 1.03; i++) await nap(10)
        b.setControlState('jump', false)
        if (!still() || b.entity.position.y < m.y + 1) throw new Error('it did not get up')
        this.use({ x: m.x, y: m.y - 1, z: m.z })
        for (let i = 0; i < 40 * this.slow && still() && !(b.entity.onGround && b.entity.position.y > m.y + .9 && !this.open(...cell)); i++) await nap(25)
        if (this.open(...cell)) throw new Error('the block did not stay')
        this.placed.add(this.key(m)); this.seen = {}
      })
    }
    if (a.do === 'hunt') {
      const e = b.entities[a.id], arm = this.blade()
      if (!e || !MEAT.has(e.name) || e.position.distanceTo(b.entity.position) > 3.4) return no('out of reach')
      if (e.metadata?.[this.called] || e.metadata?.[this.young] === true) return no('it belongs to somebody')
      this.ends = this.age + 13
      this.hold(arm).then(() => { if (still()) { b.lookAt(e.position.offset(0, e.height * .6, 0), true); b.attack(e) } }, () => {})
      return call
    }
    if (a.do === 'sleep') return near(a.at) ? run(async () => { await b.sleep(b.blockAt(new this.Vec3(a.at.x, a.at.y, a.at.z))) }) : no('out of reach')
    if (a.do === 'bake') {
      const own = this.placed.has(this.key(a.at)), all = this.items().filter(i => plain(i.name) === a.what), one = all.sort((x, y) => y.count - x.count)[0]
      if (!one || !near(a.at)) return no(one ? 'out of reach' : 'the material is not there')
      return run(async () => {
        const win = await this.window(a.at, 'furnace')
        try {
          if (own && win.slots[2]) await this.click(2, 0, 1)
          if (win.slots[0] || win.slots[2] || win.slots[1] && !own) { this.others.add(this.key(a.at)); throw new Error('somebody uses that furnace') }
          const i = win.slots.findIndex((s, at) => at >= win.inventoryStart && s && s.type === one.type), n = Math.min(a.n, win.slots[i]?.count || 0)
          if (!n) throw new Error('the material is not there')
          await this.feed(win, n, still)
          await this.click(i); if (win.selectedItem?.count === n) await this.click(0); else { for (let k = 0; k < n; k++) await this.click(0, 1); await this.click(i) }
          const lies = (win.slots[0]?.type === one.type && win.slots[0].count) || 0
          if (!lies) throw new Error('the furnace took nothing')
          this.oven = { at: { ...a.at }, what: a.makes, n: lies, ready: this.age + (200 * lies + 30) * Math.min(1.5, this.slow) }
        } finally { b.closeWindow(win) }
      })
    }
    if (a.do === 'fetch') {
      const o = this.oven
      if (!o || !near(o.at)) return no('out of reach')
      return run(async () => {
        const win = await this.window(o.at, 'furnace').catch(e => { if (/is gone/.test(e.message)) this.oven = null; throw e })
        try {
          if (win.slots[2]) await this.click(2, 0, 1)
          if (win.slots[2]) throw new Error('the bag is full')
          const left = win.slots[0]?.count || 0
          if (left) { await this.feed(win, left, still); Object.assign(o, { n: left, ready: this.age + 200 * left + 20 }); return }
          this.oven = null
          if (win.slots[1]) await this.click(1, 0, 1)
        } finally { b.closeWindow(win) }
      })
    }
    if (a.do === 'store' || a.do === 'take') {
      if (!near(a.at)) return no('out of reach')
      return run(async () => {
        const win = await this.window(a.at, 'chest'), chest = [0, win.inventoryStart], bag = [win.inventoryStart, win.inventoryEnd], sum = (part, what) => win.slots.slice(...part).reduce((n, i) => n + (i && (!what || plain(i.name) === what) ? i.count : 0), 0)
        const went = () => Math.max(0, a.do === 'store' ? a.had - sum(bag, a.what) : sum(bag, a.what) - a.had)          // by what is in the bag now, whoever moved it: a try that broke off counts as well
        try {
          const n = Math.min(a.n - went(), a.do === 'take' && a.his ? sum(chest) - 1 : 64)          // of his the last thing stays in it
          if (n > 0) await this.move(win, ...(a.do === 'store' ? [bag, chest] : [chest, bag]), a.what, n, still)
          call.got = went()
        } finally { b.closeWindow(win) }
      })
    }
  }

  begin (a) {
    if (this.bot.isSleeping && a.do !== 'still' && a.do !== 'sleep') this.bot.wake().catch(() => {})
    if (a.do === 'place' && a.what === 'bed') this.head = a.head
    return super.begin(a)
  }
}

Object.assign(Home.prototype, house)

module.exports = { Home }
