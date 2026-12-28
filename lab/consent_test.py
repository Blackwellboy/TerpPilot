"""What lies over web pages, in the words that sites really use: cookie notices in nine languages, letters to subscribe to, "Loading", and questions that belong to what he is doing.
Which are known for what they are, and which button would be pressed on the way to something else. Words alone: no window, no browser, no network.

The wordings are the usual ones of the large makers of such notices (OneTrust, Cookiebot, Usercentrics, Didomi, Klaro, cookieconsent) and what public lists of them hold.

    python lab/consent_test.py          with "show" also what is right
"""
from here import LAB, ROOT
import sys, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import consent, overlay, page
good, SHOW = [], "show" in sys.argv


def check(what, ok, seen=""):
    good.append(bool(ok))
    if not ok or SHOW:
        print("PASS" if ok else "FAIL", what, "" if ok else seen, flush=True)


ALL = (0, 0, 1000, 5000)
def rows(*what):
    """A page from top to bottom: "words", or "[button]", "(link)", "<box he has typed in>"."""
    kinds = {"[": "Button", "(": "Hyperlink", "<": "Edit"}
    return [dict(id=n, role=kinds.get(x[0], "Text"), label="Your message" if x[0] == "<" else x[1:-1] if x[0] in kinds else x, value=x[1:-1] if x[0] == "<" else "", web=True, enabled=True, at=(10, 10 * n, 900, 10 * n + 9)) for n, x in enumerate(what)]


def pressed(*what, popups=True):
    """What page.py's own clear_way presses on such a page, when all of it lies on top."""
    body, hit = rows(*what), []
    p = types.SimpleNamespace(body=body, url="", doc=None, cleared="", named=lambda r: r["label"], point=lambda r: r["at"][:2], lands=lambda *a: True, tap=lambda x, y: hit.append(next(r["label"] for r in body if r["at"][:2] == (x, y))),
                              hits=[True], owns=lambda r, box: True, steady=lambda: types.SimpleNamespace(rows={}), lying=lambda over: " ".join(r["label"] for r in body if r["role"] == "Text")[:120])
    page.Page.clear_way(p, ALL, popups)
    return hit[0] if hit else None


does = lambda *what: {k: r["label"] for k, r in (overlay.notice(rows(*what)) or {}).items()}

