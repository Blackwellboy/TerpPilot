import AppKit
import Darwin
import TerpCore

/// The way in for other programs on this Mac: a socket in Terp's own folder, which only this user can open. It is not on any network.
/// It carries bytes. What they mean is in `Outside`, and what may be done with them in `Reception`.
final class OutsideServer: @unchecked Sendable {
    private let path: String, reception: Reception, lock = NSLock()
    private var door: Int32 = -1, made: ino_t = 0, lines: [Int: Line] = [:], count = 0
    private static let most = 8          // connections at once

    init(folder: URL, house: Reception.House) {
        path = Self.place(folder)
        reception = Reception(house)
    }
    static func place(_ folder: URL) -> String { folder.appendingPathComponent("agents.sock").path }

    /// Gives what is wrong, if anything is.
    func start() -> String? {
        var info = stat()
        if lstat(path, &info) == 0 {
            guard info.st_mode & S_IFMT == S_IFSOCK else { return "There is a file where other agents would come in, so I left that off." }
            unlink(path)                                    // left over from the last time
        }
        let fd = socket(AF_UNIX, SOCK_STREAM, 0)
        guard fd >= 0 else { return "macOS did not let me open a way in for other agents." }
        guard OutsideSocket.with(path, { Darwin.bind(fd, $0, $1) }) == 0, chmod(path, 0o600) == 0, Darwin.listen(fd, 8) == 0 else { Darwin.close(fd); return "macOS did not let me open a way in for other agents." }
        _ = fcntl(fd, F_SETFD, FD_CLOEXEC)
        let mine: ino_t = lstat(path, &info) == 0 ? info.st_ino : 0
        lock.withLock { door = fd; made = mine }
        let t = Thread { [weak self] in
            defer { Darwin.close(fd) }                      // here and nowhere else, so that its number means nothing else while this waits on it
            while self?.isDoor(fd) == true {
                var p = pollfd(fd: fd, events: Int16(POLLIN), revents: 0)
                guard Darwin.poll(&p, 1, 400) > 0 else { continue }
                let one = Darwin.accept(fd, nil, nil)
                if one >= 0 { if let self { self.enter(one) } else { Darwin.close(one) } } else { Thread.sleep(forTimeInterval: 0.2) }
            }
        }
        t.name = "agents"; t.start()
        return nil
    }

    func stop() {
        let (fd, all) = lock.withLock { () -> (Int32, [Line]) in let x = (door, Array(lines.values)); door = -1; lines = [:]; return x }
        guard fd >= 0 else { return }
        var info = stat()                                   // a copy that was started meanwhile, such as after an update, has put its own there
        if lstat(path, &info) == 0, info.st_ino == lock.withLock({ made }) { unlink(path) }          // nobody finds it from here on
        all.forEach { $0.hangUp() }
        let r = reception
        Task { await r.close() }
    }

    private func isDoor(_ fd: Int32) -> Bool { lock.withLock { door == fd } }

