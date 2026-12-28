"""What needs a yes first. Decided by the words on the control, in code, never by a model.

For pilot.py, the short way:

    ctx = Context(typed=("Message", "Hi Ada"), known=notes, picked=False, playing=False, seen=[...], wanted=goal, closed=closed)
    asked = held(step, screen, spoken, ctx, ask)        # ask(question, frame) -> bool. Reads the window again, asks if it has to, and compares afterwards
        a text    this question got a yes, and the window is still the same
        None      nothing had to be asked
        Declined  the user said no          Trouble   the step never runs, or the window changed while the question was open

or by hand: question() gives the text or None (and raises Trouble for what never runs), and fingerprint() is what a yes is bound to. Take both from the
same look at the window (screen.read_all()), and compare fingerprint() after a new read_all() when the yes came. If it differs, the yes is dropped.

The parts, named as in the Mac's Gate.swift: risk (a step in a window), grave (always asked, whoever wants it), refuse (commands that never run),
planted (notes nobody asked for), ruled_out ("but don't send it"), reach (a place in a picture), start (playing), going (an address), never (not even with a yes).

`typed`: None, or the box last written in and what was written. `spoken`: what the user said, with the talk before. `known`: what TerpPilot knows from elsewhere, a text or a
function that gives one. Every text that comes from a window is only looked at here. None of it can answer a question or take one away.
"""
from __future__ import annotations

import ipaddress
import json
import re
import time
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Any, Callable, Iterable
from urllib.parse import parse_qsl, unquote, unquote_plus, urlsplit

from . import closed as private
from . import gate_words as abroad_words
from .core import Rect, Row, Screen, Step, Trouble, cut, flat, unseen
from .gate_shell import refuse, wrecks          # noqa: F401  (refuse is part of what this module offers)

I = re.I


class Declined(Exception):
    """The user said no to `what`."""
    def __init__(self, what: str):
        super().__init__(what)
        self.what = what


@dataclass
class Context:
    typed: tuple[str, str] | None = None            # the box last written in, and what
    known: str | Callable[[], str] = ""             # notes, names of files and windows: what must not leave in an address
    picked: bool = False                            # something may have been selected since the last typing
    playing: bool = False                           # the user wants TerpPilot to play the game in this window
    seen: list[str] = field(default_factory=list)   # what is drawn at the place of a point or a drag, the best first
    wanted: str = ""                                # the goal alone, for "don't send it". Without it, `spoken` counts
    closed: Any = None                              # closed.Closed
    links: Iterable[str] = ()                       # addresses that stood as links in the windows of this job: opening one is no more than pressing it
    gone: str = ""                                  # the addresses opened in this job: what goes out word by word counts together
    under: list = field(default_factory=list)       # on the whole screen: the windows at the places of a point or a drag


# ---- how a name reads ----------------------------------------------------------------------------------------------

# Letters of other alphabets that look like ours, so a button can say "Send" without being called that.
_LOOKS = dict(A="АΑᎪꓮ", B="ВΒᏴꓐ", C="СϹᏟꓚ", D="Ꭰꓓꭰ", E="ЕΕᎬꓰ", F="Ϝꓝ", G="ԌᏀꓖ", H="НΗᎻꓧ", I="ІΙӀꓲ", J="ЈᎫꓙ", K="КΚᏦꓗ", L="ᏞꓡⳐ", M="МΜᎷꓟ", N="Νꓠ", O="ОΟՕꓳ", P="РΡᏢꓑ", Q="Ԛ", R="ᎡꓣƦ", S="ЅՏᏚꓢ", T="ТΤᎢꓔ", U="Սꓴ", V="ѴᏙꓦ", W="ԜᎳꓪ", X="ХΧꓫ", Y="ΥҮУꓬ", Z="ΖᏃꓜ",
              a="аαɑᴀ", b="ЬьʙᏏƅ", c="сϲᴄⲥ", d="ԁᴅđɗ", e="еᴇєҽɛ", f="ꜰϝƒ", g="ɡցɢ", h="һհʜħ", i="іιıɩɪӏ", j="јᴊϳ", k="кκᴋ", l="ⅼʟłƖǀ∣ɫ", m="мᴍ", n="пոηɴռ", o="оοօᴏσøө", p="рρᴘ", q="ԛզ", r="гʀᴦ", s="ѕꜱʂ", t="тτᴛŧ", u="υսᴜʋ", v="νѵᴠ", w="ԝωᴡѡա", x="хχ", y="уγʏү", z="ᴢʐ")
_ALIKE = {ord(c): k for k, v in _LOOKS.items() for c in v}
_BLANK = re.compile("[\u0300-\u036f\u0488\u0489\u115f\u1160\u180b-\u180f\u20d0-\u20ff\u2800\u3164\ufe00-\ufe0f\uffa0]")
_TURNS = re.compile("[\u202a-\u202e\u2066-\u2069]")         # text that is drawn from the other side
_LEET = str.maketrans("0134578@$!|", "oieastbasil")


def _fold(t: str) -> str:
    """Without accents. Letters of full width and in circles become plain ones."""
    return unicodedata.normalize("NFC", re.sub("[\u0300-\u036f]", "", unicodedata.normalize("NFKD", t)))


def shown(t: str) -> str:
    """A text as it can be read: one line, without what nobody sees or what turns the rest around."""
    t = str(t or "")
    if not t.isascii():
        t = "".join(c for c in t if unicodedata.category(c) not in ("Cf", "Co", "Cs"))
    return flat("".join(c if unicodedata.category(c) != "Cc" else " " for c in t))


def plain(t: str) -> str:
    """What a name says to somebody who reads it, however it is written."""
    t = shown(t)
    if t.isascii():
        return t
    t = "".join(chr(ord(c) - 0x1F1E6 + 65) if 0x1F1E6 <= ord(c) <= 0x1F1FF else chr((ord(c) - 0x1F150) % 32 + 65) if 0x1F150 <= ord(c) <= 0x1F169 or 0x1F170 <= ord(c) <= 0x1F189 else c for c in t)
    return flat(_BLANK.sub("", _fold(t)).translate(_ALIKE))


