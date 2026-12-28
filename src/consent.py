"""Cookie notices in more languages, told from the words around the buttons. overlay.py asks here when its own rules see none."""
import functools
import re

NOTICE = re.compile(r"\b(?:use|uses|using|store|stores|accept|our|these|of) cookies\b|\bcookies? (?:policy|notice|settings|preferences|consent|choices|to|help|on|and similar|sowie|pour|para)\b|\byour (?:privacy|cookie)|gdpr|\btracking technolog|"
                    r"\bcookies (?:zu|verwenden|utiliz|usiamo|gebruik)|"
                    # "uses cookies", with whatever stands between: "utilise des cookies", "gebruik van cookies", "korzysta z ciasteczek"
                    r"\b(?:verwende|(?:be)?nutz(?:t|en)\b|setz(?:t|en)\b|utilis|utiliz|usamos\b|usiamo\b|gebruik|plaats(?:t|en)\b|używa|korzysta|wykorzyst|stosuj)\w*.{0,30}\b(?:cookies?\b|ciastecz)|\b(?:sito|site|sitio|web|website|página)\b.{0,12}\busa\b.{0,20}\bcookies?\b|"
                    r"\bcookie-?(?:einstellung|richtlinie|hinweis|instelling|beleid)|\b(?:gestion|politique|política|configuración|definições|configurações|uso|utilização) (?:des?|dos) cookies\b|\b(?:informativa|uso) (?:sui|dei) cookie|\b(?:polityk\w*|ustawienia) (?:plików )?cookie|"
                    r"\bdatenschutz-?einstellung|\b(?:ihre|deine) privatsphäre|\bvotre (?:vie privée|consentement)|\b(?:tu|su) privacidad\b|\b(?:tua|sua|uw|je|jouw) privacy\b|\bsua privacidade\b|\btwoj\w+ prywatno|"
                    # the sentence that the advertisers' own rules ask for
                    r"\b(?:store|speichern|stock\w+|almacen\w+|archivi\w+|opslaan|przechow\w+|armazen\w+) (?:and|und|et|y|e|en|i)/(?:or|oder|ou|u?o|of|lub) |\b(?:we and our|wir und unsere|nous et nos|nosotros y nuestros|noi e i nostri|wij en onze|my i nasi|nós e os nossos) (?:\d+ )?(?:partner|partenaire|vendor|socios|parceiros)(?=.{0,200}(?:stor|access|process|cookie|devi[cz]|gerät|informa|\bdat[aoei]|\bdaten|donnée|\bdane|urządz|traceu|track|consent|speicher|stock|almacen|archivi|opslaan|slaan|przechow|armazen))|"      # "We and our partners invite you" is none
                    r"(?:cookies?|クッキー)\s{0,3}(?:（[^）]{0,60}）|\([^)]{0,60}\))?\s{0,3}(?:を.{0,6}(?:使用|利用)|の\s*(?:使用|利用|設定)|設定|ポリシー)|プライバシー設定", re.I)
ONLY = r"(?:strictly |technically )?(?:necessary|essential|required|needed|functional)"
# "Allow essential and optional cookies" is a yes to all of them. What may follow a no is another needed kind, or that it goes on
MORE = r"(?!.*(?:\band\b|\bplus\b|[&+,/])(?!\s*(?:and |the |strictly |technically )*(?:necessary|essential|required|needed|functional|similar|close|continue|proceed|save|dismiss|hide|exit|leave|go|don['\u2019]?t|do not|please|reject|refuse|decline|deny|no)\b))"
# The same in the other languages, wherever in the label the two words stand: "Accetta solo i necessari", "Cookies nécessaires uniquement"
# "Accept only necessary and analytics" is more than the necessary ones
BARE = r"(?!.*(?:anal[yií]|anály|statisti|estad[ií]st|estatíst|statysty|marketing|werb(?:e|ung)|publici|pubblici|reklam|advert|performance|leistung|personali[sz]|統計|分析|広告))"
JUST = BARE + r"(?!.*\b(?:nicht|non|not|niet|nie|no|não|pas)\b)(?=.*\b(?:nur|ausschließlich|lediglich|uniquement|seulement|solo|sólo|solamente|soltanto|únicamente|alleen|enkel|uitsluitend|tylko|wyłącznie|apenas|somente|só)\b)" \
       r"(?=.*\b(?:technisch|notwendig|erforderlich|essen[czt]i|esencia|funktional|nécessaire|obligatoire|fonctionnel|techni|técnic|tecnic|necesar|necess[aá]r|funzional|noodzakelijk|functione|niezbędn|wymagan|konieczn|obrigatóri|funcional))"
