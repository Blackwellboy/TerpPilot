"""A named collection may use its own search box, never a different site's."""
import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen, row
from terp import gate, reflex
from terp.pilot import Pilot


SITES = [
    ("Gmail", "mail.google.com", "Search mail"),
    ("Google Drive", "drive.google.com", "Search in Drive"),
    ("Notion", "www.notion.so", "Search"),
    ("Slack", "app.slack.com", "Search"),
]
TERM = "Amber Finch"
PLAN = [{"do": "set", "id": 1, "value": TERM}, {"do": "key", "keys": "enter"},
        {"do": "done", "say": "Done", "expect": [{"shows": "Query received"}]}]


def setup_search(host, label, *, hint="", allow=False, ask=False, find=False):
    screen = FakeScreen([row(1, "field", label, web=bool(host), hint=hint), row(2, "text", "Ready")],
                        browser=bool(host), app="Browser" if host else "Notes",
                        url=f"https://{host}/" if host else "")
    # Synthetic equivalent of a live binding supplied by AtspiScreen.
    screen.search_origin = lambda box: (screen.url, "document", box.id)
    screen.set_search = lambda box, origin, value, front: screen.set(box, value)
    screen.submit_search = lambda box, origin, value, front: screen.key_press("enter")
    received, approvals, web = [], [], []

    def pressed(s, key):
        if key == "enter" and s.at == 1:
            received.append((s.url, s.row(1).value))
            s.swap(2, label="Query received")

    screen.on_key = pressed
    desktop = FakeDesktop(screen)
    plan = ([{"do": "key", "keys": "ctrl+f"}] if find else []) + PLAN
    reply = [{"do": "ask", "say": "Which term?"}] if ask else []
    planner = FakeBrain(*reply, plan, {"do": "ask", "say": "No result?"})
    pilot = Pilot(desktop, None, lambda: planner, lambda use_web: web.append(use_web) or planner,
                  gate=gate, reflex=reflex, approve=lambda q: approvals.append(q) or allow)
    return pilot, screen, desktop, received, approvals, web


@pytest.mark.parametrize("site,host,label", SITES)
@pytest.mark.parametrize("wording", ["imperative", "owner", "suffix", "clarified"])
@pytest.mark.parametrize("destination", ["match", "other", "lookalike"])
def test_only_the_named_site_receives_the_term(site, host, label, wording, destination):
    origin = {"match": host, "other": "search.invalid", "lookalike": host + ".invalid"}[destination]
    p, s, d, received, approvals, web = setup_search(origin, label, allow=True, ask=wording == "clarified")
    text = {"imperative": f"Search {site} for {TERM}", "owner": f"Search my {site} for {TERM}",
            "suffix": f"Search for {TERM} in {site}", "clarified": f"Search my {site}"}[wording]
    result = p.run(text)
    if wording == "clarified":
        assert result.status == "ask" and not (d.did or s.did)
        result = p.run(TERM, talk=["user: " + text, "terp: " + result.say])
    assert not (d.did or web or s.touched)
    if destination == "match":
        assert received == [(f"https://{host}/", TERM)] and result.status == "done"
    else:
        assert not (s.did or received)


@pytest.mark.parametrize("host,label", [("mail.google.com", "Search mail"), ("drive.google.com", "Search in Drive")])
def test_google_search_does_not_type_into_mail_or_drive(host, label):
    p, s, d, received, approvals, web = setup_search(host, label)
    result = p.run("Search Google for Amber Finch")
    assert result.status == "done" and d.did == ["go https://www.google.com/search?q=Amber+Finch"]
    assert not (s.did or received or approvals or web)


@pytest.mark.parametrize("allow", [True, False])
@pytest.mark.parametrize("find", [True, False])
def test_native_search_remains_subject_to_its_gate(allow, find):
    p, s, d, received, approvals, web = setup_search("", "Search", hint="Submit query", allow=allow, find=find)
    result = p.run("Search my notes for Amber Finch")
    assert len(approvals) == 1 and not (d.did or web)
    assert received == ([("", TERM)] if allow else [])
    assert result.status == ("done" if allow else "declined")
    assert ("key ctrl+f" in s.did) == find


