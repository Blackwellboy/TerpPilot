import Foundation
import Testing
@testable import TerpCore

@Suite struct VolumeLiteral {
    @Test func literalFields() async {
        let plan = #"{"do":"set","id":1,"value":"Volume 40"}"# + "\n" + #"{"do":"done","expect":[{"id":1,"value":"Volume 40"}]}"#
        for goal in ["Set title to Volume 40", "Write Volume 40", "Type Volume 40", "Set subject to Volume 40"] {
            let s = Fake([Row(id:1,kind:.field,label:goal.contains("subject") ? "Subject" : "Title")])
            let sink = VolumeRouting.Sink(), desk = Desk(s)
            s.at = 1
            let (p,_) = pilot(desk,[plan],sink)
            let r = await p.run(goal,direct:true)
            #expect(r?.status == .done)
            #expect(s.did == ["set \(s.rows[0].label)=Volume 40"] && sink.did.isEmpty)
        }
    }
}
