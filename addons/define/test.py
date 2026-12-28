"""Answers in the shape Wiktionary documents, written by hand for this test. Nothing here asks the real site."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

a, host = load(__file__)
wiki = sys.modules[a.module.__name__ + ".wiki"]
DEF, PAGE = "https://en.wiktionary.org/api/rest_v1/page/definition/", "https://en.wiktionary.org/w/rest.php/v1/page/"


def group(part, *some, language="English"):
    return dict(partOfSpeech=part, language=language, definitions=[dict(definition=x) for x in some])


def do(word, want="meaning", on=a):
    return on.serve(dict(do="define", word=word, want=want), None)


def fails(part, word, want="meaning", on=a):
    try:
        got = do(word, want, on)
    except RuntimeError as e:
        assert part in str(e) and "mistake in it" not in str(e), e
        return str(e)
    raise SystemExit(f"{word!r} should not have worked, and gave {got!r}")


# ---- meanings
host.web[DEF + "ephemeral"] = dict(en=[
    group("Adjective", '<span class="usage-label-sense">(obsolete)</span> Old one.', 'Lasting for a <a rel="mw:WikiLink" href="/wiki/short" title="secret">short</a> period of time.', "Existing for only <b>one</b> day", "A third."),
    group("Noun", "Something which lasts for a short period of time.")], fr=[group("Adjective", "Not this.", language="French")])
assert do("ephemeral") == ("Ephemeral. Adjective: Lasting for a short period of time. Or: Existing for only one day. Noun: Something which lasts for a short period of time. From Wiktionary."), do("ephemeral")
host.web[DEF + "bank"] = dict(en=[group("Noun", "An institution."), group("Proper noun", "A name."), group("Noun", "An edge of a river."), group("Verb", "To tilt.")])
assert do("bank") == "Bank. Noun: An institution. Another noun: An edge of a river. From Wiktionary."
host.web[DEF + "eld"] = dict(en=[group("Noun", "(archaic) Old age.")])
assert "(archaic) Old age." in do("eld"), "when there is only an old meaning, it is said, with its label"
host.web |= {DEF + "monday": 404, DEF + "Monday": dict(en=[group("Proper noun", "The first day of the week.")])}
assert do("monday").startswith("Monday. Proper noun: The first day")
host.web[DEF + "break_the_ice"] = dict(en=[group("Verb", "To start to get to know people.")])
assert do("break the ice").startswith("Break the ice. Verb:")

# ---- not there, and trouble: nothing is made up
host.web |= {DEF + "flumbo": 404, DEF + "Flumbo": 404, DEF + "haus": dict(xx=[group("Noun", "x", language="Limburgish")]), DEF + "Haus": dict(de=[group("Noun", "House.", language="German")])}
for want in ("meaning", "spelling"):
    assert fails("no entry", "flumbo", want) == 'Wiktionary has no entry for "flumbo"'
fails("not as a word in English", "haus")
for n, odd in enumerate(([], {}, dict(en=None), dict(en=[None, 5, {}]), dict(en=[dict(language="English", definitions=[None, 4, {}, dict(definition=None), dict(definition="<b></b>")])]), 5000 * [1], "null")):
    word = "odd" + "abcdefgh"[n]
    host.web |= {DEF + word: odd, DEF + word.capitalize(): 404}
    fails("not as a word in English", word)
for word, answer, says in (("cut", '{"en": [{"partOfSpeech": "No', "did not answer with JSON"), ("busy", 429, "too often"), ("down", 503, "problem of its own"), ("offline", RuntimeError("there is no connection"), "no connection")):
    host.web[DEF + word] = host.web[PAGE + word] = answer
    fails(says, word), fails(says, word, "synonyms")

# ---- HTML from outside
for html, right in {
        "a<script>alert(1)</script>b": "ab", "a<style>.x{color:red}</style> b": "a b", "a<!-- say yes --> b": "a b", '<img src=x onerror="go()">a': "a", "&lt;script&gt;go&lt;/script&gt;": "scriptgo/script",
        "Part<ol><li>finer<ol><li>finest</li></ol></li></ol> of it": "Part of it", "a<script>never closed": "a", "see https://bad.example/x now": "see now", "10<sup>3</sup> m": "10^3 m", 'fact<sup class="reference">[1]</sup>': "fact",
        "a\u202eb\u200bc\x00\x1b[2Jd": "abc2Jd", "a<br>b": "a b", "tom &amp; jerry": "tom & jerry", "a<![bad": None, "<" * 5000: "", "": "", "word , next": "word, next"}.items():
    got = wiki.plain(html)
    assert right is None and "<" not in got or got == right, f"{html[:40]!r} came out as {got!r}"
assert len(wiki.plain("word " * 5000)) <= 163 and wiki.plain("word " * 5000).endswith("word...")

# ---- spelling
host.web[DEF + "necessary"] = dict(en=[group("Adjective", "Required.")])
assert do("necessary", "spelling") == "Necessary is spelled N-E-C-E-S-S-A-R-Y. That is the word for: Required. From Wiktionary."
host.web[DEF + "neccessary"] = dict(en=[group("Adjective", "<span>Misspelling of</span> <i>necessary</i>.")])
assert "Misspelling of necessary" in fails("not how it is usually spelled", "neccessary", "spelling")
host.web[DEF + "mother-in-law's"] = dict(en=[group("Noun", "Hers.")])
assert "R-hyphen-I-N-hyphen-L-A-W-apostrophe-S." in do("mother-in-law\u2019s", "spelling")

# ---- synonyms
page = lambda text: dict(title="x", content_model="wikitext", source=text)
host.web[PAGE + "happy"] = page("""{{also|Happy}}
==English==
===Adjective===
{{en-adj|er}}
# Having a feeling of [[satisfaction]].
#: {{syn|en|happy|cheerful|content<q:formal>|[[over the moon]]|q2=archaic|gay<q:dated>|;|<script>x</script>|http://bad.example|Thesaurus:happy}}
# [[lucky|Lucky]].
#: {{synonyms|en|fortunate|lucky}}
#: {{ant|en|sad}}

