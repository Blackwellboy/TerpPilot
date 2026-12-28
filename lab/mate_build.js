'use strict'
/* Building in a real Minecraft server on this PC, with a second player in the place of the user who looks where he means, stands in the way and changes his mind. Which blocks have to stand where is worked out here,
   from where he stood and looked, never taken from the body's plan. It is counted twice: as the server shows it to him, and at the end from the world the server saved.
     lab/mate_real.js --him build --jobs wall,bridge,house    a wall with him on it and "higher", a bridge over water, a house after "not there"
     ... --jobs hut,copy,raze,roof                             a hut, the same once more over there, the first one torn down, and another roof on the second
     node lab/mate_build.js --count WORLD --plan FILE --parts node_modules     only the count, from the saved world. FILE is what --plan wrote */
const fs = require('fs'), path = require('path'), zlib = require('zlib'), { createRequire } = require('module')
const word = (n, or) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : or }
const PLAN = word('plan', 'mate_build.json'), key = (x, y, z) => `${x},${y},${z}`, cells = k => k.split(',').map(Number)
const AIR = /^(air|cave_air|void_air|water|lava|short_grass|tall_grass|fern|large_fern|.*_tulip|dandelion|poppy|.*bush|cornflower|allium|azure_bluet|oxeye_daisy|snow|seagrass|tall_seagrass|kelp.*|leaf_litter|wildflowers|vine|sugar_cane)$/
const like = (name, of) => of === 'door' ? /_door$/.test(name) : of === 'air' ? AIR.test(name) : of === 'planks' ? /_planks$/.test(name) : name === of

/* right, wrong and missing for one job. at(k): the block that stands there now. A block nobody asked for is wrong when there was none before. One under the lowest layer of the plan is its footing. */
function count (job, at) {
  const want = new Map(job.want), low = new Map(), r = { right: 0, missing: 0, wrong: 0, footing: 0 }, odd = []
  for (const [k, of] of want) { const [x, y, z] = cells(k); if (of !== 'air') low.set(x + ',' + z, Math.min(y, low.get(x + ',' + z) ?? 999)); if (like(at(k), of)) r.right++; else { r.missing++; odd.push(`${k} ${of}: ${at(k)}`) } }
  for (const [k, was] of job.before) {
    const [x, y, z] = cells(k), now = at(k), first = low.get(x + ',' + z)
    if (want.has(k) || AIR.test(now) || !AIR.test(was) || /_door$/.test(now) && want.get(key(x, y - 1, z)) === 'door') continue
    if (y < first && y >= first - 4) r.footing++; else { r.wrong++; odd.push(`${k} ${now}, was ${was}`) }
  }
  return { ...r, odd: odd.slice(0, 12) }
}

/* The world as the server saved it: the name of the block in a cell. */
function saved (world) {
  const nbt = createRequire(path.resolve(word('parts'), 'x.js'))('prismarine-nbt'), chunks = new Map(), dir = path.join(world, 'dimensions/minecraft/overworld/region')
  const chunk = (cx, cz) => {
    const k = cx + ',' + cz; if (chunks.has(k)) return chunks.get(k)
    const f = fs.readFileSync(path.join(dir, `r.${cx >> 5}.${cz >> 5}.mca`)), i = 4 * ((cx & 31) + 32 * (cz & 31)), at = f.readUIntBE(i, 3) * 4096; let sections = null
    if (at) { const raw = f.subarray(at + 5, at + 4 + f.readUInt32BE(at)), d = nbt.parseUncompressed(f[at + 4] === 2 ? zlib.inflateSync(raw) : zlib.gunzipSync(raw)); sections = new Map(d.value.sections.value.value.map(s => [s.Y.value, s.block_states?.value])) }
    chunks.set(k, sections); return sections
  }
  return k => {
    const [x, y, z] = cells(k), s = chunk(x >> 4, z >> 4)?.get(y >> 4); if (!s) return 'unknown'
    const all = s.palette.value.value; let n = 0
    if (s.data) { const bits = Math.max(4, Math.ceil(Math.log2(all.length))), per = Math.floor(64 / bits), i = (y & 15) * 256 + (z & 15) * 16 + (x & 15), [hi, lo] = s.data.value[Math.floor(i / per)]; n = Number(((BigInt(hi >>> 0) << 32n | BigInt(lo >>> 0)) >> BigInt(i % per * bits)) & ((1n << BigInt(bits)) - 1n)) }
    return all[n].Name.value.replace('minecraft:', '')
  }
}

