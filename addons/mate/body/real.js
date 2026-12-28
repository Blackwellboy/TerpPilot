'use strict'
/* The teammate in a real Minecraft world on this PC, with mineflayer. It offers what pretend.js offers: look, report, find, route, begin, cancel.
   It is a player of its own with an offline name. It joins worlds on this PC only, never a server on the internet, and it digs only what looks like nature, or what it put there itself.
   It sees ore through stone, because the game tells every player what is in the ground around him. */
const { createRequire } = require('module')
const { ANY, best } = require('./plan')
const { compass, far, TICKS } = require('./pretend')

const { OPEN, LAVA, WATER, FALLS, WILD, NOFLOOR, LEAF, ROCKY, FREE, DOOR } = require('./house').FLAG
const SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]], ROUND = [[0, -1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1], [0, 1, 0]]
const AROUND = [-1, 0, 1].flatMap(a => [-1, 0, 1].map(b => [a, b]))
const HARMFUL = /^(cobweb|fire|soul_fire|sweet_berry_bush|powder_snow|cactus|magma_block|campfire|soul_campfire|nether_portal|end_portal|end_gateway|wither_rose|bubble_column|tripwire)$|_pressure_plate$/
const NATURE = /^(stone|deepslate|granite|diorite|andesite|tuff|calcite|dripstone_block|dirt|grass_block|coarse_dirt|podzol|rooted_dirt|mycelium|mud|clay|sand|red_sand|gravel|sandstone|red_sandstone|snow_block|moss_block|pale_moss_block)$|_ore$|_leaves$/
const ROCK = /stone$|^(deepslate|granite|diorite|andesite|tuff|calcite|dripstone_block)$|_ore$/
const KINDS = { iron_ore: /^(deepslate_)?iron_ore$/, coal_ore: /^(deepslate_)?coal_ore$/, log: /_log$/, stone: /^stone$/, dirt: /^(dirt|grass_block|podzol|mycelium)$/, sand: /^sand$/, water: /^water$/, lava: /^lava$/, crafting_table: /^crafting_table$/, furnace: /^furnace$/, chest: /^chest$/, bed: /_bed$/ }
const FARTHEST = { iron_ore: 48, coal_ore: 48, log: 80, stone: 32, dirt: 48, sand: 48, water: 20, lava: 12, crafting_table: 24, furnace: 24, chest: 24, bed: 40 }
const RARE = ['iron_ore', 'coal_ore', 'log', 'water', 'lava', 'crafting_table', 'furnace', 'chest', 'bed'], NONE = []          // it remembers where these are
const MOBS = { creeper: 'creeper', zombie: 'zombie', husk: 'zombie', drowned: 'zombie', zombie_villager: 'zombie', silverfish: 'zombie', skeleton: 'skeleton', stray: 'skeleton', bogged: 'skeleton', parched: 'skeleton', pillager: 'skeleton', witch: 'skeleton', spider: 'spider', cave_spider: 'spider' }
const MEALS = /^(bread|apple|cooked_.*|baked_potato|carrot|melon_slice|cookie|golden_carrot|beef|porkchop|mutton|dried_kelp|sweet_berries|glow_berries|pumpkin_pie|beetroot)$/          // nothing that makes ill
const PICKS = [/^(stone|copper|iron|diamond|netherite)_pickaxe$/, /^(wooden|golden)_pickaxe$/]
const FELL = [[/explosion|fireworks/, 'a creeper'], [/arrow|trident/, 'an arrow'], [/lava/, 'lava'], [/inFire|onFire|hotFloor/, 'fire'], [/fall|flyIntoWall|stalagmite/, 'a fall'], [/drown/, 'water'], [/starve/, 'hunger'], [/inWall|fallingBlock/, 'sand'], [/mob/, 'a monster']]
const HOME = new Set(['127.0.0.1', 'localhost', '::1'])

const RAW = /^(beef|porkchop|mutton|chicken|rabbit)$/
/* How an item is called in the plan. */
const USED = /^(crafting_table|(trapped_)?chest|barrel|(blast_)?furnace|smoker)$|_door$|_bed$/          // a click on one of these opens it, unless one crouches
const plain = name => RAW.test(name) ? 'meat' : MEALS.test(name) ? 'food' : name === 'iron_door' ? name : name.match(/_(log|planks|wool|bed|door)$/)?.[1] || name

class Real {
  constructor (bot, Vec3) {
    this.bot = bot; this.Vec3 = Vec3; this.age = 0; this.deaths = 0; this.how = ''; this.call = null; this.placed = new Set(); this.given = new Set(); this.seen = {}; this.tried = new Map(); this.sour = new Map(); this.kind = 'yours'
    this.limit = { place: 6, craft: 10, give: 10, drop: 10, dig: 4 }                 // seconds. The real game answers later than a made-up one
    const R = this.R = bot.registry, top = Math.max(...R.blocksArray.map(b => b.maxStateId)) + 1
    this.flags = new Uint16Array(top); this.hard = new Float32Array(top); this.ids = {}
    for (const b of R.blocksArray) {
      if (/^incorrect_for_/.test(b.material)) b.material = 'mineable/pickaxe'          // the library's data has ores and the like under the tools that fail on them, and then waits four times too long
      const liquid = b.name === 'lava' ? LAVA : b.name === 'water' ? WATER : 0, bad = HARMFUL.test(b.name), low = /_carpet$|^snow$/.test(b.name)
      const f = (!bad && (liquid || low || b.boundingBox === 'empty') ? OPEN : 0) | liquid | (/^(sand|red_sand|gravel|suspicious_.*|.*concrete_powder)$/.test(b.name) ? FALLS : 0) | (NATURE.test(b.name) ? WILD : 0) |
        (bad || /(_fence|_wall|_fence_gate|_door|_trapdoor)$/.test(b.name) ? NOFLOOR : 0) | (/_leaves$/.test(b.name) ? LEAF : 0) | (ROCK.test(b.name) ? ROCKY : 0) | (/^(air|cave_air|void_air|water|short_grass|fern|dead_bush|leaf_litter|snow|short_dry_grass|tall_dry_grass|vine|seagrass)$/.test(b.name) ? FREE : 0)
      const door = /_door$/.test(b.name) && b.name !== 'iron_door'                     // the state says whether it is open: open and shut take turns every two numbers
      for (let i = b.minStateId; i <= b.maxStateId; i++) { this.flags[i] = door ? f | DOOR | ((i - b.minStateId) >> 1 & 1 ? 0 : OPEN) : f; this.hard[i] = b.hardness ?? 100 }
    }
    for (const [k, re] of Object.entries(KINDS)) this.ids[k] = R.blocksArray.filter(b => re.test(b.name)).map(b => b.id)
    this.rare = new Uint8Array(this.flags.length); this.map = new Map()
    RARE.forEach((k, n) => { for (const id of this.ids[k]) { const b = R.blocks[id]; this.rare.fill(n + 1, b.minStateId, b.maxStateId + 1) } })
    const gone = p => this.map.delete((p.x >> 4) + ',' + (p.z >> 4)); bot.on('chunkColumnLoad', gone); bot.on('chunkColumnUnload', gone)
    bot.on('blockUpdate', (old, now) => { const p = (now || old)?.position, c = p && this.map.get((p.x >> 4) + ',' + (p.z >> 4)); if (c) c[(p.y - this.low) >> 4] = undefined; if (p && this.flags[now?.stateId] & FREE) { this.placed.delete(this.key(p)); this.given.delete(this.key(p)) } })          // its own block is gone: what stands there next may be his
    this.low = bot.game.minY ?? -64; this.high = this.low + (bot.game.height ?? 384)
    this.slow = 1; let was = null                    // how many times slower than a clock the world runs right now
    bot._client.on('update_time', () => { const now = [Date.now(), Number(bot.time.age)]; if (was && now[1] > was[1]) this.slow = Math.max(1, Math.min(5, (now[0] - was[0]) / (now[1] - was[1]) / 50)); was = now })
    bot.on('message', m => { const t = String(m?.translate || m?.json?.translate || ''); if (t.startsWith('death.')) this.how = FELL.find(([re]) => re.test(t))?.[1] || '' })
    this.unstick = 0; bot.on('forcedMove', () => { if (this.call?.act.do === 'step') this.unstick = this.age + 6 })          // the game put it back: it sticks to an edge
    bot.on('death', () => { this.dying = this.age + 6; this.cancel(); this.seen = {} })          // the message that says of what comes a moment later
    this.place()
  }

