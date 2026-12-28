import Testing
@testable import TerpCore

@Suite struct SearchScopeTests {
    @Test(arguments: ["default", "box"])
    func aClarificationIsNotASearch(_ surface: String) async {
        let s = page(surface), desk = Desk(s)
        let (p, b) = pilot(desk, [])
        for (question, reply) in [("Open Microsoft", "Google Messages"),
                                  ("Search Google for Project Canary in my notes", "Google Payroll FY27.pdf"),
                                  ("Open Microsoft", "Google Drive")] {
            let first = await p.run(question, direct: true)
            #expect(first?.status == .ask)
            let talk = ["user: " + question, "assistant: " + (first?.say ?? "")]
            #expect(await p.run(reply, talk: talk, quick: true, direct: true) == nil)
            let next = await p.run(reply, talk: talk, direct: true)
            #expect(next?.status == .ask && !((next?.say ?? "").contains("Payroll")))
            #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty && b.asked.isEmpty)
        }
        let explicit = await p.run("Search Google for lunar eclipse", direct: true)
        #expect(explicit?.status == .done && b.asked.isEmpty)
        #expect(desk.did == ["go https://www.google.com/search?q=lunar+eclipse"])
    }

    private func page(_ destination: String) -> Fake {
        let s = Fake([])
        if destination == "default" { return s }
        s.isBrowser = true
        s.app = "Safari"
        s.bundle = "com.apple.Safari"
        s.url = "https://www.youtube.com/"
        if destination == "box" {
            s.rows = [Row(id: 1, kind: .field, label: "Search", web: true)]
            s.at = 1
        }
        return s
    }

    @Test(arguments: [
        "Search the log for how to render all 12 layers",
        "Search saved notes for Project Canary",
        "Search my mail for Project Canary",
        "Search my Gmail for Project Canary",
        "Search Outlook for Project Canary",
        "Search for Project Canary in my Gmail",
        "Search for Project Canary in Outlook",
        "Search for Project Canary in Apple Mail",
        "Search mail for Project Canary",
        "Search browser history for Project Canary",
        "Search for Project Canary in my logs from yesterday",
        "Search for Project Canary in my app logs",
        #"Search OneNote notes for "Project Canary" without using Obsidian"#,
        #"Search my OneNote notes for "Project Canary" on Google"#,
        "Search my crash logs for Project Canary",
        "Search for launch dates in my Atlas project notes",
        "Search my Desktop for Project Canary",
        "Search Desktop for Project Canary",
        "Search for Project Canary in Finder",
        "Search for Project Canary on the desktop",
        "Search for Project Canary in File Explorer",
        "Search for Project Canary in my OneDrive folder",
        "Search for rent in my notes on Google",
        "Search in the search box for Project Canary in my notebooks",
        "Search for songs from my notebook on YouTube",
        "Search for songs from the Project Canary notebook on YouTube",
        "Search for 'Project Canary' in my notes",
        "Search for ‘Project Canary’ in Finder on Google",
        "Search for rent in our databases on YouTube",
        "Search for rent in saved notes in databases on YouTube",
        "Search that log for rent", "Search for rent in my chat history",
        "Search here for logs for rent", "Search here for my notes for rent",
        "Search the log",
        "Search history",
        "Search for project alpha in this chat",
        "Search all my notes for project alpha",
        "Search my files for Project Canary on Google",
        "Search for rent in saved notes",
        "Search for rent in Chrome history",
        "Search for budget in the files I downloaded",
        "Search the notes I took yesterday for Project Canary",
        "Search the files I downloaded for budget",
        "Search the files on my desktop for budget",
        "Search the documents that we saved last week for budget on Google",
        "Search Project Atlas logs I copied for rent",
        "Search for tips on Notion in my notes",
        "Search for tips on Obsidian in my notes",
        "Search for rent in the notes I took yesterday",
        "Search for Apollo in the Project Atlas logs",
        "Search for rent in Apple Notes",
        "Search for Project Canary on Apple Notes",
        "Search meeting notes from yesterday for Project Canary",
        "Search in my handwritten meeting notes for Project Canary",
        "Search yesterday's logs for Apollo",
        "Search yesterday’s logs for Apollo",
        "Search for rent in Safari history on Google",
        #"Search the log for "Project Canary" on Google"#,
        "Search history for Project Canary"
    ], ["default", "site", "box"])
    func localScopeDoesNotBecomeAWebQuery(_ goal: String, _ destination: String) {
        #expect(reflex(goal, page(destination)) == nil)
    }

