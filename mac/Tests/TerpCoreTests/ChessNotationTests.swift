import CoreGraphics
import Testing
@testable import TerpCore

// A browser exposes the squares and the adjacent score as separate buttons.
func splitChessRows(_ frame: CGRect, moves: [String] = ["1.", "e4", "e5", "2.", "Nf3", "d6"]) -> [Row] {
    let unit = min(frame.width, frame.height) / 12
    var rows: [Row] = []
    func add(_ label: String, _ x: CGFloat, _ y: CGFloat, _ size: CGFloat, kind: Kind = .button) {
        let rect = CGRect(x: frame.minX + unit * x, y: frame.minY + unit * y, width: unit * size, height: unit * size)
        rows.append(Row(id: rows.count + 1, kind: kind, label: label, frame: rect))
    }
    for (file, letter) in "abcdefgh".enumerated() {
        for rank in 1...8 { add("\(letter)\(rank)", CGFloat(file + 1), CGFloat(10 - rank), 1) }
    }
    for (i, cell) in moves.enumerated() {
        add(cell, 9.5 + CGFloat(i % 3) * 0.8, 3 + CGFloat(i / 3) * 0.6, 0.5, kind: i % 3 == 0 ? .text : .button)
    }
    return rows
}

@Suite struct ChessNotationTests {
    private let frame = CGRect(x: 0, y: 0, width: 1000, height: 1000)
    private func line(_ text: String, _ x: CGFloat = 200) -> Sight.Line {
        Sight.Line(text, CGRect(x: x, y: 120, width: 80, height: 20))
    }
    private func board(_ text: [String], side: [String] = [], rows: [Row] = []) -> ChessMatch.Board {
        let primary = (["Your turn"] + text).map { line($0) }
        let view = Sight(image: nil, lines: primary + side.map { line($0, 860) }, frame: frame)
        return ChessMatch.Board(view, rows)
    }

    @Test func aGroupedHistoryKeepsEveryMove() {
        let expected = ["1.e4 e5", "2.Nf3 Nc6"]
        let grouped = board(["1. e4 e5 2. Nf3 Nc6"])
        #expect(grouped.notation == expected)
        #expect(grouped.recordedPly == 4)
        #expect(grouped.advanced(from: board(["1. e4 e5"])))
        #expect(board(["1.e4 e5 2.Nf3 Nc6"]).notation == expected)
        #expect(board(["1.e4 1...e5 2.Nf3", "2... Nc6"]).notation == expected)
        #expect(board(["1. e4 e5", "2. Nf3"]).notation == ["1.e4 e5", "2.Nf3"])
        #expect(board(["1.e4 e5 2.Nf3 Nc6", "private chat"]).notation == expected)
    }

    @Test func overlappingAccessibilityAndImageRowsMustAgree() {
        let ax = Row(id: 1, kind: .text, label: "1.e4 e5 2.Nf3 Nc6", frame: line("").at)
        #expect(board(["2.Nf3 Nc6", "1.e4 e5"], rows: [ax]).notation == ["1.e4 e5", "2.Nf3 Nc6"])
        #expect(board(["1.d4 d5"], rows: [ax]).notation.isEmpty)
        let cells = ["1.", "e4", "e5", "2.", "Nf3", "Nc6"].enumerated().map {
            Row(id: $0.offset, kind: .button, label: $0.element, frame: line("").at)
        }
        #expect(board([], rows: cells).notation == ["1.e4 e5", "2.Nf3 Nc6"])
    }