if (word('count')) {
  const at = saved(word('count')); let bad = 0
  for (const j of JSON.parse(fs.readFileSync(PLAN, 'utf8'))) { const { odd, ...r } = count(j, at); bad += r.wrong + r.missing; console.log(`THE SERVER SAVED ${j.name}: ${JSON.stringify(r)} after ${j.secs} s${odd.length ? ' ' + JSON.stringify(odd) : ''}`) }
  process.exit(bad ? 1 : 0)
}

const { Evening, until, sleep, goals, Vec3 } = require('./mate_night')

class Site extends Evening {
  name (x, y, z) { return this.him.blockAt(new Vec3(x, y, z))?.name || 'unknown' }
  firm (x, y, z) { const b = this.him.blockAt(new Vec3(x, y, z)); return !!b && b.boundingBox === 'block' && !/leaves|_log$/.test(b.name) }
  /* The height one stands at there, and whether there is room over it. */
  top (x, z, y) { for (let j = y + 6; j > y - 8; j--) if (this.firm(x, j, z)) return j + 1; return null }
  clear (x, y, z, n) { for (let j = y; j < y + n; j++) if (!AIR.test(this.name(x, j, z)) || /water|lava/.test(this.name(x, j, z))) return false; return true }
  feet () { return this.him.entity.position.floored() }
  /* He looks at the middle of the ground there, long enough to mean it. */
  async look (x, y, z) { await this.him.lookAt(new Vec3(x + .5, y, z + .5), true); await sleep(1500) }
  tell (m) { this.body.stdin.write(JSON.stringify({ t: 'tell', id: this.id, ...m }) + '\n') }
  /* What cannot be found near here: he walks on and looks again. */
  async seek (find, tries = 9) {
    for (let i = 0, a = 0; i < tries; i++) {
      const hit = find(); if (hit) { if (i && this.led === this.id) await until(() => this.mate()?.position.distanceTo(this.him.entity.position) < 12, 60); return hit }
      if (!i && (!this.id || this.over())) this.led = this.send({ do: 'follow' })          // "follow me": eighty blocks away it does not see him
      const p = this.feet(); await this.go(new goals.GoalNearXZ(p.x + Math.round(34 * Math.cos(a)), p.z + Math.round(34 * Math.sin(a)), 4), 40); if (Math.hypot(this.feet().x - p.x, this.feet().z - p.z) < 15) a += 1.3; await sleep(1500)
    }
    return find()
  }
  /* The nearest place with so much level ground: a stand, and behind it a field of the same height, one in ten a step higher or lower. Where there is none, a slope has to do. */
  field (wide, long, off, used, rough = wide * long / 10, step = 1) {
    const p = this.feet(), spots = []
    for (let a = -28; a <= 28; a += 2) for (let b = -28; b <= 28; b += 2) for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) spots.push([Math.hypot(a, b), p.x + a, p.z + b, dx, dz])
    for (const [, x, z, dx, dz] of spots.sort((a, b) => a[0] - b[0])) {
      const y = this.top(x, z, p.y); if (y === null || !this.clear(x, y, z, 3)) continue
      let ok = true, odd = 0
      for (let i = 0; ok && i < off + long; i++) for (let k = -(wide >> 1); ok && k <= wide >> 1; k++) { const q = [x + dx * i - dz * k, z + dz * i + dx * k], t = this.top(...q, y); ok = t !== null && Math.abs(t - y) <= step && (t === y || i < off || ++odd <= rough) && this.clear(q[0], t, q[1], 6) && !used.some(u => Math.hypot(u[0] - q[0], u[1] - q[1]) < 9) }
      if (ok) return { x, y, z, dx, dz }
    }
  }
  /* A shore: he stands on it, before him 3 to 15 blocks of water, and then firm ground. */
  shore () {
    for (const w of this.him.findBlocks({ matching: b => b.name === 'water', maxDistance: 60, count: 3000 })) for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const x = w.x - dx, z = w.z - dz, y = w.y + 1, lanes = [0, 1].map(k => i => [x + dx * i - dz * k, y - 1, z + dz * i + dx * k]); if (!this.firm(x, w.y, z) || !this.clear(x, y, z, 2)) continue
      let n = 1; while (n < 18 && !this.firm(...lanes[0](n))) n++
      if (n > 3 && n < 17 && this.clear(...lanes[0](n).map((v, i) => i === 1 ? y : v), 2) && this.firm(...lanes[1](0)) && this.firm(...lanes[1](n)) && this.firm(...lanes[0](-1)) && [1, n - 1].every(i => !this.firm(...lanes[1](i)))) return { x, y, z, dx, dz, n, lanes }
    }
  }
  around (want, m = 3) { const all = want.map(([k]) => cells(k)), b = [0, 1, 2].map(i => [Math.min(...all.map(c => c[i])) - m, Math.max(...all.map(c => c[i])) + m]), out = []; for (let x = b[0][0]; x <= b[0][1]; x++) for (let y = b[1][0]; y <= b[1][1]; y++) for (let z = b[2][0]; z <= b[2][1]; z++) out.push([key(x, y, z), this.name(x, y, z)]); return out }
  view () { return k => this.name(...cells(k)) }
  /* A house may stand a few steps beside the place he looked at, where it is level: so it is looked for near there, and counted where most of it is. */
  fit (job, reach = 9) {
    let best = null; const at = this.view(), all = job.want.filter(([, of]) => of !== 'air').map(([k, of]) => [cells(k), of])
    for (let a = -reach; a <= reach; a++) for (let b = -reach; b <= reach; b++) for (let c = -2; c <= 2; c++) { let n = 0; for (const [[x, y, z], of] of all) n += like(at(key(x + a, y + c, z + b)), of); if (!best || n > best.n) best = { n, a, b, c } }
    return best.n ? job.want.map(([k, of]) => { const [x, y, z] = cells(k); return [key(x + best.a, y + best.c, z + best.b), of] }) : job.want
  }
  async wait (s) { await until(() => this.over(), s); return this.over() || { is: 'nothing in time' } }
  done (job, r, t) { const { odd, ...n } = count(job, this.view()); job.secs = Math.round((Date.now() - t) / 1000); this.jobs.push(job); fs.writeFileSync(PLAN, JSON.stringify(this.jobs)); this.check(`${job.name}, ${job.secs} s`, r.is === 'done' && !n.missing && !n.wrong, { ...n, said: r.is, n: r.n, miss: r.miss, why: r.why, ...(odd.length && { odd }) }) }
}

