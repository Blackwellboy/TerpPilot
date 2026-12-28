"""What lies over a web page: a cookie notice, a letter somebody wants him to subscribe to, a box that says "Loading".
Told from the words alone, so it works the same on every site and can be tested without a browser."""
import functools
import re
import unicodedata
from collections import Counter
from urllib.parse import urlsplit

import consent
from consent import AGREES, HIS_BUTTON, HIS_OWN, NOTICE, WAITING, tells          # noqa: F401  what the page looks at first, see there



def _any(text):
    """These words, one of them, as a rule. "_" stands for a space inside one."""
    return "(?:" + "|".join(text.split()).replace("_", " ") + ")"


def _made(must, *may):
    """A label that is made of these words and of nothing else, with at least one of the first kind. So "Reject all and close" is a no, and "Reject and subscribe" is not:
    one word that nobody here knows, and the button is left alone."""
    must = [_any(m) for m in must]
    return re.compile("".join(rf"(?=(?:.* )?{m} )" for m in must) + rf"(?:(?:{'|'.join([*must, *map(_any, may)])}) )+")


# Labels are compared in small letters, without accents and signs: "Refuser l'utilisation" is "refuser l utilisation". English, German, French, Spanish, Italian, Portuguese, Dutch, Polish and Swedish.
SMALL = """the of these those them to our your my i we it you this that and please button for on
    der die das den dem ich sie wir von zu und bitte le la les l des de d du je et nous el los las y e lo il i gli di ed o os as a do da het van wij en ik och jag vi w na z"""
CLOSING = "close dismiss schliessen beenden fermer quitter cerrar salir chiudi chiudere esci fechar sair sluiten afsluiten zamknij wyjdz stang avsluta"
GOING = """continue proceed enter browse browsing visit weiter weiterlesen weitersurfen fortfahren fortsetzen continuer poursuivre naviguer navigation continuar seguir navegar prosseguir avancar
    continua continuare prosegui procedi naviga navigazione doorgaan verder ga kontynuuj przejdz dalej fortsatt fortsatta vidare"""
COOKIES = "cookies? kakor ciasteczka pliki plikow trackers? technologies consent zustimmung einwilligung consentement consentimiento consenso consentimento toestemming samtycke"
EVERY = "all any everything alle alles allen allem tout tous toutes todo todos todas tutto tutti tutte tudo wszystko wszystkie wszystkich alla allt"
EXTRA = """optional
    additional
    other
    others
    (?:non|not|un)_?(?:essential|necessary|required)
    optionalen?
    zusatzlichen?
    anderen?
    nicht_(?:notwendigen?|erforderlichen?|essen[zt]iellen?)
    optionnels
    facultatifs
    autres
    non_(?:essentiels|necessaires|necessari|essenziali|tecnici)
    opcionales
    no_(?:esenciales|necesarias)
    otr[ao]s
    opzionali
    facoltativi
    altri
    opcionais
    outros
    nao_(?:essenciais|necessarios)
    optionele
    andere
    niet_(?:noodzakelijke|essentiele|functionele)
    opcjonalne
    valfria
    icke_nodvandiga"""
PURPOSES = """use data purposes? described
    verwendung daten beschriebenen zwecken utilisation donnees aux fins decrites uso datos para fines descritos l dati per finalita descritte utilizacao dados fins gebruik gegevens voor beschreven doeleinden"""
REFUSE = """reject
    decline
    refuse
    deny
    disagree
    object
    opt_out
    do_not_(?:accept|allow|agree|consent)
    ablehnen
    verweigern
    widersprechen
    lehne_(?:alles_|alle_|sie_|es_)?(?:cookies_)?ab
    nicht_(?:akzeptieren|zustimmen|einverstanden|erlauben|zulassen|einwilligen|zu)
    stimme_(?:dem_)?nicht_zu
    refuser?
    interdire
    rejeter?
    n_accepte_pas
    ne_(?:pas_accepter|consens_pas|suis_pas_d_accord)
    m_oppose
    s_opposer
    rechazar(?:l[ao]s)?
    rechazo
    denegar(?:l[ao]s)?
    no_(?:acepto|aceptar|consentir|consiento|permitir|estoy_de_acuerdo)
    rifiut(?:a|o|are)
    neg(?:a|o|are)
    non_(?:accetto|accettare|acconsento|consentire|consento|autorizzo)
    rejeit(?:ar|o)
    recus(?:ar|o)
    negar
    nao_(?:concordo|concordar|aceito|aceitar|permitir|consinto|autorizar)
    discord(?:o|ar)
    weiger(?:en)?
    afwijzen
    wijs_(?:alles_|alle_)?(?:cookies_)?af
    niet_(?:accepteren|akkoord|toestaan)
    odrzuc
    odrzucam
    odmow
    odmowa
    odmawiam
    nie_(?:zgadzam_sie|akceptuje|wyrazam_zgody|akceptuj)
    avvisa
    neka
    avboj
    avsla
    (?:acceptera|godkann|tillat)_inte
    inte_(?:acceptera|godkanna|tillata)"""