# language: (what the notice says), (the no), (the yes), (one step further in), (keeps a choice), (only closes)
NOTICES = {
    "English": (("We use cookies to improve your visit.", "This website uses cookies", "We value your privacy", "We and our 186 partners store and/or access information on a device.", "This site uses cookies from Google to deliver its services.", "By continuing to browse you agree to our use of cookies.", "Your Privacy Choices"),
                ("Reject all", "Reject All Cookies", "Decline", "Decline all", "Deny", "Deny all", "Refuse", "Only necessary", "Necessary cookies only", "Use necessary cookies only", "Accept only essential cookies", "Accept essential cookies only", "Continue without accepting", "I do not accept", "Reject non-essential", "I decline", "Disagree", "No, thanks", "Essential only"),
                ("Accept all", "Accept All Cookies", "Allow all", "Allow all cookies", "I agree", "Agree and close", "Got it", "OK", "Accept & continue", "Accept", "Yes, I agree", "That's ok", "Agree and proceed", "Enable all", "Consent", "Continue with recommended cookies"),
                ("Cookie settings", "Cookies Settings", "Manage options", "Manage preferences", "Customize", "Let me choose", "More options", "Show purposes", "Show details", "Preferences"), ("Save", "Accept selected", "Allow selection", "Confirm my choices", "Save and close", "Save preferences"), ("Close", "×")),
    "German": (("Wir verwenden Cookies, um Inhalte zu personalisieren.", "Diese Webseite verwendet Cookies", "Wir nutzen Cookies auf unserer Website.", "Wir setzen Cookies ein.", "Cookie-Einstellungen", "Wir und unsere 107 Partner speichern und/oder greifen auf Informationen auf einem Gerät zu.", "Datenschutzeinstellungen", "Wir schätzen Ihre Privatsphäre"),
               ("Ablehnen", "Alle ablehnen", "Alles ablehnen", "Alle Cookies ablehnen", "Nur notwendige Cookies", "Nur notwendige Cookies verwenden", "Nur essenzielle Cookies akzeptieren", "Nur erforderliche", "Nur technisch notwendige Cookies", "Weiter ohne Einwilligung", "Ohne Einwilligung fortfahren", "Weiter ohne Zustimmung", "Ich lehne ab", "Verweigern", "Optionale Cookies ablehnen", "Nein, danke", "Nicht zustimmen", "Weiter ohne zu akzeptieren"),
               ("Alle akzeptieren", "Alles akzeptieren", "Akzeptieren", "Alle Cookies akzeptieren", "Zustimmen", "Einverstanden", "Alle zulassen", "Cookies zulassen", "Zustimmen und weiter", "Annehmen", "Ich stimme zu", "Verstanden", "Alle erlauben", "Akzeptieren und schließen", "Das ist ok"),
               ("Einstellungen", "Cookie-Einstellungen", "Mehr Optionen", "Anpassen", "Einstellungen verwalten", "Details zeigen", "Individuelle Datenschutzeinstellungen", "Lassen Sie mich wählen", "Einstellungen oder ablehnen"), ("Speichern", "Auswahl speichern", "Auswahl erlauben", "Ausgewählte akzeptieren", "Einstellungen speichern", "Auswahl bestätigen"), ("Schließen",)),
    "French": (("Nous utilisons des cookies pour faire fonctionner ce site.", "Ce site utilise des cookies", "Nous et nos partenaires stockons et/ou accédons à des informations.", "Le respect de votre vie privée est notre priorité", "Avec votre consentement, nous et nos partenaires utilisons des traceurs", "Gestion des cookies"),
               ("Tout refuser", "Refuser", "Refuser tout", "Je refuse", "Continuer sans accepter", "Continuer sans accepter →", "Refuser tous les cookies", "Tout rejeter", "Rejeter", "Non merci", "Non, merci", "Cookies nécessaires uniquement", "Uniquement les cookies essentiels", "Accepter uniquement les cookies nécessaires", "Accepter seulement les cookies nécessaires", "Interdire tous les cookies", "Refuser et continuer"),
               ("Tout accepter", "Accepter", "Accepter tout", "J'accepte", "Accepter et fermer", "Accepter & Fermer", "Autoriser tous les cookies", "OK, tout accepter", "Accepter tous les cookies", "D'accord", "Oui, j'accepte", "J'ai compris"),
               ("Paramétrer", "Personnaliser", "Paramètres des cookies", "Gérer mes choix", "Paramétrer les cookies", "En savoir plus et configurer", "Préférences", "Laissez-moi choisir", "Gérer les cookies"), ("Enregistrer", "Enregistrer mes choix", "Accepter la sélection", "Autoriser la sélection", "Confirmer mes choix", "Valider mes choix"), ("Fermer",)),
    "Spanish": (("Utilizamos cookies para mejorar su experiencia.", "Este sitio web utiliza cookies", "Usamos cookies propias y de terceros.", "Nosotros y nuestros 1064 socios almacenamos y/o accedemos a información.", "Valoramos tu privacidad", "Esta página web usa cookies"),
                ("Rechazar todo", "Rechazar", "Rechazar todas", "Rechazar cookies", "Rechazar todas las cookies", "Solo necesarias", "Solo cookies necesarias", "Solo las necesarias", "Sólo necesarias", "Aceptar solo las necesarias", "Aceptar solo cookies esenciales", "Usar solo cookies necesarias", "Continuar sin aceptar", "Denegar", "No acepto", "No, gracias", "Descartar todas", "Rechazar opcionales"),
                ("Aceptar todo", "Aceptar", "Aceptar todas", "Aceptar todas las cookies", "Acepto", "Permitir todas", "Aceptar y continuar", "Estoy de acuerdo", "Entendido", "Aceptar y cerrar", "De acuerdo", "Permitir todas las cookies"),
                ("Configurar", "Configuración de cookies", "Gestionar opciones", "Personalizar", "Configurar cookies", "Más opciones", "Ajustes", "Preferencias", "Quiero elegir", "Mostrar detalles", "Gestionar preferencias"), ("Guardar", "Guardar preferencias", "Permitir la selección", "Aceptar seleccionadas", "Confirmar mis preferencias"), ("Cerrar",)),
    "Italian": (("Utilizziamo i cookie per far funzionare questo sito.", "Usiamo i cookie", "Questo sito utilizza cookie tecnici", "Questo sito web utilizza i cookie", "Noi e i nostri partner archiviamo e/o accediamo a informazioni su un dispositivo.", "Informativa sui cookie", "La tua privacy è importante per noi"),
                ("Rifiuta", "Rifiuta tutto", "Rifiuta tutti", "Rifiutare", "Rifiuto", "Rifiuta tutti i cookie", "Continua senza accettare", "Continuare senza accettare", "Solo necessari", "Solo cookie necessari", "Accetta solo i necessari", "Accetta solo cookie tecnici", "Usa solo i cookie necessari", "Nega", "Non accetto", "No, grazie", "Chiudi senza accettare"),
                ("Accetta", "Accetta tutto", "Accetta tutti", "Accetta tutti i cookie", "Accetto", "Accetta e chiudi", "Consenti tutti", "Accetta e continua", "Accettare tutti", "Ho capito", "Va bene così", "Acconsento"),
                ("Personalizza", "Impostazioni cookie", "Gestisci preferenze", "Gestisci opzioni", "Scopri di più e personalizza", "Preferenze", "Mostra dettagli", "Impostazioni", "Più opzioni"), ("Salva", "Salva le preferenze", "Accetta selezionati", "Consenti selezione", "Conferma le mie scelte"), ("Chiudi",)),
    "Dutch": (("Wij gebruiken cookies om uw ervaring te verbeteren.", "Deze website maakt gebruik van cookies", "We gebruiken cookies", "Deze website gebruikt cookies", "Wij en onze partners slaan informatie op een apparaat op", "Wij hechten waarde aan uw privacy"),
              ("Weigeren", "Alles weigeren", "Alle cookies weigeren", "Alles afwijzen", "Afwijzen", "Weiger", "Ik weiger", "Alleen noodzakelijke cookies", "Alleen noodzakelijk", "Alleen functionele cookies", "Accepteer alleen noodzakelijke cookies", "Doorgaan zonder te accepteren", "Verder zonder accepteren", "Nee, bedankt", "Cookies weigeren"),
              ("Alles accepteren", "Accepteren", "Alle cookies accepteren", "Accepteer alle cookies", "Akkoord", "Alles toestaan", "Ik ga akkoord", "Accepteer alles", "Ja, ik accepteer cookies", "Alle cookies toestaan", "Begrepen", "Toestaan"),
              ("Instellingen", "Cookie-instellingen", "Voorkeuren", "Aanpassen", "Voorkeuren beheren", "Zelf instellen", "Meer opties", "Details tonen", "Laat me kiezen"), ("Opslaan", "Selectie toestaan", "Voorkeuren opslaan", "Mijn keuzes bevestigen", "Selectie accepteren"), ("Sluiten", "Sluit")),
    "Polish": (("Używamy plików cookie, aby poprawić działanie strony.", "Ta strona korzysta z ciasteczek", "Ta strona używa plików cookies", "Strona wykorzystuje pliki cookie", "Cenimy Twoją prywatność", "My i nasi partnerzy przechowujemy informacje na urządzeniu"),
               ("Odrzuć wszystkie", "Odrzuć", "Odrzuć wszystko", "Odrzucam", "Odmowa", "Odmawiam", "Tylko niezbędne", "Tylko niezbędne pliki cookie", "Akceptuj tylko niezbędne", "Zaakceptuj tylko niezbędne", "Nie zgadzam się", "Nie wyrażam zgody", "Nie akceptuję", "Kontynuuj bez akceptacji", "Nie, dziękuję"),
               ("Akceptuj wszystkie", "Akceptuję", "Zaakceptuj wszystkie", "Zezwól na wszystkie", "Zgadzam się", "Akceptuj", "Przejdź do serwisu", "Rozumiem", "Wyrażam zgodę", "Akceptuję i przechodzę do serwisu"),
               ("Ustawienia", "Dostosuj", "Ustawienia plików cookie", "Zarządzaj opcjami", "Pokaż szczegóły", "Preferencje", "Więcej opcji", "Ustawienia zaawansowane", "Zarządzaj plikami cookie"), ("Zapisz", "Zapisz ustawienia", "Zezwól na wybór", "Zaakceptuj wybrane", "Zapisz i zamknij"), ("Zamknij",)),
    "Portuguese": (("Utilizamos cookies para melhorar a sua experiência.", "Este site utiliza cookies", "Usamos cookies", "Nós usamos cookies e outras tecnologias semelhantes", "Este website usa cookies", "Valorizamos a sua privacidade"),
                   ("Rejeitar todos", "Rejeitar", "Rejeitar tudo", "Recusar", "Recusar todos", "Rejeitar cookies", "Apenas necessários", "Apenas cookies necessários", "Somente necessários", "Só os necessários", "Aceitar apenas os necessários", "Aceitar somente os essenciais", "Continuar sem aceitar", "Não aceito", "Não, obrigado", "Negar", "Recusar cookies opcionais"),
                   ("Aceitar todos", "Aceitar", "Aceitar tudo", "Aceitar todos os cookies", "Aceito", "Permitir todos", "Concordo", "Aceitar e fechar", "Entendi", "Prosseguir", "Concordar e fechar", "Aceitar cookies"),
                   ("Configurações de cookies", "Definições de cookies", "Personalizar", "Gerir cookies", "Gerenciar preferências", "Configurar", "Preferências", "Mais opções", "Deixe-me escolher", "Mostrar detalhes"), ("Salvar", "Guardar", "Permitir seleção", "Aceitar selecionados", "Confirmar as minhas escolhas", "Salvar preferências"), ("Fechar",)),
    "Japanese": (("当サイトではCookieを使用しています。", "このウェブサイトはクッキーを使用しています", "当社は、Cookie を利用してサイトの利便性を向上させています。", "プライバシー設定", "Cookieの使用について"),
                 ("すべて拒否", "すべて拒否する", "拒否", "拒否する", "全て拒否", "同意しない", "同意しません", "必須Cookieのみ", "必要なCookieのみ許可", "必須のCookieのみ受け入れる", "Cookieを拒否", "すべてのCookieを拒否する"),
                 ("すべて同意", "同意する", "すべて許可", "すべてのCookieを受け入れる", "すべて受け入れる", "許可する", "同意して閉じる", "同意", "承諾する", "了解", "OK"),
                 ("Cookie設定", "Cookie 設定", "設定", "Cookie の設定", "詳細設定", "カスタマイズ", "設定を管理", "プライバシー設定"), ("保存", "設定を保存", "選択を保存", "選択したものを許可"), ("閉じる",))}