    @Test func longAccessibilityScoreMustAgreeWithEveryImageRow() {
        let moves = ["e4 e5", "Nf3 Nc6", "Bb5 a6", "Ba4 Nf6", "O-O Be7", "Re1 b5",
                     "Bb3 d6", "c3 O-O", "h3 Nb8", "d4 Nbd7", "c4 c6", "cxb5 axb5",
                     "Nc3 Bb7", "Bg5 b4", "Nb1 h6", "Bh4 c5", "dxe5 Nxe4", "Bxe7 Qxe7",
                     "exd6 Qf6", "Nbd2 Nxd6"]
        let turns = moves.enumerated().map { "\($0.offset + 1).\($0.element)" }
        let label = turns.joined(separator: " ")
        func ax(_ text: String) -> Row {
            Row(id: 1, kind: .text, label: text, frame: line("").at)
        }
        #expect(label.utf8.count > 160)
        let grouped = board([], rows: [ax(label)])
        #expect(grouped.notation == turns)
        #expect(grouped.recordedPly == 40)
        #expect(board(turns, rows: [ax(label)]).notation == turns)
        var conflicting = turns
        conflicting[2] = "3.Bc4 a6"
        #expect(board(conflicting, rows: [ax(label)]).notation.isEmpty)

        // Even complete OCR cannot rescue a damaged or mixed local score.
        for invalid in [label + " private chat", label + " 21.", label + " 21.Nxe5…",
                        label + " 22.Qe2#", label + " 21...Qe2#", "1." + String(repeating: "x", count: 170),
                        label + String(repeating: " ", count: 8192) + "21.Nxe5"] {
            #expect(board(turns, rows: [ax(invalid)]).notation.isEmpty)
            #expect(board([], rows: [ax(invalid)]).recordedPly == 0)
        }
    }

    @Test func aPreviousGameCannotSupplyMissingMoves() {
        let previous = ["Previous game", "1.d4 d5 2.c4 e6"]
        #expect(board([], side: previous).notation.isEmpty)
        #expect(board(["2.Nf3 Nc6"], side: previous).notation.isEmpty)
        #expect(board(["1.e4 e5"], side: previous).notation == ["1.e4 e5"])
    }

    @Test func oneAdjacentTableCanFollowTheGridButCannotOwnItsResult() {
        let rows = splitChessRows(frame)
        let start = board([], rows: rows)
        #expect(start.canSuggest && start.hasBoundHistory && start.recordedPly == 4)
        var named = rows
        for i in 0..<64 { named[i].label = "Square " + rows[i].label }
        let namedBoard = board([], rows: named)
        #expect(namedBoard.hasAdjacentTable && namedBoard.notation == start.notation)
        #expect(start.notation == ["1.e4 e5", "2.Nf3 d6"])
        let moved = frame.offsetBy(dx: -320, dy: 110)
        let turn = Sight.Line("Your turn", line("").at.offsetBy(dx: -320, dy: 110))
        let view = Sight(image: nil, lines: [turn], frame: moved)
        let next = ChessMatch.Board(view, splitChessRows(moved, moves: ["1.", "e4", "e5", "2.", "Nf3", "d6", "3.", "Bc4", "Nf6"]), tracking: start)
        #expect(next.advanced(from: start) && next.follows(start) && next.recordedPly == 6)
        let finish = ChessMatch.Board(Sight(image: nil, lines: [line("White won", 860), line("1-0", 860)], frame: frame), rows, tracking: start)
        #expect(finish.localResults(replacing: start).isEmpty && finish.localScores(replacing: start).isEmpty)
        let local = ChessMatch.Board(Sight(image: nil, lines: [line("White won")], frame: frame), [], tracking: start)
        #expect(local.confirms("White won", replacing: start))
        let replay = ChessMatch.Board(Sight(image: nil, lines: [line("White won"), line("Previous game", 860)], frame: frame), rows, tracking: start)
        #expect(replay.localResults(replacing: start).isEmpty)
        let changed = splitChessRows(frame, moves: ["1.", "d4", "e5", "2.", "Nf3", "d6"])
        let swapped = ChessMatch.Board(Sight(image: nil, lines: [line("White won")], frame: frame), changed, tracking: start)
        #expect(swapped.localResults(replacing: start).isEmpty)
    }