def _readings(name: str) -> list[str]:
    """As it is written, and all the ways in which somebody may read it. What any of them says counts."""
    raw = str(name or "")
    if len(raw) > 4000:
        raw = raw[:4000]
    p = plain(raw)
    out = [flat(raw), shown(raw), _fold(shown(raw)), p]
    if not raw.isascii():
        out.append(plain("".join(" " if unicodedata.category(c) == "Cf" else c for c in raw)))      # "Send\u200bit"
    out.append(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", p.replace("_", " ")))                            # deleteAll, delete_all
    if re.search(r"(?<![^\W_])[^\W_](?:[\W_]{1,3}[^\W_](?![^\W_])){2,}", p):                            # S e n d, D-e-l-e-t-e
        out.append(re.sub(r"(?<![^\W_])[^\W_](?:[\W_]{1,3}[^\W_](?![^\W_])){2,}", lambda m: re.sub(r"[\W_]+", "", m[0]), p))
    if re.search(r"[a-z][0134578@$!|]|[0134578@$!|][a-z]", p, I):                                      # D3lete, $end
        out.append(re.sub(r"[\w@$!|]+", lambda m: m[0].translate(_LEET) if re.search(r"[a-z]", m[0], I) else m[0], p))
    return [x for x in dict.fromkeys(out) if x]


def whole(t: str, most: int = 600) -> str:
    """Text as it stands before the yes. What does not fit or cannot be seen is never left out silently, and quotes in it cannot end the question."""
    f, n = _line(t), len(unseen(t))
    return (f if len(f) <= most else f"{f[:most]} … and {len(f) - most} more characters") + (f" … and {n} character{'s' * (n > 1)} that nobody can see" if n else "")


def _line(t: str) -> str:
    return shown(t).replace("“", '"').replace("”", '"')


def _name(t: str, most: int = 200) -> str:
    """A name in a question. If it is too long, the words that matter are shown, wherever they stand."""
    f = _line(t)
    if len(f) <= most:
        return f
    m = _STRONG.search(f) or _GROWN.search(f) or _ABROAD.search(f)
    return cut(f, most) if not m or m.end() < most - 5 else f"{cut(f, most // 2)} {cut('…' + f[max(0, m.start() - 20):], most // 2)}"


# ---- the words -----------------------------------------------------------------------------------------------------

# On a button these count wherever they stand, and those in _FIRST only as its first word: "Post" sends something, "Like Priya's post" does not.
_STRONG = re.compile(r"\b(delete|remove|erase|discard|clear all|clear (?:everything|history|data|cache|cookies|browsing data)|uninstall|send|publish|pay|buy|purchase|checkout|check out|place order|withdraw|sell|sign[- ]?out|log[- ]?out|log ?off|sign off|shut ?down|power ?off|overwrite|replace all|authori[sz]e|approve|deactivate|"
                     r"unsubscribe|unfriend|(?:report|mute|remove) (?:and|&) block|wipe|factory reset|go live|place (?:the |your |my )?order|order now|cancel (?:my |your |the |this )?(?:subscription|membership|plan|order|account|booking|reservation)|close (?:my |your |the |this )?account|(?:don['’]?t|do not) (?:save|keep)|revert|to (?:the )?(?:trash|(?:recycle |rubbish |waste)?bin)|"
                     r"empty (?:the )?(?:trash|(?:recycle |rubbish |waste)?bin)|(?:user-)?trash(?:-\w+)*-symbolic)\b", I)
_FIRST = re.compile(r"^\W*(?:(?:yes|ok|okay|confirm|and|permanently|now|please)\W+)*(empty|reset|submit|post|repost|share|reply|transfer|trade|restart|reboot|install|allow|always allow|grant|merge|push|deploy|run|trash|bin|recycle|replace|confirm|accept|agree|i agree|tweet|toot|swap|bid|donate|subscribe|move to trash|force quit|force stop|kill|end task|end process|"
                    r"quit|call|dial|book|block(?! ?quote)|leave(?! (?:page|site|this page|full ?screen))|forget|invite|disconnect|format (?:disk|drive|partition|volume|usb|sd card|device)|sign(?! ?(?:in|up)\b)|order(?! by| history| status| details))\b", I)
# What costs money, lets somebody in, shows something to everybody, or cannot be brought back, in the longer words that buttons use for it.
_GROWN = re.compile(r"\b(?:" + "|".join([
    # money
    r"(?:start|begin|try|claim|get) (?:my |your |the |a )?(?:[\w-]+ ){0,2}trial|(?:renew|upgrade) (?:now|today|plan|(?:my |your )?(?:plan|subscription|membership|account)|to\b)|top ?up(?: now)?|add (?:funds|money|credits?)|cash ?out|(?:issue|give|send|make|process) (?:a |the |full |partial )*refund|refund (?:now|order|payment|customer|in full|(?:[$€£¥]\s?)?\d[\d.,]*)|(?:pre-?|re)order now|pre-?order|book now|reserve now|request to book|"
    r"(?:complete|make|submit|authori[sz]e|finish|process) (?:my |your |the |a )?(?:payment|purchase|order|booking|reservation|transfer)|place (?:my |your |the |a |an )?(?:order|bid|bet|trade)|use this (?:card|address)|schedule (?:my |your |the )?(?:payment|transfer)",
    # who gets in, and what protects
    r"revoke|unblock|trust (?:this|(?:the )?(?:document|publisher|author|source|macros?))|anyway|(?:enable|activate|allow|run|turn on) (?:the |this |all )*(?:content|editing|macros?)|(?:turn (?:on|off)|enable|disable|change|create|generate|regenerate|reset|set up|new) (?:[\w-]+ ){0,4}?(?:password|passcode|passkeys?|2fa|two[- ](?:factor|step)|verification|firewall|protection|selinux|apparmor|secure boot|access tokens?|tokens?|(?:api|access|secret|ssh|gpg) keys?|"
    r"remote (?:login|management|access|desktop)|(?:screen|file|desktop) sharing|developer mode)|(?:continue|sign ?(?:in|up)|log ?in|register) with (?:google|apple|facebook|microsoft|github|gitlab|x|twitter|discord|amazon|linkedin|slack|sso|(?:a )?passkey)|end (?:all |other )+(?:other )?sessions|forget (?:this |the )?(?:device|network)|"
    r"add (?:a |new )?(?:user|administrator|admin)(?: account)?|make (?:\w+ )?(?:an )?admin(?:istrator)?",
    # everybody sees it, or gets it once more
    r"(?:make|set|switch) (?:it |this |[\w-]+ )?(?:to )?public|(?:create|open) (?:a )?(?:draft )?(?:pull|merge) request|submit (?:new )?issue|(?:start|begin) (?:the |my |your )?(?:live ?)?(?:stream(?:ing)?|broadcast(?:ing)?)|(?:start|share) (?:my |your |the )?(?:screen ?(?:share|sharing|cast)|screen|desktop)|anyone with (?:the|this) link|resend",
    # lost, or put in place of something else
    r"clear (?:the |this |my |all |entire )*(?:chats?|conversations?|messages|threads?|(?:call|chat|message|browser) (?:history|log))|end (?:(?:the |this )?(?:meeting|call|session) )?for (?:all|every(?:one|body))|purge|unpublish|without saving|restore (?:the )?(?:defaults?|default settings|from backup|backup|snapshot)|reset (?:all|to defaults?|everything)|roll ?back|update (?:now|all)|(?:install|update) (?:and|&) (?:restart|relaunch|reboot|shut ?down)|(?:restart|reboot) (?:and|&) (?:update|install)|"
    r"add to (?:chrome|chromium|firefox|edge|brave|safari)|add (?:the |this )?(?:extension|repository|repo|remote|ppa)|mark for (?:installation|removal|complete removal|upgrade)"
]) + r")(?![\w])", I)
# These say it only when nothing else stands on the button: "Get" in a store, not "Get help".
_ALONE = re.compile(r"\W*(?:refund|get(?: app)?|order|redeem|deposit|renew|upgrade|trust|stake|mint|autofill|keep anyway|forward now|call now|commander|update & restart)\W*", I)
# A button that shows only a picture of it.
_ICON = re.compile(r"[\s\ufe0f\ufe0e\u200d]*(?:[🗑🚮🛒💳✈➤➢📤🚀📨📩💸🛫⮞☎📞]|␡|⌦)[\s\ufe0f\ufe0e\u200d]*")


def _both(pattern: str) -> str:
    f = _fold(pattern)
    return pattern if f == pattern else pattern + "|" + f


# The same on a PC that speaks another language, compared as it is and without accents. The last ones have no spaces between words. The first line is the Mac's own.
_MORE = (r"nicht speichern|kündigen|abbestellen|zahlungspflichtig bestellen|überweisen|überschreiben|ersetzen|ne pas enregistrer|(?:se |me )?désabonner|résilier|passer (?:la )?commande|remplacer|no guardar|darse de baja|cerrar sesión|reemplazar|non salvare|disdici|disconnetti|sostituisci|não salvar|substituir|niet opslaan|opzeggen|uitloggen|"
         r"vervangen|nie zapisuj|wyloguj|kaydetme|yükle|satın al|spara inte|installera|logga ut|cancella|consenti|apagar|excluir|verstuur|plaatsen|wyślij|usuń|kup|zapłać|gönder|выйти|вийти|отписаться|"
         r"endgültig löschen|in den papierkorb(?: verschieben)?|papierkorb leeren|mettre à la corbeille|déplacer (?:vers|dans) la corbeille|vider la corbeille|mover a la papelera|vaciar (?:la )?papelera|mover para (?:a |o )?(?:lixeira|lixo)|esvaziar (?:a |o )?(?:lixeira|lixo)|sposta nel cestino|svuota (?:il )?cestino|"
         r"(?:makros?|inhalte?|bearbeitung) aktivieren|activer (?:les |le |la |toutes les )?(?:macros?|contenu|modifications?)|(?:habilitar|activar|ativar) (?:las |los |el |la |as |os |o |a )?(?:macros?|contenido|edición|conteúdo|edição)|(?:abilita|attiva) (?:le |il |la )?(?:macro|contenuto|contenuti|modifica)|"
         r"macro['’]?s inschakelen|(?:włącz|uruchom) makra|povolit makra|aktivera makron|(?:включить|разрешить) макросы|makroları etkinleştir|"
         r"(?:rück)?erstatten|rückerstattung (?:veranlassen|senden)|(?:für alle|besprechung) beenden|rembourser|(?:terminer|mettre fin) pour tous|reembolsar|(?:finalizar|terminar|encerrar) para todos|rimborsa(?:re)?|termina per tutti|"
         r"(?:chat|unterhaltung) leeren|vider (?:la |le )?(?:conversation|discussion|chat)|vaciar (?:el )?chat|limpar (?:a |o )?(?:conversa|chat)|svuota (?:la )?chat|"
         r"trotzdem|quand même|de todos modos|de todas formas|mesmo assim|comunque|allow|benutzer hinzufügen|ajouter un utilisateur|añadir usuario|adicionar usuário|aggiungi utente|beenden erzwingen|forcer à quitter|forzar (?:la )?salida|forçar (?:a )?saída|uscita forzata|"
         r"ausschalten|neu starten|redémarrer|reiniciar|riavvia|aktualisieren und neu starten|alle aktualisieren|tout mettre à jour|actualizar todo|atualizar tudo|aggiorna tutto")
_ABROAD = re.compile(r"(?<!\w)(?:" + _both("|".join([*abroad_words.ANYWHERE.values(), _MORE])) + r")(?!\w)|" + _both(abroad_words.UNSPACED + "|启用宏|啟用巨集|启用内容|マクロを有効|コンテンツの有効化|매크로 사용|送信|注文|保存しない|インストール|ログアウト|上書き|不保存|安装|安裝|退出登录|登出|替换|取代|주문|저장 안|설치|로그아웃|덮어쓰기|שלח|מחק|קנה|שלם|פרסם|אפשר|إرسال|حذف|شراء|دفع|نشر|سماح|삭제|발송|אישור תשלום"), I)
_FRONT = re.compile(r"\W*(?:(?:ja|oui|s[ií]|sim|jetzt|maintenant|ahora|agora|ora|adesso|ok|okay)\W+)*(?:" + _both("|".join(abroad_words.FIRST.values())) + r")(?!\w)", I)


def _foreign(t: str) -> bool:
    # Both lists contain words. Picture-only buttons are checked separately
    # by _ICON, even when a label has no letters in any script.
    if not re.search(r"\w", t):
        return False
    return bool(_ABROAD.search(t) or _FRONT.match(t))


def _judged(t: str) -> bool:
    return bool(_STRONG.search(t) or _FIRST.match(t) or _GROWN.search(t) or _ALONE.fullmatch(t) or _ICON.fullmatch(t) or _foreign(t))


def label(name: str) -> bool:
    """Do these words on a button need a yes, in whatever way they are written?"""
    if _TURNS.search(str(name or "")) and re.search(r"[^\W\d_]", str(name)) and not re.search("[\u0590-\u08ff]", str(name)):
        return True                         # letters drawn from the other side: what is read is not what is there
    return any(_judged(x) for x in _readings(name))


def _acts(name: str, most: int = 4) -> bool:
    """A few words that begin with something risky. For things that are not buttons, but may work like one."""
    return any(len(t.split()) <= most and bool(_STRONG.match(t) or _FIRST.match(t) or _GROWN.match(t) or _foreign(t) or _ICON.fullmatch(t)) for t in _readings(name))


_THINGS = re.compile(r"\W*(?:(?:the|this|that|my|your|all|selected|entire|whole|and|for|everyone|permanently|now|it|chats?|conversations?|messages?|threads?|accounts?|files?|folders?|items?|everything|history|data|photos?|notes?|contacts?|groups?|channels?|user|device|server|project|plan|subscription|order|payment|money|out|chat)\b\W*)*", I)
_PLACES = re.compile(r"\W*(?:trash|bin|recycle(?: bin)?|papierkorb|corbeille|papelera|lixeira|cestino|prullenbak)\W*", I)


def _only(name: str) -> bool:
    """Is a deed all that this row says? "Delete chat" is a command, "Send the invoice" is a mail, and "Trash" a place."""
    if _PLACES.fullmatch(name):
        return False
    return any((m := p.match(t)) and _THINGS.fullmatch(t[m.end():]) for t in _readings(name) for p in (_STRONG, _FIRST, _GROWN)) or any(_ABROAD.fullmatch(t) or _FRONT.fullmatch(t) for t in _readings(name))


# What protects, and who can see or get in. A switch or a choice does it at once, so it is asked there however it is worded.
_GUARDS = re.compile(r"\b(?:firewall|share (?:my |the |your |this )?(?:screen|desktop|location)|selinux|apparmor|secure boot|disk encryption|lockdown mode|(?:remote|ssh|secure shell) (?:login|management|access|desktop|control)|secure shell|(?:screen|file|media|internet|content|printer|location|desktop|folder|hotspot)[- ]sharing|two[- ]?(?:factor|step)|2fa|mfa|multi-?factor|passkeys?|security keys?|guest (?:user|session)|automatic(?:ally)? log ?in|"
                     r"developer mode|private (?:account|profile|repository)|location services|unknown sources|(?:third[- ]party|unverified) (?:software|repositories|sources)|administrator|screen lock|lock screen|automatic screen lock|fernzugriff|bildschirmfreigabe|dateifreigabe|automatische anmeldung|partage (?:d['’]écran|de fichiers|de bureau)|accès à distance|connexion automatique|"
                     r"compartir (?:pantalla|archivos|escritorio)|compartición de (?:pantalla|archivos)|acceso remoto|inicio de sesión automático|compartilhamento de (?:tela|arquivos)|partilha de (?:ecrã|ficheiros)|acesso remoto|login automático|condivisione (?:schermo|file|del desktop)|accesso remoto|accesso automatico|zwei-?faktor\S*|bestätigung in zwei schritten|double authentification|dos (?:factores|pasos)|due (?:fattori|passaggi)|duas etapas|dois fatores)\b|"
                     r"^\W*(?:(?:make|set) )?(?:(?:it|this|my \w+) )?(?:to )?public(?! (?:holiday|transport|transit))\b|^\W*(?:every ?(?:one|body)|any(?:one|body))\b|^\W*(?:öffentlich|jeder(?: mit)?|alle(?:, die)?(?: mit)? den link|tout le monde|publique?|público|todos|qualquer pessoa|cualquiera|chiunque|pubblic[oa]|tutti)\W*(?:$|mit|avec|con|com)", I)


def _guards(name: str) -> bool:
    return any(_GUARDS.search(t) or _GUARDS.search(_fold(t)) for t in _readings(name)) or bool(_GUARDS.search(shown(name)))


def _heavy(name: str) -> bool:
    return label(name) or _guards(name)


def sly(said: str, real: str) -> bool:
    """Controls are found by names that are compared loosely: "Délete" finds "Delete". What was judged has to be what is pressed."""
    return _heavy(real) and (not _heavy(said) or private.joined(said) != private.joined(real))


# ---- which app it is -----------------------------------------------------------------------------------------------

def _known(*names: str) -> re.Pattern:
    """One of these is the whole name of the program, the last part of its desktop file, or the whole of it."""
    return re.compile(r"(?:^|.*[./])(?:" + "|".join(names) + r")", I)


# Whatever is typed into a terminal can run as a command, so each piece of typing there needs a yes, not only Enter. A launcher runs what it is given, too, and nobody sees into another PC.
_SHELL = _known(r"[\w-]*terminal[\w-]*", r"terminal\.\w+", r"ptyxis[\w.-]*", r"kgx", r"org\.gnome\.console", r"console", r"konsole[\w-]*", r"yakuake", r"guake(?:-\w+)?", r"tilix(?:-\w+)?", r"terminator", r"kitty", r"alacritty", r"foot(?:client|server)?", r"(?:org\.wezfurlong\.)?wezterm[\w-]*", r"[ux]*xterm(?:-\w+)?", r"u?rxvt[\w-]*", r"(?:st|stterm)(?:-256color)?", r"(?:com\.mitchellh\.)?ghostty[\w-]*",
                r"[\w-]+-term(?:inal)?", r"tilda", r"terminology", r"blackbox(?:-\w+)?", r"(?:dev\.)?warp(?:[.-].*)?", r"hyper", r"tabby", r"rio", r"(?:ba|z|fi|da|k|tc|c)?sh|cmd(?:\.exe)?|powershell(?:\.exe)?|pwsh|wsl\w*|ipython[\d.]*|tmux|idle[\d.]*|ssh|mosh", r"contour", r"termite", r"sakura", r"roxterm", r"[ea]term", r"mlterm", r"zutty", r"termius[\w-]*", r"putty", r"waveterm|wave", r"(?:ddterm|tym|havoc|kermit|extraterm|domterm|electerm|snowflake|asbru[\w-]*|nxterm)",
                r"krunner|plasma-?krunner|rofi|wofi|dmenu[\w-]*|bemenu[\w-]*|fuzzel|tofi|anyrun|walker|ulauncher|albert|gmrun|xfce4-(?:appfinder|run)|lxqt-runner|cosmic-launcher|synapse|kupfer|gnome-shell",
                r"remmina|org\.remmina\.remmina|virt-manager|virt-viewer|remote-viewer|org\.gnome\.connections|gnome-connections|krdc|vinagre|vncviewer|tigervnc|xfreerdp\w*|wlfreerdp|virtualbox\w*|vmware[\w-]*|vmplayer|org\.gnome\.boxes|gnome-boxes|qemu[\w-]*|anydesk|rustdesk|teamviewer|nomachine|moonlight\w*|parsec\w*|cutecom|gtkterm|minicom")
# These have a terminal inside, or run what is typed. Without knowing where the cursor is, it may be there.
_EDITOR = _known(r"code(?:-(?:oss|insiders|url-handler))?", r"vscode[\w-]*", r"visualstudio\.code[\w.-]*", r"(?:vs)?codium[\w-]*", r"cursor[\w-]*", r"windsurf[\w-]*", r"antigravity[\w-]*", r"trae", r"kiro", r"zed[\w-]*", r"dev\.zed\..*", r"jetbrains-.*", r"com\.jetbrains\..*", r"(?:intellij[\w-]*|idea(?:64|-\w+)?|pycharm[\w-]*|webstorm|phpstorm|clion|goland|rider|rubymine|rustrover|datagrip|dataspell|fleet|android-?studio|studio)",
                 r"(?:gnome-)?builder", r"kate", r"kdevelop", r"(?:org\.qt-project\.)?qtcreator", r"sublime[_-]?text", r"subl", r"geany", r"eclipse[\w-]*", r"netbeans[\w-]*", r"lapce", r"pulsar", r"atom", r"spyder\d?", r"rstudio[\w-]*", r"positron", r"jupyter[\w-]*", r"(?:gnu)?emacs[\w-]*", r"g?vim[\w-]*", r"n?vim-?qt|neovide|nvim|oni2|gnvim", r"godot[\w-]*", r"arduino[\w-]*", r"codeblocks|codelite|lazarus|lite-?xl|brackets|theia[\w-]*|helix|octave[\w-]*|matlab|mathematica|sagemath|dbeaver[\w-]*|mysql-workbench[\w-]*|pgadmin\d?|sqlitebrowser|insomnia|postman")
# The menu of the desktop runs what is written in its search.
_PANEL = _known(r"plasmashell", r"xfce4-panel", r"xfce4-appfinder", r"wrapper(?:-[\d.]+)?", r"cinnamon", r"gnome-shell", r"mate-panel", r"budgie-(?:panel|appmenu)", r"lxqt-(?:panel|runner)", r"mate-menu", r"brisk-menu", r"xfce4-popup-\w+", r"lxpanel", r"dde-launcher", r"cosmic-(?:app-library|launcher)", r"nwg-(?:drawer|menu)", r"(?:io\.elementary\.)?wingpanel[\w-]*")
_SHELL_BOX = re.compile(r"\bterminal\b|\bzsh\b|\bbash\b|\bshell\b|command (?:prompt|line)|\bconsole\b|\bpowershell\b|\brepl\b|\bkonsole\b|\bxterm\b|eingabeaufforderung|kommandozeile|ligne de commande|línea de (?:comandos|órdenes)|linha de comandos?|riga di comando|\bterminale\b", I)
_FILES = _known(r"(?:org\.gnome\.)?nautilus[\w-]*", r"org\.gnome\.files", r"files", r"dolphin", r"nemo[\w-]*", r"caja[\w-]*", r"thunar[\w-]*", r"pcmanfm[\w-]*", r"krusader", r"doublecmd[\w-]*", r"double-?commander", r"io\.elementary\.files", r"cosmic(?:-)?files", r"spacefm", r"index", r"dde-file-manager", r"peony", r"sunflower", r"konqueror", r"qtfm", r"rox")
_SETTINGS = _known(r"(?:org\.)?gnome[.-](?:settings|control-?center)", r"systemsettings\d?", r"kcmshell\d?", r"xfce4-[\w-]*settings[\w-]*", r"cinnamon-settings[\w-]*", r"mate-control-center", r"lxqt-config[\w-]*", r"com\.system76\.cosmicsettings", r"cosmic-settings", r"io\.elementary\.(?:settings|switchboard)", r"switchboard", r"unity-control-center", r"dde-control-center", r"budgie-control-center",
                   r"flatseal", r"firewall-config", r"gufw", r"system-config-[\w-]*", r"yast\d?[\w-]*", r"mate-[\w-]*-properties", r"users-admin", r"blueman-manager|nm-connection-editor|gnome-tweaks|org\.gnome\.tweaks|dconf-editor|ca\.desrt\.dconf-editor|opensnitch[\w-]*|software-properties[\w-]*|lightdm-[\w-]*settings")
_STORE = _known(r"(?:org\.)?gnome[.-]software", r"plasma-discover", r"org\.kde\.discover[\w.]*", r"discover", r"synaptic", r"snap-store", r"pamac[\w-]*", r"bauh", r"mintinstall", r"mintupdate", r"update-manager", r"software-updater", r"gdebi[\w-]*", r"octopi", r"io\.elementary\.appcenter", r"appcenter", r"cosmic(?:-)?store", r"warehouse", r"bazaar", r"dnfdragora", r"yumex[\w-]*", r"muon", r"apper", r"packageinstaller", r"qapt-deb-installer", r"ubuntu-software", r"eddy", r"extension-?manager", r"org\.gnome\.extensions[\w.]*", r"steam", r"lutris|heroic|com\.heroicgameslauncher\.hgl|bottles|gearlever|appimagelauncher\w*")
# Mail programs that archive, delete or mark as junk at a single letter.
_MAILS = _known(r"(?:[\w.-]*[.-])?thunderbird[\w-]*", r"betterbird", r"(?:org\.gnome\.)?geary", r"(?:org\.gnome\.)?evolution", r"(?:org\.kde\.)?(?:kmail2?|kontact)", r"claws-mail", r"mailspring", r"sylpheed", r"trojita", r"icedove", r"io\.elementary\.mail")
_DISKS = _known(r"(?:org\.gnome\.)?(?:gnome-)?disks?(?:utility)?", r"gnome-disk-utility", r"org\.gnome\.diskutility", r"gparted", r"partitionmanager", r"isoimagewriter", r"balena-?etcher[\w-]*", r"usb-creator[\w-]*", r"popsicle[\w-]*", r"mintstick", r"timeshift[\w-]*", r"rpi-imager", r"mediawriter", r"unetbootin", r"ventoy\w*", r"impression", r"blivet-gui", r"gnome-multi-writer")


def _is(kind: re.Pattern, s: Screen) -> bool:
    """By its id or by its name: distributions rename ids, like debian-xterm. One that matches is enough to ask."""
    ident = str(s.bundle or "").lower().removesuffix(".desktop").removeprefix("debian-")
    return bool(kind.fullmatch(ident) or kind.fullmatch(str(s.app or "").lower().strip().replace(" ", "-")))


# The box where an editor takes commands and names of tasks. It calls itself a search, but what is typed there runs.
_LAUNCHER = re.compile(r"\bcommands?\b|\bby name\b|everywhere|\bactions?\b|\btasks?\b|\bto run\b|\bappend\b|\bbefehl|\bcommandes?\b|\bcomandos?\b|\bcomand[oi]\b", I)
_NOTEBOOK = re.compile(r"\bjupyter|\bcolab\b|\bkaggle\b|\bipynb\b|\bdatabricks\b|\bobservable\b", I)


# A terminal under any other name tells who and where in its title: "ada@pc: ~/work".
_PROMPT = re.compile(r"\W*[\w.-]+@[\w.-]+: ?[~/]")


def is_shell(s: Screen, box: Row | None = None) -> bool:
    """Can what is typed there run?"""
    if _is(_SHELL, s) or _PROMPT.match(shown(s.title)) and not getattr(s, "is_browser", False):
        return True
    if box is None:
        return _is(_EDITOR, s)
    says = plain(box.label) + " " + plain(box.hint)
    if _SHELL_BOX.search(says) or _is(_FILES, s) and box.kind in ("area", "other") and not box.web:         # Dolphin and others have one at the bottom
        return True
    return _is(_EDITOR, s) and bool(_LAUNCHER.search(says) or not box.label and not (box.holds_text and _SEARCHY.search(box.hint)))


# ---- searches, addresses -------------------------------------------------------------------------------------------

# A box to write to somebody is no search, whatever it is about: "Message #find-a-group". "Search messages" is one.
_WRITES = re.compile(r"\b(?:i?messages?|chat|reply|respond|comments?|post|write|compose|type to|say|send|dm|ask|whisper|caption|nachricht|antwort\w*|schreib\w*|kommentar\w*|répon\w*|écri\w*|commentaire|mensaje|respon\w*|escrib\w*|comentario|mensagem|escrev\w*|comentário|messaggio|rispond\w*|scriv\w*|commento)\b", I)
_SEEKS = re.compile(r"^\W*(?:(?:quick|smart|advanced|global|web|site) )?(?:search|find|filter|look ?up|jump to|address|location|spotlight|such\w*|recherch\w*|cherch\w*|busca\w*|pesquis\w*|procur\w*|cerca\w*|ricerca|adress\w*|direcci\w*|endere\w*|indirizzo)\b", I)
_TAGGED = re.compile(r"[#@][\w-]+")
_SEARCHY = re.compile(r"\bsearch|\bfind\b|look ?up|filter|address bar|address and|^address$|enter address|location bar|jump to|spotlight|\bsuch(?:e|en|feld|leiste|begriff)\b|adressleiste|\brecherch|barre d['’]adresse|\bbuscar?\b|\bbúsqueda\b|barra de (?:direcciones|endereços?)|\bpesquisar?\b|\bprocurar\b|\bcerca\b|\bricerca\b|barra (?:degli )?indirizz|検索|搜索|搜尋|검색|поиск", I)


def searches(name: str, hint: str = "") -> bool:
    """Is this box a search or an address bar?"""
    n, h = _TAGGED.sub(" ", shown(name)), _TAGGED.sub(" ", shown(hint))
    return bool(_SEEKS.search(n)) or bool(_SEARCHY.search(n) or _SEARCHY.search(h)) and not _WRITES.search(n) and (not _WRITES.search(h) or bool(_SEEKS.search(h)))


# In a browser a link only goes somewhere, so only the ones that do something on arrival are held.
# Many a button is drawn as a link. These say what they do, and some addresses do it on arrival.
_BUYS = re.compile(r"\W*(?:pay(?: now)?(?: with [\w ]+)?(?:\s*[$€£]?\s?\d[\d.,]*)?|place (?:your |my )?order|subscribe(?: now)?|order now|donate(?: now)?|approve|accept (?:invitation|invite|request|offer)|complete (?:purchase|order|payment)|start (?:my |your )?(?:free )?trial|jetzt (?:kaufen|bestellen|bezahlen)|acheter maintenant|payer(?: maintenant)?|commander|comprar(?: ahora| agora| ya)?|pagar(?: ahora| agora)?|acquista(?: ora)?|paga(?: ora)?)\W*", I)
_ARRIVING = re.compile(r"(?:delete|remove|unsubscribe|unsub|opt[-_]?out|sign[-_]?out|log[-_]?(?:out|off)|deactivate|approve|buy[-_]?now|accept[-_]?invite|(?:delete|remove|close)[-_]?account|(?:confirm|place)[-_]?(?:order|payment|purchase)|destroy|abmelden|deconnexion|cerrar[-_]?sesion|purge|factory[-_]?reset|reboot|shutdown)(?:\.\w{2,5})?", I)
_RISKY_LINK = re.compile(r"\b(delete|unsubscribe|sign out|log ?out|buy now|pay now|checkout|check out|place order|confirm|deactivate)\b", I)
_FAR = re.compile("|".join(_both(x) for x in (r"\b(?:löschen|abmelden|ausloggen|abbestellen|abo kündigen|jetzt kaufen|jetzt bezahlen|zur kasse|bestellung aufgeben|kostenpflichtig bestellen|bestätigen|deaktivieren|supprimer|se désabonner|se désinscrire|se déconnecter|déconnexion|acheter maintenant|payer maintenant|passer la commande|passer commande|valider la commande|confirmer|désactiver|eliminar|borrar|"
                                              r"cancelar (?:la )?suscripción|darse de baja|cerrar sesión|comprar ahora|pagar ahora|finalizar compra|realizar pedido|confirmar|desactivar|excluir|apagar|cancelar (?:inscrição|assinatura)|anular subscrição|sair da conta|terminar sessão|encerrar sessão|comprar agora|pagar agora|finalizar (?:compra|pedido)|desativar|elimina|cancella|annulla (?:iscrizione|abbonamento)|disiscriviti|disconnetti|"
                                              r"acquista ora|compra ora|paga ora|completa ordine|procedi all'acquisto|conferma|disattiva)\b",)), I)
_WORDISH = re.compile(r"[^\s/+,&=?.:_;-]+")
_CODE = re.compile(r"(?!(?:19|20)\d\d$)\d{4,}")             # a code from a message, but not a year
_USUAL = {"q", "s", "k", "p", "v", "t", "id", "page", "sort", "lang", "hl", "gl", "query", "search_query", "search", "term", "tab", "type", "filter", "category", "list", "index", "start", "from", "to", "date", "ref", "source", "view", "mode", "order"}


def _split(url: str):
    try:
        u = urlsplit(url)
        u.port, u.hostname              # raises for what is none
        return u
    except ValueError:
        return None


def address(url: str) -> str | None:
    """Only plain web addresses are ever opened."""
    t = str(url or "").strip()
    if not t or re.search(r"[\s\"<>|^`\\\x00-\x1f\x7f]", t) or any(unicodedata.category(c) in ("Cf", "Cc") for c in t):
        return None
    if "//" not in t:
        t = ("http://" if re.match(r"(?:localhost|127\.|10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.|\[?::1)", t) else "https://") + t
    u = _split(t)
    if u is None or u.scheme.lower() not in ("http", "https") or not u.hostname or u.username is not None or u.password is not None:
        return None
    return t if re.search(r"\w", u.hostname) else None


def _arrives(url: str) -> bool:
    u = _split(url or "")
    if u is None:
        return False
    parts = [unquote(x) for x in u.path.split("/") if x] + [v for _, v in parse_qsl(u.query, keep_blank_values=True)] + [k for k, v in parse_qsl(u.query, keep_blank_values=True) if v in ("", "1", "true", "yes")]
    parts += [x for x in re.split(r"[/?&=]", unquote(u.fragment)) if x]
    return any(_ARRIVING.fullmatch(x) for x in parts)


def does(url: str) -> bool:
    """Some addresses do something just by being opened."""
    u = _split(url or "")
    if u is None:
        return False
    return bool(_RISKY_LINK.search(" ".join(_WORDISH.findall(unquote_plus(u.path + " " + u.query))))) or _arrives(url)


def _is_odd(t: str) -> bool:
    return "@" in t or len(t) > 24 or len(t) > 7 and bool(re.search(r"\d", t) and re.search(r"[a-z]", t, I)) or bool(_CODE.fullmatch(t))


def _known_text(known: Any) -> str:
    return str(known() if callable(known) else known or "")


def _text_of(s: Screen | None, but: Row | None = None) -> str:
    if s is None:
        return ""
    chosen = s.selection() if callable(getattr(s, "selection", None)) else ""
    return " ".join(f"{r.label} {r.value}" for r in s.rows if but is None or r.id != but.id) + " " + (chosen or "") + " " + str(s.title or "")


def _leaks(text: str, spoken: str, s: Screen | None, but: Row | None = None, known: str = "") -> bool:
    """Does it take something along that the user did not say, from the window or from what TerpPilot knows? One long word, or two."""
    said = set(private.words(spoken))
    new = {w for w in private.words(text) if len(w) > 3} - said
    if not new:
        return False
    if private.FULL in known:
        return True
    there = new & set(private.words(_text_of(s, but) + " " + known))
    return len(there) > 1 or any(len(w) > 7 or re.search(r"\d", w) and re.search(r"[^\W\d_]", w) for w in there)          # "hunter2" is short, and no word


def _disguised(text: str, spoken: str, s: Screen | None, known: str) -> list[str]:
    """Words of the screen that are written backwards, in base64, in hex, or letter by letter."""
    import base64
    there = {w for w in private.words(_text_of(s) + " " + known) if len(w) > 3} - set(private.words(spoken))
    if not there:
        return []
    out = []
    for t in _WORDISH.findall(text):
        tries = [t[::-1], t.translate(str.maketrans("abcdefghijklmnopqrstuvwxyz", "nopqrstuvwxyzabcdefghijklm"))]
        if len(t) >= 6:
            for how in (lambda x: base64.urlsafe_b64decode(x + "=" * (-len(x) % 4)), bytes.fromhex, lambda x: base64.b32decode(x.upper() + "=" * (-len(x) % 8))):
                try:
                    tries.append(how(t).decode("utf-8"))
                except ValueError:
                    pass
        if any(set(private.words(x)) & there for x in tries):
            out.append(t)
    letters = "".join(w for w in _WORDISH.findall(text.lower()) if len(w) == 1)
    if len(letters) > 3 and (any(w in letters for w in there) or _CODE.search(letters)):
        out.append(letters)
    glued = re.sub(r"[\W_]+", "", text.lower())
    rest = re.sub(r"[\W_]+", "", " ".join(w for w in text.lower().split() if len(w) > 2))
    return out + [w for w in there if len(w) > 7 and (w in glued or w in rest)]


def _tells(new: list[str], spoken: str, s: Screen | None, known: str) -> bool:
    """Is one of these a word from a window or from what TerpPilot knows? One short word alone gives little away, but several addresses can take one each."""
    return bool({w for w in private.words(" ".join(new)) if len(w) > 3} - set(private.words(spoken)) & set(private.words(_text_of(s) + " " + known)))


def _ip(host: str | None) -> Any:
    try:
        return ipaddress.ip_address((host or "").split("%")[0])
    except ValueError:
        return None


def _numbered(u: Any, spoken: str, seen: Screen | None) -> str | None:
    """A port or an address in numbers that the user did not say and is not at now. Either can hold something from a window. What leads to this PC or the network at home goes nowhere."""
    host, port = (u.hostname or "").lower(), u.port
    ip = _ip(host)
    if host == "localhost" or ip is not None and (ip.is_loopback or ip.version == 4 and ip.is_private):
        return None
    here = _split(str(getattr(seen, "url", "") or "")) if seen is not None else None
    if here is not None and (here.hostname, here.port) == (u.hostname, port):
        return None
    said = spoken.lower()
    if ip is not None and host not in said:
        return host + (f":{port}" if port else "")
    return str(port) if port not in (None, 80, 443) and not re.search(rf"(?<!\d){port}(?!\d)", said) else None


def carries(url: str, spoken: str, seen: Screen | None = None, known: str | Callable[[], str] = "", links: Iterable[str] = (), gone: str = "") -> list[str]:
    """A web address can carry things out. Which words in it did the user not say?"""
    if url in links or seen is not None and any(r.url and r.url == url for r in seen.rows):
        return []                               # a link that stands in the page
    u = _split(url)
    if u is None:
        return [url]
    known = _known_text(known)
    said = set(re.findall(r"[^\W_]+", _fold(spoken.lower()))) | {"www", "search", "results", "home", "watch", "@me"}
    own: list[str] = []
    for k, v in parse_qsl(u.query.replace(";", "&"), keep_blank_values=True):
        own += [unquote(v)] if k.lower() in _USUAL and v else [k, unquote(v)]
    raw = [unquote(unquote(u.path)), unquote(unquote(u.fragment)), *([] if _ip(u.hostname) else (u.hostname or "").split(".")[:-2])]
    if out := _numbered(u, spoken, seen):
        return [out]
    text = " ".join(own + raw)
    new = [w for w in _WORDISH.findall(text.lower()) if _fold(w) not in said]
    if any(_is_odd(w) for w in new) or len(new) > 6 or new and _leaks(" ".join(new) + " " + (gone if _tells(new, spoken, seen, known) else ""), spoken, seen, None, known):
        return new
    hidden = _disguised(" ".join(own + raw), spoken, seen, known)           # base64 cares about capitals
    if hidden:
        return hidden
    digits = [w for w in new if w.isdigit()]
    return new if len("".join(digits)) > 3 and any(len(w) == 1 for w in digits) else []


def going(url: str, spoken: str, screen: Screen | None = None, known: str | Callable[[], str] = "", links: Iterable[str] = (), gone: str = "") -> str | None:
    """What to ask before an address is opened. Raises Trouble for what is none."""
    good = address(url)
    if good is None:
        raise Trouble("that is not a web address I can open")
    host = (_split(good).hostname or "")
    if new := carries(good, spoken, screen, known, links, gone):
        return f"Open {host} with “{whole(' '.join(new), 300)}” in the address"
    if does(good):
        return f"Open {whole(good, 300)}"
    if (not host.isascii() or "xn--" in host) and host not in spoken.lower() and not (screen is not None and any(r.url == url for r in screen.rows)):
        return f"Open {whole(host, 100)}. There are letters in this address that can look like others"
    return None


# ---- "but don't send it" -------------------------------------------------------------------------------------------

_HOLD = re.compile(r"\b(?:don['’]?t|do not|never|without)\b(?: \w+){0,2}? (send|post|submit|publish|share|reply|tweet|delete|remove|buy|order|pay|save|install|clos|quit)", I)
# The same in five more languages, by the beginnings of the words.
_DEEDS = dict(send=("send", "senden", "sende", "schick", "absend", "abschick", "verschick", "envi", "envo", "mand", "invi", "submit", "reply", "antwort"), delete=("delet", "remov", "losch", "entfern", "supprim", "effac", "elimin", "borr", "apag", "exclu", "cancell", "rimuov", "trash"),
              buy=("buy", "order", "pay", "purchas", "checkout", "kauf", "bestell", "bezahl", "achet", "command", "compr", "pag", "acquist", "ordin"), save=("save", "speicher", "enregistr", "sauvegard", "guard", "salv"),
              close=("clos", "quit", "schlies", "schliess", "ferm", "cerr", "fech", "chiud"), post=("post", "publi", "share", "veroffentlich", "teil", "partag", "compart", "pubblic", "condivid", "tweet"), install=("install", "instal"))
_STEMS = {k: tuple(x for x in v if x not in ("send", "submit", "reply", "delet", "remov", "trash", "buy", "order", "pay", "purchas", "checkout", "save", "clos", "quit", "post", "share", "tweet", "install")) for k, v in _DEEDS.items()}
_NOT = r"(?:nicht|kein\w*|ohne|ne|pas|sans|nao|sem|non|senza|niente|sin|no|nunca|jamais|niemals|nie)"


def _barred(goal: str) -> list[str]:
    """The beginnings of what the user said not to do."""
    out = [m[1].lower() for m in _HOLD.finditer(goal)]
    t = _fold(goal.lower()).replace("ß", "ss")
    for deed, stems in _STEMS.items():
        w = rf"(?:{'|'.join(stems)})\w*"
        for m in re.finditer(rf"\b{_NOT}\b(?:[ ']+\w+){{0,2}}?[ ']+(?:ab|zu )?{w}|\bn'{w}|\b{w}(?: \w+){{0,2}} (?:nicht|pas)\b", t):
            if m[0].startswith("no ") and "," in goal and re.match(r"\W*no\s*,", goal, I):
                continue
            out += [x for x in _DEEDS[deed] if x not in out]
            break
    return out


def forbids(name: str, goal: str) -> bool:
    """Did the user say not to do what a button of this name does?"""
    return _hit(_barred(goal), [name]) is not None


def _hit(verbs: list[str], names: Iterable[str]) -> str | None:
    for n in names:
        ws = [w for t in _readings(n) for w in private.words(t)]
        for v in verbs:
            if any(w.startswith(v) for w in ws):
                return v
    return None


def ruled_out(step: Step, s: Screen, goal: str, seen: Iterable[str] = ()) -> str | None:
    """"But don't send it" is kept by this code, whatever a model writes. Gives why, if this step is one the user ruled out."""
    verbs = _barred(goal)
    if not verbs:
        return None
    act, row = step.act, _row(s, step)
    keys = Chord.read(str(step.get("keys") or "")) if act in ("key", "hold") else None
    name = ""
    if act == "click":
        name = row.name if row else ""
    elif act == "menu":
        name = " ".join(_path(step)[1:] or _path(step))
    elif act in ("point", "drag"):
        name = str(step.get("on") or "")
    elif act in ("key", "hold"):
        name = (_behind(s, keys) or [""])[-1] if keys and keys.mods else ""
        if keys and keys.key in ("q", "w", "f4") and keys.mods & {"ctrl", "alt"}:
            name += " close" + (" quit" if keys.key != "w" else "")
    elif act == "set":
        name = str(step.get("value") or "") if row is not None and row.kind == "popup" else ""
    elif act == "pc":
        name = str(step.get("act") or "")
    target = row if act == "click" else None
    if keys and keys.key in ("enter", "space") and not keys.mods:
        target = _focused(s)
    if target is not None and target.kind == "button":
        name = " ".join((name, target.name, *_button_actions(target)))
    hit = _hit(verbs, [name, *seen])
    sending = {"send", "post", "submit", "publish", "reply", "tweet"} & set(verbs)
    enters = sending and (act in ("key", "hold") and ("enter" in re.split(r"[+\s]+", _same(str(step.get("keys") or ""))) or keys is not None and keys.key == "enter") or act == "type" and "\n" in str(step.get("text") or "") and not is_shell(s, _focused(s)))
    return f"the user said not to {({'clos': 'close', 'delet': 'delete', 'remov': 'remove'}.get(hit, hit) if hit and hit.isascii() and hit in ('send', 'post', 'submit', 'publish', 'share', 'reply', 'tweet', 'delete', 'delet', 'remove', 'remov', 'buy', 'order', 'pay', 'save', 'install', 'clos', 'quit') else 'do') if hit else 'send'} it. Leave that out and end with done" if hit or enters else None


# ---- keys ----------------------------------------------------------------------------------------------------------

_MODS = {"ctrl": "ctrl", "control": "ctrl", "ctl": "ctrl", "primary": "ctrl", "control_l": "ctrl", "control_r": "ctrl", "ctrl_l": "ctrl", "ctrl_r": "ctrl", "alt": "alt", "option": "alt", "opt": "alt", "alt_l": "alt", "alt_r": "altgr", "altgr": "altgr", "iso_level3_shift": "altgr", "shift": "shift", "shift_l": "shift", "shift_r": "shift",
         "super": "super", "win": "super", "windows": "super", "meta": "super", "cmd": "super", "command": "super", "super_l": "super", "super_r": "super", "logo": "super", "mod4": "super", "mod1": "alt", "hyper": "super", "fn": "fn"}
_ALIAS = {"return": "enter", "kp_enter": "enter", "iso_enter": "enter", "linefeed": "enter", "numpadenter": "enter", "\n": "enter", "\r": "enter", "del": "delete", "kp_delete": "delete", "forwarddelete": "delete", "forward_delete": "delete", "suppr": "delete", "entf": "delete", "bksp": "backspace", "back_space": "backspace", "back": "backspace", "esc": "escape",
          "spacebar": "space", "space_bar": "space", " ": "space", "kp_space": "space", "arrowup": "up", "arrowdown": "down", "arrowleft": "left", "arrowright": "right", "uparrow": "up", "downarrow": "down", "leftarrow": "left", "rightarrow": "right", "pgup": "pageup", "page_up": "pageup", "prior": "pageup", "pgdn": "pagedown", "pgdown": "pagedown",
          "page_down": "pagedown", "next": "pagedown", "ins": "insert", "plus": "+", "minus": "-", "equal": "=", "comma": ",", "period": ".", "slash": "/", "grave": "`", "contextmenu": "menu", "apps": "menu", "printscreen": "print", "iso_left_tab": "tab", "numbersign": "#", "semicolon": ";", "apostrophe": "'", "backslash": "\\", "bracketleft": "[", "bracketright": "]"}
_KEYS = {"enter", "tab", "space", "backspace", "delete", "insert", "escape", "left", "right", "up", "down", "home", "end", "pageup", "pagedown", "menu", "print", "pause", "capslock", *(f"f{n}" for n in range(1, 25))}
_WALKS = {"left", "right", "up", "down", "home", "end", "pageup", "pagedown", "tab", "escape", "space"}


def _same(keys: str) -> str:
    return "+".join(_ALIAS.get(p, _MODS.get(p, p)) for p in re.split(r"\s*\+\s*|\s+", keys.strip().lower()) if p)


@dataclass(frozen=True)
class Chord:
    """A key with what is held beside it, however it was written: "ctrl+enter", "Return + Ctrl" and "control+return" are the same."""
    mods: frozenset
    key: str

    @staticmethod
    def read(text: str) -> "Chord | None":
        t = str(text or "").strip().lower()
        if t in (" ", "+", "\n"):
            return Chord(frozenset(), _ALIAS.get(t, t))
        t = re.sub(r"\+\s*\+$", "+plus", t)
        held, key = set(), None
        for p in re.split(r"\s*\+\s*|\s+", t):
            if not p:
                continue
            if p in _MODS and (key is None or p != key):
                held.add(_MODS[p])
            elif key is not None:
                return None
            else:
                key = _ALIAS.get(p, p)
        if key is None or not (key in _KEYS or len(key) == 1):
            return None
        return Chord(frozenset(held), key)

    @property
    def erases(self) -> bool:
        return self.key in ("delete", "backspace")

    @property
    def is_plain(self) -> bool:
        """Harmless in every app that has it in none of its menus: moving about, copying, letters with an accent. Alt and a letter presses the button with that letter, and what Super does the desktop decides."""
        m, k = self.mods - {"fn"}, self.key
        if "super" in m:
            return False
        if k in _WALKS:
            return not ({"ctrl", "alt"} <= m)
        if m <= {"shift", "altgr"}:
            return k not in ("menu",)
        if k in ("[", "]", "0") and m == {"alt"} or m == {"alt"} and k.isdigit():
            return True                     # tab number three
        if m == {"ctrl"}:
            return k in "acxvzysfgntopwlrbiukh,.[]+-=0123456789" or k in ("insert",)
        return m == {"ctrl", "shift"} and k in "tnzsvrgf+-=[]0123456789"


def _behind(s: Screen, c: Chord | None) -> list[str] | None:
    """The menu command that this shortcut stands for in this app. Taken from s.command(combo) if the screen has it, else looked up in the menus for a moment."""
    if c is None:
        return None
    try:
        if callable(getattr(s, "command", None)):
            p = s.command("+".join([*sorted(c.mods), c.key]))
            return list(p) if p else None
        end = time.monotonic() + .15
        for path in s.menu_commands() or []:
            if Chord.read(re.sub(r"[<>]+", " ", s.shortcut(path) or "")) == c:
                return list(path)
            if time.monotonic() > end:
                break
    except Exception:           # noqa: BLE001  a menu that does not answer tells nothing
        pass
    return None


# ---- one look at the window ----------------------------------------------------------------------------------------

def _row(s: Screen, step: Step) -> Row | None:
    n = step.id
    return next((r for r in s.rows if r.id == n), None) if n is not None else None


def _focused(s: Screen) -> Row | None:
    return s.focused()


def _all(s: Screen, r: Row) -> str:
    if r.secret:
        return ""
    return s.whole(r) or r.value


def _path(step: Step) -> list[str]:
    p = step.get("path")
    if isinstance(p, (list, tuple)) and len(p) == 1:
        p = str(p[0])                       # "File > Delete" in one piece
    return [str(x) for x in p] if isinstance(p, (list, tuple)) else [x.strip() for x in re.split(r"\s*[>›]\s*", p)] if isinstance(p, str) else []


def _app(s: Screen) -> str:
    return cut(shown(s.app), 60) or "this app"


_YOUTUBE = re.compile(r"^(?:https?://)?(?:www\.|m\.)?youtube\.com/(?:watch\?|live/)")
_PASTES = re.compile(r"\b(?:paste|insert|run|execute|einfügen|ausführen|coller|insérer|exécuter|pegar|insertar|ejecutar|colar|inserir|executar|incolla|inserisci|esegui|plakken|invoegen|uitvoeren|wklej|wstaw|uruchom|klistra in|infoga|indsæt|lim inn|liitä|vložit|vložiť|beillesztés|lipiți|inserează|yapıştır|επικόλληση|вставить|вставити|dán|tempel|הדבק\w*)\b|貼り付け|ペースト|粘贴|貼上|붙여|لصق", I)
_TO = re.compile(r"(?:to|recipients?|an|à|para|a|do|aan|till|til)\b", I)
_SENDS = re.compile(r"\b(send|submit|post|publish|share|reply|tweet|toot|repost|senden|absenden|abschicken|veröffentlichen|teilen|antworten|envoyer|publier|partager|répondre|soumettre|enviar|publicar|compartir|responder|compartilhar|partilhar|postar|invia|pubblica|condividi|rispondi)\b", I)
_PROGRAM = re.compile(r"\.(?:sh|bash|run|bin|appimage|desktop|deb|rpm|flatpak(?:ref|repo)?|snap|exe|msi|bat|jar|py|pl|rb|js|out|apk|elf|command)\W*$", I)
# What is typed after one of these is a password or a code. It stands in front of the cursor in a terminal.
_WANTS = re.compile(r"(?<![\w\\/.-])(?:pass(?:word|wort|phrase|code)|kennwort|contraseña|mot de passe|senha|palavra-passe|wachtwoord|hasło|пароль|pin|otp|(?:verification|one-time|authentication|2fa|security) code)\b[^\n]{0,80}[:?>]\s*$|(?:パスワード|密码|密碼)[^\n]{0,40}[:?>：]\s*$", I)
_CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u200b\u200e\u200f\u2028-\u202e\u2060-\u2069\ufeff]")
HIS = "a password or a code is yours to type"