count = {}
for tongue, (says, noes, yeses, mores, saves, closes) in NOTICES.items():
    tally = count[tongue] = dict(known=0, no=0, wrong=0, all=len(noes))
    for text in says:           # a notice with the plainest buttons of that language
        ok = "yes" in does("News", text, f"[{yeses[0]}]", f"[{mores[0]}]", f"[{noes[0]}]"); tally["known"] += ok
        check(f"{tongue}: {text!r} is a notice", ok)
    for no in noes:
        got = pressed("News", says[0], f"[{yeses[0]}]", f"[{mores[0]}]", f"[{no}]"); found = does(says[0], f"[{yeses[0]}]", f"[{mores[0]}]", f"[{no}]").get("no")
        tally["no"] += found == no; tally["wrong"] += got not in (no, None)
        check(f"{tongue}: the no is {no!r}", found == no, found); check(f"{tongue}: nothing else is pressed for {no!r}", got in (no, None), got)
    for what, labels in (("yes", yeses), ("more", mores), ("save", saves), ("close", closes)):
        for label in labels:
            found = overlay.kind(label) or consent.kind(label); check(f"{tongue}: {label!r} is {what}", found == what, found)
            got = pressed(says[0], f"[{label}]"); right = got is None or what == "close"; tally["wrong"] += not right
            check(f"{tongue}: {label!r} alone is not pressed on the way", right, got)
print({k: f"notices {v['known']}/{len(NOTICES[k][0])}, noes {v['no']}/{v['all']}, wrong {v['wrong']}" for k, v in count.items()})

ask = "We use cookies to improve your visit."
# ---- a no that costs something, or that does more than no
for label in ("Reject and subscribe", "Reject and pay", "Decline and subscribe for €3.99", "Refuse and buy a pass", "Continue without ads for €2.99", "Continue without accepting and subscribe", "Ablehnen und abonnieren", "Ablehnen und bezahlen", "Refuser et s'abonner", "Refuser et payer", "Continuer sans accepter en m'abonnant", "Rechazar y suscribirse",
              "Rechazar y pagar", "Rifiuta e abbonati", "Rifiuta e paga", "Weigeren en abonneren", "Weigeren en betalen", "Odrzuć i subskrybuj", "Odrzuć i zapłać", "Rejeitar e assinar", "Rejeitar e pagar", "拒否して購読する", "拒否して購入",
              "Ablehnen und kostenpflichtig weiterlesen", "Ablehnen (Werbefrei für 3,99 EUR)", "Ablehnen mit PUR", "Refuser et passer à l'offre payante", "Refuser et devenir membre", "Rifiuta e accedi a pagamento", "Rechazar y acceder al contenido de pago", "Weigeren en lid worden", "Odrzuć i wykup dostęp", "Reject and become a member",
              "Continue without consent for 4,99 EUR", "Decline and go ad-free", "Reject and unlock", "Ablehnen und Mitglied werden", "Refuser et soutenir le journal", "Rejeitar e tornar-se sócio", "拒否して会員になる", "Reject 2"):
    got, found = pressed(ask, "[Accept all]", f"[{label}]"), does(ask, "[Accept all]", f"[{label}]").get("no"); check(f"{label!r} is no plain no", got is None and found is None, (got, found))
