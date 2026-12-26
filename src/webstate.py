"""What state a web page is in, told by plain code: does it exist, does the site answer, is it a wall, is it still loading.

A page that only says "404" or "502" looks to a model like any other page, and it went on working there or said "done". state() weighs what the page
calls itself (its title), what stands on it in the largest letters, what the small print says, and how much else there is. An article about error 404
and a T-shirt called "Error 500" are pages like any other. When it is not sure it says nothing: a wrong "this page does not exist" is worse than none.
Nothing here gets round anything: no warning is clicked away, no login or paywall is passed.
"""
import re
from collections import namedtuple
from types import SimpleNamespace
from urllib.parse import unquote_plus, urlsplit

import disguise
import effects
import handover
import overlay
import reflex
import words
from pc import Trouble

State = namedtuple("State", "kind text help code", defaults=(None,))        # the kind, one sentence that is true of the page, what he can do about it, the number of the error if it shows one
SAY = dict(
    offline=("The browser says that this PC has no internet.", "Check the Wi-Fi or the cable."),
    proxy=("The browser does not get through the proxy that is set on this PC.", "A VPN or filter that was closed can leave that behind."),
    name=("The browser finds no site under this address.", "Check the spelling of the address."),
    refused=("This site does not take the connection.", "It may be down. Try again later."),
    timeout=("This site took too long to answer.", "Try again in a moment."),
    reset=("The connection to this site broke off.", "Try it once more."),
    circle=("This site keeps sending the browser from one address to the next.", "Deleting its cookies often ends that."),
    unsafe=("The browser warns that this site is not safe.", "Do not type anything there. I do not click past that warning."),
    crash=("This tab has crashed.", "Load it again. If it comes back, close other tabs."),
    stopped=("Something in this browser blocks this page, an extension or a rule.", "Only you can allow it there."),
    failed=("The browser could not load this page.", "Check the address, or try again in a moment."),
    gone=("This page says it does not exist, or not any more", "Check the address, or go back and look for it on the site."),
    forbidden=("This page says that access is denied", "It may need another account, or the site may block your network."),
    many=("This site says there were too many requests", "Wait a few minutes before you load it again."),
    server=("The site itself has a problem right now", "That is on their side. Try again in a few minutes."),
    upkeep=("This site is down for maintenance", "Try again later."),
    script=("This page does not work without JavaScript, and it is not running.", "Allow JavaScript for this site in the browser, or load the page again."),
    expired=("This page says you are signed out.", "Sign in again to go on."),
    signin=("This page wants you to sign in first.", "That part is yours."),
    human=("This page wants proof that you are human.", "That part is yours."),
    paywall=("This page only goes on for subscribers.", "Sign in if you have a subscription."),
    age=("This page asks how old you are first.", "That is yours to answer."),
    region=("This page says it is not available in your country or region.", ""),
    queue=("This page has put you in a waiting line.", "Leave the tab open. Loading it again can cost you your place."),
    loading=("This page is still loading.", "Give it a moment."),
    blank=("There is nothing on this page yet.", "Load it again if it stays like that."),
    soldout=("This page says that it is sold out or not available right now.", ""),
    empty=("This page says that nothing was found.", "Try other or fewer words."))
NETWORK = {"offline", "proxy", "name", "timeout", "refused", "reset"}               # it can be this PC, so fixit.py looks
BROWSER = NETWORK | {"circle", "unsafe", "crash", "stopped", "failed"}              # the browser's own pages
BROKEN = BROWSER | {"gone", "forbidden", "many", "server", "upkeep", "script"}      # nothing of what he wanted is there, so nothing is done
QUIET = {"signin", "human", "blank"}                                                # the planner hears about the first two from handover.py
PASSING = {502, 503, 504, 520, 521, 522, 523, 524}
CODES = {404: "gone", 410: "gone", 403: "forbidden", 429: "many", 451: "region", 500: "server", **dict.fromkeys(PASSING, "server")}

# The browser's own error codes are the same in every language
CODE = re.compile(r"(?i)(?:error code: ?)?((?:net::)?(?:err|dns_probe|ssl_error|sec_error|mozilla_pkix_error|ns_error|pr)_[a-z0-9_]+)")
CRASH = re.compile(r"(?i)(?:error code|fehlercode|code d'erreur|código de er+or?|codice(?: di)? errore)\s?: (?:status_\w+|result_code_\w+|sig\w+|out of memory|\d+)")
OF_CODE = [(kind, re.compile(rule)) for kind, rule in (
    ("offline", r"err_internet_disconnected|dns_probe_finished_no_internet|err_network_changed|err_network_access_denied|err_address_unreachable"), ("proxy", r"proxy|tunnel"), ("unsafe", r"cert|ssl|sec_error|mozilla_pkix|^pr_"),
    ("name", r"name_not_resolved|dns_probe|name_resolution|unknown_host"), ("timeout", r"timed_out|timeout"), ("refused", r"refused|connection_failed"), ("reset", r"connection_(?:reset|closed|aborted)|empty_response|http2|quic|incomplete_chunked"),
    ("circle", r"too_many_redirects"), ("stopped", r"blocked_by"), ("gone", r"file_not_found"))]
# Firefox shows no code, and a warning about a certificate hides it. The whole headline has to be this
HEADLINE = [(kind, re.compile(rule)) for kind, rule in (
    ("unsafe", r"your connection (?:is not|isn't) private|warning: potential security risk ahead|secure connection failed|(?:deceptive|dangerous) site(?: ahead)?|the site ahead contains .+|your clock is (?:ahead|behind)|did not connect: potential security issue|"
               r"dies ist keine sichere verbindung|ihre verbindung ist nicht privat|warnung: mögliches sicherheitsrisiko erkannt|fehler: gesicherte verbindung fehlgeschlagen|(?:votre|la) connexion n'est pas privée|attention ?: risque probable de sécurité|"
               r"(?:la|tu) conexión no es privada|advertencia: riesgo potencial de seguridad a continuación|la connessione non è privata|attenzione: potenziale rischio per la sicurezza|(?:a )?sua (?:conexão|ligação) não é (?:particular|privada)|alerta: potencial risco de segurança à frente"),
    ("offline", r"no internet|you're offline|you are offline|you're not connected|kein internet|(?:pas d'internet|aucun accès à internet)|(?:sin|no hay) (?:conexión a )?internet|nessuna connessione(?: a internet)?|sem internet"),
    ("name", r"(?:hmm\. ?)?we're having trouble finding that site|server not found|hmm\.? diese (?:web)?site können wir leider nicht finden|server nicht gefunden|nous ne parvenons pas à trouver ce site|servidor no encontrado|server non trovato|servidor não encontrado"),
    ("timeout", r"the connection has timed out|die netzwerkverbindung war zu langsam|netzwerk-zeitüberschreitung|le délai d'attente est dépassé|la conexión ha caducado|tempo di connessione esaurito|tempo limite da conexão excedido"),
    ("reset", r"the connection was reset|die verbindung wurde zurückgesetzt|la connexion a été réinitialisée|(?:se ha restablecido la conexión|la conexión fue reiniciada)|la connessione è stata annullata|a conexão foi redefinida"),
    ("refused", r"unable to connect|verbindung fehlgeschlagen|la connexion a échoué|no se puede conectar|connessione non riuscita|não foi possível conectar"),
    ("circle", r"the page isn't redirecting properly"),
    ("crash", r"aw,? snap!?|gah\. your tab just crashed|this page (?:is having a problem|crashed)|oh nein!?|aïe aïe aïe|¡?oh,? no!?|ah,? no!?"),
    ("failed", r"this site can't be reached|this page isn't working(?: right now)?|hmm(?:\.\.\.|…) can't reach this page|die website ist nicht erreichbar|diese seite funktioniert nicht|ce site est inaccessible|cette page ne fonctionne pas|no se puede acceder a este sitio(?: web)?|"
               r"esta página no funciona|impossibile raggiungere il sito|questa pagina non funziona|não é possível (?:acessar|aceder a) esse site|esta página não está funcionando"))]