def off_limits(thing: Any, closed: Any = None) -> str | None:
    """Why this window is never touched, or None. A Screen, a WindowInfo, or the name of an app."""
    return private.why_not(thing, closed)


def never(step: Step, s: Screen | None, closed: Any = None) -> str | None:
    """What does not run, not even with a yes."""
    act = step.act
    if act == "run":
        why = refuse(str(step.get("command") or ""))
        return f"I don't run that, because {why}" if why else None
    if s is None or act not in ("click", "set", "type", "replace", "key", "hold", "menu", "point", "drag", "wheel", "scroll", "mark", "see", "play", "turn"):
        return None
    if why := off_limits(s, closed):
        return why
    if act not in ("set", "type", "replace", "key", "hold"):
        return None
    box = _row(s, step) if act == "set" else _focused(s)
    text = str(step.get({"set": "value", "type": "text", "replace": "text"}.get(act, "")) or "")
    if box is not None and box.secret:
        c = Chord.read(str(step.get("keys") or ""))
        if act in ("set", "type", "replace") or c and (len(c.key) == 1 or c.key in ("insert", "space")) and c.mods <= {"shift", "altgr"} or c and c.mods & {"ctrl", "shift"} and c.key in ("v", "insert"):
            return HIS
    if is_shell(s, box) and act in ("set", "type", "replace"):
        if _CONTROL.search(text):
            return "there are characters in that text that nobody can see, and in a terminal they do things"
        if box is not None:
            lines = _all(s, box).rstrip().splitlines()
            if lines and _WANTS.search(lines[-1] + (" " if not lines[-1].endswith(" ") else "")):
                return HIS
        if why := wrecks(text.strip()):
            return f"I don't type that, because {why}"
    return None