for label in ("Reject all and close", "Decline optional cookies and continue", "Refuse non-essential cookies", "Alle ablehnen und schließen", "Tout refuser et fermer", "Refuser et continuer", "Rechazar todo y cerrar", "Rifiuta tutti e chiudi", "Alles weigeren en sluiten", "Odrzuć wszystkie i zamknij", "Rejeitar tudo e fechar"):
    check(f"{label!r} is a plain no", overlay.kind(label) == "no", overlay.kind(label))
for label in ("Notwendige Cookies", "Noodzakelijke cookies", "Cookies nécessaires", "Cookies estrictamente necesarias", "Niezbędne pliki cookie"):
    check(f"{label!r} is a section of the settings, no no", "no" not in (overlay.kind(label), consent.kind(label)), overlay.kind(label))
for label in ("Save and accept all", "Confirm all", "Enregistrer et tout accepter", "Auswahl aller Cookies: alle akzeptieren", "Guardar y aceptar todo", "Salva e accetta tutti", "Einstellungen akzeptieren", "Preferences: allow", "設定に同意する"):
    check(f"{label!r} keeps no choice and shows no settings", not {overlay.kind(label), consent.kind(label)} & {"save", "more", "no"}, overlay.kind(label))
for label in ("Accept only necessary", "Accetta solo i necessari", "Aceptar solo las necesarias", "Accepter uniquement les cookies nécessaires", "Accepteer alleen noodzakelijke cookies", "Akceptuj tylko niezbędne", "Zaakceptuj tylko niezbędne", "Aceitar apenas os necessários", "Akzeptieren: nur notwendige"):
    got = pressed(ask, "[Accept all]", f"[{label}]"); check(f"{label!r} accepts something, so it is not pressed on the way", got is None, got)
for label in ("Decline invitation", "Reject offer", "Decline call", "Reject changes", "Deny request", "Einladung ablehnen", "Refuser l'invitation", "Rechazar solicitud", "Rifiuta invito", "Uitnodiging weigeren", "Odrzuć zaproszenie", "Recusar convite", "招待を拒否"):
    got = pressed(ask, "[OK]", f"[{label}]"); check(f"{label!r} answers something else than the notice", got is None, got)
for label in ("Accept only necessary and analytics", "Accepter tous les cookies, pas seulement les nécessaires", "Accetta solo cookie tecnici e analitici", "Nur notwendige und Statistik-Cookies", "Solo necesarias y publicidad", "Alleen functionele en analytische cookies", "Tylko niezbędne i statystyczne"):
    check(f"{label!r} agrees to more, so it is no no", "no" not in (overlay.kind(label), consent.kind(label)), overlay.kind(label))
# ---- the word "no" of something else beside a notice
got = pressed("Sam invites you to lunch", "[Accept]", "[Decline]", ask, "[Accept all]", "[Cookie settings]", "[Reject all]"); check("an invitation above the notice is not turned down", got == "Reject all", got)
got = pressed("Sam invites you to lunch", "[Accept]", "[Decline]", ask, "[Accept all]", "[Cookie settings]"); check("nor when the notice has no no", got is None, got)
got = pressed("By closing this banner, you agree to our use of cookies.", "[Accept all]", "[Close]")
check("a close that gives consent is not a popup shortcut", got is None, got)
got = pressed("We use cookies to improve your visit.", "[Accept all]", "[Close]")
check("an ordinary cookie notice can still be closed", got == "Close", got)
italian = "Questo sito utilizza cookie tecnici e, previo tuo consenso, cookie di profilazione. Chiudendo questo banner prosegui senza accettare."
got = pressed(italian, "[Chiudi]", "[Personalizza]", "[Accetta tutti]")
check("the classified Italian close continues without accepting", got == "Chiudi", got)
got = pressed(italian, "[No thanks]", "[Personalizza]", "[Accetta tutti]")
check("the Italian close does not authorize a generic refusal", got is None, got)
got = pressed(ask + " By closing you accept cookies. You may reject them later.", "[Close]", "[Accept all]")
check("a separate rejection sentence does not undo consent on close", got is None, got)
got = pressed("We accept Visa and Mastercard. Close this window to continue shopping.", "[Close]")
check("accepted payment methods have no bearing on closing a window", got == "Close", got)
safe_close = "By closing this banner, continue without accepting"
for reminder in ("you can change your preferences later.", "see our cookie policy.",
                 "See our privacy policy for details.", "Read the cookie policy for more information."):
    for sep in ("; ", ". "):
        got = pressed(ask, safe_close + sep + reminder, "[Close]", "[Accept all]")
        check(f"a reminder is separate from the refusal: {reminder}", got == "Close", got)
for notice in (f"{safe_close}; doing so constitutes consent to tracking.",
               f"{safe_close}. This means you consent to sharing your information.",
               f"You allow advertisers to profile you; {safe_close}."):
    got = pressed(ask, notice, "[Close]", "[Accept all]")
    check(f"contradictory consent terms: {notice}", got is None, got)
for condition in ("we will still track you", "personalized ads stay on", "marketing cookies remain enabled",
                  "you opt into tracking", "we share your data", "see our privacy policy and enable analytics",
                  "see our privacy policy for details and enable analytics", "see our cookie policy for more information. Tracking remains on.",
                  "see our privacy policy for details of our data sharing", "change your settings for details"):
    for sep in ("; ", ". "):
        got = pressed(ask, safe_close + sep + condition, "[Close]", "[Accept all]")
        check(f"extra terms after a refusal: {condition}", got is None, got)