/* In the world: from the plan's x to his right, y up, z away from him. */
const put = (list, f, at) => list.map(([x, y, z, of]) => [key(at.x - f.dz * x + f.dx * z, at.y + y, at.z + f.dx * x + f.dz * z), of])
function house (w, d, h, roof) {              // walls with a door in the middle of the near side, and a roof with two slopes or a flat one
  const all = [], m = w >> 1
  for (let x = 0; x < w; x++) for (let z = 0; z < d; z++) { const edge = !x || x === w - 1 || !z || z === d - 1; for (let y = 0; y < h; y++) all.push([x - m, y, z, x === m && !z && y < 2 ? (y ? '' : 'door') : edge ? 'cobblestone' : 'air']); if (!roof) all.push([x - m, h, z, 'planks']) }
  for (let i = 0; roof && i <= d - 1 - i; i++) for (let x = 0; x < w; x++) for (let z = i; z <= d - 1 - i; z++) if (z === i || z === d - 1 - i || !x || x === w - 1) all.push([x - m, h + i, z, 'planks'])
  return all.filter(c => c[3])                // over the door is its upper half
}
const parts = (w, d, h, roof) => [{ walls: [0, 0, 0, w - 1, h - 1, d - 1], of: 'cobblestone' }, { door: [w >> 1, 0, 0] }, roof ? { roof: [0, h, 0, w - 1, h + 9, d - 1], of: 'planks' } : { box: [0, h, 0, w - 1, h, d - 1], of: 'planks' }]