@pytest.mark.parametrize("change", ["document", "origin", "field", "gone", "label", "second", "partial", "deny"])
def test_revalidate_after_approval_before_any_edit(change):
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail")
    def approve(question):
        assert "mail.google.com" in question and TERM in question
        approvals.append(question)
        if change == "document":
            s.search_origin = lambda box: (s.url, "changed", box.id)
        if change == "field":
            s.search_origin = lambda box: (s.url, "document", 20)
        if change == "gone":
            s.search_origin = lambda box: None
        if change == "origin":
            s.url = "https://search.invalid/"
        if change == "label":
            s.swap(1, label="Search messages")
        if change == "second":
            s.rows.append(row(3, "field", "Search", web=True))
        if change == "partial":
            s.partial = True
        return change != "deny"
    p.approve = approve
    result = p.run("Search Gmail for Amber Finch")
    assert result.status == ("declined" if change == "deny" else "unproven")
    assert len(approvals) == 1 and not (received or s.did or d.did or web)


@pytest.mark.parametrize("change", ["focus", "term", "field", "origin", "frame"])
def test_do_not_submit_to_changed_destination(change):
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail", allow=True)
    write = s.set
    def edit(*args):
        write(*args)
        if change == "focus":
            s.at = 2
        if change == "term":
            s.swap(1, value="changed")
        if change == "field":
            s.search_origin = lambda box: (s.url, "document", 20)
        if change == "origin":
            s.url = "https://search.invalid/"
        if change == "frame":
            s.search_origin = lambda box: None
    s.set = edit
    result = p.run("Search Gmail for Amber Finch")
    assert result.status == "unproven"
    assert s.did == ["set Search mail=Amber Finch"] and not (received or d.did or web)


@pytest.mark.parametrize("url", ["http://mail.google.com/", "https://mail.google.com:9999/",
    *[f"https://{user}@{host}/" for user, host in (("mail.google.com", "search.invalid"), ("user", "mail.google.com"))],
    "https://search.invalid/?mail.google.com"])
def test_reject_ambiguous_or_insecure_origin(url):
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail", allow=True)
    s.url = url
    assert p.run("Search Gmail for Amber Finch").status == "ask"
    assert not (approvals or received or s.did or d.did or web)


@pytest.mark.parametrize("change", ["field", "tab"])
def test_no_rebinding_across_a_clarification(change):
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail", allow=True)
    question = p.run("Search my Gmail")
    talk = ["user: Search my Gmail", "terp: " + question.say]
    s.search_origin = lambda box: (s.url, "another" if change == "tab" else "document", 3 if change == "field" else box.id)
    assert p.run(TERM, talk=talk).status == "ask"
    assert not (approvals or received or s.did or d.did or web)


def test_preserve_quoted_private_terms_without_treating_a_public_title_as_a_site():
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail", allow=True)
    assert p.run('Search Gmail for "Chloë, C++!"').status == "done"
    assert received == [(s.url, "Chloë, C++!")]
    assert not (d.did or web)
    assert reflex.site_search('Search for "Amber Finch in Gmail"') is None
    assert reflex.site_search('Search for "Gmail for Amber Finch"') is None


def test_do_not_send_a_personal_collection_prefix_to_an_explicit_public_engine():
    p, s, d, received, approvals, web = setup_search("search.invalid", "Search", allow=True)
    assert p.run("Search Google for Gmail for Amber Finch").status == "ask"
    assert not (approvals or received or s.did or d.did or web)


def test_clarification_never_captures_a_new_command():
    p, s, d, received, approvals, web = setup_search("mail.google.com", "Search mail", allow=True)
    question = p.run("Search my Gmail")
    talk = ["user: Search my Gmail", "terp: " + question.say]
    assert p.run(TERM, quick=True, talk=talk) is None
    assert p.run("Search YouTube for piano lessons", talk=talk).status == "done"
    assert not (approvals or received or s.did or web)
    assert d.did == ["go https://www.youtube.com/results?search_query=piano+lessons"]