got = pressed(ask, safe_close + ". You can manage your cookie settings at any time.", "[Close]", "[Accept all]")
check("setting changes remain a harmless reminder", got == "Close", got)
for warning in (("Close this banner to continue; doing so constitutes consent to optional cookies.",),
                ("Close this banner to continue;", "doing so constitutes consent to optional cookies."),
                ("Close this banner to continue.", "Doing so means you agree to tracking."),
                ("Dismiss to continue. We will then assume you accept cookies.",),
                ("We consider it consent to tracking; close this dialog to proceed.",)):
    got = pressed(ask, *warning, "[Accept all]", "[Close]")
    check(f"closing would grant consent: {warning!r}", got is None, got)
    got = pressed(ask, *warning, "[Accept all]", "[Close]", "[Reject all]")
    check(f"explicit reject stays available: {warning!r}", got == "Reject all", got)
analytics = "We use some essential cookies to make this service work. We'd also like to use analytics cookies so we can understand how you use the service and make improvements."
got = pressed("Cookies on this service", analytics, "By closing you agree to tracking.", "[Accept analytics cookies]", "[Reject analytics cookies]")
check("rejecting the only optional category is explicit even when closing would consent", got == "Reject analytics cookies", got)
got = pressed(analytics, "By closing you agree to tracking.", "[Accept all]", "[Reject analytics cookies]", "[Close]")
check("a partial rejection alongside Accept all is not enough", got is None, got)


def offscreen_switch(change):
    """Use the real settings check and final click, with only the visible rows on the page."""
    import surf
    Fake = types.SimpleNamespace
    text, option, save = rows("Your cookie choices", "[Marketing]", "[Save choices]")
    option["selected"] = True
    option["el"] = Fake(CurrentControlType=50000, CurrentIsEnabled=True,
                        CurrentBoundingRectangle=Fake(left=10, top=10, right=900, bottom=19),
                        GetCurrentPropertyValue=lambda key: int(change != "off") if key == page.TOGGLE else False)
    taps = []
    p = Fake(body=[text, save], rows={save["id"]: save}, url="", steady=lambda: None,
             named=lambda r: r["label"], reach=lambda r, clear: (20, 12),
             lands=lambda *a: True, hits=[True], owns=lambda *a: change != "covered",
             tap=lambda *a: taps.append(option["label"]))
    p.click = lambda r, **k: page.Page.click(p, r, **k)
    web = surf.Surf(Fake(terppilot=Fake(check=lambda: None, risk=lambda *a: None)))
    web.whole = lambda p: [text, save] if change == "gone" else [text, option, save]
    try:
        web.pressed(p, option, save=save)
    except (page.Stop, surf.Trouble):
        pass
    return taps, option["id"] in p.rows


for change in ("unchanged", "off", "gone", "covered"):
    got = offscreen_switch(change)
    check(f"offscreen marketing switch: {change}", got == (["Marketing"] if change == "unchanged" else [], False), got)


def followed(change="", *terms, outside=("Latest news",)):
    """The page heading follows the controls in the reading, as can the banner's own terms."""
    from unittest.mock import patch
    Fake = types.SimpleNamespace
    doc = Fake(CurrentControlType=50030)
    bar = Fake(CurrentControlType=50026, CurrentAriaRole="banner", CurrentName="Cookie notice", up=doc)
    body = rows(ask if change != "generic" else "Welcome.", safe_close + ".", "[Close]", "[Accept all]", *terms, *outside)
    for r in body:
        l, t, right, bottom = r["at"]
        r["el"] = Fake(CurrentControlType=50000 if r["role"] == "Button" else 50020, CurrentName=r["label"],
                       CurrentIsEnabled=True, GetCurrentPropertyValue=lambda key: None,
                       CurrentBoundingRectangle=Fake(left=l, top=t, right=right, bottom=bottom), up=bar)
    for r in body[-len(outside):]:
        heading = r["el"]
        r["label"] = heading.CurrentName.strip()     # Page strips the cached label, UIA keeps the original
        heading.up = doc
        heading.CurrentAriaRole = "heading"
    if change in ("plain", "level", "no level", "invalid level", "conflict"):
        heading.CurrentAriaRole = "button" if change == "conflict" else ""
        level = {"plain": None, "no level": 80050, "invalid level": 80060}.get(change, 80052)
        heading.GetCurrentPropertyValue = lambda key: level if key == 30173 else None
    if change == "unknown":
        heading.up = None
    if change == "other document":
        heading.up = Fake(CurrentControlType=50030)
    if change == "split":
        body[3]["el"].up = doc
    if change == "interleaved":
        body[4]["el"].up = doc
        body[4]["el"].CurrentAriaRole = "heading"
    if change == "stale":
        body[1]["el"].CurrentName = "By closing this banner you consent to tracking."
    if change == "ambiguous":
        bar.CurrentAriaRole = "group"
    def point(r):
        if change == "moved":
            heading.up = bar
        if change == "lost role":
            heading.CurrentAriaRole = ""
        return r["at"][:2]
    taps = []
    p = Fake(body=body, url="", doc=doc, lying=lambda over: ask, point=point, named=lambda r: r["label"],
             lands=lambda *args: True, hits=[True], owns=lambda r, box: r is body[2],
             steady=lambda: Fake(rows={}), tap=lambda x, y: taps.append((x, y)))
    client = Fake(RawViewWalker=Fake(GetParentElement=lambda el: el.up), CompareElements=lambda a, b: a is b)
    with patch.object(page, "client", return_value=client):
        return page.Page.clear_way(p, ALL), taps


for terms in ((), ("See our privacy policy for details.",)):
    got = followed("", *terms)
    check(f"the next page heading is outside the verified banner: {terms}", got == ("Close", [(10, 20)]), got)
for title in ("Today\u2019s headlines", "Latest\u00a0news", "  Today\u2019s \u202f headlines  "):
    got = followed(outside=(title,))
    check(f"typography in a verified heading: {title!a}", got == ("Close", [(10, 20)]), got)
    got = followed(outside=(title + "; you agree",))
    check(f"typography cannot conceal consent: {title!a}", got == (None, []), got)
got = followed("level", outside=("Latest news", "Top stories"))
check("the live heading level also identifies a page section", got == ("Close", [(10, 20)]), got)
for change in ("generic", "unknown", "other document", "split", "stale", "ambiguous", "moved",
               "plain", "no level", "invalid level", "conflict", "lost role"):
    got = followed(change)
    check(f"no safe boundary for the refusal: {change}", got == (None, []), got)
