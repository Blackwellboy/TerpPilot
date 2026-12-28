'use strict'
/* What to do next to have so many of something. A pure function: it reads the bag and what is near, and changes nothing.
   Two things it never does: dig for something with a tool that gets nothing out of it, and make something without the material. */

// what comes out of the ground: the block it is in, and the pickaxes that get it out
const ANY = ['stone_pickaxe', 'wooden_pickaxe']
const FROM = {
  log: { block: 'log', tools: null }, dirt: { block: 'dirt', tools: null }, sand: { block: 'sand', tools: null },
  cobblestone: { block: 'stone', tools: ANY }, coal: { block: 'coal_ore', tools: ANY }, raw_iron: { block: 'iron_ore', tools: ['stone_pickaxe'] }
}
const RECIPES = {
  planks: { makes: 4, of: { log: 1 } }, stick: { makes: 4, of: { planks: 2 } }, crafting_table: { makes: 1, of: { planks: 4 } }, torch: { makes: 4, of: { coal: 1, stick: 1 } },
  wooden_pickaxe: { makes: 1, of: { planks: 3, stick: 2 }, table: true }, stone_pickaxe: { makes: 1, of: { cobblestone: 3, stick: 2 }, table: true },
  stone_sword: { makes: 1, of: { cobblestone: 2, stick: 1 }, table: true }, iron_pickaxe: { makes: 1, of: { iron_ingot: 3, stick: 2 }, table: true }, iron_sword: { makes: 1, of: { iron_ingot: 2, stick: 1 }, table: true },
  furnace: { makes: 1, of: { cobblestone: 8 }, table: true }, chest: { makes: 1, of: { planks: 8 }, table: true }, door: { makes: 3, of: { planks: 6 }, table: true }, bed: { makes: 1, of: { wool: 3, planks: 3 }, table: true }
}
const BAKED = { iron_ingot: 'raw_iron', food: 'meat', glass: 'sand', charcoal: 'log' }          // what a furnace makes, and of what
const PREY = ['meat', 'wool']             // what animals have
const SAID = { iron: 'raw_iron', iron_ore: 'raw_iron', coal_ore: 'coal', wood: 'log', stone: 'cobblestone', table: 'crafting_table', pickaxe: 'stone_pickaxe', sword: 'stone_sword', sticks: 'stick', torches: 'torch', logs: 'log', ingot: 'iron_ingot', ingots: 'iron_ingot', iron_ingots: 'iron_ingot', beef: 'meat', porkchop: 'meat', mutton: 'meat', chicken: 'meat', rabbit: 'meat', raw_meat: 'meat', steak: 'food', bread: 'food', apple: 'food', meal: 'food', cooked_meat: 'food', beds: 'bed', doors: 'door' }      // how he or the planner calls it. state.py has the same list
for (const m of ['beef', 'porkchop', 'mutton', 'chicken', 'rabbit']) { SAID['raw_' + m] = 'meat'; SAID['cooked_' + m] = 'food' }
const WORN = 5            // uses left at which a tool no longer counts as one
const most = 64

const named = what => { const w = String(what || '').toLowerCase().trim().replace(/ /g, '_').replace(/^(?:dark_)?[a-z]+_(?=(?:logs?|planks|wool|bed|door)$)/, ''); return Object.hasOwn(SAID, w) ? SAID[w] : w }
const known = what => Object.hasOwn(FROM, named(what)) || Object.hasOwn(RECIPES, named(what)) || Object.hasOwn(BAKED, named(what)) || PREY.includes(named(what))
const clamp = n => { n = Math.trunc(Number(n)); return Number.isFinite(n) ? Math.max(1, Math.min(most, n)) : 1 }
const has = (bag, what) => bag[what] || 0
/* Tools count only while they still have something in them. bag.left says how many uses. */
const sound = (bag, tool) => has(bag, tool) > 0 && (bag.left?.[tool] ?? Infinity) > WORN
const single = what => /^(stone|wooden)_(pickaxe|sword)$/.test(what)          // one of these is enough
const count = (bag, what) => single(what) ? Number(sound(bag, what)) : has(bag, what)
const best = (bag, tools) => tools ? tools.find(t => sound(bag, t)) : null
/* Can it be made here and now? */
const makeable = (bag, near, what) => Object.hasOwn(RECIPES, what) && (!RECIPES[what].table || !!near.table) && Object.entries(RECIPES[what].of).every(([x, n]) => has(bag, x) >= n)