WITHOUT = r"""without_(?:accepting|agreeing|consent|consenting|cookies|accept)
    ohne_(?:zustimmung|einwilligung|einverstandnis|zuzustimmen|annehmen|akzeptieren|cookies|zu_(?:akzeptieren|zustimmen))
    sans_(?:accepter|consentir|accord|consentement|cookies)
    sin_(?:aceptar(?:las)?|consentir|consentimiento|cookies)
    senza_(?:accettare|consenso|acconsentire|consentire|cookie)
    sem_(?:aceitar|consentir|concordar|consentimento|cookies)
    zonder_(?:te_accepteren|accepteren|toestemming|akkoord|cookies)
    bez_(?:akceptacji|akceptowania|zgody|wyrazania_zgody|cookies)
    utan_(?:att_acceptera|att_godkanna|att_samtycka|samtycke|cookies)"""
ONLY = "only just nur lediglich uniquement seulement solo solamente unicamente soltanto so somente apenas alleen enkel tylko endast bara n_accepter_que ne_garder_que"
NEEDS = r"""necessary essentials? required needed (?:un)?bedingt_erforderliche[ns]? notwendig\w* erforderliche?[ns]? essen[zt]ielle?[ns]?
    necessaires? essentiels? essentielles? obligatoires? techniques? necesari[ao]s? esencial(?:es)? tecnic[ao]s? obligatorias imprescindibles
    necessari[oa]? essenziali tecnici obbligatori necessari[oa]s essenciais obrigatorios noodzakelijke? essentiele niezbedne konieczne wymagane nodvandiga"""
WORKS = "functional funktionale?[ns]? fonctionnels? funcionales funzionali functionele"        # as good as needed after "only", but as a switch it can go
STRICTLY = "no nein nee nej strictly technically absolutely unbedingt technisch strikt strictement techniquement estrictamente tecnicamente strettamente estritamente absoluut scisle absolut with mit avec con com met med"
TAKE = """accept allow use keep enable agree akzeptieren zulassen erlauben verwenden nutzen annehmen zustimmen accepter autoriser utiliser garder conserver aceptar permitir usar utilizar mantener accetta accettare consenti usa utilizza mantieni
    aceitar manter accepteer accepteren toestaan gebruik gebruiken akceptuj zaakceptuj zezwol uzywaj acceptera tillat godkann anvand"""
CHOSEN = """selected selection choices? auswahl ausgewahlten? selectionnee?s? seleccion seleccionad[ao]s selezionat[ie] selezione selecao selecionad[ao]s selectie geselecteerde wybor wybrane zaznaczone urval valda"""
KEEP = """save confirm submit apply update speichern bestatigen ubernehmen enregistrer confirmer valider sauvegarder guardar confirmar salva salvare conferma confermare salvar gravar opslaan bevestigen bewaren zapisz potwierdz spara bekrafta"""
MINE = """my current choose settings preferences privacy exit now meine[nr]? aktuelle einstellungen praferenzen verlassen mes mon ma choix preferences parametres mis preferencias ajustes configuracion opciones mie mia scelte scelta preferenze impostazioni
    minhas minha escolhas escolha definicoes configuracoes mijn keuzes? voorkeuren instellingen moje wybory ustawienia preferencje mina mitt val installningar preferenser"""
SETTINGS = r"""manage
    settings
    preferences
    options
    choices
    customi[sz]e
    personali[sz]e
    configure
    let_me_(?:choose|decide)
    choose_(?:my_)?cookies
    (?:show|view|see)_(?:details|purposes)
    do_not_sell(?:_or_share)?
    \w*einstellungen
    anpassen
    einstellen
    \w*optionen
    konfigurieren
    praferenzen
    verwalten
    individuell
    details_(?:an)?zeigen
    zwecke_anzeigen
    wahlen
    parametres
    parametrer
    parametrage
    personnaliser
    preferences
    gerer
    configurer
    choisir
    choisis
    reglages
    (?:voir|afficher)_les_(?:details|finalites|objectifs)
    configurar
    ajustar
    configuracion
    opciones
    personalizar
    gestionar
    administrar
    preferencias
    ajustes
    elegir
    mostrar_(?:detalles|propositos|detalhes|finalidades)
    impostazioni
    personalizza
    opzioni
    gestisci
    preferenze
    configura
    scegliere
    mostra_(?:dettagli|finalita)
    definicoes
    configuracoes
    customizar
    opcoes
    gerir
    gerenciar
    escolher
    \w*instellingen
    aanpassen
    opties
    beheer
    beheren
    voorkeuren
    details_tonen
    toon_details
    zelf_instellen
    ustawien
    kiezen
    ustawienia
    opcj[ei]
    dostosuj
    zarzadzaj
    preferencje
    pokaz_szczegoly
    \w*installningar
    anpassa
    alternativ
    hantera
    preferenser
    visa_detaljer
    valja"""
