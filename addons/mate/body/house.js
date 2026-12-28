'use strict'
/* A small house for two: where it can stand, what is missing of it, and whether it is closed. Only the blocks count here, so the real world and the made-up one share it.
   They bring flag(x, y, z), name({x, y, z}), open, floor, wet, holds, shut, me and house. */
const FLAG = { OPEN: 1, LAVA: 2, WATER: 4, FALLS: 8, WILD: 16, NOFLOOR: 32, LEAF: 64, ROCKY: 128, FREE: 256, DOOR: 512 }          // what a block is: FREE gives way when something is put there, WILD is nature
const { OPEN, LAVA, WATER, FALLS, WILD, LEAF, FREE, DOOR } = FLAG, SIDES = [[1, 0], [-1, 0], [0, 1], [0, -1]]
const PLANT = /^(dandelion|poppy|blue_orchid|allium|azure_bluet|.*_tulip|oxeye_daisy|cornflower|lily_of_the_valley|tall_grass|large_fern|sunflower|lilac|rose_bush|peony|bush|firefly_bush|brown_mushroom|red_mushroom|pink_petals|wildflowers|.*_sapling|leaf_litter|closed_eyeblossom|open_eyeblossom|cactus_flower)$/
/* The house: 3 by 2 cells inside. u goes from the pillows to the door, v across. Beds at u 0 and 1, the door at the end, table and furnace are part of the wall beside it. */
const INSIDE = [0, 1, 2].flatMap(u => [0, 1].map(v => [u, v])), WALLS = [[-1, 0], [-1, 1], [0, -1], [1, -1], [2, -1], [0, 2], [1, 2], [2, 2], [3, 1]], GAP = [3, 0], STAND = [2, 1], BEDS = [[1, 1], [1, 0]]
const TURNS = SIDES.flatMap(a => [1, -1].map(k => ({ a, b: [k * a[1], k * a[0]] })))

