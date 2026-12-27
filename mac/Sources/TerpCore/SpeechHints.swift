import Foundation

/// A snapshot for on-device recognition. Revalidate it without keeping a
/// mutable Screen or reading the controls again on every focus check.
public struct SpeechHints: Sendable {
    public let names: [String]
    public let current: @Sendable () -> Bool

    /// Retire the previous lookup before reopening the listener. A fresh
    /// request must be made after the microphone and the cut have changed.
    public static func setMuted(_ muted: Bool, on ears: Ears, reload: () -> Void) {
        ears.revokeHints()
        ears.muted = muted
        ears.cut()
        if !muted { reload() }
    }

    final class Wake: @unchecked Sendable {
        private let lock = NSLock()
        private var asked = false
        func claim() -> Bool {
            lock.withLock {
                guard !asked else { return false }
                asked = true
                return true
            }
        }
    }

    public static func read(app: String, bundle: String, routines: [String], closed: Closed,
                            trusted: @escaping @Sendable () -> Bool,
                            finderWindows: (@Sendable () -> Int?)? = nil,
                            window: @escaping @Sendable () -> Screen?, apps: () -> [String]) -> SpeechHints? {
        read(app: app, bundle: bundle, routines: routines, closed: closed, trusted: trusted, finderWindows: finderWindows, window: window,
             apps: apps, wake: { ($0 as? AXScreen)?.wakeForHints() == true })
    }

    static func read(app: String, bundle: String, routines: [String], closed: Closed,
                     trusted: @escaping @Sendable () -> Bool, finderWindows: (@Sendable () -> Int?)? = nil,
                     window: @escaping @Sendable () -> Screen?,
                     apps: () -> [String], wake: (Screen) -> Bool) -> SpeechHints? {
        let rules = closed.all
        guard !Task.isCancelled, !bundle.isEmpty, !MacDesktop.offLimits(bundle),
              closed.cover(app: app, bundle: bundle, title: "", browser: false) == nil else { return nil }
        let check: @Sendable () -> Bool
        let rows: [Row]
        if let finderWindows {
            // A missing screen alone is inconclusive. Only a verified empty
            // Finder desktop can take this path, never a failed window read.
            guard bundle == "com.apple.finder" else { return nil }
            check = { !Task.isCancelled && closed.all == rules && trusted() && finderWindows() == 0 }
            guard check() else { return nil }
            rows = []
        } else if trusted() {
            guard let s = window(), s.bundle == bundle, !s.isClosed, !Task.isCancelled else { return nil }
            // AX flattens the title during read(). Compare the two raw
            // snapshots exactly, even if two documents differ only in spacing.
            let key = s.key, title = s.title, browser = s.isBrowser
            let same: @Sendable () -> Screen? = {
                guard !Task.isCancelled, closed.all == rules, trusted(), let now = window(),
                      now.key == key, now.bundle == bundle, now.isBrowser == browser,
                      !now.isClosed, now.title == title else { return nil }
                return now
            }
            let initial = browser ? s.currentPage : ""
            let page: String
            if browser && initial.isEmpty {
                // Only ask Chromium to expose the page. It may still have no URL,
                // be private, or have lost focus by the time it answers.
                guard closed.cover(app: app, bundle: bundle, title: title, browser: true) == nil,
                      same() != nil, wake(s), let ready = same() else { return nil }
                page = ready.currentPage
                guard !page.isEmpty, same()?.currentPage == page else { return nil }
            } else { page = initial }
            guard !browser || !page.isEmpty,
                  closed.cover(app: app, bundle: bundle, title: title, url: page, browser: browser) == nil,
                  !Task.isCancelled, trusted(), closed.all == rules else { return nil }
            do {
                if browser, let native = s as? AXScreen { try native.readHintPage(page) }
                else { try s.read() }
            } catch { return nil }
            guard !Task.isCancelled, !s.isClosed, s.title.flat == title.flat, !browser || s.url == page else { return nil }
            rows = s.rows
            check = {
                guard let now = same() else { return false }
                return !browser || now.currentPage == page
            }
        } else {
            // No Accessibility access. Never ask for a window or reuse its rows.
            rows = []
            check = { !Task.isCancelled && closed.all == rules && !trusted() }
        }
        let names = Ears.localHints(routines: routines, rows: rows, apps: apps(), closed: closed)
        guard check() else { return nil }
        return SpeechHints(names: names, current: check)
    }
}
