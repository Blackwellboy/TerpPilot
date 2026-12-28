'use strict'
/* The first evening together, in a real Minecraft server on this PC, with a second player in the place of the user. He asks once, "get us ready for the night", and otherwise only stands about,
   goes into the house when he is told that it is there, and to bed. What counts is what he has, what he sees and whether both live the next morning.
     lab/mate_real.js --him night     the whole evening with one request
     lab/mate_real.js --him skills    furnace, his chest and its own, meat, and then it guards him outside in the dark: lab/mate_skills.js does that with what is here */
const path = require('path'), { spawn } = require('child_process'), { createRequire } = require('module')
const word = (n, or) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : or }, sleep = ms => new Promise(resolve => setTimeout(resolve, ms)), t0 = Date.now()
const from = createRequire(path.resolve(word('parts'), 'x.js')), mineflayer = from('mineflayer'), { pathfinder, Movements, goals } = from('mineflayer-pathfinder'), { Vec3 } = from('vec3')
const until = async (f, s) => { const end = Date.now() + s * 1000; while (Date.now() < end) { if (f()) return true; await sleep(100) } return !!f() }

class Evening {
  constructor () { this.id = 0; this.bad = 0; this.last = {}; this.said = [] }
  log (x) { console.log(`${Math.round((Date.now() - t0) / 1000)} s  ${x}`) }
  check (what, ok, more) { if (!ok) this.bad++; this.log(`${ok ? 'PASS' : 'FAIL'} ${what}${more === undefined ? '' : ': ' + JSON.stringify(more)}`) }
  async begin () {
    const him = this.him = mineflayer.createBot({ host: '127.0.0.1', port: Number(word('port')), username: 'Somebody', auth: 'offline', version: word('version'), viewDistance: 'short', hideErrors: true })
    await new Promise(resolve => him.once('spawn', resolve)); await him.waitForChunksToLoad(); await sleep(1500)
    him.loadPlugin(pathfinder); const how = new Movements(him); how.canDig = false; how.canOpenDoors = true; how.allow1by1towers = false; how.scafoldingBlocks = []; him.pathfinder.setMovements(how)
    for (let k = 0; k < 8 && him.entity; k++) { const b = him.blockAt(him.entity.position.offset(0, -.5, 0)); if (!/_leaves$/.test(b?.name)) break; await him.dig(b, true).catch(() => {}); await sleep(900) }          // the game sometimes starts him on a treetop: down from there, as anybody would
    him.on('death', () => this.log('he died')); him.on('error', () => {})
    const args = ['--port', word('port'), '--version', word('version'), '--parts', word('parts')], body = this.body = spawn(process.execPath, [path.join(__dirname, '../addons/mate/body/main.js'), ...args, '--trace'], { stdio: ['pipe', 'pipe', 'inherit'], windowsHide: true }); let told = 0; body.on('exit', c => { if (this.over_) return; console.log(`FAIL the body broke off: ${c}`); process.exit(1) })
    require('readline').createInterface({ input: body.stdout }).on('line', l => {
      const m = JSON.parse(l); if (m.t === 'state') { this.last = m; if (Date.now() - told > 20000) { told = Date.now(); this.log(`${m.me.x} ${m.me.y} ${m.me.z} hp ${m.me.hp}${m.dark ? `, ${m.dark} min to dark` : ', NIGHT'} | ${m.job?.do || '-'}: ${m.job?.now || '-'} | he: hp ${Math.round(him.health)}, ${m.him.far} m | ${JSON.stringify(m.bag)}`) } }
      if (m.t === 'event') { this.said.push(m); this.log(JSON.stringify(m).slice(0, 400)); if (m.what === 'aside') this.go(new goals.GoalInvert(new goals.GoalNear(him.entity.position.x, him.entity.position.y, him.entity.position.z, 6)), 12) } })
    setInterval(() => { const now = him.entity?.isInWater && !him.pathfinder.isMoving(); if (now !== this.wet) { this.wet = now; him.setControlState('jump', !!now) } }, 100).unref()
    if (!await until(() => him.players.TerpPilot?.entity && this.last.t, 60)) throw new Error('it did not come into the world')
  }
  mate () { return this.him.players.TerpPilot?.entity }
  far () { return this.mate() ? this.mate().position.distanceTo(this.him.entity.position) : 999 }
  send (m) { this.body.stdin.write(JSON.stringify({ t: 'goal', id: ++this.id, ...m }) + '\n'); return this.id }
  over () { return this.said.find(m => m.id === this.id && ['done', 'failed', 'died'].includes(m.is)) }
  async ask (m, s) { this.send(m); await until(() => this.over(), s); return this.over() || { is: 'nothing in time' } }
  count (name) { return this.him.inventory.items().filter(i => name instanceof RegExp ? name.test(i.name) : i.name === name).reduce((s, i) => s + i.count, 0) }
  clock () { return this.him.time.timeOfDay }
  dark () { const t = this.clock(); return t >= 13000 && t < 23000 }
  block (re, r = 24) { return this.him.findBlock({ matching: b => re.test(b.name), maxDistance: r }) }
  async go (goal, s) { this.him.pathfinder.setGoal(goal); const end = Date.now() + s * 1000; while (Date.now() < end && !goal.isEnd(this.him.entity.position.floored())) await sleep(200); this.him.pathfinder.setGoal(null); return goal.isEnd(this.him.entity.position.floored()) }
  /* In through a door as people do: in front of it, open it, two steps, shut it behind him. It was hung from inside, so it faces out. */
  async enter (at) {
    const him = this.him, d = him.blockAt(at), [x, z] = { north: [0, -1], south: [0, 1], west: [-1, 0], east: [1, 0] }[d.getProperties().facing], open = () => him.blockAt(at)?.getProperties().open === true
    if (!await this.go(new goals.GoalBlock(at.x + x, at.y, at.z + z), 60)) return false
    if (!open()) { await him.activateBlock(him.blockAt(at)); await until(open, 2) }
    await him.lookAt(at.offset(.5 - 2 * x, 1.6, .5 - 2 * z), true); him.setControlState('forward', true)
    const inside = await until(() => (him.entity.position.x - at.x - .5) * x + (him.entity.position.z - at.z - .5) * z < -1, 4); him.setControlState('forward', false); await sleep(1200)
    if (open()) { await him.activateBlock(him.blockAt(at)); await sleep(500) }
    return inside
  }
  /* Is he where nothing can walk in? Every cell he could get to from here without opening a door. */
  closed () {
    const p = this.him.entity.position.floored(), seen = new Set([String(p)]); let edge = [p]
    while (edge.length) { const c = edge.pop(); for (const [a, b, d] of [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]]) { const q = c.offset(a, b, d), k = String(q), bl = this.him.blockAt(q); if (seen.has(k) || !bl || bl.boundingBox === 'block' && !/_bed$/.test(bl.name) && !(/_door$/.test(bl.name) && bl.getProperties().open === true)) continue; seen.add(k); if (seen.size > 60) return 0; edge.push(q) } }
    return seen.size
  }
  async end () { this.over_ = true; this.body.stdin.end(); await sleep(500); this.him.end(); console.log(this.bad ? `${this.bad} FAILED` : 'all good'); setTimeout(() => process.exit(this.bad ? 1 : 0), 500) }
}