async function main () {
  const e = new Site(); e.jobs = []; await e.begin(); const him = e.him, used = []; let hut = null, second = null, r, t, yes = true
  const place = async (w, l, off, rough, again = 4) => { const f = await e.seek(() => e.field(w, l, off, used, rough) || rough !== 0 && e.field(w, l, off, used, w * l / 2, 2), rough === 0 ? 9 : 5); if (!f) { e.check('level ground near', false, [w, l]); return null } await e.go(new goals.GoalBlock(f.x, f.y, f.z), 60)
    const spot = { x: f.x + f.dx * (off + (l >> 1)), y: f.y, z: f.z + f.dz * (off + (l >> 1)) }; await e.look(spot.x, spot.y, spot.z); const hit = him.blockAtCursor(64)?.position
    if (again && (!hit || Math.hypot(hit.x - spot.x, hit.z - spot.z) > 2)) { used.push([spot.x, spot.z]); return place(w, l, off, rough, again - 1) }          // something hides it from him
    return { ...f, spot } }
  const wallOf = j => { const p = e.feet(), all = j.want.filter(([, of]) => of === 'cobblestone').map(([k]) => cells(k)), y = Math.min(...all.map(c => c[1])) + 2; return all.filter(c => c[1] === y).sort((a, b) => Math.hypot(a[0] - p.x, a[2] - p.z) - Math.hypot(b[0] - p.x, b[2] - p.z))[0] }          // the nearest stone at the height of his eyes
  const job = (name, want, m) => ({ name, want, before: e.around(want, m) }), front = f => ({ x: f.x + 3 * f.dx, y: f.y, z: f.z + 3 * f.dz }), stare = async c => { await him.lookAt(new Vec3(c[0] + .5, c[1] + .5, c[2] + .5), true); await sleep(1500) }
  setInterval(() => { const q = e.said.find(m => m.what === 'ask' && !m.answered && m.id === e.id); if (q && yes) { q.answered = true; e.log('he says yes to ' + q.n); e.tell({ yes: true, rev: q.rev }) } }, 700).unref()

  for (const what of word('jobs', 'wall,bridge,house').split(',')) {
    if (what === 'wall') {                      // he stays where the wall begins until it says so, and wants it higher while it is going up
      const f = await place(3, 9, 0, 0); if (!f) continue
      await sleep(1500); const p = e.feet(), end = [p.x + 7 * f.dx, p.z + 7 * f.dz], long = n => { const want = []; for (let i = 0; i < n; i++) { const x = p.x + i * f.dx, z = p.z + i * f.dz, y = e.top(x, z, p.y); for (let j = 0; j < 4; j++) want.push([key(x, y + j, z), 'cobblestone']) } return want }
      const all = [7, 8, 9].map(long), want = all[1], j = job('a wall from him to there, three high, then "one higher"', want), stands = () => want.filter(([k]) => like(e.name(...cells(k)), 'cobblestone')).length; await e.look(end[0], e.top(...end, p.y), end[1]); t = Date.now()
      e.send({ do: 'build', shape: 'wall', high: 3, of: 'cobblestone' }); await sleep(800); him.look(him.entity.yaw + 1.5, .6, true)
      await until(() => stands() >= 8 || e.over(), 240); e.log('he says: one higher'); e.tell({ how: 'higher', n: 1 }); r = await e.wait(300); await sleep(1000); j.want = all.sort((a, b) => count({ want: a, before: j.before }, e.view()).wrong + count({ want: a, before: j.before }, e.view()).missing - count({ want: b, before: j.before }, e.view()).wrong - count({ want: b, before: j.before }, e.view()).missing)[0]; e.done(j, r, t); used.push([p.x + 4 * f.dx, p.z + 4 * f.dz])
    }
    if (what === 'bridge') {
      const f = await e.seek(() => e.shore()); if (!f) { e.log('no water with two banks near here'); continue }
      if (!await e.go(new goals.GoalBlock(f.x, f.y, f.z), 60)) e.log(`he did not get to the shore, he is at ${e.feet()}`)
      const want = []; for (const lane of f.lanes) for (let i = 1; i < f.n; i++) if (!e.firm(...lane(i))) want.push([key(...lane(i)), 'planks'])
      const j = job(`a bridge over ${f.n - 1} of water, two wide`, want); await e.look(f.x + 5 * f.dx, f.y, f.z + 5 * f.dz); t = Date.now(); r = await e.ask({ do: 'build', shape: 'bridge', of: 'planks' }, 300); await sleep(1000); e.done(j, r, t)
      const over = await e.go(new goals.GoalNear(f.x + f.dx * f.n, f.y, f.z + f.dz * f.n, 1), 20); e.check('he walks over it', over && !him.entity.isInWater, String(e.feet()))
    }
    if (what === 'house') {                     // over a hundred blocks: corners first. There he does not want it, so it goes somewhere else, and then he says yes
      const f = await place(7, 7, 3); if (!f) continue
      yes = false; await e.look(f.spot.x, f.spot.y, f.spot.z); t = Date.now(); const old = e.around(put(house(7, 5, 3, true), f, front(f)), 9), asked = () => e.said.find(m => m.id === e.id && m.what === 'ask')
      e.send({ do: 'build', parts: parts(7, 5, 3, true) }); await until(() => asked() || e.over(), 120); const at = e.view(), marks = old.filter(([k, was]) => AIR.test(was) && !AIR.test(at(k))).length; e.check('it shows the corners and asks, and has built nothing else', asked()?.n > 100 && marks >= 3 && marks <= 6, { asked: asked()?.n, marks })
      e.log('he says: not there'); e.tell({ how: 'not there' }); used.push([f.spot.x, f.spot.z]); const g = await place(7, 7, 3); if (!g) continue
      await e.look(g.spot.x, g.spot.y, g.spot.z); const j = job('a house from a plan, after "not there"', put(house(7, 5, 3, true), g, front(g)), 9)
      e.log('he says: over there'); yes = true; e.tell({ how: 'there' }); r = await e.wait(600); await sleep(1000); j.want = e.fit(j); e.done(j, r, t); used.push([g.spot.x, g.spot.z])
      const left = old.filter(([k, was]) => AIR.test(was) && !AIR.test(e.view()(k)) && !/_door$/.test(e.view()(k)) && !j.want.some(([q]) => q === k)).length; e.check('nothing is left where he did not want it', !left, left)
    }
    if (what === 'hut') {
      const f = await place(6, 6, 3); if (!f) continue
      await e.look(f.spot.x, f.spot.y, f.spot.z); const j = job('a hut', put(house(5, 4, 3, false), f, front(f)), 9); t = Date.now()
      r = await e.ask({ do: 'build', parts: parts(5, 4, 3, false) }, 420); await sleep(1000); j.want = e.fit(j); e.done(j, r, t); hut = { f, j }; used.push([f.spot.x, f.spot.z])
    }
    if (what === 'copy' && hut) {               // he looks at the hut, then at the place, and says "a house like that one, over there"
      const f = await place(6, 6, 3); if (!f) continue
      await stare(wallOf(hut.j)); await e.look(f.spot.x, f.spot.y, f.spot.z)
      const o = cells(hut.j.want[0][0]), j = job('one like that, over there', hut.j.want.map(([k, of]) => { const c = cells(k); return [key(c[0] - o[0] + f.spot.x, c[1] - o[1] + f.spot.y, c[2] - o[2] + f.spot.z), of] }), 9); t = Date.now()
      r = await e.ask({ do: 'copy' }, 420); await sleep(1000); j.want = e.fit(j, 12); e.done(j, r, t); second = { f, j }; used.push([f.spot.x, f.spot.z])
    }
    if (what === 'roof' && second) {            // "make the roof from ...": the other wood that grows here, or cobblestone
      const mine = e.name(...cells(second.j.want.find(([, of]) => of === 'planks')[0])).replace('_planks', ''), log = him.findBlock({ matching: b => /_log$/.test(b.name) && !b.name.startsWith(mine), maxDistance: 24 }), of = log ? log.name.replace('_log', '_planks') : 'cobblestone'; e.log(`the roof is ${mine}, he wants ${of}`)
      const j = job(`the roof from ${of.replace('_', ' ')}`, second.j.want.map(([k, o]) => [k, o === 'planks' ? of : o])); await stare(wallOf(second.j)); t = Date.now()
      r = await e.ask({ do: 'remake', part: 'roof', of }, 300); await sleep(1000); e.jobs = e.jobs.filter(x => x !== second.j); e.done(j, r, t)
    }
    if (what === 'raze' && hut) {
      const j = { name: '"tear that down"', want: hut.j.want.map(([k]) => [k, 'air']), before: [] }; await e.go(new goals.GoalNear(hut.f.x, hut.f.y, hut.f.z, 1), 40)
      await stare(wallOf(hut.j)); t = Date.now(); r = await e.ask({ do: 'raze' }, 400); await sleep(1000); e.jobs = e.jobs.filter(x => x !== hut.j); e.done(j, r, t)
    }
  }
  e.check('nobody died', him.health > 0 && !e.said.some(m => m.is === 'died'), { he: him.health, it: e.last.me.hp, clock: e.clock() }); await e.end()
}
setTimeout(() => { console.log('took too long'); process.exit(2) }, 1500000).unref()
main().catch(x => { console.log('FAIL', x.stack); process.exit(1) })
