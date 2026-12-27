import AppKit
import EventKit

/// Reminders through EventKit, and Notes through AppleScript in a process of its own. All that is decided is in ApplesKnack.
enum ApplesMac {
    /// May it be read without macOS asking first?
    static var mayRead: Bool { EKEventStore.authorizationStatus(for: .reminder) == .fullAccess }

    private final class Box<T>: @unchecked Sendable {
        private let lock = NSLock(), over = DispatchSemaphore(value: 0); private var value: T?
        func put(_ v: T) { lock.lock(); value = v; lock.unlock(); over.signal() }
        /// Nothing if it took longer than that.
        func wait(_ seconds: Double, _ stopped: () -> Bool) throws -> T? {
            let late = Date().addingTimeInterval(seconds)
            while over.wait(timeout: .now() + 0.05) == .timedOut { if stopped() { throw Halt() }; if Date() > late { return nil } }
            lock.lock(); defer { lock.unlock() }
            return value
        }
    }

    private static let shut = Trouble("I may not see your reminders. Turn on TerpPilot in System Settings, Privacy & Security, Reminders")
    private static func store(_ stopped: () -> Bool) throws -> EKEventStore {
        let s = EKEventStore()
        if mayRead { return s }
        guard EKEventStore.authorizationStatus(for: .reminder) == .notDetermined else { throw shut }
        let yes = Box<Bool>()
        s.requestFullAccessToReminders { ok, _ in yes.put(ok) }
        guard let ok = try yes.wait(60, stopped) else { throw Trouble("macOS asks whether I may see your reminders. Allow it and say that again") }
        guard ok else { throw shut }
        return s
    }
    /// Some SDKs say that a list always has a name, others that it may have none.
    private static func name(_ c: EKCalendar) -> String { let t: String? = c.title; return t ?? "" }
    private static func lists(_ s: EKEventStore, _ name: String) throws -> [EKCalendar] {
        let all: [EKCalendar] = s.calendars(for: .reminder)
        if name.isEmpty { return all }
        switch ApplesKnack.pick(name, all.map { ApplesMac.name($0) }) {
        case .one(let i): return [all[i]]
        case .none: throw Trouble("there is no list called \(name.cut(60).json) in Reminders")
        case .many(let i): throw Trouble(ApplesKnack.several(i.map { ApplesMac.name(all[$0]) }, "lists"))
        }
    }

    static func open(_ list: String, _ stopped: () -> Bool) throws -> [ApplesKnack.Item] {
        let s = try store(stopped), these: [EKCalendar] = try lists(s, list)
        if these.isEmpty { return [] }
        let box = Box<[ApplesKnack.Item]>()
        let wanted: NSPredicate = s.predicateForIncompleteReminders(withDueDateStarting: nil, ending: nil, calendars: these)
        _ = s.fetchReminders(matching: wanted) { (found: [EKReminder]?) in
            let all: [EKReminder] = found ?? []
            box.put(all.map { r in ApplesKnack.Item(id: r.calendarItemIdentifier, title: r.title ?? "", due: ApplesMac.when(r.dueDateComponents), repeats: r.hasRecurrenceRules) })
        }
        guard let all = try box.wait(10, stopped) else { throw Trouble("Reminders did not answer") }
        return all
    }
    private static func when(_ d: DateComponents?) -> ApplesWhen? {
        guard let d, let y = d.year, let m = d.month, let day = d.day else { return nil }
        let date = String(format: "%04d-%02d-%02d", y, m, day)
        guard let h = d.hour else { return ApplesWhen(date) }
        return ApplesWhen(date + String(format: " %02d:%02d", h, d.minute ?? 0))
    }

