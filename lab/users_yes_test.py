"""What counts as a yes to a question before something risky, and what only sounds like one. No window, no model, no sound.

    python lab/users_yes_test.py

Add a sentence to the list it belongs to. A yes that is asked once more costs a second; a yes that was none deletes something, so when in doubt it goes to OPEN.
"""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import app, tongue, words

n, bad = 0, []
def ok(what, true):
    global n
    n += 1
    if not true: bad.append(what)


# every ordinary yes
YES = ("Yes.|yes|Yeah.|Yep.|Yup.|Sure.|Yes please.|Yes, please do.|Um, yes|Uh, yes please|Well, yes.|So, yes.|Well, yeah|Yes, do it.|Yeah, do it now.|Yes do it now please|Do it.|Just do it.|Go ahead.|Yes, go ahead.|"
       "Sure, go ahead.|yes go ahead please|Go for it.|Yeah, go for it, man|Send it.|Yes, send it.|Yes please send it.|Yeah just send it|Yep, send that.|Delete it.|Yes, delete it.|Yes, delete them.|Yeah, remove them now|"
       "Yes, that's fine.|Yeah, that's right.|Yes, that's right, delete it.|Yes that's correct|Yes, that's okay|Yes, I'm sure.|Yes im sure|Yes, thank you.|Yes, thanks.|Thank you, yes.|Thank you, sure.|Thanks, yes|"
       "Yes yes yes.|yeah yeah yeah|Yes, yes, do it!|Yes, right.|Yes, right, do it.|Yes, right now.|Yes, now.|Yep, that one.|Yes, this one.|Yes, do that one|Absolutely.|Definitely.|Definitely, yes|Of course.|"
       "Of course, go ahead|Confirm.|Confirmed.|Approved.|Affirmative.|Okay, do it.|OK yes|okay yes please|Yes, okay.|Yes okay do it|Yes, fine.|Yes, sure.|Yeah sure|Sure, yes.|Yes for sure|Yeah for sure, do it|Yes, correct.|"
       "Hey Terp, yes, go ahead|Terp, yes|Yes Terp do it|Go ahead and send it.|Go ahead and delete them|Go ahead and do it now please|Yeah man, go ahead|Yeah bro send it|Yes, and thank you.|Yes, that's it.|"
       "Yes, do that.|yes, do this|yes, uh, please|yes um do it|Oh yes please|Yeah so just do it|sure thanks man|Yes, delete it, thanks.|Sure, why not.|Yeah, why not?|Yeah, no problem.|Yes, no worries.|"
       "Go ahead, why not, man.|Yeah, that's fine, do it.|Sure, that's fine, thank you|Yes, delete that one.|Yes, send.|Yes, delete.|Yes, oh well, do it|yes that's right thank you|Yes, delete it right now|Yes, okay, go ahead|"
       "yes please thank you|Yes, do|yes please go ahead and do it|Yes, do so.|yes please do so|Confirm it.|Do it, please.|do it do it do it|yep I'm sure|Go ahead, delete it.|Definitely do it.|Yeah bro, go ahead|Yes. Do it.|YES!|Yes, yes.|Yes, delete this")
# something else, though it is made of the same words: said to somebody in the room, meant the other way round, about one of them only, or not over
OPEN = ("Yeah, I'm fine, thanks|Yes, I'm fine, thank you|Yes, I'm okay now.|Sure, I'm fine.|Go ahead, I'm fine.|Sure you do.|Of course you do.|Yes, that's you|You go ahead.|Yeah, right.|yeah right|yeah right bro|"
        "Oh yeah, right.|Sure, right.|Yeah, right, sure.|yeah sure right|yeah right okay|yeah go right|yeah go right go right|yeah one right|yeah go go go|yes go now go now|yeah I'm right|Yes, delete one.|Yes, just one.|"
        "Yes, one.|Yeah, remove one.|Yes, and|Yes, and...|do so|yes so do I|yes so do they|Yes, do so later|Yes please do so and|yes the red one|Yes, that one is mine|yes tomorrow|yes for Anna|do it later|send it tomorrow|go ahead of me|yes dinner's ready|Yes, for|Yes, that's for|Yes, I'm|Yeah, uh...|Yes, so|Yes, well|Sure, just|Go ahead and|Go ahead and...|Send it, and|Yes, that's...|Yes, um...|Yeah, um, so|"
        "Yeah, I'm...|Yes, it|Yes, them|Go ahead and please|Yes, you|No worries, just send it to everybody on the list today.|Don't worry about it, just send it to him now please.|"
        "No, it's fine, go ahead and send it to all of them.|Don't you think this should go to Anna instead of Ben?|Yesss|Yes, and send it.|soon|noon|Nothing is better than a day at the beach with friends today")
