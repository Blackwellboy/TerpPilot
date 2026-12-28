'use strict'
/* What it does without thinking: a pure function from what it sees to one action, or null when nothing presses. The first rule that fits wins, and the order is the point.

   s.me     {x, y, z, hp, food, air: 0-20, wet: head under water, lava: standing in it, fire: burning}
   s.ways   the cells it can step to now: {x, y, z, drop, lava, water, loose, seen: by a skeleton, out: how far from a creeper one gets that way, up: straight up in water}
   s.open   the cells beside and over it that nothing fills, s.above: something that falls hangs over its head
   s.mobs   {name, x, y, z, far, sees}      s.water: the nearest water, if any      s.next: what it is about to do anyway. A dig in it says holds: lava behind it, and stair: one block of headroom for a step up, and leaf: leaves over firm ground
   s.bag, s.tool {name, left}, s.free: empty places in the bag, s.sky: nothing over it, s.night, s.light 0-15, s.idle: seconds without getting on, s.halt, s.resting
   s.out: it is with him or on something that brings both in, so no walls round itself, s.guard: it watches over him, s.hidden: it is inside its closed house */

const NAMES = ['', 'air', 'lava', 'footing', 'creeper', 'hurt', 'arrows', 'halt', 'fight', 'hungry', 'night', 'stuck', 'bag', 'dark']
const BLOCKS = ['cobblestone', 'dirt', 'planks'], FOOD = ['bread', 'apple'], JUNK = ['sand', 'dirt', 'cobblestone'], ANGRY = new Set(['creeper', 'skeleton', 'zombie', 'spider'])
const away = (a, b) => Math.hypot(a.x - b.x, a.y - b.y, a.z - b.z)
const first = (bag, list) => list.find(x => bag[x] > 0)
const firm = w => !w.lava && !w.loose && w.drop <= 3
const step = w => ({ do: 'step', to: { x: w.x, y: w.y, z: w.z } })
const least = (list, f) => list.reduce((a, b) => a === null || f(b) < f(a) ? b : a, null)
const from = (s, m) => { const w = least(s.ways.filter(firm), w => -(w.out ?? away(w, m))); return w && (w.out ?? away(w, m)) > away(s.me, m) + .2 ? step(w) : null }      // out: how far one gets that way, where the world knows it
const toward = (s, m) => least(s.open, o => away(o, m))
const block = (s, at, dirt) => at && first(s.bag, BLOCKS) ? { do: 'place', what: dirt ? 'dirt' : first(s.bag, BLOCKS), at: { x: at.x, y: at.y, z: at.z } } : null