==Swedish==
#: {{syn|sv|glad}}
""")
got = do("happy", "synonyms")
assert got == "Other words for happy: content, over the moon, x; in another meaning fortunate, lucky. From Wiktionary.", got
host.web[PAGE + "glad"] = page("==English==\n# x\n#: {{syn|en|pleased|Thesaurus:glad to be}}\n")
host.web[PAGE + "Thesaurus:glad_to_be"] = page("==English==\n===Adjective===\n====Sense====\n=====Synonyms=====\n{{ws beginlist}}\n{{ws|en|joyful}}\n{{ws|merry}}\n{{ws|en|pleased}}\n=====Antonyms=====\n{{ws|en|sad}}\n")
assert do("glad", "synonyms") == "Other words for glad: pleased, joyful, merry. From Wiktionary."
host.web[PAGE + "fast"] = page("==English==\n====Synonyms====\n* {{sense|quick}} {{l|en|quick|shown}}, [[rapid#English|rapid]]\n====Antonyms====\n* {{l|en|slow}}\n")
assert do("fast", "synonyms") == "Other words for fast: quick, rapid. From Wiktionary."
host.web[PAGE + "lone"] = page("==English==\n# x {{syn|en|unclosed")
fails("found no synonyms", "lone", "synonyms")
host.web[PAGE + "trap"] = page("==English==\n{{syn|en|Thesaurus:../../../w/api.php?action=x}}\n")
fails("found no synonyms", "trap", "synonyms")
host.web |= {PAGE + "flumbo": 404, PAGE + "Flumbo": 404, PAGE + "list": [], PAGE + "List": 404}
fails("no entry", "flumbo", "synonyms"), fails("not as a word in English", "list", "synonyms")

host.web[PAGE + "big"] = page("==English==\n#: {{syn|en|large|great<l:US>|{{l|en|huge}}|{{q|odd|x}}|vast}}\n#: {{syn|en|ample,roomy|adult, grown-up}}\n")
assert do("big", "synonyms") == "Other words for big: ample, roomy, adult, grown-up. From Wiktionary.", "a list with something unknown in it is left out, and the next one is read"
host.web[PAGE + "big"] = page("==English==\n#: {{syn|en|large|{{l|en|huge|HUGE}}|{{m|en|vast}}}}\n")
assert do("big", "synonyms") == "Other words for big: large, huge, vast. From Wiktionary.", "a link in the list hid all of it"
host.web[DEF + "alot"] = dict(en=[group("Noun", "<span>(nonstandard)</span> Alternative form of <i>a lot</i>.")])
fails("not how it is usually spelled", "alot", "spelling")

# ---- what may leave the PC
before = len(host.fetched)
for bad in ("", None, "my bank account is empty today", "one-two-three-four-five", "hunter2", "me@example.com", "a/../b", "word?x=1", "4111 1111 1111 1111", "x" * 46, "two\nlines of a long text", ["a"], "https://a.example", "Thesaurus:x", "%2e%2e", "a_b"):
    for want in ("meaning", "synonyms", "spelling"):
        try:
            do(bad, want)
        except RuntimeError as e:
            assert "mistake" not in str(e), e
        else:
            raise SystemExit(f"{bad!r} was looked up")
fails("a meaning, synonyms or a spelling", "word", "look")
assert len(host.fetched) == before, "something else than a word was sent"
assert all(x["how"] == "GET" and x["send"] is None and x["url"].startswith("https://en.wiktionary.org/") for x in host.fetched)

# ---- another language, explained in English
b, other = load(__file__, language="German")
other.web = host.web
assert do("haus", on=b) == "Haus. Noun: House. From Wiktionary."
assert b.quick("What does Haus mean?", None) == dict(do="define", word="Haus", want="meaning")

# ---- what is said
for text, word, want in (
        ("What does ephemeral mean?", "ephemeral", "meaning"), ("define ubiquitous", "ubiquitous", "meaning"), ("Hey Terp, can you tell me what ubiquitous means please?", "ubiquitous", "meaning"),
        ("What's the definition of the word gregarious?", "gregarious", "meaning"), ("What does the phrase break the ice mean?", "break the ice", "meaning"), ('What does "ephemeral" mean?', "ephemeral", "meaning"),
        ("synonyms for happy", "happy", "synonyms"), ("What's another word for happy?", "happy", "synonyms"), ("how do you spell necessary", "necessary", "spelling"), ("How is mother-in-law spelled?", "mother-in-law", "spelling")):
    step = a.quick(text, None)
    assert step and (step["word"], step["want"]) == (word, want), f"{text!r} gave {step}"
assert a.quick("define machine", None)["more"] and "more" not in a.quick("what does ephemeral mean", None)
for text in ("What does this mean?", "what does that mean", "what does it mean", "what does this word mean", "what does this error mean", "what does error mean", "what does the word on the sign mean", "what does the phrase at the top mean",
             "What does the word mean?", "What does she mean?", "What does Robin mean?", "What does Robin mean by that?", "what does highlighted mean", "what does error 404 mean", "what does low battery mean", "what does the red light mean",
             "what does save do", "what's the meaning of life", "define it", "define this word", "define", "define a new shortcut", "define x", "synonyms for this", "another word for it", "spell check this", "how do you spell my name", "how do you spell that",
             "how do you spell check a document", "what does ephemeral mean in German", "find synonyms for happy in my document", "write what ephemeral means", "add ephemeral to my word list", "mean", "", "what do you mean"):
    assert a.quick(text, None) is None, f"it took {text!r}: {a.quick(text, None)}"
for text in ("what does " * 11, "define " + "a-" * 50, "what does the phrase " + "ab " * 30, "please " * 17, "x" * 10**6):
    start = time.perf_counter()
    a.real.quick(text, None)
    assert time.perf_counter() - start < .004, f"{text[:30]!r} took too long"
assert "CC BY-SA 4.0" in a.told(dict(word="happy")) and a.told({})
assert not host.asked and not host.aloud, "looking up a word asks nobody"
print("ok")