ABOUT = """no learn take me more advanced individual individuelle change view show see open set edit adjust review update go privacy ads? data personal information or reject decline refuse
    weitere mehr detaillierte anzeigen ansehen andern offnen oder ablehnen datenschutz privatsphare auswahl lassen mich zur nein plus voir afficher modifier definir mes vos votre choix ou refuser confidentialite laissez moi
    mas ver cambiar mis sus tus rechazar privacidad dejame abrir otras piu altre visualizza vedi mostra dei sui sulla modifica cambia mie tue scelt[ae] rifiuta imposta fammi mais alterar minhas suas escolhas rejeitar privacidade deixe me definir outras
    meer bekijk bekijken wijzigen mijn weigeren laat mij zelf przejdz do wiecej zaawansowane prywatnosci zobacz zmien moje opcjami ustawieniami fler visa andra mina lat mig"""
FURTHER = re.compile("(?:" + _any("""more
    (?:learn|find_out)_more(?:_about_(?:cookies|this))?
    more_info(?:rmation)?
    mehr(?:_erfahren|_informationen|_infos?)?
    weitere_informationen
    en_savoir_plus
    plus_d_informations
    (?:mas|piu|maggiori|mais)_informa(?:cion|zioni|coes)
    saber_ma(?:s|is)
    scopri_di_piu
    meer_(?:informatie|weten)
    dowiedz_sie_wiecej
    wiecej(?:_informacji)?
    las_mer
    mer_information""") + ") ")        # on some notices this is the only way to the settings, on others it only explains
YES = re.compile(r"\b(?:accept|accepting|allow|agree|consent|got it|ok|okay|understood|understand|enable all|fine|happy|akzeptieren|akzeptiere|zustimmen|stimme|einverstanden|zulassen|erlauben|annehmen|verstanden|einwilligen|in ordnung|accepte|accepter|autoriser|d accord|compris|c est bon|"
                 r"acepto|aceptar\w*|permitir\w*|de acuerdo|entendido|consentir|accetta|accetto|accettare|consenti|acconsento|ho capito|va bene|aceitar|aceito|concordo|concordar|entendi|percebi|accepteren|accepteer|akkoord|toestaan|begrepen|zaakceptuj|akceptuj\w*|zgadzam|zezwol|rozumiem|"
                 r"acceptera|godkann|tillat|jag forstar)\b")
NOT_YES = re.compile(r"\b(?:not|do not|without|only|nicht|ohne|nur|pas|sans|sin|senza|non|nao|sem|niet|zonder|alleen|nie|bez|inte|utan|reject|refuse|refuser|ablehnen)\b")
SOFT = re.compile(r"(?:no|nope|nein|non|nao|nee|nie|nej)(?: (?:thanks?|thank you|danke|merci|gracias|grazie|obrigad[oa]|bedankt|dank je|dziekuje|tack))? ")        # said to anything, so only with a yes to cookies beside it
# In this order: "Accept selected" saves a choice, "Accept only necessary" is a no.
RULES = [("no", _made([REFUSE], SMALL, CLOSING, GOING, COOKIES, EVERY, EXTRA, PURPOSES)), ("no", _made([WITHOUT, GOING], SMALL, CLOSING)), ("no", _made([ONLY, NEEDS + " " + WORKS], SMALL, CLOSING, GOING, COOKIES, STRICTLY, TAKE)), ("no", _made([TAKE + " with mit avec con com met med", NEEDS], SMALL, CLOSING, GOING, COOKIES, STRICTLY, WORKS)),
         ("save", _made([TAKE, CHOSEN], SMALL, CLOSING, GOING, COOKIES, MINE)), ("save", _made([KEEP], SMALL, CLOSING, GOING, COOKIES, CHOSEN, MINE)),
         ("more", re.compile(rf"(?!(?:.* )?{_any(CLOSING)} )" + _made([SETTINGS], SMALL, COOKIES, ABOUT).pattern)), ("more", FURTHER)]
HALF = re.compile(r"(?:submit|apply|update|object|consent|choices|kiezen|valja|valider) ")       # alone these say too little
SORTS = re.compile(r"\b(?:analytics|analytical|analyse|statistics|marketing|advertising|statistik|werbe|statistiques?|publicitaires|estadisticas|analiticas|statistici|analitici|estatisticas|analytische)\b ?")        # one sort of cookie, not all
CROSS = re.compile(r"[x\u00d7\u2715\u2716\u2573\u2a2f\u2717\u274c\u274e\U0001f5d9\s\ufe0e\ufe0f]+", re.I)
BOXED = r"""(?:this|the|la|le|ce|cette|el|esta|este|il|questa|questo|a|o|dit|deze|dialo[og]\w*|di|de|do|da|boite|dialogo|pop ?up|modale?|module|window|banner|bandeau|banniere|ad|overlay|message|messenger|chat|widget|form|notice|survey|prompt|button|icon|esc|notifications?|newsletter|box|app|cookie|cookies|\d|
    |preference cent(?:er|re)|preferences|cookieyes|fenster|hinweis|meldung|anzeige|umfrage|fenetre|publicite|ventana|aviso|mensaje|anuncio|encuesta|finestra|avviso|messaggio|annuncio|janela|mensagem|venster|melding|okno|komunikat|fonster|dialogruta|meddelande)""".replace("\n    ", "")
