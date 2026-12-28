/* A stand-in for Electron, for shell_test.py: enough of it for src/shell/main.js to run in plain node, with made-up monitors and no window.
   What to do once the bar is up is in do.js, in the folder it is given. */
const E = require('events'), Module = require('module'), path = require('path'), fs = require('fs')
const all = [], socks = [], log = []
let displays = [{ id: 1, bounds: { x: 0, y: 0, width: 1920, height: 1080 }, workArea: { x: 0, y: 0, width: 1920, height: 1040 }, scaleFactor: 1 }]
class Win extends E {
  constructor(o) { super(); Object.assign(this, { o, b: { x: o.x, y: o.y, width: o.width, height: o.height }, vis: false, dead: false, sent: [], loads: [], through: null }); all.push(this)
    this.webContents = Object.assign(new E(), { setAudioMuted() {}, setWindowOpenHandler() {}, send: (c, m) => this.sent.push(m), sendInputEvent: e => this.sent.push(e), isAudioMuted: () => false }); this.webContents.win = this }
  static getAllWindows() { return all.filter(w => !w.dead) }
  static fromWebContents(p) { return p.win }
  live() { if (this.dead) throw new TypeError('Object has been destroyed') }
  setContentProtection() { this.live() } loadURL(u) { this.live(); this.loads.push(u); return Promise.resolve() } isDestroyed() { return this.dead } getNativeWindowHandle() { return Buffer.alloc(8, 1) }
  setAlwaysOnTop() { this.live() } setIgnoreMouseEvents(v) { this.live(); this.through = v } showInactive() { this.live(); this.vis = true } show() { this.live(); this.vis = true } hide() { this.live(); this.vis = false } isVisible() { return this.vis } moveTop() { this.live() }
  getBounds() { this.live(); return { ...this.b } } setBounds(b) { this.live(); this.b = { ...b } } setFocusable() {} setSkipTaskbar() {} focus() {} isFocused() { return true } isMaximized() { return false } isMinimized() { return false }
  destroy() { if (!this.dead) { this.dead = true; this.emit('closed') } }
}
const dist = (d, p) => Math.hypot(Math.max(d.bounds.x - p.x, 0, p.x - d.bounds.x - d.bounds.width + 1), Math.max(d.bounds.y - p.y, 0, p.y - d.bounds.y - d.bounds.height + 1))
const over = (d, r) => Math.max(0, Math.min(d.bounds.x + d.bounds.width, r.x + r.width) - Math.max(d.bounds.x, r.x)) * Math.max(0, Math.min(d.bounds.y + d.bounds.height, r.y + r.height) - Math.max(d.bounds.y, r.y))
const S = Object.assign(new E(), { mouse: { x: 5, y: 5 }, getCursorScreenPoint: () => S.mouse, getAllDisplays: () => [...displays], getPrimaryDisplay: () => displays[0], dipToScreenRect: (_, r) => ({ ...r }), screenToDipRect: (_, r) => ({ ...r }), screenToDipPoint: p => p,
  getDisplayNearestPoint: p => [...displays].sort((a, b) => dist(a, p) - dist(b, p))[0], getDisplayMatching: r => [...displays].sort((a, b) => over(b, r) - over(a, r))[0] })
const app = Object.assign(new E(), { setName() {}, setAppUserModelId() {}, setPath() {}, commandLine: { appendSwitch() {} }, whenReady: () => Promise.resolve(), requestSingleInstanceLock: () => true, releaseSingleInstanceLock() {}, exit: c => { log.push('exit ' + c); process.exit(c) }, setAccessibilitySupportEnabled() {} })
const ipc = Object.assign(new E(), { handle(n, f) { ipc[n] = f } })
class Tray extends E { setToolTip() {} setContextMenu(m) { this.menu = m } destroy() {} }
const ses = { setPermissionRequestHandler() {}, setPermissionCheckHandler() {}, setDevicePermissionHandler() {}, setSpellCheckerLanguages() {}, webRequest: { onBeforeRequest() {} }, on() {}, flushStorageData() {} }
const electron = { app, BrowserWindow: Win, Menu: { setApplicationMenu() {}, buildFromTemplate: t => t }, Tray, ipcMain: ipc, nativeImage: { createFromPath: p => p }, nativeTheme: {}, screen: S, session: { defaultSession: ses }, systemPreferences: { getAnimationSettings: () => ({ prefersReducedMotion: true }) } }
const load = Module._load; Module._load = (n, ...a) => n === 'electron' ? electron : load(n, ...a)
process.getCreationTime = () => Date.now()
global.WebSocket = class { constructor(u) { this.url = u; this.readyState = 0; this.out = []; socks.push(this); setTimeout(() => { this.readyState = 1; this.onopen() }, 1) } send(t) { this.out.push(JSON.parse(t)) } close() { this.readyState = 3; this.onclose() } }
const later = ms => new Promise(r => setTimeout(r, ms)); process.kill = (p, s) => { log.push('killed');  }
const x = { all, socks, log, S, app, later, screens: d => { displays = d }, order: m => socks.at(-1).onmessage({ data: JSON.stringify({ t: 'shell', ...m }) }), said: () => socks.flatMap(s => s.out), middle: w => [w.b.x + 380, w.b.y + 760 - 64],
  tell: (w, kind, data) => ipc.emit('shell', { sender: w.webContents, senderFrame: { origin: 'http://127.0.0.1:47999' } }, kind, data) }
/* "hold" in shell.json: another program has the file open. 0: only at the first look, 1: until the bar is up, 2: all the time */
const FILE = path.join(process.argv.find(a => a.startsWith('--data=')).slice(7), 'shell.json'), read = fs.readFileSync
let hold = fs.existsSync(FILE) ? JSON.parse(read(FILE, 'utf8')).hold : undefined, looks = 0
fs.readFileSync = (f, ...a) => { if (String(f) === FILE && hold !== undefined && (hold || !looks++)) throw Object.assign(new Error('EBUSY: resource busy or locked, open'), { code: 'EBUSY' }); return read(f, ...a) }
const todo = read(path.join(path.dirname(FILE), 'do.js'), 'utf8'), real = fs.read
fs.read = (fd, b, at, n, pos, done) => fd === 0 ? setTimeout(() => done(null, b.write('KEY 1\n', at)), 20) : real(fd, b, at, n, pos, done)
process.argv.push('--port=47999'); require('../src/shell/main.js')
;(async () => {
  await later(80); const bar = all[0], out = {}
  bar.emit('ready-to-show'); bar.webContents.emit('did-finish-load'); x.tell(bar, 'rects', [{ x: 275, y: 642, w: 210, h: 54 }]); if (hold === 1) hold = undefined
  await new (Object.getPrototypeOf(async () => {}).constructor)('x', 'bar', 'out', todo)(x, bar, out)
  console.log(JSON.stringify(out)); process.exit(0)
})().catch(e => { console.error(e); process.exit(1) })
