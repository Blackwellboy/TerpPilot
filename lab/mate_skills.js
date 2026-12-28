'use strict'
/* The single abilities behind the evening, one after the other in a new world, with a second player in the place of the user: smelt, its own chest and his, meat, give, and then it guards him outside in the dark.
     lab/mate_real.js --him skills       what counts is what he sees, what is in the chests, and what the server wrote down */
const { Evening, until, sleep, goals, Vec3 } = require('./mate_night')

async function main () {
  const e = new Evening(); await e.begin(); const him = e.him, sum = l => l.reduce((n, i) => n + i.count, 0), bag = () => e.last.bag
  const ok = r => r.is === 'done', near = () => e.ask({ do: 'come' }, 120)
  let r = await e.ask({ do: 'get', what: 'iron', n: 5 }, 420); e.check('five iron', ok(r), r.why)
  r = await e.ask({ do: 'get', what: 'log', n: 6 }, 200)
  r = await e.ask({ do: 'smelt', what: 'iron' }, 260); await sleep(1200); e.check('"smelt the iron"', ok(r) && r.n >= 5 && bag().iron_ingot >= 5 && !bag().raw_iron, [r.is, r.n, r.why, bag().iron_ingot]); e.check('and its furnace comes along again', bag().furnace === 1 && !e.block(/^furnace$/, 40), bag().furnace)
  r = await e.ask({ do: 'craft', what: 'iron sword' }, 200); await sleep(1200); e.check('an iron sword of it', ok(r) && bag().iron_sword === 1, r.why)
  r = await e.ask({ do: 'get', what: 'meat', n: 3 }, 240); const beef = ok(r); e.check('three pieces of meat from animals nobody keeps', beef, r.why)
  if (beef) { r = await e.ask({ do: 'smelt', what: 'meat' }, 200); await sleep(1200); e.check('"cook the meat"', ok(r) && bag().food >= 3, [r.why, bag().food]) }
  r = await near(); e.check('it comes back', ok(r), r.why)
  // its own chest
  r = await e.ask({ do: 'store', what: 'cobblestone', n: 7 }, 120); await sleep(800); const own = e.block(/^chest$/, 40)
  const inside = async b => { const w = await him.openContainer(b), all = w.containerItems(); him.closeWindow(w); await sleep(300); return all }
  const walk = async b => { await e.go(new goals.GoalNear(b.position.x, b.position.y, b.position.z, 2), 25); return inside(b) }
  let l = own ? await walk(own) : []; e.check('"put seven cobblestone away": its own chest, seven in it', ok(r) && sum(l) === 7, [r.is, r.why, l.map(i => i.name + ' ' + i.count)])
  r = await e.ask({ do: 'take', what: 'cobblestone', n: 3 }, 60); l = own ? await walk(own) : []; e.check('"take three out"', ok(r) && r.n === 3 && sum(l) === 4, [r.is, r.why, sum(l)])
  // his chest: it makes one for him, he sets it up and puts things in
  await e.ask({ do: 'get', what: 'dirt', n: 12 }, 60); r = await e.ask({ do: 'get', what: 'chest', n: 1 }, 150)
  await near(); r = await e.ask({ do: 'give', what: 'chest', n: 1 }, 60); e.check('it hands him a chest', ok(r) && await until(() => e.count('chest') === 1, 5), r)
  r = await e.ask({ do: 'give', what: 'dirt', n: 5 }, 60); e.check('and five dirt', ok(r) && !r.lies && await until(() => e.count('dirt') === 5, 5), [r, e.count('dirt')])
  const put = async () => {          // on firm ground near him with room over it, and not beside its own chest, or the two become one
    const air = p => /^(air|short_grass)$/.test(him.blockAt(p)?.name), here = him.entity.position.floored()
    for (const g of him.findBlocks({ matching: b => b.boundingBox === 'block' && !/chest|leaves/.test(b.name), maxDistance: 4, count: 200 })) {
      const t = g.offset(0, 1, 0); if (him.blockAt(t)?.name !== 'air' || !air(g.offset(0, 2, 0)) || t.equals(here) || t.distanceTo(here) < 1.5 || own && own.position.distanceTo(t) < 2) continue
      try { await him.equip(him.inventory.items().find(i => i.name === 'chest'), 'hand'); await him.placeBlock(him.blockAt(g), new Vec3(0, 1, 0)) } catch (x) { e.log('he: ' + x.message) }
      await sleep(400); if (him.blockAt(t).name === 'chest') return him.blockAt(t)
    }
  }
  const his = e.count('chest') && await put()
  if (his) {
    const w = await him.openContainer(his); await w.deposit(him.registry.itemsByName.dirt.id, null, 5).catch(x => e.log('he: ' + x.message)); him.closeWindow(w); await sleep(600)
    r = await e.ask({ do: 'take', what: 'dirt', n: 2, chest: 'his' }, 60); l = await inside(his); e.check('"take two dirt out of my chest": two, and three stay', ok(r) && r.n === 2 && sum(l) === 3, [r.is, r.why, r.n, sum(l)])
    r = await e.ask({ do: 'take', what: 'dirt', n: 64, chest: 'his' }, 60); l = await inside(his); e.check('it never empties his', sum(l) === 1, [r.is, r.n, sum(l)])
    r = await e.ask({ do: 'store', what: 'cobblestone', n: 4, chest: 'his' }, 60); l = await inside(his); e.check('"put four cobblestone in my chest"', ok(r) && sum(l) === 5, [r.is, r.why, sum(l)])
  } else e.log('he could not set the chest up')
  // outside in the dark
  if (e.clock() < 12800) { e.send({ do: 'follow' }); await until(() => e.clock() > 12800, 700) }
  e.send({ do: 'guard' }); e.log('it is getting dark, it guards him'); const hp = [him.health]; let low = 20; const seen = {}
  const watch = setInterval(() => { low = Math.min(low, him.health); for (const x of Object.values(him.entities)) if (/zombie|skeleton|spider|creeper|drowned|husk|stray|bogged/.test(x.name) && x.position.distanceTo(him.entity.position) < 12) seen[x.id] = x.name }, 250)
  await until(() => e.clock() > 18000 || !him.health || e.said.some(m => m.is === 'died'), 280); clearInterval(watch)
  const kinds = {}; for (const n of Object.values(seen)) kinds[n] = (kinds[n] || 0) + 1
  e.check('four minutes outside in the dark, and he lives', him.health > 0 && low > 0 && !e.said.some(m => m.is === 'died'), { hp: hp[0], lowest: low, now: him.health, it: e.last.me.hp, came: kinds })
  await e.end()
}
setTimeout(() => { console.log('took too long'); process.exit(2) }, 1500000).unref()
main().catch(x => { console.log('FAIL', x.stack); process.exit(1) })