NO = ("Nahh|Yes, wait, no|yeah nah|nah yeah no|yeah no, don't|not without asking|okay but not now|nah it's fine|no, keep it|Oh god no, that's the wrong Anna, she can't see that|Nooo!|noooo|Nope.|Nahhh|Noooope|No, please don't delete those files, I still need them.|No, don't, I need those files for my tax return.|Nope, I want to look at it again first.|"
      "Don't you dare delete those, I need them tomorrow morning.|No no no no no, please don't do that, oh my god.|no please don't delete those files I still need them|Nuh-uh.|Naw.|Yes, nooo|Stoppp!|No.|No, don't delete it.|"
      "Yes, no wait")
# the same in the other languages: a yes, none yet, a no
OTHER = {"es": ("Sí.|Sí, por favor.|Sí, claro.|Hazlo ya.|Sí, hazlo ahora.|Bueno, sí.|A ver, sí.|Sí, gracias.|Vale, hazlo|Adelante, por favor|Sí, puedes|Sí, vale|Claro que sí, cómo no.|Oye, sí|Quiero que sí|Sí, bórralo ya",
                "Sí, mándalo a Pedro|Sí, bórralo todo|Hazlo mañana|Creo que sí|Sí, quiero que|sí, necesito que|adelante, necesito que|sí, y necesito que|sí, podrías|sí, a ver|Sí, bueno|Sí, podrías por favor",
                "Ni hablar|Ni se te ocurra|Sí, ahora no|No.|Nooo|No no no|No, no lo hagas, necesito esos archivos para mi declaración de la renta"),
         "de": ("Ja.|Ja, bitte.|ja, mach das bitte|Also, ja.|Ja, jetzt.|Ja, mach das jetzt mal eben.|Mach's.|Mach es.|Ja, gut.|Ja, du kannst.|Ja, danke.|Okay, mach das.|Ja klar, warum nicht?|Ja, und danke|Kannst du mal eben, ja",
                "Ja, schick es Peter|Ja, mach es anders|Ja, hallo?|Naja|ja, kannst du kurz|ja, könntest du|ja, könntest du bitte|ja kannst du mal eben|ja, ich möchte dass du|Ja, also|Mach's gut|Mach's gut!|Ja, mach's gut|Mach es gut",
                "Auf keinen Fall|Ja, mach das auf keinen Fall|Nein!|Neeein|Ja, aber noch nicht|Nein, bitte nicht löschen, ich brauche die Dateien noch für die Steuer"),
         "fr": ("Oui.|Oui, vas-y.|Bon, vas-y.|Oui, merci.|Oui, s'il te plaît.|Oui, tu peux.|Oui, maintenant.|Alors oui|Fais-le maintenant",
                "Oui, plus tard|Oui, envoie-le à Paul|Oui allô|Oui, est-ce que tu peux|Oui, peux-tu|Oui, alors|Oui, bon|Oui, je veux que tu",
                "Surtout pas|Oui, mais non|Non|Nooon|Oui mais attends|Non, ne fais pas ça, j'ai encore besoin de ces fichiers"),
         "pt": ("Sim.|Sim, pode.|Sim, por favor.|Sim, pode enviar.|Então, sim.|Sim, agora.|Sim, obrigada.|Bom, sim|Sim, você pode",
                "Sim, manda pro João|Sim, faz isso amanhã|Pois sim|Tá bom|Sim, preciso que você|sim, quero que você|sim, poderia|Sim, então|Sim, bom|Sim, manda no grupo|sim, pode mandar no WhatsApp|sim, no Chrome|confirmo no app|toca Anitta no Spotify",
                "De jeito nenhum|Nem pensar|Sim, agora não|Não|Nãããão|No.|No, no outro|Não, no outro|Sim, mas não no grupo"),
         "it": ("Sì.|Sì, fallo.|Sì, grazie.|Sì dai|Sì, puoi|Sì, bene|Allora sì|Sì, perché no|Sì, per favore|Fallo adesso",
                "Sì, invialo a Marco|Sì, fallo dopo|Sì, pronto?|Sì, vai via|Sì, come no|Sì come no|Sì, certo, come no|Sì, allora|Sì, potresti|Come no|Sì, voglio che tu",
                "Neanche per sogno|Macché|Sì, adesso no|No.|Nooo|Sì, ma aspetta|No, non farlo, ho ancora bisogno di quei file per domani")}
