"""Dictation in other languages. Keep the punctuation of a complete sentence before a spoken line break. A comma that separates the words from the break command belongs to the command.

    python lab/dictabroad_test.py
"""
from here import LAB, ROOT
import sys
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, outline, styles, tongue
bad, n = [], 0


def check(name, got, want=True):
    global n
    n += 1; ok = got == want
    if not ok: bad.append(name); print("FAIL ", name, "\n        got ", repr(got), "\n        want", repr(want), flush=True)


WRITTEN = dict(        # what was heard -> what is written, or nothing where it stays as it was heard
    de={"Um um die Ecke.": None, "Die die das sagen, haben recht.": None, "Um drei Uhr, nein, um vier.": None, "Das kostet 5 Euro, sorry, 6 Euro.": None, "Am Freitag, no, Samstag.": None, "Ich habe zwanzig Leute, well, dreißig.": None,
        "Wir treffen uns am 3. Mai um 15 Uhr.": None, "Punkt Komma Fragezeichen": None, "Der all caps Modus": None, "Hashtag eins at sign test": None, "quote das unquote ist englisch": None, "Das Meeting ist at at the office.": None,
        "Neue Zeile das ist gut.": "Das ist gut.", "Das ist gut. Neuer Absatz. und weiter": "Das ist gut.\n\nUnd weiter", "Das ist gut, Neuer Absatz. und weiter": "Das ist gut\n\nUnd weiter", "First item Milch, next item Eier": None, "Number one Milch, number two Eier": None, "Bullet point Milch": None, "Heading Einkauf": None,
        "Das war gut. Scratch that. Weiter.": None, "twenty five dollars": None, "test at example dot com": None, "Ist das wahr? ja klar.": None, "P.S. Das war es.": None},
    es={"El lunes, no, el martes.": None, "No, no, no quiero.": None, "A a la casa.": None, "Hola Ana, nueva línea ¿qué tal?": "Hola Ana\n¿qué tal?", "Espera... no sé.": None, "Vamos a las 3. nueva línea luego a casa": "Vamos a las 3.\nLuego a casa", "Vamos a las 3, nueva línea luego a casa": "Vamos a las 3\nLuego a casa",
        "Dr. García viene. Mañana no.": None, "Son las 3, no, las 4.": None, "No. 5 es mejor.": None, "Bullet point leche": None, "coma punto": None},
    fr={"Um, je ne sais pas.": None, "Lundi, non, mardi.": None, "Nous nous voyons à 9 h 30.": None, "Six personnes, no, seven.": None, "On on y va.": None, "Il est 5 h. nouvelle ligne bonjour": "Il est 5 h.\nBonjour", "Il est 5 h, nouvelle ligne bonjour": "Il est 5 h\nBonjour", "Slash dot com": None, "C'est... bon.": None},
    pt={"Um um dia.": None, "Às 3, não, às 4.": None, "A a casa.": None, "Oi. nova linha tudo bem": "Oi.\nTudo bem", "Oi, nova linha tudo bem": "Oi\nTudo bem", "O Sr. Silva veio. Foi bom.": None, "Os os meninos, sorry, meninas.": None},
    it={"I i ragazzi.": None, "Lunedì, no, martedì.": None, "Ciao. nuova riga tutto bene": "Ciao.\nTutto bene", "Ciao, nuova riga tutto bene": "Ciao\nTutto bene", "Costa 5 euro, I mean 6 euro.": None, "Uh oh no no.": None, "A a casa mia.": None})