const RULES = [null,
  s => {                                            // 1 it is about to drown
    if (!s.me.wet || s.me.air > 8) return null
    const up = s.ways.find(w => w.up) || s.ways.find(w => !w.water && firm(w))
    return up ? step(up) : s.back || null
  },
  s => {                                            // 2 out of the lava, then to water
    if (s.me.lava) { const w = least(s.ways.filter(w => !w.lava), w => (w.water ? 0 : 10) + w.drop); return w ? step(w) : null }
    if (!s.me.fire || !s.water || away(s.me, s.water) > 8) return null
    const w = least(s.ways.filter(firm), w => away(w, s.water))
    return w && away(w, s.water) < away(s.me, s.water) ? step(w) : null
  },
  s => {                                            // 3 no step and no dig that cannot be taken back
    if (s.above) { const w = s.ways.find(firm); if (w) return step(w) }
    const n = s.next
    if (!n) return null
    if (n.do === 'dig' && n.at.x === s.me.x && n.at.z === s.me.z && !(n.stair && n.at.y > s.me.y) && !(n.leaf && n.at.y === s.me.y - 1)) return { do: 'again', why: n.at.y < s.me.y ? 'straight down' : 'straight up' }
    if (n.do === 'dig' && n.holds) return { do: 'again', why: 'lava behind it' }
    if (n.do === 'step') {
      const w = s.ways.find(w => w.x === n.to.x && w.y === n.to.y && w.z === n.to.z)
      if (w && w.lava) return { do: 'again', why: 'lava' }
      if (w && w.drop > 3 && !w.water) return { do: 'again', why: 'a drop' }
      if (w && w.loose) return { do: 'again', why: 'falling sand' }
    }
    return null
  },
  s => {                                            // 4 a creeper: run, or put something between
    const m = s.mobs.find(m => m.name === 'creeper' && m.far < 5)
    return m ? from(s, m) || block(s, toward(s, m)) || (m.far < 3.5 ? { do: 'hit', id: m.id } : null) : null
  },
  s => {                                            // 5 badly hurt: away, behind a wall, eat, rest
    if (s.me.hp > (s.resting ? 13 : 8)) return null
    const m = least(s.mobs.filter(m => ANGRY.has(m.name) && m.far < 12), m => m.far)
    if (m && m.far < 4) { const w = from(s, m); if (w) return w }
    if (!(m && (m.sees || m.far < 4)) && s.me.food < 18 && !first(s.bag, FOOD)) return null       // nobody after it, and nothing that would heal it: a wall helps nobody
    const wall = block(s, m ? toward(s, m) : s.open[0])
    if (wall) return wall
    if (m && s.open.length) { const w = from(s, m); if (w) return w }
    if (s.me.food < 20 && first(s.bag, FOOD)) return { do: 'eat', what: first(s.bag, FOOD) }
    return s.me.food >= 18 && !s.open.length ? { do: 'still' } : null
  },
  s => {                                            // 6 arrows: out of its sight
    const m = s.mobs.find(m => m.name === 'skeleton' && m.sees && m.far < 16)
    if (!m || s.guard && s.me.hp > 10) return null          // on guard it goes for him instead
    if (m.far < 2.5) return { do: 'hit', id: m.id }
    const w = least(s.ways.filter(w => firm(w) && !w.seen), w => -away(w, m))
    return w ? step(w) : block(s, toward(s, m)) || from(s, m)
  },
  s => s.halt ? { do: 'still' } : null,             // 7 he said stop
  s => {                                            // 8 something that bites: fight it, or leave
    const m = s.mobs.find(m => (m.name === 'zombie' || m.name === 'spider') && m.far <= 3)
    if (!m) return null
    return s.tool && s.me.hp > 10 ? { do: 'hit', id: m.id } : from(s, m) || { do: 'hit', id: m.id }
  },
  s => {                                            // 9 hungry, and nobody near
    if (s.me.food > 14 || s.mobs.some(m => ANGRY.has(m.name) && m.far < 10)) return null
    const what = first(s.bag, FOOD)
    return what ? { do: 'eat', what } : null
  },
  s => {                                            // 10 night, and nothing over its head. Going in is as good as a wall, and to him it comes at any hour
    if (!s.night || !s.sky && !s.resting || s.next?.inside || s.next?.him || s.out || s.hidden) return null
    if (!s.open.length) return { do: 'still' }
    return block(s, s.open[0], s.bag.dirt > 8)          // with dirt if it has it: in the morning it is out again at once, and stone is what he wants to build with
  },
  s => s.idle >= 10 ? { do: 'again', why: 'no way on' } : null,
  s => {                                            // 12 a tool that is about to break, and a bag that is full
    if (s.tool && s.tool.left <= 5 && s.makes?.includes(s.tool.name)) return { do: 'craft', what: s.tool.name }
    const junk = JUNK.find(x => s.bag[x] > 32) || JUNK.find(x => s.bag[x] > 0)
    return s.free < 1 && junk ? { do: 'drop', what: junk } : null
  },
  s => s.light < 4 && !s.sky && s.bag.torch > 0 && !s.mobs.some(m => ANGRY.has(m.name) && m.far < 10) ? { do: 'place', what: 'torch', at: { x: s.me.x, y: s.me.y, z: s.me.z } } : null
]

function reflex (s) {
  for (let rule = 1; rule < RULES.length; rule++) {
    const act = RULES[rule](s)
    if (act) return { ...act, rule, name: NAMES[rule] }
  }
  return null
}

module.exports = { reflex, NAMES, ANGRY, away }