    @Test func aLocalPrintedScoreTakesPriorityOverSeparateMoveButtons() {
        let buttons = Array(splitChessRows(frame).dropFirst(64))
        let start = board(["1. d4 d5"], side: ["Previous game"], rows: buttons)
        #expect(start.hasBoundHistory && !start.hasAdjacentTable && start.canSuggest)
        #expect(start.notation == ["1.d4 d5"] && start.recordedPly == 2)
        let view = Sight(image: nil, lines: [line("Your turn"), line("1. d4 d5 2. c4 e6")], frame: frame)
        let after = ChessMatch.Board(view, buttons, tracking: start)
        #expect(after.advanced(from: start) && after.notation == ["1.d4 d5", "2.c4 e6"])
        let prior = board([], rows: splitChessRows(frame))
        let substituted = ChessMatch.Board(view, buttons, tracking: prior)
        #expect(substituted.lostTurn && substituted.notation.isEmpty)
        let wrong = board(["Previous game", "1. d4 d5"], rows: buttons)
        #expect(!wrong.canSuggest && wrong.notation.isEmpty)
        let gap = board(["2. c4 e6"], rows: buttons)
        #expect(gap.lostTurn && !gap.canSuggest && gap.notation.isEmpty)
    }

    @Test(arguments: ["Previous game:", "LAST MATCH.", "Other game :", "Past match…", "Game history:", "Move history", "Analysis", "Replay", "Game review"])
    func aHistoryHeadingDisqualifiesOnlyItsOwnColumn(_ heading: String) {
        let rows = splitChessRows(frame)
        let buttons = Array(rows.dropFirst(64))
        let score = "1. d4 d5"
        let live = board([score], side: [heading], rows: buttons)
        #expect(live.canSuggest && live.notation == ["1.d4 d5"])
        let misplaced = board([heading, score], rows: buttons)
        #expect(misplaced.lostTurn && !misplaced.canSuggest && misplaced.notation.isEmpty)
        #expect(board([heading, score]).notation.isEmpty)
        #expect(board([], side: [heading], rows: rows).lostTurn)
        let overGrid = Sight(image: nil, lines: [line("Your turn"), line(heading, 480)], frame: frame)
        #expect(ChessMatch.Board(overGrid, rows).lostTurn)

        let label = Row(id: 101, kind: .button, label: heading, frame: line("").at)
        let cells = ["1.", "d4", "d5"].enumerated().map {
            Row(id: 102 + $0.offset, kind: .button, label: $0.element, frame: line("").at.offsetBy(dx: 0, dy: 200))
        }
        #expect(board([], side: [heading], rows: cells).notation == ["1.d4 d5"])
        #expect(board([], rows: [label] + cells).lostTurn)
        let value = Row(id: 105, kind: .text, label: "", value: heading, frame: label.frame)
        let view = Sight(image: nil, lines: [line("Your turn"), line(score)], frame: frame)
        let changed = ChessMatch.Board(view, [value] + buttons, tracking: live)
        #expect(changed.lostTurn && !changed.advanced(from: live) && changed.notation.isEmpty)
        let result = Sight(image: nil, lines: [line("White won")], frame: frame)
        #expect(ChessMatch.Board(result, [label], tracking: live).localResults(replacing: live).isEmpty)
    }

    @Test func aLabelledSidebarCannotAdvanceAnUnboundBoard() {
        let start = board([], side: ["Previous game:", "1. d4 d5"])
        let later = board([], side: ["Previous game:", "1. d4 d5 2. c4 e6"])
        #expect(!later.advanced(from: start) && later.recordedPly == 0)
    }