  /* Comes into the world, or says why not. */
  static join ({ port, host = '127.0.0.1', name = 'TerpPilot', version, parts }) {
    if (!HOME.has(host)) return Promise.reject(new Error('only worlds on this PC'))
    const from = createRequire(require('path').join(parts, 'x.js')), mineflayer = from('mineflayer'), Vec3 = from('vec3').Vec3 || from('vec3')
    return new Promise((resolve, reject) => {
      const bot = mineflayer.createBot({ host, port, username: name, auth: 'offline', version, viewDistance: 'short', checkTimeoutInterval: 30000, hideErrors: true, logErrors: false }), no = why => { clearTimeout(late); reject(new Error(String(why).slice(0, 200))) }
      const late = setTimeout(() => { no('it took too long'); bot.end() }, 60000)
      bot.once('error', e => no(e.code || e.message)); bot.once('kicked', r => no('sent away: ' + JSON.stringify(r))); bot.once('end', no)
      bot.once('spawn', () => bot.waitForChunksToLoad().then(() => { clearTimeout(late); bot.on('error', () => {}); resolve(new this(bot, Vec3)) }, no))
    })
  }

  // ---- the ground --------------------------------------------------------
  flag (x, y, z) {
    if (y < this.low) return NOFLOOR
    if (y >= this.high) return OPEN
    const cx = x >> 4, cz = z >> 4
    if (!this.col || cx !== this.cx || cz !== this.cz) { this.col = this.bot.world.getColumn(cx, cz); this.cx = cx; this.cz = cz; if (!this.col) return NOFLOOR }          // not loaded: nobody goes there
    this.state = this.col.getBlockStateId({ x: x & 15, y, z: z & 15 })
    return this.flags[this.state]
  }

  open (x, y, z) { return (this.flag(x, y, z) & OPEN) > 0 }
  wet (x, y, z) { return (this.flag(x, y, z) & (LAVA | WATER)) > 0 }
  floor (x, y, z) { return !(this.flag(x, y, z) & (OPEN | NOFLOOR)) }
  key (p) { return `${p.x},${p.y},${p.z}` }
  holds (b) { return ROUND.some(([a, c, d]) => this.flag(b.x + a, b.y + c, b.z + d) & LAVA) }
  sky (x, y, z) { for (; y < this.high; y++) if (!(this.flag(x, y, z) & (OPEN | LEAF))) return false; return true }
  may (x, y, z) { return (this.flag(x, y, z) & WILD) > 0 || this.placed.has(this.key({ x, y, z })) }
  cell (p) { return { x: Math.floor(p.x), y: Math.floor(p.y + .5), z: Math.floor(p.z) } }
  /* For the trace, when it does not get on: exactly where it is, and what is round it. */
  standing () {
    const e = this.bot.entity, m = this.me, name = (x, y, z) => { this.flag(x, y, z); return this.R.blocksByStateId[this.state]?.name || '?' }
    return JSON.stringify({ at: [e.position.x, e.position.y, e.position.z].map(n => +n.toFixed(3)), speed: [e.velocity.x, e.velocity.y, e.velocity.z].map(n => +n.toFixed(3)), ground: e.onGround, water: e.isInWater, wall: e.isCollidedHorizontally, yaw: +e.yaw.toFixed(2),
      held: Object.keys(this.bot.controlState).filter(k => this.bot.controlState[k]), round: [[0, 0], ...SIDES].map(([a, b]) => [-1, 0, 1, 2].map(y => name(m.x + a, m.y + y, m.z + b)).join('/')), others: Object.values(this.bot.entities).filter(x => x !== e && x.position.distanceTo(e.position) < 2).map(x => x.name) })
  }

  place () { const b = this.bot, p = b.entity.position; this.me = { ...this.cell(p), hp: b.health ?? 20, food: b.food ?? 20, air: b.oxygenLevel ?? 20, fire: (b.entity.metadata?.[0] & 1) > 0 }; return this.me }

  /* Something solid beside it to put it on, and nothing in the way that would stay there. */
  side (p, what) { return this.flag(p.x, p.y, p.z) & FREE ? ROUND.find(([x, y, z]) => this.floor(p.x + x, p.y + y, p.z + z) && !(what === 'torch' && y === 1)) : undefined }
  fits (p, what) { return !!this.side(p, what) }
  /* The cells beside and over it that nothing fills. A block over its head needs something to hold on to: without that, one on top of a wall comes first. */
  round (m) {
    const out = SIDES.flatMap(([a, c]) => [0, 1].filter(j => this.open(m.x + a, m.y + j, m.z + c)).map(j => ({ x: m.x + a, y: m.y + j, z: m.z + c }))), top = { x: m.x, y: m.y + 2, z: m.z }
    if (!this.open(top.x, top.y, top.z)) return out
    return [...out, out.length || this.side(top) ? top : SIDES.map(([a, c]) => ({ x: m.x + a, y: m.y + 2, z: m.z + c })).find(p => this.side(p) && !this.taken?.(p)) || top]
  }
  /* Does it stand partly in that cell, although its feet count as in the next one? */
  leaning (c) { const p = this.bot.entity.position, m = this.me; return !(c.x === m.x && c.z === m.z) && Math.abs(c.x + .5 - p.x) < .8 && Math.abs(c.z + .5 - p.z) < .8 && c.y < p.y + 1.8 && c.y + 1 > p.y }