ALL = r"(?!.*\b(?:all|everything|alles?|tous|tout(?:es)?|tod[oa]s?|tutt[oie]|tudo|wszystk\w+)\b)"
AGREE = r"accept|allow|agree|akzept|zustimm|zulassen|erlaub|autoris|acept|permit|accett|consent|toestaan|akceptuj|zezw|aceit|同意|許可|受け入れ"
AGREES = re.compile(rf"\W*(?:(?:yes|ja|oui|sí|sì|tak|sim),? )?(?:i |ik |ich |je )?(?:za)?(?:{AGREE})", re.I)          # "Accetta solo i necessari" says yes to something, as "Accept only necessary" does
# In this order: "Accept selected" saves a choice, "Accept only necessary" is a no.
KINDS = [(kind, re.compile(rf"\A(?:{rule})", re.I)) for kind, rule in (        # each only at the beginning: a long text is not looked through from every word on
    ("save", ALL + r"(?:save\b|confirm\b|(?:accept|allow|use) (?:my |the )?(?:selected|selection|choices)|allow selection|(?:meine )?auswahl|ausgewählte|(?:einstellungen |präferenzen )?speichern|enregistrer|(?:accepter|autoriser) la sélection|(?:confirmer|valider) (?:mes|la|ma) |"
             r"guardar|(?:aceptar|permitir) (?:la )?selec|confirmar (?:mis|as|minhas|la) |salva[r]?\b|(?:accetta(?:re)?|consenti) (?:la )?sele[zc]ion|conferma (?:le|la) |(?:\w+ )?opslaan|(?:selectie|geselecteerde) (?:toestaan|accepteren)|(?:mijn )?keuzes? bevestigen|"
             r"zapisz|(?:zaakceptuj|akceptuj|zezwól na) (?:wybór|wybrane)|(?:aceitar|permitir) sele|(?:設定|選択)(?:内容)?を保存|保存(?:する)?$|選択したもの)"),
    ("no", rf"(?:i )?(?:reject|decline|refuse|deny|disagree)\b|opt out|no,? thanks?\b|no$|(?:i )?(?:do not|don't) (?:accept|allow|agree|consent|sell)|continue without(?:$| (?:accept|agree|allow|consent|cookies|tracking))|{BARE}(?:(?:continue |proceed )?(?:with )?(?:use |accept |allow |keep )?only (?:use |accept |allow |keep )?(?:the )?{ONLY}{MORE}|"
           rf"(?:use|accept|allow) {ONLY}{MORE}|{ONLY}(?: cookies)? only)|{JUST}|{BARE}(?:nur (?:notwendige|erforderliche|essen[zt]ielle|technisch)|solo (?:necesari|las necesari|necessar))|"
           r"(?:nein|non|nee|nie|não|no),? (?:danke|merci|bedankt|dank je|dziękuję|obrigad[oa]|gracias|grazie)\W*$|"
           r"(?:alle[sn]? |optionale[ns]? )?(?:cookies )?ablehnen|ich lehne ab|verweigern|nicht (?:zustimmen|einverstanden|akzeptieren)|(?:weiter |fortfahren )?ohne (?:zu )?(?:einwillig|zustimm|akzept|annahme)|"
           r"(?:je |tout |tous )?(?:refuse|rejete)|interdire tous|(?:continuer|fermer) sans (?:accept|consent)|rechazar|denegar|descartar todas|no acept|(?:continuar|seguir) sin (?:acept|consent)|"
           r"rifiut|nega(?:re)?(?: tutt[oi])?$|(?:continuar?e?|chiudi|prosegui) senza (?:accett|consen)|non (?:accett|acconsent)|(?:ik |alles |alle )?(?:cookies )?(?:weiger|afwijzen)|niet (?:akkoord|accepteren)|(?:doorgaan|verder|ga verder) zonder (?:te )?(?:accept|toestem|akkoord)|"
           r"rejeit|recus|negar\b|não (?:aceit|concord|consent)|(?:continuar|prosseguir) sem (?:aceit|consent)|odrzu|odmow|odmawiam|nie (?:zgadzam|wyrażam zgody|akceptuj)|kontynuuj bez (?:akcept|zgod|wyraż)|"
           r"(?:(?:すべて|全て|全部)(?:の)?\s*)?(?:(?:cookies?|クッキー)\s*を\s*)?(?:すべて|全て)?拒否(?:する|します)?$|(?:同意|許可)し(?:ない|ません)$|(?:必須|必要).{0,14}のみ"),
    ("more", rf"(?!.*(?:{AGREE}))(?:(?:cookies? |privacy |manage |more |show |view |change |your )*(?:manage|settings|preferences|options|choices|customi[sz]e|purposes|details)\b|(?!accept|allow)(?:let me choose|lassen sie mich wählen|laissez-moi choisir|quiero elegir|laat me kiezen|deixe-me escolher)|"
             r"(?:cookie-|individuelle )?(?:datenschutz)?einstellungen|(?:mehr|weitere) (?:optionen|einstellungen)|anpassen|details (?:zeigen|anzeigen|tonen)|personnaliser|param[èée]tr|préférences|gérer (?:mes|les|vos) |en savoir plus et |configur|gestionar|gestisci|gerir|gerenciar|ajustes|personali[sz]|prefer[eê]n[cz]|"
             r"(?:más|mais) opç?c?iones|mais opções|più opzioni|mostrar detalles|mostrar detalhes|mostra dettagli|impostazioni|scopri di più e |defini(?:ções|r) |(?:cookie-)?instellingen|(?:mijn )?voorkeuren|aanpassen|zelf instellen|meer opties|"
             r"ustawienia|dostosuj|zarządzaj|pokaż szczegóły|więcej opcji|(?:(?:cookies?|クッキー|プライバシー)\s*(?:の\s*)?|詳細)?設定(?:を(?:管理|変更)(?:する)?)?$|カスタマイズ)"),
    ("yes", r"(?:yes,? )?(?:i )?(?:accept|allow|agree|consent|got it|ok|okay|understand|enable all)\b|that's ok|continue with (?:all|recommended) cookies|(?:alle[sn]?(?: cookies)? |cookies |ich )?(?:akzeptier|zulassen|zustimmen|stimme zu|annehmen|erlauben)|einverstanden|verstanden|das ist ok|"
            r"(?:oui,? )?(?:tout |j')?(?:accepte|autoriser)|d'accord|j'ai compris|(?:sí,? )?acept|permitir|(?:estoy )?de acuerdo|entendido|accett|consenti\b|acconsent|ho capito|va bene|(?:ja,? )?(?:ik )?(?:alles |alle )?(?:cookies )?(?:accept|toestaan)|(?:ik ga )?akkoord|begrepen|"
            r"aceit|concord|entendi|prosseguir|(?:za)?akceptuj|zezwól|(?:nie )?zgadzam się|wyrażam zgodę|rozumiem|przejdź do serwisu|(?:(?:すべて|全て)(?:の)?\s*)?(?:(?:cookies?|クッキー)\s*を\s*)?(?:すべて|全て)?(?:同意|許可|受け入れ|承諾)|了解"),
    ("close", r"(?:close|dismiss|x|[\u00d7\u2715\u2716]|schlie\u00dfen|fermer|cerrar|chiudi|sluiten)(?:$| (?:this |the )?(?:banner|notice|dialog|message|cookie))|(?:sluit|zamknij|fechar|閉じる)$"))]