# What a site says itself. WHOLE: a title or a headline that is nothing but this. SAYS: a sentence of the small print
PAGE = r"(?:web ?page|page|url|address|site|file|resource|content|video|post|account|profile|document|article|link)"
WHOLE = {kind: re.compile("(?:" + "|".join(rules) + ")") for kind, rules in dict(
    gone=(rf"(?:(?:the|this|that|your|requested) )*(?:{PAGE} )?(?:was |is |could |can )?not (?:be )?found", rf"(?:the |this |that )?{PAGE} (?:doesn't|does not|no longer) exists?(?: any ?more)?", rf"(?:the |this |that )?{PAGE} (?:can't|cannot|couldn't) be found",
          rf"(?:we )?(?:can't|cannot|couldn't|could not|can not) find (?:the|that|this) {PAGE}(?: (?:that )?you(?:'re| are| were)? (?:looking for|requested|wanted))?", rf"(?:the |this |that )?{PAGE}(?: is| you requested is)? ?(?:isn't available|not available|unavailable|no longer available|missing|gone)(?: any ?more| right now)?",
          r"(?:die |diese |angeforderte )*(?:web)?seite (?:wurde |konnte )?(?:leider )?nicht (?:gefunden(?: werden)?|verfügbar)", r"(?:die|diese) (?:web)?seite (?:existiert|gibt es) (?:leider )?nicht(?: mehr)?", r"nicht gefunden", r"video nicht verfügbar", r"seite nicht vorhanden",
          r"(?:la |cette )?page (?:est )?(?:non trouvée|introuvable|inexistante)", r"(?:la |cette )?page (?:demandée )?n'(?:existe (?:pas|plus)|est (?:pas|plus) disponible|a pas été trouvée)", r"(?:non trouvé|introuvable)",
          r"(?:la |esta )?página (?:no (?:encontrada|ha sido encontrada|fue encontrada|se (?:ha )?(?:encontró|encontrado|encuentra|puede encontrar)|existe|disponible|está disponible)|(?:que buscas|solicitada) no existe)", r"no (?:se )?(?:ha )?(?:encontr\w+|podido encontrar|hemos encontrado) (?:la|esta) página", r"no encontrad[ao]",
          r"(?:la |questa )?pagina (?:non (?:è stata trovata|trovata|esiste(?: più)?|disponibile|è disponibile)|inesistente)", r"non trovat[ao]", r"(?:a |esta |essa )?página não (?:encontrada|existe(?: mais)?|disponível|está disponível|foi encontrada)", r"não encontrad[ao]"),
    forbidden=(r"access (?:is |was |has been )?(?:denied|forbidden|restricted|blocked)", r"forbidden", r"(?:permission denied|not authorized|unauthorized access)", r"you(?:'ve| have) been blocked", r"you (?:don't|do not) have (?:access|permission)(?: to (?:this|the) \w+)?", r"you need (?:access|permission)",
               r"zugriff (?:verweigert|nicht erlaubt)|zugang verweigert|kein zugriff", r"accès (?:refusé|interdit)", r"acceso (?:denegado|prohibido|restringido)", r"accesso (?:negato|vietato|non consentito)", r"acesso (?:negado|proibido|bloqueado)"),
    many=(r"too many requests", r"(?:you(?:'re| are) being )?rate[- ]?limited", r"rate limit(?: exceeded| reached)?", r"zu viele anfragen", r"trop de requêtes", r"demasiadas (?:solicitudes|peticiones)", r"troppe richieste", r"(?:muitas|demasiadas) (?:solicitações|requisições|pedidos)"),
    server=(r"(?:internal )?server error", r"bad gateway", r"backend fetch failed", r"gateway time-?out", r"(?:service|site|website) (?:is )?(?:temporarily )?unavailable", r"web server received an invalid response.*", r"web server is (?:down|returning an unknown error)", r"(?:connection timed out|origin is unreachable|host error)", r"application error", r"this page is taking too long to load", r"something went wrong(?: on our (?:end|side))?", r"an error (?:has )?occurred",
            r"interner (?:server)?fehler", r"(?:es ist )?ein fehler (?:ist )?aufgetreten", r"(?:dienst|seite|website) (?:ist )?(?:vorübergehend |zurzeit |derzeit )?nicht (?:erreichbar|verfügbar)", r"(?:da |hier )?ist etwas schiefgelaufen|etwas ist schiefgelaufen", r"erreur (?:interne(?: du serveur)?|(?:du )?serveur)", r"(?:le )?service (?:est )?(?:temporairement )?indisponible", r"une erreur (?:s'est produite|est survenue)",
            r"error (?:interno(?: del servidor)?|del servidor)", r"(?:el )?(?:servicio|sitio) (?:temporalmente )?no (?:está )?disponible", r"algo (?:ha salido|salió) mal", r"errore (?:interno(?: del server)?|del server)", r"servizio (?:temporaneamente )?non disponibile", r"qualcosa è andato storto", r"erro (?:interno(?: do servidor)?|do servidor)", r"(?:serviço|site) (?:temporariamente )?indisponível", r"algo deu errado"),
    upkeep=(r"(?:(?:the |this |our )?(?:site|website|service|page|we|we're|store|shop)(?: is| are)? )?(?:currently |temporarily )?(?:down for|under|undergoing|in)(?: \w+)? maintenance(?: mode)?", r"(?:site |website |scheduled |planned )maintenance", r"we'll be (?:right )?back(?: soon| shortly)?", r"(?:be right back|back soon)",
            r"wartungs(?:arbeiten|modus)", r"wir sind (?:gleich|bald) (?:wieder|zurück)(?: (?:da|zurück))?", r"(?:site |page )?en (?:cours de )?maintenance", r"(?:nous revenons|de retour) (?:bientôt|très vite)", r"(?:sitio |página )?en mantenimiento", r"volvemos (?:pronto|enseguida)", r"(?:sito |pagina )?in manutenzione", r"torniamo (?:subito|presto)", r"(?:site |página )?em manutenção", r"voltamos (?:já|em breve)"),
    expired=(r"(?:your |the )?(?:session|login)(?: has| is)? (?:expired|timed out|ended)", r"session (?:expired|time-?out)", r"you(?:'ve| have)(?: been| successfully)* (?:signed|logged) out(?: successfully| due to inactivity| because .{3,40})?", r"you(?:'re| are) (?:now |currently )?(?:signed|logged) out",
             r"(?:ihre |deine |die )?(?:sitzung|session) (?:ist )?abgelaufen", r"(?:sie wurden|du wurdest|sie sind|du bist)(?: \w+)? abgemeldet", r"(?:votre |la )?session (?:a |est )?expirée?", r"vous (?:avez été|êtes)(?: \w+)? déconnectée?", r"(?:tu |su |la )?sesión (?:ha )?(?:caducad[ao]|expirad[ao]|caducó|expiró)", r"(?:has|se ha) cerrado (?:la )?sesión",
             r"(?:la tua |la )?sessione (?:è )?scaduta", r"(?:sua |a sua |a )?sess(?:ão|ao) (?:expirou|expirada)", r"você (?:saiu|foi desconectado)"),
    queue=(r"(?:you(?:'re| are) )?(?:now |currently )?in (?:the |a )?(?:virtual )?(?:line|queue|waiting room)", r"(?:virtual )?waiting room", r"you(?:'re| are) (?:now |currently )?(?:number )?#?[\d.,]+(?:st|nd|rd|th)? in (?:the )?(?:line|queue)", r"(?:sie sind|du bist)(?: jetzt)? in der (?:warteschlange|warteliste)", r"warteraum|warteschlange",
           r"vous êtes (?:maintenant )?dans la file(?: d'attente)?", r"(?:salle|file) d'attente", r"(?:ya )?(?:estás|está|te encuentras) en la (?:cola|fila)", r"sala de espera", r"(?:ora )?sei in (?:coda|fila)", r"sala d'attesa", r"você está na fila"),
    region=(rf"(?:sorry,? )?(?:(?:this|the) )?{PAGE}?(?: is| are)? ?(?:not|isn't|currently not|un)[- ]?(?:currently )?available in your (?:country|region|location|area)(?: or region)?", r"(?:unavailable|not available) (?:in your (?:country|region|location)|for legal reasons)", r"unavailable (?:for|due to) legal reasons", r"in (?:deinem|ihrem) land nicht verfügbar",
            r"(?:non|pas) disponible dans votre (?:pays|région)", r"no (?:está )?disponible en (?:tu|su) (?:país|región)", r"non (?:è )?disponibile nel tuo paese", r"(?:não (?:está )?disponível|indisponível) (?:no seu país|na sua região)"),
    script=(r"(?:please )?(?:enable|turn on|activate) javascript(?: (?:and cookies )?to (?:continue|proceed|use .{2,40}|run .{2,40}))?", r"javascript (?:is )?(?:required|disabled|(?:is )?not (?:enabled|available))", r"(?:bitte )?(?:aktivieren sie|aktiviere) javascript", r"(?:veuillez )?activer javascript", r"(?:por favor,? )?(?:activa|habilita|active|habilite|ative) (?:el |o )?javascript", r"(?:attiva|abilita) javascript"),
).items()}
SAYS = {kind: re.compile("|".join(rules)) for kind, rules in dict(
    gone=(rf"\b{PAGE}s?(?: that)? you(?:'re| are| were|'ve| have)? .{{0,40}}(?:looking for|request|try|tried|follow|enter|access|click).{{0,60}}(?:not|n't|no longer|moved|removed|deleted|broken|expired|cannot)", r"\b(?:may|might|could|must|has|have) (?:have )?(?:also )?been (?:re)?(?:moved|named|deleted|taken down)\b", r"\b(?:not the (?:web )?page you|couldn't find (?:that|the|this) page|page (?:doesn't|does not) exist|no web ?page was found)",
          r"\brequested (?:url|page|resource|address)\b.{0,90}(?:not found|not be found|n't be found|not exist|n't exist|no longer)", r"\blink(?: you \w+)? (?:may|might|could|is|must) (?:be )?(?:broken|expired|outdated|wrong)", r"\b(?:angeforderte|gesuchte|aufgerufene|gewünschte) (?:web)?seite\b|\bseite,? die (?:sie|du) .{0,20}such|\bseite .{0,30}(?:verschoben|gelöscht|existiert nicht)",
          r"\bpage que vous (?:cherch|recherch|demand|avez)|\bpage .{0,30}(?:n'existe|a été (?:déplacée|supprimée))", r"\bpágina que (?:busc|intent|solicit|est(?:ás|á) buscando|procur|você)|\bpágina .{0,30}(?:no existe|não existe|sido (?:movida|eliminada|removida))", r"\bpagina (?:che (?:cerc|stai|hai)|richiesta)|\bpagina .{0,30}(?:non esiste|stata (?:spostata|rimossa|eliminata))"),
    forbidden=(r"\byou (?:don't|do not) have (?:the )?(?:permission|access|authori[sz]ation|rights)", r"\b(?:not (?:authori[sz]ed|allowed|permitted)|unable) to (?:access|view|see)", r"\bthis website is using a security service", r"\bask for access|\brequest access", r"\bkeine (?:berechtigung|zugriffsrechte)|\bnicht berechtigt", r"\bpas (?:autorisée? à|l'autorisation|les droits|la permission)", r"\bno tienes? (?:permiso|autorización|acceso)", r"\bnon (?:hai|disponi) (?:il permesso|l'autorizzazione|dell)|\bnon sei autorizzat", r"\bnão tem (?:permissão|autorização|acesso)"),
    many=(r"\btoo many requests|\brate[- ]limit|\bunusual (?:traffic|activity) from|\btry again (?:in|after) .{1,20}(?:minute|hour)|\bslow down\b", r"\bzu viele anfragen", r"\btrop de requêtes", r"\bdemasiadas (?:solicitudes|peticiones)", r"\btroppe richieste", r"\bmuitas (?:solicitações|requisições)"),
    server=(r"\b(?:try|check|come) (?:again|back) (?:later|soon|in (?:a )?(?:few|couple|some|\d+))|\b(?:we're|we are|our team is|being) (?:working|looking|notified|investigat)|\bon our (?:end|side)|\btemporarily (?:unable|unavailable|overloaded)|\bunable to (?:handle|complete) (?:this|your) request|\bencountered an? .{0,30}(?:error|problem|condition)|\berror code:? 5\d\d\b|\bthe web server reported|\bupstream\b|\bhost\b.{0,20}\berror",
            r"\bversuchen? (?:sie )?es .{0,20}(?:später|erneut|noch einmal)|\bspäter (?:noch einmal|erneut)", r"\bréessayer|\bréessayez", r"\b(?:inténtalo|inténtelo|vuelve a intentarlo|intente) ", r"\briprova|\briprovare", r"\btente novamente"),
    upkeep=(r"\bmaintenance\b", r"\b(?:back|online) (?:soon|shortly|again)|\bimproving\b|\bupgrad", r"\bwartung", r"\bmantenimiento|\bmanutenzione|\bmanutenção"),
    expired=(r"\b(?:sign|log) (?:back )?in(?: again)?(?: to continue)?\b|\binactiv", r"\berneut an(?:melden)?\b|\bmelden? (?:sie sich|dich)", r"\b(?:re)?connecte[rz]", r"\binici(?:a|e|ar) sesión", r"\baccedi\b|\baccedere", r"\bfaça login|\bentr(?:e|ar) novamente"),
    queue=(r"\b(?:estimated|expected|your) (?:wait|place|position|number|turn)|\bplace in (?:the )?(?:line|queue)|\b(?:people|users|visitors) (?:ahead|in front) of you|\bdo not (?:refresh|close|reload)|\bdon't (?:refresh|close|reload)|\b(?:lose|keep) your place", r"\bwartezeit|\bvor ihnen|\bvor dir", r"\btemps d'attente|\bdevant vous", r"\btiempo de espera|\bdelante de (?:ti|usted)", r"\btempo d(?:i attesa|e espera)|\bdavanti a te"),
    region=(r"\b(?:not |n't |un)(?:currently |made )?(?:this video )?available in your (?:country|region|location|area)|\bnot made this video available in your", r"\bin (?:deinem|ihrem) land nicht verfügbar", r"\bdisponible dans votre (?:pays|région)", r"\bdisponible en (?:tu|su) (?:país|región)", r"\bdisponibile nel tuo paese", r"\bdisponível (?:no seu país|na sua região)"),
    script=(r"\b(?:need|have) to (?:enable|turn on) javascript|\b(?:enable|requires?|without|turn on) javascript|\bjavascript (?:is|seems to be) (?:disabled|required|turned off)", r"\bjavascript (?:aktivieren|ist deaktiviert|benötigt)", r"\bactive[rz] javascript|\bjavascript est", r"\bjavascript está|\b(?:activar|habilitar|ativar) (?:el |o )?javascript", r"\b(?:attivare|abilitare) javascript"),
).items()}
# as the first words of a sentence, nothing but an error page says this
SURE = re.compile(rf"(?:sorry,? |oops[,!.]* |unfortunately,? )*(?:but )?(?:(?:we|i) (?:can't|cannot|couldn't|could not|were unable to|are unable to)(?: seem to)? find (?:the|that|this) {PAGE}\b(?! (?:in|on|of|to|with|about)\b)|(?:the|this) {PAGE} you(?:'re| are| were|'ve| have)? (?:looking for|requested|tried to \w+|trying to \w+)\b.{{0,30}}(?:can't|cannot|couldn't|could not|doesn't|does not|isn't|is not|wasn't|was not|no longer|has been|have been|might|may))|"
                  r"(?:leider )?(?:konnten|können) wir (?:die|diese) seite nicht finden|(?:wir konnten|die von ihnen (?:gesuchte|aufgerufene)) .{0,20}seite .{0,30}nicht|la page que vous (?:cherchez|recherchez|avez demandée) (?:n'|est introuvable|a été)|la página que (?:buscas|busca|estás buscando) no|la pagina che (?:cerchi|stai cercando|hai richiesto) (?:non|è stata)|a página que você (?:procura|está procurando) não")
