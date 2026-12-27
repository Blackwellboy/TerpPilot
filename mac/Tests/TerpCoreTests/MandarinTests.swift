import Foundation
import Testing
@testable import TerpCore

@Suite struct MandarinTests {
    private let t = Tongue.zh

    @Test func explicitlySelectedMainlandMandarin() throws {
        #expect(Tongue.allCases.contains(.zh))
        #expect(t.region == "zh_CN" && t.name.contains("普通话"))
        #expect(t.note.contains("Mandarin") && t.note.contains("Simplified Chinese"))
        let saved = try JSONEncoder().encode(t)
        let loaded = try JSONDecoder().decode(Tongue.self, from: saved)
        #expect(loaded == .zh)
        for code in ["zh_CN", "zh-CN", "zh-Hans-CN", "zh_Hans_CN"] { #expect(t.fits(code)) }
        for code in ["zh", "zh-HK", "zh-TW", "zh-Hant-CN", "zh-Hans-HK", "yue-CN", "yue-Hant-HK", "en-CN", "zh-CN-fake"] {
            #expect(!t.fits(code), "\(code)")
        }
    }

    @Test func unspacedCommandsUseTheExistingPilot() async {
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        p.tongue = t
        let result = await p.run("打开计算器")
        #expect(result?.status == .done)
        #expect(d.did == ["open calculator"] && b.asked.isEmpty)
        #expect(t.command("请帮我打开 计算器。") == "open calculator")
        #expect(t.command("打开YouTube") == "open YouTube")
        #expect(t.command("启动 Visual Studio Code。") == "open Visual Studio Code")
        #expect(t.parts("打开计算器，然后显示编号。") == ["open calculator", "show numbers"])
        #expect(t.parts("打开计算器再向下滚动") == ["open calculator", "scroll down"])
        #expect(t.command("设置十五分钟的计时器") == "set a timer for 15 minutes")
        #expect(t.command("把音量调到百分之三十五") == "volume to 35")
        #expect(Reflexes.pick(t.counted("点击第十二个"), of: 20) == 11)
        #expect(t.counted("编号 3") == "3" && t.counted("不要选三号") == "不要选三号")
        #expect(t.counted("1 2") == "1 2")
    }

    @Test func allTableCommandsAreCommandsAndNeverConsent() {
        for (english, forms) in TongueTable.zh.does {
            for pattern in forms.flatMap(Lingo.spread) {
                let said = pattern.replacingOccurrences(of: "{n}", with: "7")
                #expect(t.command(said) == english.replacingOccurrences(of: "{n}", with: "7"), "\(said)")
                #expect(!t.isStop(said) && t.verdict(said) != true, "\(said)")
            }
        }
    }

    @Test func symbolicSearchUsesTheExactLocalQuery() async {
        let spoken = "在 YouTube 搜索 C++ 入门"
        guard case .search(nil, let query, let address)? = reflex(t.command(spoken)) else {
            Issue.record("Expected a local YouTube search"); return
        }
        #expect(query == "C++ 入门")
        let expected = "https://www.youtube.com/results?search_query=C%2B%2B+" + Reflexes.query("入门")
        #expect(address == expected)
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        p.tongue = t
        let result = await p.run(spoken)
        #expect(result?.status == .done && d.did == ["go " + expected] && b.asked.isEmpty)
    }

    @Test func onlyASeparateCommandEndsASearch() async {
        let spoken = "在 YouTube 搜索猫咪，然后打开计算器"
        #expect(t.parts(spoken) == ["search youtube for 猫咪", "open calculator"])
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        p.tongue = t
        let partial = await p.run(spoken, quick: true)
        #expect(partial == nil && d.did.isEmpty)
        let result = await p.run(spoken)
        let search = "go https://www.youtube.com/results?search_query=" + Reflexes.query("猫咪")
        #expect(result?.status == .done && d.did == [search, "open calculator"] && b.asked.isEmpty)

        let literal = "在 YouTube 搜索“猫咪，然后打开计算器”"
        #expect(t.parts(literal).count == 1)
        guard case .search(_, let query, _)? = reflex(t.command(literal)) else {
            Issue.record("Expected a single literal search"); return
        }
        #expect(query == "猫咪，然后打开计算器")
        #expect(t.parts("搜索猫咪，然后不要打开计算器") == ["search for 猫咪，然后不要打开计算器"])
        #expect(t.dictated(spoken) == spoken)
    }

    @Test func aTitleCanBeginWithAConditionalWord() async {
        let spoken = "在 YouTube 搜索如果爱，然后打开计算器"
        #expect(t.parts(spoken) == ["search youtube for 如果爱", "open calculator"])
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        p.tongue = t
        let preview = await p.run(spoken, quick: true)
        #expect(preview == nil && d.did.isEmpty)
        let result = await p.run(spoken)
        let search = "go https://www.youtube.com/results?search_query=" + Reflexes.query("如果爱")
        #expect(result?.status == .done && d.did == [search, "open calculator"] && b.asked.isEmpty)
        #expect(t.parts("搜索等到花儿也谢了，接着显示编号") == ["search for 等到花儿也谢了", "show numbers"])
    }

    @Test func followUpsRespectConditionsAndSentenceBoundaries() {
        #expect(t.parts("搜索猫咪，然后打开计算器。然后显示编号") == ["search for 猫咪", "open calculator", "show numbers"])
        #expect(t.parts("在 YouTube 搜索猫咪，然后取消静音") == ["search youtube for 猫咪", "unmute"])
        for text in ["搜索猫咪，然后一旦有结果，再打开计算器", "搜索猫咪，等图片加载完，再打开计算器",
                     "在 YouTube 搜索猫咪等到有结果，然后打开计算器", "搜索猫咪等图片加载完，再打开计算器",
                     "搜索猫咪等我同意，再打开计算器", "搜索猫咪如 果有结果，然后打开计算器",
                     "搜索如果爱等到有结果，接着显示编号",
                     "搜索如果爱，等我同意，再打开计算器", "搜索如果爱；如 果方便，然后打开计算器",
                     "搜索如果爱，然后一旦有结果，再打开计算器", "搜索猫咪，然后打开计算器？",
                     "搜索猫咪，如果我同意，然后取消静音", "搜索猫咪，然后打开计算器，然后等我同意，再显示编号"] {
            #expect(t.parts(text) == [text] && t.command(text) == text, "\(text)")
        }
    }

    @Test func keepSearchTermsAndNonCommandsIntact() {
        #expect(t.parts("搜索先停止然后打开计算器") == ["search for 先停止然后打开计算器"])
        for words in ["不要打开计算器", "打开计算器吗？", "“打开计算器”", "如果打开计算器然后删除文件", "打开计算器然后不要继续", "提醒我明天打开计算器"] {
            #expect(t.command(words) == words && t.parts(words) == [words], "\(words)")
        }
        #expect(t.withheld("写一封邮件，但不要发送").contains("Don't send it"))
        #expect(t.withheld("先别删除文件").contains("Don't delete it"))
        #expect(t.withheld("请打开计算器").isEmpty)
        #expect(t.wantsWords("现在几点了？"))
        #expect(t.speechContinues(quietFor: 0.1, unchangedFor: 0.4, text: "打开计算器"))
    }

    @Test func aLaterBoundaryCanEndTheWholeSearch() async {
        let spoken = "在 YouTube 搜索起床，然后上班，然后打开计算器"
        let parts = t.parts(spoken)
        guard parts.count == 2, case .search(_, let query, _)? = reflex(parts[0]) else {
            Issue.record("Expected a search followed by a separate command"); return
        }
        #expect(query == "起床，然后上班" && parts[1] == "open calculator")
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        p.tongue = t
        let result = await p.run(spoken)
        let search = "go https://www.youtube.com/results?search_query=" + Reflexes.query("起床，然后上班")
        #expect(result?.status == .done && d.did == [search, "open calculator"] && b.asked.isEmpty)
        for literal in ["搜索“起床，然后上班，然后打开计算器”", "搜索起床，然后不要上班，然后打开计算器",
                        "搜索起床，然后如果方便，然后打开计算器", "搜索起床，然后上班，然后不要打开计算器"] {
            #expect(t.parts(literal).count == 1, "\(literal)")
        }
        #expect(t.dictated(spoken) == spoken)
    }

    @Test func onlyAnExplicitAnswerCanApprove() {
        for yes in TongueTable.zh.yes {
            #expect(t.verdict(yes + "。", to: "Delete 3 files") == true)
            for other in Tongue.allCases where other != .zh { #expect(other.verdict(yes) != true) }
            for suffix in ["?", "？", "吗", "吧", "……", "，等等", "，先别发", "，不", "还是取消", "，可能吧", "，但先检查一下"] {
                #expect(t.verdict(yes + suffix) != true, "\(yes + suffix)")
            }
        }
        for x in ["是", "可以", "好", "好的", "嗯", "对", "yes", "OK", "帮我确认", "请确认", "是否确认", "“确认”", "不确定", "确认发送", "也许", "确认，删除它", "确认…", "我还没同意"] {
            #expect(t.verdict(x, to: "Delete 3 files") != true, "\(x)")
        }
        for no in TongueTable.zh.no + ["确认，不要发送", "先别删除", "是的，等等"] {
            #expect(t.verdict(no) == false && t.onlyAnswer(no), "\(no)")
        }
    }

    @Test func stopAndCancelAreWholeCommands() {
        for s in TongueTable.zh.stop + ["请停止。", "TerpPilot，取消！", "停 止", "stop"] {
            #expect(t.isStop(s) && t.verdict(s) == false, "\(s)")
        }
        for s in ["不要停止", "请不要取消", "搜索停止", "取消静音", "停止听写", "取消订单", "停止按钮在哪里？"] {
            #expect(!t.isStop(s), "\(s)")
        }
    }

    @Test func dictationUsesChineseSigns() {
        #expect(Words.mode(t.command("开始听写")) == .dictate)
        #expect(Words.endsDictation(t.command("停止听写。")))
        #expect(t.dictated("删除上一句。") == nil)
        #expect(t.dictated("你好逗号世界感叹号。") == "你好，世界！")
        #expect(t.dictated("第一行换行第二行另起一段第三行") == "第一行\n第二行\n\n第三行")
        #expect(t.dictated("换行。") == "\n")
        #expect(t.dictated("你好，换行，明天见") == "你好\n明天见")
        #expect(t.dictated("另起一段") == "\n\n")
        for text in ["请检查自动换行功能。", "开启软换行", "不要换行", "如何插入换行符？", "“换行”是个指令。", "调整新段落的样式。"] {
            #expect(t.dictated(text) == text, "\(text)")
        }
        #expect(t.dictated("这里的逗号是多余的，不要换行") == "这里的逗号是多余的，不要换行")
    }

    @Test func spokenMarksReplaceTheMatchingPrintedSignOnly() {
        for (text, expected) in [
            ("名单冒号：张三", "名单：张三"),
            ("名单冒号: 张三", "名单：张三"),
            ("苹果顿号、香蕉", "苹果、香蕉"),
            ("名单：另起一行，张三", "名单：\n张三"),
            ("名单冒号，换行，张三", "名单：\n张三"),
            ("名单冒号：换行，张三", "名单：\n张三"),
            ("名单冒号，换行，换行，张三", "名单：\n\n张三"),
            ("名单冒号：另起一行，苹果顿号、香蕉", "名单：\n苹果、香蕉"),
            ("名单:另起一段，张三", "名单:\n\n张三"),
        ] {
            #expect(t.dictated(text) == expected, "\(text)")
        }
        for text in ["选项有两种：换行、不换行。", "选项： 换行，或者不换行。", "选项：另起一行、不另起一行。",
                     "选项：另起一行，或者不另起一行。", "选项：另起一段, 或者 换行。", "选项：换行。",
                     "他说“名单冒号：张三”。", "苹果、香蕉", "名单：张三"] {
            #expect(t.dictated(text) == text, "\(text)")
        }
    }

    @Test func aNewSentenceCanBeginWithTheNameOfAFormattingOption() {
        for (spoken, expected) in [
            ("温馨提示，换行，不换行的文字可能超出边框。", "温馨提示\n不换行的文字可能超出边框。"),
            ("提示，另起一行，或者不另起一行也可以。", "提示\n或者不另起一行也可以。"),
            ("提示, 另起一段, 不另起一段 的文字仍然相连。", "提示\n\n不另起一段 的文字仍然相连。"),
            ("提示，换行，不要换行，保留原文。", "提示\n不要换行，保留原文。"),
        ] {
            #expect(t.dictated(spoken) == expected, "\(spoken)")
        }
        for options in ["选项：另起一行，或者不另起一行。", "换行，不换行", "另起一段, 或者 不另起一段 !",
                        "换行，还是不换行？", "换行，不换行，请选一种。"] {
            #expect(t.dictated(options) == options, "\(options)")
        }
    }

    @Test func questionsAboutLayoutKeepBothOptions() {
        for question in ["另起一行，还是另起一段呢？", "换行，还是不换行呢", "另起一段, 还是 换行 呢 ?",
                         "另起一行，還是換行呢？", "換行，還是 另起一段 呢？", "另起一段，或是另起一行呢？",
                         "你是说，换行，或者另起一段吗？", "你是說，另起一段，或者換行嗎？"] {
            #expect(t.dictated(question) == question, "\(question)")
        }
        #expect(t.dictated("另起一行，还是另起一段呢？换行，下一题。") == "另起一行，还是另起一段呢？\n下一题。")
        #expect(t.dictated("提示，另起一行，还是不换行的文字更长。") == "提示\n还是不换行的文字更长。")
    }

    @Test func adjacentFormattingCommandsShareDelimiters() {
        for (text, expected) in [
            ("你好，换行，换行，明天见", "你好\n\n明天见"),
            ("你好，换行，另起一段，明天见", "你好\n\n\n明天见"),
            ("你好, 另起一段, 换行, 明天见", "你好\n\n\n明天见"),
            ("你好。换行，明天见", "你好。\n明天见"),
            ("你好！换行。换行。明天见", "你好！\n\n明天见"),
            ("Hello. 换行, see you tomorrow.", "Hello.\nsee you tomorrow."),
            ("Ready? 换行，明天见", "Ready?\n明天见"),
            ("你好句号，换行，换行，明天见", "你好。\n\n明天见"),
            ("换行，换行，换行。", "\n\n\n"),
        ] {
            #expect(t.dictated(text) == expected, "\(text)")
        }
        for literal in ["选项有两种：换行、不换行。", "选项：换行，或者不换行。", "换行、缩进和段落", "示例是“你好，换行，换行，明天见”。", "请不要 换行，保留原文。", "请勿，另起一段。",
                        "关闭自动 换行 功能。", "他说「第一行换行第二行」", "请念出“逗号，句号，换行”"] {
            #expect(t.dictated(literal) == literal, "\(literal)")
        }
    }
}
