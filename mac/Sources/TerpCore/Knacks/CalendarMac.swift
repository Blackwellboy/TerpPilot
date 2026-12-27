import AppKit
import EventKit

/// EventKit, and nothing that has to be thought about. All of that is in CalendarKnack.
enum CalendarMac {
    private static let store = EKEventStore()
    private static let lock = NSLock()
    private static let how = "Allow TerpPilot full access in System Settings, Privacy & Security, Calendars"

    static var ready: Bool { EKEventStore.authorizationStatus(for: .event) == .fullAccess }

    static func enter(_ stopped: () -> Bool) throws {
        let status: EKAuthorizationStatus = EKEventStore.authorizationStatus(for: .event)
        if status == .fullAccess { return }
        // What the Mac was told before, it does not ask again.
        guard status == .notDetermined || status == .writeOnly else { throw Trouble("I may not read your calendar. \(how)") }
        let answered = DispatchSemaphore(value: 0)
        store.requestFullAccessToEvents { _, _ in answered.signal() }
        for _ in 0..<200 {
            if stopped() { throw Halt() }
            if answered.wait(timeout: .now() + 0.2) == .success {
                guard ready else { throw Trouble("I may not read your calendar. \(how)") }
                lock.withLock { store.reset() }          // what it had before the permission is empty
                return
            }
        }
        throw Trouble("your Mac still asks whether I may read your calendar. Allow it there and ask me again")
    }

    static func read(_ since: Date, _ until: Date) throws -> [CalendarEntry] {
        lock.lock(); defer { lock.unlock() }
        let wanted: NSPredicate = store.predicateForEvents(withStart: since, end: until, calendars: nil)
        let all: [EKEvent] = store.events(matching: wanted)
        return all.compactMap { e -> CalendarEntry? in
            if e.status == .canceled { return nil }
            let people: [EKParticipant] = e.attendees ?? []
            if people.contains(where: { $0.isCurrentUser && $0.participantStatus == .declined }) { return nil }
            return plain(e)
        }
    }
    private static func plain(_ e: EKEvent) -> CalendarEntry? {
        guard let start: Date = e.startDate, let end: Date = e.endDate else { return nil }
        let id: String? = e.eventIdentifier, title: String? = e.title, calendar: EKCalendar? = e.calendar
        return CalendarEntry(id: id ?? "", title: title ?? "", start: start, end: end, whole: e.isAllDay, place: e.location ?? "", calendar: calendar?.title ?? "", free: e.availability == .free)
    }

    static func add(_ new: CalendarEntry) throws -> CalendarEntry {
        lock.lock(); defer { lock.unlock() }
        guard let calendar: EKCalendar = store.defaultCalendarForNewEvents else { throw Trouble("there is no calendar that new entries can go to. Choose one in the settings of Apple's Calendar") }
        let e = EKEvent(eventStore: store)
        e.calendar = calendar
        e.title = new.title
        e.isAllDay = new.whole
        e.startDate = new.start
        e.endDate = new.whole ? new.end.addingTimeInterval(-1) : new.end
        if !new.place.isEmpty { e.location = new.place }
        do { try store.save(e, span: .thisEvent, commit: true) } catch {
            store.reset()          // or the half of it that is here would go along with the next one
            throw Trouble("the calendar did not take it: \(error.localizedDescription)")
        }
        let id: String? = e.eventIdentifier
        guard let id, let there: EKEvent = store.event(withIdentifier: id), let made = plain(there) else { throw Trouble("I can't find the new entry in your calendar. Please look there") }
        return made
    }

    static func remove(_ made: CalendarEntry) throws {
        lock.lock(); defer { lock.unlock() }
        guard let e: EKEvent = store.event(withIdentifier: made.id) else { return }          // somebody took it out already
        _ = e.refresh()
        guard let now = plain(e), now.title == made.title, now.start == made.start, now.end == made.end, now.place == made.place else { throw Trouble("that entry was changed since, so I left it in your calendar") }
        do { try store.remove(e, span: .thisEvent, commit: true) } catch {
            store.reset()
            throw Trouble("the calendar did not let me take it out: \(error.localizedDescription)")
        }
    }
}