SHUT = re.compile(rf"(?:{BOXED} )*(?:close|dismiss|schliessen|fermer|cerrar|chiudi|chiudere|fechar|sluiten|zamknij|stang)(?: {BOXED})* ")
LATER = re.compile("(?:" + _any(r"""no_(?:thanks?|thank_you)
    not_(?:now|today|yet|interested)
    (?:i_m_|i_am_)not_interested
    (?:maybe_|perhaps_)?later
    (?:remind|ask)_me_later
    skip(?:_for_now|_this)?
    (?:continue|keep)_reading
    (?:continue|stay)_(?:in|on|with)_(?:the_|my_|this_)?(?:mobile_)?(?:browser|web|website|site)
    use_(?:the_)?(?:web|browser|mobile)_(?:version|site)
    nein_danke
    nicht_jetzt
    jetzt_nicht
    (?:vielleicht_)?spater(?:_erinnern)?
    kein_interesse
    nicht_interessiert
    uberspringen
    im_browser_(?:fortfahren|bleiben|weiterlesen|weiter)
    non_merci
    pas_maintenant
    (?:peut_etre_)?plus_tard
    pas_interesse
    (?:continuer|rester)_(?:sur|dans)_(?:le|la)_(?:web|navigateur|site|version_web)
    no_gracias
    ahora_no
    (?:quizas?_|tal_vez_)?mas_tarde
    no_me_interesa
    (?:continuar|seguir)_en_(?:el_navegador|la_web)
    no_grazie
    non_ora
    (?:magari_|forse_)?piu_tardi
    non_mi_interessa
    continua_(?:nel|sul)_(?:browser|web|sito)
    nao_obrigad[oa]
    agora_nao
    (?:talvez_)?mais_tarde
    continuar_no_(?:navegador|site)
    nee_(?:bedankt|dank_je)
    niet_nu
    misschien_later
    geen_interesse
    doorgaan_in_(?:de_)?browser
    nie_dziekuje
    nie_teraz
    (?:moze_)?pozniej
    nej_tack
    inte_nu
    (?:kanske_)?senare""") + ") ")
# "No thanks, I like paying full price" is a no. "No thanks, I still want to cancel" does something
DOES = r"(?!.*\b(?:cancel|unsub|delet|remov|clos|leav|end|stop|quit|downgrad|continu|proceed|finish|complet|order|buy|check|confirm|agree|accept|allow|submit|send|sign|join|charg|unlock|upgrad|start|month|annual|year|trial)\w*|\bgive me\b)[^?]*"
REMARK = re.compile(rf"no,? (?:thanks?|thank you)[,.!:\u2013\u2014-]+ ?i\b{DOES}|no[,.!]? i(?:'d rather| would rather| prefer| hate| like| love| (?:don't|do not) (?:want|need|like)(?! to\b)|'ll (?:pay|pass)\b){DOES}|i(?: hate| (?:don't|do not) (?:want|need)(?! to\b)|'ll pay full){DOES}", re.I)
# what a notice says. Cookies alone are not enough: a recipe has them too
TOLD = re.compile(r"\buses? (?:\w+ ){0,4}cookies\b|\b(?:verwend\w+|nutz\w+|utilis\w+|utiliza\w*|usa\w*|utilizziamo|usiamo|gebruik\w*|uzywa\w*|anvander) (?:des |les |las |los |os |i |de |plikow )?cookies?\b|\b(?:accept\w*|reject\w*|refus\w*|aceptar|rechazar|accettare|aceitar) (?:the |les |las |i |os |all |our |tous les )?cookies?\b|\bcookies? (?:policy|notice|settings|preferences|consent|choices|banner|identifiers)\b|\bcookies on (?:this|our)\b|\b(?:value|respect|about) your privacy\b|\byour privacy (?:is|matters|choices)\b|\bprivacy (?:settings|preferences?|choices)\b|"
                  r"\bconsent (?:preferences|settings|choices)\b|\bmanage (?:\w+ )?consent\b|\b(?:withdraw|revoke|change|give) (?:or \w+ )?(?:your |my )?consent\b|\baccess information on a device\b|\bservices (?:that )?we (?:would|d) like to use\b|\bcookies nutz\w+|"
                  r"\bdatenschutz ?(?:einstellungen|praferenz\w*)|\bprivatsphare(?: |$)|\beinwilligungs\w+|\bzustimmung (?:verwalten|\w+ (?:\w+ )?(?:andern|widerrufen))|\bdienste die wir (?:\w+ ){0,4}nutzen|\brespect\w* (?:de )?(?:votre|la) vie privee|\b(?:preferences|gerer) (?:\w+ ){0,3}consentement|\bparametres de confidentialite|"
                  r"\bretirer votre consentement|\b(?:preferencias|gestionar|gerir|configuracion|centro|definicoes|preferencia) (?:\w+ ){0,3}(?:consentimiento|consentimento|privacidade?)\b|\b(?:tu|su|sua) privacidade?\b|\bretirar su consentimiento|\b(?:preferenze|gestisci|impostazioni|rispett\w+) (?:\w+ ){0,3}(?:consenso|privacy)|"
                  r"\btoestemming beheren|\bbeheer toestemming|\bprivacy ?instellingen")