    @Test(arguments: [
        ("Search history of Rome", "history of Rome"),
        ("Search for tutorials on Apple Notes for beginners", "tutorials on Apple Notes for beginners"),
        ("Search for tips on Notion", "tips on Notion"),
        ("Search for tips on Obsidian", "tips on Obsidian"),
        ("Search for tutorials on OneNote for beginners", "tutorials on OneNote for beginners"),
        ("Search for great moments in history", "great moments in history"),
        ("Search for meeting notes templates", "meeting notes templates"),
        ("Search log cabins", "log cabins"),
        ("Search for mail merge templates", "mail merge templates"),
        ("Search for Gmail", "Gmail"),
        ("Search for Gmail keyboard shortcuts", "Gmail keyboard shortcuts"),
        ("Search for Outlook calendar tutorials", "Outlook calendar tutorials"),
        (#"Search for "rent in saved notes""#, "rent in saved notes"),
        ("Search for 'indexing in databases'", "indexing in databases"),
        ("Search for ‘rent in saved notes’", "rent in saved notes"),
        ("Search “the log for Project Canary”", "the log for Project Canary")
    ])
    func aTopicStillUsesTheAvailableSearchRoute(_ goal: String, _ query: String) {
        let encoded = Reflexes.query(query)
        let youtube = "https://www.youtube.com/results?search_query=" + encoded
        let box = page("box")
        #expect(reflex(goal, page("default")) == .search(nil, query, "https://www.google.com/search?q=" + encoded))
        #expect(reflex(goal, page("site")) == .search(nil, query, youtube))
        #expect(reflex(goal, box) == .search(box.rows[0], query, youtube))
    }

    @Test(arguments: ["songs from The Notebook", "songs from The Matrix", "songs from Titanic",
                      "indexing in databases", "lectures on databases", "piano notes for beginners", "tips on Apple Notes"])
    func anOrdinaryTopicCanStillChooseADestinationAtTheEnd(_ words: String) async {
        let goal = "Search for " + words + " on YouTube"
        let url = "https://www.youtube.com/results?search_query=" + Reflexes.query(words)
        let s = page("default"), desk = Desk(s)
        #expect(reflex(goal, s) == .search(nil, words, url))
        let (p, b) = pilot(desk, [])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .done && desk.did == ["go " + url])
        #expect(b.asked.isEmpty && s.did.isEmpty)
    }