    @Test func aCollapsedHistoryBelowTheLiveRowsDoesNotClaimThem() {
        let turn = Sight.Line("Your turn", CGRect(x: 200, y: 110, width: 80, height: 20))
        let score = Sight.Line("1. d4 d5", CGRect(x: 200, y: 220, width: 80, height: 20))
        let view = Sight(image: nil, lines: [turn, score], frame: frame)
        let live = ChessMatch.Board(view, [])
        func showing(_ bounds: CGRect, tracking prior: ChessMatch.Board? = nil) -> ChessMatch.Board {
            let button = Row(id: 100, kind: .button, label: "Previous game:", frame: bounds)
            return ChessMatch.Board(view, [button], tracking: prior)
        }
        let below = CGRect(x: 200, y: 710, width: 80, height: 20)
        let first = showing(below), again = showing(below, tracking: live)
        #expect(first.canSuggest && first.notation == ["1.d4 d5"])
        #expect(again.follows(live) && again.notation == live.notation && !again.advanced(from: live))
        for bounds in [CGRect.zero, below.offsetBy(dx: 0, dy: -690), below.offsetBy(dx: 0, dy: -450),
                       CGRect(x: 240, y: 210, width: 500, height: 520)] {
            let ambiguous = showing(bounds, tracking: live)
            #expect(ambiguous.lostTurn && ambiguous.notation.isEmpty)
        }
    }

    @Test func aDistantHistoryButtonDoesNotHideTheFinishAfterTheBoardDisappears() {
        let wide = CGRect(x: 0, y: 0, width: 1800, height: 900)
        let view = Sight(image: nil, lines: [line("Your turn")], frame: wide)
        let live = ChessMatch.Board(view, splitChessRows(wide))
        #expect(live.hasAdjacentTable)
        func finish(_ bounds: CGRect, at x: CGFloat = 200) -> ChessMatch.Board {
            let winner = Sight(image: nil, lines: [line("White won", x)], frame: wide)
            let button = Row(id: 100, kind: .button, label: "Previous game", frame: bounds)
            return ChessMatch.Board(winner, [button], tracking: live)
        }
        let outside = CGRect(x: 1500, y: 100, width: 150, height: 25)
        #expect(finish(outside).confirms("White won", replacing: live))
        #expect(!finish(outside, at: 1480).confirms("White won", replacing: live))
        for bounds in [CGRect.zero, line("").at, line("", 520).at, line("", 780).at,
                       CGRect(x: 860, y: 100, width: 680, height: 25)] {
            #expect(finish(bounds).localResults(replacing: live).isEmpty)
        }
    }

    @Test func aHistoryHeadingOverTheNewWinnerRulesItOutEvenOutsideTheOldBoard() {
        let wide = CGRect(x: 0, y: 0, width: 1800, height: 900)
        let view = Sight(image: nil, lines: [line("Your turn", 670)], frame: wide)
        let grid = CGRect(x: 525, y: 0, width: 1275, height: 900)
        let live = ChessMatch.Board(view, splitChessRows(grid))
        #expect(live.hasAdjacentTable)

        // The old grid started at 600. After it disappears, the winner
        // at 470 is near the old turn at 710 but underneath a replay label.
        let label = Row(id: 90, kind: .button, label: "Previous game:", frame: CGRect(x: 380, y: 70, width: 80, height: 20))
        let end = Sight(image: nil, lines: [line("White won", 430)], frame: wide)
        let replay = ChessMatch.Board(end, [label], tracking: live)
        let clean = ChessMatch.Board(end, [], tracking: live)
        #expect(clean.confirms("White won", replacing: live))
        #expect(replay.localResults(replacing: live).isEmpty)
        #expect(!clean.confirms("White won", replacing: live, pending: replay))

        let score = Sight(image: nil, lines: [line("White won", 670), line("1-0", 430)], frame: wide)
        let mixed = ChessMatch.Board(score, [label], tracking: live)
        #expect(mixed.confirms("White won", replacing: live))
        #expect(mixed.localScores(replacing: live).isEmpty && mixed.finalScore("White won", replacing: live) == nil)
        #expect(ChessMatch.Board(score, [], tracking: live).finalScore("White won", replacing: live) == "1-0")
    }