COOKIE = re.compile(r"\b(?:cookies?|kakor|ciastecz\w+|track\w*|traceurs|suivi|seguimiento|websitetracking\w*|tag|personal data|personenbezogene\w*|donnees personnelles|datos personales|dati personali|dados pessoais|persoonsgegevens|danych osobowych|enhetsidentifierare)\b")
WEB = re.compile(r"\b(?:\w*sites?|web\w*|seite|sito|strona|witryn\w+|browser|browsing|navigat\w+|navega\w+|navigazione|experiences?|devices?|gerat\w*|appareils?|dispositivo|apparaat|urzadzeni\w+|enhet|partner\w*|partenaires|socios|parceiros|privacy|gdpr|dsgvo|consent\w*|einwilligung|zustimmung|ads|advertis\w+|anzeigen|werbung|"
                 r"publicites?|publicidad\w*|annunci|anuncios|reklam\w*|annonser\w*|analy\w+|traffic|visit|similar technolog\w+|technolog\w+|servi[cz]\w+|preferences|data|marketing)\b")
# "by closing this you agree": then a cross is a yes. In Italy the same words often say that he goes on without
ONLY_THESE = re.compile(rf"\b{_any(COOKIES)}\b")          # a lone "Save" may stand under his own settings, which speak of personal data as well
BY_CLOSING = re.compile(r"\b(?:by|if you|on) (?:clos\w+|dismiss\w+)|\bclosing (?:this|the|it)\b|\b(?:durch|mit) (?:das |dem )?schliessen|\ben fermant\b|\bal cerrar\b|\bchiudendo\b|\bao fechar\b|\bdoor (?:\w+ ){0,4}te sluiten")
BUT = re.compile(r"\b(?:without|reject\w*|declin\w*|refus\w*|ohne|ablehn\w*|sans|sin|senza|sem|rifiut\w*|rechaz\w*|zonder)\b")
INTEREST = re.compile(r"\blegitimate interests?\b|\bberechtigte[sn]? interessen?\b|\binterets? legitimes?\b|\binteres(?:es)? legitimos?\b|\binteress[ei] legittim[oi]\b|\blegittim[oi] interess[ei]\b|\binteresses? legitimos?\b|\bgerechtvaardigde? belang\w*\b|\buzasadnion\w+ interes\w*\b|\bberattigat intresse\b")
PRESS = {"Button", "Hyperlink", "SplitButton"}
SWITCH = {"Button", "CheckBox"}
NEEDED = re.compile(rf"\b(?:{'|'.join(NEEDS.split())}|always (?:on|active)|immer aktiv|toujours actifs?|siempre activ[ao]s?|sempre ativ[oa]s?|sempre attiv[oi]|altijd actief|zawsze aktywne|alltid aktiva)\b".replace("_", " "))
NOT_NEEDED = re.compile(r"\b(?:non|not|un(?!bedingt)\w*|nicht|pas|no|nao|niet|icke|inte) (?:\w+ )?(?:necess|essen|requir|need|notwend|erford|neces|esenc|noodz|nodv)\w*|\b(?:advert|market|analy|statist|personali|social|werb|publici|pubblic|reklam)\w*")
PAID = re.compile(r"(?=.*\b(?:reject|decline|refuse|without|ablehnen|ohne|refuser|sans|rechazar|sin|rifiuta|senza|rejeitar|recusar|sem|weigeren|zonder)\b).*(?:[$\u20ac\u00a3]|\b(?:pay|subscri\w+|purchase|abo|pur|abonn\w+|abschliessen|payer|suscri\w+|pagar|paga|abbona\w+|assina\w*|betalen)\b)")
AGE = re.compile(r"\b(?:are you|confirm (?:that )?you are|you must be|verify your) (?:\w+ ){0,3}(?:1[68]|21|age|legal)\b|\b(?:sind sie|bist du) (?:\w+ )?(?:1[68]|21)\b|\bavez vous (?:\w+ )?(?:18|21) ans|\b(?:eres|es usted) mayor de edad|\bmayor(?:es)? de 18|\b(?:hai|ha) (?:\w+ ){0,2}18 anni|\btem (?:\w+ ){0,3}18 anos|\bage verification\b")
PUSH = re.compile(r"\b(?:notifications?|benachrichtigung\w*|notificaciones|notifiche|notificacoes|meldingen|powiadomien\w*|aviseringar|push|updates and offers)\b")
OFFERS = re.compile(r"(?:allow|subscribe|ok|yes|erlauben|aktivieren|autoriser|activer|permitir|aceptar|consenti|toestaan|zezwol|tillat)\b")
TURNS = re.compile(r"(?:cancel|block|never|deny|do not allow|no|abbrechen|blockieren|nicht erlauben|refuser|bloquer|annuler|cancelar|bloquear|no permitir|annulla|blocca|weigeren|annuleren) ")
SEARCH = re.compile(r"\b(?:search|such\w*|recherch\w*|busca\w*|busqueda|cerca|ricerca|pesquisa\w*|procurar|zoek\w*|szukaj|sok)\b")


