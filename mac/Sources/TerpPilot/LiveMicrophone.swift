import AVFoundation
import WebKit
import TerpCore

/// The ChatGPT plan uses WebRTC. The local page has no account data, navigation
/// or microphone permission. Only start() opens the native audio input.
@MainActor final class LiveMicrophone: NSObject, WKScriptMessageHandler, WKNavigationDelegate {
    enum Event { case ready, words(String), ended }
    private let call = CodexCall()
    private var engine: AVAudioEngine?
    private var reader: Task<Void, Never>?
    private var timeout: Task<Void, Never>?
    private var page: WKWebView?
    // WebKit suspends audio in a detached view. Keep the audio document attached
    // even when the main window is closed. This panel never takes focus or clicks.
    private var host: NSPanel?
    private var deliver: ((Event) -> Void)?
    private var ready = false
    private var pending = 0
    var sounding: ((Bool) -> Void)?
    private var replies = LiveReplyQueue()

    func verify() async throws {
        try Task.checkCancellation()
        try await withCheckedThrowingContinuation { (reply: CheckedContinuation<Void, Error>) in
            connect { [weak self] event in
                switch event {
                case .ready: self?.deliver = nil; self?.close(); reply.resume()
                case .ended: reply.resume(throwing: Down("The ChatGPT voice connection failed."))
                case .words: break
                }
            }
        }
    }