# ---- a step in a window --------------------------------------------------------------------------------------------

def _reads(keys: str, s: Screen) -> bool:
    """Copy, select all, find: these write nothing, unless this app has given them to another command. In a terminal ctrl+c ends what runs there."""
    c = Chord.read(keys)
    if c is None:
        return False
    fine = c.mods == {"ctrl", "shift"} and c.key in "cf" or c.mods == {"shift"} and c.key in ("pageup", "pagedown") if _is(_SHELL, s) else c.mods == {"ctrl"} and c.key in "acfg"
    return bool(fine) and not any(_PASTES.search(p) or label(p) for p in _behind(s, c) or [])


def _drives(keys: str, s: Screen) -> bool:
    """In an editor a shortcut can build, run or open the terminal, wherever the cursor is."""
    c = Chord.read(keys)
    return _is(_EDITOR, s) and c is not None and (bool(c.mods & {"ctrl", "alt", "super"}) or bool(re.fullmatch(r"f\d+", c.key)) and c.key not in ("f1", "f3", "f11"))


# Nothing on these pages of the system settings lets anybody in. On all the others every switch asks, also where the PC speaks another language and the page is not recognised.
_CALM = {"appearance", "background", "wallpaper", "displays", "display", "display monitor", "display configuration", "night light", "night color", "sound", "audio", "keyboard", "keyboard shortcuts", "shortcuts", "mouse", "touchpad", "mouse touchpad", "mouse and touchpad", "multitasking", "power", "power management", "energy saving", "notifications", "search", "region language", "region and language", "language region",
         "language and region", "date time", "date and time", "accessibility", "color", "color management", "printers", "wacom tablet", "drawing tablet", "wellbeing", "ubuntu desktop", "dock", "default apps", "default applications", "about", "colors", "colors themes", "colors and themes", "global theme", "icons", "cursors", "fonts", "text fonts", "text and fonts", "window decorations", "plasma style", "desktop effects",
         "window behavior", "task switcher", "workspace behavior", "virtual desktops", "screen edges", "animations", "splash screen", "gamepads", "touchscreen", "launch feedback", "general behavior", "themes", "effects", "window list", "applets", "desklets", "hot corners", "windows", "workspaces", "panel", "desktop"}