@functools.lru_cache(8192)
def plain(label):
    """In small letters, without accents and signs, one space behind each word."""
    text = re.sub(r"n['\u2019]t\b", " not", str(label or "").replace("\u00ad", "").casefold())
    text = "".join(c for c in unicodedata.normalize("NFKD", text.replace("\u0142", "l").replace("\u00f8", "o")) if not unicodedata.combining(c) and unicodedata.category(c) != "Cf")         # what nobody sees parts no word
    return " ".join(re.findall(r"\w+|[$\u20ac\u00a3%]", text)) + " "


def leaves(r, url=""):
    """Does this link go to another page? One that only does something here has no address, or one on this same page."""
    to, bare = str(r.get("value") or ""), lambda x: re.split(r"[?#]", x)[0].rstrip("/")
    if r["role"] != "Hyperlink" or not to or to.startswith("javascript:") or to.endswith("#"):
        return False
    asks = lambda x: urlsplit(x).query          # "Skip" may lead to "?step=payment" of this same page; what only keeps his choice says so
    return bare(to) != bare(url) or bool(asks(to)) and asks(to) != asks(url) and not re.search(r"(?i)cookie|consent|gdpr|privacy|reject|declin|refus|dismiss|close|hide", asks(to)) if url else "#" not in to

HUMAN = re.compile(r"\bi(?:['\u2019]m| am) (?:not a robot|(?:a )?human)\b|\b(?:verify|confirm|prove)(?: that)? (?:you(?:['\u2019]re| are) (?:a )?(?:human|not a robot)|(?:you|your) human)|\bcaptcha\b|(?:press|click)(?: and| &) hold|"
                   r"kein roboter|ein mensch (?:sind|bist)|pas un robot|\b(?:no soy|non sono) un robot|não sou um robô|geen robot|nie jestem robotem|не робот|不是机器人|不是機器人|ロボットではありません|로봇이 아닙니다", re.I)
CHECKING = re.compile(r"(?:just a moment|attention required|robot check|are you (?:a )?(?:human|robot)|human verification|access to this page has been denied)", re.I)       # the whole page is only that
PUZZLE = re.compile(r"\b(?:select|click|tap|choose) (?:on )?(?:all|each|every) (?:the )?(?:images?|squares|pictures?|tiles) (?:with|containing|that|matching|where|showing)\b|\bif there are none, click skip|once there are none left|(?:slide|drag) (?:the |this )?\w* ?.{0,30}\b(?:puzzle|captcha)", re.I)
LETTERS = re.compile(r"(?:type|enter) (?:the |these )?(?:characters|letters|text|words|code|numbers)(?: that)? (?:you (?:see|hear)|shown|(?:from|in) (?:the |this )?(?:image|picture))|\bcaptcha\b", re.I)


def puzzle(rows):
    """Is a picture puzzle open? Its words with a button to hand it in, not an article about one."""
    return any(r["role"] == "Button" and re.fullmatch(r"(?i)verify|skip|next|submit|get (?:a new|an audio) challenge|refresh.*", r["label"].strip()) for r in rows) and \
        any(r["role"] in ("Text", "Image") and len(r["label"]) < 200 and PUZZLE.search(r["label"]) for r in rows)


@functools.lru_cache(8192)
def kind(label):
    """What a button of a cookie notice does by its words: no, save, more, yes, close. Nothing if a word in it is not known, for that word may be "subscribe"."""
    text = plain(label)
    if CROSS.fullmatch(label or "") or SHUT.fullmatch(text):
        return "close"
    if len(text) > 110 or HALF.fullmatch(text):
        return None
    if SOFT.fullmatch(text):
        return "no"
    return next((k for k, rule in RULES if rule.fullmatch(text)), None) or ("yes" if YES.search(text) and not NOT_YES.search(text) and len(text.split()) < 16 else None)


def told(text):
    """Do these words speak of cookies, or of what becomes of his data here?"""
    text = plain(text)
    return bool(TOLD.search(text) or COOKIE.search(text) and WEB.search(text))


def switch(r):
    return r["role"] in SWITCH | {"RadioButton"} and r.get("selected") is not None


def elsewhere(rows, does, n, i):
    """Does the button i belong to another question than the button n? An invitation, a friend or an order above or below the notice has its own yes and no, and words of its own before them."""
    words = lambda at: next((x for x in range(at - 1, max(-1, at - 400), -1) if rows[x]["role"] == "Text"), None)
    mine, its = words(n), words(i)
    if mine == its or its is None or told(rows[its]["label"]):
        return False
    if any(map(switch, rows[min(i, n):max(i, n)])):
        return False                            # the settings of a notice have words before each switch
    return sum(rows[x]["role"] in PRESS for x in range(its, min(len(rows), i + 4)) if words(x) == its) > 1