DOWN_FOR = re.compile(r"(?:we're|we are|(?:the |this |our )?(?:web)?site is) (?:currently |temporarily )?(?:down|under|undergoing)\b")
WALLS = {kind: re.compile("|".join(rules)) for kind, rules in dict(          # how a sentence of these begins
    paywall=(r"(?:subscribe|sign up|join|register)(?: now| today)? (?:to|and) (?:continue|keep|read|unlock|finish)", r"to (?:continue|keep) reading\b", r"(?:this|the full|the rest of this) (?:article|story|content|post|text)(?: is)? (?:only |exclusively |reserved )?(?:for|available to)(?: our| paying| paid)? (?:subscriber|member)", r"you(?:'ve| have) (?:reached|used|read|hit) (?:your|all|the).{0,40}(?:articles|stories|limit)",
             r"(?:jetzt )?(?:abonnieren|testen|registrieren)(?: und)? weiterlesen|dieser? (?:artikel|inhalt|text) ist (?:nur |exklusiv )?für (?:unsere )?abonnent|weiterlesen mit ", r"(?:cet article|ce contenu|la suite|article) (?:est )?réservée? (?:aux|à nos) abonnés|abonnez-vous pour (?:lire|continuer|accéder)|il vous reste .{1,12} de cet article",
             r"suscríb\w+ (?:para|y) (?:seguir|continuar|leer|sigue)|(?:contenido|artículo) (?:exclusivo |solo |sólo )*para suscriptores", r"abbonati per (?:continuare|leggere)|(?:articolo|contenuto) riservato agli abbonati", r"assine para (?:continuar|ler)|(?:conteúdo|artigo) exclusivo para assinantes"),
    age=(r"(?:are you|you must be|you have to be|you need to be|please confirm (?:that )?you are|this (?:site|website|page) is (?:only )?for (?:people|adults))\b.{0,20}\b(?:18|19|20|21|adult|legal (?:drinking )?age)\b", r"(?:please )?(?:verify|confirm|enter) your (?:age|date of birth)|age (?:verification|check)$",
         r"(?:bist du|sind sie)\b.{0,20}(?:\b1[68]\b|volljährig)|altersprüfung", r"(?:avez-vous|êtes-vous|vous devez (?:avoir|être))\b.{0,20}(?:\b18\b|majeur)", r"¿?(?:eres|tienes|es usted)\b.{0,20}(?:mayor|\b18\b)", r"(?:hai|sei)\b.{0,20}(?:\b18\b|maggiorenne)", r"(?:você|tem|és)\b.{0,20}(?:maior|\b18\b)")).items()}
