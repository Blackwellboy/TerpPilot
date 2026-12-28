import Testing
@testable import TerpCore

@Suite struct SearchScopeTests {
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
        ("Search for great moments in history", "great moments in history"),
        ("Search for meeting notes templates", "meeting notes templates"),
        ("Search log cabins", "log cabins"),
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

    @Test(arguments: ["songs from The Notebook", "indexing in databases", "lectures on databases", "piano notes for beginners", "tips on Apple Notes"])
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

    @Test func aNamedSearchBoxCanReceiveABareCategory() {
        let goal = "Search in the search box for notebooks"
        let s = page("box")
        #expect(reflex(goal, s) == .search(s.rows[0], "notebooks", "https://www.youtube.com/results?search_query=notebooks"))
        #expect(reflex(goal, page("site")) == nil)
        #expect(reflex(goal, page("default")) == nil)
    }

    @Test(arguments: ["history of Rome", "saved notes"])
    func anExplicitEngineBeforeTheTopicWinsOverTheOpenSite(_ topic: String) {
        let url = "https://www.google.com/search?q=" + Reflexes.query(topic)
        #expect(reflex("Search Google for " + topic, page("box")) == .search(nil, topic, url))
    }

    @Test(arguments: ["default", "site", "box"])
    func aLogRequestNeverNavigatesOrSubmitsTheCurrentBox(_ destination: String) async {
        let goal = "Search the log for how to render all 12 layers"
        let s = page(destination), desk = Desk(s)
        let (p, b) = pilot(desk, [#"{"do":"ask","say":"Which log should I search?"}"#])
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask)
        #expect(b.asked.count == 1 && b.asked.first?.contains(goal) == true)
        #expect(desk.did.isEmpty && s.did.isEmpty && s.touched.isEmpty)
    }
}