FIRST = {"Neue Zeile das ist gut.": "\nDas ist gut."}          # at the very beginning the new line stays one, also when it is read again: 0.4 lost it then
CUT = dict(de={"Das ist gut. Das nicht.": "Das ist gut.", "Ich war bei Dr. Meier.": "Ich war bei Dr.", "Warte... nein.": "Warte...", "Eins\nzwei": "Eins\n"}, fr={"C'est... bon.": "C'est..."}, it={"Uno. Due? Tre!": "Uno. Due?"})
FIT = [("de", "Wir kommen am ", "3. Mai um 15 Uhr.", "3. Mai um 15 Uhr."), ("de", "Wir kommen am", "3. Mai um 15 Uhr.", " 3. Mai um 15 Uhr."), ("de", "", "1. Milch\n2. Eier.", "1. Milch\n2. Eier."), ("de", "", "3. Mai.", "3. Mai."),
       ("de", "Das ist ", "Quatsch.", "Quatsch."), ("es", "Hola.", "¿Qué tal?", " ¿Qué tal?"), ("fr", "", "Bonjour Paul.", "Bonjour Paul."), ("it", "Sono le 3.", "Andiamo.", " Andiamo."), ("pt", "Eu moro na ", "Rua 12. É longe.", "Rua 12. É longe.")]