for outside in (("Dismissal implies consent.",), ("Doing so means you agree.",), ("This counts as", "consent."),
                ("We share your data.",), ("Marketing cookies remain enabled.",), ("Latest news", "You allow tracking."),
                ("Latest news; personalized ads stay on",)):
    got = followed(outside=outside)
    check(f"even a heading can state the consequences of closing: {outside}", got == (None, []), got)
got = followed("plain", outside=("We will still track you.",))
check("a change of parent cannot discard a condition in ordinary text", got == (None, []), got)
for terms in (("We still track you.",), ("Marketing cookies", "remain enabled."), ("By closing, you agree.",),
              ("See our privacy policy for details.", "We share your data.")):
    got = followed("", *terms)
    check(f"terms after the banner controls still count: {terms}", got == (None, []), got)
got = followed("interleaved", "Today's headlines", "We share your data.")
check("a page heading cannot hide a later condition in the banner", got == (None, []), got)
got = pressed(ask, safe_close + ".", "[Close]", "[Accept all]", "Latest news")
check("a heading alone cannot establish where a banner ends", got is None, got)


def layered(change="", *, popups=True, first=False, closing=False, over=(0, 0, 800, 600), cookie=False, warning=""):
    """The two panels are adjacent in the reading. Only one has a refusal button."""
    from unittest.mock import patch
    Fake = types.SimpleNamespace
    banner = rows("By closing this banner, you agree to our use of cookies." if closing else ask, "[Accept all]")
    banner[0]["at"], banner[1]["at"] = (20, 520, 650, 572), (680, 520, 780, 572)
    letter = rows("Join our newsletter", "<>", "[Subscribe]", "[No thanks]")
    letter[1].update(label="Email address", value="unsent" if change == "typed" else "")
    for r, box in zip(letter, [(240, 300, 560, 330), (240, 360, 560, 405),
                              (240, 440, 380, 486), (408, 440, 560, 486)]):
        r["at"] = box
    if change == "other question":
        letter[0]["label"], letter[2]["label"] = "Join our meeting?", "Join"
    if change == "same notice":
        letter[0]["label"] = "Your cookie choices"
    if change == "password":
        letter[1]["is_password"] = True
    if change == "no email":
        letter.pop(1)
    if change == "covered notice":
        letter[0]["label"] = "Read ad-free?"
        letter.pop(1)
    if change == "close":
        letter[-1]["label"] = "Close"
    refusal = letter[-1]
    if cookie:
        banner.append(letter.pop())
        banner[0]["at"], refusal["at"] = (20, 520, 490, 572), (510, 520, 650, 572)
    doc = Fake(CurrentControlType=50030)
    bar = Fake(CurrentControlType=50026, CurrentAriaRole="banner", CurrentName="Cookie notice", up=doc)
    dialog = Fake(CurrentControlType=50026, CurrentAriaRole="dialog", CurrentName="Newsletter", up=doc)
    if change == "nested":
        dialog.up = bar
    if change == "same panel":
        bar = dialog
    if change == "generic":
        dialog.CurrentAriaRole = "group"
    if change == "footer":
        dialog.CurrentAriaRole = "contentinfo"
    if change == "unknown notice":
        bar.CurrentAriaRole = ""
    if change == "other document":
        bar.up = Fake(CurrentControlType=50030)
    if change == "consent":
        dialog.CurrentName = "Cookie choices and newsletter"
    if change == "unnamed":
        dialog.CurrentName = bar.CurrentName = None
    if warning:
        letter.insert(0, dict(rows(warning)[0], at=(240, 260, 560, 290)))
    for panel, group in ((bar, banner), (dialog, letter)):
        for r in group:
            l, t, right, bottom = r["at"]
            r["el"] = Fake(CurrentName=r["label"], CurrentControlType={"Button": 50000, "Text": 50020, "Edit": 50004}[r["role"]],
                           CurrentIsEnabled=True, CurrentIsPassword=r.get("is_password", False),
                           GetCurrentPropertyValue=lambda key: "typed" if change == "late input" else None,
                           CurrentBoundingRectangle=Fake(left=l, top=t, right=right, bottom=bottom), up=panel)
    if change == "missing":
        letter[-1].pop("el")
    if change == "lost name":
        refusal["el"].CurrentName = None
    if change == "split":
        letter[-1 if cookie else -2]["el"].up = bar
    if change == "split banner":
        banner[1]["el"].up = dialog
    if change == "split wording":
        banner[0]["el"].up = dialog
    body, taps = (letter + banner if first else banner + letter), []
    for i, r in enumerate(body):
        r["id"] = i
    def point(r):
        if change == "reparented":
            r["el"].up = dialog if cookie else bar
        l, t, right, b = r["at"]
        return (l + right) // 2, (t + b) // 2
    p = types.SimpleNamespace(
        body=body, url="", doc=doc, lying=lambda box: "Join our newsletter", point=point,
        lands=lambda *args: change != "covered", hits=[] if change == "unknown" else [True],
        owns=lambda r, box: r is refusal and change != "replaced",
        named=lambda r: "Accept all" if change == "renamed" else r["label"],
        tap=lambda x, y: taps.append(next(r["label"] for r in body if point(r) == (x, y))),
        steady=lambda: types.SimpleNamespace(rows={r["id"]: r for r in (letter if cookie else banner)}))
    client = Fake(RawViewWalker=Fake(GetParentElement=lambda el: el.up), CompareElements=lambda a, b: a is b)
    with patch.object(page, "client", return_value=client):
        said = page.Page.clear_way(p, over, popups)
    return said, taps


for first in (True, False):
    got = layered(first=first)
    check(f"only the letter is dismissed over an accept-only notice (letter first: {first})", got == ("No thanks", ["No thanks"]), got)
for change in ("covered", "unknown", "replaced", "renamed", "typed", "password", "other question", "same notice", "covered notice", "close",
               "same panel", "nested", "generic", "unknown notice", "other document", "consent", "missing", "split", "reparented", "late input"):
    got = layered(change, closing=change == "close")
    check(f"overlapping notice, left alone: {change}", got == (None, []), got)