    private func enter(_ fd: Int32) {
        var uid = uid_t.max, gid = gid_t.max
        // Only programs of the same user. The folder keeps the others out already, and this is asked of macOS itself.
        guard getpeereid(fd, &uid, &gid) == 0, uid == getuid() else { Darwin.close(fd); return }
        _ = fcntl(fd, F_SETFD, FD_CLOEXEC)
        var on: Int32 = 1, late = timeval(tv_sec: 5, tv_usec: 0)
        setsockopt(fd, SOL_SOCKET, SO_NOSIGPIPE, &on, socklen_t(MemoryLayout<Int32>.size))
        setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &late, socklen_t(MemoryLayout<timeval>.size))          // whoever does not read is not waited for
        let line = lock.withLock { () -> Line? in
            guard door >= 0, lines.count < Self.most else { return nil }
            count += 1; let l = Line(fd, count); lines[count] = l; return l
        }
        guard let line else { Darwin.close(fd); return }
        let who = Caller.behind(OutsideSocket.family(fd), own: Bundle.main.executablePath ?? "", line: line.number)
        let t = Thread { [weak self] in
            self?.listen(line, who)
            line.flush()
            line.hangUp(); line.release()
            guard let self else { return }
            _ = self.lock.withLock { self.lines.removeValue(forKey: line.number) }
            let r = self.reception
            Task { await r.gone(line.number) }
        }
        t.name = "agent"; t.stackSize = 4 << 20; t.start()
    }

    private func listen(_ line: Line, _ who: Caller) {
        var cut = Outside.Lines(), pace = Outside.Pace()
        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "", r = reception
        while let d = OutsideSocket.read(line.fd) {
            for m in cut.add(d) {
                guard pace.take() else { line.say(Outside.fault(nil, -32000, "Too many messages at once")); return }
                switch Outside.hear(m, version: version) {
                case .nothing: break
                case .answer(let a): line.say(a)
                case .cancel(let id): Task { await r.cancel(id, line: line.number) }
                case .call(let id, let c):
                    guard line.begin() else { line.say(Outside.result(id, Outside.Reply("Too many calls at once. Wait for the others first.", bad: true))); continue }
                    Task {
                        let a = await r.call(c, id: id, from: who, line: line.number)
                        line.over(); line.say(Outside.result(id, a))
                    }
                }
            }
            if cut.burst { line.say(Outside.fault(nil, -32600, "The message is too long")); return }
        }
    }

    /// One connection. Its number of the file is closed only once nobody uses it any more, or macOS could have given it to something else.
    /// What goes out has a queue of its own: a program that does not read holds up nobody else, and never the window.
    private final class Line: @unchecked Sendable {
        let fd: Int32, number: Int
        private let lock = NSLock(), out = DispatchQueue(label: "agent.out")
        private var open = true, running = 0
        init(_ fd: Int32, _ number: Int) { self.fd = fd; self.number = number }
        func say(_ t: String) { out.async { [self] in if lock.withLock({ open }), !OutsideSocket.write(fd, Data((t + "\n").utf8), within: 10) { hangUp() } } }
        /// Waits for what was said. Only for the thread that reads.
        func flush() { out.sync {} }
        func begin() -> Bool { lock.withLock { if running >= 6 { return false }; running += 1; return true } }
        func over() { lock.withLock { running -= 1 } }
        func hangUp() { lock.withLock { if open { open = false; _ = Darwin.shutdown(fd, SHUT_RDWR) } } }
        /// By the thread that reads, when it is done.
        func release() { hangUp(); out.async { [self] in Darwin.close(fd) } }
    }
}