    @Test func aWideWindowDoesNotExtendTheReachOfAHistoryButton() {
        let wide = CGRect(x: 0, y: 0, width: 3000, height: 900)
        let view = Sight(image: nil, lines: [line("Your turn")], frame: wide)
        let rows = splitChessRows(wide)
        func withHeading(_ x: CGFloat) -> ChessMatch.Board {
            let label = Row(id: 90, kind: .button, label: "Previous game", frame: CGRect(x: x, y: 50, width: 50, height: 20))
            return ChessMatch.Board(view, rows + [label])
        }
        // The board spans 75...675 and the score spans 712.5...870.
        for x: CGFloat in [0, 1080] {
            let live = withHeading(x)
            #expect(live.hasAdjacentTable && live.canSuggest && live.notation == ["1.e4 e5", "2.Nf3 d6"])
        }
        #expect(withHeading(50).lostTurn)
        #expect(withHeading(860).lostTurn)
        #expect(withHeading(880).lostTurn) // Ten points beyond the last move.
        #expect(withHeading(900).canSuggest)
    }

    @Test func aShortLastRowDoesNotOwnTheBlankSpaceBesideIt() {
        let window = CGRect(x: 0, y: 0, width: 1000, height: 900)
        let view = Sight(image: nil, lines: [line("Your turn")], frame: window)
        func read(_ x: CGFloat, _ y: CGFloat, replied: Bool = false) -> ChessMatch.Board {
            let moves = ["1.", "e4", "e5", "2.", "Nf3"] + (replied ? ["d6"] : [])
            var rows = splitChessRows(window, moves: moves)
            rows[68].frame.size.width = 27.5 // Nf3 ends at 800. The first pair ends at 870.
            let header = CGRect(x: x, y: y, width: 1000 - x, height: 20)
            rows.append(Row(id: 90, kind: .button, label: "Previous game", frame: header))
            return ChessMatch.Board(view, rows)
        }
        let collapsed = read(865, 350)
        #expect(collapsed.canSuggest && collapsed.notation == ["1.e4 e5", "2.Nf3"])
        #expect(read(865, 350, replied: true).lostTurn)
        #expect(read(780, 350).lostTurn)
        #expect(read(865, 100).lostTurn)

        func finish(_ x: CGFloat, _ y: CGFloat, id: Int = 90) -> ChessMatch.Board {
            let end = Sight(image: nil, lines: [line("White won")], frame: window)
            let header = CGRect(x: x, y: y, width: 1000 - x, height: 20)
            let button = Row(id: id, kind: .button, label: "Previous game", frame: header)
            return ChessMatch.Board(end, [button], tracking: collapsed)
        }
        let same = finish(865, 350)
        var remembered = collapsed
        let reply = read(900, 350, replied: true)
        #expect(reply.hasAdjacentTable)
        remembered.rememberHistory(reply)
        let winner = Sight(image: nil, lines: [line("White won")], frame: window)
        func ending(_ x: CGFloat) -> ChessMatch.Board {
            let header = CGRect(x: x, y: 350, width: 1000 - x, height: 20)
            let button = Row(id: 90, kind: .button, label: "Previous game", frame: header)
            return ChessMatch.Board(winner, [button], tracking: remembered)
        }
        #expect(ending(900).confirms("White won", replacing: remembered))
        #expect(ending(865).localResults(replacing: remembered).isEmpty)
        #expect(!ending(900).confirms("White won", replacing: remembered, pending: ending(865)))
        #expect(same.confirms("White won", replacing: collapsed))
        #expect(same.confirms("White won", replacing: collapsed, pending: same))
        for changed in [finish(865, 100), finish(865, 350, id: 91), finish(780, 350), finish(200, 110)] {
            #expect(changed.localResults(replacing: collapsed).isEmpty)
            #expect(!same.confirms("White won", replacing: collapsed, pending: changed))
        }
    }

    @Test func onlyAClearlySeparateReplayHeaderCanCoexistWithALiveWinner() {
        let turn = CGRect(x: 300, y: 120, width: 60, height: 20)
        let view = Sight(image: nil, lines: [Sight.Line("Your turn", turn)], frame: frame)
        let live = ChessMatch.Board(view, [])
        func result(_ other: String, labelX: CGFloat = 460, left: CGFloat = 430, shift: CGFloat = 0) -> ChessMatch.Board {
            let heading = CGRect(x: labelX, y: 75, width: 80, height: 20)
            let companion = CGRect(x: left, y: 120, width: 480 - left, height: 20)
            let lines = [Sight.Line("Previous game", heading), Sight.Line(other, companion),
                         Sight.Line("White won", turn.offsetBy(dx: shift, dy: 0))]
            return ChessMatch.Board(Sight(image: nil, lines: lines, frame: frame), [], tracking: live)
        }
        let finish = result("Game over")
        #expect(finish.localResults(replacing: live) == ["White won"])
        #expect(finish.confirms("White won", replacing: live))
        let counter = ChessMatch.Board(Sight(image: nil, lines: [Sight.Line("Move 5", turn)], frame: frame), [])
        #expect(counter.hasStatus && finish.localResults(replacing: counter).isEmpty)
        #expect(result("Black won").localResults(replacing: live).isEmpty)
        #expect(result("Checkmate").localResults(replacing: live).isEmpty)
        #expect(result("Game over", labelX: 490).localResults(replacing: live).isEmpty)
        #expect(result("Game over", left: 368).localResults(replacing: live).isEmpty)
        #expect(result("Game over", shift: 40).localResults(replacing: live).isEmpty)
    }

    @Test func aResultCanReplaceTheTurnInADraggedWindowWithTheScoreStillVisible() {
        let start = board([], rows: splitChessRows(frame))
        let moved = frame.offsetBy(dx: 1420, dy: -450)
        func result(_ x: CGFloat) -> ChessMatch.Board {
            let label = Sight.Line("White won", line("", x).at.offsetBy(dx: 1420, dy: -450))
            let view = Sight(image: nil, lines: [label], frame: moved)
            return ChessMatch.Board(view, splitChessRows(moved), tracking: start)
        }
        #expect(result(200).confirms("White won", replacing: start))
        #expect(!result(860).confirms("White won", replacing: start))
    }

    @Test func resizingTheBoardStillRequiresTheSameOrientationAndOpening() {
        let start = board([], rows: splitChessRows(frame))
        let smaller = CGRect(x: 0, y: 0, width: 750, height: 750)
        let turn = Sight.Line("Your turn", CGRect(x: 150, y: 90, width: 60, height: 15))
        let view = Sight(image: nil, lines: [turn], frame: smaller)
        let rows = splitChessRows(smaller)
        let same = ChessMatch.Board(view, rows, tracking: start)
        #expect(same.canSuggest && same.notation == start.notation && !same.advanced(from: start))
        var flipped = rows, changed = rows
        for i in 0..<64 { flipped[i].frame = rows[63 - i].frame }
        changed[65].label = "d4"
        for invalid in [flipped, changed] {
            let replacement = ChessMatch.Board(view, invalid, tracking: start)
            #expect(replacement.lostTurn && !replacement.canSuggest)
        }
    }

    @Test func anAmbiguousOrDetachedTableCannotSupplyAdvice() {
        let rows = splitChessRows(frame)
        for heading in ["Previous game", "Game history", "Analysis", "Opponent's turn", "1. d4 d5"] {
            let other = board([], side: [heading], rows: rows)
            #expect(!other.canSuggest && other.notation.isEmpty)
        }
        var swapped = rows, offscreen = rows, detached = rows
        swapped.swapAt(1, 2) // AX order is immaterial, physical identity matters.
        #expect(board([], rows: swapped).hasBoundHistory)
        swapped[1].label = rows[1].label
        swapped[2].label = rows[2].label
        offscreen[0].frame.origin.x = -10
        detached[65].frame.origin.y += 80
        let second = Array(rows[64...])
        for invalid in [Array(rows.dropFirst()), rows + rows, rows + second, swapped, offscreen, detached] {
            let bad = board([], rows: invalid)
            #expect(!bad.canSuggest && bad.notation.isEmpty && !bad.hasBoundHistory)
        }
    }

    @Test func onlyAnIndependentPrintedLineLocatesMateInsideATallScore() {
        let turn = CGRect(x: 200, y: 450, width: 80, height: 20)
        let live = ChessMatch.Board(Sight(image: nil, lines: [
            Sight.Line("Your turn", turn), Sight.Line("3. Bc4 Nf6", turn.offsetBy(dx: 0, dy: 30))
        ], frame: frame), [])
        let score = "1.e4 e5 2.Qh5 Nc6 3.Bc4 Nf6 4.Qxf7#"
        let group = CGRect(x: 200, y: 100, width: 80, height: 400)
        let last = CGRect(x: 200, y: 480, width: 80, height: 20)
        let move = Sight.Line("4. Qxf7#", last)
        func result(_ lines: [Sight.Line], in bounds: CGRect, label: String? = nil) -> ChessMatch.Board {
            let winner = Sight.Line("White won", last.offsetBy(dx: 0, dy: -30))
            let view = Sight(image: nil, lines: [winner] + lines, frame: frame)
            let row = Row(id: 1, kind: .text, label: label ?? score, frame: bounds)
            return ChessMatch.Board(view, [row], tracking: live)
        }
        func mate(_ lines: [Sight.Line]) -> String? {
            result(lines, in: group).matingMove("White won", replacing: live, after: live.recordedPly)
        }
        let first = result([move], in: group)
        #expect(mate([move]) == "4.Qxf7#")
        #expect(result([move], in: group).matingMove("White won", replacing: live, after: 6, pending: first) == "4.Qxf7#")
        #expect(mate([]) == nil)
        #expect(mate([Sight.Line("4. Qh5#", last)]) == nil)
        #expect(mate([Sight.Line("4. Qxf7+", last)]) == nil)
        #expect(result([move], in: group, label: String(score.dropLast()) + "+")
            .matingMove("White won", replacing: live, after: 6) == nil)
        #expect(result([move], in: group, label: "4. Qxf7#")
            .matingMove("White won", replacing: live, after: 6) == nil)
        #expect(mate([move, Sight.Line("4. Qxf7 Ke7", last)]) == nil)
        #expect(mate([move, move]) == nil)
        #expect(mate([Sight.Line(move.text, last.offsetBy(dx: 640, dy: 0))]) == nil)
        #expect(result([move], in: group.offsetBy(dx: 0, dy: -40))
            .matingMove("White won", replacing: live, after: 6) == nil)
    }

    @Test func incompleteOrMixedTextNeedsAnotherSource() {
        let invalid: [[String]] = [
            [], ["1...e5"], ["2.Nf3 Nc6"], ["1.e4", "2.Nf3 Nc6"],
            ["1.e4 e5 3.Bb5"], ["1.e4 1...e5 Nf3"], ["1.e4 e5", "Move 4"],
            ["1.e4 e5", "2.Nf3 Nc6 private chat"], ["1.e4 e5", "2. unreadable"],
            ["1.e4 e5", "1.d4 d5"], ["1.e4 e5", "257.Nf3 Nc6"]
        ]
        for text in invalid { #expect(board(text).notation.isEmpty) }
        let white = Sight(image: nil, lines: [line("White to move"), line("1.e4")], frame: frame)
        #expect(ChessMatch.Board(white, [], goal: "Play chess as White").notation.isEmpty)
    }

    @Test func aPendingMoveNeedsAComparableUnchangedHistory() {
        let before = board(["1. e4 e5"])
        let unchanged = board(["1. e4 e5"])
        #expect(!before.changedHistory(from: unchanged))
        #expect(board(["1. d4 d5"]).changedHistory(from: before))
        #expect(board([], side: ["1. e4 e5"]).changedHistory(from: before))
        #expect(board([]).changedHistory(from: before))
        #expect(before.changedHistory(from: board([])))
        #expect(!board([]).changedHistory(from: board([])))
    }
}