def _known(rows, url):
    does = {n: k for n, r in enumerate(rows) if r["role"] in PRESS and r.get("web", True) and r.get("enabled") is not False and not switch(r) for k in [kind(r["label"])] if k and not leaves(r, url)}
    if sum(k in ("yes", "no", "save") for k in does.values()) > 200:           # no notice has so many, and each is held against all around it
        return None
    soft = {n for n, k in does.items() if k == "no" and SOFT.fullmatch(plain(rows[n]["label"]))}
    for n in sorted(does, key=lambda n: (does[n] != "yes", n)):
        # what he is asked by a mere "No", or saved by "Save", may be anything: a poll, a letter, a recipe
        if does[n] not in ("yes", "no", "save") or n in soft and not asked(rows, n) or does[n] == "save" and not any(map(switch, rows[max(0, n - 14):n])):
            continue
        if not any(rows[i]["role"] == "Text" and told(rows[i]["label"]) for i in range(max(0, n - 14), n)) and any(does[j] == "yes" and elsewhere(rows, does, j, n) and any(rows[i]["role"] == "Text" and told(rows[i]["label"]) for i in range(max(0, j - 14), j)) for j in does if j > n):
            continue                            # the notice only begins further down, and has a yes of its own
        ends = []
        for step in (-1, 1):                    # the settings are longer: on from one switch or button to the next
            at = last = n
            while 0 <= at + step < len(rows) and abs(at + step - last) <= 9 and abs(at - n) < 90:
                at += step
                if at in does or switch(rows[at]):
                    last = at
            ends.append(last)
        near = range(max(0, min(n - 14, ends[0] - 6)), min(len(rows), max(n + 15, ends[1] + 1)))
        few = any(RULES[2][1].fullmatch(plain(rows[i]["label"])) for i in near if does.get(i) == "no")        # "Only necessary" is said of nothing else, so there the word cookies will do
        if not any(told(rows[i]["label"]) or few and COOKIE.search(plain(rows[i]["label"])) for i in near if rows[i]["role"] in ("Text", "Image")) and not COOKIE.search(plain(rows[n]["label"])):
            continue
        words = " ".join(plain(rows[i]["label"]) for i in near if rows[i]["role"] == "Text")
        here = {i: does[i] for i in near if i in does and not (i != n and does[i] in ("yes", "no", "save") and elsewhere(rows, does, n, i))}
        said = [plain(rows[i]["label"]) for i, k in here.items() if k == "yes"]
        for i in near:                          # "Reject analytics cookies" is only a no where analytics are all he is asked about
            sort = SORTS.search(plain(rows[i]["label"])) if i not in does and rows[i]["role"] in PRESS and not leaves(rows[i], url) else None
            if sort and said and all(sort[0].strip() in x for x in said) and kind(SORTS.sub("", plain(rows[i]["label"]))) == "no":
                here[i] = "no"
        for i in soft & set(here):
            if not asked(rows, i) and not any(k == "yes" and abs(i - j) < 4 and all(rows[x]["role"] in PRESS for x in range(min(i, j), max(i, j))) for j, k in here.items()):
                del here[i]
        same = Counter(plain(rows[i]["label"]) for i in here)
        found = {}
        for i in sorted(here, key=lambda i: (rank(rows[i]["label"], here[i], i in soft), abs(i - n))):
            if here[i] == "no" and same[plain(rows[i]["label"])] > 1 or here[i] == "close" and BY_CLOSING.search(words) and not BUT.search(words):
                continue                        # one "Disagree" for each purpose turns down one of them, and "by closing this you agree" makes the cross a yes
            found.setdefault(here[i], rows[i])
        # who is asked can say yes. Where he can only reject something, or save it, it is his work or his own settings, unless it is all about cookies
        if "yes" in found or n in soft or "no" in found and ("more" in found or "save" in found) or "save" in found and ONLY_THESE.search(words):
            return found
    return None


def notice(rows, url=""):
    """The buttons of a cookie notice, by what they do: no, more, save, yes, close. Nothing if there is no notice.
    A notice is words about cookies with a yes or a no right beside them; a recipe is not."""
    found = _known(rows, url) or {}
    if "no" not in found:
        # The multilingual reader can supply a no only beside a yes from either reader.
        more = consent.notice(rows, require=("no",) if "yes" in found else ("no", "yes")) or {}
        no = more.get("no")
        # the English ones are all known here: "Reject marketing cookies" and "Do not sell my data" leave the rest on
        if no and ("yes" in more or "yes" in found) and not SOFT.fullmatch(plain(no["label"])) and not leaves(no, url) and not re.match(r"(?:i )?(?:reject|decline|refuse|deny|do not|don t|opt|disable|turn)\b", plain(no["label"])):
            found = {**more, **found}
    return found or None


def rank(label, what, soft):
    """Which of two buttons of the same kind is meant: the one for all before the one that asks more, or less."""
    text = plain(label)
    if what == "no":
        return 3 if soft else 0 if re.search(rf"\b{_any(EVERY)}\b", text) or RULES[1][1].fullmatch(text) else 1
    return int(what == "more" and bool(FURTHER.fullmatch(text)))