PAYS = re.compile(r"subscri|\babonn|\babo\b|suscr[ií]|abbona|\bassin|become a member|see (?:plans|offers|options)|try (?:it )?(?:for )?free")
ADULT = re.compile(r"(?:yes|enter|i'm|i am|ja|ich bin|eintreten|oui|j'ai|entrer|sí|si|sì|soy|entrar|ho|sono|entra|sim|tenho|sou)\b(?!.{40})|(?:over|under|über|unter) (?:18|21)")
ASK = re.compile(r"[?&](?:q|query|s|search|searchterm|k|keywords?|text|term|suche|w|_nkw|field-keywords)=|/(?:search|suche|recherche|buscar|busca|ricerca|cerca)\b", re.I)
EMPTY = re.compile(r"(?:sorry,? |oops[,!.]* )?(?:(?:there (?:are|were) )?no (?:search )?(?:results?|match(?:es)?|products?|items?|listings?|hits)(?: (?:were |was )?found| match\w*| for| available)?\b|0 (?:results|products|items|matches|hits)\b|nothing (?:was )?found|we (?:couldn't|could not|didn't|did not|can't) find (?:any|a match|what you)|your search\b.{0,90}(?:did not|didn't|no) (?:match|return|results?)|"
                   r"(?:leider )?(?:keine|0) (?:ergebnisse|treffer|artikel|produkte)|(?:es wurden )?(?:leider )?nichts gefunden|(?:aucun|0) (?:résultat|article|produit)|(?:no (?:hay|se (?:han )?encontr\w+)|0|ningún) (?:resultados?|productos?)|(?:nessun|0) (?:risultat[oi]|prodott[oi])|(?:nenhum|0|sem) (?:resultados?|produtos?))")
