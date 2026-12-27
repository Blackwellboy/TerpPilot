import Foundation
import Testing
@testable import TerpCore

@Suite struct AXRadioTests {
    @Test func aTableCanExposeAnImageChoiceWithoutTurningATabIntoARadio() {
        #expect(AXScreen.rowControl("AXRadioButton", subrole: "", web: true))
        #expect(!AXScreen.rowControl("AXRadioButton", subrole: "AXTabButton", web: true))
        #expect(!AXScreen.rowControl("AXRadioButton", subrole: "", web: false))
        #expect(AXScreen.rowControl("AXCheckBox", subrole: "", web: false))
    }

    @Test func onlyTheSameDirectParentCanConnectTwoChoices() {
        let group = AXScreen.radioParent("AXRadioGroup", number: 701)
        let wrapper = AXScreen.radioParent("AXGroup", number: 702)
        let first = AXScreen.webRadio(0, selected: nil, group: group, parent: 701)
        let second = AXScreen.webRadio(nil, selected: true, group: group, parent: 701)
        #expect(first.selected == false && second.selected == true)
        #expect(first.group == 701 && second.group == first.group)
        #expect(AXScreen.webRadio(1, selected: true, group: wrapper, parent: 702).group == nil)
        #expect(AXScreen.webRadio(1, selected: true, group: group, parent: 703).group == nil)
        #expect(AXScreen.webRadio(1, selected: true, group: group, parent: nil).group == nil)
        var row = Row(id: 2, kind: .radio, label: "Ubuntu", selected: true, web: true)
        let text = row.line()
        row.radioGroup = second.group
        #expect(row.line() == text)
    }

    @Test func anUnknownOrConflictingSelectionCannotProveAChange() {
        #expect(AXScreen.webRadio(nil, selected: nil, group: 5, parent: 5).selected == nil)
        #expect(AXScreen.webRadio(2, selected: nil, group: 5, parent: 5).selected == nil)
        #expect(AXScreen.webRadio(0, selected: true, group: 5, parent: 5).selected == nil)
        #expect(AXScreen.webRadio(1, selected: false, group: 5, parent: 5).selected == nil)
    }
}
