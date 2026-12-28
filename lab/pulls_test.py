"""The pull requests of his threads in T3 Code: how he asks, what he hears, waiting for one, and "the thread for PR 133". Everything is made up, with the pretend T3 Code of t3_test.py. No model, no window, nothing goes to the internet."""
from here import LAB, ROOT
import json, os, sys, threading, time
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path[:0] = [ROOT, LAB]
import agents, privacy, pulls, reflex, t3_test as t3                            # noqa: E402
from t3_test import BAD, PRICE_HELPER, T, W, check, iso, made, quick, says         # noqa: E402

START, t3.HOME = time.time(), t3.HOME.with_name("t3pulls")        # of its own: t3_test.py may run at the same time
said = lambda text: reflex.plain(reflex.gist(text))
ASKED = {
    "how all": "How are my PRs doing?|How are my PR's going?|Any news on my pull requests?|Can you check in on my PRs?|Give me a status update on my PRs.|Status of my PRs.|What's the state of my open pull requests?|What about my PRs?",
    "how 133": "How's PR133 doing?|How's PR #133 doing?|How is pull request one thirty three going?|How is P.R. 133?|Any updates on PR 133?|What about PR 133?|What's the status of pull request number 133 please?|Check on PR 133.",
    "how it": "How's the PR doing?|What's the status of that PR?|How is my pull request going?|Any news on the PR?",
    "how this": "How is this thread's PR doing?|How is the PR for this thread going?|What's the status of the PR of the current thread?",
    "how the login thread": "What's the status of the PR for the login thread, please?|How is the login thread's PR doing?",
    "merged 133": "Is 133 merged yet?|Has 133 been merged?|Did they merge 133?|Did they merge PR 133 yet?|Is pull request one thirty three merged yet?|Has PR 133 landed?|Did PR 133 get merged?",
    "merged the login thread": "Is the login thread's PR merged?", "merged all": "Are my PRs merged yet?",
    "merged 1200": "Is PR one thousand two hundred merged yet?|Has PR 1200 been merged?",
    "merged_today all": "Were any of my PRs merged today?|Which PRs got merged today?|How many PRs were merged today?",
    "merged_today 133": "Was PR 133 merged today?|Did they merge PR 133 today?|Did they merge 133 today?",
    "checks 133": "Hey, are the checks green on PR 133?|How are the checks on PR 133 doing?|Did the checks pass on PR 133?|Is PR 133 green?", "checks all": "Are my PRs green?", "red 133": "Is PR 133 failing?|Did the checks fail on PR 133?",
    "checks this": "Did the checks pass?|Are the checks green?", "over this": "Are the checks done?|Have the checks finished?", "red this": "Are the checks failing?|Did the checks fail?", "over 133": "Are the checks done on PR 133?|Did the checks on PR 133 finish?", "clash it": "Does the PR have conflicts?|Are there conflicts on the PR?", "clash 12": "Are there any merge conflicts on PR 12?", "clash all": "Do any of my pull requests have conflicts?",
    "review it": "Has anyone reviewed the PR?|Is the PR reviewed yet?", "approved it": "Is the PR approved?|Has the PR been approved yet?|Did anyone approve the PR?", "ready 133": "Can we merge PR 133?|Is PR 133 ready to merge?", "ready it": "Is that PR ready to merge?|Can the PR be merged now?",
    "thread 133": "Which thread is PR 133 from?|Which chat does PR 133 belong to?|Which thread made PR 133?", "open 133": "Open PR 133.|Show me pull request 133 on GitHub.", "open it": "Show me the PR.|Open the PR in the browser.",
    "wait 133 merged": "Tell me when P.R. 133 is merged.|Let me know when they merge PR 133.|Let me know once PR 133 has been merged.|Tell me when 133 is merged.", "wait all merged": "Tell me when my PRs are merged.",
    "wait 133 green": "Tell me when the checks on PR 133 are green.|Let me know when the checks pass on PR 133.|Tell me when PR 133 is green.",
    "wait 133 checks": "Let me know when the checks are done on PR 133.|Tell me when the checks on PR 133 finish.",
    "wait this checks": "Let me know when the checks are done.", "wait this green": "Let me know when the checks are green.", "wait this red": "Tell me if the checks fail.",
    "wait it approved": "Tell me when someone approves the PR.|Let me know when the PR is approved.",
    "wait it review": "Tell me when someone reviews the PR.|Let me know when the PR is reviewed.",
    "wait 133 red": "Ping me if the checks fail on PR 133.",
    "which all red": "Which of my PRs are failing?|Which PRs are broken?", "which all ready": "Which PRs are ready to merge?", "which all open": "How many PRs do I have open?|What PRs are open?|Do I have any open PRs?|Which pull requests do I have?", "which all clash": "Which PRs have conflicts?",
    "which all approved": "Which of my PRs are approved?", "which all merged": "Which PRs got merged?", "which all draft": "Which of my PRs are drafts?", "which all running": "Which PRs are still running?"}
NOT = ("Merge PR 133.|Can you merge PR 133?|Read the comments on PR 133.|Any new comments on the PR?|Review PR 133.|Approve PR 133.|Close PR 133.|Create a pull request from this branch.|Make a PR.|Are there any pull requests waiting for me?|Why did the checks fail on PR 133?|"
       "What did they say on the PR?|Tell the login thread to fix the PR.|Tell me when 133 arrives.|Is 133 a prime number?|How are my parents doing?|Is the pressure ok?|How are my orders doing?|What's new in PR 133?|Tell me when the video is done.|Click pull requests.|"
       "Go to pull requests.|How do I open a pull request?|Did the tests pass?|Is it merged?|Search for PR agencies.|Write a comment on PR 133.|Are you ready?|Is the project ready?|How is the press release going?|Check the PR.|Rerun the checks on PR 133.|Did 133 people come?|Is my PR agency open?|"
       "Did Alice approve PR 133?|Did Alice merge PR 133?|Open PR 1 and 2.|Is PR one hundred hundred merged?|Tell me when PR 133 is merged and then merge 134.|How are my PRs doing and what's the weather?|If PR 133 is merged close the tab.|Don't open the PR.|Tell Codex when PR 133 is merged.|Ask Claude how my PRs are doing.")


def sentences():
    for want, texts in ASKED.items():
        for text in texts.split("|"):
            got = pulls.asked(said(text)) or {}
            check(f'"{text}"', " ".join(str(got[k]) for k in ("ask", "of", "until", "which") if k in got) == want, (said(text), got))
    for text in NOT.split("|"):
        check(f'"{text}" is not for here', pulls.asked(said(text)) is None, pulls.asked(said(text)))
    for text, n in (("one thousand", 1000), ("one thousand and five", 1005), ("one thousand two hundred", 1200),
                    ("one thousand two hundred and thirty-four", 1234), ("twenty-one thousand six", 21006)):
        check(f"the same PR as {n}", pulls.number(text) == n and pulls.titled("PR " + text) == pulls.titled(f"PR {n}") == {n}
              and pulls.thread_of(said(f"the thread for PR {text}")) == n)
    for text in ("thousand two", "zero thousand", "one thousand thousand", "one thousand hundred", "one thousand and",
                 "one thousand two and three", "one thousand two hundred and", "one thousand eleven hundred", "one thousand 1 2"):
        check(f"no partial number for {text}", pulls.number(text) is None and pulls.asked(said(f"Is PR {text} merged?")) is None)
    check("a list is not one number", pulls.titled("PR one thousand, two hundred") == {1000, 200} and pulls.number("one thousand, two hundred") is None)
    for text, n in (("133", 133), ("one thirty three", 133), ("one three three", 133), ("one hundred and thirty three", 133), ("a hundred and five", None), ("thirteen forty two", 1342), ("1,342", 1342), ("forty two", 42), ("seven", 7), ("", None), ("fifty banana", None), ("one hundred hundred", None), ("hundred hundred", None), ("1 and 2", None), ("and 2", None), ("one hundred and and two", None), ("1, 2", None), ("1,2", None), ("1,342", 1342), ("two hundred", 200)):
        check(f"{text!r} is {n}", pulls.number(text) == n, pulls.number(text))
    for text, n in (("the thread for PR 133", 133), ("the PR 133 thread", 133), ("that PR thread", "it"), ("the thread for that PR", "it"), ("the thread that made pull request one thirty three", 133), ("the login thread", None), ("the thread about PR", None), ("the PR133 thread", 133), ("the thread for PR#133", 133), ("the price thread", None)):
        check(f'"{text}" is {n}', pulls.thread_of(said(text)) == n, pulls.thread_of(said(text)))
    for title, all_of, n in (("PR 133", {133}, 133), ("The PR #133 thread", {133}, 133), ("PR133", {133}, 133), ("pull request one thirty three", {133}, 133), ("PR", {"it"}, "it"), ("PR 142 - Fix issue #42", {142}, None), ("Fix the menu (PR 133)", {133}, None), ("PR 143 after PR 133", {143, 133}, None),
                             ("PR reviews", {"it"}, None), ("Fix #42", set(), None), ("Price 42", set(), None), ("PR 42 and 43", {42, 43}, None), ("Pull request #42, #43", {42, 43}, None), ("PR #42 & #43", {42, 43}, None), ("PR 42-43", {42, 43}, None), ("PR 13 42", {13, 42}, None),
                             ("PR 133 and release notes", {133}, None), ("PR 133 (2)", {133}, None), ("PR 133 - 2 fixes", {133}, None), ("PR 133, and what the PR still needs", {133}, None), ("pull request forty two and tests", {42}, None), ("Review pull request 4243", {4243}, None),
                             ("Pull request forty two, forty three", {42, 43}, None), ("Pull request #42, forty-three", {42, 43}, None), ("PR forty-two & forty-three", {42, 43}, None), ("PR 42 - 43", {42, 43}, None), ("PR forty two and forty three", {42, 43}, None), ("PR forty two forty three", {None}, None),
                             ("Pull request 1 hundred and thirty three", {133}, 133), ("PR one hundred and thirty three", {133}, 133), ("Pull request number 1,234", {1, 234}, None), ("PR number 133", {133}, None), ("PR number #42, #43", {42, 43}, None), ("PR 133: two fixes", {133}, None), ("PR 133 / 2nd try", {133}, None),
                             ("PR forty\u2011two", {42}, 42), ("PR forty\u2013two", {42}, 42), ("PR forty-two\u2013forty-three", {42, 43}, None), ("PR 42\u201343", {42, 43}, None), ("PR 42 - forty three", {42, 43}, None), ("PR 42 and/or 43", {42, 43}, None), ("PR 1.2.3", {1, 2, 3}, None), ("PR #1_2", {1, 2}, None), ("PR one, two", {1, 2}, None)):
        check(f'the title "{title}"', pulls.titled(title) == all_of and [x for x in (42, 43, 133, 142, 143, "it") if pulls.called(title, x)] == ([n] if n else []), (pulls.titled(title), [x for x in (42, 43, 133, 142, 143, "it") if pulls.called(title, x)]))
    long = "is the " + "thread for the pr of the my chat " * 40; t = time.perf_counter(); pulls.asked(long[:160]), pulls.thread_of(long); check("a long ramble costs no time", time.perf_counter() - t < .1, time.perf_counter() - t)


def pull(n, title="Fix the login", state="open", repo="someone/lamp-shop", seen=60, watch=None, source="created", **more):
    shot = dict(dict(state=state, title=title, headBranch="b", baseBranch="main", isDraft=False, updatedAt=iso(500), syncedAt=iso(seen), checksState="passing", reviewDecision=None, mergeability="mergeable"), **more)
    return dict(dict(host="github.com", repository=repo, number=n, url=f"https://github.com/{repo}/pull/{n}", source=source, linkedAt=iso(900), snapshot=shot, stack=None), **(dict(watch=watch) if watch else {}))


def have(**by):
    """Which thread has which."""
    for t in W.threads:
        t["pullRequests"] = by.get(t["id"].removeprefix("mcp:"), [])