# "Reject and subscribe", "Ablehnen und abonnieren": the no of a page that wants money for it is none that can be pressed for him. "Decline invitation" is a no to something else
# What a no may consist of. "Ablehnen mit PUR" and "Reject and become a member" have a word that is not here, so they are left to him
PLAIN = re.compile(r"""reject\w{0,3}|rest|others?|declin\w{1,3}|refus\w{0,4}|den(?:y|ying)|disagree|opt|out|no|non|not|none|don|do|t|thanks?|thank|you|i|we|accept\w{0,4}|allow\w{0,3}|agree\w{0,3}|consent\w{0,3}|sell|share|use|keep|continu\w{0,3}|proceed|with|without|only|just|strictly|technical(?:ly)?|necessary|essentials?|required|needed|functional|
    optional|unnecessary|additional|similar|all|any|everything|them|these|those|this|the|my|our|your|and|or|of|to|for|from|personal|data|information|info|cookies?|tracking|trackers?|technolog\w+|purposes|vendors|partners|close|save|dismiss|hide|exit|leave|go|on|please|site|website|page|banner|notice|
    ich|lehne|ab|ablehnen|ablehnung|verweiger\w+|nein|danke|nicht|kein\w?|zustimm\w+|einverstanden|akzept\w+|annahme|annehmen|einwillig\w+|weiter|fortfahren|fahren|ohne|zu|mit|nur|ausschließlich|lediglich|technisch\w*|notwendig\w*|erforderlich\w*|essen[sz]iell\w*|funktional\w*|optional\w*|alle[ns]?|die|den|das|der|diese|und|oder|
    verwenden|zulassen|erlauben|schließen|speichern|bitte|auswahl|
    je|tu|vous|nous|n|l|d|j|s|y|ne|pas|point|merci|refuz\w*|rejet\w+|interdire|tous|tout|toutes?|les?|la|des?|du|et|ou|sans|avec|en|fermer|enregistrer|poursuivre|uniquement|seulement|que|nécessaires?|essentiel\w*|obligatoires?|fonctionnel\w*|techniques?|facultatifs?|optionnels?|autoris\w+|utiliser|consent\w+|donner|
    rechaz\w+|deneg\w+|descartar|gracias|acept\w+|continuar|seguir|navegando|sin|con|solo|sólo|solamente|soltanto|únicamente|esencia\w+|necesari\w+|funcional\w*|técnic\w+|tecnic\w+|opcional\w*|opciona\w+|obligatori\w+|permitir|tod[oa]s?|tudo|l[oa]s?|el|él|mi|mis|usar|cerrar|guardar|
    rifiut\w+|neg[ao]|negar\w?|grazie|accett\w+|acconsent\w+|chiud\w+|proseg\w+|continua\w*|senza|necessari\w?|essenzial\w+|funzional\w+|opzional\w+|obbligator\w+|tutt[oie]|gli|i|il|le|e|ed|o|di|del|dei|usa\w*|salva\w*|
    weiger\w*|afwijzen|nee|niet|geen|bedankt|dank|akkoord|accepteer|accepteren|toestaan|toestemming|toestemmen|doorgaan|ga|verder|zonder|met|te|alleen|enkel|uitsluitend|noodzakelijk\w*|functione\w+|technisch\w*|optionele|vereiste|alles|de|het|een|en|of|ik|wij|gebruiken|sluiten|opslaan|
    odrzu\w+|odmow\w*|odmawiam|nie|dziękuję|zgadzam|zgody|zgodę|się|wyrażam|wyraża\w+|akcept\w+|zaakcept\w+|zezw\w+|kontynuuj\w*|przejdź|bez|tylko|wyłącznie|niezbędn\w+|wymagan\w+|konieczn\w+|techniczn\w+|funkcjonaln\w+|opcjonaln\w+|wszystk\w+|plik\w*|ciastecz\w+|na|z|do|zamknij|zapisz|
    rejeit\w+|recus\w+|não|nao|obrigad[oa]|aceit\w+|concord\w+|consinto|prosseguir|sem|com|apenas|somente|só|necessári\w+|essencia\w+|obrigatóri\w+|os|as|a|da|dos|das|um|fechar|salvar""".replace("\n    ", ""))
