"""What the caption tests let the computer say. Only English voices come with this Windows, so Spanish and Italian are given to an English voice sound by sound:
every word is right, the accent is heavy. Real speakers are easier to understand than this."""
import re

ENGLISH = """Good evening and welcome back to the show. Tonight we are looking at how small towns are changing the way they use water.
In the north of the country, three villages have built a shared reservoir, and the results surprised almost everybody. The farmers say they use forty percent less than last year.
We asked the engineer who planned it why nobody had tried this before. She laughed and said the answer was simple. It was cheaper to waste it.
Now the price has doubled, and suddenly everyone is interested. Next week a group from Canada is coming to see how it works.
If you live near a river, you may want to check the map on our website, because the new rules start in March. That is all for today. Thank you for listening, and good night."""

# what is said, and what it means
SPANISH = """El gobierno anunció esta mañana un nuevo plan para mejorar los trenes. Los billetes van a costar menos durante el verano, y habrá más viajes por la noche.
La ministra explicó que el dinero viene de un impuesto a los aviones privados. Muchas familias dicen que la idea es buena, pero quieren ver resultados pronto.
En la ciudad de Valencia, una estación nueva abre el próximo lunes. El alcalde espera cinco mil personas cada día. Mañana hablamos con dos profesores de la universidad sobre el futuro del transporte."""
SPANISH_MEANS = """The government announced this morning a new plan to improve the trains. The tickets are going to cost less during the summer, and there will be more trips at night.
The minister explained that the money comes from a tax on private planes. Many families say that the idea is good, but they want to see results soon.
In the city of Valencia, a new station opens next Monday. The mayor expects five thousand people every day. Tomorrow we talk with two professors from the university about the future of transport."""
ITALIAN = """Questa sera parliamo di una piccola scuola in montagna. Ogni mattina venti bambini camminano per due chilometri nella neve. La maestra vive nel paese da trenta anni e conosce tutte le famiglie.
Il comune voleva chiudere la scuola, ma i genitori hanno detto no. Hanno raccolto i soldi per comprare un autobus. Adesso il viaggio dura solo dieci minuti.
Domani il presidente visita il paese. I bambini preparano una canzone e una torta al cioccolato."""
ITALIAN_MEANS = """This evening we talk about a small school in the mountains. Every morning twenty children walk for two kilometers in the snow. The teacher has lived in the village for thirty years and knows all the families.
The municipality wanted to close the school, but the parents said no. They collected the money to buy a bus. Now the trip takes only ten minutes.
Tomorrow the president visits the village. The children prepare a song and a chocolate cake."""

SOUND = dict(a="ɑ", e="ɛ", i="i", o="o", u="u")
BARE = str.maketrans("áéíóúüàèìòù", "aeiouuaeiou")
STRONG = "aeoáéíóúàèìòù"


def spanish(word):
    s = re.sub(r"(?<!c)h", "", word).replace("ch", "ʧ").replace("ll", "y").replace("qu", "k").replace("j", "h").replace("ñ", "ny")
    s = re.sub(r"c(?=[eiéí])", "s", re.sub(r"gu(?=[eiéí])", "ɡ", re.sub(r"g(?=[eiéí])", "h", s)))
    return s.replace("ɡ", "g").replace("c", "k").replace("z", "s").replace("v", "b").replace("rr", "r").replace("x", "ks")


def italian(word):
    s = re.sub(r"sc(?=[eiéí])", "ʃ", word).replace("gli", "lyi").replace("gn", "ny").replace("qu", "kw")
    s = re.sub(r"c+h", "k", s).replace("gh", "ɡ")
    s = re.sub(r"c+i(?=[aouàòù])", "ʧ", s)
    s = re.sub(r"c+(?=[eièì])", "ʧ", s)
    s = re.sub(r"g+i(?=[aouàòù])", "ʤ", s)
    s = re.sub(r"g+(?=[eièì])", "ʤ", s)
    return re.sub(r"(.)\1", r"\1", s.replace("c", "k").replace("h", "")).replace("z", "ʦ").replace("ɡ", "g")


def ipa(word, how):
    """The sounds of a word as an English voice can make them, with the stress where it belongs."""
    raw = word.lower()
    s = "i" if raw == "y" else re.sub(r"y$", "i", how(raw))
    vowel = lambda k: 0 <= k < len(s) and s[k] in STRONG + "iuü"
    heads = [k for k, t in enumerate(s) if t in STRONG or t in "iuü" and not (vowel(k - 1) and s[k - 1] in STRONG or vowel(k + 1) and s[k + 1] in STRONG)]
    marked = [k for k in heads if s[k] in "áéíóúàèìòù"]
    last = how is spanish and not re.search(r"[aeiouns]$", raw)
    stress = marked[0] if marked else heads[-1] if len(heads) < 2 or last else heads[-2]
    out = ""
    for k, t in enumerate(s):
        v = t.translate(BARE)
        if v in SOUND:
            glide = k not in heads
            sound = SOUND[v] if not glide else dict(i="j", u="w")[v] if vowel(k + 1) else dict(i="ɪ", u="ʊ")[v]
            out += ("ˈ" if k == stress and len(heads) > 1 else "") + sound
        else:
            out += dict(r="ɹ", y="j", ʧ="tʃ", ʤ="dʒ", ʦ="ts").get(t, t)
    return out


def ssml(text, how=None, slow=""):
    said = " ".join(text.split()) if not how else " ".join(f"<phoneme alphabet='ipa' ph='{ipa(t, how)}'>{t}</phoneme>" if t[0].isalpha() else t for t in re.findall(r"\w+|[^\w\s]", text))
    return f"<prosody rate='{slow}'>{said}</prosody>" if slow else said


ROWS = dict(en=ssml(ENGLISH), es=ssml(SPANISH, spanish), it=ssml(ITALIAN, italian))
