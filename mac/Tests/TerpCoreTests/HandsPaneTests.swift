import Foundation
import Testing
@testable import TerpCore

@Suite struct HandsPaneTests {
    @Test func partialAccessDoesNotMeanThatNothingIsAllowed() {
        let pane = HandsPane.name(27, 3)
        #expect(HandsPane.summary(.all, pane) == "Allowed")
        #expect(HandsPane.summary(.some, pane).contains("selected apps"))
        #expect(HandsPane.summary(.none, pane).contains(pane))
        #expect(HandsPane.summary(.none, HandsPane.name(26, 0)).contains("Accessibility"))
        let limited = HandsPane.blockedDictation(.some, pane)
        #expect(limited.contains("Choose Apps") && limited.contains(pane))
        #expect(!limited.contains("Override System Protections"))
        #expect(!HandsPane.blockedDictation(.none, pane).contains("Choose Apps"))
        #expect(HandsPane.blockedDictation(.none, pane).contains("Add TerpPilot with +"))
        #expect(HandsPane.blockedDictation(.none, pane, bundled: false).contains("terminal"))
        #expect(HandsPane.blockedDictation(.none, pane, app: "Pilot Preview").contains("Add Pilot Preview with +"))
        #expect(!HandsPane.blockedDictation(.all, pane).contains("Allow TerpPilot"))
    }
    @Test func microphoneRecoveryIdentifiesTheProcessThatNeedsPermission() throws {
        var f = Doctor.Facts()
        f.mic = .no
        for path in ["/Applications/TerpPilot.app", "/Users/me/build/debug"] {
            f.place = path
            let check = try #require(Doctor.checks(f).first { $0.name == "Microphone allowed" })
            #expect(!check.ok && check.fix.contains("Microphone"))
            if path.hasSuffix(".app") { #expect(check.fix.contains("switch TerpPilot on")) }
            else { #expect(check.fix.contains("terminal") && !check.fix.contains(path)) }
        }
    }

    @Test func theNameFollowsTheSystem() {
        for v in [(26, 0), (26, 5)] { #expect(HandsPane.name(v.0, v.1) == "Accessibility") }
        for v in [(27, 0), (27, 2)] { #expect(HandsPane.name(v.0, v.1) == "Device Control and Data Access") }
        for v in [(27, 3), (27, 4), (28, 0)] { #expect(HandsPane.name(v.0, v.1) == "System & App Protection Override") }
        #expect(HandsPane.turnOn("TerpPilot", bundled: true, HandsPane.name(27, 2)) == "Turn on TerpPilot in System Settings › Privacy & Security › Device Control and Data Access.")
    }
    /// From 27.3 on there is nothing to turn on until the user has put the app into the list.
    @Test func theNewestPageSaysToAddIt() {
        let new = HandsPane.name(27, 3), t = HandsPane.hint("TerpPilot", new)
        #expect(HandsPane.turnOn("TerpPilot", bundled: true, new) == "Add TerpPilot with + in System Settings › Privacy & Security › System & App Protection Override.")
        #expect(t.contains("Press +") && t.contains("Choose Apps") && t.contains("Remove the old entry"))
        let next = HandsPane.Recovery(URL(fileURLWithPath: "/Applications/TerpPilot.app"), named: "TerpPilot", reach: .none, asked: false, pane: new)
        #expect(!next.prompt && next.hint == t)
    }
    @Test func aSourceBuildNamesTheTerminal() {
        let t = HandsPane.help("TerpPilot", bundled: false, .none, "Accessibility")
        #expect(t.contains("terminal") && !t.contains("Turn on TerpPilot"))
        let source = HandsPane.Recovery(URL(fileURLWithPath: "/build/debug"), named: "TerpPilot", reach: .none, asked: false, pane: "Accessibility")
        #expect(source.app == nil && source.hint == nil && !source.prompt)
    }
    @Test func onceAllowedThereIsNothingToTurnOn() {
        for bundled in [true, false] { #expect(!HandsPane.help("TerpPilot", bundled: bundled, .all, "Accessibility").lowercased().contains("turn")) }
    }
    @Test func theRunningCopyIsAvailableEvenBeforeAllow() throws {
        let copy = URL(fileURLWithPath: "/Other Folder/TerpPilot 2.app")
        for asked in [false, true] {
            let next = HandsPane.Recovery(copy, named: "TerpPilot", reach: .none, asked: asked, pane: HandsPane.name(26, 4))
            #expect(next.app == copy)
            #expect(next.prompt == !asked)
            let hint = try #require(next.hint)
            #expect(hint.contains("not in the list, add it with +"))
            #expect(hint.contains("Already on? Quit and reopen") && hint.contains("Remove the old entry (−), add this copy (+)"))
        }
    }
    @Test func temporaryCopiesNeverOfferTheirPathForAccessibility() throws {
        let mounted = "/private/var/folders/ab/T/AppTranslocation/1234/d/Renamed.app"
        for (path, readOnly, source) in [(mounted, false, "original downloaded app"),
                                        ("/Volumes/Installer/Renamed.app", true, "app from that volume")] {
            for reach in [Trust.Reach.none, .some] {
                for asked in [true, false] {
                    let r = HandsPane.Recovery(URL(fileURLWithPath: path), named: "TerpPilot", reach: reach, asked: asked, readOnly: readOnly)
                    let message = try #require(r.install)
                    #expect(message.contains(source) && message.contains("Open that copy"))
                    #expect(!message.contains(path) && !message.contains("Show app"))
                    #expect(r.label == "Open Applications" && r.app == nil && r.hint == nil && !r.prompt)
                }
            }
        }
        let granted = HandsPane.Recovery(URL(fileURLWithPath: mounted), named: "TerpPilot", reach: .all, asked: true)
        #expect(granted.install == nil && granted.app == nil && !granted.prompt)
    }

    @Test func writableVolumesAndSimilarFolderNamesStillRevealTheRealCopy() {
        for path in ["/Volumes/External/Renamed.app", "/Applications/AppTranslocation/TerpPilot.app", "/Applications/TerpPilot.app"] {
            let url = URL(fileURLWithPath: path)
            let r = HandsPane.Recovery(url, named: "TerpPilot", reach: .none, asked: false, pane: "Accessibility")
            #expect(r.app == url && r.install == nil && r.prompt && r.label == "Allow")
        }
    }

    @Test func chosenAppsDoNotGetStaleEntryAdvice() {
        let copy = URL(fileURLWithPath: "/Applications/TerpPilot.app")
        let some = HandsPane.Recovery(copy, named: "TerpPilot", reach: .some, asked: false)
        #expect(some.app == copy && some.hint == nil && !some.prompt)
        #expect(HandsPane.help("TerpPilot", bundled: true, .some).contains("Choose Apps"))
        let all = HandsPane.Recovery(copy, named: "TerpPilot", reach: .all, asked: true)
        #expect(all.app == nil && all.hint == nil && !all.prompt)
    }
}