    func connect(_ event: @escaping @MainActor (Event) -> Void) {
        deliver = event
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        config.mediaTypesRequiringUserActionForPlayback = []
        config.userContentController.add(self, name: "voice")
        let view = WKWebView(frame: .zero, configuration: config)
        page = view
        let panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 1, height: 1),
                            styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.ignoresMouseEvents = true
        panel.setAccessibilityElement(false)
        panel.hasShadow = false
        panel.hidesOnDeactivate = false
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.contentView = view
        panel.orderBack(nil)
        host = panel
        view.navigationDelegate = self
        view.loadHTMLString(Self.bridge, baseURL: URL(string: "https://localhost/"))
        timeout = Task { [weak self] in
            do { try await Task.sleep(for: .seconds(40)); self?.close() } catch {}
        }
    }

    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { close() }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard page != nil, message.webView === page, message.frameInfo.isMainFrame,
              let body = message.body as? [String: String] else { return }
        if let offer = body["offer"], reader == nil {
            reader = Task { [weak self, call] in
                do {
                    try await call.run(offer: offer) { [weak self] event in
                        guard let self, let view = self.page else { return }
                        switch event {
                        case .answer(let sdp):
                            view.callAsyncJavaScript("await accept(answer)", arguments: ["answer": sdp], in: nil, in: .page) { [weak self] result in
                                if case .failure = result { self?.close() }
                            }
                        case .words(let words): if self.ready { self.deliver?(.words(words)) }
                        case .ended: self.close()
                        case .ready: break
                        }
                    }
                } catch { self?.close() }
            }
        } else if body["state"] == "ready", !ready {
            ready = true; timeout?.cancel()
            deliver?(.ready)
        } else if let state = body["state"], let key = body["key"],
                  ["unheard", "interrupted", "drained"].contains(state) {
            finish(key, state: state)
        } else if body["state"] == "failed" {
            close()
        }
    }

    func start() throws {
        guard ready, engine == nil, AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else {
            throw Down("Allow the microphone in System Settings.")
        }
        let engine = AVAudioEngine()
        let input = engine.inputNode
        try input.setVoiceProcessingEnabled(true)
        let source = input.outputFormat(forBus: 0)
        guard source.sampleRate > 0, source.channelCount > 0,
              let pcm = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 24_000, channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: source, to: pcm) else { throw Down("Check your microphone.") }
        self.engine = engine
        input.installTap(onBus: 0, bufferSize: 2048, format: source) { [weak self] samples, _ in
            guard samples.format == source else { Task { @MainActor in self?.close() }; return }
            let capacity = Double(samples.frameLength) * 24000 / source.sampleRate + 64
            guard capacity <= 48_000, let out = AVAudioPCMBuffer(pcmFormat: pcm, frameCapacity: AVAudioFrameCount(capacity)) else { return }
            var supplied = false
            let status = converter.convert(to: out, error: nil) { _, state in
                if supplied { state.pointee = .noDataNow; return nil }
                supplied = true; state.pointee = .haveData; return samples
            }
            guard status != .error, out.frameLength > 0, let data = out.int16ChannelData?[0] else { return }
            let bytes = Data(bytes: data, count: Int(out.frameLength) * 2)
            Task { @MainActor in self?.send(bytes) }
        }
        try engine.start()
    }

    private func send(_ bytes: Data) {
        guard let page, ready else { return }
        guard pending < 12 else { return close() }
        pending += 1
        page.callAsyncJavaScript("feed(pcm)", arguments: ["pcm": bytes.base64EncodedString()], in: nil, in: .page) { [weak self] result in
            self?.pending -= 1
            if case .failure = result { self?.close() }
        }
    }

    @discardableResult func interruptReply() -> Bool {
        guard let reply = replies.current else { return false }
        finish(reply.key, state: "interrupted")
        return true
    }

    private func finish(_ key: String, state: String) {
        guard let local = replies.finish(key, state: state) else { return }
        if state != "drained" {
            call.cancelSpeech()
            page?.evaluateJavaScript("replies?.cancel()")
        }
        if replies.current != nil {
            startReply() // keep the microphone in playback mode between sentences
            return
        }
        sounding?(false)
        for speak in local { speak() }
    }

    func say(_ text: String, unheard: @escaping () -> Void) -> Bool {
        let first = replies.current == nil
        guard ready, page != nil, replies.append(text, unheard: unheard) else { return false }
        if first {
            sounding?(true)
            startReply()
        }
        return true
    }

    private func startReply() {
        guard let reply = replies.current, let page, ready else { return }
        let key = reply.key
        page.callAsyncJavaScript("return replies.reserve(key)", arguments: ["key": key],
                                 in: nil, in: .page) { [weak self] result in
            guard let self, self.replies.current?.key == key else { return }
            if case .success(let value) = result, value as? Bool == true {
                self.call.say(reply.text)
            } else {
                self.finish(key, state: "unheard")
            }
        }
    }

    func close() {
        guard let view = page else { return }
        interruptReply()
        page = nil; ready = false
        let callback = deliver; deliver = nil
        reader?.cancel(); reader = nil; timeout?.cancel()
        call.close()
        if let engine { engine.inputNode.removeTap(onBus: 0); engine.stop(); self.engine = nil }
        view.configuration.userContentController.removeScriptMessageHandler(forName: "voice")
        view.evaluateJavaScript("shutdown()")
        view.stopLoading()
        host?.orderOut(nil); host?.contentView = nil; host = nil
        callback?(.ended)
    }

    private static let bridge = #"""
    <!doctype html><meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; media-src blob:">
    <script>
    \#(LiveVoice.playbackScript)
    const post = x => window.webkit.messageHandlers.voice.postMessage(x)
    let pc, ctx, output, next = 0, replies, channel, source, stream
    function fail() { post({state:'failed'}) }
    function shutdown() { replies?.cancel(); pc?.close(); ctx?.close() }
    function feed(pcm) {
        const raw = atob(pcm), count = raw.length / 2
        const b = ctx.createBuffer(1, count, 24000), samples = b.getChannelData(0)
        for(let i=0;i<count;i++) {
            const n = raw.charCodeAt(2*i) | raw.charCodeAt(2*i+1)<<8
            samples[i] = (n<<16>>16) / 32768
        }
        const node = ctx.createBufferSource()
        node.buffer = b; node.connect(stream)
        if (next > ctx.currentTime + 1) return fail()
        if (next < ctx.currentTime) next = ctx.currentTime + .06
        node.start(next); next += b.duration
    }
    async function accept(sdp) { await pc.setRemoteDescription({type:'answer',sdp}) }
    async function begin() {
        ctx = new AudioContext()
        const active = ctx.resume()
        stream = ctx.createMediaStreamDestination()
        output = ctx.createGain(); output.gain.value = 0; output.connect(ctx.destination)
        pc = new RTCPeerConnection()
        pc.addTrack(stream.stream.getAudioTracks()[0], stream.stream)
        channel = pc.createDataChannel('oai-events')
        replies = replyGate(output.gain, post, message => {
            try { if (channel.readyState === 'open') channel.send(JSON.stringify(message)) } catch {}
        })
        channel.onmessage = e => replies.event(e.data)
        channel.onopen = () => active.then(() => post({state:'ready'})).catch(fail)
        channel.onerror = channel.onclose = fail
        pc.ontrack = e => {
            source = ctx.createMediaStreamSource(new MediaStream([e.track]))
            source.connect(output)
        }
        pc.onconnectionstatechange = () => {
            if (['failed','closed','disconnected'].includes(pc.connectionState)) fail()
        }
        await pc.setLocalDescription(await pc.createOffer())
        if (pc.iceGatheringState !== 'complete') await new Promise(resolve => {
            pc.onicegatheringstatechange = () => { if (pc.iceGatheringState === 'complete') resolve() }
            setTimeout(resolve, 1500)
        })
        post({offer:pc.localDescription.sdp})
    }
    begin().catch(fail)
    </script>
    """#
}