FOUND = re.compile(r"\b(?:of )?(?:about |over )?[1-9][\d.,]*\+? (?:results|products|items|matches|ergebnisse|treffer|artikel|résultats|articles|resultados|productos|risultati|prodotti|produtos)\b|\bshowing results|\binstead\b")
SOLD = re.compile(r"(?:(?:this|the) (?:item|product|listing|event|show|size|article|offer|ad|vehicle|property|job)(?: is| has| was)? ?(?:currently |now |been |temporarily |no longer )*(?:sold(?: out)?|out of stock|unavailable|available|ended|expired|removed|discontinued|been removed|filled)|(?:currently |temporarily |now )?(?:sold out|out of stock)|(?:currently|temporarily) unavailable|no longer available|discontinued|"
                  r"(?:leider |derzeit |zurzeit |momentan )*(?:ausverkauft|nicht (?:lieferbar|auf lager|mehr verfügbar)|vergriffen)|(?:actuellement |temporairement )?(?:épuisé|en rupture de stock|rupture de stock)|actuellement indisponible|(?:temporalmente )?(?:agotad[oa]|sin stock|sin existencias)|actualmente no disponible|(?:temporaneamente |attualmente )?esaurit[oa]|attualmente non disponibile|(?:temporariamente )?(?:esgotado|sem estoque)|atualmente indisponível)[.!]?")
IS_ON = re.compile(r"(?:this|the) \w+ is (?:currently |now )*available[.!]?")
BUY = re.compile(r"(?:add to|in den|ajouter au|añadir (?:al|a la)|agregar al|aggiungi al|adicionar ao)\b.{0,6}\b(?:cart|bag|basket|warenkorb|panier|carrito|cesta|carrello|carrinho)|(?:buy|order|book|pre-?order|get tickets|jetzt kaufen|acheter|comprar|acquista)\b")
TALK = re.compile(r"(?:(?:leave a |add a |post a )?(?:comment|reply|answer)|antworten|kommentieren|répondre|commenter|responder|comentar|rispondi|commenta|(?:log|sign) in to (?:reply|comment|answer|post)|close issue|edit|publish|preview|bearbeiten|veröffentlichen|modifier|publier|editar|publicar|modifica|pubblica|forward|send|senden|envoyer|enviar|invia)\b(?!.{12})")
MEDIA = re.compile(r"(?:play|shuffle|start game|new game|notify me|watch|listen|like|rate|trailer|abspielen|ansehen|regarder|écouter|reproducir|ver|guarda|ascolta|assistir|ouvir)\b(?!.{25})")
LASTS = re.compile(r"\b\d+ ?h(?:rs?)? ?\d+ ?m(?:in)?\b|\b\d+ (?:min|songs?|tracks?|episodes?|titel|titres|canciones|brani|faixas)\b")         # how long a film is, how many songs
# It explains the error, or somebody asks or reports it: a page of help, a ticket, the site that tells how a service is doing
EXPLAINS = re.compile(r"\b(?:status code|error|message|warning) (?:\w+ ){0,3}(?:indicates|means|appears when|is (?:shown|returned|displayed))|\bthis (?:message|error|warning) (?:appears (?:when|if|because)|means|is shown)|\byou(?:'ll| will)? (?:may |might )?(?:see|get) this (?:when|if|message|error)|^common causes|^how to (?:fix|solve|resolve)|^(?:was|is) this (?:page |article |answer )?helpful|\b(?:opened|closed) this (?:issue|ticket)|^(?:asked|reported|opened) by\b|^assignee\b|"
                      r"\bdiese (?:fehler)?meldung (?:erscheint|bedeutet)|^war (?:das|dieser artikel) hilfreich|\bce message (?:s'affiche|apparaît|signifie)|\beste (?:mensaje|error) (?:aparece|significa)|\bquesto (?:messaggio|errore) (?:appare|compare|significa)|\besta mensagem (?:aparece|significa)|"
                      r"^(?:.{2,30} )?operational$|^incident report\b|\bincident (?:has been|was|is) \w+|^(?:investigating|identified|monitoring|resolved)(?: ?[:\u2013\u2014-]|$)|^next maintenance|\bwill be (?:undergoing|performing|doing) .{0,20}maintenance")
PRICE = re.compile(r"[$€£]\s?\d|\d\s?(?:€|eur\b|usd\b|zł)")
WAIT = re.compile(r"(?:(?:the )?page (?:is )?)?(?:loading|please wait|wird geladen|lädt|laden|bitte warten|chargement(?: en cours)?|veuillez patienter|cargando|espere(?: por favor)?|caricamento(?: in corso)?|attendere(?: prego)?|carregando|aguarde|a carregar)(?: (?:your|the (?:page|data|content|results)|data|content|results|messages|page|ihre|deine|daten)\b.{0,16})?[.… ]*|(?:loading )?spinner")

OOPS = re.compile(r"^(?:(?:oops|ooops|whoops|uh[- ]?oh|oh no|ouch|sorry|we're sorry|ups|hoppla|entschuldigung|leider|oups|désolée?s?|vaya|lo sentimos|ops|spiacenti|siamo spiacenti|desculpe)\b[\s!.,:;…-]*(?:but |the |aber )?)+")
WORD = r"(?:error|status|fehler|erreur|errore|erro)"
NUMBER = re.compile(rf"(?P<word>(?:https? )?(?:{WORD}(?: code)?|http)[ :#-]*)?(?P<n>[45]\d\d)(?P<after>[ -]+{WORD}\b)?")
LAST_NUMBER = re.compile(rf"\W(?P<word>(?:{WORD}|http)[ :#-]*)?(?P<n>[45]\d\d)(?P<after>)\W*$")
SENTENCE_END = re.compile(r"[.!:] ")
LIVES = re.compile(r"^(?:https?|file)://", re.I)
OWN = re.compile(r"^(?:chrome-error:|about:(?:neterror|certerror|blocked|tabcrashed))", re.I)


def plain_line(text):
    return words.shown(text).replace("\u2019", "'").replace("\u2018", "'").casefold()


def lines_of(rows):
    """The words on the page as he sees them, line by line: [text, size of its letters, is it a picture's name]. A sentence with a name or a link in the middle comes in pieces, and a headline comes twice."""
    out, last = [], None
    for r in rows:
        at, words = r.get("at") or (0, 0, 0, 0), plain_line(r.get("label"))
        if not words or r["role"] not in ("Text", "Image", "Hyperlink") or r.get("win"):
            continue
        if last and last["role"] != "Image" and at[0] >= last["at"][0] - 2 and at[2] <= last["at"][2] + 2 and at[1] >= last["at"][1] - 2 and at[3] <= last["at"][3] + 2 and words in last["words"]:
            continue
        beside = last and r["role"] != "Image" and last["role"] != "Image" and abs(at[1] - last["end"][1]) < 5 and -3 <= at[0] - last["end"][2] < 12
        if beside and (r["role"] == "Text" or last["role"] == "Text"):
            last["words"] += ("" if words[0] in ".,;:!?'" else " ") + words
            last.update(role="Text", end=at)
        else:
            last = dict(role=r["role"], words=words, at=at, end=at)
            out.append(last)
    for x in out:
        (l, t, right, b), n = x["at"], max(1, len(x["words"]))
        right = max(right, x["end"][2])
        x["size"] = min((b - t) / 1.2, (max(0, right - l) * max(0, b - t) / (.6 * n)) ** .5)
    return out


def core(text):
    """(what is left of a headline without "Oops" and the number, the number, does it say that the number is one of an error)"""
    text = OOPS.sub("", re.sub(r"!!1$", "", plain_line(text))).strip(" .!:;,-\u2013\u2014|\u00b7\u2026()[]\"\u201c\u201d")
    m = NUMBER.match(text) or LAST_NUMBER.search(text)
    if not m or int(m["n"]) not in CODES and not m["word"] or (text[m.end():m.end() + 1] or " ").isalnum():
        return text, None, False
    rest = (text[:m.start()] + " " + text[m.end():]).strip(" .!:;,-\u2013\u2014|\u00b7\u2026()[]\"\u201c\u201d")
    return OOPS.sub("", rest), int(m["n"]), bool(m["word"] or m["after"])


