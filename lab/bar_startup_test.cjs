// Run with node lab/bar_startup_test.cjs. No browser, device, network or wall clock.
const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs'), vm = require('node:vm'), path = require('node:path')
const page = fs.readFileSync(process.argv[2] || path.join(__dirname, '../src/ui/capsule.html'), 'utf8')
const script = page.split('<script>')[1].split('</script>')[0]
const noop = () => {}
const drain = () => new Promise(resolve => setImmediate(resolve))
function pending() {
  let resolve, reject
  const promise = new Promise((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}
function stream() {
  const track = { stops: 0, stop() { this.stops++ } }
  return { track, getTracks: () => [track], getAudioTracks: () => [track] }
}
function element() {
  const handlers = {}
  return {
    dataset: {}, children: [], childNodes: [], firstChild: { setAttribute: noop },
    lastChild: {}, lastElementChild: {}, value: '', textContent: '', offsetWidth: 60,
    style: { setProperty: noop }, classList: { toggle: noop, add: noop, remove: noop, contains: () => false },
    getContext: () => ({ measureText: text => ({ width: 6 * text.length }) }),
    setAttribute: noop, append: noop, remove: noop, focus: noop, querySelector: x => x === 'kbd' ? {textContent:'Alt'} : null,
    appendChild(child) { this.childNodes.push(child); return child },
    replaceChildren() { this.childNodes = [] },
    addEventListener(event, fn) { handlers[event] = fn },
    requestSubmit() { this.onsubmit({ preventDefault: noop }) },
    click() {
      assert.ok(!this.hidden && !this.disabled, this.textContent + ' unavailable')
      let stopped = false
      const e = { detail: 1, pointerId: 12, stopImmediatePropagation() { stopped = true } }
      this.onpointerdown?.(e)
      handlers.click?.(e)
      if (!stopped) this.onclick(e)
    }
  }
}
function bar(voice = 'chatgpt', firstOffer) {
  const controls = {}, events = {}, sent = [], mics = [], peers = []
  const $ = id => controls[id] ||= element()
  let clock = 10000
  class Peer {
    constructor() { peers.push(this); this.iceGatheringState = 'complete' }
    addTrack() {}
    createDataChannel() { return this.dc = {} }
    async createOffer() { return peers.length === 1 && firstOffer ? firstOffer.promise : { sdp: 'fake' } }
    async setLocalDescription(offer) { this.localDescription = offer }
    setRemoteDescription() { this.answer = pending(); return this.answer.promise }
    close() { this.closed = true }
  }
  const context = vm.createContext({
    window: { shell: {} }, document: {
      getElementById: $, body: element(), documentElement: element(), createElement: element,
      querySelectorAll: () => [], hasFocus: () => false
    },
    navigator: { mediaDevices: {
      addEventListener: noop, enumerateDevices: async () => [{ kind: 'audioinput' }],
      getUserMedia() { const mic = pending(); mics.push(mic); return mic.promise }
    } },
    performance: { now: () => clock }, location: { search: '?preview' }, URLSearchParams,
    matchMedia: () => ({ matches: true }), ResizeObserver: class { observe() {} },
    setTimeout: noop, setInterval: noop, clearTimeout: noop, clearInterval: noop,
    localStorage: {}, RTCPeerConnection: Peer, addEventListener: (name, fn) => { events[name] = fn },
    wire: { readyState: 1, send(data) { sent.push(JSON.parse(data)) } }
  })
  const run = text => vm.runInContext(text, context)
  // Keep paint, call, hang, the message dispatcher, form and click handlers intact.
  run(script.replace("stir();say('Waking up'", `
    ws=wire; more=grow=above=far=fit=weigh=steps=roomy=none;
    sound=async()=>{}; listen=cue=blip=none;
    meter=()=>({}); tap=()=>({close:none});
    ctx={createMediaStreamDestination:()=>({stream:{}}),close:none};
    stir();say('Waking up'`))
  const push = message => context.window.preview(message)
  push({t: 'ready', voice})
  function enter() {
    events.keydown({target: $('box'), code: 'Enter', key: 'Enter', preventDefault: noop})
    events.keyup({code: 'Enter'})
  }
  return { $, run, mics, peers, push, enter, later: ms => clock += ms, sent: type => sent.filter(m => m.t === type) }
}
test('a short job keeps the limited Claude sign-in action until the plan changes', () => {
  const { $, push, sent, later } = bar('none')
  const main = $('main')
  push({t: 'limited', on: true, fix: 'claude', text: 'Sign in with a Claude plan'})
  assert.equal(main.textContent, 'Sign in')
  $('write').click()
  $('box').value = 'open the calculator'
  $('box').oninput()
  assert.equal(main.textContent, 'Send')
  main.click()
  assert.deepEqual(sent('type'), [{t: 'type', text: 'open the calculator'}])
  push({t: 'job', text: 'open the calculator'})
  assert.equal(main.textContent, 'Stop')
  push({t: 'result', status: 'done', text: 'Done: opened calculator', ms: 30})
  later(800)
  assert.equal(main.textContent, 'Sign in')
  main.click()
  assert.deepEqual(sent('signin'), [{t: 'signin', who: 'claude'}])
  push({t: 'limited', on: true, fix: '', text: 'Check Claude settings'})
  assert.equal(main.textContent, 'Type')
  push({t: 'limited', on: true, fix: 'claude', text: 'Sign in with a Claude plan'})
  push({t: 'job', text: 'start timer'})
  main.click()
  assert.deepEqual(sent('stop'), [{t: 'stop'}])
  push({t: 'limited', on: false, fix: '', text: 'Everything works again'})
  push({t: 'result', status: 'stopped', text: 'Stopped', ms: 50})
  assert.equal(main.textContent, 'Type')
})
test('a transient Try anyway action still clears when a job starts', () => {
  const { $, push } = bar('none')
  push({t: 'limited', on: true, fix: 'anyway', text: 'No connection to Claude'})
  assert.equal($('main').textContent, 'Try anyway')
  push({t: 'job', text: 'start timer'})
  push({t: 'result', status: 'done', text: 'Done: started timer', ms: 30})
  assert.equal($('main').textContent, 'Type')
})
for (const phase of ['microphone', 'answer']) {
  test('work controls during pending ' + phase, async () => {
    const { $, run, push, mics, later, sent, enter } = bar()
    const call = run('call()')
    const current = stream()
    if (phase === 'answer') { mics[0].resolve(current); await call }
    $('write').click()
    $('box').value = 'first draft'
    $('box').oninput()
    assert.equal($('main').textContent, 'Send')
    $('main').click()
    push({t: 'job', text: 'first draft'})
    $('write').click()
    $('box').value = 'next task'
    $('box').oninput()
    for (const yes of [true, false]) {
      const of = yes ? 'q1' : 'q2'
      push({t: 'hold', what: 'Keep preview', of})
      later(700)
      $(yes ? 'yes' : 'no').click()
      push({t: 'held', yes})
      assert.equal($('box').value, 'next task')
    }
    assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q1', yes: true}, {t: 'answer', of: 'q2', yes: false}])
    assert.equal($('main').textContent, 'Stop')
    $('main').click()
    push({t: 'stopping'})
    assert.equal($('main').disabled, true)
    assert.deepEqual(sent('stop'), [{t: 'stop'}])
    push({t: 'result', status: 'stopped', text: 'Stopped', ms: 10})
    enter()
    if (phase === 'microphone') { mics[0].resolve(current); await call }
    push({t: 'failed', of: sent('offer')[0].of, why: 'Connection dropped'})
    assert.deepEqual(sent('type').map(m => m.text), ['first draft', 'next task'])
    assert.equal(current.track.stops, 1)
  })
}
test('late microphone after sleep is released without a new offer', async () => {
  const { run, mics, push, sent } = bar()
  const old = run('call()'), stale = stream()
  push({t: 'ended', why: 'Asleep', kept: true})
  mics[0].resolve(stale)
  await old
  assert.equal(stale.track.stops, 1)
  assert.deepEqual(sent('offer'), [])
  assert.ok(run('!pc&&!mic&&!opening'))
})
test('late rejection of the previous remote description leaves the replacement call alone', async () => {
  const { run, mics, push, peers, sent } = bar()
  const first = run('call()')
  mics[0].resolve(stream())
  await first
  const of = sent('offer')[0].of
  push({t: 'answer', of, sdp: 'fake'})
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  const current = stream()
  mics[1].resolve(current)
  await drain()
  peers[1].dc.onopen()
  push({t: 'failed', of, why: 'Late'})
  peers[0].answer.reject(new Error('Late failure'))
  await drain()
  assert.equal(current.track.stops, 0)
  assert.ok(run('live()'))
  assert.equal(sent('end').length, 0)
})
test('a second press withdraws the pending microphone request', async () => {
  const { push, mics, sent, run } = bar()
  const stale = stream()
  push({t: 'toggle'})
  push({t: 'toggle'})
  mics[0].resolve(stale)
  await drain()
  assert.equal(stale.track.stops, 1)
  assert.deepEqual(sent('offer'), [])
  assert.ok(run('!mic&&!pc&&!opening'))
})
test('a failed older microphone request cannot end a newer one', async () => {
  const { run, push, mics, sent } = bar()
  const old = run('call()')
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  assert.equal(mics.length, 2)
  mics[0].reject(new Error('Expired microphone'))
  await old
  assert.ok(run('opening'))
  mics[1].resolve(stream())
  await drain()
  assert.equal(sent('offer').length, 1)
  assert.deepEqual(sent('end'), [])
})
test('stale remote audio, open and failure callbacks cannot attach to a later peer', async () => {
  const { run, push, peers, mics, sent } = bar()
  const first = run('call()')
  mics[0].resolve(stream())
  await first
  const of = sent('offer')[0].of
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'failed', of, why: 'Late failure'})
  assert.deepEqual(sent('end'), [])
  push({t: 'again', back: true})
  mics[1].resolve(stream())
  await drain()
  peers[0].ontrack({streams: [stream()]})
  peers[0].dc.onopen()
  push({t: 'answer', of, sdp: 'old'})
  assert.equal(peers[1].answer, undefined)
  assert.equal(peers[1].sound, undefined)
  assert.deepEqual(sent('open'), [])
})
test('current remote failure closes exactly its own stream and preserves a pending question', async () => {
  const { run, push, peers, mics, sent, $, later } = bar()
  const call = run('call()'), current = stream()
  mics[0].resolve(current)
  await call
  push({t: 'job', text: 'Try this'})
  push({t: 'hold', what: 'Keep preview', of: 'q3'})
  push({t: 'answer', of: sent('offer')[0].of, sdp: 'bad'})
  peers[0].answer.reject(new Error('Current failure'))
  await drain()
  assert.ok(run('!pc&&!mic&&!opening&&holding&&!!busy'))
  assert.equal(current.track.stops, 1)
  assert.deepEqual(sent('end'), [{t: 'end', dropped: true, back: false}])
  later(700)
  $('no').click()
  assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q3', yes: false}])
})
test('timeout reconnect preserves work and a pending question until the user answers', async () => {
  const { run, push, peers, mics, sent, $, later } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  push({t: 'job', text: 'Compare examples'})
  push({t: 'hold', what: 'Keep preview', of: 'q4'})
  const card = run('text[0]')
  push({t: 'again'})
  assert.ok(run('holding&&!!busy'))
  assert.equal(run('text[0]'), card)
  assert.deepEqual(sent('end'), [{t: 'end', dropped: true, back: false}])
  later(700)
  $('yes').click()
  push({t: 'held', yes: true})
  assert.deepEqual(sent('answer'), [{t: 'answer', of: 'q4', yes: true}])
  $('main').click()
  assert.deepEqual(sent('stop'), [{t: 'stop'}])
  mics[1].resolve(stream())
  await drain()
  peers[1].dc.onopen()
  assert.equal(sent('open').length, 2)
  assert.equal(sent('answer').length, 1)
  assert.equal(sent('stop').length, 1)
})
test('fresh conversation still ends the old call and retains mute', async () => {
  const { run, push, peers, mics, sent } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  run('hush(true)')
  push({t: 'again', fresh: true})
  assert.deepEqual(sent('end'), [{t: 'end'}])
  const current = stream()
  mics[1].resolve(current)
  await drain()
  peers[1].dc.onopen()
  assert.equal(current.track.enabled, false)
  assert.ok(run('muted&&live()'))
})
test('negotiation rejected after hangup leaves the next negotiation intact', async () => {
  const delayed = pending()
  const { run, push, peers, mics, sent } = bar('chatgpt', delayed)
  const call = run('call()')
  mics[0].resolve(stream())
  await drain()
  assert.equal(peers.length, 1)
  push({t: 'ended', why: 'Dropped', kept: true})
  push({t: 'again', back: true})
  assert.equal(mics.length, 2)
  mics[1].resolve(stream())
  await drain()
  delayed.reject(new Error('Late offer'))
  await call
  assert.equal(sent('offer').length, 1)
  assert.equal(peers[1].closed, undefined)
  assert.deepEqual(sent('end'), [])
})
test('local call opens normally, tap again while acquiring a mic cancels only that attempt', async () => {
  const { run, push, mics, sent } = bar('local')
  function tap() {
    push({t: 'talk', on: true})
    push({t: 'talk', on: false, held: false})
  }
  tap()
  tap()
  const stale = stream()
  mics[0].resolve(stale)
  await drain()
  assert.equal(stale.track.stops, 1)
  assert.equal(sent('offer').length, 0)
  tap()
  mics[1].resolve(stream())
  await drain()
  assert.equal(sent('offer')[0].sdp, 'here')
  push({t: 'answer', of: sent('offer')[0].of, sdp: 'local'})
  assert.ok(run('live()&&pc.here'))
  assert.equal(sent('open').length, 1)
})
test('stale timeout after an explicit end cannot start a new microphone request', async () => {
  const { run, push, peers, mics, sent } = bar()
  const call = run('call()')
  mics[0].resolve(stream())
  await call
  peers[0].dc.onopen()
  push({t: 'toggle'})
  push({t: 'again'})
  assert.equal(mics.length, 1)
  assert.deepEqual(sent('end'), [{t: 'end'}])
})