for some, want in ((YES, True), (OPEN, None), (NO, False)):
    for t in some.split("|"): ok(f"{t!r} is {words.verdict(t)}, should be {want}", words.verdict(t) is want)
for t in YES.split("|"):                   # and none of them is one any more with this behind it
    for more in (", and", ", but", ", I'm", ", just one"): ok(f"{t + more!r} is a yes", words.verdict(t.rstrip(".!?") + more) is not True)

for c, lists in OTHER.items():
    tongue.use(c)
    for some, want in zip(lists, (True, None, False)):
        for t in some.split("|"): ok(f"{c}: {t!r} is {words.verdict(t)}, should be {want}", words.verdict(t) is want)
    for y in tongue.ALL[c]["yes"]:
        for x in tongue.ALL[c].get("opens", ()): ok(f"{c}: {y + ', ' + x!r} is a yes", words.verdict(f"{y}, {x}") is not True)
tongue.use("en")

# the yes and the question belong together. Only what names the opposite is none: "delete it" to a question about sending
S = Fake(); S.beyond = lambda p, text: app.Session.beyond(S, p, text)
def answer(what, text, **card): return app.Session.verdict(S, dict(what=what, no="", card=card), text)
SEND, DELETE = ("Press Send", 'Press "Send"', 'Send "please delete it" in Discord', 'Press Post: "Delete the old one"', "Reply to Ada"), ("Delete order", "Press Delete", 'Press "Delete": "Send it to Ada"', 'Delete "send.txt"')
for what in SEND:
    does = dict(does="It is sent" if what.startswith("Reply") else "Others will see it" if "Post" in what else "")
    for t in ("Delete it.", "Just delete it.", "Yeah, delete it.", "delete it now"): ok(f"{t!r} is a yes to {what!r}", answer(what, t, **does) is None)
    for t in ("Yes.", "Do it.", "Go ahead.", "Send it.", "Yes, send it."): ok(f"{t!r} is no yes to {what!r}", answer(what, t, **does) is True)
    ok(f"a no to {what!r}", answer(what, "No.", **does) is False)
for what in DELETE:
    for t in ("Send it.", "Yes, send it."): ok(f"{t!r} is a yes to {what!r}", answer(what, t) is None)
    for t in ("Yes.", "Do it.", "Delete it.", "Yes, delete it.", "Yes, remove it."): ok(f"{t!r} is no yes to {what!r}", answer(what, t) is True)
for what in ("Buy the lamp", 'Press "Pay now"', 'Press "Post"', "Press Submit"):       # nobody buys or posts a thing with "delete it"
    ok(f"'Delete it.' is a yes to {what!r}", answer(what, "Delete it.") is None and answer(what, "Yes, delete it.") is None)
    for t in ("Yes.", "Do it.", "Send it."): ok(f"{t!r} is no yes to {what!r}", answer(what, t) is True)
for what in ("Press OK", "Open https://example.com/a"):
    for t in ("Yes.", "Send it.", "Delete it."): ok(f"{t!r} is no yes to {what!r}", answer(what, t) is True)
MANY = 'Press "Delete" on each of these 3'
for t in ("Yes, delete this one.", "Yes, just that one."): ok(f"{t!r} is a yes to all 3", answer(MANY, t, many=True) is None)
for t in ("Yes.", "Yes, delete them.", "Yes, do it."): ok(f"{t!r} is no yes to all 3", answer(MANY, t, many=True) is True)
ok("the only one of a list", answer('Press "Delete" on this one', "Yes, delete this one.", many=True) is True and answer("Delete order", "Yes, that one.") is True)