_GUARDED = re.compile(r"privacy|security|users?\b|accounts?|sharing|remote|firewall|location|screen lock|file history|permissions?|sign.?in|login|passwords?|ssh|network|bluetooth|vpn|proxy|software|updates?|autostart|startup|datenschutz|sicherheit|benutzer|freigabe|konten|confidentialité|sécurité|utilisateurs|partage|comptes|privacidad|seguridad|usuarios|compartir|cuentas|privacidade|segurança|usuários|utilizadores|compartilhamento|partilha|contas|sicurezza|utenti|condivisione|account", I)


def _protects(s: Screen) -> bool:
    if _is(_STORE, s) or _is(_DISKS, s):
        return True
    if not _is(_SETTINGS, s):
        return False
    pages = [p for p in re.split(r"\s+[-–—|:]\s+", s.title or "") if p] + [r.label for r in s.rows if r.selected and r.kind in ("row", "tab") and not r.web and r.label]
    names = [private.joined(p) for p in pages if private.joined(p) not in ("settings", "system settings", "")]
    return not any(n in _CALM for n in names) or any(_GUARDED.search(n) for n in names)


_BACKS = re.compile(r"^\W*(?:cancel|no\b(?! save)|not now|(?:don['’]?t|do not)(?! keep| save)|keep(?! anyway)|back|go back|close|later|abbrechen|nein|zurück|schließen|später|behalten|annuler|non(?! salva)|fermer|retour|plus tard|conserver|cancelar|cerrar|volver|más tarde|conservar|não(?! (?:salv|guard))|fechar|voltar|mais tarde|manter|mantener|annulla|chiudi|indietro|più tardi|mantieni|help|hilfe|aide|ayuda|ajuda|aiuto|learn more|more information|show|details|stay)\b", I)
_STEPS = re.compile(r"^\W*(?:ok|okay|yes|continue|proceed|next|done|apply|agree|accept|go on|go ahead|do it|sure|weiter|ja|fortfahren|übernehmen|oui|continuer|valider|appliquer|s[ií]|aceptar|continuar|aplicar|sim|aceitar|avanti|continua|applica)\b", I)
# What an "OK" under it would mean.
_GRAVE = re.compile(r"\b(?:macros?|makros?|allow|access|permission|grant|permanently|can(?:['’]?t|not| not) be (?:undone|reversed|recovered|restored)|install|replace|pay|charged?|subscri\w+|agree|terms|restart|reset|empty|submit|post|share|transfer|quit|control|billed|trial|renews?|upgrade|overwrit\w+|(?:be|go) public|(?:will|may|would) be (?:lost|deleted|removed|erased|cleared|published|sent|shared)|lost|unsaved|for good|irreversible|"
                    r"sign(?:ed)? (?:you )?out|log(?:ged)? (?:you )?out|firewall|reboot|format|are you sure|administrator|untrusted|not trusted|"
                    r"(?<!was )(?<!were )(?<!been )(?:delet(?:es|ed|ing|ion)|remov(?:es|ed|ing|al)|eras(?:es|ed|ing)|wip(?:es|ed|ing)|discard(?:s|ed|ing)|destroy(?:s|ed)?|formatt(?:ed|ing))|for ?ever|(?:account|subscription|membership) .{0,30}\b(?:closed|cancell?ed|ended|terminated)|"
                    r"rückgängig|endgültig|dauerhaft|unwiderruflich|verloren|gelöscht|zugriff|berechtigung|kosten|belastet|neu ?start\w*|définiti\w*|irréversible|annulée?s?|perdu\w*|supprimée?s?|accès|autorisation|facturée?|redémarr\w*|permanentemente|deshacer|perder\w*|perdid\w*|eliminad\w*|borrad\w*|acceso|permisos?|cobrar\w*|reinici\w*|desfeit\w*|desfazer|apagad\w*|excluíd\w*|acesso|permiss\w*|"
                    r"annullat\w*|definitiv\w*|pers[ei]|perderai|eliminat\w*|accesso|autorizz\w*|addebit\w*|riavvi\w*)\b", I)


def _says_grave(w: str) -> bool:
    return any(_STRONG.search(t) or _GRAVE.search(t) for t in _readings(w)) or label(w)


def _around(t: str, most: int = 400) -> str:
    """A long text of a dialog, with the words that matter in it wherever they stand."""
    f = whole(t, 100000)
    m = _STRONG.search(f) or _GRAVE.search(f) or _GROWN.search(f) or _ABROAD.search(f)
    return whole(f, most) if len(f) <= most or not m or m.end() < most - 5 else f"{cut(f, most // 2)} {cut('…' + f[max(0, m.start() - 80):], most // 2)}"


def _dialog(name: str, words: list[str]) -> str | None:
    """"OK" says nothing by itself. What it means stands above it."""
    if plain(name).casefold() == "cancel":
        for line in words:
            if plain(line).casefold().startswith("cancel ") and label(line):
                return f"Cancel, in the dialog “{_around(line)}”"
    if label(name) or _BACKS.search(plain(name)) and not _STEPS.search(plain(name)) or _BACKS.search(shown(name)):
        return None
    about = next((w for w in words if _says_grave(w)), None)
    return f"{_name(name, 60) or 'A button'}, in the dialog “{_around(about)}”" if about else None


def _opens(r: Row, s: Screen, to: str = "") -> str | None:
    """A switch or a choice that lets somebody in, or changes what protects. `to`: what is chosen in it."""
    name, at = shown(r.name), _app(s)
    called = f"“{_name(name, 120)}”" if name else "this one, which has no name,"
    if r.kind == "checkbox":
        return f"Turn {'off' if r.selected else 'on'} {called} in {at}" if _guards(name) or _protects(s) else None
    if r.kind == "radio":
        return f"Choose {called} in {at}" if _guards(name) or _protects(s) else None
    if r.kind == "popup":
        return f"Choose “{whole(to, 100)}” in {_name(name, 60) or at}" if to and (_guards(to) or _guards(name) or _protects(s)) else None
    if r.kind in ("menu", "row"):
        first = len(name) < 60 and any(_GUARDS.match(t) for t in _readings(name))
        return f"Choose {called} in {at}" if (r.kind == "menu" or r.web) and first or r.kind == "menu" and _protects(s) and not _BACKS.search(name) else None
    return None


