/// A snapshot for on-device recognition. Revalidate it without keeping a
/// mutable Screen or reading the controls again on every focus check.
public struct SpeechHints: Sendable {
    public let names: [String]
    public let current: @Sendable () -> Bool

    public static func read(app: String, bundle: String, routines: [String], closed: Closed,
                            trusted: @escaping @Sendable () -> Bool,
                            window: @escaping @Sendable () -> Screen?, apps: () -> [String]) -> SpeechHints? {
        let rules = closed.all
        guard !Task.isCancelled, !bundle.isEmpty, !MacDesktop.offLimits(bundle),
              closed.cover(app: app, bundle: bundle, title: "", browser: false) == nil else { return nil }
        let check: @Sendable () -> Bool
        let rows: [Row]
        if trusted() {
            guard let s = window(), s.bundle == bundle, !s.isClosed, !Task.isCancelled else { return nil }
            // AX flattens the title during read(). Compare the two raw
            // snapshots exactly, even if two documents differ only in spacing.
            let key = s.key, title = s.title, browser = s.isBrowser
            let page = browser ? s.currentPage : ""
            guard !browser || !page.isEmpty,
                  closed.cover(app: app, bundle: bundle, title: title, url: page, browser: browser) == nil,
                  !Task.isCancelled, trusted(), closed.all == rules else { return nil }
            do { try s.read() } catch { return nil }
            guard !Task.isCancelled, !s.isClosed, s.title.flat == title.flat, !browser || s.url == page else { return nil }
            rows = s.rows
            check = {
                guard !Task.isCancelled, closed.all == rules, trusted(), let now = window(),
                      now.key == key, now.bundle == bundle, now.isBrowser == browser,
                      !now.isClosed, now.title == title else { return false }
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
