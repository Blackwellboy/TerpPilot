import Foundation
import Testing
@testable import TerpCore

@Suite struct ShortVolumeReply {
    @Test func stoppedShortReplies() async {
        let staleSystem = #"{"do":"pc","act":"volume","to":40}"# + "\n" + #"{"do":"done"}"#
        for reply in ["Voice", "Music"] {
            for plan in [VolumeRouting.plan, staleSystem] {
                let s = Fake([Row(id: 1, kind: .field, label: "Music volume", value: "10"),
                              Row(id: 2, kind: .field, label: "Voice volume", value: "20")])
                let sink = VolumeRouting.Sink(), desktop = Desk(s)
                let (p, brain) = pilot(desktop, [plan], sink)
                let first = await p.run("Set volume to 40", direct: true)
                #expect(first?.status == .ask)
                p.halt()
                if reply == "Music" { s.rows = [] } // A closed mixer must not restore the old number.
                let probe = await p.run(reply, quick: true, direct: true)
                #expect(probe == nil)
                let replyResult = await p.run(reply, talk: ["user: Set volume to 40", "assistant: Which volume?"], direct: true)
                #expect(replyResult?.status == .ask && brain.asked.isEmpty)
                #expect(s.did.isEmpty && sink.did.isEmpty && desktop.did.isEmpty)
                let history = ["user: Set volume to 40", "assistant: Which volume?", "user: \(reply)",
                               "assistant: I stopped. Please say the volume field and a new level."]
                let retry = await p.run(reply, talk: history, direct: true)
                #expect(retry?.status == .ask && brain.asked.isEmpty)
                #expect(s.did.isEmpty && sink.did.isEmpty && desktop.did.isEmpty)
                let fresh = await p.run("Set system volume to 25", direct: true)
                #expect(fresh?.status == .done && sink.did == ["pc:volume"] && s.did.isEmpty)
            }
        }
    }
}