# the same in the languages with a file of their own: "yes, send it" | "yes, delete it"
NAMED = dict(ar="نعم، أرسلها.;أيوه، ابعتها|نعم، احذفها.;أيوه، امسحها", bg="Да, изпрати го.;Да, пращай|Да, изтрий го.", ca="Sí, envia-ho.|Sí, esborra-ho.", cs="Ano, pošli to.;Ano, odešli to|Ano, smaž to.", da="Ja, send den.|Ja, slet det.", el="Ναι, στείλε το.|Ναι, σβήσε το.",
             fi="Kyllä, lähetä se.|Kyllä, poista se.", he="כן, תשלח.|כן, תמחק את זה.", hi="हाँ, भेज दो;हाँ, सेंड कर दो|हाँ, डिलीट कर दो;हाँ, मिटा दो", hr="Da, pošalji to.|Da, izbriši to.", hu="Igen, küldheted.;Igen, küldd el|Igen, töröld.;Igen, törölheted", id="Iya, kirimin|Ya, hapus itu",
             ja="はい、送って。;はい、送っていいよ|はい、消して。;はい、消していいよ", ko="네, 보내 줘|네, 지워 줘", nl="Ja, stuur maar.;Ja, verstuur het|Ja, verwijder het.;Ja, gooi maar weg", no="Ja, send den.|Ja, slett den.", pl="Tak, wyślij to.;Tak, możesz wysłać|Tak, usuń to.", ro="Da, trimite-l.|Da, șterge-l.",
             ru="Да, отправляй.;Да, отправь|Да, удали.;Да, удаляй", sk="Áno, pošli to.|Áno, zmaž to.", sv="Ja, skicka det.|Ja, ta bort det.", th="ใช่ ส่งเลย|ใช่ ลบเลย;ใช่ครับ ลบได้เลย", tr="Evet, gönder.|Evet, sil.", uk="Так, надсилай.;Так, відправляй|Так, видали це.;Так, видаляй", vi="Có, gửi đi.|Có, xóa đi.",
             zh="好的，发吧;是的，发送|是的，删掉。;是的，删了吧")
LOCAL_DELETE = dict(ar="حذف", bg="Изтрий", ca="Suprimeix", cs="Smazat", da="Slet", el="Διαγραφή", fi="Poista", he="מחיקה", hi="हटाएं", hr="Izbriši", hu="Törlés", id="Hapus", ja="削除",
                    ko="삭제", nl="Verwijderen", no="Slett", pl="Usuń", ro="Șterge", ru="Удалить", sk="Odstrániť", sv="Ta bort", th="ลบ", tr="Sil", uk="Видалити", vi="Xóa", zh="删除")
for c, some in NAMED.items():
    tongue.use(c)
    send, drop = (x.split(";") for x in some.split("|")); plain = tongue.ALL[c]["yes"][0]
    for what in SEND + ("Buy the lamp", 'Press "' + tongue.ALL[c]["bar"]["Send"] + '"'):
        does = dict(does="It is sent" if what.startswith("Reply") else "Others will see it" if "Post" in what else "")
        for t in drop: ok(f"{c}: {t!r} is a yes to {what!r}", answer(what, t, **does) is None)
        for t in (*send, plain): ok(f"{c}: {t!r} is no yes to {what!r}", answer(what, t, **does) is True)
    for what in DELETE + ("Clear your shopping list, 3 things", "Clear your notes, 1 thing", 'Press "' + LOCAL_DELETE[c] + '"'):
        for t in send: ok(f"{c}: {t!r} is a yes to {what!r}", answer(what, t) is None)
        for t in (*drop, plain): ok(f"{c}: {t!r} is no yes to {what!r}", answer(what, t) is True)
tongue.use("de"); ok("'mach das, schick es ab' is no yes to a request to send", answer("Press Send", "Ja, mach das, schick es ab.") is True)
tongue.use("pt")
for t in ("Sim, não tem problema?", "Sim, não há problema?", "Sim, sem problema?"): ok(f"{t!r} answers a request to send", answer("Press Send", t) is None)
tongue.use("en")
for b in bad[:60]: print("WRONG", b)
print(f"{n - len(bad)}/{n}"); sys.exit(bool(bad))