KANA = re.compile(r"(?:cookies?|クッキー|すべて|全て|全部|同意|許可|拒否|必須|必要|受け入れ|承諾|使用|利用|追加|任意|続行|続け|閉じ|保存|[なのをみるはがでてとしせずもまいうすんた])+")
COSTS = re.compile(r"[€£$¥]|\b(?:pay(?:ing|ment)?|paid|buy|purchase|order|sign (?:up|in)|log ?in|register|premium|abo|paga|kup|koop|kopen|assin\w+|zł)\b|subscri|abonn|abbona|(?:be)?zahlen|kaufen|payer|achet|suscri|pagar|compr(?:ar|e\b)|acquist|betal|subskry|(?:za)?płać|kupuj|購読|購入|支払|invit|einladung|uitnodig|zaprosz|convite|招待|\b(?:offer|request|call|meeting|changes|friend|anfrage|demande|solicitud|richiesta)\b", re.I)
CLOSE = re.compile(r"(?:close|dismiss|x|[\u00d7\u2715\u2716]|no,? (?:thanks?|thank you)(?:[,.!:\u2013\u2014-]+ ?i\b(?!.*\b(?:cancel|unsub|delet|remov|clos|leav|end|stop|quit|downgrad|continu|proceed|finish|complet|order|buy|check|confirm|agree|accept|allow|submit|send|sign|join)\w*)[^?]*)?|not (?:now|today|interested)|maybe later|later|remind me later|skip(?: for now| this)?|continue reading|i'm not interested|"
                   r"close (?:this |the )?(?:dialog|popup|pop-up|modal|window|banner|ad|overlay|message)|schließen|nein,? danke|(?:jetzt nicht|nicht jetzt)|fermer|non,? merci|pas maintenant|plus tard|cerrar|no,? gracias|ahora no|más tarde|chiudi|no,? grazie|non ora|più tardi|"
                   r"sluit(?:en)?|nee,? (?:bedankt|dank je)|niet nu|zamknij|nie,? dziękuję|nie teraz|fechar|não,? obrigad[oa]|agora não|mais tarde|閉じる|後で|今はしない)[.!]?", re.I)