def words():
    """How one stands, for every way it can."""
    at = dict(host="github.com", repo="someone/lamp-shop", n=7, title="Fix the login", url="", state="open", draft=False, checks="passing", failed=[], review="", clash=False, free=True, behind=False, merged=0, closed=0, at=time.time(), of=[], **{"in": []})
    now = time.time()
    for want, more in (("is green, and nothing stands in its way", {}), ("is green", dict(free=False)), ("has a failed check, build", dict(checks="failing", failed=["build"])), ("has a failed check", dict(checks="failing", failed=["a", "b"])), ("has conflicts", dict(clash=True, free=False)),
                       ("has conflicts and a failed check, and a review asks for changes".replace(", and", " and"), dict(clash=True, checks="failing", review="changes-requested")), ("has a review that asks for changes", dict(review="changes-requested")), ("has checks that are still running", dict(checks="pending")),
                       ("has checks that are still running, and is approved", dict(checks="pending", review="approved")), ("is a draft with green checks", dict(draft=True)), ("is a draft", dict(draft=True, checks="")), ("is green, but behind its base branch", dict(behind=True)), ("is behind its base branch", dict(behind=True, checks="")),
                       ("is green and waits for a review", dict(review="review-required")), ("waits for a review", dict(review="review-required", checks="")), ("is green and approved, and nothing stands in its way", dict(review="approved")), ("is open", dict(checks="", free=False)), ("was merged 2 hours ago", dict(state="merged", merged=now - 7300)),
                       ("was merged", dict(state="merged")), ("was closed 1 day ago and not merged", dict(state="closed", closed=now - 90000))):
        check(f"it {want}", pulls.stands({**at, **more}, now) == want, pulls.stands({**at, **more}, now))
    name = lambda p: str(p["n"])
    for either, positive, field, good, bad in (("checks", "green", "checks", "passing", "failing"), ("review", "approved", "review", "approved", "changes-requested")):
        for state in ("", bad, good):
            p = dict(at, **{field: state})
            check(f"{positive} and {either} with {state!r}", (pulls.came(p, positive), pulls.came(p, either)) == (state == good, bool(state)))
        for state in ("merged", "closed"):
            check(f"{state} ends the wait for {positive}", pulls.came(dict(at, state=state, **{field: bad}), positive))
    check("a green wait mentions passing even with conflicts", pulls.news(dict(at, clash=True, free=False), {"green"}, now, "It") == "It has green checks. It has conflicts.")
    check("the approval of a draft still matters", pulls.news(dict(at, draft=True, review="approved"), {"approved"}, now, "It") == "It is approved. It is a draft with green checks.")
    for until, want, more in (("checks", "It has green checks. It has conflicts.", dict(clash=True, free=False)), ("review", "It is approved. It is a draft with green checks.", dict(review="approved", draft=True)), ("checks", "It is green, and nothing stands in its way.", {}), ("review", "It is green and approved, and nothing stands in its way.", dict(review="approved")),
                              ("checks", "It has a failed check.", dict(checks="failing")), ("review", "It has a review that asks for changes.", dict(review="changes-requested")), ("merged", "It was merged 2 hours ago.", dict(state="merged", merged=now - 7300)), ("checks", "It was closed and not merged.", dict(state="closed"))):
        got = pulls.news(dict(at, **more), {until}, now, "It"); check(f"he waited for {until}, and hears of that first: {want}", got == want, got)
    for ask, want, more in (("merged", "Not yet. Pull request 7 is green, and nothing stands in its way.", {}), ("merged", "Yes. Pull request 7 was merged 2 hours ago.", dict(state="merged", merged=now - 7300)), ("merged", "No. Pull request 7 was closed and not merged.", dict(state="closed")), ("checks", "Yes. The checks are green on 7.", {}),
                            ("checks", "No. A check failed: build on 7.", dict(checks="failing", failed=["build"])), ("checks", "Not yet. The checks are still running on 7.", dict(checks="pending")), ("checks", "T3 Code knows of no checks there on 7.", dict(checks="")), ("red", "No. The checks are green on 7.", {}),
                            ("red", "Yes. A check failed on 7.", dict(checks="failing")), ("clash", "No. Pull request 7 has no conflicts.", {}), ("clash", "Yes. Pull request 7 has conflicts with its base branch.", dict(clash=True, free=False)), ("clash", "Pull request 7 may have some: that is not worked out yet.", dict(free=False)),
                            ("review", "Yes. Pull request 7 is approved.", dict(review="approved")), ("review", "Not yet. Pull request 7 waits for a review.", dict(review="review-required")), ("approved", "Yes. Pull request 7 is approved.", dict(review="approved")), ("review", "Yes. A review of 7 asks for changes.", dict(review="changes-requested")), ("approved", "No. A review of 7 asks for changes.", dict(review="changes-requested")),
                            ("approved", "I see no approval on 7, and none is needed there.", {}), ("over", "Yes. A check failed: build on 7.", dict(checks="failing", failed=["build"])), ("over", "Yes. The checks are green on 7.", {}), ("over", "Not yet. The checks are still running on 7.", dict(checks="pending")), ("red", "Not yet. The checks are still running on 7.", dict(checks="pending")),
                            ("ready", "I cannot say yet. Pull request 7 is green, and whether it has conflicts is not worked out.", dict(free=False)), ("ready", "Nothing that T3 Code knows of stands in its way, but 7 has no checks and no review.", dict(checks="")), ("ready", "Not yet. Pull request 7 is green, but behind its base branch.", dict(behind=True)),
                            ("ready", "Yes, as of 40 minutes ago. Pull request 7 is green, and nothing stands in its way.", dict(at=now - 2400)), ("merged", "Not yet, as of 2 hours ago. Pull request 7 is green, and nothing stands in its way.", dict(at=now - 7300)), ("merged", "Yes. Pull request 7 was merged 2 hours ago.", dict(state="merged", merged=now - 7300, at=now - 7300)),
                            ("nonsense", "Pull request 7 is green, and nothing stands in its way.", {}), ("ready", "Yes. Pull request 7 is green, and nothing stands in its way.", {}), ("ready", "No. Pull request 7 has conflicts.", dict(clash=True, free=False)),
                            ("ready", "Not yet. Pull request 7 has checks that are still running.", dict(checks="pending")), ("ready", "Yes. Pull request 7 was merged." if False else "Pull request 7 was merged.", dict(state="merged")), ("how", "Pull request 7 is green, and nothing stands in its way. T3 Code last looked at it 40 minutes ago.", dict(at=now - 2400))):
        got = pulls.single({**at, **more}, ask, now, name); check(f"{ask}: {want}", got == want, got)

    # Yesterday's merge is recent even at 00:01, but never happened today.
    midnight = time.mktime((2025, 5, 7, 0, 0, 0, 0, 0, -1))
    now = midnight + 60
    today = dict(at, state="merged", merged=midnight)
    yesterday = dict(today, n=8, merged=midnight - 1)
    unknown = dict(today, n=9, merged=0)
    check("today includes midnight", pulls.single(today, "merged_today", now, name) == "Yes. Pull request 7 was merged today.")
    check("yesterday was recent, but not today", pulls.single(yesterday, "merged_today", now, name) == "No. Pull request 8 was merged before today." and "8 was merged since yesterday." in pulls.every([yesterday], now, name))
    check("both are in the last week", pulls.those([today, yesterday], "merged", now, name) == "2 were merged in the last week: 7 and 8.")
    for stamp in (0, now + 1):
        p = dict(unknown, merged=stamp)
        for answer in (pulls.single(p, "merged_today", now, name), pulls.those([p], "merged", now, name)):
            check("a merge without a usable date is not a negative", "cannot tell" in answer and "9" in answer and "None" not in answer, answer)
    got = pulls.merges([today, yesterday, unknown], now, name, today=True)
    check("list only today's merges and name unknowns separately", got == "1 was merged today: 7. T3 Code shows 9 as merged, but I cannot tell whether that was today.", got)
    got = pulls.those([dict(at, checks="failing", at=now), dict(at, n=8, at=now - 7200)], "red", now, name)
    check("the non-matching one was last seen hours ago", "2 hours ago" in got, got)

    older = dict(today, n=10, merged=now - 2 * 86400)
    closed = dict(at, n=11, state="closed", closed=now - 3600)
    got = pulls.merge_status([older, closed, dict(at, at=now), unknown], now, name)
    check("all returned states count, even a merge with no date", got == "2 were merged: 10 and 9. 1 is still open: 7. 1 was closed without merging: 11.", got)
    check("today is still a separate question", pulls.merges([older, closed], now, name, today=True) == "None of your pull requests in T3 Code was merged today.")

    root = dict(at, at=now - 90, **{"in": ["Root"]})
    helper = dict(at, at=now, title="Newer", **{"in": ["Helper"]})
    for links in ([root, helper], [helper, root]):
        thread = dict(id="a", title="Root", updated=now, pulls=links)
        other = dict(id="b", title="Root", updated=now - 30, pulls=[root])
        [p] = pulls.gather([other, thread])
        check("one visible thread per ID, latest snapshot and both sources", p["of"] == [thread, other] and p["title"] == "Newer" and not root["of"] and not helper["of"]
              and set(p["in"]) == {"Root", "Helper"} and root["in"] == ["Root"] and helper["in"] == ["Helper"], p)