/* All the wood for the way to a stone pickaxe is cut in one go, with enough left for a second one deep down. */
function wood (bag, near) {
  if (best(bag, ANY)) return 0
  const worth = 4 * has(bag, 'log') + has(bag, 'planks') + has(bag, 'stick') / 2 + 4 * (has(bag, 'crafting_table') || near.table ? 1 : 0)
  return Math.ceil((20 - worth) / 4)
}

/* So many things can be baked with what is in the bag. */
const fuel = bag => 8 * (has(bag, 'coal') + has(bag, 'charcoal')) + 1.5 * (has(bag, 'log') + has(bag, 'planks'))

/* Out of the furnace: the raw things, something to burn, a furnace, then in with them, and out when it is time. near.oven: what lies in one already. */
function bake (what, n, bag, near, deep) {
  const raw = BAKED[what], due = near.oven?.what === what ? near.oven.n : 0, left = n - count(bag, what) - due
  if (left <= 0 || near.oven) return { do: 'fetch', what: near.oven.what }
  const first = need(raw, left, bag, near, deep + 1)
  if (first) return first
  if (fuel(bag) < left + (raw === 'log' ? 1.5 * left : 0)) return near.coal && best(bag, ANY) ? { do: 'mine', what: 'coal_ore', tool: best(bag, ANY) } : { do: 'mine', what: 'log', tool: null }
  if (!near.furnace) return has(bag, 'furnace') ? { do: 'place', what: 'furnace' } : need('furnace', 1, bag, near, deep + 1)
  return { do: 'bake', what: raw, makes: what, n: left }
}

function need (what, n, bag, near, deep = 0) {
  if (count(bag, what) >= n) return null
  if (deep > 8) return { do: 'cannot', what }
  const made = RECIPES[what]
  if (made) {
    const times = Math.ceil((n - count(bag, what)) / made.makes)
    for (const [x, k] of Object.entries(made.of)) {
      const first = need(x, Math.min(k * times, Math.max(64, n)), bag, near, deep + 1)
      if (first) return first
    }
    if (made.table && !near.table) return has(bag, 'crafting_table') ? { do: 'place', what: 'crafting_table' } : need('crafting_table', 1, bag, near, deep + 1)
    return makeable(bag, near, what) ? { do: 'craft', what } : { do: 'cannot', what }
  }
  if (Object.hasOwn(BAKED, what)) return bake(what, n, bag, near, deep)
  if (PREY.includes(what)) return { do: 'hunt', what }
  const ore = FROM[what]
  if (!ore) return { do: 'cannot', what }
  if (ore.tools && !best(bag, ore.tools)) return need(ore.tools[0] === 'stone_pickaxe' && ore.tools.length > 1 ? 'wooden_pickaxe' : ore.tools[0], 1, bag, near, deep + 1)
  return { do: 'mine', what: ore.block, tool: best(bag, ore.tools) }
}

/* The next step towards n of what: mine, craft, place, hunt, bake, fetch, or null when the bag has them. near: {table: is one in reach, furnace, coal, oven: {what, n}}. */
function next (bag, near, what, n) {
  what = named(what); n = n > most ? Math.min(12 * most, Math.trunc(n)) : clamp(n)          // more than a stack only for a building: what he says is cut before
  const step = need(what, n, bag, near)
  const tools = RECIPES[what]?.table || FROM[what]?.tools || what === 'iron_ingot'                 // a table and tools are on the way there, so all the wood first
  if (step && step.do !== 'cannot' && tools && wood(bag, near) > 0) return { do: 'mine', what: 'log', tool: null }
  return step
}

module.exports = { next, named, known, clamp, count, has, makeable, sound, best, fuel, single, FROM, RECIPES, BAKED, PREY, ANY, WORN }