# A box that asks about something of his own: a draft, a file, a payment. Closing it answers for him, so it is left to him. "Cancel your subscription at any time" and "Book your free session" stand in letters to subscribe to
HIS_OWN = re.compile(r"\bdiscard|\bunsaved\b|\b(?:your|save(?: as)?|a) draft\b|\bsave (?:your |the |these )?(?:changes|work|file|document|edits)\b|\b(?:not be|not been|aren't|haven't been) saved\b|\bbe lost\b|\bleave (?:this |the )?(?:site|page|meeting|call|without saving)|\bare you sure\b(?! you (?:don't|do not) want (?!to\b))|\b(?:delete|remove|erase)\b[^.!?]{0,60}\?|"
                     r"\bcancel (?:your |this |the )?(?:\w+ )?(?:subscription|membership|order|booking|reservation|upload|download|plan|trip|payment|appointment|meeting)\b(?![^.!?]{0,25}\b(?:any ?time|at any|whenever)\b)|\b(?:continue|resume|extend|keep) (?:your|the) (?:\w+ )?session\b|\b(?:your|the) (?:\w+ )?session\b(?=[^.!?]{0,40}\b(?:expir|end(?:s|ed|ing)?\b|timed|times? ?out|about to|clos|over\b|inactiv|lost|disconnect|signed|logged))|\b(?:upload|download|transfer|payment)\w* (?:is )?in progress|\buploading\b|\byour payment\b|\bthe payment (?:is|was|has|will|could|did)\b|\bpayment (?:method|details|failed|was)|\bconfirm (?:your |the |this )?(?:order|booking|purchase|payment|transfer|reservation)|"
                     r"verwerfen|\bentwurf\b|nicht gespeichert|ungespeichert|(?:löschen|abbrechen|verlassen) ?\?|\b(?:ihre|deine) zahlung|\bbrouillon\b|non enregistré|\b(?:supprimer|quitter|annuler)\b[^.!?]{0,60}\?|\bvotre paiement|\bborrador\b|sin guardar|\b(?:eliminar|descartar|cancelar|excluir|apagar)\b[^.!?]{0,60}\?|\b(?:su|tu) pago\b|"
                     r"\bbozza\b|non salvat|\b(?:eliminare|scartare|annullare)\b[^.!?]{0,60}\?|\b(?:tuo|suo) pagamento|niet opgeslagen|(?:verwijderen|weggooien|annuleren) ?\?|\b(?:uw|je) betaling|wersj\w+ robocz|niezapisan|\b(?:usunąć|odrzucić|anulować)\b[^.!?]{0,60}\?|\brascunho\b|não (?:foram )?salv|\bseu pagamento|下書き|破棄|保存されていません|(?:削除|キャンセル)しますか|お支払い", re.I)
HIS_BUTTON = re.compile(r"discard\b.{0,20}|don't save|keep editing|leave|stay|delete|erase|(?:pay|place order|continue to (?:payment|checkout))\b.{0,20}|save changes|stay (?:signed|logged) in", re.I)

