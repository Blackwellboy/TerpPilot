// The goods and the arithmetic of the practice shops sift-*.html. Each shop has its own controls, built in its own way, and calls draw() after a change.
// did: what was really pressed. st: how the shop is sorted and filtered at this moment. shown(): what it lists.
window.did = []; const say = x => did.push(x)
const st = {sort: '', blue: 0, on: {}, low: null, high: null, stars: 0}
const COLOURS = ['Blue', 'Navy blue', 'Red', 'Green'], BRANDS = ['Acme', 'Bergvik', 'Blue Ridge Outdoors', 'Tallow & Pine'], SIZES = ['41', '42', '42.5', '43', '44']
const goods = Array.from({length: 40}, (_, i) => ({n: i, name: ['Fell boot', 'Trail shoe', 'Camp slipper', 'Rain clog', 'City trainer'][i % 5] + ' ' + (i + 10), price: Math.round((14.99 + (i * 37 % 97) * (i % 9 == 4 ? 14 : 1.9)) * 100) / 100,
  colour: COLOURS[i * 7 % 4], brand: BRANDS[(i * 5 + (i >> 2)) % 4], size: SIZES[i * 3 % 5], stars: 1 + (i * 11 % 41) / 10, day: i * 13 % 40, free: i % 3 == 0}))
const ORDERS = {low: (a, b) => a.price - b.price, high: (a, b) => b.price - a.price, new: (a, b) => a.day - b.day, stars: (a, b) => b.stars - a.stars}
const fits = g => (st.low == null || g.price >= st.low) && (st.high == null || g.price <= st.high) && g.stars >= st.stars && (!st.free || g.free) &&
  ['colour', 'brand', 'size'].every(k => !(st.on[k] || []).length || st.on[k].includes(g[k]))
const shown = () => { const l = goods.filter(fits); return ORDERS[st.sort] ? l.sort(ORDERS[st.sort]) : l }
const flip = (k, v) => { const l = st.on[k] = st.on[k] || []; l.includes(v) ? l.splice(l.indexOf(v), 1) : l.push(v) }
const many = (k, v) => goods.filter(g => g[k] == v).length
const el = (html) => { const t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstElementChild }
