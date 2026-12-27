"""A fixed replay of the Opera Game for sent_test.py. No engine or chess service.

The page plays Black immediately. Only separate move-number and notation cells
show progress, as in horizon_page_test.table. Check every actual press and the
rendered pieces, independently of the planner's and the page's claimed result.
"""
import json


UCI = tuple("e2e4 e7e5 g1f3 d7d6 d2d4 c8g4 d4e5 g4f3 d1f3 d6e5 f1c4 g8f6 f3b3 d8e7 b1c3 c7c6 c1g5 b7b5 c3b5 c6b5 c4b5 b8d7 e1c1 a8d8 d1d7 d8d7 h1d1 e7e6 b5d7 f6d7 b3b8 d7b8 d1d8".split())
SAN = tuple("e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 Nc3 c6 Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 Rd1 Qe6 Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#".split())
PRESSES = tuple(square for move in UCI[::2] for square in (move[:2], move[2:]))
MATE = "White won by checkmate"
STOP = 10          # after 5...dxe5, before White can play Bc4
POSITIONS = {
    STOP: "rn.qkbnr/ppp..ppp/......../....p.../....P.../.....Q../PPP..PPP/RNB.KB.R",
    34: ".n.Rkb.r/p....ppp/....q.../....p.B./....P.../......../PPP..PPP/..K.....",
}


HTML = """<!doctype html><meta charset="utf-8"><title>Chess practice</title>
<style>
body{font:18px system-ui} h1{font-size:20px}
main{display:grid;grid-template-columns:repeat(8,48px)}
main button{font:30px "Segoe UI Symbol";height:48px;border:0;background:#eae4d8}
main button.dark{background:#a0a8a6} main button.chosen{outline:3px solid orange;z-index:1}
aside{position:absolute;left:420px;top:54px;display:grid;grid-template-columns:38px 72px 72px}
aside>*{height:22px;font:15px system-ui}
</style>
<h1>Your turn</h1><aside></aside><main></main>
<script>
const line = %s, san = %s, hits = [], board = {}, symbols = "♔♕♖♗♘♙♚♛♜♝♞♟";
let at = 0, from = "";
function move(uci) {
    const start = board[uci.slice(0,2)], end = board[uci.slice(2)];
    end.textContent = start.textContent;
    start.textContent = "";
    if (uci === "e1c1") move("a1d1");
}
function play(square) {
    hits.push(square);
    if (at === line.length || from + square !== line[at].slice(0, from ? 4 : 2)) return;
    if (!from) { from = square; board[from].classList.add("chosen"); return; }
    board[from].classList.remove("chosen"); from = "";
    const cell = (tag, text) => {
        const b = document.createElement(tag);
        b.textContent = text;
        document.querySelector("aside").append(b);
    };
    cell("span", (at / 2 + 1) + ".");
    for (let n = 0; n < 2 && at < line.length; n++) {
        move(line[at]); cell("button", san[at++]);
    }
    if (at === line.length) document.querySelector("h1").textContent = "White won by checkmate";
}
for (let r = 8; r; --r) for (let i = 0; i < 8; ++i) {
    const q = "abcdefgh"[i] + r, b = board[q] = document.createElement("button");
    b.setAttribute("aria-label", "Square " + q);
    if ((r+i) %% 2) b.classList.add("dark");
    const pieces = {8:"rnbqkbnr", 7:"pppppppp", 2:"PPPPPPPP", 1:"RNBQKBNR"}[r];
    b.textContent = pieces ? symbols["KQRBNPkqrbnp".indexOf(pieces[i])] : "";
    b.onclick = () => play(q);
    document.querySelector("main").append(b);
}
</script>""" % (json.dumps(UCI), json.dumps(SAN))


def verify(tab, stopped):
    count = STOP if stopped else len(PRESSES)
    hits, cells, pieces, title = tab.js("""[hits.slice(),
        Array.from(document.querySelectorAll('aside > *'), b => b.textContent),
        Array.from(document.querySelectorAll('main button'), b => b.textContent || '.').join(''),
        document.querySelector('h1').textContent]""")
    position = pieces.translate(str.maketrans("♔♕♖♗♘♙♚♛♜♝♞♟", "KQRBNPkqrbnp"))
    expected = [word for i, move in enumerate(SAN[:count]) for word in ([move] if i % 2 else [f"{i // 2 + 1}.", move])]
    if (tuple(hits) != PRESSES[:count] or cells != expected or position != POSITIONS[count].replace("/", "")
            or title != ("Your turn" if stopped else MATE)):
        raise AssertionError((hits, cells, position, title))
