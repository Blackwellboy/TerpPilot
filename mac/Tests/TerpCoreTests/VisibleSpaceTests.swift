import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

/// The window server lists only windows on the active desktop, not those on another Space or minimized.
@Suite struct VisibleSpaceTests {
    private let agent = pid_t(4242)
    private let otherApp = pid_t(5252)
    private let frame = CGRect(x: 120, y: 80, width: 720, height: 480)

    private func shown(_ frame: CGRect, pid: pid_t? = nil, layer: Int = 0) -> [Front.Shown] {
        [.init(number: 31, pid: pid ?? agent, at: frame, layer: layer, title: "Draft")]
    }

    @Test func theWindowOnThisDesktopCounts() {
        #expect(MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame)))
    }

    @Test(arguments: [0, 3, 8, 19]) func appPanelsOnThisDesktopCount(_ layer: Int) {
        #expect(MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, layer: layer)))
    }

    @Test func aWindowOnAnotherDesktopDoesNotCount() {
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: []))
    }

    @Test func anotherAppsWindowAtTheSamePlaceDoesNotCount() {
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, pid: otherApp)))
    }

    @Test func anotherWindowOfTheSameAppDoesNotCount() {
        let elsewhere = CGRect(x: 900, y: 80, width: 720, height: 480)
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(elsewhere)))
    }

    @Test(arguments: [-1, 20, 24, 25, 101, 1000]) func aSystemSurfaceAboveAppWindowsDoesNotCount(_ layer: Int) {
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, layer: layer)))
    }

    @Test func aSystemPanelHostedForTheAppCounts() {
        let host = otherApp
        #expect(MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, pid: host, layer: 8), hostedBy: host))
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, pid: host + 1, layer: 8), hostedBy: host))
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame), hostedBy: host))
    }

    @Test func aHiddenSiblingAtTheSamePositionIsAmbiguous() {
        let hidden = Front.Shown(number: 62, pid: agent, at: frame, layer: 0, title: "Other", visible: false)
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: [hidden]))
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame) + [hidden]))
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: [hidden] + shown(frame)))
        #expect(MacDesktop.isOnScreen(frame, pid: otherApp, among: [hidden] + shown(frame, pid: otherApp)))
    }

    @Test func anUnrecognizedProcessesWindowDoesNotCount() {
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame, pid: otherApp, layer: 8)))
    }

    @Test func aPositionReportedWithRoundingErrorStillCounts() {
        #expect(MacDesktop.isOnScreen(frame, pid: agent, among: shown(frame.offsetBy(dx: 2, dy: -2))))
    }

    @Test func aResizedReportWithinRoundingStillCounts() {
        let rounded = CGRect(x: frame.minX - 2, y: frame.minY, width: frame.width + 2, height: frame.height - 2)
        #expect(MacDesktop.isOnScreen(frame, pid: agent, among: shown(rounded)))
    }

    @Test func aWindowInADifferentPlaceDoesNotCount() {
        let beside = CGRect(x: 120, y: 84, width: 720, height: 480)
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(beside)))
    }

    @Test func aWindowAtTheEdgeOfTheRoundingToleranceDoesNotCount() {
        let shifted = CGRect(x: 123, y: 80, width: 717, height: 480)
        #expect(!MacDesktop.isOnScreen(frame, pid: agent, among: shown(shifted)))
    }

    @Test func noAccessibilityFrameCannotProveVisibility() {
        #expect(!MacDesktop.isOnScreen(nil, pid: agent, among: shown(frame)))
        #expect(!MacDesktop.isOnScreen(.zero, pid: agent, among: shown(.zero)))
    }

    @Test func globalAndWindowCommandsStaySeparate() {
        for action in ["close", "minimize", "full screen", "back", "reload", "next tab"] {
            #expect(MacServices.targetsWindow(Step(["do": "pc", "act": action])))
        }
        for action in ["volume", "mute", "brightness"] {
            #expect(!MacServices.targetsWindow(Step(["do": "pc", "act": action])))
        }
        #expect(!MacServices.targetsWindow(Step(["do": "open", "app": "Notes"])))
    }

    @Test func aPressOnAWindowThatLeftIsBlockedWithoutAHighlight() async {
        let s = Fake([Row(id: 1, kind: .button, label: "Continue")]), other = Fake([]), d = Desk(s)
        other.key = 2; other.app = "Mail"; other.bundle = "test.mail"
        let (p, _) = pilot(d, [#"{"do":"click","id":1}"#])
        var highlights = 0
        p.emit = { event in
            if case .thinking = event { d.front = other }
            if case .touch = event { highlights += 1 }
        }
        let outcome = await p.run("Click Continue in Notes")
        #expect(s.pressed.isEmpty && s.did.isEmpty && highlights == 0 && outcome?.status != .done)
    }

    @Test func aHighlightCannotGiveTheNextWindowThePress() async {
        let button = Row(id: 1, kind: .button, label: "Continue")
        let first = Fake([button]), next = Fake([button]), d = Desk(first)
        next.key = 2
        let (p, _) = pilot(d, [#"{"do":"click","id":1}"#, #"{"do":"click","id":1}"#])
        var highlighted = false
        p.emit = { event in
            if case .touch(_, false) = event { highlighted = true; d.front = next }
        }
        let result = await p.run("Click Continue in Notes")
        #expect(highlighted && first.pressed.isEmpty && next.pressed.isEmpty && result?.status != .done)
    }

    @Test func aReadFailureDoesNotSubstituteAnotherDocument() async {
        let button = Row(id: 1, kind: .button, label: "Continue")
        let first = Fake([button]), next = Fake([button]), d = Desk(first)
        next.key = 2
        let (p, _) = pilot(d, [#"{"do":"click","id":1}"#, #"{"do":"click","id":1}"#])
        var switched = false
        p.emit = { event in
            if case .thinking = event {
                switched = true
                first.readFailure = Trouble("Window stopped answering")
                d.front = next
            }
        }
        let result = await p.run("Click Continue in Notes")
        #expect(switched && first.pressed.isEmpty && next.pressed.isEmpty && result?.status != .done)
    }

    @Test func aMarkOfAWindowThatLeftIsNotDrawn() async {
        let s = Fake([Row(id: 1, kind: .button, label: "Continue")]), other = Fake([]), d = Desk(s)
        other.key = 2; other.app = "Mail"; other.bundle = "test.mail"
        let (p, _) = pilot(d, [#"{"do":"mark","id":1}"#])
        var marks = 0
        p.emit = { event in
            if case .thinking = event { d.front = other }
            if case .mark = event { marks += 1 }
        }
        let outcome = await p.run("Mark Continue in Notes")
        #expect(marks == 0 && outcome?.status != .done)
    }

    @Test func aYesOnAnotherDesktopDoesNotPressOrHighlight() async {
        let s = Fake([Row(id: 1, kind: .button, label: "Send")]), other = Fake([]), d = Desk(s)
        other.key = 2; other.app = "Mail"; other.bundle = "test.mail"
        let (p, _) = pilot(d, [#"{"do":"click","id":1}"#])
        var highlights = 0
        var approvals = 0
        p.emit = { event in
            if case .touch(_, let amber) = event, !amber { highlights += 1 }
        }
        p.approve = { _ in approvals += 1; d.front = other; return true }
        let outcome = await p.run("Click Send in Notes")
        #expect(approvals == 1 && s.pressed.isEmpty && s.did.isEmpty && highlights == 0 && outcome?.status != .done)
    }

    @Test func movingToAVisibleWindowStillAllowsItsButtonToBePressed() async {
        let first = Fake([Row(id: 1, kind: .button, label: "First")]), second = Fake([Row(id: 1, kind: .button, label: "Continue")]), d = Desk(first)
        second.key = 2; d.possible = [first, second]
        let (p, _) = pilot(d, [#"{"do":"window","window":2}"#, #"{"do":"click","id":1}"#, #"{"do":"done","say":"Pressed Continue"}"#])
        _ = await p.run("Switch to the second window and click Continue")
        #expect(d.front === second && first.pressed.isEmpty && second.pressed == [1])
    }

    @Test func continuousScrollStopsWhenItsWindowLeaves() async {
        let s = Fake([]), other = Fake([]), d = Desk(s)
        other.key = 2; other.app = "Mail"; other.bundle = "test.mail"
        let (p, _) = pilot(d, [])
        s.onScroll = { _ in d.front = other }
        _ = await p.run("scroll down until I say stop", quick: true)
        let end = Date().addingTimeInterval(2)
        while p.rolling, Date() < end { try? await Task.sleep(for: .milliseconds(20)) }
        #expect(!p.rolling && s.did == ["scroll creep down"])
    }
}