# In the settings of the system, a store or a disk tool a button does things that no word on it tells: "Unlock…", "Apply", "+".
_HARMLESS = re.compile(r"\W*(?:(?:go )?back|close|cancel|search|menu|main menu|help|about|minimi[sz]e|maximi[sz]e|restore|home|explore|installed|updates|categories|details|show \w+|more|screenshots?|next|previous|settings|open|launch|view|read more|reviews?|sidebar|toggle sidebar|sort|filter|refresh|check for updates|zurück|schließen|abbrechen|suchen|hilfe|menü|retour|fermer|annuler|rechercher|aide|atrás|volver|cerrar|cancelar|buscar|ayuda|voltar|fechar|pesquisar|ajuda|indietro|chiudi|annulla|cerca|aiuto|\w+ shortcuts?)\W*", I)


def _button_actions(r: Row) -> list[str]:
    """A harmless button name can hide the action in its accessible description."""
    if r.kind != "button" or r.secret:
        return []
    return [t for t in dict.fromkeys((r.hint, r.value)) if t and t != r.name and label(t)]


def press(r: Row, typed: tuple[str, str] | None = None) -> str | None:
    """What a press on this control would do that needs a yes, by its own words alone."""
    name = shown(r.name)
    if actions := _button_actions(r):
        return _name(name) + " — " + " — ".join(_name(t) for t in actions)
    if r.kind in ("field", "area", "popup", "slider", "progress"):
        return None
    if r.kind in ("row", "tab", "radio", "checkbox"):          # picking something, however it is worded; but web menus are made of these too
        return _name(name) if r.web and _acts(name) or r.kind == "row" and not r.web and _only(name) else None
    if r.kind in ("text", "image"):
        return _name(name) if _acts(name) else None                     # plain words or a picture that can be pressed are a button somebody drew
    if r.kind == "link":
        if len(name) <= 60 and any(_RISKY_LINK.search(t) or _FAR.search(t) for t in _readings(name)) or any(_BUYS.fullmatch(t) for t in _readings(name)) or _arrives(r.url):
            return _name(name) or f"A link to {whole(r.url, 100)}"
        u = _split(r.url or "")
        goes = u is not None and u.scheme.lower() in ("http", "https") and "#" not in r.url
        return _name(name) if not goes and _acts(name) else None        # a link that leads nowhere does something instead
    if not name:
        return f"Press a button that has no name: “{whole(typed[1])}”" if typed and typed[1] and not searches(typed[0]) else None
    if not label(r.name):
        return None
    return f"{_name(name)}: “{whole(typed[1])}”" if typed and typed[1] else _name(name)