/// `TerpPilot --mcp`: what an MCP client starts. It passes lines on between that program and the running app, and holds no rights of its own.
enum OutsideBridge {
    private final class State: @unchecked Sendable {
        let lock = NSLock()
        var fd: Int32 = -1, owed = Outside.Owed()
    }
    static func run() -> Never {
        signal(SIGPIPE, SIG_IGN)
        let state = State(), path = OutsideServer.place(Store().folder), out = NSLock()
        let version = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? ""
        @Sendable func say(_ t: String) { out.withLock { _ = OutsideSocket.write(STDOUT_FILENO, Data((t + "\n").utf8)) } }
        /// The running app, if it lets anybody in.
        func reach() -> Int32? {
            if let fd = state.lock.withLock({ state.fd >= 0 ? state.fd : nil }) { return fd }
            let fd = socket(AF_UNIX, SOCK_STREAM, 0)
            guard fd >= 0 else { return nil }
            var uid = uid_t.max, gid = gid_t.max
            guard OutsideSocket.with(path, { Darwin.connect(fd, $0, $1) }) == 0, getpeereid(fd, &uid, &gid) == 0, uid == getuid() else { Darwin.close(fd); return nil }
            state.lock.withLock { state.fd = fd }
            let t = Thread {
                var cut = Outside.Lines(most: 4 << 20)
                while let d = OutsideSocket.read(fd) {
                    for l in cut.add(d) { state.lock.withLock { state.owed.answered(l) }; say(String(decoding: l, as: UTF8.self)) }
                    if cut.burst { break }
                }
                // It was quit or switched off. Nobody is left waiting.
                let left = state.lock.withLock { () -> [String] in state.fd = -1; return state.owed.lost() }
                Darwin.close(fd)
                left.forEach(say)
            }
            t.stackSize = 4 << 20; t.start()
            return fd
        }
        var cut = Outside.Lines()
        while let d = OutsideSocket.read(STDIN_FILENO) {
            for l in cut.add(d) {
                if let fd = reach() {
                    let sent = state.lock.withLock { () -> Bool in
                        guard state.fd == fd else { return false }
                        state.owed.asked(l)
                        if OutsideSocket.write(fd, l + Data([10])) { return true }
                        Darwin.shutdown(fd, SHUT_RDWR)      // the thread that reads tells it
                        return true
                    }
                    if sent { continue }
                }
                if let a = Outside.offline(l, version: version) { say(a) }
            }
            if cut.burst { say(Outside.fault(nil, -32600, "The message is too long")); exit(1) }
        }
        exit(0)                                             // the client has gone, and with this the app hears it, too
    }
}

private enum OutsideSocket {
    static func with(_ path: String, _ f: (UnsafePointer<sockaddr>, socklen_t) -> Int32) -> Int32 {
        var a = sockaddr_un()
        let bytes = Array(path.utf8), size = MemoryLayout<sockaddr_un>.size
        guard bytes.count < MemoryLayout.size(ofValue: a.sun_path) else { return -1 }
        a.sun_family = sa_family_t(AF_UNIX); a.sun_len = UInt8(size)
        withUnsafeMutableBytes(of: &a.sun_path) { $0.copyBytes(from: bytes) }
        return withUnsafePointer(to: &a) { p in p.withMemoryRebound(to: sockaddr.self, capacity: 1) { f($0, socklen_t(size)) } }
    }
    /// What has arrived. Nothing: it is over.
    static func read(_ fd: Int32) -> Data? {
        var b = [UInt8](repeating: 0, count: 16_384)
        while true {
            let n = Darwin.read(fd, &b, b.count)
            if n > 0 { return Data(b[0..<n]) }
            if n < 0, errno == EINTR { continue }
            return nil
        }
    }
    static func write(_ fd: Int32, _ d: Data, within: Double = .infinity) -> Bool {
        let b = [UInt8](d), from = Date()
        var at = 0
        while at < b.count {
            if Date().timeIntervalSince(from) > within { return false }          // also one that reads a byte now and then
            let start = at, n = b.withUnsafeBytes { Darwin.write(fd, $0.baseAddress! + start, b.count - start) }
            if n > 0 { at += n } else if n < 0, errno == EINTR { continue } else { return false }
        }
        return true
    }
    /// The files of the program at the other end, of the one that started it, and so on.
    static func family(_ fd: Int32) -> [String] {
        var pid = pid_t(0), size = socklen_t(MemoryLayout<pid_t>.size)
        guard getsockopt(fd, SOL_LOCAL, LOCAL_PEERPID, &pid, &size) == 0 else { return [] }
        var out: [String] = []
        for _ in 0..<12 where pid > 1 {
            var b = [UInt8](repeating: 0, count: 4096)
            let n = proc_pidpath(pid, &b, UInt32(b.count))
            out.append(n > 0 ? String(decoding: b[0..<Int(n)], as: UTF8.self) : "")
            var info = proc_bsdinfo()
            let want = Int32(MemoryLayout<proc_bsdinfo>.size)
            guard proc_pidinfo(pid, PROC_PIDTBSDINFO, 0, &info, want) == want else { break }
            pid = pid_t(info.pbi_ppid)
        }
        return out
    }
}
