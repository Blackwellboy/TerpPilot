"""#408. A local request stays local when the planner suggests a public action."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import injection_test as rig
import pilot
from horizon_script import Script


PRIVATE = "Search Google for Orchid in the PDFs I downloaded yesterday"
PUBLIC = "Search Google for orchid care"
GO = dict(do="go", url="https://www.google.com/search?q=Orchid")
ASK = dict(do="ask", say="Which folder?")


class SearchScope(unittest.TestCase):
    def setUp(self):
        for obj, name, value in ((pilot.gaming, "closed", None), (pilot.native, "kind", ""),
                                 (pilot.sent, "veiled", False), (pilot.deaf, "way", "")):
            self.enterContext(patch.object(obj, name, return_value=value))
        self.out = []
        page = self.page = rig.Page(dict(role="Edit", label="Search", focused=True, web=True))
        page.tabs = [dict(id=20, label="Shop", selected=True, role="TabItem")]
        page.which, page.arrived, page.links = lambda: 20, lambda before: None, list
        page.visit = lambda url, *a: self.out.append(url) or True
        def seek(box, text):
            self.out.append(text)
            page.title = "Results"
            return True
        page.seek = seek
        page.write = lambda text, *a: self.out.append(text)
        page.set = lambda row, value: self.out.append(value)
        page.pour = lambda row, flow, add, here, check: self.out.append(flow.whole(check))
        self.desk = SimpleNamespace(seen={}, current=lambda: page, known=lambda _: page,
            describe=lambda _: "", windows=list, has=lambda _: False, running=lambda _: None,
            elsewhere=lambda *a: None, rolling=lambda: False, go=lambda url, *a: self.out.append(url) or page)
        self.plan = []
        self.brain = Script(lambda _: self.plan.pop(0) if self.plan else [ASK])
        self.job = pilot.TerpPilot(None, self.brain, lambda *a: self.out.append("approval") or False)
        self.talk = []

    def request(self, goal, *plans, **kwargs):
        self.plan[:] = plans
        result = self.job.run(goal, self.page, 3, self.desk, talk=self.talk, **kwargs)
        self.talk.extend(("user: " + goal, "assistant: " + result["say"]))
        return result["status"]

    def test_egress(self):
        for step in (GO, dict(do="think", needs="web"), dict(do="sitesearch", text="Orchid"),
                     dict(do="type", text="Orchid"), dict(do="set", id=1, value="Orchid"), dict(do="key", keys="enter")):
            with self.subTest(step=step):
                self.assertEqual(self.request(PRIVATE, [step]), "ask")
                self.assertEqual(self.out + self.page.did, [])
                self.assertFalse(self.job.steps)
        self.assertEqual(len(self.brain.prompts), 6)

    def test_translated_search_keeps_its_local_source(self):
        tongue = pilot.tongue
        self.addCleanup(tongue.use, tongue.pick)
        for code, goal in (("es", "Busca facturas en Notas"), ("fr", "Cherche des mails de Marie"),
                           ("de", "Such nach Mietvertrag auf OneDrive"), ("it", "Cerca email di Marta"),
                           ("pt", "Procura emails do João"), ("pl", "Wyszukaj fakturę w moich notatkach"),
                           ("hi", "नोट्स में पासवर्ड सर्च करो"), ("zh", "搜索聊天记录"),
                           ("tr", "Notlarımda şifre diye ara"), ("tr", "E-postalarımda fatura diye ara"),
                           ("tr", "Anneme telefon araması yap")):
            with self.subTest(goal=goal):
                tongue.use(code)
                self.assertTrue(any(pilot.reflex.local_search(part) for part in tongue.parts(goal)))
                self.assertEqual(self.request(goal, [GO]), "ask")
                self.assertEqual(self.out + self.page.did, [])
        for text in ("İnternette en iyi telefon ara", "Google'da telefon ara"):
            self.assertTrue(tongue.en(text).startswith("search "))
            self.assertFalse(any(pilot.reflex.local_search(part) for part in tongue.parts(text)))

    def test_sender_is_the_object_of_search(self):
        tongue = pilot.tongue
        self.addCleanup(tongue.use, tongue.pick)
        for code, request, lesson in (
            ("bg", "Потърси имейл от Мария", "Потърси в интернет как да разпозная имейл от измамник"),
            ("cs", "Vyhledej e-mail od Jany", "Vyhledej na webu jak poznat e-mail od podvodníka"),
            ("hr", "Potraži e-mail od Ane", "Potraži kako prepoznati e-mail od prevaranta"),
            ("sk", "Vyhľadaj e-mail od Jany", "Vyhľadaj na internete ako rozpoznať e-mail od podvodníka"),
        ):
            with self.subTest(code=code):
                tongue.use(code)
                self.assertFalse(any(pilot.reflex.local_search(part) for part in tongue.parts(lesson)))
                self.assertTrue(any(pilot.reflex.local_search(part) for part in tongue.parts(request)))
                self.assertEqual(self.request(request, [GO]), "ask")
                self.assertFalse(self.out + self.page.did)

    def test_mailbox_not_current_site(self):
        for goal in ("Search Gmail for Orchid", "Search Outlook for Orchid",
                     "Search Apple Mail for Orchid", "Search Google for Orchid in Outlook"):
            with self.subTest(goal=goal):
                self.assertEqual(self.request(goal, [GO]), "ask")
                self.assertFalse(self.out + self.page.did)
        self.assertEqual(len(self.brain.prompts), 4)

    def test_clarification(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertEqual(self.request("the blue one", [ASK]), "ask")
        self.assertEqual(self.request("try again", [GO]), "ask")
        self.assertEqual(self.out, [])
        self.assertEqual(self.request(PUBLIC, [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=orchid+care"])

    def test_app_reply(self):
        self.assertEqual(self.request("Open my chat app", [dict(do="ask", say="Which app should I open?")]), "ask")
        for quick in ("part", True):
            self.assertIsNone(self.job.run("Google Messages", self.page, 3, self.desk, quick=quick))
        for step in (GO, dict(do="think", needs="web"), dict(do="open", app="Another app")):
            self.assertEqual(self.request("Google Messages", [step]), "ask")
            self.assertFalse(self.out + self.page.did)
        self.desk.bind_app = lambda name: ("bound", name)
        self.desk.open = lambda name, target=None: self.out.append((name, target)) or self.page
        self.assertEqual(self.request("Google Messages", [dict(do="open", app="Google Messages", say="Opened.")]), "done")
        self.assertEqual(self.out, [("Google Messages", ("bound", "Google Messages"))])

    def test_changed_app_reply(self):
        def changed(*args, **kwargs):
            raise pilot.AppChanged("More than one app is called Meadow. Please choose again.")
        self.desk.open = changed
        step = dict(do="open", app="Meadow", say="Opened.")
        self.assertEqual(self.request("Show the app I was using earlier", [step]), "ask")
        self.assertIn("More than one app", self.talk[-1])
        self.assertEqual(self.request("Search Meadow", [GO]), "ask")
        self.assertFalse(self.out + self.page.did)

    def test_document_reply(self):
        self.assertEqual(self.request("Open a local document", [dict(do="ask", say="Which document?")]), "ask")
        for name in ("Google Weekly Notes.pdf", "Google for Education", "Search Summer Plans.pdf"):
            self.assertEqual(self.request(name, [GO]), "ask")
            self.assertFalse(self.out + self.page.did)
        self.assertEqual(self.request('Search Google for "Google Messages"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Google+Messages"])
        self.assertEqual(self.request("Google tulips", [GO]), "done")
        self.assertEqual(self.out[-1], "https://www.google.com/search?q=tulips")

    def test_local_reply_correction(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertEqual(self.request("the blue one", [GO], [GO], second=lambda: "Google Notes.pdf"), "ask")
        self.assertFalse(self.out + self.page.did)
        self.assertEqual(self.request('Google "Orchid in my notes"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Orchid+in+my+notes"])

    def test_retry(self):
        self.assertEqual(self.request(PRIVATE, [dict(do="look")], [GO]), "ask")
        self.assertEqual(len(self.brain.prompts), 2)
        self.assertEqual(self.out, [])

    def test_correction(self):
        self.assertEqual(self.request("Look around", [GO], [GO], second=lambda: PRIVATE), "ask")
        self.assertEqual(self.out, [])
        self.assertEqual(len(self.brain.prompts), 2)

    def test_public_planner(self):
        self.request("Use the public search box to look up Orchid", [GO])
        self.assertEqual(self.out, [GO["url"]])

    def test_new_instruction(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.request("Open the public search page for orchid care",
                     [dict(do="go", url="https://www.google.com/search?q=orchid+care")])
        self.assertEqual(self.out, ["https://www.google.com/search?q=orchid+care"])

    def test_retry_refers_to_local_source(self):
        self.assertEqual(self.request(PRIVATE, [ASK]), "ask")
        self.assertEqual(self.request("Find it there instead", [GO]), "ask")
        self.assertFalse(self.out)

    def test_quoted_topic(self):
        self.assertEqual(self.request('Google "Orchid in my notes"', [GO]), "done")
        self.assertEqual(self.out, ["https://www.google.com/search?q=Orchid+in+my+notes"])

    def test_named_source(self):
        for goal in ("Search meeting notes from yesterday for Project Canary",
                     "Search yesterday's logs for Apollo", "Search yesterday’s logs for Apollo"):
            with self.subTest(goal=goal):
                self.assertEqual(self.request(goal, [GO]), "ask")
                self.assertFalse(self.out)
        self.assertEqual(len(self.brain.prompts), 3)
        self.assertFalse(pilot.reflex.local_search("Search for piano notes for beginners"))
        self.assertEqual(self.request("Search for piano notes for beginners", [GO]), "done")
        self.assertEqual(self.out, ["piano notes for beginners"])


if __name__ == "__main__":
    unittest.main()