async function night () {
  const e = new Evening(); await e.begin(); const him = e.him, start = e.clock()
  e.send({ do: 'night' }); const stage = what => e.said.find(m => m.is === 'stage' && m.what === what)
  await until(() => stage('ready') || e.over(), 780); const ready = stage('ready')
  e.check('the house is there before it is dark', ready && !e.dark(), { asked: start, now: e.clock(), why: e.over()?.why })
  const door = e.block(/_door$/, 40); let inside = false
  if (door) {                    // he walks to it as people do: to the door, opens it, goes in
    const low = door.getProperties().half === 'upper' ? door.position.offset(0, -1, 0) : door.position; e.log(`he goes to the door at ${low}`)
    for (let k = 0; k < 4 && !inside; k++) { const through = await e.enter(low); inside = through && e.closed(); if (!inside) await sleep(1500) }
  }
  e.check('he can get in, and nothing else can', inside, { cells: inside, at: String(him.entity.position.floored()), door: door && String(door.position) })
  await until(() => e.over() || e.clock() > 13000, 400)
  const got = { sword: e.count('iron_sword'), pickaxe: e.count('iron_pickaxe'), food: e.count(/^(cooked_|bread|apple)/) }
  e.check('he has iron tools and food', got.sword && got.pickaxe && got.food, got)
  const has = { sword: e.last.bag.iron_sword, pickaxe: e.last.bag.iron_pickaxe, food: e.last.bag.food }; e.check('and so has it', has.sword && has.pickaxe && has.food, has)
  await until(() => e.clock() > 12560, 400); let slept = false
  const beds = him.findBlocks({ matching: b => /_bed$/.test(b.name), maxDistance: 8, count: 8 }).map(p => him.blockAt(p)); e.log(`${beds.length / 2} beds`)
  for (let k = 0; k < 40 && !slept && beds.length; k++) { for (const b of beds) { try { await him.sleep(him.blockAt(b.position)); slept = true; break } catch (x) { e.log('he: ' + x.message) } } if (!slept) await sleep(4000) }
  if (slept) e.log('he lies in bed')
  const passed = await until(() => e.clock() < 1000 || e.clock() >= 23400, slept && beds.length > 3 ? 90 : 700)
  e.check('the night is over and both live', passed && him.health > 0 && !e.said.some(m => m.is === 'died'), { clock: e.clock(), slept, he: him.health, it: e.last.me.hp })
  await sleep(1500); await e.end()
}

if (require.main === module) { setTimeout(() => { console.log('took too long'); process.exit(2) }, 1500000).unref(); night().catch(x => { console.log('FAIL', x.stack); process.exit(1) }) }
module.exports = { Evening, until, sleep, goals, Vec3 }