  /* A log is a tree when there are leaves round it or over it. Everything else made of logs is somebody's house. */
  tree (p) {
    for (let y = p.y; y <= p.y + 7; y++) for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) if (this.flag(p.x + a, y, p.z + b) & LEAF) return true
    return false
  }

  /* All blocks of a kind near it, looked for again every few seconds: that costs more than everything else here. */
  all (kind) {
    const old = this.seen[kind], m = this.me
    if (old && this.age - old.at < (old.list.length ? 100 : 60) && far(old.from, m) < 8) return old.list
    const list = RARE.includes(kind) && this.near(kind) || ((this.ids[kind] || []).length ? this.bot.findBlocks({ matching: this.ids[kind], maxDistance: FARTHEST[kind], count: 96 }).map(p => ({ x: p.x, y: p.y, z: p.z })) : [])
    this.seen[kind] = { at: this.age, from: { ...m }, list }
    return list
  }

  /* Each piece of the world is looked through once, and again only when a block in it has changed. To search everything anew every second made it stand still while it ran. */
  near (kind) {
    const m = this.me, r = FARTHEST[kind], k = RARE.indexOf(kind), out = []
    for (let cx = m.x - r >> 4; cx <= m.x + r >> 4; cx++) for (let cz = m.z - r >> 4; cz <= m.z + r >> 4; cz++) {
      const col = this.bot.world.getColumn(cx, cz), key = cx + ',' + cz
      if (!col) continue
      if (!col.sections) return null
      let known = this.map.get(key); if (!known) this.map.set(key, known = [])
      for (let i = Math.max(0, m.y - r - this.low >> 4); i < col.sections.length && this.low + 16 * i <= m.y + r; i++) {
        for (const j of (known[i] ??= this.scan(col.sections[i]))[k] || NONE) {
          const x = 16 * cx + (j & 15), y = this.low + 16 * i + (j >> 8), z = 16 * cz + (j >> 4 & 15)
          if ((x - m.x) ** 2 + (y - m.y) ** 2 + (z - m.z) ** 2 <= r * r) out.push({ x, y, z })
        }
      }
    }
    return out
  }

  scan (section) {
    const box = section?.data, out = []
    if (!box || (box.palette ? !box.palette.some(s => this.rare[s]) : box.value !== undefined && !this.rare[box.value])) return NONE
    for (let j = 0; j < 4096; j++) { const k = this.rare[box.get(j)]; if (k) (out[k - 1] ??= []).push(j) }
    return out
  }

  is (kind, p) { this.flag(p.x, p.y, p.z); const b = this.R.blocksByStateId[this.state]; return !!b && this.ids[kind].includes(b.id) }
  nearest (kind) { let hit = null, d = 1e9; for (const p of this.all(kind)) { const e = far(this.me, p); if (e < d && this.is(kind, p)) { d = e; hit = p } } return hit && { ...hit, far: d } }

  /* May it dig this away under its own feet? Only leaves, and only when it can be seen that it lands on firm ground a few blocks down. */
  leafy (p) {
    if (!(this.flag(p.x, p.y, p.z) & LEAF)) return false
    let d = 1; while (d < 7 && this.open(p.x, p.y - d, p.z) && !((this.flag(p.x, p.y - d, p.z)) & LAVA) && !this.wet(p.x, p.y - d, p.z)) d++
    return d <= (this.me.hp > 10 ? 6 : 4) && this.floor(p.x, p.y - d, p.z)
  }

  find (what, skip = new Set()) {
    if (!KINDS[what]) return null
    let hit = null, d = 1e9
    for (const p of this.all(what)) {
      if (['dirt', 'sand'].includes(what) && p.y < this.me.y - 6) continue          // on a beach the nearest dirt lies deep in the rock: walking to a meadow is quicker
      const e = far(this.me, p) + (what === 'log' ? 2 * Math.max(0, p.y - this.me.y - 1) : 0) + (ROUND.some(([a, b, c]) => this.flag(p.x + a, p.y + b, p.z + c) & WATER) ? 16 : 0)          // in water it digs slowly, and what falls is washed away
      if (e < d && !skip.has(this.key(p)) && !(p.x === this.me.x && p.z === this.me.z) && this.is(what, p) && !this.holds(p) && !this.ours?.(p.x, p.y, p.z) && (what !== 'log' || this.tree(p) && (!this.only || this.kindOf(p) === this.only))) { d = e; hit = p }
    }
    return hit
  }

  /* Places to go on to when there is none near: straight on first, then to the sides, back last. For wood over the ground, for ore through it and down to where there is more. */
  further (what) {
    const m = this.me, out = []
    this.heading ??= Math.random() * 2 * Math.PI
    for (const turn of [0, .8, -.8, 1.6, -1.6, 2.4, -2.4, Math.PI]) {
      const a = this.heading + turn, x = Math.round(m.x + 40 * Math.cos(a)), z = Math.round(m.z + 40 * Math.sin(a)); let y = m.y
      if (what === 'log' || what === 'sand' || what === 'dirt') { y = Math.min(this.high - 1, m.y + 60); while (y > this.low && this.flag(x, y, z) & (OPEN | LEAF) && !this.wet(x, y, z)) y--; if (this.flag(x, y, z) & NOFLOOR || this.wet(x, y, z)) continue; y++ } else y = Math.max(this.low + 12, Math.min(m.y, Math.max(16, m.y - 20)))
      out.push({ x, y, z, a })
    }
    if (out[0]) this.heading = out[0].a
    return out
  }

  /* What lies on the ground and is worth a few steps. Twice for each thing, then it stays there. */
  loot () {
    let hit = null, d = 7
    for (const e of Object.values(this.bot.entities)) {
      if (e.name !== 'item' || this.tried.get(e.id) >= 2) continue
      const what = e.getDroppedItem?.()?.name, c = this.cell(e.position), f = far(this.me, c)
      if (what && f < d && !/_leaves$|_sapling$|seeds$/.test(what) && !this.wet(c.x, c.y, c.z)) { d = f; hit = { ...c, id: e.id } }
    }
    if (hit) this.tried.set(hit.id, (this.tried.get(hit.id) || 0) + 1)
    return hit
  }

  /* Something of that kind on the ground close by. */
  lying (what) { for (const e of Object.values(this.bot.entities)) if (e.name === 'item' && plain(e.getDroppedItem?.()?.name || '') === what && far(this.me, this.cell(e.position)) < 8) return this.cell(e.position); return null }

  // ---- the bag -----------------------------------------------------------
  items () { return this.bot.inventory.items() }
  get left () { return this.count().left }
  get bag () { return this.count().bag }
  count () {
    if (this.counted === this.age && this.sum) return this.sum
    const bag = {}, left = {}, one = {}
    for (const i of this.items()) {
      const pick = PICKS.findIndex(re => re.test(i.name)), name = pick < 0 ? plain(i.name) : ANY[pick]
      one[i.name] = (one[i.name] || 0) + i.count
      if (name === 'planks' || name === 'wool') bag[name] = Math.max(bag[name] || 0, one[i.name])          // of one kind: the game's own recipes mix boards, this library's do not, and a bed takes one colour
      else bag[name] = (bag[name] || 0) + i.count
      if (MEALS.test(i.name)) bag.bread = (bag.bread || 0) + i.count          // what the reflexes eat
      if (pick >= 0 && /^iron_/.test(i.name)) bag[i.name] = (bag[i.name] || 0) + i.count
      if (i.maxDurability) left[name] = Math.max(left[name] || 0, i.maxDurability - (i.durabilityUsed || 0))
    }
    this.counted = this.age; this.one = one
    return this.sum = { bag, left }
  }

  stock (what) { return this.items().reduce((n, i) => n + (plain(i.name) === what ? i.count : 0), 0) }          // of all colours and woods together
  tool () { return best({ ...this.bag, left: this.left }, ANY) }
  free () { return this.bot.inventory.emptySlotCount() }
  rank () { return { stone_pickaxe: 2, wooden_pickaxe: 1 }[this.tool()] || 0 }
  item (what) { const same = this.items().filter(i => i.name === what).sort((a, b) => b.count - a.count)[0]; if (same) return same; const l = this.items().filter(i => plain(i.name) === what || what === 'bread' && MEALS.test(i.name)); return l.sort((a, b) => RAW.test(a.name) - RAW.test(b.name) || b.count - a.count)[0] }
  blade () { const rank = i => ['wooden', 'golden', 'stone', 'copper', 'iron', 'diamond', 'netherite'].indexOf(i.name.split('_')[0]) + 10 * /sword/.test(i.name); return this.items().filter(i => /_(sword|axe)$/.test(i.name)).sort((x, y) => rank(y) - rank(x))[0] }

  /* Every click in the bag asks the game for all of it afterwards (that is what the wrong number does), and goes on with what it says. The library guesses what a click did,
     and then waits without an end for an answer that does not always come. */
  answer (event, seconds = 3) {
    return new Promise((resolve, reject) => {
      const b = this.bot, off = f => { clearTimeout(late); b.removeListener(event, yes); f() }, yes = x => off(() => resolve(x)), late = setTimeout(() => off(() => reject(new Error('the game did not answer'))), seconds * 1000)
      b.on(event, yes)
    })
  }

  async click (slot, button = 0, mode = 0) {
    const b = this.bot, win = b.currentWindow || b.inventory, back = this.answer(`setWindowItems:${win.id}`)
    b._client.write('window_click', { windowId: win.id, stateId: -1, slot, mouseButton: button, mode, changedSlots: [], cursorItem: undefined })
    await back
    return win
  }

  /* A block is gone when the game says so. The library decides that by its own clock: on a busy PC the world runs slower than that, the block is still there, and it would walk against it for good. */
  async break (block, still) {
    const b = this.bot, tell = status => b._client.write('block_dig', { status, location: block.position, face: 1, sequence: b._nextSequence() }), nap = ms => new Promise(resolve => setTimeout(resolve, ms))
    for (let i = 0; i < 10 && !b.entity.onGround && !b.entity.isInWater; i++) await nap(50)              // off the ground it takes five times as long
    await b.lookAt(block.position.offset(.5, .5, .5), true)
    if (!still()) throw new Error('something else first')
    let gone = false, hand
    const event = `blockUpdate:${block.position}`, look = (old, now) => { if (!now || now.type !== block.type) gone = true }, takes = b.digTime(block) * this.slow + 50, start = Date.now(), high = b.entity.isInWater && !b.entity.onGround ? b.entity.position.y : 0, at = { x: Math.floor(b.entity.position.x) + .5, z: Math.floor(b.entity.position.z) + .5 }
    const float = () => {          // swimming, it would sink out of reach, and running water carries it off
      if (high) b.setControlState('jump', b.entity.position.y < high)
      if (!b.entity.isInWater) return
      const x = at.x - b.entity.position.x, z = at.z - b.entity.position.z, off = Math.hypot(x, z) > .25
      if (off) b.look(Math.atan2(-x, -z), 0, true)
      b.setControlState('forward', off)
    }
    b.on(event, look)
    try {
      tell(0); b.swingArm(); hand = setInterval(() => b.swingArm(), 300)
      while (!gone && still() && Date.now() - start < takes) { float(); await nap(Math.min(25, takes)) }
      if (!gone && still()) { tell(2); const end = Date.now() + 600 + takes; while (!gone && still() && Date.now() < end) { float(); await nap(10) } }
      if (!gone) { tell(1); if (!still()) throw new Error('something else first'); this.sour.set(this.key(block.position), this.age); throw new Error('the block stayed') }
    } finally { clearInterval(hand); b.removeListener(event, look); if (still()) { b.setControlState('jump', false); b.setControlState('forward', false) } }
  }

  async hold (item) {
    if (!item) return
    const b = this.bot, bar = b.QUICK_BAR_START
    if (item.slot >= bar && item.slot < bar + 9) return b.setQuickBarSlot(item.slot - bar)
    let to = [0, 1, 2, 3, 4, 5, 6, 7, 8].find(i => !b.inventory.slots[bar + i])
    if (to === undefined) to = [8, 7, 6, 5, 4, 3, 2, 1, 0].find(i => !/_(pickaxe|sword|axe|shovel)$/.test(b.inventory.slots[bar + i].name)) ?? 8
    await this.click(item.slot, to, 2)               // the number key over that place
    b.setQuickBarSlot(to)
  }

  /* Back out of the squares and off the pointer, whatever is left there. */
  async tidy (win, squares) {
    for (let i = 1; i <= squares; i++) if (win.slots[i]) await this.click(i, 0, 1)
    if (win.selectedItem) { for (let i = win.inventoryStart; i < win.inventoryEnd; i++) if (!win.slots[i]) { await this.click(i); break } }
  }

  async make (recipe, table, still) {
    const b = this.bot, wide = table ? 3 : 2, squares = wide * wide, want = []
    let win = b.inventory
    if (table) { const opened = this.answer('windowOpen'); opened.catch(() => {}); await b.activateBlock(table); win = await opened }
    try {
      if (table && !String(win.type).startsWith('minecraft:crafting')) throw new Error('that is no table')
      await this.tidy(win, squares)
      ;(recipe.inShape || []).forEach((row, y) => row.forEach((x, i) => { if (x.id !== -1) want.push({ at: 1 + i + wide * y, id: x.id }) }))
      for (const x of recipe.ingredients || []) for (let at = 1; at <= squares; at++) if (!want.some(w => w.at === at)) { want.push({ at, id: x.id }); break }
      while (want.length) {
        const id = want[0].id; let from = win.inventoryStart
        while (from < win.inventoryEnd && win.slots[from]?.type !== id) from++
        if (from >= win.inventoryEnd) throw new Error('the material is not there')
        await this.click(from)
        while (win.selectedItem) {
          const next = want.findIndex(w => w.id === id)
          if (!still()) throw new Error('something else first')
          await (next < 0 ? this.click(from) : this.click(want.splice(next, 1)[0].at, 1))
          if (next < 0) break
        }
      }
      if (win.slots[0]?.type !== recipe.result.id) throw new Error('the game makes nothing of it')
      await this.click(0, 0, 1)
      if (win.slots[1] || win.slots[0]) throw new Error('the bag is full')
    } finally {
      await this.tidy(win, squares).catch(() => {})
      if (table) b.closeWindow(win)
    }
  }

  /* The quickest thing in the bag for this block, but only something that gets it out. */
  fit (block) {
    let hit = null, t = block.digTime(null, false, false, false, [], {})
    if (!block.canHarvest(null)) t = 1e9
    for (const i of this.items()) if (/_(pickaxe|axe|shovel)$/.test(i.name) && block.canHarvest(i.type)) { const d = block.digTime(i.type, false, false, false, [], {}); if (d < t - 50) { t = d; hit = i } }
    return { item: hit, takes: Math.ceil(t >= 1e9 ? block.digTime(null, false, false, false, [], {}) / 50 : t / 50) }
  }

  // ---- others --------------------------------------------------------------
  get him () {
    let hit = null, d = 1e9
    for (const p of Object.values(this.bot.players)) if (p.entity && p.username !== this.bot.username) { const c = this.cell(p.entity.position), e = far(this.me, c); if (e < d) { d = e; hit = { ...c, hp: 20 } } }
    return hit || { x: this.me.x + 1e5, y: this.me.y, z: this.me.z, hp: 0, gone: true }
  }

  sees (a, b) {
    const n = Math.ceil(far(a, b) * 3), up = 1.6
    for (let i = 1; i < n; i++) { const k = i / n; if (!this.open(Math.floor(a.x + .5 + (b.x - a.x) * k), Math.floor(a.y + up + (b.y - a.y) * k), Math.floor(a.z + .5 + (b.z - a.z) * k))) return false }
    return true
  }

  /* How many of the next steps are one straight run: open, dry ground for both shoulders all the way, with nobody near it who bites. Straight ahead it may go up and down by one, as players run over hills. */
  run (todo, shun = []) {
    const m = this.me; let n = 0
    for (let i = 1, y = todo[0]?.to?.y; i < Math.min(todo.length, 10) && todo[i - 1].do === 'step' && todo[i].do === 'step' && Math.abs(todo[i].to.y - y) <= 1; y = todo[i++].to.y) if (todo[i].to.y >= y && this.clear(m, todo[i].to, shun)) n = i
    return n
  }

  /* From the middle of one cell to the middle of another without stopping. */
  clear (a, b, shun = []) {
    const dx = b.x - a.x, dz = b.z - a.z, long = Math.hypot(dx, dz), n = Math.ceil(long * 4), ahead = !dx || !dz, seen = new Set(); let y = a.y
    if (long > 12 || !long || !ahead && b.y !== y) return false
    for (let i = 0; i <= n; i++) for (const side of [-.4, .4]) {
      const x = Math.floor(a.x + .5 + dx * i / n - dz / long * side), z = Math.floor(a.z + .5 + dz * i / n + dx / long * side), k = x + ',' + z
      if (seen.has(k)) continue
      seen.add(k)
      if (ahead && !this.open(x, y, z) && this.open(x, y + 2, z) && this.open(x - Math.sign(dx), y + 2, z - Math.sign(dz))) y++          // up: room over the head on both sides of the edge
      else if (ahead && this.open(x, y - 1, z) && this.open(x, y + 1, z)) y--
      if (!this.floor(x, y - 1, z) || !this.open(x, y, z) || this.flag(x, y, z) & DOOR || !this.open(x, y + 1, z) || this.wet(x, y, z) || this.holds({ x, y, z }) || AROUND.some(([p, q]) => (this.flag(x + p, y - 1, z + q) | this.flag(x + p, y, z + q)) & LAVA) || this.falls(x, y, z) || shun.some(s => Math.hypot(s.x - x, s.y - y, s.z - z) < s.r)) return false
    }
    return y === b.y
  }

  ways (p, archer) {
    const out = []
    for (const [a, b] of SIDES) {
      const x = p.x + a, z = p.z + b
      let y = p.y, drop = 0
      if (!this.open(x, y, z)) { if (!this.floor(x, y, z) || !this.open(p.x, p.y + 2, p.z)) continue; y++ }
      if (!this.open(x, y, z) || !this.open(x, y + 1, z)) continue
      while (y > this.low && !this.wet(x, y, z) && this.open(x, y - 1, z)) { y--; drop++ }
      if (!this.wet(x, y, z) && !this.floor(x, y - 1, z)) continue
      const f = this.flag(x, y, z), c = { x, y, z, drop, lava: ((f | this.flag(x, y + 1, z)) & LAVA) > 0, water: (f & WATER) > 0, loose: this.falls(x, y, z) }
      c.seen = !!archer && this.sees(archer, c); out.push(c)
    }
    if (this.flag(p.x, p.y + 1, p.z) & WATER && this.open(p.x, p.y + 2, p.z)) out.push({ x: p.x, y: p.y + 1, z: p.z, drop: 0, lava: false, water: true, loose: false, seen: false, up: true })
    return out
  }

  falls (x, y, z) { return Object.values(this.bot.entities).some(e => e.name === 'falling_block' && Math.floor(e.position.x) === x && Math.floor(e.position.z) === z && e.position.y > y) }

  out (from, m) {
    const seen = new Set([this.key(from)]); let edge = [from], best = 0
    for (let k = 0; k < 7 && edge.length; k++) {
      const more = []
      for (const c of edge) {
        const d = far(c, m)
        if (d < 2.4) continue
        best = Math.max(best, d - k / 5)
        for (const w of this.ways(c)) if (!w.lava && !w.water && w.drop <= 3 && !seen.has(this.key(w))) { seen.add(this.key(w)); more.push(w) }
      }
      edge = more
    }
    return best
  }

  night () { const t = this.bot.time.timeOfDay ?? 0; return t >= 13000 && t < 23000 }

  look () {
    const m = this.place(), b = this.bot, here = this.flag(m.x, m.y, m.z), head = this.flag(m.x, m.y + 1, m.z), tool = this.tool(), sky = this.sky(m.x, m.y + 2, m.z), mobs = []
    for (const e of Object.values(b.entities)) {
      const name = MOBS[e.name]
      if (!name) continue
      const c = this.cell(e.position), d = far(m, c)
      if (d < 32) mobs.push({ id: e.id, name, ...c, far: d, sees: d < 16 && this.sees(c, m) })
    }
    const archer = mobs.find(x => x.name === 'skeleton' && x.sees), ways = this.ways(m, archer), hiss = mobs.find(x => x.name === 'creeper' && x.far < 6)
    if (hiss) for (const w of ways) w.out = this.out(w, hiss)
    const at = new this.Vec3(m.x, m.y, m.z), lamp = b.world.getBlockLight(at) ?? 0, day = b.world.getSkyLight(at) ?? 15, table = this.nearest('crafting_table')
    return {
      me: { x: m.x, y: m.y, z: m.z, hp: m.hp, food: m.food, air: m.air, wet: (head & WATER) > 0, lava: ((here | head) & LAVA) > 0, fire: m.fire }, ways, mobs, sky, night: this.night(), light: Math.max(lamp, day - (this.night() ? 11 : 0)),
      open: this.round(m),
      above: this.falls(m.x, m.y, m.z), water: here & WATER ? null : this.nearest('water'), bag: this.bag, tool: tool ? { name: tool, left: this.left[tool] } : null, free: this.free(), table, him: this.him
    }
  }

  // ---- ways ------------------------------------------------------------------
  /* The way there as single steps and digs. Farther than it can think ahead, it is the best first part of one, marked as such. */
  route (to, shun = [], fast = false) {
    const [EASY, UP, DOWN, FALL] = fast ? [8, 12, 13, 8] : [14, 7, 7, 0]          // running, what counts is time: a step up or down takes as long as three on flat ground, so it goes round a pit
    const goal = to.touch || to.near, rank = this.rank(), m = this.me, S = 256, id = (x, y, z) => (x - m.x + 128) + S * ((z - m.z + 128) + S * (y - m.y + 128))
    const there = to.touch ? (x, y, z) => Math.abs(x - goal.x) + Math.abs(z - goal.z) === 1 && goal.y - y >= -1 && goal.y - y <= 2 && (goal.y >= y || this.open(goal.x, y, goal.z)) && (goal.y <= y + 1 || this.open(x, y + 2, z)) : to.ok || ((x, y, z) => Math.hypot(x - goal.x, y - goal.y, z - goal.z) <= to.within)
    const memo = new Map()
    const dig = (x, y, z) => {
      const k = id(x, y, z), old = memo.get(k)
      if (old !== undefined) return old
      const f = this.flag(x, y, z), h = this.hard[this.state]
      const n = f & LAVA ? 1e6 : f & OPEN ? 0 : f & DOOR ? 5 : to.clean || !this.may(x, y, z) || this.holds({ x, y, z }) || this.flag(x, y + 1, z) & FALLS || this.sour.size && this.age - this.sour.get(this.key({ x, y, z })) < 1200 ? 1e6 : 3 + (f & ROCKY ? rank ? h * 15 / rank : h * 100 : h * 30) + (ROUND.some(([a, b, c]) => this.flag(x + a, y + b, z + c) & WATER) ? 25 : 0)          // it would let the water in
      memo.set(k, n); return n
    }
    const bad = (x, y, z) => (this.holds({ x, y, z }) || this.holds({ x, y: y + 1, z }) ? 1e6 : 0) + (shun.some(s => Math.hypot(s.x - x, s.y - y, s.z - z) < s.r) ? 200 : 0)
    const guess = (x, y, z) => EASY * (Math.max(0, Math.abs(x - goal.x) + Math.abs(z - goal.z) - 1) + Math.max(0, Math.abs(y - goal.y) - 2))
    const heap = [], cost = new Map(), from = new Map(), at = new Map()
    const push = (f, i) => { let k = heap.length; heap.push([f, i]); while (k) { const q = k - 1 >> 1; if (heap[q][0] <= f) break; heap[k] = heap[q]; k = q } heap[k] = [f, i] }
    const pop = () => { const best = heap[0], last = heap.pop(); if (heap.length) { let k = 0; for (;;) { let q = 2 * k + 1; if (q >= heap.length) break; if (q + 1 < heap.length && heap[q + 1][0] < heap[q][0]) q++; if (heap[q][0] >= last[0]) break; heap[k] = heap[q]; k = q } heap[k] = last } return best }
    const start = id(m.x, m.y, m.z), first = guess(m.x, m.y, m.z); let near = start, close = first
    cost.set(start, 0); at.set(start, { x: m.x, y: m.y, z: m.z }); push(first, start)
    for (let seen = 0; heap.length && seen < (to.clean ? 2500 : 7000); seen++) {
      const [f, i] = pop(), { x, y, z } = at.get(i), g = cost.get(i), h = guess(x, y, z)
      if (f > g + h + 1e-3) continue
      if (there(x, y, z)) return this.steps(i, start, from, at)
      if (h < close) { close = h; near = i }
      const reach = (a, b, c, price) => { if (price >= 1e6 || Math.abs(a - m.x) > 120 || Math.abs(c - m.z) > 120 || Math.abs(b - m.y) > 120) return; const j = id(a, b, c), n = g + price; if (!(n >= cost.get(j) - 1e-3)) { cost.set(j, n); from.set(j, i); at.set(j, { x: a, y: b, z: c }); push(n + guess(a, b, c), j) } }
      const slow = (this.flag(x, y + 1, z) & WATER ? 5 : 1) * (this.flag(x, y, z) & WATER && !this.floor(x, y - 1, z) ? 5 : 1)          // digging with the head under water, or without ground under its feet
      for (const [a, b] of SIDES) {
        const p = x + a, q = z + b, wet = this.flag(p, y, q) & WATER ? this.flag(p, y + 1, q) & WATER ? 45 : 10 : 0, flat = slow * (dig(p, y, q) + dig(p, y + 1, q))
        if (this.floor(p, y - 1, q) || wet) reach(p, y, q, 5 + wet + flat + bad(p, y, q))
        if (this.floor(p, y, q)) reach(p, y + 1, q, UP + dig(x, y + 2, z) + dig(p, y + 1, q) + dig(p, y + 2, q) + bad(p, y + 1, q))
        if (this.floor(p, y - 2, q) && !wet) reach(p, y - 1, q, DOWN + flat + dig(p, y - 1, q) + bad(p, y - 1, q))
        if (flat === 0 && !wet) { let d = 0; while (d < 5 && this.open(p, y - d - 1, q) && !this.wet(p, y - d, q)) d++; if (d > 1 && (d <= 3 || this.flag(p, y - d, q) & WATER) && (this.floor(p, y - d - 1, q) || this.flag(p, y - d, q) & WATER)) reach(p, y - d, q, 6 + 2 * d + FALL + bad(p, y - d, q)) }
      }
      if (this.flag(x, y - 1, z) & LEAF) {          // out of a treetop: straight down through leaves, where it is seen what it lands on. Six blocks cost a heart and a half
        let d = 1; while (d < (m.hp > 10 ? 6 : 4) && this.open(x, y - d - 1, z) && !this.wet(x, y - d - 1, z)) d++
        if (this.floor(x, y - d - 1, z)) reach(x, y - d, z, 6 + 2 * d + 40 * Math.max(0, d - 3) + dig(x, y - 1, z) + bad(x, y - d, z))
      }
    }
    if (near === start || first - close < EASY * 5) return null
    const way = this.steps(near, start, from, at); way.part = true
    return way
  }

  steps (i, start, from, at) {
    const cells = [], out = [], gone = new Set(); let p = at.get(start)
    for (; i !== start; i = from.get(i)) cells.unshift(at.get(i))
    let c; const clear = (x, y, z, stair) => { const k = `${x},${y},${z}`; if (this.flag(x, y, z) & DOOR) { if (y === c.y && !this.open(x, y, z)) out.push({ do: 'door', at: { x, y, z } }) } else if (!this.open(x, y, z) && !gone.has(k)) { gone.add(k); out.push({ do: 'dig', at: { x, y, z }, ...(stair && { stair }) }) } }
    for (c of cells) {
      if (c.y > p.y) clear(p.x, p.y + 2, p.z, true)
      for (let y = Math.max(c.y, p.y) + 1; y >= c.y; y--) clear(c.x, y, c.z)
      out.push({ do: 'step', to: c }); p = c
    }
    return out
  }

  // ---- what can be done ------------------------------------------------------
  begin (a) {
    const b = this.bot, m = this.me, call = { act: a, done: false, ok: false, why: '', takes: 0 }, old = this.call, no = (why, ok = false) => Object.assign(call, { done: true, ok, why }), vec = p => new this.Vec3(p.x, p.y, p.z)
    if (old && !old.done) this.cancel()
    if (a.do !== 'step') b.clearControlStates()
    this.call = call; this.ends = 0
    const before = this.last, still = () => this.call === call
    const run = f => { this.last = (async () => { await Promise.race([before, new Promise(resolve => setTimeout(resolve, 3000))]); if (!still()) throw new Error('something else first'); await f() })().then(() => { call.done = call.ok = true; this.counted = -1 }, e => { this.counted = -1; no(String(e?.message || e).slice(0, 80)) }); return call }
    const near = p => b.entity.position.offset(0, 1.6, 0).distanceTo(vec(p).offset(.5, .5, .5)) <= 4.7
    if (a.do === 'step') {
      call.to = a.to.x === m.x && a.to.z === m.z && a.to.y <= m.y && [...Array(m.y - a.to.y).keys()].every(k => this.open(m.x, m.y - 1 - k, m.z)) ? a.to : this.ways(m).find(w => w.x === a.to.x && w.y === a.to.y && w.z === a.to.z) || (this.clear(m, a.to) ? a.to : undefined)
      return call.to ? (this.walk(call), call) : no('blocked')
    }
    if (a.do === 'dig') {
      const block = b.blockAt(vec(a.at))
      if (!block) return no('out of reach')
      if (this.open(a.at.x, a.at.y, a.at.z) && !a.told && (!a.house || this.flag(a.at.x, a.at.y, a.at.z) & FREE)) return no('', true)
      if (!near(a.at)) return no('out of reach')
      if (!(a.told || (a.house ? this.wild(a.at) || this.open(a.at.x, a.at.y, a.at.z) : this.may(a.at.x, a.at.y, a.at.z))) && !(/_log$/.test(block.name) && this.tree(a.at))) return no('it looks built')
      const { item, takes } = this.fit(block)
      call.takes = takes * this.slow * (this.flag(m.x, m.y + 1, m.z) & WATER ? 5 : 1) * (b.entity.isInWater && !b.entity.onGround ? 5 : 1)
      return run(async () => { await this.hold(item); if (this.call !== call) throw new Error('something else first'); await this.break(block, still); this.placed.delete(this.key(a.at)) })
    }
    if (a.do === 'place') {
      const item = this.item(a.what), own = a.what !== 'torch' && a.at.x === m.x && a.at.z === m.z && (a.at.y === m.y || a.at.y === m.y + 1)
      const side = this.side(a.at, a.what)
      if (!item || own || !side || !near(a.at)) return no('no room for it')
      const on = b.blockAt(vec(a.at).offset(...side))
      return run(async () => { await this.hold(item); if (this.call !== call) throw new Error('something else first'); if (a.head || a.what === 'door') { await b.lookAt(vec(a.head || a.at).offset(.5, 0, .5), true); await new Promise(resolve => setTimeout(resolve, 200)) } const low = USED.test(on.name); if (low) { b.setControlState('sneak', true); await new Promise(resolve => setTimeout(resolve, 150)) } try { await b.placeBlock(on, new this.Vec3(-side[0], -side[1], -side[2])) } finally { if (low) b.setControlState('sneak', false) } this.placed.add(this.key(a.at)); if (a.head) this.placed.add(this.key(a.head)); this.seen = {}; this.checked = 0 })
    }
    if (a.do === 'craft') {
      const near = this.nearest('crafting_table'), table = near && near.far < 4.5 ? b.blockAt(vec(near)) : null, kinds = this.items().filter(i => /_planks$/.test(i.name)).sort((x, y) => y.count - x.count)
      const logs = this.items().filter(i => /_log$/.test(i.name)), wood = a.what === 'planks' && (logs.find(i => i.name.replace('_log', '_planks') === kinds[0]?.name) || logs[0]), kin = re => this.items().filter(i => re.test(i.name)).sort((x, y) => y.count - x.count)[0]?.name, what = wood ? wood.name.replace('_log', '_planks') : a.what === 'door' ? kinds[0]?.name.replace('_planks', '_door') : a.what === 'bed' ? kin(/_wool$/)?.replace('_wool', '_bed') : a.what
      const id = this.R.itemsByName[what]?.id, recipe = id !== undefined && b.recipesFor(id, null, 1, table)[0]
      return recipe ? run(() => this.make(recipe, recipe.requiresTable ? table : null, still)) : no('the material is not there')
    }
    if (a.do === 'eat') { const item = this.item(a.what); return item ? run(async () => { await this.hold(item); await b.consume() }) : no('nothing to eat') }
    if (a.do === 'hit') {
      const e = b.entities[a.id], arm = this.blade()
      if (!e || !MOBS[e.name] || e.position.distanceTo(b.entity.position) > 3.4) return no('out of reach')          // only ever what attacks: never a player, never an animal
      this.ends = this.age + 13                       // sooner, a blow does next to nothing
      this.hold(arm).then(() => { if (this.call === call) { b.lookAt(e.position.offset(0, e.height * .7, 0), true); b.attack(e) } }, () => {})
      return call
    }
    if (a.do === 'give' || a.do === 'drop') {
      const him = this.him, all = this.items().filter(i => plain(i.name) === a.what); let n = Math.min(a.do === 'give' ? a.n || 1 : 64, all.reduce((s, i) => s + i.count, 0))
      if (!n || a.do === 'give' && far(m, him) > 4.5) return no('he is not here')
      return run(async () => {
        const nap = ms => new Promise(resolve => setTimeout(resolve, ms))
        if (a.do === 'give') { await b.lookAt(new this.Vec3(him.x + .5, him.y + 1, him.z + .5), true); await nap(150) }          // the game has to know first where it looks
        for (const i of all) { const k = Math.min(n, i.count); if (k === i.count) await this.click(i.slot, 1, 4); else for (let j = 0; j < k; j++) await this.click(i.slot, 0, 4); n -= k }
        if (a.do !== 'give') return
        let seen = false
        for (let i = 0; i < 45 && still(); i++) { await nap(100); this.lies = this.lying(a.what); seen ||= !!this.lies; if (!this.lies && (seen || i > 25)) break }          // nobody can pick up what was thrown for the first two seconds
      })
    }
    const act = this.more?.(a, call, { run, no, near, still })
    if (act) return act
    this.ends = this.age + 10
    return call
  }

  cancel () { this.call = null; this.bot.clearControlStates() }

  /* One step: towards the middle of that cell, with a jump where it goes up. Between two steps it does not stop. */
  walk (call) {
    const b = this.bot, e = b.entity, p = e.position, { x, y, z, up } = call.to, stuck = this.age < this.unstick && !up, dx = (stuck ? Math.floor(p.x) : x) + .5 - p.x, dz = (stuck ? Math.floor(p.z) : z) + .5 - p.z, off = Math.hypot(dx, dz)
    if (stuck) { b.setControlState('jump', false); b.setControlState('sprint', false); if (off > .05) b.look(Math.atan2(-dx, -dz), 0, true); b.setControlState('forward', off > .05); return }          // first to the middle of where it stands
    if (off < (call.act.mid ? .15 : .32) && (e.isInWater ? Math.floor(p.y + .5) === y : e.onGround && Math.abs(p.y - y) < .7)) { call.done = call.ok = true; this.place(); return }
    if (off > .1) b.look(Math.atan2(-dx, -dz), 0, true)
    b.setControlState('forward', !up && off > .1)
    b.setControlState('sprint', !!call.act.fast && off > .7 && b.food > 6 && !e.isInWater)
    const fx = Math.floor(p.x + dx / off * 1.1), fz = Math.floor(p.z + dz / off * 1.1), fy = Math.floor(p.y + .1)
    const edge = off > 1.35 ? !this.open(fx, fy, fz) : y > p.y + .6          // on a long run: a block in front of its feet
    b.setControlState('jump', !!up || (e.isInWater ? y >= p.y - .4 : e.onGround && edge))
  }

  tick () {
    this.age++; this.col = null; this.place()
    if (this.dying && this.age >= this.dying) { this.dying = 0; this.deaths++; this.placed.clear(); setTimeout(() => { this.how = '' }, 2000) }
    const c = this.call
    if (!c) return
    if (c.done) { if (c.act.do === 'step') this.bot.clearControlStates(); return }
    if (c.act.do === 'step') this.walk(c)
    else if (this.ends && this.age >= this.ends) c.done = c.ok = true
  }

  // ---- what it tells -----------------------------------------------------------
  report () {
    const m = this.me, b = this.bot, clock = b.time.timeOfDay ?? 0, tool = this.tool(), him = this.him, mobs = []
    const spot = name => { const p = this.nearest(name); return p && p.far < 32 && { name, n: Math.min(96, this.all(name).length), far: Math.round(p.far), dir: compass(m, p) } }
    for (const e of Object.values(b.entities)) if (MOBS[e.name]) { const c = this.cell(e.position), d = far(m, c); if (d < 32) mobs.push({ name: MOBS[e.name], far: Math.round(d), dir: compass(m, c), sees: d < 16 && this.sees(c, m) }) }
    const bag = {}; for (const i of this.items()) { const n = plain(i.name); bag[n] = (bag[n] || 0) + i.count }
    const pick = tool && this.items().find(i => PICKS[ANY.indexOf(tool)].test(i.name))
    return {
      world: this.kind, day: Math.floor((b.time.age || 0) / 24000) + 1, clock: Math.floor((clock / 1000 + 6) % 24 * 60), dark: this.night() ? 0 : Math.round(((clock < 13000 ? 13000 : 37000) - clock) / TICKS / 60), light: b.world.getBlockLight(new this.Vec3(m.x, m.y, m.z)) ?? 0,
      me: { x: m.x, y: m.y, z: m.z, hp: Math.ceil(m.hp), food: m.food, air: Math.round(m.air), wet: (this.flag(m.x, m.y + 1, m.z) & WATER) > 0, fire: m.fire, hand: pick?.name || '', left: pick?.maxDurability ? Math.round(100 * (1 - (pick.durabilityUsed || 0) / pick.maxDurability)) : 0 },
      him: him.gone ? { far: 999, dir: '', hp: 0 } : { far: Math.round(far(m, him)), dir: compass(m, him), hp: him.hp }, bag, free: this.free(),
      blocks: ['iron_ore', 'coal_ore', 'log', 'lava', 'water', 'crafting_table'].map(spot).filter(Boolean).sort((a, c) => a.far - c.far), mobs: mobs.sort((a, c) => a.far - c.far).slice(0, 12)
    }
  }
}

module.exports = { Real, HOME, plain, MOBS }