def mandarin():
    cases = {
        "请检查自动换行功能。": None, "请检查自动 换行 功能。": None, "换行符是什么？": None,
        "这里有一个新段落。": None, "一个 新段落": None, "换行 3": None,
        "我不想换行。": None, "请不要 换行。": None, "不要，另起一段。": None, "換行？": None,
        "别，换行。": None, "请别 换行。": None, "你先別，換行。": None, "千万别，另起一段。": None,
        "你可别，换行。": None, "这儿也别，另起一段。": None, "请别 ， 换行。": None,
        "最好别，换行。": None, "这里别 换行。": None, "暂时别，另起一段。": None,
        "区别，换行，说明。": "区别\n说明。", "類別，換行，名稱。": "類別\n名稱。",
        "性别，换行，姓名。": "性别\n姓名。", "級別，換行，姓名。": "級別\n姓名。",
        "今天是 Kids' Day。换行，明天见。": "今天是 Kids' Day。\n明天见。",
        "'Windows' or Linux 都可以。换行，下一项。": "'Windows' or Linux 都可以。\n下一项。",
        "'Windows' or Linux 都可以。换行，'下一项'。": "'Windows' or Linux 都可以。\n'下一项'。",
        "‘Maps’ and Mail 都可以。另起一段，第二项。": "‘Maps’ and Mail 都可以。\n\n第二项。",
        "‘Maps’ and ‘Mail’ 都可以。换行，明天见。": "‘Maps’ and ‘Mail’ 都可以。\n明天见。",
        "他说 'Don't，换行，走。'换行，明天见。": "他说 'Don't，换行，走。'\n明天见。",
        "他说'今天是 Kids' Day。换行，明天见。'换行，结束": "他说'今天是 Kids' Day。换行，明天见。'\n结束",
        "按“Enter”换行，然后继续输入。": None, "按「回車」 換行，再繼續。": None,
        "编辑器有两个选项：换行，不换行。": None, "選項如下：換行、不換行。": None,
        "可选：另起一段， 不另起一段。": None, "两个选项：换行，不 换行。": None,
        "选项如下：换行、缩进、插入图片。": None,
        "步骤如下：换行、换行、结束。": "步骤如下：\n\n结束。",
        "第一项。换行，自动换行功能默认开启。": "第一项。\n自动换行功能默认开启。",
        "检查设置。換行，自動換行功能已關閉。": "检查设置。\n自動換行功能已關閉。",
        "第一项。换行，不换行会怎样？": "第一项。\n不换行会怎样？",
        "标题。换行，自动换行2.0（默认）。": "标题。\n自动换行2.0（默认）。",
        "标题。换行，不换行模式——默认。": "标题。\n不换行模式——默认。",
        "标题。换行，不换行API。": "标题。\n不换行API。",
        "《三体》换行换行，作者：刘慈欣。": "《三体》\n\n作者：刘慈欣。",
        "《三体》换行，换行，作者：刘慈欣。": "《三体》\n\n作者：刘慈欣。",
        "《三体》换行 换行，作者：刘慈欣。": "《三体》\n\n作者：刘慈欣。",
        "《三体》换行。换行，作者：刘慈欣。": "《三体》\n\n作者：刘慈欣。",
        "書名：《三體》 換行！換行，作者：劉慈欣。": "書名：《三體》\n\n作者：劉慈欣。",
        "《三体》换行. 換行另起一段、换行，作者。": "《三体》\n\n\n\n\n作者。",
        "《三體》換行。換行符會被保留。": None,
        "《三体》换行。换行，不换行。": None, "《三体》换行。换行 3": None,
        "他说“《三体》换行。换行，作者。”": None,
        "按《Return》换行。换行，下一项。": "按《Return》换行。\n下一项。",
        "三体》换行。换行，作者。": "三体》换行。\n作者。",
        "《 》换行。换行，作者。": "《 》换行。\n作者。",
        "按“Enter”换行，换行 3": None,
        "按“Enter”换行，换行符会被保留。": None,
        "按“Enter”换行。换行，下一项。": "按“Enter”换行。\n下一项。",
        "按「回車」換行！換行，下一項。": "按「回車」換行！\n下一項。",
        "按“Enter”换行. 换行，下一项。": "按“Enter”换行.\n下一项。",
        "按键说明：《Enter》换行换行，下一项。": "按键说明：《Enter》换行\n下一项。",
        "按鍵說明：「請按『儲存！』」換行另起一段，下一項。": "按鍵說明：「請按『儲存！』」\n\n\n下一項。",
        "快捷键：“Ctrl+S”、换行換行，功能：保存。": "快捷键：“Ctrl+S”\n\n功能：保存。",
        "按键说明：“按下 Ctrl+S 即可保存。”换行符保留。": None,
        "按键说明：“按下 Ctrl+S 即可保存。 ”换行，下一项。": "按键说明：“按下 Ctrl+S 即可保存。 ”\n下一项。",
        "按下 Ctrl+S 即可保存。换行，下一项。": "按下 Ctrl+S 即可保存。\n下一项。",
        "按下 Ctrl+S. 换行，下一项。": "按下 Ctrl+S.\n下一项。",
        "按“Ctrl+.”换行。 换行，下一项。": "按“Ctrl+.”换行。\n下一项。",
        "按“Ctrl+.”换行换行，下一项。": "按“Ctrl+.”换行\n下一项。",
        "書名：《Ctrl+.》換行，作者。": "書名：《Ctrl+.》\n作者。",
        "他说“Ctrl+.”换行，下一项。": "他说“Ctrl+.”\n下一项。",
        "示例：Ctrl+. 换行，下一项。": "示例：Ctrl+.\n下一项。",
        "书名：《Enter》换行。 换行，作者。": "书名：《Enter》\n\n作者。",
        "按键说明。書名：《回車》換行！換行，作者。": "按键说明。書名：《回車》\n\n作者。",
        "用键盘输入书名：《三体》换行。 换行，作者。": "用键盘输入书名：《三体》\n\n作者。",
        "选项：换行，不换行（默认）都可以。": None,
        "選項如下：換行、自動換行（預設）均可。": None,
        "备选项：换行，不换行都可以。": None, "可选：换行、不换行皆可。": None,
        "选项：换行，不换行（默认）都可以。换行，第二行。": "选项：换行，不换行（默认）都可以。\n第二行。",
        "标题：换行，自动换行（Word Wrap）可以在设置中关闭。": "标题：\n自动换行（Word Wrap）可以在设置中关闭。",
        "他写道：“《三体》换行换行，作者。”": None,
        "标题。换行，自动换行（Word Wrap）可以在设置中关闭。": "标题。\n自动换行（Word Wrap）可以在设置中关闭。",
        "標題。換行，自動換行（預設）已更改。": "標題。\n自動換行（預設）已更改。",
        "标题。换行，自动换行 (Word Wrap) 是默认选项。": "标题。\n自动换行 (Word Wrap) 是默认选项。",
        "标题。换行，自动换行【设置（默认）】在这里。": "标题。\n自动换行【设置（默认）】在这里。",
        "页面。换行，自动换行（默认）[更新]会覆盖这里。": "页面。\n自动换行（默认）[更新]会覆盖这里。",
        "选项：换行，不换行（默认）【推荐】。": None, "选项：换行，不换行（默认[打开]）。": None,
        "出发前请准备：换行换行、护照、签证和机票。": "出发前请准备：\n\n护照、签证和机票。",
        "准备：换行另起一段、杯子、垫子。": "准备：\n\n\n杯子、垫子。",
        "选项：换行、自动换行。": None, "切换选项：换行，不换行": None,
        "排版选项：换行，不换行（默认）。": None, "選項：換行、自動換行(預設)。": None,
        "可选：换行、不换行……": None, "可选：另起一段，不另起一段——默认。": None,
        "排版选项：换行，不换行【推荐】。换行，下一项。": "排版选项：换行，不换行【推荐】。\n下一项。",
        "操作步骤如下：换行，打开设置。": "操作步骤如下：\n打开设置。",
        "操作如下：换行，不要关闭窗口。": "操作如下：\n不要关闭窗口。",
        "如下:换行，第一步": "如下:\n第一步", "等等……另起一段，后来": "等等……\n\n后来",
        "他说“就这样。”换行，下一行": "他说“就这样。”\n下一行",
        "他说“她问『好吗？』”换行，好。": "他说“她问『好吗？』”\n好。",
        "标题是“姓名”，换行，下一项。": "标题是“姓名”\n下一项。",
        "他说“就这样。换行，下一行": None, "他说：换行符是什么？": None,
        "换行": "\n", "另起一段": "\n\n", "换行换行": "\n\n", "你好 换行 明天见": "你好\n明天见",
        "你好，换行，明天见。": "你好\n明天见。", "你好，换行，换行，明天见": "你好\n\n明天见",
        "你好，换行，另起一段，明天见": "你好\n\n\n明天见", "你好。换行，明天见": "你好。\n明天见",
        "你好！換行。明天見": "你好！\n明天見", "你好？ 新段落。 明天见": "你好？\n\n明天见",
        "你好. 换行, 明天见": "你好.\n明天见", "他说“你好，换行，明天见。”，换行，再见": "他说“你好，换行，明天见。”\n再见",
    }
    d = dictate.Dictation(Fake(desktop=Fake(front=None)))
    for label in ("保存用 Ctrl+S", "儲存用「⌘S」"):
        for commands, marks in (("换行换行", "\n\n"), ("換行，換行", "\n\n"), ("换行 另起一段", "\n\n\n")):
            d.old = dictate.written(label)
            more = commands + "，撤销用 Ctrl+Z。"
            expected = label + marks + "撤销用 Ctrl+Z。"
            check("repeated after a pause: " + label, d.all(more), expected)
            cases[label + " " + more] = expected
        cases[label + " 换行，换行符会被保留。"] = None
    for label in ("用组合键“Shift+Enter”", "请按 Shift+Enter", "按键说明：Ctrl+S"):
        cases[label + " 换行换行，继续。"] = label + " 换行\n继续。"
    cases["用“Shift+Enter”换行换行，继续。"] = "用“Shift+Enter”换行\n继续。"
    for key in ("Shift+Enter", "“Shift+Enter”", "「Shift+回車」鍵", "⌘.", "Ctrl+."):
        for context in ("用组合键", "可以透過組合鍵 ", "按键说明：", "请使用 "):
            label = context + key
            cases[label + " 换行，不会发送消息。"] = None
            cases[label + "，换行，下一项。"] = label + "\n下一项。"
            d.old = dictate.written(label)
            check("inside a sentence: " + label, d.all("换行，不会发送消息。"), label + " 换行，不会发送消息。")
        for field in ("功能：保存，快捷键：", "名称：保存 組合鍵: ", "熱鍵：", "第一项。组合键 "):
            label = field + key
            cases[label + " 换行，下一项。"] = label + "\n下一项。"
    for label in ("请按 Shift+Enter", "用组合键“Shift+Enter”", "可以使用 Ctrl+."):
        cases[label + " 换行。 换行，下一项。"] = label + " 换行。\n下一项。"
        cases[label + "。 换行，下一项。"] = label + "。\n下一项。"
    for label in ("版本 1", "打开 Word", "示例：Shift+Enter", "书名《Ctrl+.》", "Shift+Enter"):
        cases[label + " 换行，下一项。"] = label + "\n下一项。"
    for key in ("Enter", "Enter 鍵", "回车键", "Shift+回車", "Ctrl+S", "⌘S", "F9"):
        for instruction in ("请按 ", "按鍵說明："):
            d.old = dictate.written(instruction + key)
            check("press instruction: " + d.old, d.all("换行。"), d.old + " 换行。")
            cases[d.old + " 换行，继续。"] = None
            cases[d.old + "，换行，继续。"] = d.old + "\n继续。"
        cases["快捷键：" + key + " 换行，下一项。"] = "快捷键：" + key + "\n下一项。"
    for key in ("Ctrl+.", "Ctrl+Alt+Shift+?", "Control + .", "⌘.", "⌥⇧⌘.", "cmd-!"):
        cases["按" + key + "换行。"] = None
        for label in (key, "“" + key + "”"):
            for field, verb, after in (("快捷键：", "换行", "\n"), ("熱鍵：", "另起一段", "\n\n")):
                d.old = dictate.written(field + label)
                check("a new command after the shortcut field: " + d.old, d.all(verb + "，功能：保存。"),
                      d.old + after + "功能：保存。")
                cases[d.old + " " + verb + "，功能：保存。"] = d.old + after + "功能：保存。"
            for instruction in ("请按", "按鍵說明："):
                d.old = dictate.written(instruction + label)
                check("a verb describing the key: " + d.old, d.all("换行。"), d.old + " 换行。")
        cases["快捷鍵：" + key + "，換行，下一項。"] = "快捷鍵：" + key + "\n下一項。"
    for left, right in ("“”", "‘’", "「」", "『』", '""', "''", "＂＂", "《》", "«»"):
        cases[f"请检查{left}换行{right}功能。"] = None
        cases[f"按{left}Return{right}换行，继续。"] = None
        for label in (f"{left}Enter{right}键", f"{left}回車{right} 鍵"):
            d.old = dictate.written("请按" + label)
            check("named key after quotes: " + d.old, d.all("换行。"), d.old + " 换行。")
            cases[d.old + "，换行，下一项。"] = d.old + "\n下一项。"
            cases["快捷键：" + label + " 换行，下一项。"] = "快捷键：" + label + "\n下一项。"
        for key in (".", "？", "Ctrl+.", "Alt+Shift+!", "⌘."):
            label = "按" + left + key + right
            cases[label + "换行。"] = None
            cases[label + "，換行，下一項。"] = label + "\n下一項。"
            d.old = label
            check("punctuation key: " + label, d.all("换行。"), label + " 换行。")
        shortcut = f"快捷键：{left}Ctrl+S{right}"
        note = f"按键说明：{left}按下 Ctrl+S 即可保存。{right}"
        for prefix, pause, tail in ((shortcut, "，", "功能：保存。"), (shortcut, ", ", "儲存。"), (note, "", "下一项。")):
            cases[prefix + pause + "换行，" + tail] = prefix + "\n" + tail
            d.old = dictate.written(prefix + pause)
            check("after the label: " + d.old, d.all("换行，" + tail), prefix + "\n" + tail)
        d.old = f"按键说明：{left}Enter{right}"
        check("attached verb: " + d.old, d.all("换行。"), d.old + " 换行。")
        for field, key, verb in (("按键说明：", "Enter", "换行"), ("快捷鍵說明: ", "Shift+回車", "換行"), ("请按下", "F9", "另起一段")):
            phrase = field + left + key + right + verb
            for stop in ("。", "!", "，"):
                cases[phrase + stop] = None
                cases[phrase + stop + " 换行，下一项。"] = phrase + stop + "\n下一项。"
                d.old = dictate.written(phrase + stop)
                check("after a pause: " + d.old, d.all("换行，下一项。"), phrase + stop + "\n下一项。")
        cases[f"他说{left}你好，另起一段，明天见。{right}"] = None
        quoted = f"他说{left}你好，换行，明天见。{right}"
        cases[quoted + "换行，下一行"] = quoted + "\n下一行"
    for heard, expected in cases.items():
        got = dictate.written(heard)
        check(heard, got, expected or heard)
        check(f"read again: {heard}", dictate.written(got), expected or heard)