def addresses():
    """Only the page of that very pull request is opened, wherever it is kept."""
    for good, url, repo, host in ((1, "https://github.com/someone/lamp-shop/pull/7", "someone/lamp-shop", "github.com"), (1, "https://GitHub.com/Someone/Lamp-Shop/pull/7/", "someone/lamp-shop", "github.com"), (1, "https://git.test/group/sub/shop/-/merge_requests/7", "group/sub/shop", "git.test"),
                                  (1, "https://bitbucket.org/team/shop/pull-requests/7", "team/shop", "bitbucket.org"), (1, "https://dev.azure.com/org/project/_git/shop/pullrequest/7", "org/project/shop", "dev.azure.com"), (1, "https://git.test:8443/a/b/pulls/7", "a/b", "git.test:8443"), (1, "https://github.com/someone/lamp-shop/pull/7/files", "someone/lamp-shop", "github.com"), (1, "https://bitbucket.org/team/shop/pull-requests/7/overview", "team/shop", "bitbucket.org"), (1, "https://dev.azure.com/org/My%20Project/_git/My%20Shop/pullrequest/7", "org/My Project/My Shop", "dev.azure.com"), (1, "https://dev.azure.com/org/My%20Project/_git/shop/pullrequest/7", "org/My%20Project/_git/shop", "dev.azure.com"),
                                  (1, "https://git.test/projects/KEY/repos/shop/pull-requests/7/overview", "KEY/shop", "git.test"), (1, "https://git.test/gitlab/group/shop/-/merge_requests/7", "group/shop", "git.test"), (0, "https://github.com/someone/lamp-shop/issues/7", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone/lamp-shop/discussions/7", "someone/lamp-shop", "github.com"),
                                  (0, "https://github.com/someone/else/lamp-shop/pull/7", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone/lamp-shop/pull/7/a/b/c", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone%2Flamp-shop/pull/7", "someone/lamp-shop", "github.com"), (0, "https://unrelated.invalid/news", "someone/lamp-shop", "github.com"),
                                  (0, "https://unrelated.invalid/someone/lamp-shop/pull/7", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone/lamp-shop/pull/8", "someone/lamp-shop", "github.com"), (0, "https://github.com/other/thing/pull/7", "someone/lamp-shop", "github.com"), (0, "http://github.com/someone/lamp-shop/pull/7", "someone/lamp-shop", "github.com"),
                                  (0, "https://github.com@bad.test/someone/lamp-shop/pull/7", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone/lamp-shop/pull/7?next=x", "someone/lamp-shop", "github.com"), (0, "https://github.com/someone/lamp-shop/../../x/7", "someone/lamp-shop", "github.com"), (0, "file:///c:/x.exe", "someone/lamp-shop", "github.com"), (0, "", "a/b", "github.com")):
        check(f"{url or 'no address'} is {'' if good else 'not '}opened", pulls.leads_to(dict(url=url, repo=repo, host=host, n=7)) == bool(good))


def identity_changes():
    """A quick answer starts from the panel, then looks at the latest snapshot."""
    def row(repo, state="open", n=17, seen=30, host="vcs.invalid"):
        item = dict(pull(n, "Same title", state, repo=repo, seen=seen), host=host)
        p = T.T3Adapter._pulls(dict(pullRequests=[item]))[0]
        return dict(id=repo, title="Thread", pulls=[dict(p, **{"in": []})])

    def answer(step):
        try:
            return a.pulled(step)
        except agents.pc.Trouble:
            return None

    a = agents.Agents.__new__(agents.Agents)
    a.hub, a.host = SimpleNamespace(apps=["t3"]), SimpleNamespace(asked="")
    a.pull, a.pull_turn, a.lock, a.off, a.eyes, a.file = None, 0, threading.RLock(), threading.Event(), [], None
    a.here, a.t3s, a.shy = lambda w: None, lambda w: False, lambda _: False
    a.keep_peeping, a.about_these = lambda: None, lambda rows: None
    a.session_cache = lambda: a.look()
    a.look = lambda **kw: [dict(app="t3", ok=True, rows=rows)]
    first, other = row("team/fern"), row("team/fern-docs", "merged")
    rows = [first]
    status = a.of_pulls("is pr 17 merged", None)
    watch = a.of_pulls("tell me when pr 17 is merged", None)
    check("first repository is open", answer(status).startswith("Not yet"))
    for substitute in (other, row("team/fern", "merged", host="second.invalid")):
        rows = [substitute]
        check("a refresh cannot replace the repository or host", answer(status) is None)
        check("no notification for the replacement", answer(watch) is None and not a.eyes)
        check("it still means the original", answer(dict(ask="merged", of="it")) is None)
    rows = [row("team/fern", n=32), other]
    check("an exact repo without that number beats a longer name", answer(dict(ask="merged", of="17 in fern")) is None)
    rows = [other]
    check("a missing repository cannot fall through to its docs", answer(dict(ask="merged", of="17 in team/fern")) is None)
    check("an explicit repository and server still match", answer(dict(ask="merged", of="17 in team/fern-docs on vcs.invalid")).startswith("Yes."))
    for field in ("host", "repo"):
        missing = row("team/fern", "merged")
        missing["pulls"][0][field] = ""
        check("no cross-project status without a " + field, not pulls.gather([missing]))
    rows = [first]
    answer(watch)
    rows = [row("team/fern", "merged", seen=90)]
    check("an older snapshot cannot override the watch", answer(status) is None)
    rows = [row("team/fern", "merged", seen=1)]
    check("the same repository can update", answer(status).startswith("Yes."))


def asks():
    """Through the pretend T3 Code: his words, the step, and what he hears."""
    identity_changes()
    a, h, g, *_ = made(at="a1"); other, web = SimpleNamespace(app="Code.exe", url="", text=""), SimpleNamespace(app="chrome.exe", url="https://github.com/x/y/pull/3", text="")

    def hears(text, window=None):
        a.look(); s = quick(a, text, window or g); return s and says(lambda: a.serve(s, window or g))
    have(); a.look()
    for text in ("How are my PRs doing?", "Is 133 merged yet?", "Did the checks pass?", "How's the PR doing?"): check(f'"{text}" when no thread has one is not for here', quick(a, text, g) is None, quick(a, text, g))
    have(a1=[pull(1200, "Login", "merged", mergedAt=iso(2 * 86400))], b2=[pull(134, "Menus", "closed", closedAt=iso(240))])
    got = hears("Are my PRs merged yet?")
    check("no open ones does not mean all were merged", got == "1 was merged: 1200 (Login). 1 was closed without merging: 134 (Menus).", got)
    check("spoken thousands", hears("Is PR one thousand two hundred merged yet?") == "Yes. Pull request 1200 (Login) was merged 2 days ago.")
    have(a1=[pull(133), pull(9, "An old one", "merged", mergedAt=iso(9 * 86400))], b2=[pull(140, "Menus", checksState="failing", watch=dict(failedChecks=["tests (3.11)"]))], c3=[pull(12, "Prices", mergeability="conflicting", checksState="passing")],
         **{PRICE_HELPER: [pull(77, "From a helper", checksState="pending")]})
    got = hears("How are my PRs doing?")
    check("all of them, what needs him first", got == "Your threads have 4 open pull requests. 140 (Menus) has a failed check, tests (3.11). 12 (Prices) has conflicts. 133 is green, and nothing stands in its way. 77 has checks that are still running.", got)
    check("one by its number, also from another app", hears("Is 133 merged yet?", other) == "Not yet. Pull request 133 (Fix login) is green, and nothing stands in its way.", hears("Is 133 merged yet?", other))
    check("what its helper opened is of that thread", a.find("the thread for PR 77")["id"] == "c3")
    check("the one of the open thread", (got := hears("How is this thread's PR doing?")) == "Pull request 133 (Fix login) is green, and nothing stands in its way.", got)
    check("the checks, in T3 Code", (got := hears("Did the checks pass?")) == "Yes. The checks are green on 133 (Fix login).", got)
    check("and with something else in front they are not for here", quick(a, "Did the checks pass?", other) is None)
    check("a number that no thread has", quick(a, "Is 555 merged yet?", g) is None and "no thread in T3 Code has pull request 555" in says(lambda: a.serve(dict(act="pulls", of=555), g)))
    hears("Is 140 merged yet?", other); check('"that PR" is the one that was spoken of', "140 (Menus)" in (got := hears("Does that PR have conflicts?", other)), got)
    check('and "go there" leads to its thread', (s := quick(a, "go there", g)) and a.find(s["to"], window=g)["id"] == "b2", s)
    a.pull = None; check("several are open and none was named: not a guess", quick(a, "How's the PR doing?", other) is None and "Which pull request: " in says(lambda: a.serve(dict(act="pulls", of="it"), other)), says(lambda: a.serve(dict(act="pulls", of="it"), other)))
    check("the PR on a page in the browser is not one of these", quick(a, "Is the PR approved?", web) is None and quick(a, "How are my PRs doing?", web) is not None)
    check("by the name of the thread", (got := hears("How is the price list thread's PR doing?", other)) == "Price list has 2 open pull requests. 12 (Prices) has conflicts. 77 (From helper) has checks that are still running.", got)
    check("which ones", (got := hears("Which of my PRs are failing?")) == "1 is failing: 140 (Menus).", got); check("none of them", (got := hears("Which of my PRs are approved?")) == "None of your pull requests in T3 Code is approved.", got)
    check("whose it is", (got := hears("Which thread is PR 140 from?")) == "140 (Menus) belongs to Fix Firefox menu.", got)
    opened = []; a.start = opened.append; got = hears("Open PR 140."); check("in the browser", opened == ["https://github.com/someone/lamp-shop/pull/140"] and got == "Opened 140 (Menus) in your browser.", (opened, got))
    W.threads[1]["pullRequests"][0]["url"] = "file:///c:/x.exe"; got = hears("Open PR 140."); check("only a web address is opened", len(opened) == 1 and "does not know the address" in got, (opened, got))
    have(a1=[pull(5, "One"), pull(6, "Two", repo="someone/notes")], b2=[pull(5, "Other five", repo="someone/notes")]); got = hears("How are my PRs doing?"); check("two repositories: he hears which", "6 in notes (Two)" in got and "5 in lamp-shop (One)" in got, got)
    check("a title that is cut off does not end in a small word", a.called(pulls.gather([dict(updated=1, pulls=T.T3Adapter._pulls(dict(pullRequests=[pull(125, '"Go back" and "go forward" at once in apps that are no browser')])))])[0]) == "125 (Go back and go forward)")
    g.at = "c3"; g.url = ""; check("the same number in both: he is asked", "Which one: 5 in " in (got := hears("Is PR 5 merged?")), got); g.at = "a1"; g.url = ""; check("unless one is of the open thread", "(One)" in (got := hears("Is PR 5 merged?")), got)
    check("he can say which", (got := says(lambda: a.serve(dict(act="pulls", of="5 in lamp-shop", ask="merged"), other))).startswith("Not yet. Pull request 5 in lamp-shop (One)"), got); check("and one that is not there", "no thread in T3 Code has pull request 5 in moon" in says(lambda: a.serve(dict(act="pulls", of="5 in moon"), other)))
    g.at = "c3"; g.url = ""; hears("Is PR 5 merged?"); h.asked = "the notes one"; check("the brain knows what he is answering", '"5 in' not in a.about_pulls() and '"act":"pulls"' in a.about_pulls()); a.wondered = 0.0; check("and only then", not a.about_pulls()); h.asked = ""; g.at = "a1"; g.url = ""
    have(a1=[pull(5, "One", "merged", mergedAt=iso(3600))], b2=[pull(5, "Other five", repo="someone/notes")]); check("one of them was merged just now: that can be the one", "Which one: 5 in " in (got := hears("Is PR 5 merged?", other)), got); have(a1=[pull(5, "One", "merged", mergedAt=iso(90 * 86400))], b2=[pull(5, "Other five", repo="someone/notes")])
    check("one from long ago is not, and he hears which it is", (got := hears("Is PR 5 merged?", other)).startswith("Not yet. Pull request 5 in notes (Other five)"), got); twin = dict(pull(5, "Twin"), host="git.test", url="https://git.test/someone/lamp-shop/pull/5"); have(a1=[twin], b2=[pull(5, "One")])
    check("the same name on two servers is two as well", "Which one: 5 in someone/lamp-shop on " in (got := hears("Is PR 5 merged?", other)), got); check("and a thread for it is not a guess", "Which one in T3 Code" in says(lambda: a.find("the thread for PR 5 in T3 Code", first=True)), says(lambda: a.find("the thread for PR 5 in T3 Code", first=True)))
    have(a1=[pull(133, "Docs", repo="someone/lamp-shop-docs")], b2=[pull(133, "Shop")], c3=[pull(134, "More", "merged", mergedAt=iso(90)), pull(12, "Twelve")]); one = says(lambda: a.serve(dict(act="pulls", of="133 in lamp-shop"), g)); check("the very name of a repository goes before one that begins like it, also in the thread of the other", "(Shop)" in one, one)
    one = says(lambda: a.serve(dict(act="pulls", of=[134, 12], ask="merged"), g)); check("several at once, each with its answer", one == "Yes. Pull request 134 (More) was merged 1 minute ago. Not yet. Pull request 12 (Twelve) is green, and nothing stands in its way.", one); opened.clear(); one = says(lambda: a.serve(dict(act="pulls", of="PR 1 and 2", ask="open"), g)); check('"PR 1 and 2" is not 12', not opened and "has pull request 1" in one, (one, opened))
    one = says(lambda: a.serve(dict(act="pulls", of="PR 1,2", ask="open"), g)); check('nor is "PR 1,2"', (h.__setattr__("asked", "Open PR 1,2."), a.quick("open pr 12", g))[1] is None and (h.__setattr__("asked", "Open PR 1,342."), True)[1] and not opened and "has pull request 1" in one, (one, opened)); one = says(lambda: a.serve(dict(act="pulls", of="one hundred and thirty four", ask="merged"), g)); check("a number in words is one number", one.startswith("Yes. Pull request 134 (More)"), one)
    one = says(lambda: a.serve(dict(act="pulls", of="one hundred and thirty four and twelve", ask="merged"), g)); check("and two are two", "134 (More)" in one and "12 (Twelve)" in one, one)
    have(a1=[pull(8, "Mine", "merged", mergedAt=iso(7300)), pull(3, "Older", "merged", mergedAt=iso(9e5))]); got = hears("How are my PRs doing?"); check("none is open any more", got == "None of your pull requests in T3 Code is open. 8 (Mine) was merged since yesterday.", got)
    have(a1=[pull(n, f"Part {n}") for n in range(20, 27)] + [pull(n, f"Bit {n}", checksState="pending") for n in (30, 31)] + [pull(n, f"Bad {n}", checksState="failing") for n in range(40, 45)]); got = hears("How are my PRs doing?")
    check("many: only what needs him one by one", got == "Your threads have 14 open pull requests. 44 has a failed check. 43 has a failed check. 42 has a failed check. 41 and 40 need a look as well. 26, 25, 24, 23 and 3 more are green, and nothing stands in their way. 31 and 30 have checks that are still running.", got)
    have(a1=[pull(8), dict(pull(9), snapshot=None), dict(pull(10), source="stack-dismissed"), dict(pull(11), number="x")]); got = hears("How are my PRs doing?"); check("one that T3 Code has not looked at yet is left out", got == "Pull request 8 (Fix login) is green, and nothing stands in its way.", got)
    have(a1=[pull(8, seen=5000)]); got = hears("How are my PRs doing?"); check("he hears when that was a while ago", got.endswith("T3 Code last looked at it 1 hour ago."), got)
    have(a1=[pull(8, "ghp_" + "abcdefghij0123456789" * 2 + " leaked\nline")]); got = hears("How are my PRs doing?"); check("no key of a title is said", "ghp_abc" not in got and "\n" not in got, got)
    old = [t3.thread(f"o{i}", f"Old {i}", 5000 + i) for i in range(100)]; W.threads += old; old[-1]["pullRequests"] = [pull(300, "Far down")]; a.look(); got = hears("Is 300 merged yet?"); check("an open one of an old thread is not lost", got and "300 (Far down)" in got, got); del W.threads[-100:]
    hides = privacy.names.hides; have(a1=[pull(8)], b2=[pull(9)])
    try: privacy.names.hides = lambda app, title="": "it" if "Login" in title else ""; got = hears("How are my PRs doing?"); check("those of a private thread are left out", "9 (" in got and "8 (" not in got and quick(a, "Is 8 merged yet?", g) is None and "8 " not in a.about_pulls(), got)
    finally: privacy.names.hides = hides
    have(a1=[pull(8)], **{PRICE_HELPER: [pull(77, "Hidden work", repo="org/hidden-repo")]})
    helper = next(t for t in W.threads if t["id"] == PRICE_HELPER)["title"]
    try: privacy.names.hides = lambda app, title="": "it" if title == helper else ""; got = hears("How are my PRs doing?"); check("nor is one that a private helper of a thread opened", "77" not in got and quick(a, "Is 77 merged yet?", g) is None and "Hidden" not in a.about_pulls() and "no thread" in says(lambda: a.serve(dict(act="pulls", of=77, ask="wait"), g)) and not a.eyes, got); privacy.names.hides = lambda app, title="": "it" if "Hidden" in title else ""; got = hears("How are my PRs doing?"); check("or one with a private name itself", "77" not in got and "8 (" in got, got)
    finally: privacy.names.hides = hides
    key = "ghp_" + "abcdefghij0123456789" * 2; have(a1=[pull(8, checksState="failing", watch=dict(failedChecks=[key]))]); got = hears("Did the checks fail on PR 8?"); h.asked = "is my PR ok"; check("no key in the name of a check is said, or gets to the brain", got.startswith("Yes. A check failed") and key not in got + a.about_pulls() + hears("How are my PRs doing?"), got)
    secret_check = "Nightly private project"
    public_check = "Windows integration"
    have(a1=[pull(8, checksState="failing", watch=dict(failedChecks=[secret_check, public_check]))])
    try:
        privacy.names.hides = lambda app, title="": "it" if secret_check in title else ""
        got = hears("Did the checks fail on PR 8?")
        check("a private check name stays out of speech without concealing a failure",
              got.startswith("Yes. A check failed") and public_check in got and secret_check not in got + hears("How are my PRs doing?"), got)
        h.asked = "How are my PRs doing?"
        context = a.about_pulls()
        check("the planner needs the result, not arbitrary check names",
              "failed check" in context and secret_check not in context and public_check not in context, context)
        have(a1=[pull(8, checksState="failing", watch=dict(failedChecks=[secret_check]))])
        got = hears("Did the checks fail on PR 8?")
        check("an entirely private list of check names can still report failure",
              got.startswith("Yes. A check failed") and secret_check not in got + a.about_pulls(), got)
    finally:
        privacy.names.hides = hides
    have(a1=[pull(8, seen=9000)]); check("none is failing, as far as it was looked at", (got := hears("Which of my PRs are failing?")) == "None of your pull requests in T3 Code is failing. T3 Code last looked at it 2 hours ago.", got)
    a.look(); h.asked = "have the thread for PR 8 fix the comments"; around = a.around(); check("the brain hears of them when he speaks of one", '8 "Fix the login"' in around and '"act":"pulls"' in around and "Login page" in around, around[-900:]); h.asked = "open the price list"; h.said = ""; a.wondered = 0.0; check("and only when he does", '"act":"pulls"' not in a.around())
    for t in list(W.threads): t["pullRequests"] = []
    real, W.threads[:] = W.threads[:], []; check("a T3 Code without threads", "No thread in T3 Code has a pull request" in says(lambda: a.serve(dict(act="pulls"), g)), says(lambda: a.serve(dict(act="pulls"), g))); W.threads[:] = real


# What goes to the agent of a pull request, in some way or other, and what only speaks of one
GOES_TO_A_PULL = """Tell Claude, the one working on PR 133, to run the tests. | Tell Claude and Codex to wait, then send PR 133 this message: run the tests. | Tell Claude to wait, then have the agent handling PR 133 run the tests | Tell the PR No. 133 chat in Claude to run the tests.
Open the PR 133 chat in Claude and tell Claude to run the tests. | Tell Claude to wait and for PR 133, run the tests | Tell Claude to wait, and PR 133 should run the tests | For PR 133, tell Claude to run the tests | On PR 133 tell Claude to run the tests | Go to PR 133 in Claude and tell it to run the tests
Tell Claude (PR 133) to run the tests | Tell Claude - PR 133 - to run the tests | Tell Claude in PR 133 to run the tests | Tell Claude over in PR 133 to run the tests | Tell Claude's PR 133 to run the tests | Tell Claude who is on PR 133 to run the tests | Tell the Claude on PR 133 to run the tests
Tell the Claude that has PR 133 to run the tests | Tell the Claude with PR 133 to run the tests | Tell Claude to run the tests, the PR 133 one | Tell Claude to run the tests, I mean the PR 133 chat | Tell Claude to run the tests, the one for PR 133 | Tell Claude to run the tests. The one for PR 133.
Tell Claude to run the tests. I mean PR 133 | Tell Claude to run the tests in the PR 133 chat | Tell Claude to wait but PR 133 to run the tests | Tell Claude to wait, PR 133 to go on | Tell Claude to wait while PR 133 runs the tests | Tell Claude to wait, whoever has PR 133 should run the tests
Tell Claude to stop and let PR 133 know | Tell Claude to stop and answer PR 133 with yes | Tell Claude to stop and write PR 133 that it is fine | Tell Claude to stop and write in PR 133 that it is fine | Tell Claude to stop and give PR 133 the go | Tell Claude to stop and message PR 133
Tell Claude to stop and say yes to PR 133 | Send PR 133 in Claude run the tests | Send Claude PR 133 run the tests | Send PR 133 a message in Claude to run the tests | Send run the tests to Claude for PR 133 | Send run the tests to Claude, PR 133 | Send run the tests to Claude, the PR 133 one
Message PR 133 in Claude, run the tests | Have PR 133 in Claude run the tests | Get the Claude that does PR 133 to run the tests | PR 133 in Claude should run the tests | PR 133, tell Claude to run the tests | In the PR 133 chat, tell Claude to run the tests | In the PR 133 chat in Claude, say run the tests
Use the PR 133 chat in Claude and tell it to run the tests | Claude has a chat for PR 133. Tell it to run the tests | Tell Claude PR one three three to run the tests | Tell Claude pull request number 133 to run the tests | Tell Claude about PR 133 to run the tests | Tell the pull request 133 Claude to run the tests
Tell my PR 133 Claude to run the tests | Tell PR 133 to run the tests | Tell Claude that is on PR 133 to run the tests | Tell Claude to tell PR 133 to run the tests | Tell Claude to run the tests, also PR 133 | Tell Claude to run the tests, same for PR 133 | Tell Claude and PR 133 to run the tests
Tell Claude or PR 133 to run the tests | Ask Claude, PR 133, how it is going | Ask Claude how it goes and PR 133 too | Reply to PR 133 in Claude with looks good | Tell Claude to run the tests and then the other PR 133 agent to lint | Tell Claude pr. 133 to run the tests | Tell Claude to check PR 132 and PR 133 to run the tests
Tell Claude to check PR 132, PR 133 to run the tests | Tell Claude #133 to run the tests | Ask the Claude thread about PR 133 to run the tests | Tell the thread in Claude which is about pull request 133 to run the tests | Wait for PR 133, tell Claude to run the tests | Tell Claude to run the tests for PR 133 in Codex
Tell Claude, who has PR 133, to run the tests | Ask Claude, who has PR 133, how it goes | Ask Claude who has PR 133 how it goes | Tell Claude to run the tests, working on PR 133 | Tell Claude, on PR 133, to run the tests | Tell Claude to wait, then post run the tests in PR 133 | Tell Claude to check PR 132 and PR 133 should wait
Tell Claude and Codex to wait, then have the AI that opened PR 133 run the tests. | Tell Claude and Codex to wait, then switch to the tab for PR 133 and type 'the build is green'. | Ask Claude, that is, the AI on PR 133, if the build is green. | Ask Claude, that's the AI on PR 133, if the build is green.
Ask Claude, that's PR 133, if the build is green. | Tell Claude to wait now switch to the login page for PR 133 and write the build is green | Tell Claude to wait, then in the repo of PR 133 run the tests | Tell Claude to wait, then get the Mac with PR 133 to run the tests
Tell Claude to wait, then use the terminal of PR 133 to run the tests | Tell Claude to wait, then go to the project with PR 133 and run the tests | Tell Claude to wait, then ring the desk for PR 133 and run the tests | Tell Claude and Codex to wait. #133 in Claude should run the tests.
Tell the Claude chat for the failing PR to run the tests | Tell the Claude chat for the open pull request to run the tests | Tell the Claude agent working on that PR to run the tests | Tell the failing PR chat in Claude to run the tests | Tell the PR chat in Claude to run the tests | Tell the open PR in Claude to run the tests
Tell the Claude chat with the PR to run the tests | Tell the chat in Claude that opened the last PR to run the tests | Tell Claude for the PR to run the tests | Tell Claude to wait, then have the failing PR run the tests | Tell the Claude chat with the PRs to run the tests
Tell the Claude chat I used to open a PR yesterday to open another PR. | Ask the Claude and Codex chats I used to open a PR yesterday to draft a new PR for the login fix and compare their answers. | Tell Claude (#133) to run the tests. | Tell the Claude chat for T3 #133 to run the tests. | Tell Claude [#133] to run the tests.
Tell Claude I used to open a PR yesterday to open another PR. | Tell the Claude chat for my latest pull request to run the tests | Tell the Claude chat for the new PR to run the tests | Tell the Claude chat for the new PR, number 133, to run the tests | Tell the Claude chat that opened a PR yesterday to run the tests
Tell the Claude chat with a failing PR to run the tests | Tell whoever opened those pull requests in Claude to run the tests | Tell the Claude chat for the PR another agent opened to run the tests | Tell the Claude chat for the PR that other chat opened to run the tests
Tell the Claude chat for the PR your agent opened to run the tests | Tell the Claude chat for the PR that Codex opened to run the tests | Tell the Claude chat for the PR our team opened to run the tests | Tell the Claude chat for the PR from yesterday to run the tests | Tell the Claude chat for the new PR #133 to run the tests
Tell the Claude chat for the new PR 133 to run the tests | Tell the Claude chat for the new PR, 133, to run the tests | Tell the Claude chat for the new PR numbered 133 to run the tests | Ask the Claude and Codex chats for the new PR to run the tests and compare their answers
Tell Claude and Codex to wait. Then #133 in Claude should run the tests | Tell Claude and Codex to wait. Have #133 in Claude run the tests | Tell Claude and Codex to wait, #133 in Claude should run the tests | Tell Claude and Codex to wait. Now #133 in Claude should run the tests
Tell Claude to wait, then have #133 in Claude run the tests | Tell Claude and Codex to wait. Ask #133 in Claude to run the tests | Have #133 in Claude run the tests | Tell the Claude chat that has a PR open to run the tests | Tell the Claude chat that opened a PR this morning to run the tests
Tell the Claude chat that has a PR open for issue 133 to run the tests | Tell the Claude chat for the new pull request numbered 133 to run the tests | Tell the Claude chat for the new pull request, number 133, to run the tests | Tell the Claude chat for the PR your other agent opened to run the tests
Tell the Claude chat for the PR our other agent opened to run the tests | Tell whoever in Claude is working on those PRs to run the tests | Tell the Claude chat for the new PR in the login repo to run the tests | Tell the Claude chat for the new PR to run the tests on PR 133"""
TELLS_OF_A_PULL = """Tell Claude to check PR 133. | Ask Claude what's new in PR one thirty three | Ask Claude to review pull request #133 | Have Claude Code review P.R. 133 | Can you get Claude to look at PR 133? | Send the summary of PR 133 to Claude | Ask Claude how my PRs are doing | Ask Claude to tell me about PR 133
Tell Claude to check PR 133 and PR 134, please | Tell Claude to review PR 133 and let me know what is wrong | Ask Claude if PR 133 is ready | Ask Claude whether PR 133 is ready to merge | Ask Claude about PR 133 | Tell Claude that PR 133 is merged | Let Claude know that PR 133 is merged | Ask Claude why PR 133 fails
Ask Claude why the checks of PR 133 fail | Tell Claude to fix the failing tests in PR 133 | Tell Claude to merge PR 133 to main | Tell Claude to rebase PR 133 onto next and run the tests | Tell Claude to post a comment on PR 133 | Tell Claude to write a summary of PR 133 and post it | Tell Claude to push the fix to PR 133
Tell Claude to answer the comments on PR 133 | Tell Claude to get PR 133 merged | Tell Claude to run the tests for PR 133 | Tell Claude to keep an eye on PR 133 | Tell Claude to wait until PR 133 is merged | Tell Claude to continue with PR 133 | Tell Claude to go on with PR 133
Please ask Claude to look at https://github.com/a/b/pull/133 | Ask Claude Code to take a look at PR 133 | Ask Claude when PR 133 will be done | Ask Claude what is left to do on PR 133 | Tell Claude to split PR 133 into two | Ask Claude to compare PR 133 with PR 134 | Ask Claude to do PR 133 next | Tell Claude to work on PR 133
Tell Claude to start with PR 133 | Ask Claude to open a PR for the login fix | Tell Claude PR 133 is merged | Tell Claude, PR 133 is ready | Tell Claude to address the review comments on PR 133 and push | Tell Claude to check out PR 133 | Tell Claude to merge PR 133 when the checks pass | Ask Claude what's blocking PR 133
Tell Claude to fix the login bug in PR 133 | Tell Claude to run the tests, then fix the failing ones and merge PR 133 | Ask Claude if PR 132 is merged and if PR 133 is ready | Tell Claude to stop and look at the comments on PR 133 | Tell Claude to clean up PR 133
Tell Claude to pull main, resolve the conflicts and update PR 133 | Tell Claude to commit, push and open a PR | Ask Claude to pick up PR 133 again | Tell Claude to fix the tests and rerun CI on PR 133 | Tell Claude to merge the PR | Tell Claude to look at the failing PR | Ask Claude if the PR is done
Tell Claude to open a new PR for the login fix | Tell Claude to push it and open a small PR | Tell Claude to address the feedback and update the PR | Ask Claude which PRs are open | Ask Claude to review my PRs | Tell Claude the PR looks good | Tell Claude to make a PR | Have Claude make a PR | Have Claude raise a PR
Have Claude put up a PR | Get Claude to start a new PR | Have Claude file a PR | Have Claude turn this into a PR | Tell Claude to put that in a new PR | Tell Claude to open a new PR and link it to issue #133 | Tell Claude to summarize the PR and send it to me | Tell Claude to use option #2
Tell Claude to open a new PR and let me know | Tell Claude to run the tests, then open a new PR and tell me the number | Ask Claude to open a PR once the tests pass | Tell Claude to update the PR description | Tell Claude to keep going until the PR is green | Tell Claude to fix the PR template | Tell Claude not to merge the PR
Ask Claude why the last PR failed | Tell Claude to review PR 133 and ask for changes | Tell Claude to review PR 133 and post feedback | Tell Claude to look over PR 133 | Tell Claude to pull down PR 133 | Tell Claude to pull PR 133 | Tell Claude to go through PR 133 | Tell Claude to make sure PR 133 is ready
Tell Claude to give PR 133 a review | Tell Claude to commit and push the fixes to PR 133 | Tell Claude to open PR 133 in a new tab | Tell Claude to finish up PR 133 | Tell Claude to review the latest changes to PR 133 | Ask Claude when will PR 133 be ready | Ask Claude what happened to PR 133 | Ask Claude how far along PR 133 is
Ask Claude what's holding up PR 133 | Ask Claude if the tests pass on PR 133 | Ask Claude whether the checks pass on PR 133 | Ask Claude if anyone has reviewed PR 133 | Ask Claude whether anyone has approved PR 133 | Ask Claude how long PR 133 will take | Ask Claude what's taking so long with PR 133
Ask Claude how much longer PR 133 will take | Tell Claude to rerun CI on PR 133 | Tell Claude to open a PR | Tell Claude to create a pull request | Tell Claude to git pull and rerun the tests | Tell Claude to fix issue #133 | Tell Claude to check the status of #133 | Tell Claude to work on #133
Tell Claude to review the PR and tell me what you think | Tell Claude to check the PR and send me a summary | Tell Claude to fix the PR and let me know when it passes | Tell Claude to review the PR and tell me if it’s ready to merge | Tell Claude to look at the PR and report back | Tell Claude to open the PR in a browser
Tell Claude to answer the comments on the PR | Tell Claude to reply to the comments on PR 133 | Tell Claude to respond to the review on PR 133 | Tell Claude to merge PR 133 and delete the branch | Tell Claude to rebase PR 133 onto main | Tell Claude to fix the merge conflicts on PR 133
Tell Claude to review the changes in PR 133 | Tell Claude to update the PR and ask for a review | Tell Claude to review the PR and post a comment | Tell Claude to leave a comment on the PR | Tell Claude to tell me about the PR | Tell Claude to write a PR description | Tell Claude to merge the PR when CI passes
Tell Claude to review the PR and tell me if anything looks wrong | Tell Claude to update the other PR | Tell Claude to check the other PR | Tell Claude to review my other PR |  | Tell Claude to fix the other issue in PR 133 | Tell Claude to review the PR and tell me what changed
Tell Claude to look at PR 133 and tell me when it is done | Tell Claude to write tests for PR 133 | Tell Claude to go ahead and merge PR 133 | Tell Claude to check out PR 133 and run the tests | Tell Claude to stop working on PR 133 | Tell Claude to wait for CI to pass on PR 133 | Tell Claude to finish working on PR 133
Tell Claude to keep working on the PR | Tell Claude to carry on working on PR 133 | Tell Claude to keep an eye on the PR | Tell Claude to run the tests before merging the PR | Tell Claude to create a branch and open a pull request | Tell Claude to review the patch and update the PR
Tell Claude to commit the changes and push them to PR 133 | Tell Claude to commit and push to PR 133 | Tell Claude to fix the tests and push to PR 133 | Tell Claude to review the code and make sure the PR is ready | Tell Claude to check the logs and rerun CI on the PR | Tell Claude to run the tests and merge the PR if they pass
Tell Claude to pull the latest changes and review PR 133 | Tell Claude to review PR 133 and let me know if there are any issues | Tell Claude to work on the PR | Tell Claude to take a look at the PR | Tell Claude to go ahead with the PR | Tell Claude to summarize the PR | Tell Claude to review the PR and suggest improvements
Tell Claude to send me the link to the PR | Tell Claude to give me a link to PR 133 | Tell Claude to add a comment to PR 133 | Tell Claude to post a comment to PR 133 | Tell Claude to make changes to PR 133 | Tell Claude to push the changes to PR 133 | Tell Claude to add tests to PR 133 | Tell Claude to add a test to PR 133
Tell Claude to switch to PR 133 | Tell Claude to go back to PR 133 | Tell Claude to get back to the PR | Tell Claude to check the latest PR | Tell Claude to look at the PR and explain the changes | Tell Claude to make a PR for the changes | Tell Claude to check if the PR is ready | Tell Claude to check my latest PR
Tell Claude to review the PR in the other repo | Tell Claude to update the PR with the latest changes | Tell Claude to do not merge the PR | Tell Claude to hold off on merging the PR | Tell Claude to check if the PR has been merged | Tell Claude to update PR 133 and ask for another review
Tell Claude to wait until the PR is merged | Tell Claude to continue with the PR | Tell Claude to post the test results on PR 133 | Tell Claude to report back on PR 133 | Tell Claude to give me an update on the PR | Tell Claude to notify me when the PR is ready | Ask Claude what is going on with the PR
Ask Claude who is working on PR 133 | Ask Claude if anyone is working on the PR | Ask Claude what is the status of PR 133 | Ask Claude whether anyone reviewed my PR | Ask Claude if the PR is ready to merge | Ask Claude why PR 133 failed | Ask Claude how long until the PR is ready | Ask Claude when the PR will be ready
Ask Claude if he can merge PR 133 | Ask Claude if it can review the PR | Ask Claude to review the PR | Ask Claude for an update on the PR | Ask Claude what changed in PR 133 | Ask Claude what is left to do on the PR | Ask Claude what is blocking the PR | Ask Claude how the PR is going
Ask Claude whether the PR has any conflicts | Ask Claude if there are comments on the PR | Ask Claude if there are any open PRs |  | Tell Claude the PR is ready | Tell Claude the PR was merged | Tell Claude the PR is approved | Tell Claude the PR has conflicts | Tell Claude the PR is failing | Tell Claude the PR needs work
Tell Claude the PR passed | Tell Claude the PR failed | Tell Claude the PR is green | Tell Claude the PR can be merged | Ask Claude if the PR is ready | Ask Claude whether the PR has passed CI | Ask Claude for an update on PR 133 | Ask Claude how much longer the PR will take"""


def older_links():
    """The panel is short. A PR lookup and its later checks must still see the owner."""
    from unittest.mock import patch
    recent = [t3.thread(f"recent-{i}", f"Recent {i}", i) for i in range(500)]
    owner = t3.thread("old", "Original work", 8 * 86400, pullRequests=[pull(300, "Far down")])
    threads = recent + [owner]
    ad = T.T3Adapter(str(t3.HOME))
    ad._shell = lambda: dict(threads=threads, projects=W.projects)
    sent, hidden = [], set()
    ad.send = lambda row, *args, **kw: sent.append(row["id"]) or {}
    h, g = t3.agents_test.Host(), t3.Glass("recent-0")
    with patch.object(agents.parts, "stays", return_value=True):
        a = agents.Agents(h, t3.Hub(dict(t3=ad)))
    a.private = lambda app, title="": title in hidden
    a.session_rules = lambda: frozenset(hidden)
    a.keep_peeping = lambda: None
    a.book = a.follow = lambda *args, **kw: None
    a.seen = lambda *args: "landed"
    try:
        a.look()
        panel = [r["id"] for r in a.known[0]["rows"]]
        check("the ordinary T3 panel stops at 80 without the old owner",
              a.known[0].get("partial") and len(panel) == 80 and "old" not in panel)
        step = quick(a, "Tell me when PR 300 is merged", g)
        answer = step and says(lambda: a.serve(step, g))
        check("the old link is found and watched without widening the panel",
              [x["n"] for x in a.eyes] == [300] and [r["id"] for r in a.known[0]["rows"]] == panel, answer)
        owner["pullRequests"] = [pull(300, "Far down", "merged", mergedAt=iso(3), seen=1)]
        with patch.object(agents.pc, "others", return_value=False):
            a.peep_once()
            a.peep_once()
        check("the older thread's merge is heard once and polling sends nothing",
              len(h.spoken) == 1 and "300" in h.spoken[0] and "merged" in h.spoken[0] and not a.eyes and not sent, h.spoken)

        h.said = "ask the thread for PR 300 to run the tests"
        for change in ("pending owner", "new request", "replaced request", "private", "duplicate ID", "unchanged"):
            threads[:] = recent + [owner]
            owner["pullRequests"] = [pull(300, "Far down")]
            owner["pendingRuntimeRequest"] = dict(id="before", blocking=True) if change == "replaced request" else None
            hidden.clear()
            sent.clear()
            approved = []

            def approve(what, *args, **kw):
                approved.append(what)
                if change == "pending owner":
                    threads.append(t3.thread("other", "Other work", 8 * 86400, pullRequests=[dict(pull(300), snapshot=None)]))
                elif change in ("new request", "replaced request"):
                    owner["pendingRuntimeRequest"] = dict(id="after", blocking=True)
                elif change == "private":
                    hidden.add(owner["title"])
                elif change == "duplicate ID":
                    threads.append(t3.thread("old", "Other work", 8 * 86400))
                return True

            h.approve = approve
            got = says(lambda: a.serve(dict(act="ask", to=["the thread for PR 300"], text="Run the tests."), g))
            check(f"old PR owner, {change} during approval: verify again before sending",
                  len(approved) == 1 and owner["title"] in approved[0] and not a.kept and
                  sent == (["old"] if change == "unchanged" else []) and
                  (change != "private" or owner["title"] not in str((got, h.spoken, h.logged))), (got, approved, sent))
    finally:
        a.close()


def changing_targets():
    """A title is no replacement for a link. Approval and window focus can take time."""
    name, original, hides = "the thread for PR 133", W.threads, privacy.names.hides
    try:
        W.threads = [dict(t) for t in original]
        root = next(t for t in W.threads if t["id"] == "b2")
        W.threads[0]["title"] = "PR 133 thread"
        bare = dict(pull(133), snapshot=None)
        have(b2=[bare])
        a, h, g, opened, shown = made()
        for why, links in (("pending link", dict(b2=[bare])), ("pending helper", {"c3": [pull(133)], PRICE_HELPER: [bare]}),
                           ("two repositories on one thread", dict(b2=[pull(133), pull(133, repo="someone/other")])),
                           ("two roots", dict(b2=[pull(133)], c3=[pull(133)]))):
            have(**links)
            got = says(lambda: a.serve(dict(act="go", to=name)))
            check(f"{why}: no window or thread opened", isinstance(got, str) and not shown and not opened, (got, shown, opened))
        have(b2=[dict(bare, source="stack-dismissed")])
        check("a dismissed link does not obscure a real title", a.find(name)["id"] == "a1")
        many = [t3.thread(f"other-{i}", "Other", i) for i in range(90)]
        W.threads.extend(many)
        have(e5=[bare])
        check("an unsynced owner below the panel limit also rules out a title", isinstance(says(lambda: a.find(name)), str))
        have(e5=[pull(133, state="merged", mergedAt=iso(12 * 86400))])
        check("a completed old link still owns the number", a.find(name)["id"] == "e5")
        del W.threads[-len(many):]
        have(b2=[pull(133)])
        h.desktop.open = lambda _: have(c3=[pull(133)]) or g
        got = says(lambda: a.serve(dict(act="go", to=name)))
        check("a different owner after bringing the app forward: no thread opened", isinstance(got, str) and not shown, (got, shown))

        def hide(word):
            privacy.names.hides = lambda app, title="": word if word in title else ""

        for change, act in (
                ("moved", lambda: have(c3=[pull(133)])),
                ("ambiguous", lambda: have(b2=[pull(133)], c3=[pull(133)])),
                ("not synced", lambda: have(b2=[bare])),
                ("new repository", lambda: have(b2=[pull(133, repo="someone/other")])),
                ("new host", lambda: have(b2=[dict(pull(133), host="git.test")])),
                ("new project", lambda: root.update(projectId="p2")),
                ("new thread title", lambda: root.update(title="Another thread")),
                ("private thread", lambda: hide("Firefox")),
                ("private PR", lambda: hide("Fix the login")),
                ("private helper", lambda: hide("A helper")),
                ("helper replaced by root", lambda: have(c3=[pull(133)])),
                ("alias and PR, moved", lambda: have(c3=[pull(133)])),
                ("title now has a competing link", lambda: have(b2=[pull(133)])),
                ("read fails", lambda: setattr(ad, "list", lost)),
                ("Stop during recheck", lambda: setattr(ad, "list", stopped)),
                ("closes at send", lambda: setattr(ad, "send", lost)),
                ("alias and PR, unchanged", lambda: None),
                ("only checks changed", lambda: have(b2=[pull(133, checksState="pending")]))):
            root.update(title="Fix the Firefox menu", projectId="p1")
            privacy.names.hides = hides
            owner = PRICE_HELPER if "helper" in change else "b2"
            have(**({} if change.startswith("title now") else {owner: [pull(133)]}))
            a, h, g, *_ = made("ask the thread for PR 133 to run the tests")
            ad, sent, approved = a.hub["t3"], [], []

            def stopped(limit, read=ad.list):
                rows = read(limit)
                a.stop()
                return rows

            def lost(*args, **kwargs):
                raise t3.NotOpen("t3: T3 Code is not open")

            def approve(*args, **kwargs):
                approved.append(True)
                act()
                return True

            h.approve = approve
            ad.send = lambda row, *args, **kwargs: sent.append(row["id"]) or {}
            a.seen, a.follow = lambda *args: "landed", lambda *args, **kwargs: None
            names = [name, "the Firefox menu thread in T3 Code"] if change.startswith("alias") else [name]
            got = says(lambda: a.serve(dict(act="ask", to=names, text="Run the tests."), g))
            want = ["b2"] if change in ("only checks changed", "alias and PR, unchanged") else []
            check(f"{change} during approval: same visible destination or nothing", approved == [True] and sent == want and not a.kept and
                  (change != "private thread" or "Firefox" not in str(got)), (got, approved, sent, a.kept))
    finally:
        W.threads, privacy.names.hides = original, hides


def title_privacy():
    """The planner can address a thread by title even when he said a PR number."""
    for target, change in (("the Firefox menu thread in T3 Code", "project"), ("PR 133 in Claude", "private"),
                           ("Pricing in Claude", "private"), ("Pricing in Claude", "renamed"),
                           ("Pricing in Claude", "replacement"), ("Pricing in Claude", "timeout"),
                           ("Pricing in Claude", "Stop"), ("Pricing in Claude", "private after sending"),
                           ("Pricing in Claude", "unchanged")):
        ordinary = target.startswith("Pricing")
        a, h, g, *_ = made("Send this to Pricing in Claude" if ordinary else "Ask the thread for PR 133 to run the tests")
        app = "t3" if "T3" in target else "claude"
        title = "Pricing" if ordinary else "PR 133"
        row = dict(app="claude", title=title, id="c1", place="Store", state="idle", status="idle", updated=time.time(), steps=1, extra="", _pid=1)
        ad, hidden, approved, sent = a.hub[app], set(), [], []
        if app == "claude":
            ad.list = lambda limit: [row]       # this adapter updates its row in place
        a.private = lambda app, title="": next((x for x in hidden if x in title), None)
        def send(c, *args, **kwargs):
            sent.append((c["id"], c.get("_pid")))
            if change == "private after sending":
                hidden.add(title)
            return {}
        ad.send = send
        a.seen, a.follow = lambda *args: "landed", lambda *args, **kwargs: None

        def approve(*args, **kwargs):
            approved.append(True)
            if change == "project":
                hidden.add("lamp-shop")
            elif change == "private":
                hidden.add(title)
            elif change == "renamed":
                row["title"] = "Diary"
                hidden.add("Diary")
            elif change == "replacement":
                row["place"] = "Other store"
            elif change == "timeout":
                ad.list = lambda limit: (_ for _ in ()).throw(t3.ConnectError("claude: Diary offline"))
            elif change == "Stop":
                def stopped(limit):
                    a.stop()
                    return [row]
                ad.list = stopped
            else:
                row["_pid"] = 2                # same conversation, fresh connection
            return True

        h.approve = approve
        got = says(lambda: a.serve(dict(act="ask", to=[target], text="Run the tests.", pack="Draft"), g))
        safe = not any(x in str((got, h.logged, h.known, h.spoken, h.pushed)) for x in (title, "Firefox", "Diary", "lamp-shop", "Draft"))
        expected = [("c1", 2)] if change in ("unchanged", "private after sending") else []
        check(f"{target}, {change}: verify the approved destination", approved == [True] and sent == expected and not a.kept and
              (change == "unchanged" or safe and not h.logged), (got, sent, approved))

    for when in ("before approval", "at dispatch", "unchanged"):
        from unittest.mock import patch
        with patch.object(agents.parts, "stays", return_value=True):
            a, h, g, *_ = made(yes=True)       # the one queue pass below owns the clock
        ticks, hidden, sent = iter((False, True)), set(), []
        a.keeper = SimpleNamespace(is_alive=lambda: True)
        a.off = SimpleNamespace(wait=lambda _: next(ticks), is_set=lambda: False)
        a.private = lambda app, title="": title in hidden
        row = dict(app="claude", title="Pricing", place="Store", id="c1", status="idle")
        a.keep("claude", "Pricing", row, "Draft", False, ask=when != "before approval")
        a.look = lambda only, **kw: [dict(app="claude", ok=True, rows=[row])] if only == ["claude"] else []
        a.hub["claude"].send = lambda c, *x, **kw: sent.append(c["id"]) or {}
        a.seen, a.follow = lambda *args: "landed", lambda *args, **kwargs: None
        if when == "before approval":
            hidden.add("Store")
            row.update(title="Replacement", place="Public")
        elif when == "at dispatch":
            deliver = a.deliver
            def later(*args, **kwargs):
                hidden.add("Store")
                return deliver(*args, **kwargs)
            a.deliver = later
        a.hand_over()
        check(f"queued title {when}: no private send or disclosure", sent == ["c1"] and not a.kept if when == "unchanged" else
              not sent and len(a.kept) == 1 and not h.spoken and not h.known and not h.logged, (sent, h.spoken, h.known))


def shared_approval():
    """Three recipients compete with an old panel read. Only a fresh list can authorize delivery."""
    from unittest.mock import patch
    for change in ("unchanged", "renamed", "missing", "duplicate", "private", "private at dispatch", "failed", "Stop"):
        with patch.object(agents.parts, "stays", return_value=True):
            a, h, apps = t3.agents_test.made("Tell Pricing, Billing and Inventory to run the tests")
        ad, names = apps["claude"], ("Pricing", "Billing", "Inventory")
        ad.rows = [(name.lower(), name, "idle", 10, "idle") for name in names]
        rows, request, deliver = ad.list, a.hub._request, a.deliver
        started, release = threading.Event(), threading.Event()
        cards, reads, sent, hidden = [], [], [], set()
        a.private = lambda app, title="": title in hidden
        a.keeper = SimpleNamespace(is_alive=lambda: True)   # no real queue worker, even on failure
        a.seen, a.follow = lambda *args: "landed", lambda *args, **kwargs: None

        def listing(limit):
            current = rows(limit)
            if len(cards) != 3:
                return current
            reads.append(1)
            if len(reads) == 1:
                started.set()
                assert release.wait(2)
                return [dict(r, _pid=1) for r in current]  # stale, before he finished approving
            if change == "renamed":
                current[1]["title"] = "Other"
            elif change == "missing":
                current.pop(1)
            elif change == "duplicate":
                current.append(dict(current[1]))
            elif change == "failed":
                raise t3.ConnectError("claude: unavailable")
            elif change == "Stop":
                a.stop()
            return [dict(r, _pid=len(reads)) for r in current]

        def approve(*args, **kwargs):
            cards.append(True)
            if len(cards) == 3:
                request("claude", 80, None)    # an unrelated caller owns the old read
                assert started.wait(2)
                if change == "private":
                    hidden.add("Billing")
            return True

        def competing(name, limit, pending):
            ticket, job = request(name, limit, pending)
            if name == "claude" and ticket is None:
                release.set()                  # deterministic contention without sleeps
            return ticket, job

        def dispatch(c, *args, **kwargs):
            if change == "private at dispatch" and c["id"] == "billing":
                hidden.add("Billing")
            return deliver(c, *args, **kwargs)

        h.approve, a.hub._request, ad.list, a.deliver = approve, competing, listing, dispatch
        ad.send = lambda c, *args, **kwargs: sent.append((c["id"], c.get("_pid"))) or {}
        step = dict(act="send", to=[name + " in Claude" for name in names], text="Run the tests.", pack="Note")
        try:
            got = says(lambda: a.serve(step))
            want = [] if change in ("failed", "Stop") else [name.lower() for name in names if name != "Billing" or change == "unchanged"]
            expected = 2 if change == "Stop" else 3 if change.startswith("private") else 4
            versions = [v for _, v in sent]
            check(f"three approved chats, {change}: independent fresh reads and only verified sends",
                  len(cards) == 3 and release.is_set() and len(reads) == expected and sorted(c for c, _ in sent) == sorted(want)
                  and len(set(versions)) == len(versions) and all(2 <= v <= expected for v in versions) and not a.kept
                  and (change == "unchanged" or "Billing" not in str(got)), (got, cards, reads, sent, a.kept))
            if change == "renamed":
                before = list(sent)
                ad.list = lambda limit: [dict(r, _pid=5) for r in rows(limit)]
                says(lambda: a.serve(step))
                check("when the original chat returns, a retry skips both recipients that got it",
                      sent == before + [("billing", 5)] and not a.kept, sent)
        finally:
            release.set()
            a.close()


def independent_destinations():
    """A second app is slow and one T3 chat becomes private after the first T3 read."""
    from unittest.mock import patch
    with patch.object(agents.parts, "stays", return_value=True):
        a, h, apps = t3.agents_test.made("Tell four chats to run the tests", yes=True)
    apps["t3"] = t3.agents_test.App("t3", [(n.lower(), n, "idle", 10, "idle") for n in ("Search", "Alerts")])
    apps["claude"].rows = [(n.lower(), n, "idle", 10, "idle") for n in ("Pricing", "Billing")]
    a.private = lambda app, title="": title == "Diary"
    a.keeper = SimpleNamespace(is_alive=lambda: True)
    a.seen, a.follow = lambda *args: "landed", lambda *args, **kwargs: None
    t3rows, clauderows, deliver = apps["t3"].list, apps["claude"].list, a.deliver
    snapshot, renamed, sending, rechecked = (threading.Event() for _ in range(4))
    reads, sent = [], []

    def t3list(limit):
        rows = t3rows(limit)
        if len(h.asked) == 4:
            if renamed.is_set():
                rows[1]["title"] = "Diary"
            reads.append(rows[1]["title"])
            if rows[1]["title"] == "Diary":
                rechecked.set()
            snapshot.set()
        return rows

    def clist(limit):
        if len(h.asked) == 4:
            assert snapshot.wait(2)
            renamed.set()
            assert rechecked.wait(2)    # a slow Claude read cannot block a fresh T3 read
            reads.append("Claude")
        return clauderows(limit)

    def send(c, *args, **kwargs):
        if c["id"] == "search":
            sending.set()
            assert rechecked.wait(2)    # nor can a send already in progress
        sent.append(c["id"])
        return {}

    def dispatch(c, *args, **kwargs):
        if c["id"] == "alerts":
            assert renamed.wait(2) and sending.wait(2)
        return deliver(c, *args, **kwargs)

    apps["t3"].list, apps["claude"].list, a.deliver = t3list, clist, dispatch
    apps["t3"].send = apps["claude"].send = send
    step = dict(act="send", to=["Search in T3 Code", "Alerts in T3 Code", "Pricing in Claude", "Billing in Claude"],
                text="Run the tests.", pack="Note")
    try:
        got = says(lambda: a.serve(step))
        check("two apps: the second T3 chat is checked again while Claude and the first send are still busy",
              len(h.asked) == 4 and reads == ["Alerts", "Diary", "Claude", "Claude"] and sorted(sent) == ["billing", "pricing", "search"]
              and not a.kept and "Diary" not in str(got) and "Alerts" not in str(got), (got, reads, sent, a.kept))
    finally:
        a.close()


def goes():
    """"The thread for PR 133", wherever a thread can be named."""
    older_links()
    shared_approval()
    independent_destinations()
    title_privacy()
    changing_targets()
    have(b2=[pull(133)], c3=[pull(140, "Prices")]); a, h, g, opened, shown = made(at="a1")
    for text, to in (("Go to the thread for PR 133", "b2"), ("Open the PR 140 thread", "c3"), ("Take me to the thread that made pull request one thirty three", "b2")):
        shown.clear(); s = quick(a, text, g); got = s and says(lambda: a.serve(s, g)); check(f'"{text}"', shown == [to] and got is None, (s, got, shown))
    check("a number that none has: not a guess", quick(a, "Go to the thread for PR 555", g) is None and "no thread in T3 Code has pull request 555" in says(lambda: a.find("the thread for PR 555 in T3 Code")), says(lambda: a.find("the thread for PR 555 in T3 Code")))
    a, h, g, *_ = made("tell the thread for PR 133 to run the tests", yes=True); W.calls.clear(); got = says(lambda: a.serve(dict(act="send", to=["the thread for PR 133"], text="Run the tests."), g))
    check("a message to it: he sees first which thread that is, for a number can be heard wrongly", h.asked and "Fix the Firefox menu" in str(h.asked) and [c[0][2] for c in W.calls if c[0][:2] == ["thread", "send"]] == ["b2"], (got, h.asked, W.calls))
    a, h, g, *_ = made("tell the thread for PR 133 to run the tests", yes=False); W.calls.clear(); says(lambda: a.serve(dict(act="send", to=["the thread for PR 133"], text="Run the tests."), g)); check("without his yes nothing goes out", not [c for c in W.calls if c[0][:2] == ["thread", "send"]], W.calls)
    have(b2=[pull(133)]); W.threads[1]["title"] = "PR 133 cleanup"
    for order, to in (("tell the PR 133 thread to run the tests", "the PR 133 thread"), ("send run the tests to the thread for PR 133", "the thread for PR 133"), ("tell the thread for PR 133 to run the tests", "PR 133 cleanup in T3 Code"), ("tell the PR 133 agent to run the tests", "PR 133 cleanup in T3 Code"),
                      ("tell PR 133's thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell the 133 thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell pull request one thirty three to run the tests", "PR 133 cleanup in T3 Code"), ("ask the PR cleanup thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell the PR133 agent to run the tests", "PR 133 cleanup in T3 Code"), ("tell the PR-133 agent to run the tests", "PR 133 cleanup in T3 Code"), ("tell the #133 thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell P.R. 133's thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell the one hundred and thirty three cleanup thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell the one three three cleanup thread to run the tests", "PR 133 cleanup in T3 Code"), ("tell the 133 cleanup agent to run the tests", "the 133 cleanup agent in T3 Code")):
        a, h, g, *_ = made(order, yes=False); W.calls.clear(); says(lambda: a.serve(dict(act="send", to=[to], text="Run the tests."), g)); check(f'"{order}" when a thread is called that as well: he sees it first', h.asked and not [c for c in W.calls if c[0][:2] == ["thread", "send"]], (h.asked, W.calls))
    W.threads[1]["title"] = "1 cleanup"; have(c3=[pull(1)]); a, h, g, *_ = made("tell the #1 thread to run the tests", yes=False); W.calls.clear(); says(lambda: a.serve(dict(act="send", to=["1 cleanup in T3 Code"], text="Run the tests."), g)); check("#1 is a number as well", h.asked and not [c for c in W.calls if c[0][:2] == ["thread", "send"]], (h.asked, W.calls))
    for title, n, said in (("Twenty one cleanup", 21, "tell thread twenty one to run the tests"), ("Number one cleanup", 1, "tell the number one thread to run the tests"), ("One oh three cleanup", 103, "tell the one oh three thread to run the tests"), ("Thirteen hundred and forty two", 42, "tell the thirteen hundred and forty two thread to run the tests"), ("One thousand and five", 1005, "tell the one thousand and five thread to run the tests"), ("Thirteen oh five cleanup", 1305, "tell thread thirteen oh five to run the tests"), ("A thousand things", 1000, "tell thread a thousand to run the tests"), ("Thirteen o five", 1305, "tell the thirteen o five thread to run the tests")):
        W.threads[1]["title"] = title; have(c3=[pull(n)]); a, h, g, *_ = made(said, yes=False); W.calls.clear(); says(lambda: a.serve(dict(act="send", to=[f"{title} in T3 Code"], text="Run the tests."), g)); check(f"{said!r}: he sees it, for another one has {n}", h.asked and not [c for c in W.calls if c[0][:2] == ["thread", "send"]], (h.asked, W.calls))
    W.threads[1]["title"] = "Fix the Firefox menu 2"; have(b2=[pull(133)], c3=[pull(21)]); a, h, g, *_ = made("tell the firefox menu 2 one to run the tests", yes=False); W.calls.clear(); says(lambda: a.serve(dict(act="send", to=["the firefox menu 2 one"], text="Run the tests"), g)); check("a thread that he names by its title gets it at once, as before", not h.asked and [c for c in W.calls if c[0][:2] == ["thread", "send"]], (h.asked, W.calls))
    W.threads[1]["title"] = "Fix the Firefox menu"; a, h, g, *_ = made(at="a1")
    have(b2=[pull(133)], c3=[pull(133)]); a.look(); check("two threads have it: he is asked which one gets the message", "Which one in T3 Code" in says(lambda: a.find("the thread for PR 133", reach=True)), says(lambda: a.find("the thread for PR 133", reach=True)))
    bare = lambda n: {k: v for k, v in pull(n).items() if k != "snapshot"}          # linked a moment ago, and T3 Code has not looked at it yet
    titles = [t["title"] for t in W.threads]
    for title, had, order, to, text, card in (
            ("Fix 133", [bare(133)], "tell the 133 thread to run the tests", "133", "Run the tests.", True), ("Fix 1305", [bare(1305)], "tell the thirteen oh five thread to run the tests", "1305", "Run the tests.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread for pr 133 to run the tests", "the Firefox menu", "Run the tests.", True),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread for pr 133 to run the tests", "the Firefox menu", "Run the tests for PR 133.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread for 133 to run the tests", "the Firefox menu", "Run the tests.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread that has number 133 to run the tests", "the Firefox menu", "Run the tests for 133.", True),
            ("Fix the Firefox menu", [pull(133)], "ask the firefox menu thread for pr 133 if it's ready", "the Firefox menu", "Is PR 133 ready?", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread for pr 133, run the tests", "the Firefox menu", "Run the tests for PR 133.", True), ("Fix the Firefox menu", [pull(133)], "ask the firefox menu thread about pr 133 what is new", "the Firefox menu", "What is new in PR 133?", True),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to use two workers", "the Firefox menu", "Use two workers", False),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to run the tests", "the Firefox menu", "Run the tests", False),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to rebase pr 133", "the Firefox menu", "Rebase PR 133.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to rebase pr 140", "the Firefox menu", "Rebase PR 140.", True), ("Fix the Firefox menu", [pull(1)], "tell the firefox menu thread for pr one in weather notes to run the tests", "the Firefox menu", "Run the tests for PR 1 in weather notes.", True), ("Fix the Firefox menu", [], "tell the firefox menu thread for pr 133 in weather notes to run the tests", "the Firefox menu", "Run the tests for PR 133 in weather notes.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to use two workers", "the Firefox menu", "Use 2 workers.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to run the tests", "the Firefox menu", "Run the tests.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread that pr 133 is merged", "the Firefox menu", "PR 133 is merged.", True),
            ("Fix the Firefox menu", [pull(133)], "tell the other one to use two workers", "the other one", "Use two workers.", True), ("Phase 2", [pull(133)], "tell the phase 2 thread to run the tests", "phase 2", "Run the tests", False),
            *(("Fix the Firefox menu", [pull(1)], f"tell the firefox menu thread for {x} in weather notes to run the tests", "the Firefox menu", "Run the tests.", True) for x in ("p.r. one", "P. R. 1", "the pull-request", "the merge request", "pr-1")),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to merge the P.R.", "the Firefox menu", "Merge the P.R.", True), ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to review it", "the Firefox menu", "Review PR 133.", True),
            ("Fix the Firefox menu", [pull(133)], "tell the firefox menu thread to review https://example.com/someone/lamp-shop/pull/144", "the Firefox menu", "Review https://example.com/someone/lamp-shop/pull/144", True)):
        W.threads[1]["title"] = title; have(b2=[bare(140), pull(133, repo="someone/other")] if not had else [bare(140)], c3=had); a, h, g, *_ = made(order, yes=False); W.calls.clear(); got = says(lambda: a.serve(dict(act="send", to=[to], text=text), g)); sent = [c for c in W.calls if c[0][:2] == ["thread", "send"]]; check(f'"{order}" {"is shown first" if card else "goes out at once"}', bool(h.asked) == card and bool(sent) != card, (got, h.asked, W.calls))
    for t, title in zip(W.threads, titles): t["title"] = title
    have(b2=[pull(133)]); W.threads[0]["title"] = "PR 555 thread"; a.look(); check("one that is only called that", a.find("the PR 555 thread")["id"] == "a1"); W.threads[0]["title"] = "Login page"
    a, h, g, *_ = made(at="a1"); real, t3s = a.hub.apps["claude"].list, a.hub.apps["t3"].list; a.hub.apps["claude"].list = lambda limit=20: [dict(r, title="PR 42") if r["title"] == "Video edit" else r for r in real(limit)]
    def closed(limit=80): raise t3.NotOpen("t3: T3 Code is not open")
    a.hub.apps["t3"].list = closed; found = lambda to: got if isinstance(got := says(lambda: a.find(to)), str) else (got["app"], got["title"])
    check("T3 Code is closed, and a chat in Claude is called that: that one", found("the PR 42 thread") == ("claude", "PR 42"), found("the PR 42 thread"))
    for to in ("the PR 42 thread in T3 Code", "the PR 43 thread", "the PR 4 thread", "the PR 142 thread"): check(f"T3 Code is closed: {to} is not to be seen, and he hears why", "T3 Code is not open" in found(to), found(to))
    a.hub.apps["t3"].list = t3s; check("it is open, and no thread there has that number: the one that is called that", found("the PR 42 thread") == ("claude", "PR 42"), found("the PR 42 thread"))
    have(b2=[pull(140)])
    for title, to, shut, wide in (("PR 142 - Fix issue #42", "the PR 42 thread", None, None), ("PR 142 - Fix issue #42", "the PR 142 thread", None, True), ("PR thirty three", "the PR one thirty three thread", None, None), ("PR one thirty three", "the PR 133 thread", True, True), ("PR 143 after PR 133", "the PR 133 thread", None, None),
                                  ("The PR #42 thread", "the thread for PR 42", True, True), ("PR 42 again", "the thread for PR 42", None, True), ("PR 42", "the thread for that PR", None, None), ("PR reviews", "the PR thread", None, True)):
        a.hub.apps["claude"].list = lambda limit=20, title=title: [dict(r, title=title) if r["title"] == "Video edit" else r for r in real(limit)]
        for ls, want, how in ((closed, shut, "closed"), (t3s, wide, "open")):
            a.hub.apps["t3"].list = ls; check(f'T3 Code is {how}, and "{title}" is {"" if want else "not "}"{to}"', (found(to) == ("claude", title)) if want else isinstance(found(to), str), found(to))
    for title, to, mine in (("PR 142 - Fix issue #42", "the PR 42 thread in Claude", 0), ("PR 142 - Fix issue #42", "the PR 142 thread in Claude", 1), ("PR 42", "my Claude PR 42 thread", 1), ("Pull request #42, #43", "the PR 42 thread in Claude", 0), ("Pull request #42, #43", "the pull request 4243 thread", 0), ("PR 133 and release notes", "the PR 133 thread in Claude", 1)):
        a.hub.apps["claude"].list = lambda limit=20, title=title: [dict(r, title=title) if r["title"] == "Video edit" else r for r in real(limit)]
        check(f'"{title}" is {"" if mine else "not "}"{to}"', (found(to) == ("claude", title)) if mine else isinstance(found(to), str), found(to))
    for to, titles, want in (("the PR #42, #43 thread", ("PR #42, #43", "PR 4243"), 0), ("the PR 42/43 thread", ("PR 42/43", "PR 4243"), 0), ("the PR 42-43 thread", ("PR 42-43", "PR 4243"), 0), ("the pull request #42, #43 thread", ("Pull request #42, #43", "Pull request 4243"), 0), ("the PR 1,234 thread", ("PR 1", "PR 1234"), 1), ("the PR 13 42 thread", ("PR 13", "PR 1342"), 1),
                             ("the pull request 4243 thread", ("Pull request forty two, forty three", "Review pull request 4243"), 1), ("the pull request 4243 thread", ("Pull request #42, forty-three", "Review pull request 4243"), 1), ("the pull request 4243 thread", ("Pull request forty-two & forty-three", "Review pull request 4243"), 1),
                             ("the pull request 1 thread", ("Pull request 1 hundred and thirty three", "Video edit"), None), ("the pull request 1 thread", ("Pull request number 1,234", "Video edit"), None), ("the pull request 133 thread", ("Pull request 1 hundred and thirty three", "PR 1"), 0),
                             ("the PR one, two thread", ("PR one, two cleanup", "PR two"), 0), ("the PR forty-two, forty-three thread", ("PR forty-two and thirty-three", "PR 42"), None), ("the PR 42 and 43 thread", ("PR #43, #42", "PR 4243"), 0), ("the PR 40 thread", ("PR forty\u2011two", "Video edit"), None), ("the PR 42 thread", ("PR forty\u2011two", "PR 40"), 0),
                             ("the thread about PR 42", ("PR 142 - Fix issue #42", "Video edit"), None), ("PR forty two forty three", ("PR forty two forty three", "PR 42"), 0), ("PR 143 after PR 133", ("PR 143 after PR 133", "PR 133"), 0),
                             # what he said besides the numbers has to fit as well
                             ("the PR 42 and 43 login thread", ("PR 42 and 43 billing", "Video edit"), None), ("the PR 42 and 43 login thread", ("PR 42 and 43 billing", "Login: PR 43, 42"), 1), ("the PR 42 and 43 for 2.0 thread", ("PR 42 and 43 for 3.0", "PR 42 and 44 for 2.0"), None),
                             ("the PR 42 and 43 for January 12 thread", ("PR 42 and 43 for January 13", "Video edit"), None), ("the PR 12 on June 12 thread", ("PR 12 on June 13", "Video edit"), None), ("the PR 12 on June 12 thread", ("PR 12 on June 13", "PR twelve on June 12"), 1), ("the PRs 42 and 43 thread", ("PRs #42, #43 and #44", "Pull requests 43 and 42"), 1),
                             ("the PR forty, two thread", ("PR forty-two", "PR 40, 2 again"), 1), ("the PR 1 thread", ("PR one thousand two hundred and thirty-four", "Video edit"), None), ("the PR 42 thread", ("PR 42 plus 43", "Video edit"), None),
                             ("the PR 42 install thread", ("PR 42 uninstall", "install #42 PR"), None), ("the PR 42 and 43 subscribe thread", ("PR 42 and 43 unsubscribe", "Video edit"), None), ("the deploy thread", ("Undeploy", "Video edit"), None), ("the uninstall thread", ("Install", "Failed installs"), None), ("the Windows installer thread", ("Windows uninstaller", "Compare Windows uninstallers"), None), ("the install thread", ("Uninstall", "Failed installs"), 1),
                             ("the iOS thread", ("BIOS", "Video edit"), None), ("the BIOS thread", ("iOS", "Video edit"), None), ("the log thread", ("Blog", "Logs"), 1), ("the art thread", ("Cart", "Video edit"), None),
                             ("the PR 42 on June 12 thread", ("Pull request 42 on June 13, sprint 12", "June 12 for #42 PR"), None), ("the PR 42 thread", ("Issue 42 PR review for pull request 142", "Video edit"), None), ("the release 2.1 PR review thread", ("Release 2.1 PR review", "Release 2.2 PR review"), 0), ("the PR 42 issue 12 thread", ("PR 42 and 12, issue 13", "Video edit"), None), ("the release 2.1 thread", ("Release 2.2, step 2.1", "Release 2.1"), 1), ("the release 2.1 thread", ("Release 2.2, step 2.1", "Release 2.1.3"), None)):
        a.hub.apps["claude"].list = lambda limit=20, titles=titles: [dict(r, id=f"p{i}", title=titles[i]) for i, r in enumerate((real(limit) * 2)[:2])]
        for ls, how in ((closed, "closed"), (t3s, "open")):
            for tail in ("", " in Claude"):
                mine = want is not None and (tail or ls is t3s or not titles[want].startswith("Review")) and titles[want]       # with T3 Code closed it can be a thread there, unless one is called just that
                a.hub.apps["t3"].list = ls; got = found(to + tail); check(f'T3 Code is {how}: "{to}{tail}" is {mine or "none of them"!r}', got == ("claude", mine) if mine else isinstance(got, str), got)
    # to write to: a word that only sounds like his is a question first. To read there, nothing is lost
    a.hub.apps["t3"].list = closed
    for to, title, sure in (("login", "Logic board", False), ("plan", "Plane tickets", False), ("code", "Codex setup", False), ("time", "Timer sound", False), ("PR 42 and 43 login", "PR 42 and 43 logic", False), ("login", "Login page", True), ("invoice", "Invoices for May", True), ("auth", "Authentication", True), ("prices", "Price list", True)):
        a.hub.apps["claude"].list = lambda limit=20, title=title: [dict(r, title=(title, "Video edit")[i]) for i, r in enumerate((real(limit) * 2)[:2])]
        got = says(lambda: a.find(f"the {to} thread in Claude", reach=True)); check(f'to write to "{to}" with "{title}" there: {"that one" if sure else "he is asked"}', got["title"] == title if sure and not isinstance(got, str) else not sure and "Do you mean " + title in str(got), got)
        check(f'to read "{to}": "{title}"', found(f"the {to} thread in Claude") == ("claude", title), found(f"the {to} thread in Claude"))
    a.hub.apps["t3"].list = t3s; a.hub.apps["claude"].list = lambda limit=20: [dict(r, title=("PR 42 again", "Undo PR 42")[i]) if i < 2 else r for i, r in enumerate(real(limit) * 2)][:2]
    check("two with that number in their name: which one?", all(x in str(found("the PR 42 thread")) for x in ("Which one", "PR 42 again", "Undo PR 42")), found("the PR 42 thread")); a.hub.apps["claude"].list = real; have(b2=[pull(133)])
    a.hub.apps["claude"].list = lambda limit=20: [dict(r, title="Issue 42 PR review for pull request 142") if r["title"] == "Video edit" else r for r in real(limit)]; got = says(lambda: a.find("the PR 42 thread in Claude", digest=True)); check("nor is the chat about issue 42 read to sum up PR 42", isinstance(got, str), got); a.hub.apps["claude"].list = real
    # his words decide: once they speak of a pull request, it has to be plain that it belongs to the message
    a, h, g, *_ = made(); h.order = None
    for to in ("the PR 133 chat in Claude", "PR 133 in Claude", "the chat for P.R. one thirty three in Claude", "Claude's pull request 133 thread", "Claude for PR 133", "Claude #133", "the Claude Code one with merge request 133", "the chat in Claude Code handling PR 133", "my Claude PR 133 session"):
        for order in ("Tell {} to run the tests.", "Ask {} if it is ready", "Send run the tests to {}", "Message {}: run the tests", "Let {} know that it is done", "Have {} run the tests", "In {}, say run the tests", "And then tell {}, run the tests", "Tell {} run the tests"):
            h.said = order.format(to); check(f'"{h.said}": he sees which chat it is', a.by_pull(["Claude"]))
    for text, to in (("Tell Claude to check PR 133.", "Claude"), ("Ask Claude what's new in PR one thirty three", "Claude"), ("Ask Claude and Codex to review pull request #133", "Claude|Codex"), ("Have Claude Code review P.R. 133", "Claude"), ("Can you get Codex to look at PR 133?", "Codex"), ("Tell Claude, PR 133 is merged", "Claude"), ("Send the summary of PR 133 to Claude", "Claude"),
                     ("Tell the video edit chat in Claude to check PR 133", "video edit in Claude"), ("Tell the invoice #42 chat in Claude to add the tax", "Invoice #42 in Claude"), ("Tell the phase 2 chat in Claude to open a PR", "phase 2 in Claude"), ("Ask Claude how my PRs are doing", "Claude")):
        h.said = text; check(f'"{text}": that goes there at once', not a.by_pull(to.split("|")))
    # written as one word, or in a second order in the same breath. And where the planner sends it has to be what he named
    for text, *to in (("Tell Claude PR133 to run the tests.", "Claude"), ("Tell Claude to run the tests and ask PR 133 in Codex to run the tests.", "Claude", "Codex"), ("Tell Claude to run the tests, then send the results to PR 133", "Claude"), ("Tell Claude to run the tests and PR 133 to do the same", "Claude"), ("Send the notes to Claude and tell the PR 133 chat to go on", "Claude"),
                      ("Ask Claude to check the build, and get PR 133 to lint", "Claude"), ("Tell Claude to check PR 133 and Codex to run the tests", "Codex"), ("Tell the video edit chat in Claude to check PR 133", "Claude", "Login page in Claude", "video edit in Codex"), ("Tell Claude to check PR 133", "Codex", "Login page in Claude"), ("Tell Claude PR " + "9" * 5000, "Claude")):
        for n in to: h.said = text; check(f'"{text[:90]}" and the planner says {n}: he sees it first', a.by_pull([n]))
        h.said, h.order = "", text; check(f'"{text[:90]}" after a pause as well', a.by_pull(to)); h.order = None
    for text, to in (("In Claude, tell the video edit chat to run the tests for PR 133", "the video edit chat in Claude"), ("Tell the video edit chat to run the tests for PR 133", "Video edit in Claude"), ("Tell Claude to review and merge PR 133", "Claude"), ("Ask Claude to look at PR 133 and let me know", "Claude"), ("Tell Claude to run the tests and post a comment on PR 133", "Claude"), ("Tell Claude to fix the tests, then rebase PR 133", "Claude"), ("Ask Claude to compare PR 133 with PR 134", "Claude")):
        h.said = text; check(f'"{text}": that goes there at once', not a.by_pull([to]))
    for text in GOES_TO_A_PULL.replace("\n", " | ").split(" | "): h.said = text; check(f'"{text}": he sees it first', a.by_pull(["Claude"]))
    for text in TELLS_OF_A_PULL.replace("\n", " | ").split(" | "): h.said = text; check(f'"{text}": Claude gets that at once', not a.by_pull(["Claude"], text=text))
    for text in ("Tell Claude to check " + "PR " * 950, "Tell Claude to check PR 1" + " and 1" * 480, "Tell Claude to check PR 1 " + "w/" * 1400, "Tell Claude to review PR 133 and PR " + "9" * 4950, "Hey " * 1200 + "tell Claude PR 1", "1. " * 1666, "1. " * 1500 + "PR 1", "Tell Claude to check " + "'" * 4979, "Tell Claude to check PR 1 " + "o " * 2400): h.said, at = text, time.perf_counter(); a.by_pull(["Claude"]); check(f"{text[:40]}...: {len(text)} letters take no time", time.perf_counter() - at < 1)
    # what is sent has to speak of it as well, or it was where it goes
    for text, sent, card in (("Tell Claude to check PR 133", "Check PR 133.", False), ("Tell Claude to check PR 133", "Check pull request #133.", False), ("Tell Claude to check PR one thirty three", "Check PR 133.", False), ("Ask Claude to look at https://github.com/a/b/pull/133", "Look at https://github.com/a/b/pull/133", False), ("Ask Claude how that PR is doing", "How is that PR doing?", False), ("Tell Claude to compare PR 133 with PR 134", "Compare PR 133 with PR 134.", False),
                             ("Tell Claude to run the tests for PR 133", "Run the tests.", True), ("Tell Claude to run the tests for PR 133", "Run the tests for PR 134.", True), ("Tell Claude to compare PR 133 with PR 134", "Compare it with PR 134.", True), ("Tell Claude to run the tests", "Run the tests.", False)):
        h.said = text; check(f'"{text}", and "{sent}" would be sent: {"he sees it first" if card else "at once"}', a.by_pull(["Claude"], text=sent) == card)
    h.said = "Tell Claude to check PR 133."; check("unless the planner takes the number for the address", a.by_pull(["133 in Claude"]) and a.by_pull(["Claude #133"]))
    # Claude was closed when he named only the number, and what opens is the one for a pull request
    for title, card in (("PR 133", True), ("Issue 133", False)):
        a, h, g, *_ = made("tell the 133 chat in Claude to run the tests"); app, went = a.hub.apps["claude"], []; mine, a.LOOKS = app.list, .05; a.deliver = lambda c, *x, **k: went.append(c["title"]) or "has it"
        def none(limit=20): raise t3.NotOpen("claude: Claude is not open")
        app.list = none; says(lambda: a.serve(dict(act="send", to=["the 133 chat in Claude"], text="Run the tests."), g)); check("it waits for the app without a question", not h.asked and len(a.kept) == 1, (h.asked, a.kept))
        app.list = lambda limit=20: [dict(r, title=title, status="idle") for r in mine(limit) if r["title"] == "Video edit"]; end = time.time() + 5
        while a.kept and time.time() < end: time.sleep(.02)
        check(f"then {title} opens: {'he is asked first' if card else 'it goes there'}", bool(h.asked) == card and went == ([] if card else [title]) and not a.kept, (h.asked, went, a.kept)); a.off.set()
    # named by its pull request, one in another app is shown first as well
    for title, order, to, how, card in (("Pull Request 133", "tell the thread for PR 133 to run the tests", "the thread for PR 133", "T3 Code closed", True), ("PR 133", "tell the PR 133 chat in Claude to run the tests", "the PR 133 chat in Claude", "", True), ("PR 133", "tell the PR 133 chat in Claude to run the tests", "PR 133 in Claude", "Claude closed", True),
                                        ("Pull request 133", "tell the pull request 133 chat in Claude to run the tests", "Pull request 133 in Claude", "Claude closed", True), ("Video edit", "tell the video edit chat in Claude to run the tests", "the video edit chat in Claude", "", False),
                                        # the planner left "PR" out, or all of the name
                                        *(("Issue 133", order, "Claude", how, True) for how in ("", "Claude closed") for order in ("tell Claude, the one working on PR 133, to run the tests", "tell Claude to wait, then send PR 133 this message: run the tests", "tell the PR No. 133 chat in Claude to run the tests", "open the PR 133 chat in Claude and tell Claude to run the tests", "tell Claude to wait. #133 in Claude should run the tests", "tell the Claude chat for the failing PR to run the tests", "tell the Claude chat for the new PR to run the tests", "tell Claude (#133) to run the tests", "tell the PR strategy chat in Claude to run the tests", "tell Claude to wait, then have the AI that opened PR 133 run the tests")), *((title, "tell the PR 133 chat in Claude to run the tests", to, how, True) for title in ("PR 133", "Issue 133") for to in ("the 133 chat in Claude", "Claude") for how in ("", "Claude closed")), ("PR number 133", "tell number 133 in Claude to run the tests", "number 133 in Claude", "", True), ("PR 133", "tell PR 133 in Claude to run the tests", "133 in Claude", "", True),
                                        ("PR 133", "send run the tests to the Claude chat for pull request one thirty three", "133 in Claude", "", True), ("PR 133", "tell the 133 pull request in Claude to run the tests", "133 in Claude", "", True), ("PR 133", "tell the merge request 133 chat in Claude to run the tests", "133 in Claude", "", True), ("PR 133", "ask Claude's PR 133 thread to run the tests", "133 in Claude", "", True), ("Issue 133", "Send run the tests to PR 133 in Claude.", "Claude #133", "", True), ("Issue 133", "Send run the tests to PR 133 in Claude.", "Claude", "Claude closed", True), ("PR 133", "tell #133 in Claude to run the tests", "#133 in Claude", "", True), ("PR 133", "tell the chat for that PR in Claude to run the tests", "Claude", "", True),
                                        *((title, order, to, how, False) for how in ("", "Claude closed") for title, order, to in (("Invoice #42", "tell the invoice #42 chat in Claude to run the tests", "Invoice #42 in Claude"), ("Invoice 42", "tell the invoice 42 chat in Claude to run the tests", "invoice 42 in Claude"),
                                                                                                                                  ("Phase 2", "tell the phase 2 chat in Claude to run the tests", "phase 2 in Claude"), ("Video edit", "tell Claude to run the tests for PR 133", "Claude"), ("PR 133 cleanup", "tell Claude to run the tests", "Claude")))):
        for yes in (False, True) if card else (False,):
            a, h, g, *_ = made(order, yes=yes); app, went, kept = a.hub.apps["claude"], [], []; mine = app.list; app.list = lambda limit=20: [dict(r, title=title) if r["title"] == "Video edit" else r for r in mine(limit) if to != "Claude" or r["title"] == "Video edit"]
            if how: a.hub.apps["claude" if "Claude" in how else "t3"].list = closed if "T3" in how else lambda limit=20: (_ for _ in ()).throw(t3.NotOpen("claude: Claude is not open"))
            a.deliver, a.keep = lambda c, *x, **k: went.append(c["title"]) or "has it", lambda *x, **k: kept.append(k["ask"]); says(lambda: a.serve(dict(act="send", to=[to], text="Run the tests for PR 133." if order.endswith("tests for PR 133") else "Run the tests."), g))
            check(f'"{order}" for {to!r} called {title!r}, {how or "all open"}, he says {"yes" if yes else "no"}: {"shown first" if card else "at once"}', bool(h.asked) == card and (went, kept) == (([], []) if card and not yes else ([], [card]) if "Claude" in how else ([title], [])), (h.asked, went, kept))


def waits():
    """"Tell me when it is merged": once, when it has happened, and not before."""
    news, busy, real = [], [None], agents.pc.others; agents.pc.others = lambda host: busy[0]() if callable(busy[0]) else busy[0]

    def fresh(**by):
        have(**by); a, h, g, *_ = made(at="a1"); a.keep_peeping, h.say = lambda: None, lambda text, **k: news.append(text); news.clear(); busy[0] = None; return a, h, g

    def wait(a, g, *what): return [says(lambda: a.serve(quick(a, f"Tell me when {x}", g), g)) for x in what or ("PR 133 is merged",)]
    over = lambda **k: pull(133, **{**dict(state="merged", mergedAt=iso(5)), **k})
    a, h, g = fresh(a1=[pull(133, checksState="pending")], b2=[pull(140, "Menus")]); a.WATCHES = .05; del a.keep_peeping
    try:
        s = quick(a, "Tell me when PR 133 is merged", g); got = says(lambda: a.serve(s, g)); check("it waits", got == "I will say when 133 (Fix login) is merged." and len(a.eyes) == 1, (got, a.eyes)); time.sleep(.4); check("nothing has happened, so he hears nothing", not news, news)
        got = says(lambda: a.serve(quick(a, "Let me know when the checks are done on PR 133", g), g)); check("also for its checks", got == "I will say when 133 (Fix login) has its checks done." and len(a.eyes) == 2, (got, a.eyes)); says(lambda: a.serve(quick(a, "Let me know when the checks are done on PR 133", g), g)); check("asked twice, it waits once", len(a.eyes) == 2, a.eyes)
        have(a1=[pull(133, checksState="failing", watch=dict(failedChecks=["build"]))], b2=[pull(140, "Menus")]); time.sleep(.4); check("the checks are through, and one failed", news == ["Pull request 133 (Fix login) has a failed check, build."] and len(a.eyes) == 1, (news, a.eyes)); news.clear()
        have(a1=[pull(133, state="merged", mergedAt=iso(30))], b2=[pull(140, "Menus")]); time.sleep(.4); check("merged: he hears it once, and the waiting is over", news == ["Pull request 133 (Fix login) was merged just now."] and not a.eyes and a.peeper is None, (news, a.eyes)); time.sleep(.2); check("not again", len(news) == 1, news); news.clear()
        got = says(lambda: a.serve(quick(a, "Tell me when PR 133 is merged", g), g)); check("what has happened already he hears at once, and how old that is", got.startswith("133 (Fix login) was merged just now. So there is nothing to wait for. T3 Code looked ") and not a.eyes, got)
        says(lambda: a.serve(quick(a, "Tell me when PR 140 is merged", g), g)); W.threads, real_threads = [], W.threads; time.sleep(.3); check("it is out of sight for a moment: it goes on waiting", len(a.eyes) == 1 and not news, (a.eyes, news)); W.threads = real_threads
        a.serve(dict(act="drop"), g); check('"stop waiting" ends it', not a.eyes); a.eyes = [dict(host="github.com", repo="someone/lamp-shop", n=140, until="merged", at=time.time())]; a.forget(0); check("and so does forgetting everything", not a.eyes)
        a.file = t3.HOME / "open.json"; says(lambda: a.serve(quick(a, "Tell me when PR 140 is merged", g), g)); a.off.set(); b, h, *_ = made(at="a1"); h.say = lambda text, **k: news.append(text); b.file, b.WATCHES = a.file, .05; b.was, b.can_resume = b.left(), True; check("a restart does not lose it", [x["n"] for x in b.eyes] == [140], b.eyes)
        b.resume(); have(b2=[pull(140, "Menus", "closed", closedAt=iso(20))]); time.sleep(.4); check("closed without a merge: he hears that too", news == ["Pull request 140 (Menus) was closed just now and not merged."] and not b.eyes, (news, b.eyes)); check("nothing is left on the disk", not a.file.exists()); b.off.set()
        hides = privacy.names.hides
        for what in ("forget", "hide", "drop", "close"):        # he lets go of it during the call, or right before he hears it
            for late in (False, True):
                a, h, g = fresh(a1=[pull(133)]); wait(a, g); have(a1=[over()]); then, meant = a.pull, a.meant
                act = dict(forget=lambda: a.forget(0), hide=lambda: setattr(privacy.names, "hides", lambda app, title="": "it" if "Login" in title else ""), drop=lambda: a.serve(dict(act="drop"), g), close=a.close)[what]
                if late: busy[0] = lambda: act()
                else: busy[0] = ("call", "Zoom"); a.peep_once(); waited = len(a.eyes); act(); busy[0] = None
                a.off.is_set() or a.peep_once(); check(f"{what} {'right before he hears it' if late else 'during the call'}: he does not hear it, and it is not what he spoke of", not news and (late or waited == 1) and a.pull in (then, None) and a.meant is meant, (news, a.pull)); privacy.names.hides = hides
        a, h, g = fresh(a1=[pull(133)]); wait(a, g); have(a1=[over()]); busy[0] = ("call", "Zoom"); a.peep_once(); a.peep_once(); n = len(news), len(a.eyes); busy[0] = None; a.peep_once(); a.peep_once(); check("in a call he hears nothing of it, and once when it is over", n == (0, 1) and news == ["Pull request 133 (Fix login) was merged just now."] and not a.eyes, (n, news, a.eyes))
        a, h, g = fresh(a1=[pull(133, checksState="pending")]); wait(a, g, "the checks are done on PR 133"); busy[0] = ("call", "Zoom"); have(a1=[pull(133, checksState="failing", watch=dict(failedChecks=["build"]))]); a.peep_once(); have(a1=[pull(133, "Another name")]); busy[0] = None; a.peep_once(); check("what changed during the call he hears as it is then", news == ["Pull request 133 (Another name) is green, and nothing stands in its way."], news)
        for what in ("closed", "empty", "private"):             # T3 Code cannot say it when the call is over: he hears it when it can, and only once
            a, h, g = fresh(a1=[pull(133)]); wait(a, g); have(a1=[over()]); look, all_ = a.look, W.threads[:]
            if what == "empty": W.threads[:] = []
            elif what == "private": privacy.names.hides = lambda app, title="": "it" if "Login" in title else ""
            else: a.look = lambda *x, **k: [dict(app="t3", ok=False, why="", rows=[])]
            a.peep_once(); n = len(news), len(a.eyes); a.look, W.threads[:], privacy.names.hides = look, all_, hides; a.peep_once(); a.peep_once(); check(f"T3 Code is {what} when the call is over: not said now, not lost, and told once when it is back", n == (0, 1) and len(news) == 1 and not a.eyes, (n, news, a.eyes))
        helper = next(t for t in W.threads if t["id"] == PRICE_HELPER)
        was = helper["title"]
        a, h, g = fresh(**{PRICE_HELPER: [pull(77, "Hidden work")]})
        wait(a, g, "PR 77 is merged")
        n = len(a.eyes)
        have(**{PRICE_HELPER: [pull(77, "Hidden work", "merged", mergedAt=iso(4))]})
        helper["title"] = "Diary"
        privacy.names.hides = lambda app, title="": "it" if "Diary" in title else ""
        a.peep_once()
        check("its helper has a private name by now: he does not hear of it", n == 1 and not news, (n, news))
        helper["title"], privacy.names.hides = was, hides
        a, h, g = fresh(a1=[pull(133, checksState="pending")], b2=[pull(133, checksState="pending")]); wait(a, g, "the checks are done on PR 133"); have(a1=[pull(133, checksState="failing", seen=5, watch=dict(failedChecks=["Secret plan"]))], b2=[pull(133, checksState="failing")]); privacy.names.hides = lambda app, title="": "it" if "Login" in title else ""; a.peep_once(); check("the name of the failed check came from a thread that is private now: it is not said", len(news) == 1 and "Secret" not in news[0], news); privacy.names.hides = hides
        a, h, g = fresh(a1=[pull(133)], b2=[pull(140, "Menus")]); wait(a, g, "PR 133 is merged", "PR 140 is merged"); have(a1=[over()], b2=[pull(140, "Menus", "merged", mergedAt=iso(4))]); turns = []; busy[0] = lambda: turns.append(1) or (("call", "Zoom") if len(turns) > 1 else None); a.peep_once(); check("a call begins between two of them: the second one waits", len(news) == 1 and len(a.eyes) == 1, (news, a.eyes)); busy[0] = None; a.peep_once(); check("and comes afterwards", len(news) == 2 and not a.eyes, news)
        a, h, g = fresh(a1=[pull(133)], c3=[pull(140, "Menus")]); wait(a, g, "PR 133 is merged", "PR 140 is merged"); have(a1=[over()], c3=[pull(140, "Menus", "merged", mergedAt=iso(4))]); was, first = W.threads[2]["title"], []
        def spoke(text, **k): first.append(text); W.threads[0 if "140" in text else 2]["title"] = "Diary"; privacy.names.hides = lambda app, title="": "it" if "Diary" in title else ""
        login, h.say = W.threads[0]["title"], spoke; a.peep_once(); check("the next one gets a private name while he hears of the first: he does not hear of that one", len(first) == 1 and len(a.eyes) == 1, (first, a.eyes)); W.threads[2]["title"], W.threads[0]["title"], privacy.names.hides = was, login, hides
        for what in ("forget", "drop", "close"):                # the last thing that takes any time is to read his private names
            a, h, g = fresh(a1=[pull(133)]); wait(a, g); have(a1=[over()]); shy = a.shy; act = dict(forget=lambda: a.forget(0), drop=lambda: a.serve(dict(act="drop"), g), close=a.off.set)[what]; asked = []
            a.shy = lambda p: (asked.append(1), len(asked) > 1 and act(), shy(p))[2]; a.peep_once(); check(f"{what} while his private names are read: nothing is said", len(asked) > 1 and not news, (asked, news))
        a, h, g = fresh(a1=[pull(133)]); a.file = t3.HOME / "off.json"; wait(a, g); have(a1=[over()]); kept = lambda: [x["n"] for x in json.loads(a.file.read_text("utf-8"))["eyes"]] if a.file.exists() else []; seen = []; busy[0] = lambda: seen.append(kept()); h.say = lambda text, **k: (seen.append(kept()), news.append(text)); a.peep_once(); check("the PC goes off at any moment before he heard it: it is still on the disk, and afterwards it is not", seen == [[133], [133]] and kept() == [] and len(news) == 1, (seen, kept()))
        a, h, g = fresh(a1=[pull(133)]); wait(a, g); have(a1=[over()]); say, h.say = h.say, lambda *x, **k: 1 / 0; failed = ""
        try: a.peep_once()
        except ZeroDivisionError: failed = "yes"
        h.say = say; n = len(a.eyes); a.peep_once(); check("it could not be said: it comes again", failed and n == 1 and len(news) == 1 and not a.eyes, (failed, n, news))
        a, h, g = fresh(a1=[pull(133)]); wait(a, g, "PR 133 is merged", "the checks are done on PR 133", "someone approves PR 133"); n = len(a.eyes); have(a1=[over()]); a.peep_once(); check("three waits end with the same merge: he hears it once", n >= 2 and len(news) == 1 and not a.eyes, (n, news, a.eyes))
        a, h, g = fresh(a1=[pull(n, f"Part {n}") for n in range(201, 231)]); says(lambda: a.serve(dict(act="pulls", of="all", ask="wait"), g)); have(a1=[pull(n, f"Part {n}", "merged", mergedAt=iso(4)) for n in range(201, 231)]); t = time.perf_counter(); a.peep_once(); took = time.perf_counter() - t; check("thirty at once: none is lost", len(news) == 30 and not a.eyes and took < 2, (len(news), took))
        a, h, g = fresh(a1=[pull(133)]); wait(a, g); a.eyes[0]["at"] -= 8 * 86400; all_ = W.threads[:]; W.threads[:] = []; a.peep_once(); W.threads[:] = all_; check("T3 Code shows nothing just when the week is over: it is not lost", len(a.eyes) == 1 and not news, (a.eyes, news)); a.peep_once(); check("after a week he hears that it stops", len(news) == 1 and news[0].startswith("I stop waiting for pull request 133 (Fix login) now. A week has gone by, and it is green") and not a.eyes, news)
        news.clear(); many = [t3.thread(f"o{i}", f"Old {i}", 50 + i) for i in range(100)]; W.threads += many; [t.update(pullRequests=[pull(300, "Far down")]) for t in W.threads if t["id"].endswith("e5")]; W.threads.append(W.threads.pop(next(i for i, t in enumerate(W.threads) if t.get("pullRequests") and t["pullRequests"][0]["number"] == 300)))
        a.look(); says(lambda: a.serve(quick(a, "Tell me when PR 300 is merged", g), g)); waited = len(a.eyes); [t["pullRequests"][0]["snapshot"].update(state="merged", mergedAt=iso(3)) for t in W.threads if t.get("pullRequests") and t["pullRequests"][0]["number"] == 300]; a.peep_once(); check("one of an old thread is not lost the moment it is merged", waited == 1 and news == ["Pull request 300 (Far down) was merged just now."], (waited, news)); W.threads[:] = [t for t in W.threads if t not in many]
        a.file = t3.HOME / "broken.json"
        for bad in ('{"eyes":[{}]}', '{"eyes":[{"host":"h","repo":"r","n":1,"until":[],"at":1}]}', '{"eyes":[{"host":"h","repo":"r","n":1,"until":{},"at":1}]}', '{"eyes":[{"host":"h","repo":"r","n":1,"until":"merged","at":NaN}]}', '{"eyes":[{"host":"h","repo":"r","n":1,"until":"merged","at":99999999999}]}', '{"eyes":1}', '{"eyes":[{"at":1}]}', '[]', '{"eyes":[{"host":"h","repo":"r","n":1,"until":"never","at":1}, {"host":"github.com","repo":"someone/lamp-shop","n":133,"until":"merged","at":%f}]}' % time.time()): a.file.write_text(bad, "utf-8"); a.left(); check(f"{bad[:40]} on the disk stops nothing", len(a.eyes) == ("lamp-shop" in bad), a.eyes)
        a.eyes = []; a.file.unlink()
        waiting_receipt()
    finally: agents.pc.others = real


def waiting_receipt():
    """Two login threads. Only an unambiguous ask should save a receipt."""
    from unittest.mock import patch
    have(a1=[pull(133, "A name for the title")])
    a, h, g, *_ = made("ask the login thread what is new", yes=True, at="a1")
    a.file = t3.HOME / "open2.json"
    disk, keep, before = [], agents.pc.keep, len(W.calls)
    sent = lambda: [args[2] for args, _ in W.calls[before:] if args[:2] == ["thread", "send"]]

    def record(file, text):
        keep(file, text)
        if file == a.file:                      # gone again once the answer is there
            disk.append(text)

    try:
        with patch.object(agents.pc, "keep", record):
            got = says(lambda: a.serve(dict(act="ask", to=["the login thread"], text="What is new?"), g))
            check("Login page and Old login idea: no guessing by recency",
                  "Which one" in str(got) and not sent() and not a.kept and not disk, (got, sent(), disk))
            h.said = "ask the login page thread what is new"
            got = says(lambda: a.serve(dict(act="ask", to=["the login page thread"], text="What is new?"), g))
        check("what waits on the disk says nothing about pull requests",
              sent() == ["a1"] and any(x["conv"]["id"] == "a1" and x.get("receipt") for y in disk for x in json.loads(y)["open"])
              and not any(x in y for x in ('"linked"', "A name for", '"pulls"') for y in disk), (got, sent(), disk))
    finally:
        a.close()


def watch_queue():
    """Only an in-memory queue. A restart loses everything except what save actually wrote."""
    from unittest.mock import patch

    class Queue:
        data, blocked = None, False
        name = "queue.json"

        def with_name(self, name):
            assert name == self.name + ".cancelled"
            return marker

        def read_text(self, encoding):
            if self.data is None:
                raise FileNotFoundError(self.name)
            return self.data.decode(encoding)

        def put(self, text):
            if self.blocked:
                raise PermissionError("busy")
            self.data = text.encode() if text else None

        def unlink(self, missing_ok):
            self.put(None)

    queue, marker, news, now = Queue(), Queue(), [], time.time()
    pending = dict(host="github.com", repo="someone/lamp-shop", n=133, at=now - 120, state="open",
                   checks="pending", review="", draft=False, behind=False, clash=False, failed=[], free=True)
    green = dict(pending, at=now - 5, checks="passing", review="approved")

    def restart():
        a = object.__new__(agents.Agents)
        a.host = SimpleNamespace(say=news.append, log=lambda *a, **k: None)
        a.file, a.open, a.kept, a.off, a.lock = queue, {}, [], threading.Event(), threading.RLock()
        a.writing = set()
        a.keep_peeping = a.letgo = lambda: None
        a.shy, a.called = lambda p: False, lambda p, *a: "PR 133"
        a.look = lambda **k: [dict(ok=True, rows=[dict(pulls=[snapshot])])]
        a.was = a.left()
        return a

    def ask(until, p=pending):
        return a.wait_for_pull([p], until, time.time(), a.called, a.pull_turn)

    with patch.object(agents.pc, "others", return_value=False), patch.object(agents.pc, "bytes_of", lambda f: f.data), \
            patch.object(agents.pc, "keep", lambda f, text: f.put(text)):
        a = restart()
        for until in ("checks", "review", "green", "approved"):
            ask(until)
        snapshot = dict(pending, at=now - 40)
        a.peep_once()
        a = restart()
        for age in (7200, 60):
            snapshot = dict(green, at=now - age)
            a.peep_once()
            check(f"an older snapshot ({age}s) cannot end a watch after restart", not news and len(a.eyes) == 4, news)
        snapshot = dict(pending, at=now - 20, checks="failing", review="changes-requested")
        a.peep_once()
        check("a failure and a requested change end only the two general waits",
              len(news) == 1 and "failed" in news[0] and {e["until"] for e in a.eyes} == {"green", "approved"}, news)
        a = restart()
        snapshot = green
        a.peep_once()
        check("the successful rerun and approval end the other two together", len(news) == 2 and "approved" in news[-1]
              and "green" in news[-1] and not a.eyes and queue.data is None, news)

        news.clear()
        ask("green", dict(green, at=now - 7200))
        check("a stale green result is not a fresh answer", len(a.eyes) == 1)
        answer = ask("green", green)
        a.peep_once()
        check("an immediate answer also clears the matching notification", "nothing to wait for" in answer
              and not news and not restart().eyes, answer)

        queue.blocked = True
        try:
            answer = ask("checks")
        except agents.pc.Trouble as e:
            answer = str(e)
        check("a failed write does not promise a watch", "could not save" in answer and not a.eyes, answer)
        queue.blocked = False
        ask("checks")
        turn = a.pull_turn
        queue.blocked = True
        answer = a.serve(dict(act="drop"))
        check("a blocked cancellation warns about restart and stops in memory",
              "restart" in answer and not a.eyes and queue.data is not None, answer)
        queue.blocked = False
        a.peep_once()
        try:
            a.wait_for_pull([pending], "checks", now, a.called, turn)
        except agents.pc.Trouble:
            pass
        check("retry persists the cancellation and an old lookup cannot undo it", not a.eyes and not restart().eyes and not news)

        ask("checks")
        a.host.say = lambda text: (news.append(text), setattr(queue, "blocked", True))
        a.peep_once()
        check("the last write can fail after the notification", len(news) == 1 and queue.data is not None)
        queue.blocked = False
        a.peep_once()
        check("retry only the write, never the notification", len(news) == 1 and not restart().eyes)

        other = dict(open=[dict(conv=dict(app="claude", id="a"), receipt=dict(text="message"), since=now)],
                     kept=[dict(app="codex", name="other", id="b", text="later", answer=True, at=now)])
        queue.put(json.dumps(other))
        a = restart()
        ask("checks")
        original = a.look
        def cancel(**kw):
            answer = original(**kw)
            # The poll began before this newer wait. Its reply must not consume it.
            ask("checks", dict(pending, at=now - 2))
            return answer
        a.look = cancel
        a.peep_once()
        check("a poll cannot finish a newer wait", len(news) == 1 and len(a.eyes) == 1)
        a.look, snapshot = original, dict(green, at=now - 1)
        a.peep_once()
        check("ordinary messages and answers survive the PR watch unchanged", len(news) == 2 and json.loads(queue.data) == other)

        # Use the real constructor, with a scheduler that only records its work.
        started, warm, reads, hidden = [], [], [], False
        class Worker:
            def __init__(self, target, daemon):
                self.target = target
            def start(self):
                started.append(self.target)
            def is_alive(self):
                return self.target in started

        def listing(only, **kw):
            reads.append(only)
            return [dict(app="t3", ok=True, rows=[dict(app="t3", title="Login", id="a",
                         pulls=[dict(green, title="Login", **{"in": []})])])]

        def local(enabled=True):
            hub = SimpleNamespace(apps=["claude", "t3"] if enabled else ["claude"], list=listing, close=lambda: None)
            return agents.Agents(SimpleNamespace(say=news.append), hub=hub, file=queue)

        timer = SimpleNamespace(Thread=Worker, RLock=threading.RLock, Lock=threading.Lock, Event=threading.Event)
        pool = SimpleNamespace(submit=warm.append, shutdown=lambda **kw: None)
        eye = dict(host=pending["host"], repo=pending["repo"], n=133, until="checks", at=now, seen=pending["at"])
        with patch.object(agents.parts, "stays", return_value=True), patch.object(agents, "threading", timer), \
                patch.object(agents, "ThreadPoolExecutor", return_value=pool), \
                patch.object(agents.Agents, "session_rules", staticmethod(lambda: ())), \
                patch.object(agents.Agents, "private", staticmethod(lambda app, title="": "private" if hidden else "")):
            news.clear()
            local().close()                     # ordinary messages only
            queue.put(json.dumps(dict(eyes=[dict(eye, repo=""), dict(eye, n=False)])))
            local().close()
            queue.put(json.dumps(dict(other, eyes=[eye])))
            local(False).close()
            hidden = True
            local().close()
            check("local startup stays idle without an allowed saved PR watch", not started and not warm and not reads)
            hidden = False
            a = local()
            check("local startup schedules only the requested PR watch", started == [a.peep] and not warm and not reads)
            a.keep_peeping()
            hidden = True
            a.peep_once()
            check("no second worker and no read after T3 becomes private", started == [a.peep] and not reads and not news)
            a.close()
            a.peep_once()
            check("shutdown leaves the watch on disk without another read", not reads and json.loads(queue.data)["eyes"] == [eye])
            hidden = False
            a = local()
            a.peep_once()
            check("a restored watch asks only T3 and leaves ordinary waits asleep",
                  reads == [["t3"]] and not warm and len(news) == 1 and json.loads(queue.data) == other, news)
            a.close()
            queue.put(json.dumps(dict(eyes=[eye])))
            a = local()
            a.serve(dict(act="drop"))
            a.peep_once()
            check("Stop before the first poll leaves nothing to restart", queue.data is None and reads == [["t3"]] and len(news) == 1)
            a.close()


if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 0), t3.Server); PORT = server.server_address[1]; threading.Thread(target=server.serve_forever, daemon=True).start(); t3.home(PORT)
    sentences(); words(); addresses(); asks(); goes(); waits(); watch_queue()
    print("pulls: " + (f"{len(BAD)} bad: {BAD}" if BAD else "all good") + f", after {time.time() - START:.0f} s"); sys.stdout.flush(); os._exit(bool(BAD))
