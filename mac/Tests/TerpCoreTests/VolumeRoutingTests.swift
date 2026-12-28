import Foundation
import Testing
@testable import TerpCore
@Suite struct VolumeRouting {
    final class Sink: Services {
        var did:[String] = []
        func serve(_ step: Step, _ screen: Screen?) throws -> String {
            did.append(step.act + ":" + (step.string("act") ?? ""))
            return ""
        }
        func facts() -> String { "" }
    }
    static let plan = "{\"do\":\"set\",\"id\":1,\"value\":\"40\"}\n{\"do\":\"done\",\"expect\":[{\"id\":1,\"value\":\"40\"}]}"
    @Test func routing() async {
        for (goal, labels, expected) in [
            ("Set the volume to 40",["Music volume","Voice volume"],"ask"),
            ("Set volume to 40",["Voice volume","Music volume"],"ask"),
            ("Set Voice volume to 40",["Music volume","Voice volume"],"Voice volume"),
            ("Set Voice volume to 40",["Voice volume","Music volume"],"Voice volume"),
            ("Set the volume to 40",["Voice volume"],"Voice volume"),
            ("Set the system volume to 40",["Voice volume","Music volume"],"system"),
            ("Set the volume to 40",["Text size"],"system"),
            ("Set microphone volume to 40",["Text size"],"mic"),
            ("Set Spotify volume to 40",["Voice volume","Music volume"],"player")
        ] {
            let s = Fake(labels.enumerated().map { Row(id:$0.offset+1,kind:.field,label:$0.element,value:"10") })
            let sink = Sink()
            let (p,brain) = pilot(Desk(s),[Self.plan],sink)
            let r = await p.run(goal,direct:true)
            if expected == "ask" { #expect(r?.status == .ask && s.did.isEmpty && sink.did.isEmpty) }
            else if expected == "system" { #expect(sink.did == ["pc:volume"] && s.did.isEmpty) }
            else if expected == "mic" { #expect(sink.did == ["sound:level"] && s.did.isEmpty) }
            else if expected == "player" { #expect(sink.did == ["music:volume"] && s.did.isEmpty) }
            else { #expect(s.did == ["set \(expected)=40"] && sink.did.isEmpty && r?.status == .done) }
        }
    }
    @Test func clarify() async {
        let s = Fake([Row(id:1,kind:.field,label:"Music volume",value:"10"),Row(id:2,kind:.field,label:"Voice volume",value:"20")])
        let sink = Sink()
        let (p,_) = pilot(Desk(s),[Self.plan],sink)
        let first = await p.run("Set volume to 40",direct:true)
        let second = await p.run("Voice volume",talk:["user: Set volume to 40","assistant: Which volume?"],direct:true)
        #expect(first?.status == .ask && second?.status == .done && s.did == ["set Voice volume=40"] && sink.did.isEmpty)
    }

    @Test func changedContextAndImmediateStop() async {
        for change in ["hint","user edit","order","window","page","disabled","partial","lost field","duplicate","stop"] {
            let s = Fake([Row(id:1,kind:.field,label:"Music volume",value:"10"),Row(id:2,kind:.field,label:"Voice volume",value:"20")])
            s.isBrowser = true; s.url = "https://example.invalid/mix"
            let sink = Sink()
            let (p,_) = pilot(Desk(s),[Self.plan],sink)
            let first = await p.run("Set volume to 40",direct:true)
            #expect(first?.status == .ask)
            switch change {
            case "hint": s.rows[1].hint = "Headphones"
            case "user edit": s.rows[1].value = "21"
            case "order": s.rows.reverse()
            case "window": s.key = 17
            case "page": s.livePage = "https://example.invalid/other"
            case "disabled": s.rows[1].enabled = false
            case "partial": s.partial = true
            case "lost field": s.rows.removeLast()
            case "duplicate": s.rows[0].label = "Voice volume"
            default: p.halt()
            }
            let r = await p.run("Voice volume",direct:true)
            #expect(s.did.isEmpty && sink.did.isEmpty)
        }
    }
    @Test func probeAndLastInstantChange() async {
        let s = Fake([Row(id:1,kind:.field,label:"Voice volume",value:"10")])
        let sink = Sink()
        let (p,_) = pilot(Desk(s),[Self.plan],sink)
        let probe = await p.run("Set volume to 4",quick:true,direct:true)
        #expect(probe == nil && s.did.isEmpty && sink.did.isEmpty)
        var reads = 0
        s.onRead = { screen in
            reads += 1
            if reads == 2 { screen.rows[0].label = "Music volume" }
        }
        let outcome = await p.run("Set Voice volume to 40",direct:true)
        #expect(outcome?.status != .done && s.did.isEmpty && sink.did.isEmpty)
    }

    @Test func otherCommandsAndDuplicateNames() async {
        for reply in ["Voice", "Voice volume", "turn the volume up", "Set system volume to 45", "Set Music volume to 25"] {
            let s = Fake([Row(id:1,kind:.field,label:"Music volume",value:"10"),Row(id:2,kind:.field,label:"Voice volume",value:"20")])
            let sink = Sink()
            let (p,_) = pilot(Desk(s),[Self.plan],sink)
            _ = await p.run("Set volume to forty",direct:true)
            let probe = await p.run("Voice",quick:true,direct:true)
            #expect(probe == nil && s.did.isEmpty && sink.did.isEmpty)
            let r = await p.run(reply,direct:true)
            #expect(r?.status == .done)
            switch reply {
            case "turn the volume up": #expect(sink.did == ["pc:louder"] && s.did.isEmpty)
            case "Set system volume to 45": #expect(sink.did == ["pc:volume"] && s.did.isEmpty)
            case "Set Music volume to 25": #expect(s.did == ["set Music volume=25"] && sink.did.isEmpty)
            default: #expect(s.did == ["set Voice volume=40"] && sink.did.isEmpty)
            }
        }
        for rows in [[Row(id:1,kind:.field,label:"Voice volume"),Row(id:2,kind:.field,label:"Voice volume")],
                     [Row(id:1,kind:.field,label:"Voice volume",value:"a draft")],
                     [Row(id:1,kind:.field,label:"Music volume",value:"10")],
                     [Row(id:1,kind:.field,label:"Voice volume",enabled:false)]] {
            let s = Fake(rows), sink = Sink()
            let (p,_) = pilot(Desk(s),[Self.plan],sink)
            let result = await p.run("Set Voice volume to 40",direct:true)
            #expect(result?.status == .ask && s.did.isEmpty && sink.did.isEmpty)
        }
    }

    @Test func anUnrelatedCommandCannotBecomeAFieldChoice() async {
        let s = Fake([Row(id: 1, kind: .field, label: "Open Calculator volume", value: "10"),
                      Row(id: 2, kind: .field, label: "Voice volume", value: "20")])
        let sink = Sink()
        let desk = Desk(s)
        let (p, _) = pilot(desk, [Self.plan], sink)
        let request = await p.run("Set volume to 40", direct: true)
        #expect(request?.status == .ask)
        _ = await p.run("Open Calculator", direct: true)
        #expect(s.did.isEmpty && sink.did.isEmpty)
        #expect(desk.did.contains("open calculator"))
    }
}