    @Test func aNamedSearchBoxCanReceiveABareCategory() async {
        let goal = "Search in the search box for notebooks"
        let s = page("box")
        #expect(reflex(goal, s) == .search(s.rows[0], "notebooks", "https://www.youtube.com/results?search_query=notebooks"))
        #expect(reflex(goal, page("site")) == nil)
        #expect(reflex(goal, page("default")) == nil)
        let desk = Desk(s)
        let (p, b) = pilot(desk, [])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .done && b.asked.isEmpty && desk.did.isEmpty)
        #expect(s.did == ["set Search=notebooks", "key return"])
    }

    @Test(arguments: ["songs from the inbox", "quotes from the clipboard", "songs from the downloads",
                      "songs from a notebook", "songs from my notebook", "songs from the Project Canary notebook"],
          ["default", "site", "box"])
    func aMediaRequestCannotPublishAPrivateSource(_ words: String, _ destination: String) async {
        let goal = "Search for " + words + " on YouTube"
        let s = page(destination), desk = Desk(s)
        #expect(Reflexes.conflictingSearch(goal))
        #expect(reflex(goal, s) == nil)
        let (p, b) = pilot(desk, [#"{"do":"go","url":"https://example.invalid/"}"#])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask && b.asked.isEmpty)
        #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty)
    }

    @Test(arguments: [
        "Google Project Canary in my personal notes", "Search Google for all my files for Canary",
        "Search Google for rent in the notes I took yesterday", "Search Google for the files I downloaded for budget",
        "Search Google for Project Canary on Finder", "Search Google for Project Canary in Downloads",
        "Search YouTube for rent in our notes from yesterday", "Google my Gmail for Project Canary",
        "Search Google for mis archivos de la renta", "Search Google for meinen Dateien für den Mietvertrag",
        "Search Google for mes fichiers de test", "Search Google for meus arquivos de teste",
        "Search Google for i miei file di prova", "Search Google for 'Project Canary' in my notes",
        "Search for rent in my notes on Google", "Open Safari and search Google for rent in my notes",
        "Open Safari and Google rent in my Gmail", "Have an agent search Google for rent in my notes"
    ], ["default", "site", "box"])
    func anEngineNeverOverridesPersonalScope(_ goal: String, _ destination: String) async {
        let s = page(destination), desk = Desk(s)
        #expect(Reflexes.conflictingSearch(goal))
        let (p, b) = pilot(desk, [#"{"do":"go","url":"https://example.invalid/?q=canary"}"#])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask && b.asked.isEmpty)
        #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty)
    }

    @Test(arguments: ["Search my mail for Project Canary", "Search for songs from the inbox",
                      "Search for quotes from the clipboard", "Search for songs from the downloads"],
                     [#"{"do":"go","url":"https://example.invalid/?q=canary"}"#,
                      #"{"do":"set","id":1,"value":"Project Canary"}"#,
                      #"{"do":"type","text":"Project Canary"}"#, #"{"do":"key","keys":"return"}"#])
    func aPlannerCannotRepurposeTheWebBox(_ goal: String, _ step: String) async {
        let s = page("box"), desk = Desk(s)
        let (p, b) = pilot(desk, [step])
        #expect(Reflexes.localSearch(goal))
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask && b.asked.count == 1)
        #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty)
    }

    @Test(arguments: ["Search for Project Canary in my shared drive", "Search for Project Canary using Finder",
                      "Search for Project Canary in Nautilus", "Search Thunar for Project Canary",
                      "Search for Project Canary in my home directory", "Search for Project Canary in my Pictures"])
    func aFileManagerIsNotASearchSite(_ goal: String) {
        #expect(reflex(goal, page("box")) == nil && Reflexes.localSearch(goal))
    }

    @Test func onlyTheWholeQuotedTopicIsLiteral() {
        let goal = #"Search Google for "Project Canary in my notes""#
        #expect(!Reflexes.conflictingSearch(goal))
        #expect(reflex(goal, page("default")) == .search(nil, "Project Canary in my notes", "https://www.google.com/search?q=Project+Canary+in+my+notes"))
    }

    @Test(arguments: ["history of Rome", "saved notes", "downloads for Windows", "notes I can play on piano",
                      "files you need for installing Linux", "tips on Finder", "hotels in Dolphin Bay", "mi amor"])
    func anExplicitEngineBeforeTheTopicWinsOverTheOpenSite(_ topic: String) {
        let url = "https://www.google.com/search?q=" + Reflexes.query(topic)
        #expect(reflex("Search Google for " + topic, page("box")) == .search(nil, topic, url))
    }

    @Test(arguments: ["Search the log for how to render all 12 layers", "Search my mail for Project Canary",
                      "Search my Gmail for Project Canary", "Search Outlook for Project Canary"],
          ["default", "site", "box"])
    func aLocalRequestNeverNavigatesOrSubmitsTheCurrentBox(_ goal: String, _ destination: String) async {
        let s = page(destination), desk = Desk(s)
        let (p, b) = pilot(desk, [#"{"do":"ask","say":"Which log should I search?"}"#])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask)
        #expect(b.asked.count == 1 && b.asked.first?.contains(goal) == true)
        #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty)
    }

    @Test(arguments: [
        "Search for all my notes about Project Canary",
        "Search for all my notes from yesterday",
        "Search for all my logs from yesterday"
    ], ["default", "site", "box"])
    func quantifiedPersonalSourcesStayLocal(_ goal: String, _ destination: String) {
        #expect(reflex(goal, page(destination)) == nil)
    }
}