def asked(rows, n):
    """Is the last thing said before this button a question whether he takes cookies?"""
    text = next((rows[i]["label"] for i in range(n - 1, max(-1, n - 5), -1) if rows[i]["role"] == "Text"), "")
    return text.rstrip().endswith("?") and told(text) and bool(YES.search(plain(text)))


def optional(rows, save):
    """What still has to be pressed before this button saves a no: the switches that are on, and the "No" beside each round "Yes". rows holds the whole page, also what one has to scroll to.
    None if that cannot be told: no switch there, or one close by of which nobody can say whose it is."""
    at = next((n for n, r in enumerate(rows) if r["id"] == save["id"]), None)
    top = last = at
    for n in range((at or 0) - 1, -1, -1):
        if last - n > 25:
            break
        if switch(rows[n]) or rows[n]["role"] in PRESS and kind(rows[n]["label"]) in ("yes", "no"):
            last = n
        elif rows[n]["role"] == "Text" and told(rows[n]["label"]):
            top = last = n
    on = lambda some: [r for r in some if r["role"] in SWITCH and r["selected"] and r["enabled"] and not needed(r["label"])]
    if at is None or top == at or on(rows[at + 1:at + 40]) or not any(map(switch, rows[top:at])):
        return None
    out = on(rows[top:at])
    for n in range(top, at):
        r, off = rows[n], lambda x: re.match(r"(?:no|off|none|nein|aus|non|desactiv\w*|nao|nee|uit|nie|nej|av)\b", plain(x["label"])) or kind(x["label"]) == "no"
        if r["role"] == "RadioButton" and r["selected"] and r["enabled"] and not off(r) and not needed(r["label"]):
            both = [next((x for x in some if x["role"] == "RadioButton"), None) for some in (rows[n + 1:n + 4], rows[n - 1:max(top, n - 4):-1])]
            other = next((x for x in both if x and not x["selected"] and off(x)), None)     # the one behind it, or else the one before
            if not other:
                return None
            out.append(other)
    return out


def needed(label):
    """Does this switch say that the page cannot do without it? "Non-essential" does not, and neither does "required for advertising"."""
    return bool(NEEDED.search(plain(label))) and not NOT_NEEDED.search(plain(label))


def claims(rows):
    """Does the notice have a place of its own for "legitimate interest"? What stands there is often on, and a no elsewhere does not reach it."""
    return any(r["role"] in PRESS | {"TabItem", "CheckBox"} and INTEREST.search(plain(r["label"])) and not kind(r["label"]) for r in rows)


def paid(rows):
    """Is saying no something that costs money here? "Reject and subscribe"."""
    return any(r["role"] in PRESS and not kind(r["label"]) and PAID.match(plain(r["label"])) for r in rows)


def closer(rows, box, url=""):
    """The buttons that close what lies in this box, those with words first. Nothing if he has typed something in there, or if it asks how old he is."""
    within = [r for r in rows if len(r.get("at") or ()) == 4 and box[0] <= (r["at"][0] + r["at"][2]) / 2 <= box[2] and box[1] <= (r["at"][1] + r["at"][3]) / 2 <= box[3]]
    if any(r["role"] == "Edit" and r.get("value") and r["label"] != r["value"] and not SEARCH.search(plain(r["label"])) for r in within) or \
            any(r["role"] == "Text" and AGE.search(plain(r["label"])) and any(x["role"] == "Button" and re.match(r"(?:yes|enter|exit|i am|i m|ja|oui|si|sim|over|under|confirm)\b", plain(x["label"])) for x in within[n + 1:n + 8]) for n, r in enumerate(within)):
        return []
    own = lambda r, said=lambda r: " ".join(r["label"].replace("\u2019", "'").split()): HIS_BUTTON.fullmatch(said(r)) if r["role"] in PRESS else HIS_OWN.search(said(r))
    out, cross = [], []
    for n, r in enumerate(within):
        if r["role"] not in PRESS or r.get("enabled") is False or leaves(r, url):
            continue
        if any(own(within[i]) for i in range(max(0, n - 8), min(len(within), n + 9))):       # "Discard draft?": closing that would answer something of his own for him
            continue
        text, near = plain(r["label"]), within[max(0, n - 4):n + 5]
        if CROSS.fullmatch(r["label"]):
            cross.append(r) if not any(x["role"] == "Spinner" for x in near) else None      # beside a number of things it takes one out of the basket
        elif consent.CLOSE.fullmatch(" ".join(r["label"].split())) or SHUT.fullmatch(text) or LATER.fullmatch(text) or REMARK.fullmatch(" ".join(r["label"].replace("\u2019", "'").split())) or \
                TURNS.fullmatch(text) and any(x["role"] == "Text" and PUSH.search(plain(x["label"])) for x in near) and any(x["role"] in PRESS and x is not r and OFFERS.match(plain(x["label"])) for x in near):
            out.append(r)
    return out + (cross if len(cross) == 1 else [])        # one cross closes something. Several take out what he has picked


def waiting(rows):
    """How many places on the page only say that something is on its way."""
    return sum(r["role"] == "Text" and bool(WAITING.fullmatch(r["label"])) for r in rows)