def names(text):
    """What a title or a headline says and nothing else: (kind, number, how sure)."""
    rest, n, called = core(text)
    if rest:
        kind = "gone" if (n, rest) == (410, "gone") else next((k for k, rule in WHOLE.items() if rule.fullmatch(rest)), None)
        return kind, n, 2 if kind else 0
    return CODES.get(n), n, (1.5 if called else 1) if n in CODES else 0


def made(kind, code=None):
    text, helps = SAY[kind]
    return State(kind, text if text.endswith(".") else f"{text} ({code})." if code else text + ".", helps, code)


def browsers_own(own, title, url, lines, busy):
    """The page that the browser itself shows in place of the one he wanted."""
    if not own and (sum(len(x["words"].split()) for x in lines) > 130 or busy > 14):        # an article about ERR_CONNECTION_RESET
        return None
    found = next((m[1].casefold() for x in lines for m in [CODE.fullmatch(x["words"])] if m), None)
    head = next((k for x in sorted(lines, key=lambda x: -x["size"])[:3] for k, rule in HEADLINE if rule.fullmatch(x["words"].strip(" ."))), None)
    crashed = any(CRASH.fullmatch(x["words"]) for x in lines)
    # without its own address, the title has to fit as well: a page of help about "Unable to connect" has another one
    named, host = plain_line(title), urlsplit(url).hostname or ""
    fits = re.match(r"(?:privacy error|datenschutzfehler|error de privacidad|errore di privacy|erro de privacidade|security error|problem loading page|server not found|seiten-ladefehler)(?: [-\u2013\u2014|]|$)|erreur liée|warning: potential|fehler: ", named)
    if found and (own or head and (fits or not url or host and host in named)):
        return made(next((k for k, rule in OF_CODE if rule.search(found)), "failed"))
    if crashed and (own or head == "crash"):
        return made("crash")
    if own:
        number = next((n for x in lines for rest, n, called in [core(x["words"])] if n and called and not rest), None)
        return made(CODES[number], number) if number in CODES else made(head or "failed")
    return made(head) if head and head != "crash" and fits else None


def state(title, url, rows, loading=False):
    """What is the matter with this page: a State, or None if it looks like any other page. loading: the browser itself says that it is on its way."""
    title, url = title or "", url or ""
    rows = [r for r in rows if not r.get("win")]                # the browser's own questions are none of the page
    own = bool(OWN.match(url))
    if url and not own and not LIVES.match(url):
        return None                             # settings, a new tab, an app
    lines = lines_of(rows[:400])
    press = [(plain_line(r["label"]), r.get("enabled") is not False) for r in rows if r["role"] in overlay.PRESS]
    if it := browsers_own(own, title, url, lines, len(press)):
        return it
    if not url:
        return None
    seen = SimpleNamespace(tap=1, body=rows, rows={n: r for n, r in enumerate(rows)}, title=title, url=url)
    text = [x for x in lines if x["role"] != "Hyperlink"]
    said = [x for x in text if not overlay.told(x["words"])]
    count = sum(len(x["words"].split()) for x in said)
    wall = handover.wall(seen)
    it = says_itself(title, url, rows, lines, said, press, count)
    if wall == "human" and not (it and it.kind == "forbidden" and not any(r["role"] == "CheckBox" for r in rows)):        # a site that has shut him out can have the title of one that only checks
        return made("human")
    if it:
        return it
    if it := closed_off(said, press, count, len(rows)):
        return it
    if wall and (handover.about(seen) or count < 60 and len(press) < 8):
        return made("signin")
    if it := shop(url, title, rows, lines, said, press):
        return it
    if count < 40 and len(press) < 25 and any(WAIT.fullmatch(x["words"]) for x in text) or loading and count < 40:
        return made("loading")
    return None if any(r.get("label") or r["role"] not in ("Text", "Group") for r in rows) else made("loading" if loading else "blank")


def about_it(url, kinds):
    """Is the address that of a page about this error? "/http/404", "/wiki/Access_denied". A site's own error page lies at the top, in a language, or under "error"."""
    way = [x for x in unquote_plus(urlsplit(url).path).casefold().split("/") if x]
    if len(way) < 2 or re.search(r"err|fehler|^(?:pages?|static|public|[a-z]{2}(?:[-_][a-z]{2})?)$", way[-2]) or re.search(r"\.\w+$", way[-1]):
        return False
    return names(re.sub(r"[-_+]+", " ", way[-1]))[0] in kinds


