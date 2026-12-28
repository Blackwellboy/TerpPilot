'use strict'
/* The teammate in a real Minecraft server on this PC, in a world of its own. Only the server's own statistics count, never what the body says.
     node lab/mate_real.js --server FOLDER --parts FOLDER/node_modules --java java.exe [--do get --what iron --n 10 --minutes 15 --fresh 1 --seed 5]
     ... --him 1       come, follow, stop and give, with a second player: lab/mate_him.js. --him night: one evening, lab/mate_night.js. --him skills: furnace, chests, guard, lab/mate_skills.js. --him build: walls, bridges, houses, lab/mate_build.js
     ... --halt 25     after so many seconds in the world it is told to stop: how long until it says so, does it stand still, does it leave when nobody is there any more
   The server's folder needs eula=true in eula.txt. Whoever owns the game writes that himself: this never does. */
const { spawn } = require('child_process'), fs = require('fs'), path = require('path')
const word = (n, or) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : or }
const dir = path.resolve(word('server')), log = [], what = word('what', 'iron'), n = Number(word('n', 10)), t0 = Date.now(), sec = () => Math.round((Date.now() - t0) / 1000)
const props = () => fs.readFileSync(path.join(dir, 'server.properties'), 'utf8')
if (!/^eula=true/m.test(fs.readFileSync(path.join(dir, 'eula.txt'), 'utf8'))) { console.log('The licence is not accepted in ' + path.join(dir, 'eula.txt')); process.exit(3) }
if (!/^server-ip=127\.0\.0\.1/m.test(props()) || !/^level-name=terppilot-/m.test(props())) { console.log('Only a server for this PC, with a world named terppilot-...'); process.exit(3) }
if (word('fresh')) {                                             // a new world beside the old ones. Nothing is deleted
  let s = props().replace(/^level-name=.*$/m, 'level-name=terppilot-' + Date.now()); s = /^level-seed=/m.test(s) ? s.replace(/^level-seed=.*$/m, 'level-seed=' + word('seed', '')) : s + '\nlevel-seed=' + word('seed', '') + '\n'
  fs.writeFileSync(path.join(dir, 'server.properties'), s)
}
const world = props().match(/^level-name=(.*)$/m)[1].trim(), port = props().match(/^server-port=(\d+)/m)[1]
const server = spawn(word('java', 'java'), ['-Xmx2G', '-jar', 'server.jar', '--nogui'], { cwd: dir, windowsHide: true })
let body, over = false, halt = Number(word('halt', 0)), asked = 0, stood = null, gone = 0
const trace = fs.openSync(path.resolve(word('trace', path.join(dir, 'trace.txt'))), 'w')              // every single step it began
const files = (d, out = []) => { for (const f of fs.existsSync(d) ? fs.readdirSync(d, { withFileTypes: true }) : []) f.isDirectory() ? files(path.join(d, f.name), out) : out.push(path.join(d, f.name)); return out }
/* Who has what, who died and of what, as the server wrote it down. */
function players () {
  const from = require('module').createRequire(path.resolve(word('parts'), 'x.js')), nbt = from('prismarine-nbt'), zlib = require('zlib'), names = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(dir, 'usercache.json'), 'utf8')).map(u => [u.uuid, u.name]))
  return files(path.join(dir, world)).filter(f => /[\\/]players[\\/]data[\\/][\w-]+\.dat$/.test(f)).map(f => {
    const id = path.basename(f, '.dat'), d = nbt.simplify(nbt.parseUncompressed(zlib.gunzipSync(fs.readFileSync(f)))), bag = {}, stats = files(path.join(dir, world)).find(x => x.endsWith(id + '.json') && /[\\/]stats[\\/]/.test(x)), s = stats ? JSON.parse(fs.readFileSync(stats, 'utf8')).stats : {}, c = s['minecraft:custom'] || {}
    for (const i of d.Inventory || []) { const n = i.id.replace('minecraft:', ''); bag[n] = (bag[n] || 0) + (i.count ?? i.Count) }
    return { name: names[id] || id, health: d.Health, food: d.foodLevel, bag, deaths: c['minecraft:deaths'] || 0, hurt: Math.round((c['minecraft:damage_taken'] || 0) / 10), slept: c['minecraft:sleep_in_bed'] || 0, killed: s['minecraft:killed'], by: s['minecraft:killed_by'], day: Math.round((c['minecraft:play_time'] || 0) / 1200) + ' min' }
  })
}
let closed = 0, him = 1
const end = said => {
  if (over) return
  over = true; console.log(`${sec()} s  the body says: ${said}`)
  closed = Date.now(); try { body?.stdin.end() } catch {}
  setTimeout(() => server.stdin.write('save-all flush\nstop\n'), 3000)
  setTimeout(() => server.kill(), 60000).unref()
}
server.on('exit', () => {
  if (word('him')) { for (const p of players()) console.log('THE SERVER COUNTED ' + JSON.stringify(p)); process.exit(him) }
  if (halt) { const ok = asked && stood && stood.ms < 100 && stood.moved < 1 && gone && gone < 2000; console.log('STOP TEST ' + JSON.stringify({ ...stood, left_after_ms: gone, ok: !!ok })); process.exit(ok ? 0 : 1) }
  for (const p of players()) console.log('IN THE BAG ' + JSON.stringify(p))
  const f = files(path.join(dir, world)).find(f => /[\\/]stats[\\/].*\.json$/.test(f)), s = f ? JSON.parse(fs.readFileSync(f, 'utf8')).stats : {}
  const m = s['minecraft:mined'] || {}, got = s['minecraft:picked_up'] || {}, c = s['minecraft:custom'] || {}
  console.log('THE SERVER COUNTED ' + JSON.stringify({ mined: m, picked_iron: got['minecraft:raw_iron'] || 0, deaths: c['minecraft:deaths'] || 0, killed: s['minecraft:killed'], by: s['minecraft:killed_by'], walked_m: Math.round((c['minecraft:walk_one_cm'] || 0) / 100), minutes: Math.round((c['minecraft:play_time'] || 0) / 120) / 10 }))
  process.exit(what === 'iron' && ((got['minecraft:raw_iron'] || 0) < n || c['minecraft:deaths']) ? 1 : 0)
})
server.stdout.on('data', d => {
  const s = String(d); log.push(s); if (closed && !gone && s.includes('left the game')) gone = Date.now() - closed
  if (/death|slain|blown|shot|burn|drown|fell|lava/i.test(s)) process.stdout.write('   server: ' + s)
  if (!body && s.includes('Done (') && word('him')) {            // lab/mate_him.js does the rest, and the server ends after it
    body = spawn(process.execPath, [path.join(__dirname, word('him') === '1' ? 'mate_him.js' : `mate_${word('him')}.js`), '--port', port, '--version', word('version', '26.1.2'), '--parts', word('parts'), ...['jobs', 'plan'].flatMap(k => word(k) ? ['--' + k, word(k)] : [])], { stdio: ['pipe', 'inherit', trace], windowsHide: true })
    body.on('exit', c => { him = c; end('see above') })
  } else if (!body && s.includes('Done (')) {
    console.log(`${sec()} s  the server is up, world ${world}`)
    body = spawn(process.execPath, [path.join(__dirname, '../addons/mate/body/main.js'), '--port', port, '--version', word('version', '26.1.2'), '--parts', word('parts'), '--trace'], { stdio: ['pipe', 'pipe', trace], windowsHide: true })
    body.stdin.write(JSON.stringify({ t: 'goal', id: 1, do: word('do', 'get'), what, n, chest: word('chest') }) + '\n')
    let last = 0
    require('readline').createInterface({ input: body.stdout }).on('line', l => {
      const m = JSON.parse(l)
      if (halt && m.t === 'hello') setTimeout(() => { asked = Date.now(); body.stdin.write(JSON.stringify({ t: 'halt', id: 2 }) + '\n') }, halt * 1000)
      if (halt && m.t === 'event' && m.is === 'halted') stood = { ms: Date.now() - asked }
      if (halt && m.t === 'state' && stood) { stood.at ||= m.me; stood.moved = Math.hypot(m.me.x - stood.at.x, m.me.z - stood.at.z); if (Date.now() - asked > 6000) end('it was told to stop') }
      if (m.t === 'event') console.log(`${sec()} s  ${JSON.stringify(m).slice(0, 220)}`)
      if (m.t === 'state' && Date.now() - last > 15000) { last = Date.now(); console.log(`${sec()} s  ${m.me.x} ${m.me.y} ${m.me.z} hp ${m.me.hp} food ${m.me.food}${m.dark ? '' : ' NIGHT'} | ${m.job?.now || '-'} fails ${m.job?.fails} | ${JSON.stringify(m.bag)}`) }
      if (m.t === 'event' && ['done', 'failed', 'died'].includes(m.is)) end(m.is + (m.why ? ', ' + m.why : '') + (m.more ? ' (' + m.more + ')' : ''))
    })
    body.on('exit', c => end('nothing, it ended with ' + c))
    setTimeout(() => end('nothing in time'), 60000 * Number(word('minutes', 15)))
  }
})
server.stderr.on('data', () => {})