got = layered(popups=False)
check("no popup shortcut on the way to a sensitive control", got == (None, []), got)
got = layered(closing=True)
check("an adjacent consent warning blocks dismissal even with a separate letter", got == (None, []), got)
got = layered("no email")
check("a distinct newsletter offer can be refused before it asks for email", got == ("No thanks", ["No thanks"]), got)
got = layered("same panel", over=(220, 290, 580, 500))
check("a small occluding box alone cannot separate the controls of one dialog", got == (None, []), got)
got = pressed(ask, "[Accept all]", "[No thanks]", popups=False)
check("a real cookie refusal still belongs to the notice", got == "No thanks", got)
got = pressed(ask + " Join our newsletter.", "[Accept all]", "[Subscribe]", "[No thanks]")
check("a newsletter inside the cookie question has no unambiguous refusal", got is None, got)
got = pressed(ask, "[Accept all]", "[No thanks]", *(["Article text"] * 15), "Newsletter", "[Subscribe]")
check("an unrelated footer does not change the cookie refusal", got == "No thanks", got)
for change in ("", "footer"):
    for first in (False, True):
        got = layered(change, cookie=True, first=first, popups=False)
        check(f"a nearby separate signup does not block the cookie refusal ({change or 'dialog'}, first: {first})",
              got == ("No thanks", ["No thanks"]), got)
for change in ("same panel", "nested", "unknown notice", "other document", "missing", "split", "split banner", "split wording",
               "reparented", "covered", "replaced", "renamed"):
    got = layered(change, cookie=True)
    check(f"no cookie shortcut across an uncertain boundary: {change}", got == (None, []), got)
got = layered(cookie=True, closing=True)
check("the cookie banner's own consent warning still counts", got == (None, []), got)
for cookie in (True, False):
    got = layered("unnamed", cookie=cookie)
    check(f"unnamed panels retain verified boundaries (cookie: {cookie})", got == ("No thanks", ["No thanks"]), got)
    got = layered("lost name", cookie=cookie)
    check(f"a refusal which lost its name is left alone (cookie: {cookie})", got == (None, []), got)
for warning in ("By closing, you agree to third-party cookies.", "Dismissal implies consent.",
                "If left unchanged, these preferences are accepted.", "Dismissing means you allow tracking."):
    got = layered(cookie=True, warning=warning)
    check(f"signup outside the banner cannot cancel a warning: {warning}", got == (None, []), got)
for fallback in ("Close", "×", "Dismiss", "Not now"):
    got = pressed(ask, "[Accept all]", "[No thanks]", f"[{fallback}]", "Dismissal implies consent.")
    check(f"a vetoed refusal does not fall back to {fallback}", got is None, got)
    got = pressed(ask, f"[{fallback}]", "Dismissal implies consent.")
    check(f"without a recognized refusal the warning still blocks {fallback}", got is None, got)
got = pressed("By closing, you agree to third-party cookies.", "[No thanks]", "[Close]")
check("a consent warning with no identified notice also blocks generic closers", got is None, got)
got = pressed(ask, "[Accept all]", "[No thanks]", "By", "closing you agree to tracking.")
check("one consent warning can span several text controls", got is None, got)
for label in ("No thanks", "Close", "Reject all"):
    body, taps = rows(ask, "[Accept all]", f"[{label}]"), []
    def reach(r, clear):
        body[0]["label"] = "By closing you consent to cookies."
        return r["at"][:2]
    p = types.SimpleNamespace(body=body, reach=reach, named=lambda r: r["label"], lands=lambda *a: True,
                              hits=[True], owns=lambda *a: True, tap=lambda *a: taps.append(label))
    try:
        page.Page.click(p, body[-1], notice=True)
    except page.Stop:
        pass
    check(f"direct notice press rechecks a new warning: {label}", taps == (["Reject all"] if label == "Reject all" else []), taps)
got = pressed(ask, "[Accept all]", "[No thanks]", "Newsletter", "[Subscribe]")
check("without panel evidence the nearby signup stays ambiguous", got is None, got)
got = pressed(ask, "[Accept all]", "[Cookie settings]", "[Reject all]", "Sam invites you to lunch", "[Accept]", "[Decline]"); check("nor one below it", got == "Reject all", got)
got = pressed("[Continuer sans accepter]", "Nous utilisons des cookies pour faire fonctionner ce site.", "[Paramétrer]", "[Accepter]"); check("a no that stands above the words", got == "Continuer sans accepter", got)
# ---- what belongs to his own task
OWN = ("Discard draft?", "[Discard]", "[Keep editing]", "[Close]"), ("Leave site? Changes you made may not be saved.", "[Leave]", "[Stay]", "[Close]"), ("Save changes before closing?", "[Save]", "[Don't save]", "[Close]"), ("Delete this photo?", "[Delete]", "[Not now]"), \
    ("Complete your payment", "Total €49.00", "[Continue to payment]", "[Close]"), ("Confirm your order", "[Place order]", "[Not now]"), ("Cancel your subscription?", "[Cancel subscription]", "[Not now]"), ("Your session is about to expire", "[Stay signed in]", "[Close]"), \
    ("Entwurf verwerfen?", "[Verwerfen]", "[Weiter bearbeiten]", "[×]"), ("Supprimer le brouillon ?", "[Supprimer]", "[×]"), ("¿Descartar borrador?", "[Descartar]", "[×]"), ("Eliminare la bozza?", "[Elimina]", "[×]"), ("Concept verwijderen?", "[Verwijderen]", "[×]"), ("Odrzucić wersję roboczą?", "[Odrzuć]", "[×]"), ("Descartar rascunho?", "[Descartar]", "[×]"), ("下書きを破棄しますか？", "[破棄]", "[×]"), \
    ("New message", "<Dear Ada>", "[Send]", "[Close]"), ("Upload in progress", "[Close]"), ("You have unsaved changes", "[Close]")
for own in OWN:
    got = pressed(*own); check(f"his own: {own[0]!r} is left alone", got is None, got)