    static func add(_ title: String, _ notes: String, _ due: ApplesWhen?, _ list: String, _ stopped: () -> Bool) throws -> (id: String, list: String) {
        let s = try store(stopped)
        let found: EKCalendar? = list.isEmpty ? s.defaultCalendarForNewReminders() : try lists(s, list).first
        guard let into = found else { throw Trouble("Reminders has no list to add it to") }
        guard into.allowsContentModifications else { throw Trouble("the list \(ApplesMac.name(into)) cannot be changed") }
        let r = EKReminder(eventStore: s)
        r.title = title; r.calendar = into
        if !notes.isEmpty { r.notes = notes }
        if let due {
            var day = due.parts; day.calendar = Calendar(identifier: .gregorian)
            r.dueDateComponents = day
            // Without an alarm the time only stands there, and nothing is heard.
            if due.minute != nil, let at = Calendar(identifier: .gregorian).date(from: due.parts) { r.addAlarm(EKAlarm(absoluteDate: at)) }
        }
        if stopped() { throw Halt() }
        try save(s, r)
        let id = r.calendarItemIdentifier
        let fresh = EKEventStore()          // kept until the end, because a reminder is empty without its store
        guard let back = fresh.calendarItem(withIdentifier: id) as? EKReminder, withExtendedLifetime(fresh, { back.title == title }) else { throw Unsure("Reminders did not show it afterwards. Please look whether it is there") }
        return (id, ApplesMac.name(into))
    }
    private static func save(_ s: EKEventStore, _ r: EKReminder) throws {
        do { try s.save(r, commit: true) } catch { throw Trouble("Reminders did not save that") }
    }
    private static func item(_ s: EKEventStore, _ id: String) throws -> EKReminder {
        guard let r = s.calendarItem(withIdentifier: id) as? EKReminder else { throw Trouble("that reminder is not there any more") }
        return r
    }
    static func check(_ id: String, _ done: Bool) throws {
        let s = EKEventStore(), r = try item(s, id)
        r.isCompleted = done
        try save(s, r)
        let fresh = EKEventStore(), now = try item(fresh, id), kept = withExtendedLifetime(fresh) { now.isCompleted == done }
        guard kept else { throw Trouble("Reminders did not keep that") }
    }
    /// Takes back one that was added here, as long as it is still what it was.
    static func remove(_ id: String, _ title: String) throws {
        let s = EKEventStore(), r = try item(s, id)
        guard r.title == title else { throw Trouble("that reminder was changed since, so I left it as it is") }
        do { try s.remove(r, commit: true) } catch { throw Trouble("Reminders did not let me take that back") }
    }

    /// The fixed script, with these words as its arguments. The first is always one of our own, so none of the user's is taken for an option.
    static func notes(_ words: [String], _ stopped: () -> Bool = { false }) throws -> String {
        let p = Process(), out = Pipe(), wrong = Pipe(), said = Box<Data>(), why = Box<Data>()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
        p.arguments = ["-e", ApplesKnack.script] + words
        p.standardOutput = out; p.standardError = wrong; p.standardInput = FileHandle.nullDevice
        do { try p.run() } catch { throw Trouble("Notes could not be asked") }
        // A long note does not fit into the pipe, so it is read while the script runs.
        DispatchQueue.global().async { said.put(out.fileHandleForReading.readDataToEndOfFile()) }
        DispatchQueue.global().async { why.put(wrong.fileHandleForReading.readDataToEndOfFile()) }
        let changes = !["find", "read"].contains(words.first ?? ""), late = Date().addingTimeInterval(30)
        while p.isRunning {
            if stopped() { p.terminate(); throw Halt() }
            if Date() > late {
                p.terminate()
                if changes { throw Unsure("Notes did not answer in time. Please look whether it is there") }
                throw Trouble("Notes did not answer. If macOS asks whether TerpPilot may control Notes, allow it and say that again")
            }
            Thread.sleep(forTimeInterval: 0.02)
        }
        let text = String(decoding: try said.wait(5, stopped) ?? Data(), as: UTF8.self)
        guard p.terminationStatus == 0 else {
            let e = String(decoding: try why.wait(5, stopped) ?? Data(), as: UTF8.self)
            if e.contains("-1743") { throw Trouble("I may not use Notes. Turn on Notes under TerpPilot in System Settings, Privacy & Security, Automation") }
            if changes, e.contains("-1712") { throw Unsure("Notes did not answer in time. Please look whether it is there") }
            throw Trouble("Notes did not do that")
        }
        return text.hasSuffix("\n") ? String(text.dropLast()) : text          // osascript ends its answer with a line of its own
    }
}