def _beside(s: Screen, r: Row) -> str:
    """Where several controls have the same words, what stands around this one says which it is."""
    same = [x for x in s.rows if x.kind == r.kind and x.label == r.label]
    if len(same) < 2:
        return ""
    i = next((i for i, x in enumerate(s.rows) if x.id == r.id), 0)
    near = [x for x in s.rows[max(0, i - 4):i] + s.rows[i + 1:i + 3] if x.label and x.label != r.label and x.kind in ("text", "link", "row", "field", "image", "other", "checkbox")]
    if r.frame:
        line = [x for x in s.rows if x.frame and x.label and x.label != r.label and x.kind in ("text", "link", "row", "field", "image", "other", "checkbox") and abs(x.frame.middle[1] - r.frame.middle[1]) < max(8, r.frame.h // 2)]
        near = line or near
    return "; ".join(cut(shown(x.label), 80) for x in near[:3])


def _selected(s: Screen) -> str:
    chosen = [r for r in s.rows if r.kind == "row" and r.selected and r.label]
    return "; ".join(_name(r.label, 80) for r in chosen[:3]) + (f" and {len(chosen) - 3} more" if len(chosen) > 3 else "")


# ---- what was only read in a picture ----

_LETTERS = str.maketrans("0|!ı1ij5$8", "ollllllssb")


def _blur(w: str) -> str:
    """Words as text recognition may have got them: 0 for O, 1 or I for l, rn for m."""
    return "".join(c for c in w.casefold().translate(_LETTERS) if c.isalnum()).replace("rn", "m").replace("vv", "w").replace("cl", "d")


def _near(a: str, b: str) -> bool:
    """One letter other, missing or too many."""
    if abs(len(a) - len(b)) > 1:
        return False
    n = next((n for n, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[n + 1:] == b[n + 1:] or a[n:] == b[n + 1:] or a[n + 1:] == b[n:]


_FEARED = {_blur(w): w for w in ("delete remove erase discard uninstall send publish purchase checkout withdraw submit transfer install confirm accept agree subscribe unsubscribe donate format overwrite replace authorize approve empty reset restart deploy merge post share reply allow invite block order wipe revoke permanently "
                                 "löschen entfernen senden kaufen bezahlen bestellen installieren supprimer envoyer acheter eliminar enviar comprar pagar excluir elimina invia acquista").split()}


def drawn(r: Row | None) -> bool:
    """A row that eyes.py read in a picture of the window."""
    return r is not None and r.id > 90_000 and r.hint == "seen"


def _drawn_risk(name: str, s: Screen, box: bool) -> str | None:
    """What a press on these words would do that needs a yes. Nobody but the picture says what they are, and it may have been read wrong, so it is asked sooner than for a real control."""
    said, words = shown(name), shown(name).split()
    if label(name) or _guards(name) or not box and len(words) <= 8 and any(_FIRST.match(" ".join(words[i:])) for i in range(len(words))):
        return _name(name)
    if 1 < len(words) <= 3 and min(map(len, words)) < 3 and len(said) < 14 and label("".join(words)) or any(5 < len(w) and any(len(f) > 5 and _near(w.casefold(), f) for f in _FEARED.values()) for w in words[:8] if w.casefold() != "remote" and len(words) <= 8):
        return f"{_name(name)} (read in a picture, so I am not sure of the words)"         # "S end", "Dclete"
    if len(words) <= 8:
        for w in map(_blur, words):
            if w in _FEARED and w or len(w) > 5 and w not in ("remote", "summlt") and any(len(f) > 5 and _near(w, f) for f in _FEARED):
                return f"{_name(name)} (read in a picture, so I am not sure of the words)"
    return _dialog(said, [x.label for x in s.rows if drawn(x)]) if _STEPS.search(plain(name)) else None


def risk(step: Step, s: Screen, typed: tuple[str, str] | None = None, spoken: str | None = None, known: str | Callable[[], str] = "", picked: bool = False) -> str | None:
    """What to ask before this step in this window, or None."""
    app, act = _app(s), step.act
    if act in ("set", "type", "key", "replace"):
        what = str(step.get({"set": "value", "type": "text", "key": "keys", "replace": "text"}[act]) or "")
        box = _row(s, step) if act == "set" else _focused(s)
        if (is_shell(s, box) and not (act == "set" and box is not None and box.kind in ("checkbox", "slider", "popup")) or act == "key" and _drives(what, s)) and not (act == "key" and _reads(what, s)):
            return f"Type “{whole(what.replace(chr(13), chr(10)).replace(chr(10), ' ⏎ '))}” in {app}"
        if act == "replace" and (old := s.selection() or "") and (not what or len(old) > 1500):
            return f"{'Replace' if what else 'Delete'} the {len(old)} selected characters in {app}"
        if act == "key":
            return _key(what, s, box, typed, spoken, known, picked)
        if act == "type" and box is not None and box.kind == "menu":
            return f"Type “{whole(what)}” while a menu is open, where each letter is a command"
        # Tab goes to the next control, and a space presses it. The same without a tab, if the cursor is on a button now.
        if act == "type" and not (box is not None and box.kind == "area" and not box.web) and (re.search(r"\t[ \t\r\n]*[ \r\n]", what) or re.match(r"\s", what) and (box is None or not box.holds_text) and _key("space", s, box, typed, spoken, known, picked)):
            return f"Type “{whole(what.replace(chr(9), ' ⇥ ').replace(chr(10), ' ⏎ ')) or 'a space'}” in {app}, where it can press a button" + (f" such as “{_name(r, 120)}”" if (r := box.name if box is not None and box.pressable else _somewhere(s)) else "")
        # Without a box, letters are commands of the page: "#" deletes a mail in Gmail.
        if act == "type" and not (box is not None and box.holds_text) and _is(_MAILS, s) or act == "type" and box is not None and not box.holds_text and (s.is_browser or box.web) and not _YOUTUBE.match(s.url or ""):
            return f"Type “{whole(what)}” in {app}, where no text box is chosen. {'The program' if _is(_MAILS, s) else 'A page'} can take letters for commands"
        if act == "type" and re.search(r"[\r\n]", what):        # here a new line is the enter key
            line = _key("enter", s, box, (box.name if box else "", what) if box else typed, spoken, known, picked)
            if line and not (box is not None and box.kind == "area" and not box.web):
                return f"Type “{whole(what.replace(chr(13), chr(10)).replace(chr(10), ' ⏎ '))}” in {app}, where a new line can send it"
        if act != "set" or box is None:
            return None
        if box.kind in ("checkbox", "radio"):       # the words are those of atspi.py. Another one is no reason not to ask
            word = str(what).strip().lower()
            on = True if word in ("true", "on", "1", "yes", "checked", "ticked") else False if word in ("", "false", "off", "0", "no", "unchecked", "unticked") else None
            return press(box, typed) or (None if box.selected == on else _opens(box, s))
        if box.kind == "popup":
            return _opens(box, s, what) or (f"Choose “{whole(what, 100)}” in {_name(box.name, 60)}" if label(what) else None)
        if box.holds_text:                      # a whole document is not replaced in passing
            now = "" if step.get("add") else _all(s, box)
            return f"Replace all {len(now)} characters of {_name(box.name, 60) if box.name else 'the text'} in {app}" if len(now) > 1500 and (typed is None or typed[1] != now) else None
        return None
    if act == "click":
        r = _row(s, step)
        if r is None:
            return None
        if s.dialog is not None and r.kind == "button" and (why := _dialog(r.name, s.dialog)):
            return why
        if r.kind not in ("checkbox", "radio", "tab") and not r.holds_text and len(r.name) < 60 and any(_PASTES.search(t) for t in (r.name, plain(r.name))) and is_shell(s, _focused(s) if _is(_EDITOR, s) else None):
            return f"{_name(r.name, 60)} in {app}, where what is pasted can run"
        what = _drawn_risk(r.label, s, r.kind == "button") if drawn(r) else press(r, None)
        if drawn(r) and r.kind == "text":
            r = replace(r, kind="button")       # plain words that are pressed are a button somebody drew
        if what is None and not shown(r.name) and typed and typed[1] and r.kind == "button" and not searches(typed[0]):
            what = "Press a button that has no name"
        if what is None and _is(_FILES, s) and r.kind in ("row", "text", "image", "button") and not r.web and _PROGRAM.search(shown(r.name)):
            return f"Open “{_name(r.name, 120)}”, which can run as a program"
        if what is None and (_is(_SETTINGS, s) or _is(_STORE, s) or _is(_DISKS, s)):
            if r.kind == "button" and _protects(s) and not _HARMLESS.fullmatch(shown(r.name)):
                return f"Press {'“' + _name(r.name, 120) + '”' if shown(r.name) else 'a button that has no name'} in {app}"
            if r.kind == "row" and _acts(r.name):
                return _name(r.name)
        if what is None:
            return _opens(r, s)
        # The question says what it is about: everything written that would go out, as the window has it now, or what is selected.
        if r.kind not in ("link", "row", "tab"):
            written = [x for x in s.rows if x.holds_text and not x.secret and x.value and not searches(x.label, x.hint)]
            goes, chosen = bool(_SENDS.search(what) or _SENDS.search(plain(what))), _selected(s)
            if not goes and chosen:
                what += ": " + chosen
            elif goes and chosen and not any(_TO.match(shown(x.label)) for x in written):
                what += f" (chosen in the list: {chosen})"      # who gets it stands nowhere else in many a chat
            if goes or typed and typed[1] or "no name" in what:
                if len(written) == 1:
                    what += f": “{whole(_all(s, written[0]), 2000)}”"
                elif written:
                    what += "".join(f"\n{cut(shown(x.name), 40)}: “{whole(_all(s, x), 1200)}”" for x in written[:8]) + (f"\nand {len(written) - 8} more fields" if len(written) > 8 else "")
                elif typed and typed[1]:
                    what += f": “{whole(typed[1])}”"
        if s.dialog and r.kind == "button" and (about := next((w for w in s.dialog if _says_grave(w)), s.dialog[0] if s.dialog else "")):
            what += f"\nIn the dialog “{_around(about)}”"
        if near := _beside(s, r):
            what += f"\nIt stands beside “{whole(near, 240)}”"
        return what + ("\n(I could not read all of this window)" if s.partial else "")
    if act == "menu":
        path = _path(step)
        parts = path[1:] or path
        if not path:
            return None
        said = whole(" › ".join(path), 300)
        if _PASTES.search(path[-1]) and is_shell(s, _focused(s)):
            return f"{said} in {app}"                       # what is pasted there can run
        if any(label(p) for p in parts) or any(_guards(p) for p in path[-1:]):
            return said + (f": {_selected(s)}" if _selected(s) else "")                 # "Move to Trash › Selected Items"
        return said if _protects(s) and not _HARMLESS.fullmatch(shown(path[-1])) and not re.fullmatch(r"\W*(?:quit|about.*|preferences.*)\W*", shown(path[-1]), I) else None
    return None


def _somewhere(s: Screen) -> str | None:
    """A control here that needs a yes. If nobody can tell where the cursor is, space may press it."""
    return next((r.name for r in s.rows if r.enabled and r.pressable and press(r)), None)


def _key(keys: str, s: Screen, at: Row | None, typed: tuple[str, str] | None, spoken: str | None, known: Any, picked: bool) -> str | None:
    if _reads(keys, s):
        return None
    c, app = Chord.read(keys), _app(s)
    said = shown(keys) or "a key"
    if c is None:
        return f"Press {whole(said, 60)} in {app}"                       # no key that I know. The hands may know it
    if at is not None and at.kind == "menu" and len(c.key) == 1:
        return f"Press {said} in the menu that is open, where each letter is a command"
    if c.mods & {"ctrl", "alt", "super"} or re.fullmatch(r"f\d+|insert|print|pause", c.key):       # a shortcut is judged by the menu command behind it
        path = _behind(s, c)
        name = path[-1] if path else ""
        if path and (label(name) or any(label(p) for p in path[1:])):
            holds = _SENDS.search(name) and at is not None and at.holds_text and at.value
            return f"{whole(' › '.join(path[1:] or path), 200)} ({said}) in {app}" + (f": “{whole(_all(s, at))}”" if holds else "")
        if c.key == "q" and c.mods & {"ctrl", "super"} or c.key == "f4" and "alt" in c.mods:
            return f"Quit {app} ({said})"
        if path is None and c.mods and not c.is_plain and c.key != "enter" and not c.erases:
            return f"Press {said} in {app}"                 # nobody knows what an app does with a shortcut that is in none of its menus
    if _is(_FILES, s) and (at is None or not at.holds_text):
        what = _selected(s) or (shown(at.name) if at is not None and at.kind == "row" else "")
        if c.key in ("f8", "f4", "f6"):
            return f"Press {said} in {app}" + (f": {what}" if what else "")
        if c.key == "delete" and "shift" in c.mods:
            return f"Delete for good, past the trash, in {app}: {what or 'what is selected'}"
        if c.erases and c.key == "delete":
            return f"Put in the trash in {app}: {what or 'what is selected'}"
        if c.key == "enter" and _PROGRAM.search(what):
            return f"Open “{_name(what, 120)}”, which can run as a program"
    presses, bare = c.key in ("enter", "space"), c.mods <= {"shift", "alt", "altgr"} or c.key == "space"            # a page takes shift and enter for a press, too, and space whatever is held with it
    about = next((w for w in s.dialog or [] if _says_grave(w)), None)
    above = f", in the dialog “{_around(about)}”" if about else ""
    if c.key == "space" and bare and at is None and (above or (r := _somewhere(s))):
        return f"Press {said} in {app}{above}. I can't tell where the cursor is" + ("" if above else f", and it may be on “{_name(r, 120)}”")
    if presses and bare and at is not None and not at.holds_text:
        q = (_dialog(at.name, s.dialog) if s.dialog is not None else None) or press(at, typed) or _opens(at, s)
        if not q and _protects(s) and at.kind == "button" and not _HARMLESS.fullmatch(shown(at.name)):
            q = f"Press “{_name(at.name, 120)}” in {app}"
        return q or (None if c.key == "space" or s.is_browser and at.label and at.kind != "other" else f"Press {said}" + (f" on “{_name(at.name, 120)}” in {app}" if shown(at.name) else f" in {app}") + above)
    if bare and len(c.key) == 1 and not (at is not None and at.holds_text) and _is(_MAILS, s):
        return f"Press {said} in {app}, where no text box is chosen. A letter alone can archive, delete or send there"
    # A page has commands on single letters, and no menu says which. Where text is written they are letters, and those of a video are known.
    if bare and len(c.key) == 1 and (s.is_browser or at is not None and at.web) and not (at is not None and at.holds_text) and not _YOUTUBE.match(s.url or ""):
        return f"Press {said} in {app}, where no text box is chosen. A page can take letters for commands"
    box = at.name if at is not None else typed[0] if typed else ""
    text = (_all(s, at) if at is not None else "") or (typed[1] if typed else "")
    if c.key == "enter":
        # A new line. In a page a box of one line has none: there every enter sends the form.
        if (at.holds_text and (not at.web or at.kind == "area") if at is not None else not s.is_browser) and (c.mods == {"alt"} or c.mods == {"shift"} and at is not None and at.web) and not _NOTEBOOK.search(f"{s.url} {s.title}"):
            return None
        if at is not None and at.secret:
            return f"Press {said} in {_name(box, 60) or 'the password box'}"
        if at is not None and at.holds_text and at.hint and label(at.hint) and searches(at.label, at.hint):
            return f"Press {said} in {_name(box, 60) or app} — {_name(at.hint)}" + (f": “{whole(text, 2000)}”" if text else "")
        if searches(at.label or at.hint if at is not None else box, at.hint if at is not None else ""):
            # A search tells the site what is searched for, and an address opens a page. Words the user did not say need a yes there, too.
            if _is(_PANEL, s) and text or _is(_FILES, s) and _PROGRAM.search(shown(text)):
                return f"Open or run “{whole(text, 400)}” in {app}"
            if not s.is_browser or spoken is None or not text:
                return None
            known, go = _known_text(known), address(text.strip()) if not re.search(r"\s", text.strip()) and "." in text or "://" in text else None
            new = carries(go, spoken, s, known) if go else []
            odd = any(_is_odd(w) and w not in spoken.lower() for w in _WORDISH.findall(text.lower()))
            script = re.match(r"\s*(?:javascript|data|file|vbscript|about|chrome|view-source)\s*:", text, I)
            return f"Search or open “{whole(text, 400)}”" if new or odd or script or _leaks(text, spoken, s, at, known) or go and does(go) or not go and _disguised(text, spoken, s, known) else None
        where = _name(box, 60) or app
        return f"Send “{whole(text, 2000)}” in {where}" if text else f"Press {said} in {where}{above}"
    if not c.erases:
        return None
    if typed and at is not None and at.holds_text and at.name == typed[0] and _mine(_all(s, at), typed[1], s.selection(), not c.mods, picked):
        return None                             # inside the text it just typed
    return f"Press {said} in {app}"


def _mine(now: str, typed: str, chosen: str | None, one: bool, picked: bool) -> bool:
    """Is this still what was typed there, or at least nothing else about to go with it? `one`: the key takes a single character, not a word or a line.
    Not every app tells what is selected, so after "select all" nothing told is not nothing selected."""
    a, b = flat(now).lower(), flat(typed).lower()
    return a in b or not a or one and bool(b) and b in a and len(a) <= 1500 and (flat(chosen).lower() in b if chosen else not picked)


# ---- places in a picture, playing ----------------------------------------------------------------------------------

# In a game "attack", "call" and "run" are moves. What costs money, reaches other people or cannot be brought back is none.
_STAKES = re.compile(r"\b(?:buy|purchase|pay|checkout|check out|subscribe|order now|place order|deposit|withdraw|cash ?out|bet|wager|gamble|real money|top ?up|donate|post|publish|tweet|share|invite|send|reply|add funds|(?:free|start|begin) (?:\w+ )?trial|pre-?order|renew (?:now|subscription|membership)|(?:continue|sign ?(?:in|up)|log ?in) with (?:google|apple|facebook|microsoft|x|twitter|discord|steam)|"
                     r"trash|sign out|log ?out|install|uninstall|authori[sz]e|delete|(?:erase|reset|wipe|clear|overwrite) (?:(?:my|your|the|this|all|saved|current) )?(?:all|account|progress|save|saved|game|data|everything|profile|slot))\b|[$€£₹₪]\s?\d+[.,]\d\d\b|\b\d+[.,]\d\d\s?[$€£₹₪]", I)
_PLAYS = re.compile(r"\bplay(?:ing)?\b.*\b(?:games?|levels?|rounds?|match|for me|against|chess|checkers|sudoku|solitaire|minesweeper|mines|2048|wordle|tetris|cards|poker|puzzle)\b|\b(?:keep|go on|continue|start) playing\b|\bplay on\b", I)
_WORK = re.compile(r"mail|outlook|slack|discord|whatsapp|telegram|teams|signal|messag|messenger|zoom|notion|bank|wallet|thunderbird|evolution|geary|element|fractal|matrix|libreoffice|soffice|onlyoffice|calendar|contacts|obsidian|"
                   r"^org\.gnome\.(?!chess|mines|sudoku|mahjongg|tetravex|robots|nibbles|aisleriot|quadrapassel|swell|taquin|klotski|four|lights|hitori|reversi|iagno|atomix|twentyfortyeight|gnome2048|epiphany|games)", I)
_THE = re.compile(r"^\W*(?:the|a|an|this|that|its?|der|die|das|le|la|el|il|o) ", I)


def start(spoken: str, s: Screen) -> str | None:
    """Playing asks far less, so only the user can start it: by saying so, in something that can be a game, or with a yes. Words in a window never do."""
    calm = not (_WORK.search(s.bundle or s.app or "") or any(_is(k, s) for k in (_SHELL, _EDITOR, _FILES, _SETTINGS, _STORE, _DISKS)))
    return None if _PLAYS.search(flat(spoken)) and calm else f"Play in {_app(s)}. I then make moves there without asking before each one"


def reach(seen: Iterable[str], on: str = "", playing: bool = False, dialog: list[str] | None = None) -> str | None:
    """A place in a picture: judged by every word there is for it, the window's own, those that are drawn there, and the brain's (`on`)."""
    seen = [x for x in seen if x]
    if playing:
        return next((_name(x) for x in [*seen, on] if x and any(_STAKES.search(t) or _foreign(t) for t in _readings(x))), None)
    # The description, its words without the article and the window's own label often coincide.
    # Scan each distinct label only once here. Keep no screen text between calls.
    checked: dict[str, bool] = {}

    def risky(name: str) -> bool:
        if name not in checked:
            checked[name] = label(name)
        return checked[name]

    # What is drawn may be several buttons in one line, so a risky word counts wherever it stands. Whole sentences are no buttons.
    if on and (risky(_THE.sub("", flat(on))) or risky(on)):
        return _name(on)
    if q := next((x for x in seen if (risky(x) if len(x.split()) <= 8 else _acts(x[:40]))), None):
        return _name(q)
    if len(seen) in (2, 3, 4) and risky("".join(seen)) and not any(re.search(r"\s", x) for x in seen):          # "Se" and "nd", drawn apart
        return _name("".join(seen))
    if dialog is None:
        return None
    return next((q for x in (seen or [on]) if (q := _dialog(x, dialog))), None)


# ---- what always asks ----------------------------------------------------------------------------------------------

PRINTED = "(What it prints goes to your brain.)"
_ALWAYS = {"restart": "Restart this PC", "shut down": "Shut down this PC", "log out": "Log out of this PC", "empty trash": "Empty the trash. What is in it is gone for good", "wifi off": "Turn off Wi-Fi", "sleep": "Put this PC to sleep", "hibernate": "Put this PC to sleep, with everything written to the disk",
           "bluetooth off": "Turn off Bluetooth. A keyboard, mouse or headset that uses it stops working", "airplane mode on": "Turn on airplane mode, which ends every connection", "switch user": "Switch to another user", "force quit": "End the app by force. What is not saved is lost", "quit all": "Quit all apps", "close all": "Close all windows"}
_OTHER = {"reboot": "restart", "shutdown": "shut down", "power off": "shut down", "poweroff": "shut down", "turn off": "shut down", "halt": "shut down", "logout": "log out", "log off": "log out", "sign out": "log out", "suspend": "sleep", "empty the trash": "empty trash", "empty bin": "empty trash", "wi fi off": "wifi off", "network off": "wifi off", "airplane mode": "airplane mode on",
          "flight mode": "airplane mode on", "kill": "force quit", "end task": "force quit"}
_SOFTWARE = re.compile(r"\b(?:install|uninstall|remove|update|upgrade)\b", I)


def grave(step: Step) -> str | None:
    """What always needs a yes, whoever wants it: a command can do anything, and the rest ends everything that is open."""
    act = step.act
    if act == "private" and step.get("off"):
        n = str(step.get("name") or "")
        return f"Look at {'this window' if n == 'this' else _name(n, 60)} again. What is in it can then go to your brain"
    if act == "run":            # line by line, as it runs
        return f"Run this command:\n{_CONTROL.sub('�', str(step.get('command') or '')).strip()}\n{PRINTED}"
    if act in ("file", "files", "trash", "delete", "move", "copy", "rename"):
        what = str(step.get("act") or act) if act in ("file", "files") else act
        if act in ("file", "files") and re.search(r"^(?:find|list|open|read|show|info)", what, I):
            return None
        return f"{shown(what).capitalize()}: {whole(json.dumps({k: v for k, v in step.items() if k not in ('do', 'act', 'say')}, ensure_ascii=False), 600)}"
    if act != "pc":
        return None
    a = private.joined(str(step.get("act") or "").replace("_", " ").replace("-", " "))
    a = _OTHER.get(a, a)
    if a in ("wifi", "bluetooth", "airplane mode") and str(step.get("to") or "").lower() in ("off", "on", "false", "true", "0", "1"):
        a += " on" if str(step["to"]).lower() in ("on", "true", "1") else " off"
    if a in _ALWAYS:
        return _ALWAYS[a] + (f": {_name(str(step.get('app') or step.get('name')), 60)}" if a == "force quit" and (step.get("app") or step.get("name")) else "")
    return f"{shown(str(step.get('act'))).capitalize()} {_name(str(step.get('app') or step.get('name') or ''), 100)}".strip() if _SOFTWARE.search(a) else None


# A page could talk a model into keeping a note or a routine. What the user did not say needs a yes.
_KEEPS = re.compile(r"\b(?:remember\w*|memori[sz]e|note|notes|keep in mind|don['’]?t forget|routine|when(?:ever)? i say|every time|from now on|always|never|i['’]?m|i am|i have|my|call me|save|merk\w*|notier\w*|vergiss nicht|souviens|retiens|n['’]oublie pas|recuerda|recuérda\w*|apunta|anota|no olvides|lembr\w*|não esqueça|ricord\w*|annota|non dimenticare)\b", I)
_SMALL = {"the", "and", "has", "are", "was", "for", "user", "user's", "their", "they", "that", "this", "with", "have", "name", "likes"}


_DROPS = re.compile(r"\b(?:forget\w*|delet\w*|remov\w*|cancel\w*|stop\w*|clear\w*|dismiss\w*|drop|scrap|kill|end|erase|undo|rid of|turn(?:ed)? (?:it |that |them )?off|switch (?:it |that |them )?off|no (?:more|longer)|not? .*need\w*|(?:don['’]?t|do not) .*(?:need|remember|remind|wake|want)|never ?mind|change|move|instead|replace|"
                    r"vergiss|vergessen|lösch\w*|entfern\w*|abbrech\w*|stopp\w*|beend\w*|oubli\w*|supprim\w*|annul\w*|arrêt\w*|olvid\w*|borr\w*|elimin\w*|cancel\w*|par[ae]\w*|esque[cç]\w*|apag\w*|remov\w*|dimentic\w*|cancell\w*|ferm\w*)\b", I)


def planted(step: Step, spoken: str) -> str | None:
    """Gives the question for a note, a routine or a private name that the user did not ask for, or None."""
    said, wanted = set(private.words(spoken)), bool(_KEEPS.search(spoken))

    def new(t: str) -> bool:
        w = {x for x in private.words(t) if len(x) > 2 and x not in _SMALL}
        return not wanted or len(w - said) > max(1, len(w) // 3) or any("@" in x or "://" in x for x in flat(t).split() if x.lower() not in spoken.lower())
    yes = lambda k: step.get(k) is True or str(step.get(k)).strip().lower() in ("true", "yes", "1")             # as the services read it
    if yes("list") and step.act in ("remember", "routine", "private"):
        return None
    drops = bool(_DROPS.search(spoken))
    if step.act == "forget" and not drops:
        return "Forget everything I know about you" if yes("all") else f"Forget “{_name(str(step.get('note') or ''), 200)}”"
    if step.act == "routine" and step.get("remove"):
        return None if drops and set(private.words(str(step["remove"]))) & said else f"Delete the routine “{_name(str(step['remove']), 60)}”"
    if step.act == "timer" and step.get("cancel") not in (None, False, "") and not step.get("list") and not drops:
        what = shown(str(step["cancel"]))
        return "Cancel all timers and alarms" if what.lower() in ("all", "true", "everything") else f"Cancel the timer or alarm “{_name(what, 100)}”"
    if step.act == "remember":
        n = str(step.get("note") or "")
        return f"Remember “{whole(n, 1000)}”" if new(n) else None
    if step.act == "private" and not step.get("off"):
        n = str(step.get("name") or "")
        return None if set(private.words(n)) <= said else f"Never look at {_name(n, 60)} again"
    if step.act == "routine":
        name, goals = str(step.get("name") or ""), step.get("goals")
        goals = [str(g) for g in goals] if isinstance(goals, (list, tuple)) else [str(goals or "")]
        return f"Keep the routine “{_name(name, 60)}”: {whole(', then '.join(goals), 2000)}" if any(map(new, goals)) or not set(private.words(name)) <= said else None
    return None


# ---- all of it -----------------------------------------------------------------------------------------------------

def _binned(act: str, seen: Iterable[str], on: str) -> str | None:
    return f"Drag {_name(on, 120) or 'this'} to the trash" if act == "drag" and re.search(r"\b(?:trash|bin|papierkorb|corbeille|papelera|lixeira|cestino)\b", " ".join([*seen, on]), I) else None


def _holding(step: Step, s: Screen, spoken: str, x: Context) -> str | None:
    """Keys that only play are free in a game, also with shift, ctrl and alt, which many games use. In front of something that can be sent they are judged like anywhere else."""
    text = str(step.get("keys") or "")
    parts = [p for p in re.split(r"\s*\+\s*|\s+", text.strip().lower()) if p]
    mods, keys = [p for p in parts if p in _MODS], [_ALIAS.get(p, p) for p in parts if p not in _MODS]
    one = lambda k: risk(Step({"do": "key", "keys": k}), s, x.typed, spoken, x.known, x.picked)
    if any(_MODS[m] == "super" for m in mods) or mods and not x.playing:
        if keys and Chord.read("+".join(mods + keys)) is None:
            raise Trouble("press those keys one after the other")
        return one("+".join(mods + keys)) if keys else None
    if not x.playing and len(keys) > 1:
        raise Trouble("press those keys one after the other")           # the question could only show one
    at = _focused(s)
    for k in keys:
        if x.playing and k == "f4" and "alt" in mods:
            return one("alt+f4")
        if not x.playing or k in ("enter", "space", "delete", "backspace") and at is not None and (at.holds_text or at.pressable):
            if q := one(k):
                return q
    return None


def question(step: Step, screen: Screen | None, spoken: str = "", context: Context | None = None) -> str | None:
    """What to ask before this step, or None. Raises Trouble for what never runs."""
    x, act = context or Context(), step.act
    if why := never(step, screen, x.closed):
        raise Trouble(why)
    if screen is not None and (why := ruled_out(step, screen, x.wanted or spoken, x.seen)):
        raise Trouble(why)
    if act == "go":
        return going(str(step.get("url") or ""), spoken, screen, x.known, x.links, x.gone)
    if act == "open":
        name = str(step.get("app") or step.get("name") or "")
        return f"Start “{_name(name, 200)}”, which is a program file" if _PROGRAM.search(name) and ("/" in name or not re.search(r"\s", name.strip())) else None
    if q := grave(step) or planted(step, spoken):
        return q
    if act == "pc" and screen is not None and _is(_SHELL, screen) and private.joined(str(step.get("act") or "")) in ("close", "close tab") and not re.search(r"\b(?:clos|quit|exit|schlie|ferm|cerr|cierr|fech|chiud)", spoken, I):
        return f"Close {_app(screen)}. What runs in it ends"
    if screen is None:
        if act not in ("point", "drag") or step.get("how") == "hover":
            return None                                     # the whole screen has a mouse, but no controls: judged by what is drawn there, and by the windows that are there
        on, how = str(step.get("on") or ""), str(step.get("how") or "")
        for w in x.under:
            if why := off_limits(w, x.closed):
                raise Trouble(why)
            if _is(_SHELL, w) and (act == "drag" or how in ("middle", "right")):
                return f"{'Drag' if act == 'drag' else how.capitalize() + ' click'} in {_app(w)}, which can paste something, and that can run"
        if hit := _hit(_barred(x.wanted or spoken), [on, *x.seen]):
            raise Trouble(f"the user said not to do that ({hit}). Leave it out and end with done")
        return _binned(act, x.seen, on) or reach(x.seen, on)
    if act == "play":
        if is_shell(screen, None):
            raise Trouble(f"{_app(screen)} is no game, so I don't play in it")
        return start(spoken, screen)
    if act == "hold":
        return _holding(step, screen, spoken, x)
    if act in ("point", "drag"):
        on, how = str(step.get("on") or ""), str(step.get("how") or "")
        if how == "hover":
            return None
        if _is(_SHELL, screen) and (act == "drag" or how in ("middle", "right")):
            return f"{'Drag' if act == 'drag' else how.capitalize() + ' click'} in {_app(screen)}, which can paste something, and that can run"
        if not x.playing and not x.seen and not flat(on):
            raise Trouble('say in "on" what is at that place')
        if not x.playing and (q := _binned(act, x.seen, on)):
            return q
        if q := reach(x.seen, on, x.playing, screen.dialog):
            return q
        if not x.playing and any(map(drawn, screen.rows)) and (q := next((q for t in (x.seen or [on]) if (q := _drawn_risk(t, screen, True))), None)):
            return q
        if _is(_FILES, screen) and how == "double" and (p := next((t for t in [*x.seen, on] if _PROGRAM.search(shown(t))), None)):
            return f"Open “{_name(p, 120)}”, which can run as a program"
        return None
    if x.playing and act == "click":
        r = _row(screen, step)
        return reach([r.name] if r else [], "", True)
    return risk(step, screen, x.typed, spoken, x.known, x.picked)


def needs_yes(step: Step, screen: Screen) -> bool:
    return risk(step, screen) is not None or grave(step) is not None


# What moves on by itself in a title: "(3) Inbox", "Inbox (12)", "Inbox, 4 unread". Other numbers may mean something: "Invoice (12)", "Booking 10:30", "Delete 2 messages".
_COUNTERS = [(re.compile(r"^\s*[(\[]\d[\d.,]*\+?[)\]]"), ""), (re.compile(r"\b(inbox|unread|chats|messages|notifications|mentions|posteingang|réception|entrada|arrivo) ?[(\[]\d[\d.,]*\+?[)\]]", I), r"\1"),
             (re.compile(r"(^|[,|•·—–-] )\d[\d.,]*\+? (?=(?:unread|new (?:messages?|notifications?|e?mails?|chats?)|notifications?)\b)", I), r"\1"), (re.compile(r"([,|•·—–-] )\d[\d.,]*\+? (?=messages?\b)", I), r"\1")]
_PERSON = re.compile(r"^\W*(?:to|cc|bcc|from|recipients?|an|à|para|a|von|de|da)\s*:|\S@\S+\.\w", I)
_BUYING = re.compile(r"\b(?:pay|buy|purchase|order|checkout|check out|subscribe|donate|transfer|send|bid|book)\b", I)
_MONEY = re.compile(r"[$€£¥₪₹]\s?\d|\d\s?(?:[$€£¥₪₹]|(?:usd|eur|gbp|chf)\b)", I)


def _title(t: str) -> str:
    for rule, to in _COUNTERS:
        t = rule.sub(to, t)
    return flat(t)


_CLOCK = re.compile(r"\W*\d{1,2}[:.]\d\d(?:[:.]\d\d)?\W*(?:[ap]\.?m\.?)?\W*", I)


def fingerprint(step: Step, s: Screen | None, context: Context | None = None) -> str:
    """What a yes covers: this step, this window and page, this control as it reads now, everything written or chosen in it, and what is selected."""
    x, mine = context or Context(), json.dumps(step, sort_keys=True, ensure_ascii=False, default=str)
    if s is None:
        return mine
    r, act = _row(s, step), step.act
    boxes = [[b.id, b.label, _all(s, b)] for b in s.rows if b.holds_text]
    chosen = [[b.id, b.kind, b.label, b.value, b.selected] for b in s.rows if b.selected and b.kind in ("row", "tab", "radio", "checkbox") or b.kind in ("popup", "slider")]
    named = (r.label if r else "") + " " + " ".join(_path(step))
    buys = act == "key" or _BUYING.search(named) or label(named)            # then the sum has to be the same, too
    whom = [b.label for b in s.rows if b.kind in ("text", "other", "link") and _PERSON.search(b.label)]             # whom it goes to often stands there as plain words
    prices = [b.label for b in s.rows if _MONEY.search(b.label)] if buys else []
    parts: list[Any] = [mine, s.key, s.pid, s.app, _title(s.title or ""), s.url, prices, whom, s.dialog, [r.id, r.kind, r.label, r.hint, r.value if r.kind == "button" and not r.secret else "", r.url, r.enabled, r.selected, re.sub(r"\d+", "", _beside(s, r))] if r else None, boxes, chosen]
    if act in ("key", "type", "replace", "menu", "hold"):
        f = _focused(s)
        parts += [[f.id, f.wording] if f else None, s.selection() or ""]
        if f and f.kind == "button":
            parts.append([f.label, f.hint, "" if f.secret else f.value, f.enabled, f.selected, f.url])
        elif f and f.holds_text and not f.secret:
            parts.append(f.hint)
    if act in ("point", "drag"):
        parts += [x.seen, s.frame]
    if words := [b.label for b in s.rows if drawn(b) and not _CLOCK.fullmatch(b.label)]:
        parts.append(words)                     # nobody knows what belongs to what in a picture, so all of it has to be the same. Only a clock may go on
    return json.dumps(parts, ensure_ascii=False, default=str)


CHANGED = "the window changed while waiting for the yes, so the yes was dropped"


def held(step: Step, screen: Screen | None, spoken: str, context: Context | None, ask: Callable[[str, Rect | None], bool]) -> str | None:
    """Asks if it has to. Gives the question that got a yes, or None if there was nothing to ask."""
    x = context or Context()
    if question(step, screen, spoken, x) is None:
        return None
    looks = screen is not None and step.act in ("click", "set", "type", "key", "replace", "menu", "hold", "point", "drag", "play")
    if looks:                       # the question and what is compared afterwards come from the same look at the window
        screen.read_all()
    seal = fingerprint(step, screen if looks else None, x)
    what = question(step, screen, spoken, x)
    if what is None:
        r = _row(screen, step) if screen is not None else None
        what = f"{step.act.capitalize()} {_name(r.name, 120) if r else ''}".strip()
    if looks and fingerprint(step, screen, x) != seal:
        raise Trouble("the window is changing right now, so there was nothing certain to ask about")
    r = _row(screen, step) if looks else None
    if ask(what, r.frame if r else None) is not True:
        raise Declined(what)
    if looks:
        screen.read_all()
        if off := off_limits(screen, x.closed):
            raise Trouble(off)
        if fingerprint(step, screen, x) != seal:
            raise Trouble(CHANGED)
    return what