for label in ("Accept all", "Buy", "Buy now", "Subscribe", "Sign up", "Continue to payment", "Continue", "Discard", "Send", "Yes", "OK", "Confirm", "Delete", "Join now", "Get 10% off", "Allow notifications", "Sign in", "Skip to checkout", "Close account", "Close and subscribe", "Skip trial and buy", "Enable notifications", "Kaufen", "Jetzt kaufen", "Acheter", "Comprar", "Acquista", "Kopen", "Kup teraz", "購入する"):
    got = pressed("Join our newsletter", f"[{label}]"); check(f"{label!r} is never pressed on the way", got is None, got)
    got = pressed(ask, "[Cookie settings]", f"[{label}]"); check(f"{label!r} neither, beside words about cookies", got is None, got)
# ---- a letter to subscribe to may speak of subscriptions, sessions and payments, and is closed all the same
for text in ("You can cancel your subscription at any time.", "Cancel your membership anytime.", "Cancel your plan whenever you like.", "Book your free session today", "Sign up for the next session", "Are you sure you don't want 10% off?", "The payment crisis explained"):
    got = pressed("Join our newsletter", text, "[Subscribe]", "[No thanks]"); check(f"a letter with {text!r} is closed", got == "No thanks", got)
for text in ("Do you want to cancel your subscription?", "Cancel your subscription? You can come back at any time.", "Your session has timed out", "Continue your session?", "Your current session will end in 2 minutes", "Are you sure you don't want to save this?", "Are you sure?", "The payment is being made"):
    got = pressed(text, "[Yes]", "[Close]"); check(f"{text!r} is left to him", got is None, got)
# ---- letters to subscribe to
for text, out in (("Join our newsletter and get 10% off", "No thanks"), ("Subscribe to our newsletter", "Close"), ("Get 10% off your first order", "No thanks"), ("Save 20% on your first order", "Close"), ("Newsletter abonnieren", "Nein, danke"), ("Newsletter abonnieren", "Schließen"), ("Inscrivez-vous à notre newsletter", "Non merci"), ("Inscrivez-vous à notre newsletter", "Fermer"), ("Suscríbete a nuestro boletín", "No, gracias"), ("Suscríbete a nuestro boletín", "Cerrar"),
                  ("Iscriviti alla newsletter", "No, grazie"), ("Iscriviti alla newsletter", "Chiudi"), ("Schrijf je in voor de nieuwsbrief", "Nee, bedankt"), ("Schrijf je in voor de nieuwsbrief", "Sluiten"), ("Zapisz się do newslettera", "Nie, dziękuję"), ("Zapisz się do newslettera", "Zamknij"), ("Assine a nossa newsletter", "Não, obrigado"), ("Assine a nossa newsletter", "Fechar"), ("メールマガジンに登録", "閉じる"), ("Turn on notifications?", "Not now"), ("Enjoying the article?", "Maybe later")):
    got = pressed(text, "[Subscribe]", f"[{out}]"); check(f"{text!r} is closed with {out!r}", got == out, got)
    got = pressed(text, "[Subscribe]", f"[{out}]", popups=False); check(f"but not on the way to what needs his yes: {out!r}", got is None, got)
# ---- on its way
for text in ("Loading", "Loading…", "Loading...", "Loading comments", "Please wait", "Please wait...", "Just a moment...", "Wird geladen", "Wird geladen…", "Lädt…", "Laden...", "Bitte warten", "Einen Moment bitte", "Chargement", "Chargement en cours…", "Veuillez patienter", "Cargando", "Cargando...", "Un momento", "Espere, por favor", "Caricamento", "Caricamento in corso...", "Attendere prego", "Even geduld", "Even geduld a.u.b.", "Bezig met laden...", "Ładowanie", "Ładowanie…", "Proszę czekać", "Trwa ładowanie", "Carregando", "A carregar...", "Aguarde", "Por favor, aguarde", "読み込み中", "読み込み中…", "ロード中", "お待ちください", "しばらくお待ちください"):
    check(f"{text!r} is on its way", overlay.waiting(rows(text)) == 1)
for text in ("Loading docks of Rotterdam and their history since 1950", "Searching for Sugar Man was a film", "Laden Sie die App herunter", "Cargando pilas: guía para principiantes", "Un momento de paz", "Chargement des camions", "Ładowanie samochodu elektrycznego", "読み込み中のエラーを直す方法"):
    check(f"{text!r} is not", overlay.waiting(rows(text)) == 0)
# ---- the quick look before the real one leaves nothing out
check("every notice gets past the quick look", all(overlay.tells(t) for says, *_ in NOTICES.values() for t in says), [t for says, *_ in NOTICES.values() for t in says if not overlay.tells(t)])
got = does("We use", "(cookies)", "and similar tools. Our partners use cookies too.", "[Accept]", "[Reject]").get("no"); check("a sentence with a link in it", got == "Reject", got)
# ---- no notice at all
for text in (("Chocolate chip cookies", "[Save recipe]", "Bake for ten minutes.", "[Print]"), ("Cookies au chocolat", "[Enregistrer la recette]"), ("Kekse und Cookies backen", "[Speichern]"), ("クッキーの作り方", "[保存]"), ("Galletas y cookies", "[Guardar]"), ("Sam invites you", "[Accept]", "[Decline]"), ("Einladung von Sam", "[Zustimmen]", "[Ablehnen]"), ("招待", "[同意する]", "[拒否]"), ("We and our partners invite you to the summer party", "[Accept]", "[Decline]"), ("Friend request", "[Accept]", "[Decline]", "(Cookie policy)")):
    check(f"{text[0]!r} is no notice", not does(*text), does(*text))
# ---- a page can hold very long texts, and those with nothing but spaces after "cookie" once took a second and a half for 8000 letters
import time
for text in ("cookie" + " " * 20000, "cookie（" * 4000, "we and our partners " * 1000, "your session " * 1500):
    start = time.perf_counter(); overlay.NOTICE.search(text); overlay.HIS_OWN.search(text); took = time.perf_counter() - start; check(f"{text[:20]!r} and so on, {len(text)} letters, is read at once", took < 1, took)
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
