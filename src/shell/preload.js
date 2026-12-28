/* All a page can ask of its window. Mark the visible capsule with data-solid (clicks land on it, everywhere else they fall through)
   and data-drag (he can move it by it); other things he can click, such as chips, get data-solid too. Where it goes, how it stays on screen and what it must not cover is main.js's job. */
const { contextBridge, ipcRenderer } = require('electron')
const tell = (kind, data) => ipcRenderer.send('shell', kind, data)
const plain = b => b && { x: +b.x, y: +b.y, w: +b.w, h: +b.h }

contextBridge.exposeInMainWorld('shell', {
  size: (w, h) => tell('size', { w: +w, h: +h }),               // only for a page without data-solid
  grow: z => tell('grow', +z),                                  // how much bigger than usual the page draws itself, 1 to 2: its window gets the room
  solid: v => tell('solid', v === null ? null : !!v),           // force it: true, false, or null for the usual hit test
  avoid: box => tell('avoid', plain(box)),                      // physical pixels; nothing = go back
  typing: on => ipcRenderer.invoke('typing', !!on),             // true before a text box is used, false after it
  show: () => tell('show'), hide: () => tell('hide'),           // a drawing window, or the panel
  room: on => tell('room', !!on),                               // a drawing window with captions: it is told {do:'room', below, bar} whenever that changes
  front: () => tell('front'),                                   // over other windows that are always on top
  panel: page => tell('panel', String(page || '')),
  muted: on => tell('muted', !!on),                             // keeps the tray's tick right
  settings: page => tell('settings', String(page)),             // a page of Windows' settings: 'microphone' (may programs use it) or 'sound'
  mic: () => ipcRenderer.invoke('mic'),                         // 'denied' or 'restricted' when Windows keeps the microphone from this program
  quit: () => tell('quit'),
  on: f => { ipcRenderer.on('shell', (_, m) => f(m)) }          // {do:'mute'} from the tray, {do:'page', page}, {do:'full', on}: a full screen app is on its screen
})
ipcRenderer.on('shell', (_, m) => { if (m.do === 'page' && m.page) location.hash = m.page })

addEventListener('DOMContentLoaded', () => {
  document.documentElement.style.setProperty('--shell-pad', '64px')     // room for the shadow; same number as PAD in main.js
  let last = ''
  const look = () => {
    const cap = document.querySelector('[data-drag]'), box = cap && cap.getBoundingClientRect(), up = box && box.height && cap.dataset.tall ? cap.dataset.tall - box.height : 0      // it is on its way to another height: where it and what stands on it will be, not where they are now. What stands beside it stays
    const rects = [...document.querySelectorAll('[data-solid]')].sort((a, b) => b.hasAttribute('data-drag') - a.hasAttribute('data-drag')).map(e => [e, e.getBoundingClientRect()]).filter(([, r]) => r.width && r.height)
      .map(([e, r]) => ({ x: r.x, y: Math.round(100 * (r.y - (e.id === 'wipe' || e.id === 'undo' ? 0 : up))) / 100, w: r.width, h: Math.round(100 * (r.height + (e === cap ? up : 0))) / 100 }))
    if ((rects.length || last) && JSON.stringify(rects) !== last) { last = JSON.stringify(rects); tell('rects', rects) }
  }
  const sizes = new ResizeObserver(look)
  // the five bars of #mark move 30 times a second while it works, and never anything around them: no reason to measure the page
  const watch = () => { document.querySelectorAll('[data-solid]').forEach(e => sizes.observe(e)); look() }
  new MutationObserver(l => l.every(m => m.target.closest?.('#mark')) || watch()).observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ['data-solid', 'data-tall', 'hidden', 'class', 'style'] })
  addEventListener('resize', look); addEventListener('transitionend', look); watch()

  let from = null, moving = false
  const over = () => { try { if (from && from.el && from.el.hasPointerCapture(from.id)) from.el.releasePointerCapture(from.id) } catch {} if (moving) tell('drop'); if (from) tell('held', false); from = null; moving = false }
  addEventListener('pointerdown', e => {
    if (e.button) return
    if (e.target.closest('input,textarea,[contenteditable]')) ipcRenderer.invoke('typing', true)        // he clicks back into a text box
    tell('held', true); from = { x: e.screenX, y: e.screenY, id: e.pointerId, el: null }
    if (e.target.closest('[data-drag]') && !e.target.closest('button,a,input,textarea,select,[contenteditable],[data-still]')) from.el = e.target
  }, true)
  addEventListener('pointermove', e => {
    if (from && !e.buttons && e.isTrusted) return over()           // the button was let go where this page could not see it
    if (!from || !from.el || moving || Math.hypot(e.screenX - from.x, e.screenY - from.y) < 4) return
    moving = true; try { from.el.setPointerCapture(from.id) } catch {}
    tell('drag')
  }, true)
  for (const end of ['pointerup', 'pointercancel']) addEventListener(end, over, true)
})