module.exports = { FLAG, PLANT, INSIDE, WALLS, GAP, house: {
  spot (h, [u, v], y = 0) { return { x: h.x + u * h.a[0] + v * h.b[0], y: h.y + y, z: h.z + u * h.a[1] + v * h.b[1] } },
  inside (p = this.me, h = this.house) { return !!h && INSIDE.some(c => { const q = this.spot(h, c); return q.x === p.x && q.z === p.z && p.y >= q.y && p.y <= q.y + 1 }) },
  /* Its own house and the ground under it are not for digging, and neither is what it is building right now or has built for him. */
  ours (x, y, z) { const h = this.house; const k = `${x},${y},${z}`; if (this.plot?.has(k) || this.given.has(k)) return true; if (!h || y < h.y - 1 || y > h.y + 2) return false; const dx = x - h.x, dz = z - h.z, u = dx * h.a[0] + dz * h.a[1], v = dx * h.b[0] + dz * h.b[1]; return u >= -1 && u <= 3 && v >= -1 && v <= 2 },

  /* What it costs to build one there, or Infinity. Nothing somebody made is touched or built against. */
  price (h) {
    let sum = 0
    const at = (c, y) => { const p = this.spot(h, c, y); return { f: this.flag(p.x, p.y, p.z), name: this.name(p) } }
    const empty = ({ f, name }) => f & (LAVA | WATER) ? Infinity : f & FREE ? 0 : f & OPEN && PLANT.test(name) ? 1 : f & OPEN || !(f & WILD) ? Infinity : 3
    const solid = ({ f, name }) => f & (LAVA | WATER) ? Infinity : f & FREE ? 1 : f & OPEN ? PLANT.test(name) ? 2 : Infinity : f & (WILD | LEAF) || /_log$/.test(name) ? 0 : Infinity
    for (const c of INSIDE) { sum += empty(at(c, 0)) + empty(at(c, 1)) + 2 * solid(at(c, -1)) + solid(at(c, 2)); if (at(c, 2).f & FALLS || this.holds(this.spot(h, c, 0)) || this.holds(this.spot(h, c, 1))) return Infinity; if (sum === Infinity) return sum }
    for (const c of WALLS) sum += c[0] === 3 ? empty(at(c, 0)) + empty(at(c, 1)) : solid(at(c, 0)) + solid(at(c, 1)) + solid(at(c, -1)) / 2
    if (sum < Infinity && WALLS.some(c => this.taken(this.spot(h, c)))) sum += 25
    for (const y of [0, 1]) sum += empty(at(GAP, y)) + empty(at([4, 0], y)) * 2
    sum += 2 * solid(at(GAP, -1)) + 3 * solid(at([4, 0], -1))
    return sum
  },

  /* The best place near there: flat, dry, natural. */
  site (home, wide = 9) {
    let hit = null, best = 45
    for (let x = home.x - wide; x <= home.x + wide; x++) for (let z = home.z - wide; z <= home.z + wide; z++) {
      let y = home.y + 5; while (y > home.y - 7 && !(this.floor(x, y - 1, z) && this.open(x, y, z))) y--
      if (y <= home.y - 7 || this.wet(x, y, z) || this.flag(x, y - 1, z) & LEAF) continue
      for (const t of TURNS) {
        const h = { x, y, z, ...t }, mid = this.spot(h, [1, 0]), d = .5 * Math.hypot(mid.x - home.x, mid.z - home.z)
        if (d >= best) continue
        const p = this.price(h) + d + (this.inside(home, h) ? 3 : 0)
        if (p < best) { best = p; hit = h }
      }
    }
    return hit
  },

  /* What is still missing of it, in the order in which it is done. at: where, do: dig or place, what: a block, or the door, the table or the furnace.
     Out of its rooms goes only ground and what it walled itself in with: a chest he put in there is his, and the house is as closed as before. */
  missing (h = this.house) {
    const out = [], hole = (c, y) => { const p = this.spot(h, c, y), f = this.flag(p.x, p.y, p.z); if (!(f & OPEN) ? f & WILD || this.placed.has(this.key(p)) && /^cobblestone$|planks$/.test(this.name(p)) : !(f & (FREE | DOOR)) && PLANT.test(this.name(p))) out.push({ do: 'dig', at: p, house: true }) }
    const fill = (c, y, what) => { const p = this.spot(h, c, y), f = this.flag(p.x, p.y, p.z); if (what && !h.plain && f & WILD) out.push({ do: 'dig', at: p, house: true }); else if (f & OPEN && !(f & DOOR)) out.push(f & FREE ? { do: 'place', at: p, what } : { do: 'dig', at: p, house: true }) }
    for (const c of INSIDE) { hole(c, 1); hole(c, 0) }
    for (const c of [GAP, [4, 0]]) { hole(c, 1); hole(c, 0) }
    for (const c of [...INSIDE, GAP, [4, 0], ...WALLS]) fill(c, -1)
    fill([3, 1], 0, 'crafting_table'); fill([3, 1], 1, 'furnace')
    for (const y of [0, 1]) for (const c of WALLS) if (c[0] !== 3) fill(c, y)
    if (INSIDE.some(c => this.open(...Object.values(this.spot(h, c, 2))))) { if (!INSIDE.some(c => SIDES.some(([a, b]) => { const p = this.spot(h, c, 2); return this.floor(p.x + a, p.y, p.z + b) }))) fill([2, 2], 2); for (const c of [[2, 1], [2, 0], [1, 1], [1, 0], [0, 1], [0, 0]]) fill(c, 2) }
    if (this.open(...Object.values(this.spot(h, GAP))) && !(this.flag(...Object.values(this.spot(h, GAP))) & DOOR)) out.push({ do: 'place', at: this.spot(h, GAP), what: 'door' })
    return out
  },

  housed () { const h = this.house; if (!h || !this.inside()) return false; if (!(this.age - this.checked < 20)) { this.checked = this.age; this.whole = !this.missing().length } return this.whole && this.shut(this.spot(h, GAP)) },
  bedAt (h = this.house) { return h && BEDS.map(c => ({ at: this.spot(h, c), from: this.spot(h, [2, c[1]]), head: this.spot(h, [0, c[1]]) })) },
  stand (h = this.house) { return this.spot(h, STAND) },
  doorstep (h = this.house) { return this.spot(h, [4, 0]) }
} }