def fit(had, text, many=True):
    b = dictate.Box.__new__(dictate.Box)
    b.window, b.brain, b.hwnd, b.row, b.reads, b.at_once, b.page, b.many = Fake(at=dict(window_id=1), app="pad", url="", title=""), None, None, {}, True, False, True, many
    b.typed, b.whole, b.fresh, b.style, b.had, b.sort, b.before, b.beside = "", "", True, "plain", {}, "", lambda k: had[-k:], lambda k=200: (had, None)
    return b.fit(text)


was = tongue.code
try:
    tongue.code = "zh"
    mandarin()
    for tongue.code, line, next_words in (("es", "Nueva línea", "De acuerdo."), ("fr", "Nouvelle ligne", "Pour demain."), ("de", "Neue Zeile", "Für dich."), ("pt", "Nova linha", "Para você."), ("it", "Nuova riga", "Per oggi.")):
        d = dictate.Dictation(Fake(desktop=Fake(front=None)))
        d.on, d.show, d.raw = True, lambda *args: None, "Ana."
        check("standalone " + line, d.command(line))
        check("the next phrase cannot cancel " + line, d.all(next_words), "Ana.\n" + next_words)
    tongue.code = "es"
    d = dictate.Dictation(Fake(desktop=Fake(front=None)))
    d.on, d.show, d.raw = True, lambda *args: None, "Vimos una"
    check("a pause inside prose", d.command("nueva línea"), False)
    d.settle()
    check("after a long rest", d.command("nueva línea"))
    check("standalone after settled text", d.old, "Vimos una\n")
    for tongue.code, said in WRITTEN.items():
        for heard, right in said.items():
            right = right or heard; right = FIRST.get(heard, right); got = dictate.written(heard)
            check(f"{tongue.code}: {heard}", got, right)
            check(f"{tongue.code}, read again: {heard}", dictate.written(got), right)
        d = dictate.Dictation(Fake(desktop=Fake(front=None))); every = [right or heard for heard, right in said.items() if heard not in FIRST] * 3            # one after the other, until the beginning is out of reach
        for i, x in enumerate(every): d.old = d.all(x); check(f"{tongue.code}, {i + 1} sentences", d.old, " ".join(every[:i + 1]))
    for tongue.code, said in CUT.items():
        for text, right in said.items(): check(f"{tongue.code}, without the last: {text}", dictate.cut_last(text), right)
    for tongue.code, had, text, right in FIT: check(f"{tongue.code}, in a box: {had}|{text}", fit(had, text), right)
    tongue.code = "de"; check("a box of one line", fit("", "1. Milch 2. Eier", False), "1. Milch 2. Eier"); check("and the clipboard", outline.plain("1. Milch\n2. Eier."), "1. Milch\n2. Eier.")
    check("a mail", styles.shape("Hallo Tom, danke für den Anruf. Mit freundlichen Grüßen, Anna.", "mail"), "Hallo Tom,\n\ndanke für den Anruf.\n\nMit freundlichen Grüßen\nAnna")
finally: tongue.code = was
check("no rule broke on the way", dictate.slips, set())
print(f"{n - len(bad)} of {n}" + ("   FAILED" if bad else ""))
sys.exit(bool(bad))