def says_itself(title, url, rows, lines, said, press, count):
    """The site's own error page, and what else it can be instead of the page he wanted."""
    little = count < 45 and len(press) < 26
    short = [x for x in lines if len(x["words"]) <= 120 and x["role"] != "Hyperlink"][:150]
    sizes = sorted(x["size"] for x in short) or [0]
    usual, most = sizes[(len(sizes) - 1) // 2], sizes[-1]
    told = set()                                # what a whole sentence of the page explains
    # Only try the start of a run of spaces. A blank title otherwise
    # tries every suffix of the run before deciding it has no separator.
    parts = re.split(r"(?<!\s)\s++[|\u2013\u2014\u00b7:-]\s++|: | \| ", title)
    named, score, code = [x for p in parts + [title] for x in [names(p)] if x[2]], {}, {}

    def add(kind, part, much, number=None):
        have = score.setdefault(kind, {})
        have[part] = max(have.get(part, 0), much)
        code[kind] = code.get(kind) or number
    for kind, number, sure in named:
        add(kind, "title", sure, number)
    heads = [x for x in short if x["size"] >= .8 * most or x["size"] >= 1.4 * usual]
    for x in heads:
        x["headline"] = names(x["words"])
        kind, number, sure = x["headline"]
        if not sure and len(x["words"]) <= 90:
            kind, sure = next((k for k in SAYS if k not in ("gone", "server", "upkeep", "expired", "many", "queue") and SAYS[k].search(x["words"]) and x["words"] != "request access"), None), 2       # those say it in the small print of other pages too
            sure = 2 if kind else 0
        if len(x["words"]) <= 120 and SURE.match(x["words"]):
            kind, sure = "gone", 3
        if sure:
            add(kind, "head", sure, number)
            x["spent"] = kind
    for x in lines:
        if x["role"] == "Hyperlink" or len(x["words"]) > 220:
            continue
        kind, number, sure = x.get("headline") or names(x["words"])
        if not sure and len(x["words"]) > 25 and (end := SENTENCE_END.search(x["words"])):
            kind, number, sure = names(x["words"][:end.start()])   # "Your session has expired. Please sign in again."
        if sure in (1, 1.5) and score.get(kind, {}).get("head", 0) >= 2 and x["size"] >= .8 * most:
            add(kind, "small", 1, number)       # a large 404 beside the words
        if sure > 1 and x.get("spent") != kind and len(x["words"]) < 160:
            add(kind, "small", 1 + (sure == 2 and score.get(kind, {}).get("head", 0) < 2), number)
        if x.get("spent") != "gone" and SURE.match(x["words"]):
            add("gone", "small", 2.5)
        for k, rule in SAYS.items():
            if x.get("spent") != k and rule.search(x["words"]):
                add(k, "small", 1)
                told.add(k)
    if len([k for k, v in score.items() if max(v.get("head", 0), v.get("small", 0)) >= 2]) > 2:
        return None                             # a list of errors and what they mean
    if (urlsplit(url).hostname or "").endswith("queue-it.net"):
        add("queue", "title", 3)
    if not score:
        return None
    prose = sum(len(x["words"].split()) for x in said if len(x["words"]) > 60 and not any(rule.search(x["words"]) for rule in SAYS.values()))
    typed = " ".join([plain_line(r.get("value")) for r in rows if r["role"] == "Edit"] + [plain_line(unquote_plus(urlsplit(url).query))] * bool(ASK.search(url)))
    sells = any(ok and BUY.match(label) for label, ok in press)
    if any(TALK.match(label) for label, _ in press) or any(EXPLAINS.search(x["words"]) for x in said):
        return None                             # a mail, a ticket or a question about it
    if about_it(url, score) or any(n and rest and kind not in score for x in lines if x["role"] == "Hyperlink" for (kind, n, _), rest in [(names(x["words"]), core(x["words"])[0])]):
        return None                             # one of a row of pages, each about another error
    tiny = count < 12 and len(press) < 6        # no player and no shop has so little on it
    has = any(MEDIA.match(label) for label, _ in press) or any(LASTS.search(x["words"]) for x in said)         # a film or a song can be called "Access Denied"
    best = None
    for kind, have in score.items():
        total = sum(have.values()) - 3 * (prose >= 90)
        looked_for = bool(typed) and (WHOLE.get(kind) and WHOLE[kind].search(typed) or any(CODES.get(int(n)) == kind for n in re.findall(r"\b[45]\d\d\b", typed)))
        if looked_for or (sells or has) and not (have.get("small") and (have.get("head") or have.get("title"))) and not (tiny and code.get(kind) and have.get("head", 0) >= 2 and "title" in have):
            continue                            # he looks for just these words, or it is a thing one can buy with such a name
        sure = total >= 3 and have.get("head") and (have.get("small") or little or have["head"] == 3) or little and total >= 2 and (have.get("head") or have.get("small") == 2.5 or kind == "many" and have.get("small", 0) >= 2 or have.get("title", 0) >= 2 and ("small" in have or count < 12 and len(press) < 6))
        sure = sure or kind == "gone" and "title" in have and "small" in have and prose < 90
        if kind in ("server", "upkeep", "queue") and not (kind in told or "title" in have and kind != "queue" or kind == "server" and code.get(kind) or any(DOWN_FOR.match(x["words"]) for x in heads)):
            sure = False                        # what the lights on a server mean, somebody who looks after websites, a play called "Waiting Room"
        if kind == "script":                    # the words stand on many pages that work all the same
            sure = little and total >= 1 and count < 40
        if kind == "queue" and have.get("title") == 3:
            sure = True
        if kind == "expired" and not sure:      # it stands above the usual sign-in page
            sure = "small" in have and have["small"] == 2 and handover.about(SimpleNamespace(title=title, url=url)) and count < 80
        if sure and (not best or (total, "head" in have) > best[0]):
            best = (total, "head" in have), kind
    if not best:
        return None
    kind = best[1]
    if kind in ("gone", "forbidden") and "region" in score:
        kind = "region"                         # "Video unavailable", and below it why
    if kind == "forbidden" and sum(score.get("many", {}).values()) >= 2:
        kind = "many"                           # "Access denied", and below it that he was too fast
    if kind == "server" and any(WHOLE["upkeep"].search(x["words"]) or re.search(r"\bmaintenance\b|\bwartung|\bmantenimiento|\bmanuten", x["words"]) for x in said):
        kind = "upkeep"
    return made(kind, code.get(best[1]) if kind == best[1] else None)


def closed_off(said, press, count, many):
    """What stands between him and the page: a subscription, his age."""
    for kind, rule in WALLS.items():
        if any(len(x["words"]) <= 160 and rule.match(x["words"]) for x in said):
            if kind == "paywall" and any(PAYS.search(label) for label, _ in press) or kind == "age" and (any(ADULT.match(label) for label, _ in press) and (count < 120 or many < 40)):
                return made(kind)
    return None


def shop(url, title, rows, lines, said, press):
    """Nothing found, or the one thing on this page cannot be had."""
    words = [x["words"] for x in said if len(x["words"]) <= 200]
    looks = ASK.search(url) or re.search(r"\bsearch\b|\bsuche\b|\brecherche\b|\bbúsqueda\b|\bricerca\b|\bbusca\b", plain_line(title))
    if looks and any(EMPTY.match(x) for x in words) and not any(FOUND.search(x) and not EMPTY.match(x) for x in words):
        return made("empty")
    off = [x for x in words + [label for label, _ in press] if SOLD.fullmatch(x) and not IS_ON.fullmatch(x)]
    if not off:
        return None
    # one thing, not a list where some are sold out, and nothing on it to buy after all
    tops = {r["at"][1] for r in rows if r["role"] == "Text" and SOLD.fullmatch(plain_line(r["label"]))}
    whose = next((lines[n - 1] for n, x in enumerate(lines) if n and x["role"] == "Text" and SOLD.fullmatch(x["words"])), None)         # "Bee Band", a link, and "Sold out" behind it: one of several
    if not (whose and whose["role"] == "Hyperlink") and len(tops) < 2 and not looks and not any(ok and BUY.match(label) for label, ok in press) and sum(bool(PRICE.search(plain_line(r["label"]))) for r in rows if r["role"] in ("Text", "Hyperlink")) < 5:
        return made("soldout")
    return None


# ---- for the parts that work on a page ------------------------------------------
def of(page, loading=False):
    """The state of the page as it was read last. Only for a browser with tabs: an app that is made like a page has no address to go wrong."""
    return state(page.title, page.url, page.body, loading) if getattr(page, "tabs", None) and hasattr(page, "tap") else None


def maybe(page, it):
    """Can these words be the subject of an ordinary page? "Scheduled maintenance" of the lifts, or "Access denied" over a log: without the number of an error, and with a menu or a text of its own.
    A sentence that says it of this very page settles it, whatever else is there."""
    if it.kind not in ("upkeep", "forbidden") or it.code:
        return False
    says = [x["words"] for x in lines_of(page.body[:400]) if x["role"] != "Hyperlink" and len(x["words"].split()) > 4]
    if any(DOWN_FOR.match(x) or SAYS["forbidden"].search(x) for x in says):
        return False
    if any(len(x.split()) > 8 for x in says) and not any(SAYS[k].search(x) for x in says for k in ("upkeep", "server")):
        return True
    return sum(r["role"] in overlay.PRESS for r in page.body) > 7 or sum(len(str(r.get("label") or "").split()) for r in page.body if r["role"] == "Text") > 80


def note(page):
    """One line for the planner, in this program's own words and none of the page's. Nothing for a page like any other."""
    it = of(page)
    if not it or it.kind in QUIET:
        return ""
    if maybe(page, it):
        return "A heading here sounds like an error, but there is more on this page: go by what it says."
    if it.kind == "unsafe":
        return it.text + " Never go past it. End with fail and say so."
    return it.text + (" Unless that is what he wanted, such as after deleting it, he does not have what he asked for: try another way, or end with fail and say this." + " If a form was just sent, do not send it again: nobody knows whether it went through." * (it.kind in NETWORK | {"server"}) if it.kind in BROKEN else " Do not load it again." if it.kind == "queue" else "")


UNKNOWN = "If that sent something, I cannot tell whether it went through."
ABOUT = re.compile(r"(?i)\b(?:errors?|40[34]|50[0234]|fehler\w*|erreurs?|errore|erro|maintenance|reload|refresh)\b")         # it is the error itself that he wants


def wrong(page, before=None, pressed=False):
    """What to say in place of "done", when this page is an error. before: the page as it was at first; an error he already had in front of him is not news.
    pressed: it came after a press, which may have sent something, so nobody tells him to try again."""
    it = of(page)
    if not it or it.kind not in BROKEN or maybe(page, it):
        return ""
    if before is not None and getattr(before, "body", None) and getattr(before, "url", "") == page.url and (was := state(page.title, page.url, before.body)) and was.kind == it.kind:
        return ""
    return f"{it.text} {(UNKNOWN if it.kind in NETWORK | {'server'} else '') if pressed else it.help}".strip()


READS = re.compile(r"(?i)(?:q|query|search|search_query|k|keywords?|page|start|offset|sort|view|v|hl|lang|utm_\w+)")
SENDS = re.compile(r"(?i)(?:^|[/_.-])(?:api|\w*hooks?|send|submit|vote|verify|confirm\w*|activate|subscribe|book|checkout|complete|pay\w*|order|publish|post|add|new|create|claim|redeem|callback|oauth\d?|auth|trigger|run)(?=$|[/_.-])")


def only_reads(url):
    """Does nobody mind if this address is opened twice? Anything else in it may be a message, a vote or a code that counts once, and he said yes to it once."""
    u = urlsplit(url if "//" in url else "//" + url)
    return not (effects.LEAVES.search(url) or disguise.acts(url, "") or SENDS.search(u.path)) and all(READS.fullmatch(x.partition("=")[0]) for x in re.split("[&;]", u.query) if x)


def again(page, url):
    """A page that was just opened by its address and failed for a moment is loaded once more. Only desktop.go asks for it: after a press it may be a form that is sent twice. Says whether it did."""
    from pilot import Stop
    it = of(page)
    if not it or not only_reads(url) or LIVES.match(page.url or "") and not only_reads(page.url) or not (it.kind in ("timeout", "reset") or it.kind == "server" and it.code in PASSING) or page.quit() or getattr(page, "retried", False):
        return False
    page.retried, was = True, page.url
    try:
        page.steady()
        if page.url != was:                     # he went on to another tab or page meanwhile, and that one is not reloaded
            return False
        page.travel("reload")
        page.settle(3)
    except Stop:                                # the browser asks something first, and that is for him
        return False
    return True


# ---- what he asks ---------------------------------------------------------------
SITE = r"(?:this|the|that) (?:whole )?(?:web ?)?(?:page|site|website|tab)"
NOT = r"(?:won't|will not|doesn't|does not|isn't|is not|can't|cannot|didn't|did not|hasn't|not)"
LOAD = r"(?:load(?:ing|ed)?(?: up)?|open(?:ing)?|com(?:e|ing) up|show(?:ing)? up|respond(?:ing)?|finish(?:ed|ing)? loading)"
ILL = rf"(?:down|broken|blank|empty|white|offline|dead|stuck|{NOT} (?:{LOAD}|work(?:ing)?))"
END = r"(?: (?:right now|at all|any ?more|for me|properly|again|today|now))?"
WHY = re.compile(rf"why (?:(?:won't|doesn't|does|isn't|is|can't|didn't|hasn't|will) )(?:(?:this|it)(?: thing)? (?:not )?{LOAD}|{SITE} (?:(?:not )?(?:{LOAD}|work(?:ing)?)|(?:so |just |all )?{ILL})){END}|what(?:'s| is) (?:wrong|the (?:problem|matter)|going on|up) with {SITE}{END}|what happened to {SITE}|"
                 rf"{SITE}(?:'s| is| seems)? (?:just |still )?{ILL}{END}(?: why)?|(?:what(?:'s| is) )?(?:the )?state of {SITE}")
DOWN = re.compile(rf"(?:is|are) {SITE} (?:(?:just |currently |actually )?(?:down|offline|broken|dead|up|online|working)|{NOT} (?:working|loading)){END}(?: for (?:everyone|everybody)(?: else)?)?(?: or (?:is it )?(?:just )?me)?")
STILL = re.compile(rf"(?:is {SITE} (?:still |done |finished )loading|(?:has|did) {SITE} (?:finished? )?load(?:ing|ed)?(?: yet)?){END}")


class Webstate:
    DO, PROMPT, WHOLE = {"page state"}, "", False           # no words for the planner: it finds the line where the page is described

    def __init__(self, host):
        self.host, self.net = host, False

    def quick(self, said, window):
        if window is None or not hasattr(window, "tap") or str(window.app).casefold() not in reflex.BROWSERS or len(said) > 80:
            return None
        text = said.replace("\u2019", "'").casefold().strip(" ?.!")
        ask = "down" if DOWN.fullmatch(text) else "still" if STILL.fullmatch(text) else "why" if WHY.fullmatch(text) else None
        return dict(do="page state", ask=ask) if ask else None

    def serve(self, step, window):
        from pilot import Unsure
        self.net = False
        if window is None or not hasattr(window, "tap"):
            raise Trouble("there is no web page in front")
        window.read()
        self.host.terppilot.check()
        ask, busy = step.get("ask"), window.loading()
        it = of(window, busy)
        if it and it.kind in NETWORK and (said := self.network(it, window)):
            return said
        if it:
            site = "The site is up. " if ask == "down" and it.kind in ("gone", "forbidden", "many", "soldout", "empty", "paywall", "region", "age", "signin") else ""
            return f"{site}{it.text} {it.help}".strip()
        if ask == "still":
            return "It is still loading something, but the page is there." if busy else "It has loaded, and I see no error on it."
        if ask == "down" and window.url.startswith("http"):
            return "No, it answers here, and I see no error on the page."
        raise Unsure("nothing on this page says that something is wrong")           # he sees something that this does not: the brain looks

    def network(self, it, window):
        """The browser got no answer. Is it this PC? Whoever can repair that looks, asks and tells. Nothing if the internet works: then it is the site."""
        fixer = getattr(self.host, "addons", {}).get("fixit")
        if not fixer:
            return None
        try:
            found = fixer.look("internet")
        except Trouble:                         # Windows tells nothing about it: what the browser says is all there is
            return None
        self.host.terppilot.check()
        if found and all(x.kind == "fine" for x in found):
            return "The internet works on this PC right now, so load the page again." if it.kind == "offline" else f"{it.text} The internet works here, so it is the site or its address. {it.help}"
        self.net = True
        return fixer.serve(dict(do="fix", what="internet"), window)

    def told(self, step):
        return "Checked the internet" if self.net else "Looked at the page"

    def around(self):
        return ""

    def stop(self):
        pass                                    # one look, and fixit.py hears "stop" itself

    def close(self):
        pass