WAITING = re.compile(r"(?:loading|please wait|one moment|just a (?:moment|second)|fetching|searching)\b[\w ,]{0,24}[.\u2026]*|"
                     r"(?:(?:\w+ )?(?:wird|werden) geladen|lädt|laden(?=[ .]*[.\u2026])|bitte warten|(?:einen )?(?:moment|augenblick),? bitte|chargement(?: en cours)?|(?:veuillez|merci de) patienter|un instant|cargando|un momento(?:,? por favor)?|espere(?:,? por favor)?|por favor,? espere|"
                     r"caricamento(?: in corso)?|attend(?:ere|i)(?:,? prego)?|even geduld(?: a\.?u\.?b)?|bezig met laden|(?:trwa )?(?:ładowanie|wczytywanie)|proszę czekać|carregando|a carregar|(?:por favor,? )?aguarde|(?:読み込み|ロード)中(?:です)?|(?:しばらく|少々)?お待ちください)[ .\u2026。]*", re.I)
PRESS = {"Button", "Hyperlink", "SplitButton"}
NEEDED = re.compile(r"necessary|essential|required|always (?:on|active)|notwendig|erforderlich|n[ée]cessaire|necesari|necessari", re.I)


@functools.lru_cache(4096)                      # the same page is looked at again and again
def kind(label):
    label = " ".join((label or "").replace("\u2019", "'").split())
    found = next((k for k, rule in KINDS if rule.match(label)), None) if len(label) <= 60 and not COSTS.search(label) else None
    return None if found == "no" and not only_no(label) else found


def only_no(label):
    """Is every word in this no a known one? It is pressed without asking him, and there are more ways to say that it costs money or makes him a member than any list has."""
    return all(PLAIN.fullmatch(x) or KANA.fullmatch(x) for x in re.findall(r"[^\W\d_]+|\d+", label.lower()))


# One of these stands in whatever NOTICE finds, and looking for them is much quicker: a page can have thousands of rows
HINTS = "cookie", "クッキー", "ciastecz", "gdpr", "tracking tech", "priva", "prywatn", "consentement", "datenschutz", "vie privée", "partner", "partenaire", "vendor", "socios", "parceiros", "/", "プライバシー"


def tells(words):
    low = words.lower()
    return any(x in low for x in HINTS) and bool(NOTICE.search(words))


def notice(rows, *, require=()):
    """The buttons of a cookie notice, by what they do: no, more, save, yes, close. Nothing if there is no notice.
    A notice is words about cookies with a yes or a no right beside them; a recipe is not."""
    does = {n: k for n, r in enumerate(rows) if r["role"] in PRESS and r.get("web", True) and r.get("enabled") is not False for k in [kind(r["label"])] if k}
    # Check the caller's required buttons before scanning the surrounding text
    # for each candidate. A long list may have thousands of identical buttons.
    if require and not set(require).issubset(does.values()):
        return None
    words, best = [r["label"] if r["role"] not in ("Hyperlink", "Edit") else "" for r in rows], None
    says = {}                                   # looked at once each, and only near a yes or a no
    for n, k in does.items():
        if k not in ("yes", "no", "save"):
            continue
        near = range(max(0, n - 14), min(len(rows), n + 15))
        # The button next to the words, sooner below them than above: over the notice may stand an invitation with a yes and a no of its own
        for i in near:
            if i not in says:
                says[i] = tells(words[i])
        if not any(says[i] for i in near) and not tells(" ".join(words[i] for i in near) + " " + rows[n]["label"]):         # a sentence is in pieces where a link stands in it
            continue
        far, at = min(((n - i if n >= i else 2 * (i - n)), i) for i in near if says[i]) if any(says[i] for i in near) else (99, 0)
        if best is None or far < best[0]:
            best = far, at, n, near
    if not best:
        return None
    _, at, n, near = best
    side = lambda i: i >= at
    both = {side(i) for i in near if does.get(i) == "yes"} == {True, False}
    found = {}
    for i in sorted((i for i in near if i in does), key=lambda i: (side(i) != side(n), abs(i - n))):
        if both and side(i) != side(n) and does[i] in ("yes", "no", "save"):
            continue                            # that side has a yes of its own, so its no answers something else
        found.setdefault(does[i], rows[i])
    return found
