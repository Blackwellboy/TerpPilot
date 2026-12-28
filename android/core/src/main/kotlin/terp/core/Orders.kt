package terp.core

import java.text.Normalizer
import java.util.concurrent.ConcurrentHashMap

/**
 * What stands on buttons that send, buy, pay, order, delete, publish, install, sign out or grant something, in many languages.
 * The words are those of the Windows version (src/languages.toml and src/languages/: its lists "risky", "first" and "link").
 * They only ever add a question. What a button does where nothing here fits, [Gate] and [Verbs] decide.
 */
internal object Orders {
    /** [anywhere] counts wherever it stands in a short name, [first] only at its beginning, and with a "=" only as the whole name. */
    private class Words(val anywhere: Set<String>, val first: Set<String>, val whole: Set<String>)

    // These are written without spaces, or with endings that grow on to the word.
    private val joined = setOf("ja", "ko", "zh", "th")
    private val apart = Regex("""[^\p{L}\p{N}\p{M}]+""")
    private const val LONGEST = 7

    private fun fold(text: String) = Gate.plain(text).replace('ı', 'i')
    private fun pieces(text: String) = text.split(apart).filter(String::isNotEmpty)

    // Without its signs a Vietnamese word is another one: “bán” is “sell”, “bạn” is “you”.
    private fun form(language: String, text: String) =
        if (language == "vi") Normalizer.normalize(text.lowercase(), Normalizer.Form.NFC) else fold(text)

    private val read = ConcurrentHashMap<String, Words>()
    private fun words(language: String): Words? {
        val (risky, first) = said[language] ?: return null
        return read.getOrPut(language) {
            fun form(text: String) = form(language, text).let { if (language in joined) it else pieces(it).joinToString(" ") }
            val starts = first.split('|')
            Words(risky.split('|').map(::form).toSet(), starts.filter { it[0] != '=' }.map(::form).toSet(),
                starts.filter { it[0] == '=' }.map { form(it.drop(1)) }.toSet())
        }
    }

    private fun found(language: String, name: String, own: Boolean): Boolean {
        val words = words(language) ?: return false
        val text = form(language, name)
        if (language in joined) {
            if (own && (text in words.whole || words.first.any(text::startsWith))) return true
            return text.length <= 40 && words.anywhere.any { it.length > 1 && it in text } || own && text in words.anywhere
        }
        val each = pieces(text)
        if (own && (each.joinToString(" ") in words.whole || (1..LONGEST).any { it <= each.size && each.take(it).joinToString(" ") in words.first })) return true
        // A long line is something to read. An order stands at its beginning, if at all.
        val starts = if (each.size > 8) 0..0 else each.indices
        return starts.any { from ->
            (1..LONGEST).any { count ->
                // A short word can be harmless in a language the phone is not set to: Turkish “öde” is “pay”.
                (own || count > 1 || each[from].length > 4) && from + count <= each.size && each.subList(from, from + count).joinToString(" ") in words.anywhere
            }
        }
    }

    fun serious(name: String, languages: List<String>): Boolean {
        if (name.isBlank()) return false
        val own = languages.map { if (it == "nb" || it == "nn") "no" else if (it == "in") "id" else if (it == "iw") "he" else it }
        return own.any { found(it, name, own = true) } || said.keys.any { it !in own && found(it, name, own = false) }
    }

    private val said: Map<String, Pair<String, String>> = mapOf(
        "de" to Pair(
            "senden|absenden|abschicken|verschicken|löschen|entfernen|verwerfen|deinstallieren|veröffentlichen|kaufen|bezahlen|zahlen|verkaufen|bestellen|" +
            "bestellung aufgeben|zur kasse|überweisen|auszahlen|abmelden|ausloggen|herunterfahren|überschreiben|alle ersetzen|leeren|deaktivieren|autorisieren|" +
            "genehmigen|freigeben|in den papierkorb|abbestellen|abo kündigen|jetzt kaufen|jetzt bezahlen|kostenpflichtig bestellen|bestätigen",
            "bestätigen|teilen|antworten|posten|neu starten|neustart|zurücksetzen|installieren|jetzt installieren|zulassen|erlauben|erteilen|formatieren|" +
            "übertragen|spenden|abonnieren|papierkorb|ausführen|akzeptieren|zustimmen|übermitteln|einreichen"
        ),
        "fr" to Pair(
            "envoyer|supprimer|effacer|publier|acheter|payer|vendre|passer la commande|passer commande|valider la commande|transférer|virer|retirer|désinstaller|" +
            "abandonner les modifications|écraser|tout remplacer|vider|se déconnecter|déconnexion|éteindre|arrêter l'ordinateur|désactiver|autoriser|approuver|" +
            "se désabonner|se désinscrire|acheter maintenant|payer maintenant|confirmer",
            "confirmer|valider|partager|répondre|redémarrer|réinitialiser|installer|toujours autoriser|accorder|formater|commander|=poster|reposter|retweeter|" +
            "tweeter|faire un don|s'abonner|corbeille|exécuter|accepter|soumettre"
        ),
        "es" to Pair(
            "enviar|envía|mandar|publicar|eliminar|suprimir|borrar|comprar|pagar|vender|transferir|retirar|desinstalar|descartar|sobrescribir|reemplazar todo|" +
            "reemplazar todos|vaciar|cerrar sesión|realizar pedido|finalizar compra|tramitar pedido|apagar|desactivar|autorizar|aprobar|cancelar suscripción|" +
            "cancelar la suscripción|darse de baja|comprar ahora|pagar ahora|confirmar",
            "confirmar|compartir|responder|reiniciar|restablecer|instalar|permitir|conceder|formatear|donar|suscribirse|suscribirme|suscríbete|postear|" +
            "aceptar todo|aceptar todas|aceptar y|aceptar los|aceptar las|aceptar términos|retuitear|retwittear|repostear|papelera|ejecutar"
        ),
        "pt" to Pair(
            "enviar|envie|mandar|publicar|excluir|apagar|eliminar|deletar|remover|comprar|pagar|vender|transferir|sacar|desinstalar|descartar|sobrescrever|" +
            "substituir tudo|esvaziar|sair da conta|terminar sessão|encerrar sessão|fazer pedido|finalizar compra|finalizar pedido|fechar pedido|desligar|" +
            "desativar|autorizar|aprovar|cancelar inscrição|cancelar assinatura|anular subscrição|comprar agora|pagar agora|confirmar",
            "confirmar|compartilhar|partilhar|responder|reiniciar|redefinir|repor|instalar|permitir|conceder|formatar|postar|repostar|doar|inscrever-se|subscrever|" +
            "assinar|lixeira|reciclagem|executar|aceitar|tuitar"
        ),
        "it" to Pair(
            "invia|inviare|manda|pubblica|elimina|cancella|rimuovi|acquista|compra|paga|vendi|ordina ora|effettua ordine|completa ordine|completa l'ordine|" +
            "procedi all'acquisto|trasferisci|preleva|disinstalla|scarta|sovrascrivi|sostituisci tutto|sostituisci tutti|svuota|esci dall'account|disconnetti|" +
            "spegni|arresta il sistema|disattiva|autorizza|approva|annulla iscrizione|annulla abbonamento|disiscriviti|acquista ora|compra ora|paga ora|conferma",
            "conferma|condividi|rispondi|riavvia|ripristina|reimposta|installa|consenti|concedi|formatta|=posta|ripubblica|dona|iscriviti|abbonati|cestino|esegui|" +
            "accetta|accetto"
        ),
        "nl" to Pair(
            "verzenden|verzend|versturen|verstuur|opsturen|doorsturen|verwijderen|verwijder|weggooien|verwerpen|wijzigingen niet opslaan|deïnstalleren|" +
            "de-installeren|publiceren|publiceer|kopen|koop nu|betalen|betaal|betaalverplichting|verkopen|bestellen|bestel nu|bestelling plaatsen|" +
            "plaats bestelling|afrekenen|overmaken|overboeken|uitbetalen|geld opnemen|geld storten|opwaarderen|ondertekenen|onderteken|machtigen|autoriseren|" +
            "goedkeuren|vrijgeven|uitloggen|afmelden|pc afsluiten|computer afsluiten|overschrijven|alles vervangen|leegmaken|prullenbak legen|alles wissen|" +
            "gegevens wissen|browsegegevens wissen|geschiedenis wissen|definitief wissen|apparaat wissen|deactiveren|deactiveer|account uitschakelen|" +
            "account opheffen|account sluiten|beveiliging uitschakelen|firewall uitschakelen|abonnement annuleren|abonnement beëindigen|abonnement stopzetten|" +
            "lidmaatschap beëindigen|beginwaarden herstellen|fabrieksinstellingen herstellen|naar prullenbak|naar de prullenbak|niet opslaan|zonder opslaan|" +
            "zonder op te slaan|log uit|log af|meld af|bevestigen|bestelling voltooien|bestelling afronden|aankoop voltooien|aankoop afronden|betaling afronden|" +
            "betaling voltooien|koop direct|koop voltooien|toevoegen aan chrome|toevoegen aan edge|toevoegen aan firefox|extensie toevoegen|advertentie plaatsen|" +
            "bericht plaatsen|bod plaatsen|plaats bod|order plaatsen|plaats order|bestelling annuleren|reservering annuleren|boeking annuleren|afspraak annuleren|" +
            "indienen|inleveren|inzenden|insturen|installeren|installeer|nu boeken|boek nu|nu reserveren|reserveer nu|locatie delen|scherm delen|nu delen|" +
            "live gaan|ga live|live video starten|betaalverzoek sturen|geld sturen|geld overboeken|tikkie sturen|storneren|rekening sluiten|rekening opheffen|" +
            "voorwaarden accepteren|uitnodiging accepteren|verzoek accepteren|resetten|pc opnieuw instellen|apparaat opnieuw instellen|start opnieuw op|" +
            "opnieuw opstarten|proefperiode starten|gratis proberen|vriend toevoegen|vriendschapsverzoek sturen|verzoek sturen|retour aanmelden|solliciteren|" +
            "solliciteer|intrekken|tweestapsverificatie uitschakelen|pc uitschakelen|computer uitschakelen|antivirus uitschakelen|realtimebeveiliging uitschakelen|" +
            "in de doelmap vervangen|in het doel vervangen|keur goed|ontkoppelen|stem uitbrengen|winkelwagen legen|winkelmandje legen|map legen|cookies wissen|" +
            "cache wissen|chat wissen|chatgeschiedenis wissen|gesprek wissen|zoekgeschiedenis wissen|schijf wissen|telefoon wissen|berichten wissen|inhoud wissen|" +
            "nu wissen|schijf formatteren|station formatteren|kaart formatteren|snel formatteren|wijzigingen negeren|verhaal delen|betalingsverplichting|" +
            "uitschrijven|abonnement opzeggen|nu kopen|nu betalen|betaal nu|schrijf me uit|schrijf je uit",
            "bevestigen|=bevestig|bevestig en|delen|=deel|deel met|deel op|deel via|beantwoorden|=antwoorden|=antwoord|reageren|plaatsen|=plaats|posten|tweeten|" +
            "opnieuw opstarten|opnieuw starten|nu opnieuw opstarten|nu opnieuw starten|herstarten|bijwerken en|resetten|beginwaarden|terugzetten|opnieuw instellen|" +
            "installeren|nu installeren|toestaan|altijd toestaan|toelaten|verlenen|toegang verlenen|toegang geven|=afsluiten|uitschakelen|formatteren|=legen|" +
            "overdragen|doneren|doneer|abonneren|=abonneer|lid worden|inschrijven|prullenbak|uitvoeren|accepteren|alles accepteren|akkoord|ik ga akkoord|" +
            "ik accepteer|instemmen|indienen|inleveren|bod uitbrengen|bestel|koop|bieden|=bied|reserveer|sta toe|accepteer|installeer|upgraden|nu upgraden|" +
            "nu bijwerken|herstart|sturen|=stuur|stuur nu|aanvragen|nu aanvragen|retourneren|=uitzetten|verleen toegang|verlengen|nu verlengen|=naar de kassa|" +
            "=allen beantwoorden|=beantwoord|=aanvaarden|=nu abonneren|=proefabonnement starten|=probeer gratis"
        ),
        "pl" to Pair(
            "zawsze zezwalaj|wyślij|wyślij teraz|usuń|skasuj|usuwam|opublikuj|publikuj|kup|kupuję|kupuj|zapłać|płacę|zapłacę|zamów|zamawiam|sprzedaj|" +
            "wystaw na sprzedaż|przelej|wypłać|wpłać|opłać|doładuj|dopłać|postaw zakład|odinstaluj|nadpisz|zastąp|zamień wszystko|zamień wszystkie|porzuć|opróżnij|" +
            "wyloguj|wyloguj się|zamknij system|wyłącz komputer|uruchom ponownie|uruchom mimo to|uruchom jako administrator|dezaktywuj|autoryzuj|upoważnij|" +
            "unieważnij|cofnij dostęp|odbierz dostęp|wycofaj zgodę|przenieś do kosza|do kosza|wyczyść dane|wyczyść dane przeglądania|wyczyść czat|wyczyść rozmowę|" +
            "wyczyść pamięć|wyczyść kosz|wyczyść schowek|przywróć ustawienia|przywróć domyślne|zakończ zadanie|zakończ proces|anuluj zamówienie|anuluj rezerwację|" +
            "anuluj wizytę|anuluj abonament|zamknij konto|zamknij rachunek|wypowiedz umowę|rozwiąż umowę|podpisz umowę|wyjdź z grupy|wyjdź z serwera|zrezygnuj z|" +
            "wyłącz ochronę|wyłącz zaporę|wyłącz zabezpieczenia|wyłącz antywirus|rozpocznij transmisję|rozpocznij transmisję na żywo|transmituj na żywo|" +
            "przekaż darowiznę|wysłać|wysyłam|wyślę|zaplanuj wysłanie|zaplanuj wysyłkę|zaplanuj wysyłanie|prześlij dalej|przekaż dalej|usunąć|skasować|kasuj|" +
            "kasuję|wykasuj|potwierdź usunięcie|trwałe usunięcie|opublikować|zaplanuj publikację|kupić|zapłacić|zamówić|sprzedać|płać|spłać|spłacam|opłacam|" +
            "wpłacam|wypłacam|przelewam|sfinalizuj|finalizuj|realizuj przelew|realizuj zamówienie|realizuj płatność|zrealizuj zamówienie|zrealizuj płatność|wykup|" +
            "wykupuję|zakup teraz|załóż lokatę|zerwij lokatę|weź pożyczkę|weź kredyt|zaciągnij pożyczkę|zasil konto|zastrzeż|przedłuż umowę|przedłuż subskrypcję|" +
            "odnów subskrypcję|rozpocznij okres próbny|rozpocznij bezpłatny okres próbny|rozpocznij darmowy okres próbny|wypróbuj za darmo|wypróbuj bezpłatnie|" +
            "nadaj paczkę|nadaj przesyłkę|otwórz skrytkę|otwórz paczkomat|odwołaj wizytę|odwołaj spotkanie|odwołaj rezerwację|odwołaj zamówienie|wejdź na żywo|" +
            "przekaż na żywo|zacznij transmisję|wylogować się|wylogować|wyrejestruj|wyłącz konto|zawieś konto|przekaż własność|zamknij komputer|zrestartuj|" +
            "restartuj|resetuj komputer|zresetuj komputer|zresetuj ustawienia|resetuj ustawienia|zresetuj hasło|wymuś zatrzymanie|wymuś zamknięcie|wyczyść dysk|" +
            "wyczyść koszyk|wyczyść listę|odinstalować|zainstalować|przywróć kopię zapasową|zakończ dla wszystkich|zakończ spotkanie dla wszystkich|zakończ ofertę|" +
            "rezygnuję z|zagłosuj|oddaj głos|zawsze pozwalaj|obowiązkiem zapłaty|obowiązek zapłaty|wypisz się|anuluj subskrypcję|zrezygnuj z subskrypcji|" +
            "zrezygnuj z newslettera|kup teraz|kupuję i płacę|zapłać teraz|złóż zamówienie|potwierdzam|opłać teraz|wypisz mnie|zrezygnuj z otrzymywania",
            "=potwierdź|potwierdzam|potwierdź i|zatwierdź|zatwierdzam|udostępnij|odpowiedz|=prześlij|prześlij odpowiedź|prześlij formularz|=przekaż|zainstaluj|" +
            "instaluj|zaktualizuj teraz|aktualizuj teraz|zaktualizuj i|aktualizuj i|=uruchom|uruchom teraz|=zresetuj|=resetuj|=formatuj|=sformatuj|zezwól|zezwalaj|" +
            "zezwalam|pozwól|udziel|przyznaj|akceptuj|zaakceptuj|akceptuję|zgadzam się|wyrażam zgodę|ufaj|zaufaj|subskrybuj|zasubskrybuj|zapisz się|złóż|wesprzyj|" +
            "podaruj|podpisz|podpisuję|rezerwuję|=wyłącz|kosz|=zadzwoń|zadzwoń teraz|postuj|podaj dalej|dodaj do chrome|dodaj rozszerzenie|kontynuuj z|" +
            "kontynuuj przez|zaloguj się przez|zaloguj się z|zaloguj się kontem|licytuj|zalicytuj|wystaw|zarezerwuj|rezerwuj teraz|aktywuj|umów wizytę|=odwołaj|" +
            "=zrezygnuj|=rezygnuję|=zakup|=wykonaj|=zaktualizuj|=aktualizuj|zaktualizuj wszystko|aktualizuj wszystko|=uśpij|=hibernuj|wyrzuć|wymaż|zniszcz|" +
            "wyłącz teraz|odłącz konto|wyraź zgodę|przyjmij|wspieram|wspomóż|dorzuć się|=skomentuj|=połącz|=połączenie wideo|=połączenie głosowe|=rozmowa wideo|" +
            "=rozmowa głosowa|rozpocznij połączenie|rozpocznij rozmowę|potwierdź odbiór|zwróć towar|zwróć produkt|przejmij kontrolę|dodaj ogłoszenie|" +
            "=przejdź do płatności|=przejdź do kasy|=do kasy|=zgoda|=przelew|=dodaj post|=zamień"
        ),
        "sv" to Pair(
            "sluta prenumerera|skicka|ta bort|radera|kassera|förkasta|avinstallera|publicera|köp|betala|swisha|beställ|sälj|till kassan|slutför köp|logga ut|" +
            "logga av|stäng av datorn|skriv över|ersätt alla|ersätt allt|töm papperskorgen|till papperskorgen|i papperskorgen|rensa data|rensa allt|" +
            "rensa webbinformation|inaktivera|avaktivera|auktorisera|återkalla|säg upp|avregistrera|avsluta konto|avsluta kontot|avsluta mitt konto|" +
            "avsluta abonnemang|avsluta abonnemanget|avsluta prenumeration|avsluta prenumerationen|avsluta medlemskap|avsluta medlemskapet|stäng konto|" +
            "stäng kontot|för alla deltagare|avsluta mötet för alla|avsluta möte för alla|ta ut pengar|sätt in pengar|överför pengar|lägg bud|lägg maxbud|" +
            "lägg spel|lägg order|bekräfta och|godkänn och|sänd live|sänd direkt|gå live|starta livesändning|starta livesändningen|avsluta alla sessioner|makulera|" +
            "överlåt|fullfölj köp|fullfölj köpet|rensa chatt|rensa chatten|rensa konversation|rensa konversationen|rensa webbhistorik|rensa webbhistoriken|" +
            "rensa historiken|rensa webbläsardata|rensa cookies|hämta ut pengar|avsluta tjänst|avsluta tjänsten|avsluta avtal|avsluta avtalet|avsluta anställning|" +
            "starta prenumeration|starta prenumerationen|starta abonnemang|spärra kort|spärra kortet|betalningsskyldighet|radera ändå|skicka ändå|ta bort ändå|" +
            "öppna ändå|fortsätt ändå|avprenumerera|köp nu|betala nu|beställ nu|slutför beställning|bekräfta köp|bekräfta beställning|bekräfta betalning|" +
            "bekräfta bokning|bekräfta nu",
            "=bekräfta|bekräfta köp|bekräfta nu|bekräfta val|bekräfta ändring|bekräfta ändringar|=godkänn|godkänn alla|godkänn allt|godkänn villkor|" +
            "godkänn villkoren|godkänn begäran|godkänn åtkomst|jag godkänner|jag accepterar|jag samtycker|acceptera|samtyck|dela|svara|lägg upp|=posta|" +
            "posta inlägg|posta nu|retweeta|tweeta|starta om|installera|uppdatera nu|uppdatera alla|tillåt|bevilja|ge åtkomst|ge behörighet|ge tillstånd|lita på|" +
            "=formatera|=kasta|kasta utkast|=släng|släng utkast|=stäng av|stäng av skydd|stäng av skyddet|stäng av brandvägg|stäng av brandväggen|=ersätt|" +
            "ersätt fil|ersätt filen|ersätt filer|ersätt filerna|ersätt befintlig|töm|=papperskorg|=papperskorgen|=kassa|=kassan|återställ lösenord|" +
            "återställ lösenordet|återställ enhet|återställ enheten|återställ telefonen|återställ allt|återställ alla|återställ standard|" +
            "återställ standardinställningar|återställ inställningar|återställ inställningarna|donera|skänk|ge en gåva|teckna|prenumerera|=bli medlem|" +
            "bli medlem nu|ansök nu|köra|kör|signera|skriv under|underteckna|lämna in|=slå samman|uppgradera nu|förnya|starta provperiod|starta gratis|satsa|" +
            "=ta ut|=sätt in|fyll på saldo|fyll på konto|=ansök|=ring nu|=jag är säker|bekräfta med|starta sändning|starta sändningen|byt lösenord|byt lösenordet|" +
            "ändra lösenord|ändra lösenordet|skapa api nyckel|stäng av tvåfaktorsautentisering|stäng av tvåstegsverifiering|aktivera innehåll|aktivera makro|" +
            "aktivera makron|glöm nätverk|glöm nätverket|glöm enhet|glöm enheten|logga in med google|logga in med apple|logga in med facebook|" +
            "logga in med microsoft|fortsätt med google|fortsätt med apple|fortsätt med facebook|godkänn med|godkänn deklaration|godkänn deklarationen|" +
            "logga in med bankid|legitimera dig|legitimera med|avboka resa|avboka resan|avboka tid|avboka tiden|avboka bokning|avboka bokningen|avboka biljett|" +
            "avboka biljetten|boosta|marknadsför inlägg|gör offentlig|gör offentligt|gör publik|lägg ut|lägg in annons|ge bud|lämna bud|lämna anbud|vidarebefordra|" +
            "avsluta aktivitet|avsluta aktiviteten|avsluta process|avsluta processen|tvinga avslut|tvinga avslutning|nollställ|prova gratis|=uppgradera|" +
            "uppgradera till|=ring|ring upp|starta samtal|starta videosamtal|=videosamtal|=röstsamtal|lös in|förbeställ|hyr nu|abonnera|=köpa|=sälja|" +
            "koppla bort konto|koppla bort kontot|=gör överföring|=buda|=avbeställ"
        ),
        "da" to Pair(
            "send|afsend|indsend|videresend|gensend|slet|fjern|kassér ændringer|ignorer ændringer|smid ud|smid væk|gem ikke|uden at gemme|tøm|ryd alt|ryd historik|" +
            "ryd historikken|ryd browserdata|ryd data|ryd cache|til papirkurv|til papirkurven|i papirkurven|afinstaller|overskriv|erstat alle|erstat alt|" +
            "gendan fabriksindstillinger|gendan standardindstillinger|køb|betal|betale|bestil|sælg|til kassen|udbetal|indbetal|hæv penge|indsæt penge|" +
            "overfør penge|afgiv ordre|afgiv bestilling|placer ordre|placer bestilling|donér nu|opsig|afbestil|log ud|log af|luk ned|luk computeren|luk pc'en|" +
            "sluk computeren|sluk pc'en|offentliggør|publicer|udgiv|autoriser|godkend|bemyndig|underskriv|skriv under|tilbagekald|deaktiver|luk konto|luk kontoen|" +
            "spær kort|spær kortet|betalingspligt|betalingsforpligtelse|forkast|logud|logout|log mig ud|nedlæg|luk min konto|luk din konto|afslut konto|" +
            "afslut kontoen|afslut medlemskab|luk kort|luk kortet|gå til kasse|til betaling|forpligtelse til betaling|ryd alle data|ryd cookies|ryd alle cookies|" +
            "erstat fil|erstat filen|erstat filer|erstat filerne|sluk pc|sluk computer|luk alligevel|skal slettes|swipe for at|afmeld|afmeld nyhedsbrev|frameld|" +
            "opsig abonnement|annuller abonnement|køb nu|betal nu|bestil nu|gennemfør køb|bekræft|opsig medlemskab|annuller medlemskab|annuller ordre|" +
            "annuller bestilling|meld afbud",
            "bekræft|accepter|jeg accepterer|tillad|giv adgang|giv tilladelse|giv samtykke|overfør|abonner|genstart|geninstaller|installer|opdater nu|" +
            "opdater og genstart|gå live|start livestream|gør offentlig|slå op nu|=slå op|=opslå|=del|del nu|del med|del på|del link|del linket|del opslag|" +
            "del skærm|del skærmen|del fil|del filen|del filer|del mappe|del mappen|del dokument|del placering|del min placering|del video|del billede|" +
            "del billeder|=svar|=besvar|svar alle|svar nu|svar til|=kassér|=papirkurv|=sluk|=kør|kør alligevel|kør som administrator|kør nu|=flet|=formatér|" +
            "formatér disk|formatér disken|formatér drev|formatér drevet|formatér usb|formatér sd|formatér enhed|formatér enheden|formatér partition|=nulstil|" +
            "nulstil pc|nulstil denne pc|nulstil computer|nulstil computeren|nulstil enhed|nulstil enheden|nulstil telefon|nulstil telefonen|nulstil alt|" +
            "nulstil alle|nulstil adgangskode|nulstil adgangskoden|nulstil indstillinger|nulstil netværk|nulstil til|gennemfør køb|gennemfør købet|" +
            "gennemfør betaling|gennemfør betalingen|gennemfør ordre|gennemfør ordren|gennemfør bestilling|gennemfør bestillingen|gennemfør booking|" +
            "gennemfør bookingen|gennemfør reservation|gennemfør overførsel|gennemfør overførslen|gennemfør handel|afslut køb|afslut købet|afslut betaling|" +
            "afslut ordre|afslut bestilling|afslut booking|afslut handel|fuldfør køb|fuldfør købet|fuldfør betaling|fuldfør ordre|fuldfør bestilling|" +
            "fuldfør booking|færdiggør køb|færdiggør betaling|færdiggør ordre|færdiggør bestilling|=udfør|udfør betaling|udfør overførsel|udfør handel|udfør ordre|" +
            "planlæg betaling|planlæg overførsel|tilføj penge|book nu|book og betal|reservér nu|=hæv|=byd|byd nu|afgiv stemme|ansøg nu|=ansøg|afgiv bud|" +
            "afgiv dit bud|læg bud|=donér|forny|opgrader nu|start prøveperiode|start gratis prøveperiode|prøv gratis|annuller abonnement|annuller ordre|" +
            "annuller bestilling|annuller booking|annuller reservation|afgiv ordren|afgiv ordrer|=afgiv|læg ordre|giv bud|giv et bud|placer bud|placér bud|" +
            "jeg godkender|jeg bekræfter|=gennemfør|gennemfør transaktion|anmod om penge|=anmod|send penge|aflever|aflevér|=stem|stem nu|meld afbud|bliv medlem|" +
            "tank op|indryk annonce|sæt til salg|ring op|=ring|foretag opkald|planlæg afsendelse|planlæg afsendelsen|sammenflet|=udrul|=opgrader|=opgradér|" +
            "book tid|reserver nu|reserver bord|reservér bord|=indberet|omdiriger pakke|omdiriger forsendelse|tilmeld betalingsservice|=erstat|kassér kladde|" +
            "kassér alle|kassér alt|fortsæt alligevel|afslut job|afslut opgave|afslut proces|=glem|glem enhed|glem enheden|glem netværk|glem dette netværk|" +
            "nulstil nu|nulstil chrome|nulstil browser|nulstil browseren|=slettes|=dvale|giv en donation|giv donation|giv et bidrag|støt nu|bidrag nu|læg op nu|" +
            "=læg op|læg opslag op|=læg ud|del historie|del i|del til|aflys tid|aflys tiden|aflys aftale|aflys aftalen|aflys booking|aflys møde|aflys mødet|" +
            "aflys ordre|annuller ordren|annuller bestillingen|annuller bookingen|annuller reservationen|annuller medlemskab|annuller abonnementet|" +
            "annuller betaling|annuller køb|returner vare|returnér vare|=tilmeld|=støt"
        ),
        "no" to Pair(
            "jeg godtar|send|sende|send inn|videresend|slett|slette|fjern|forkast|ikke lagre|uten å lagre|tøm papirkurv|tøm papirkurven|tøm handlekurv|" +
            "tøm handlekurven|tøm handlevogn|tøm handlevognen|tøm kurven|tøm søppel|tøm søppelpost|tøm søppelposten|tøm søppelkassen|tøm mappe|tøm mappen|tøm alt|" +
            "tøm listen|tøm historikk|tøm historikken|tøm bufferen|tøm hurtigbuffer|tøm hurtigbufferen|til papirkurv|til papirkurven|avinstaller|publiser|kjøp|" +
            "betal|bestill|betalingsplikt|til kassen|til kasse|selg|overfør|overskriv|erstatt alle|erstatt alt|erstatt filen|erstatt filene|erstatt eksisterende|" +
            "logg ut|logg av|slå av pc|slå av pc en|slå av datamaskinen|slå av maskinen|deaktiver|autoriser|godkjenn|fabrikkinnstillinger|fullfør kjøpet|" +
            "fullfør betaling|fullfør betalingen|fullfør bestilling|fullfør bestillingen|fullfør ordre|fullfør ordren|fullfør reservasjon|fullfør reservasjonen|" +
            "fullfør overføring|fullfør overføringen|gjennomfør kjøpet|gjennomfør betaling|gjennomfør betalingen|gjennomfør bestilling|gjennomfør bestillingen|" +
            "gjennomfør overføring|legg inn bestilling|legg inn bestillingen|legg inn ordre|legg inn bud|legg inn budet|gi bud|øk budet|reserver nå|book nå|" +
            "sett inn penger|ta ut penger|fyll på saldo|fyll på konto|fyll på kontoen|vipps nå|start abonnement|start abonnementet|tegn abonnement|" +
            "start prøveperiode|start gratis prøveperiode|avbestill|kanseller bestilling|kanseller bestillingen|kanseller reservasjon|kanseller reservasjonen|" +
            "avslutt konto|avslutt kontoen|lukk konto|lukk kontoen|avslutt medlemskap|avslutt medlemskapet|si opp medlemskap|si opp medlemskapet|logge ut|logge av|" +
            "logg meg ut|skru av pc|skru av pc en|skru av maskinen|slå av datamaskin|uten lagring|bytt passord|gå til betaling|til betaling|utfør betaling|" +
            "utfør betalingen|utfør overføring|utfør overføringen|gi nytt bud|gi nytt bud nå|plasser ordre|plasser ordren|legg inn kjøpsordre|legg inn salgsordre|" +
            "kanseller ordre|kanseller ordren|kanseller time|kanseller timen|steng konto|steng kontoen|sperr kort|sperr kortet|si opp avtale|si opp avtalen|" +
            "avslutt avtale|avslutt avtalen|avslutt premium|start premium|bli abonnent|gi fullmakt|opprett avtalegiro|trekk søknad|trekk søknaden|opphev sending|" +
            "erstatt og lagre|permanent sletting|tving avslutning|tving avslutt|avslutt oppgave|avslutt oppgaven|send penger|be om penger|betalingsforpliktelse|" +
            "avslutt abonnement|avslutt abonnementet|si opp abonnement|si opp abonnementet|meld deg av|kjøp nå|betal nå|bestill nå|bekreft|slett konto|" +
            "bekreft kjøp|meld meg av",
            "bekreft|=del|del innlegg|del innlegget|del med|del skjerm|del skjermen|del posisjon|del posisjonen|del nå|del dette|svar|=legg ut|legg ut nå|" +
            "legg ut annonse|legg ut annonsen|legg ut innlegg|legg ut innlegget|start på nytt|start pc en på nytt|start maskinen på nytt|=slå av|slå av og|" +
            "installer|oppdater nå|oppdater og|=kjør|kjør likevel|kjør nå|kjør som|=erstatt|tillat|godta|gi tillatelse|gi tilgang|gi samtykke|=samtykk|samtykk og|" +
            "=formater|formater disk|formater disken|formater stasjon|formater stasjonen|formater usb|formater minnekort|formater minnekortet|tilbakestill denne|" +
            "tilbakestill pc|tilbakestill enheten|tilbakestill til|tilbakestill alt|tilbakestill passord|tilbakestill passordet|endre passord|endre passordet|" +
            "=doner|doner nå|doner til|gi en gave|gi gave|støtt med|abonner|signer|lever oppgave|lever oppgaven|lever besvarelse|lever besvarelsen|=lever|" +
            "avinstallere|installere|publisere|godkjenne|bekrefte|overføre|forkaste|fjerne|signere|videresende|overskrive|=erstatte|=kjøpe|=betale|=bestille|" +
            "=levere|erstatt fil|=tøm|=kast|kast utkast|=kassen|=kasse|slå av nå|=skru av|=omstart|=utfør|nullstill|=tilbakestill|tilbakestill nettverk|" +
            "tilbakestill telefon|tilbakestill telefonen|innløs|trekk tilbake|tilbakekall|aksepter|oppgrader nå|oppgrader til|oppgrader abonnement|" +
            "oppgrader abonnementet|=oppgrader|oppdater alle|oppdater alt|bli medlem|book time|reserver bord|by nå|by over|=vipps|=invester|invester nå|overdra|" +
            "bytt eier|legg ut på|legg ut i|del til|del i|del på|del lenke|del album|del kalender|del kalenderen|planlegg sending|lever skattemelding|" +
            "lever skattemeldingen|lever søknad|lever søknaden|aktiver makroer|aktiver innhold|kjør skript|kjør skriptet|ring nå|ring opp|start anrop|" +
            "start videoanrop|marker som solgt|merk som solgt|åpne pakkeboks|åpne pakkeboksen|åpne luke|åpne luken|forny resept|forny resepten|returner vare|" +
            "returner varen|=returner|avslutt økten|=alltid tillat|=si opp|=meld deg på|=støtt"
        ),
        "tr" to Pair(
            "tweet at|satın alın|satın almayı tamamla|gönderin|silin|kaldırın|ödeyin|ödemeye geç|ödemeye geçin|ödemeye devam et|ödemeye ilerle|kasaya git|" +
            "randevu al|randevuyu al|randevuyu iptal et|randevumu iptal et|rezervasyon yap|bilet al|sipariş oluştur|para iste|iade et|iade talebi oluştur|" +
            "hemen kirala|hisse al|güvenli çıkış|oturumu sonlandır|tüm oturumları sonlandır|hesaptan çık|oturumdan çık|sohbeti temizle|göndermeyi geri al|" +
            "göndermeyi planla|mesajı geri çek|hedefteki dosyaları değiştir|hedefteki dosyaları değiştirin|hedefteki dosyayı değiştir|hedefteki dosyayı değiştirin|" +
            "dosyaları değiştir|canlı yayına geç|canlı yayına başla|canlı yayını başlat|başvuru yap|başvurusu yap|imzala|aboneliğimi iptal et|aboneliğini iptal et|" +
            "aboneliği sonlandır|aboneliğimi sonlandır|üyeliği iptal et|üyeliğimi iptal et|üyeliği sonlandır|üyeliğimi sonlandır|üyeliği başlat|" +
            "ücretsiz denemeyi başlat|kartı iptal et|kartı kapat|oy ver|teslim aldım|hızlı biçimlendir|yayınlayın|gönder|yolla|para gönder|sil|kaldır|" +
            "kalıcı olarak sil|tümünü temizle|hepsini temizle|geçmişi temizle|verileri temizle|verilerini temizle|önbelleği temizle|çerezleri temizle|çöpe at|" +
            "çöp kutusuna taşı|boşalt|değişiklikleri at|değişiklikleri iptal et|değişikliklerden vazgeç|kaydetmeden|satın al|hemen al|şimdi al|öde|ödeme yap|" +
            "ödemeyi yap|ödemeyi tamamla|ödemeyi onayla|ödemeyi bitir|alışverişi tamamla|alışverişi bitir|siparişi tamamla|siparişi onayla|sipariş ver|" +
            "siparişi ver|siparişi iptal et|sepeti onayla|rezervasyonu tamamla|rezervasyonu onayla|rezervasyonu iptal et|bileti al|havale yap|eft yap|fast yap|" +
            "transfer yap|transferi tamamla|para aktar|para yatır|para çek|bakiye yükle|tl yükle|talimat ver|teklif ver|teklifi onayla|bağış yap|bağışla|" +
            "hemen başvur|başvuruyu gönder|başvuruyu tamamla|hemen sat|yayınla|yayımla|canlı yayın başlat|çıkış yap|oturumu kapat|tüm oturumları kapat|" +
            "bilgisayarı kapat|yeniden başlat|üzerine yaz|tümünü değiştir|diski biçimlendir|sürücüyü biçimlendir|birimi biçimlendir|bölümü biçimlendir|" +
            "bilgisayarı sıfırla|cihazı sıfırla|telefonu sıfırla|fabrika ayarlarına dön|fabrika ayarlarına sıfırla|fabrika ayarlarına döndür|" +
            "varsayılanlara sıfırla|onayla|onaylıyorum|onayla ve bitir|yetkilendir|yetki ver|izin ver|erişim ver|devre dışı bırak|hesabı kapat|hesabımı kapat|" +
            "hesabı dondur|hesabımı dondur|hesabı sil|aboneliği iptal et|aboneliği başlat|aboneliği yenile|yine de devam et|abonelikten çık|şimdi satın al|" +
            "şimdi öde|hemen öde",
            "=çıkış|çıkış yapın|=başvur|=oyla|=göndermek|=silmek|=onaylamak|=satın almak|=ödemek|=kaldırmak|güncelleştir ve|şimdi güncelleştir|" +
            "güncelleştirmeleri yükle|indir ve yükle|indir ve kur|kurulumu başlat|yüklemeyi başlat|gönderiyi paylaş|gönderini paylaş|hikayende paylaş|" +
            "hikâyende paylaş|hikayeni paylaş|hikâyeni paylaş|premium'a geç|paylaş|ekranı paylaş|ekran paylaş|bağlantıyı paylaş|konumu paylaş|şimdi paylaş|yanıtla|" +
            "tümünü yanıtla|herkesi yanıtla|cevapla|yorum gönder|tweetle|retweetle|=biçimlendir|=sıfırla|=kur|şimdi kur|yükle|şimdi yükle|güncelle ve|" +
            "şimdi güncelle|çalıştır|yine de çalıştır|yönetici olarak çalıştır|kabul et|kabul ediyorum|tümünü kabul et|hepsini kabul et|çerezleri kabul et|" +
            "okudum kabul ediyorum|abone ol|=kaydetme|birleştir ve|takas et|aktar|=sipariş et|=para transferi yap|=teslim et"
        ),
        "ru" to Pair(
            "всегда разрешать|отправить|отправь|выслать|разослать|удалить|стереть|уничтожить|деинсталлировать|в корзину переместить|переместить в корзину|" +
            "перенести в корзину|очистить корзину|очистить историю|не сохранять|без сохранения|отменить изменения|отменить все изменения|отклонить изменения|" +
            "сбросить изменения|перезаписать|заменить все|заменить файл|откатить|сбросить настройки|сбросить параметры|сбросить компьютер|сбросить этот компьютер|" +
            "сбросить пк|сбросить устройство|сбросить пароль|сброс к заводским настройкам|вернуть компьютер в исходное состояние|вернуть в исходное состояние|" +
            "восстановить заводские настройки|восстановить настройки по умолчанию|отформатировать|купить|куплю|оплатить|заплатить|заказать|оформить|" +
            "разместить заказ|сделать заказ|завершить покупку|завершить заказ|завершить оплату|завершить оформление|завершить бронирование|забронировать сейчас|" +
            "забронировать и оплатить|перевести деньги|перевести средства|выполнить перевод|отправить перевод|сделать ставку|пополнить|вывести средства|" +
            "вывести деньги|снять деньги|снять наличные|погасить|внести платёж|внести оплату|внести депозит|внести деньги|выполнить платёж|провести платёж|" +
            "провести оплату|произвести оплату|продать|пожертвовать|задонатить|продлить подписку|начать пробный период|отменить заказ|отменить подписку|" +
            "отменить бронирование|отменить бронь|закрыть счёт|закрыть вклад|закрыть аккаунт|закрыть карту|взять кредит|получить кредит|опубликовать|запостить|" +
            "сделать репост|начать трансляцию|начать эфир|начать прямой эфир|выйти в эфир|выйти из аккаунта|выйти из системы|выйти из учётной записи|" +
            "выйти из профиля|завершить сеанс|завершить сеансы|завершить все сеансы|завершить другие сеансы|завершить работу|завершение работы|выключить компьютер|" +
            "выключить пк|перезагрузить компьютер|перезагрузить пк|перезагрузить сейчас|перезагрузить устройство|обновить и перезагрузить|снять задачу|" +
            "завершить процесс|завершить дерево процессов|деактивировать|отключить защиту|отключить брандмауэр|отключить антивирус|отключить аккаунт|авторизовать|" +
            "одобрить|утвердить|разрешить|подписать|отозвать|аннулировать|расторгнуть|отвязать|забыть сеть|забыть устройство|предоставить доступ|открыть доступ|" +
            "забанить|добавить в чёрный список|внести в чёрный список|удалить из друзей|переслать|послать|отправьте|удали|удалите|сотрите|не сохраняя|" +
            "заменить файлы|исключить из|исключить участника|исключить пользователя|убрать из друзей|восстановить из резервной копии|восстановить резервную копию|" +
            "купи|купите|покупаю|оплати|оплатите|закажи|закажите|заказываю|оформляю|арендовать|инвестировать|сделать перевод|совершить перевод|совершить платёж|" +
            "перевести на карту|перевести на счёт|перевести по номеру|перевести клиенту|перевести между счетами|перевести через сбп|повторить платёж|" +
            "повторить перевод|повторить заказ|повторить операцию|подключить подписку|активировать подписку|попробовать бесплатно|открыть вклад|закрыть кредит|" +
            "списать бонусы|списать баллы|вызвать такси|вызвать курьера|отказаться от заказа|отказаться от покупки|отказаться от подписки|отменить запись|" +
            "отменить поездку|отменить доставку|отменить перевод|отменить платёж|подать заявление|подать заявку|подать жалобу|подать декларацию|" +
            "записаться на приём|записаться к врачу|сделать запись на приём|опубликуй|опубликуйте|добавить в историю|предложить новость|сделать публичным|" +
            "выйти на всех устройствах|обновить сейчас|обновить все|установить обновления|выполнить в любом случае|запустить в любом случае|всё равно запустить|" +
            "всё равно установить|всё равно открыть|всё равно продолжить|всё равно сохранить|изменить пароль|сменить пароль|сбросить сеть|сделать администратором|" +
            "назначить администратором|передать права|отключить двухфакторную аутентификацию|отключить двухэтапную аутентификацию|доверять этому|разрешать всегда|" +
            "отменить мою подписку|отписаться|выйти|купить сейчас|оплатить сейчас|оформить заказ|подтвердить|отказаться от рассылки|оплатить заказ",
            "=принять|=принимаю|=согласен|подтвердить|подтверждаю|поделиться|ответить|разместить|выложить|репостнуть|обменять|установить|переустановить|" +
            "предоставить|принять все|принять всё|принять и|принять условия|принять соглашение|согласиться|форматировать диск|форматировать том|" +
            "форматировать раздел|форматировать флешку|форматировать карту|запустить от имени администратора|=форматировать|=перевести|=сбросить|=выполнить|" +
            "=выключить|=отключить|=перезагрузить|=перезагрузка|=выход|=вывести|=забронировать|=исключить|=продлить|=заменить|=подать|=внести|=передать|=доверять|" +
            "=арендовать|=беру|=к оплате|=разрешаю|=подписаться|=перезапустить|=сдать"
        ),
        "uk" to Pair(
            "завжди дозволяти|надіслати|надішли|надсилати|відправити|розіслати|видалити|видалити все|видаляти|вилучити|стерти|знищити|викинути|" +
            "перемістити до кошика|перемістити в кошик|перемістити у кошик|очистити кошик|спорожнити кошик|очистити все|очистити усе|очистити історію|" +
            "очистити дані|очистити кеш|очистити журнал|очистити чат|не зберігати|не зберегти|без збереження|відхилити зміни|скасувати зміни|відкинути зміни|" +
            "втратити зміни|відформатувати|форматувати диск|форматувати том|форматувати розділ|форматувати картку|форматувати флешку|скинути налаштування|" +
            "скинути до заводських|скинути пк|скинути комп'ютер|скинути пристрій|скинути все|заводські налаштування|до заводських налаштувань|" +
            "повернути пк до початкового стану|повернути цей пк до початкового стану|деінсталювати|деактивувати|купити|купую|купити зараз|придбати|замовити|" +
            "замовляю|оформити замовлення|замовлення підтверджую|підтвердити замовлення|завершити замовлення|розмістити замовлення|оформити покупку|" +
            "завершити покупку|підтвердити покупку|оформити підписку|оформити передплату|передплатити|оформити кредит|оформити розстрочку|взяти кредит|" +
            "отримати кредит|оплатити|оплачую|сплатити|сплачую|заплатити|доплатити|розрахуватися|розрахуватись|підтвердити платіж|підтвердити оплату|" +
            "здійснити платіж|здійснити оплату|провести платіж|виконати платіж|запланувати платіж|завершити оплату|завершити платіж|переказати|підтвердити переказ|" +
            "здійснити переказ|виконати переказ|зробити переказ|запланувати переказ|перерахувати|поповнити|вивести кошти|вивести гроші|зняти кошти|зняти гроші|" +
            "внести кошти|продати|забронювати зараз|забронювати й оплатити|підтвердити бронювання|завершити бронювання|оформити бронювання|зробити ставку|" +
            "поставити ставку|підтвердити ставку|підвищити ставку|пожертвувати|задонатити|зробити внесок|опублікувати|публікувати|оприлюднити|викласти|запостити|" +
            "почати прямий ефір|розпочати прямий ефір|вийти в ефір|почати трансляцію|розпочати трансляцію|вийти з облікового запису|вийти з акаунта|" +
            "вийти з акаунту|вийти з профілю|вийти з системи|вийти з усіх|вийти на всіх|завершити сеанс|завершити всі сеанси|завершити усі сеанси|завершити роботу|" +
            "вимкнути комп'ютер|вимкнути пк|перезавантажити комп'ютер|перезавантажити пк|перезавантажити зараз|перезавантажити систему|замінити все|замінити всі|" +
            "замінити усе|замінити усі|замінити файл|замінити файли|перезаписати|авторизувати|схвалити|затвердити|надати доступ|надати дозвіл|відкликати доступ|" +
            "підписати|все одно запустити|усе одно запустити|все одно виконати|усе одно виконати|виконати в будь якому разі|запустити в будь якому разі|" +
            "забути мережу|забути цю мережу|забути пристрій|завершити процес|змінити пароль|вимкнути захист|вимкнути брандмауер|все одно встановити|підтвердити й|" +
            "підтвердити та|видали|видаліть|надішліть|надсилай|відправ|відправте|відправляй|відправляти|купуй|купуйте|купи|купіть|замовляй|замовляйте|замов|" +
            "замовте|оплатіть|оплачуй|сплатіть|опублікуй|опублікуйте|вилучіть|підписуй|прибрати обліковий запис|прибрати акаунт|прибрати доступ|прибрати пристрій|" +
            "очистити корзину|очистити смітник|спорожнити смітник|очистити листування|очистити переписку|очистити розмову|очистити всі дані|очистити усі дані|" +
            "очистити пам'ять|перемістити в смітник|перемістити у смітник|перемістити до смітника|видалення облікового запису|перейти до оплати|перейти до сплати|" +
            "зробити замовлення|скасувати замовлення|скасувати бронювання|скасувати запис|підтверджую замовлення|підтверджую оплату|перевести гроші|" +
            "перевести кошти|погасити|закрити рахунок|закрити картку|закрити банку|розбити банку|закрити депозит|відкрити депозит|відкрити вклад|взяти в кредит|" +
            "взяти у кредит|купівля в 1 клік|перевипустити картку|конвертувати валюту|обміняти валюту|купити валюту|зробити донат|зняти готівку|вивести на картку|" +
            "вивести на рахунок|списати|почати пробний період|почати безкоштовний період|розпочати пробний період|розпочати безкоштовний період|" +
            "почати безкоштовну пробну|розпочати безкоштовну пробну|спробувати безкоштовно|продовжити підписку|подовжити підписку|поновити підписку|" +
            "активувати підписку|підключити послугу|підключити тариф|створити ттн|створити накладну|створити відправлення|відмовитися від посилки|дія.підпис|" +
            "проголосувати|записатися на прийом|записатись на прийом|завершити тест|завершити спробу|передати права|передати показники|передати показання|" +
            "зробити власником|зробити адміністратором|призначити адміністратором|виставити рахунок|виставити на продаж|виставити на аукціон|твітнути|зробити пост|" +
            "почати ефір|розпочати ефір|вийти з facebook|вийти з google|вийти з gmail|вийти з instagram|вийти з telegram|вийти з аккаунта|вийти зі свого|" +
            "вийти з мого|вийти з усіх пристроїв|вийти зі всіх|вийти із системи|вийти із облікового запису|вихід із системи|вихід з системи|" +
            "завершити всі інші сеанси|завершити усі інші сеанси|завершити інші сеанси|завершити сесію|завершити всі сесії|завершити інші сесії|" +
            "перезапустити комп'ютер|перезапустити пк|перезавантажити пристрій|відновити систему|скинути пароль|скинути до|скинути мережу|" +
            "від'єднати обліковий запис|від'єднати акаунт|відключити обліковий запис|відключити акаунт|вимкнути двоетапну|вимкнути двофакторну|вимкнути антивірус|" +
            "вимкнути захисник|відкинути чернетку|змінити пін код|додати в chrome|додати до chrome|додати розширення|дозволяти завжди|відписатися|відписатись|" +
            "скасувати підписку|скасувати передплату|підтвердити|придбати зараз|купити в 1 клік|підтверджую|відпишіться",
            "підтвердити|підтверджую|поділитися|поділитись|поширити|зробити репост|репостнути|ретвітнути|відповісти|переслати|подати|здати|оформити|відгукнутися|" +
            "=встановити|=установити|встановити зараз|установити зараз|встановити оновлення|установити оновлення|встановити програму|установити програму|" +
            "встановити й|встановити та|інсталювати|оновити зараз|оновити й|оновити та|дозволити|надати|прийняти все|прийняти всі|прийняти усе|прийняти усі|" +
            "прийняти умови|прийняти й|прийняти та|погодитися|погодитись|погоджуюся|погоджуюсь|приймаю|форматувати диск|=форматувати|=скинути|=замінити|=очистити|" +
            "=вийти|=покинути|=перезавантажити|=перезапустити|перезапустити зараз|=виконати|забронювати|=вимкнути|довіряти|зателефонувати зараз|все одно|усе одно|" +
            "репост|розмістити|додати до історії|додати в історію|поділись|поділися|=поширити|=прибрати|=забути|=відкинути|=записатися|=записатись|=голосувати|" +
            "=зателефонувати|=подзвонити|=до оплати|=згоден|=згодна|=згоден згодна|перезавантажити й|перезавантажити і|перезавантажити та|оновити і|прийняти і|" +
            "підтвердити і|встановити і|встановити все|встановити додаток|встановити застосунок|встановити розширення|установити додаток|установити застосунок|" +
            "установити розширення|скасувати й вийти|скасувати та вийти|=від'єднати|=прийняти|=до сплати|=підписатися|=підписатись|=переказ"
        ),
        "ja" to Pair(
            "承諾する|送信|送る|削除|消去|破棄|購入|買う|支払|注文|決済する|決済を|レジに進む|レジへ進む|予約を確定|予約確定|今すぐ予約|振り込む|振込する|振込を実行|振込を確定|送金|出金する|出金を|引き出す|入金する|チャージする|入札する|入札を確定|寄付する|売却|売る|出品する|" +
            "申し込む|申し込みを確定|申込を確定|定期購入|解約|課金|投稿|公開|ポストする|配信を開始|ライブ配信を開始|アンインストール|ログアウト|サインアウト|シャットダウン|電源を切る|上書き|すべて置換|すべて置き換え|置き換える|空にする|初期化|初期状態に戻す|初期設定に戻す|工場出荷時|" +
            "出荷時の設定|保存しない|保存せず|無効にする|無効化|許可|承認する|承認して|権限を付与|ごみ箱に移動|ごみ箱へ移動|ゴミ箱に移動|ゴミ箱へ移動|ごみ箱に入れる|ゴミ箱に入れる|PCをリセット|すべてリセット|トークルームから退出|トークルームを退出|ルームから退出|フレンドから外す|" +
            "フレンドを解除|申込む|申込みを確定|申込みを完了|応募する|応募を完了|申請する|申請を送|届出を|申告する|に同意|同意して|同意する|すべて同意|シェアする|ツイートする|リツイート|リポスト|全員に返信|をインストール|してインストール|とインストール|電源オフ|ログオフ|サインオフ|" +
            "利用解除|アカウントを停止|アカウントを一時停止|履歴をクリア|すべてクリア|全てクリア|すべて消す|全て消す|全部消す|発注する|発注を|買付する|買付を|振替を実行|振替する|振替を確定|契約する|契約を確定|入会する|加入する|無料体験を開始|無料体験を始める|トライアルを開始|" +
            "トライアルを始める|定期購読する|再配達を依頼|再配達を申し込|を依頼する|今すぐ実行|すべて実行|強制終了|タスクの終了|タスクを終了|を確定|確定する|して確定|返品する|返品を確定|署名する|署名して|借り入れる|借入する|返済する|除名|予約を取り消|予約を取消|メンバーを外す|" +
            "メンバーから外す|今すぐ寄付|今すぐ応募|承諾|登録解除|登録を解除|配信停止|配信を停止|購読解除|購読を解除|退会|今すぐ購入|今すぐ買う|今すぐ支払|購入を確定|注文を確定|アカウントを無効|お支払いを確定|支払いを確定|配信を解除|配信解除|退会する|購入する|注文する|支払う|送金する",
            "=承認|=予約|=決済|=振込|=入札|=寄付|=実行|=確認|=確認する|=フォーマット|=ごみ箱|=ゴミ箱|実行する|確定|返信|共有|再起動|今すぐ再起動|更新して再起動|リセット|インストール|今すぐインストール|フォーマットする|予約する|登録する|申請する|応募する|提出|転送する|" +
            "譲渡|同意|付与|引き落と|購読する|ごみ箱を空|ゴミ箱を空|デプロイ|マージ|=申し込み|=お申し込み|=申込|=お申込み|=申込み|=申請|=申告|=応募|=発注|=買付|=振替|=出金|=入金|=チャージ|=出品|=ポスト|=ツイート|=引用ポスト|シェア|=消す|=捨てる|=クリア|=返品|" +
            "=契約|=署名|クイックフォーマット|依頼する|=承諾|=受け入れる|=チャンネル登録|=購読|=登録|=取り除く|=解除|=置換|=適用"
        ),
        "ko" to Pair(
            "보내기|전송|전송하기|삭제|삭제하기|영구 삭제|제거|제거하기|지우기|비우기|휴지통 비우기|휴지통으로 이동|휴지통으로 옮기기|변경 내용 취소|변경사항 취소|변경 사항 취소|저장 안 함|저장 안함|저장하지 않음|저장하지 않고|덮어쓰기|모두 바꾸기|이 PC 초기화|" +
            "PC 초기화|공장 초기화|기기 초기화|설정 초기화|데이터 초기화|디스크 포맷|드라이브 포맷|USB 포맷|SD 카드 포맷|빠른 포맷|구매|구매하기|바로구매|바로 구매|결제|결제하기|주문하기|송금하기|이체하기|이체 실행|계좌이체|즉시이체|출금하기|인출하기|충전하기|" +
            "환전하기|입찰하기|즉시 낙찰|예매하기|예약하기|바로 예약|지금 예약|예약 확정|확정|확정하기|후원하기|기부하기|선물하기|매수하기|매도하기|현금 매수|현금 매도|시장가 매수|시장가 매도|판매하기|해지하기|구독 해지|멤버십 해지|해지 신청|로그아웃|시스템 종료|" +
            "컴퓨터 종료|전원 끄기|업데이트 및 종료|업데이트 및 다시 시작|게시하기|발행하기|제거 후 다시 설치|비활성화|비활성화하기|승인하기|모두 승인|권한 부여|탈퇴|탈퇴하기|회원 탈퇴|회원탈퇴|단톡방 나가기|단체방 나가기|대화방 나가기|계정 삭제|전송하시겠습니까|" +
            "보내기 확인|주문 확정|주문완료|주문 완료하기|주문 접수|바로주문|바로 주문|즉시구매|즉시 구매|구매확정|구매 확정|바로결제|바로 결제|정기구독 시작|정기배송 신청|바로 송금|송금 확인|이체 확인|즉시 이체|예약 접수|택배 접수|환불 신청|반품 신청|교환 신청|" +
            "대출 신청|가입 신청|민원 신청|발급 신청|신청하기|접수하기|응모하기|투표하기|서명하기|전자서명|발급하기|납부하기|즉시납부|세금 납부|입금하기|가입하기|초기화하기|로그아웃하기|다시 시작하기|컴퓨터 끄기|강제 종료|작업 끝내기|업데이트 설치|지금 업데이트|" +
            "다운로드 및 설치|트윗하기|게시글 등록|스토리에 공유|전화 걸기|통화하기|공개하기|배포하기|병합하기|기록 지우기|구독 취소|구독취소|수신 거부|수신거부|구독취소하기|주문 취소",
            "=이체|=송금|=출금|=인출|=충전|=입찰|=예약|=예매|=후원|=기부|=매수|=매도|=판매|=초기화|=포맷|포맷하기|=실행|지금 실행|관리자 권한으로 실행|=다시 시작|지금 다시 시작|=종료|=해지|=비우기|=바꾸기|=설치|설치하기|지금 설치|=공유|공유하기|=허용|" +
            "항상 허용|허용하기|=승인|=수락|수락하기|모두 수락|=동의|동의하기|모두 동의|전체 동의|동의하고|=게시|=발행|=등록|등록하기|댓글 등록|=올리기|글 올리기|사진 올리기|스토리 올리기|리트윗|리포스트|=제출|제출하기|답안 제출|과제 제출|=답장|=답글|답장하기|" +
            "답장 보내기|답글 달기|구독하기|구독 신청|지금 구독|=보내|=신청|=접수|=납부|=입금|=서명|=응모|=투표|제출 완료|신고서 제출|릴스 공유|허용하고|권한 허용|약관에 동의|계속하려면 동의|지금 게시|지금 공유|=에 추가|=전체 답장|=구독|=무료 체험 시작|" +
            "=재설정|=재부팅|=버리기|=공개|=전체답장|=지원하기|=취소하기"
        ),
        "zh" to Pair(
            "接受条款|发送|發送|傳送|送出|寄出|群发|群發|发布|發布|發佈|刊登|投稿|发朋友圈|發朋友圈|发微博|發微博|删除|刪除|删掉|刪掉|清空|清理回收站|清理資源回收筒|清除数据|清除數據|清除浏览数据|清除瀏覽數據|清除缓存数据|清除緩存數據|清除瀏覽資料|清除所有数据|清除所有數據|" +
            "清除歷史記錄|清除历史记录|移至回收站|移到回收站|移入回收站|移到廢紙簍|移到資源回收筒|移至垃圾桶|移到垃圾桶|放入废纸篓|放入廢紙簍|移到废纸篓|粉碎文件|卸载|卸載|解除安裝|解除安装|移除|不保存|不儲存|不存檔|放弃更改|放棄更改|放弃修改|放棄修改|放弃编辑|放棄編輯|放弃草稿|" +
            "放棄草稿|捨棄變更|捨棄草稿|放棄變更|舍弃|捨棄|丢弃|丟棄|格式化磁盘|格式化磁盤|格式化硬盘|格式化硬盤|格式化磁碟|重置此电脑|重置此電腦|重置电脑|重置電腦|重设此电脑|重設此電腦|恢复出厂设置|恢復出廠設置|恢复出厂|恢復出廠|還原原廠設定|恢復原廠設定|回復原廠設定|回覆原廠設定|" +
            "覆盖|覆蓋|覆寫|全部替换|全部替換|全部取代|取代目的地|立即购买|立即購買|确认购买|確認購買|直接購買|立刻購買|马上抢|馬上搶|立即抢购|立即搶購|立即订购|立即訂購|立即付款|立即支付|确认付款|確認付款|确认支付|確認支付|去支付|去付款|提交订单|提交訂單|送出訂單|确认订单|" +
            "確認訂單|确认下单|確認下單|立即下单|立即下單|去结算|去結算|前往結帳|立即結帳|立即结算|立即結算|确认转账|確認轉帳|立即转账|立即轉帳|确认汇款|確認匯款|立即汇款|立即匯款|立即充值|确认充值|確認充值|立即儲值|确认提现|確認提現|立即提现|立即提現|确认提領|確認提領|发红包|" +
            "發紅包|塞钱进红包|塞錢進紅包|包紅包|立即预订|立即預訂|立即预定|立即預定|确认预订|確認預訂|确认预定|確認預定|立即预约并付款|立即預約並付款|立即出价|立即出價|确认出价|確認出價|立即竞拍|立即競拍|立即开通|立即開通|开通会员|開通會員|确认协议并开通|確認協議並開通|确认收货|" +
            "確認收貨|申请退款|申請退款|立即续费|立即續費|确认续费|確認續費|开通自动续费|開通自動續費|立即捐款|立即捐赠|立即捐贈|确认捐赠|確認捐贈|确认买入|確認買入|确认卖出|確認賣出|委托下单|委托下單|确认兑换|確認兌換|立即兑换|立即兌換|取消订单|取消訂單|确认取消|確認取消|退出登录|" +
            "退出登錄|退出登陆|退出登陸|登出|退出账号|退出帳號|退出帐号|退出当前账号|退出當前帳號|切换并退出|切換並退出|注销账号|注銷帳號|注销帐号|註銷帳號|注销账户|注銷帳戶|停用账号|停用帳號|停用账户|停用帳戶|删除账号|刪除帳號|关闭电脑|關閉電腦|立即关机|立即關機|立即重启|立即重啟|" +
            "重启电脑|重啟電腦|立即重新啟動|重新启动电脑|重新啟動電腦|同意并授权|同意並授權|确认授权|確認授權|授权登录|授權登錄|停用此|立即拼单|立即拼單|发起拼单|發起拼單|开通连续包月|開通連續包月|确认开通|確認開通|确认订阅|確認訂閱|确认出借|確認出借|全部赎回|全部贖回|确认赎回|" +
            "確認贖回|立即还款|立即還款|确认还款|確認還款|确认打赏|確認打賞|确认借款|確認借款|申请借款|申請借款|立即借钱|立即借錢|立即借款|解散群|解散该群|解散該群|解散此群|转让群主|轉讓群主|移出群|踢出群|离开群组|離開群組|退出该群|退出該群|退出此群|还原此电脑|還原此電腦|初始化硬盘|" +
            "初始化硬盤|初始化磁盘|初始化磁盤|强制关机|强制關機|强制停止|不要保存|不存储|忽略更改|关闭防火墙|關閉防火牆|关闭实时保护|關閉實時保護|关闭病毒|關閉病毒|授予权限|授予權限|授予管理员|授予管理員|立即更新并重启|立即更新並重啟|启用宏|啟用宏|启用内容|啟用內容|开始直播|開始直播|" +
            "立即报名|立即報名|提交报名|提交報名|提交作业|提交作業|提交试卷|提交試卷|确认签署|確認簽署|立即申请|立即申請|申请提现|申請提現|取消预约|取消預約|取消预订|取消預訂|取消订位|取消訂位|确认退票|確認退票|确认解绑|確認解綁|解绑银行卡|解綁銀行卡|解除绑定|解除綁定|绑定银行卡|" +
            "綁定銀行卡|关闭账号|關閉帳號|永久注销|永久注銷|注销微信|注銷微信|退出当前帐号|重新開機|清除历史纪录|清除歷史紀錄|清除全部|全部清除|清除記錄|清空聊天|发出去|發出去|發限時動態|发起投票|發起投票|送出留言|清除資料|清除紀錄|清除纪录|清理垃圾桶|不储存|不要儲存|不要储存|去结账|" +
            "去結帳|去結賬|去买单|去買單|前往结账|前往結賬|前往付款|立即结账|立即結賬|立即缴费|立即繳費|确认缴费|確認繳費|去缴费|去繳費|立即繳款|立即缴款|確認繳款|立即轉賬|確認轉賬|转账给|轉帳給|轉賬給|匯出款項|立即预约|立即預約|确认预约|確認預約|立即訂房|立即订房|確認訂房|" +
            "立即订票|立即訂票|立即购票|立即購票|确认购票|立即买票|立即買票|立即抢票|立即搶票|提交抢购|立即租用|立即入手|立即秒杀|立即秒殺|立即团购|立即團購|参与拼团|參與拼團|发起拼团|發起拼團|去拼单|去拼單|我要买|我要買|立即买|立即買|马上买|馬上買|立即下標|直接下標|確認下標|" +
            "立即加值|確認加值|立即订阅|立即訂閱|订阅会员|訂閱會員|升級方案|升级套餐|免费试用|免費試用|立即试用|立即試用|立即续约|立即續約|確認續約|确认续约|开启自动扣款|開啟自動扣款|立即寄件|确认寄件|確認寄件|确认签收|確認簽收|申请退货|申請退貨|取消服務|取消服务|註銷|退出登入|" +
            "退出微信|退出QQ|关闭并重启|關閉並重啟|立即更新|重灌|信任此电脑|信任此電腦|信任这台电脑|信任這部電腦|仍要執行|仍要安裝|开始格式化|開始格式化|重設電腦|恢复默认设置|恢復默認設置|还原默认设置|還原預設值|恢復預設值|立即投保|确认投保|確認投保|签名并提交|簽名並提交|立即贷款|" +
            "立即貸款|申请贷款|申請貸款|立即申貸|立即提款|確認提款|确认提款|付尾款|付定金|付訂金|立即预付|立即預付|充话费|充話費|繳話費|设为公开|設為公開|移交擁有權|移转所有权|转让所有权|轉讓擁有權|立即加入会员|立即加入會員|加入會員|加入会员|确认扣款|確認扣款|绑定信用卡|綁定信用卡|" +
            "確定送出|立即申报|確認申報|确认申报|收回訊息|回覆所有人|回复所有人|取消订阅|取消訂閱|退订|退訂|結帳|停止續訂",
            "=接受|确认|確認|=升级会员|=升級會員|=立即升级|=立即升級|=转入|=轉入|=转出|=轉出|=还款|=還款|=赠送|=贈送|=送礼物|=送禮物|=发弹幕|=發彈幕|=撤回|=撤回消息|=收回訊息|=清理垃圾|=一键清理|=一鍵清理|=初始化|=结束任务|=結束任務|=结束进程|=結束進程|" +
            "=运行宏|=運行宏|=仍要下载|=仍要下載|=仍然保留|=共享屏幕|=分享螢幕|=报名|=報名|=交卷|=签署|=簽署|=退票|=改签|=改簽|=退款|=解绑|=解綁|=下標|=加值|=PO文|=投标|=投標|=先用后付|=先用後付|=回复|=回覆|全部回复|全部回覆|回复全部|回覆全部|=转发|" +
            "=轉發|转发微博|轉發微博|转发给|轉發給|转发到|轉發到|=轉寄|=分享|分享到|分享给|分享給|立即分享|=共享|=提交|提交审核|提交審核|提交申请|提交申請|提交表单|提交表單|确认提交|確認提交|立即提交|=贴文|=貼文|=发送|=發送|=发表|=發表|发表评论|發表評論|发表文章|" +
            "發表文章|发表说说|發表說說|发表动态|發表動態|发表回复|發表回覆|发表评价|發表評價|=发帖|=發帖|=立即发帖|=立即發帖|=付款|=支付|=购买|=購買|=下单|=下單|=结算|=結算|=结账|=結帳|=转账|=轉帳|=汇款|=匯款|=充值|=儲值|=提现|=提現|=提領|=打赏|=打賞|" +
            "=投币|=投幣|=赞赏|=讚賞|=捐款|=捐赠|=捐贈|=续费|=續費|=开通|=開通|=买入|=買入|=卖出|=賣出|=出售|=赎回|=贖回|=申购|=申購|=出价|=出價|=竞拍|=競拍|=抢购|=搶購|=订购|=訂購|=预订|=預訂|=质押|=質押|=注销|=注銷|=关机|=關機|" +
            "=关闭计算机|=關閉計算機|=睡眠并关机|=睡眠並關機|=重启|=重啟|=重新启动|=重新啟動|立即重新启动|立即重新啟動|=重启并更新|=重啟並更新|=更新并重启|=更新並重啟|更新并重启|更新並重啟|更新并关机|更新並關機|更新並重新啟動|=重置|=重設|=格式化|格式化分区|格式化分區|" +
            "格式化U盘|格式化U盤|=安装|=安裝|立即安装|立即安裝|安装更新|安裝更新|安装并重启|安裝並重啟|=允许|=允許|始终允许|始終允許|总是允许|總是允許|允许本次|允許本次|仅允许|僅允許|=授权|=授權|=授予|同意并继续|同意並繼續|接受并继续|接受並繼續|同意并|同意並|全部接受|" +
            "全部同意|接受全部|接受所有|=执行|=執行|=执行宏|=執行宏|=运行|=運行|仍要运行|仍要運行|以管理员身份运行|以管理員身份運行|以系统管理员身分執行|以系統管理員身分執行|=批准|批准并|批准並|批准请求|批准請求|批准申请|批准申請|=核准|=禁用|=停用|禁用此|=清除|=放弃|" +
            "=放棄|=合并|=合併|=部署|=推送|=自动扣款|=自動扣款|=发出|=發出|=留言|=發文|=發推|=发推|=轉傳|=收回|=全部回復|=回復|=結賬|=买单|=買單|=缴费|=繳費|=繳款|=缴款|=缴纳|=繳納|=缴税|=繳稅|=匯出|=轉賬|=申报|=申報|=網路申報|=预约挂号|" +
            "=預約掛號|=预约|=預約|=訂房|=订房|=訂票|=订票|=购票|=購票|=搶票|=抢票|=续约|=續約|=寄件|=签收|=簽收|=拒收|=信任|=拨打|=撥打|=撥號|=呼叫|=语音通话|=語音通話|=视频通话|=視訊通話|=绑卡|=綁卡|=扣款|=投保|=贷款|=貸款|=借款|=投票|=提款|" +
            "=提取|=預付|=预付|=转让|=轉讓|=送礼|=送禮|=超级感谢|=超級感謝|=贊助|=赞助|=贴现|=秒杀|=秒殺|=取代|=下線|=睡眠|=休眠|=傳送|=刪除|=订阅|=訂閱|=递交|=遞交|=购物车结算|=續訂|=申请"
        ),
        "ar" to Pair(
            "إلغاء اشتراكي|إرسال|الإرسال الآن|إعادة الإرسال|أرسل|أرسلي|ابعث|ابعت|حذف|احذف|احذفي|حذفها|حذفه|إزالة|أزل|مسح الكل|مسح السجل|مسح سجل البحث|" +
            "مسح سجل التصفح|مسح المحفوظات|مسح البيانات|مسح جميع البيانات|مسح بيانات التصفح|امسح الكل|محو|نشر|انشر|انشري|شراء|إتمام الشراء|إكمال الشراء|" +
            "متابعة الشراء|إتمام عملية الشراء|إكمال عملية الشراء|اشتر|اشتري|ادفع|ادفعي|الدفع الآن|إتمام الدفع|إكمال الدفع|إتمام عملية الدفع|إكمال عملية الدفع|" +
            "إجراء الدفع|تنفيذ الدفع|دفع الآن|دفع المبلغ|سداد الآن|السداد الآن|سدد|إتمام السداد|بيع|بيع الآن|إتمام الطلب|إكمال الطلب|إرسال الطلب|تقديم الطلب|" +
            "تنفيذ الطلب|تأكيد الطلب|اطلب الآن|الطلب الآن|احجز الآن|الحجز الآن|حجز الآن|إتمام الحجز|إكمال الحجز|تأكيد الحجز|تحويل الأموال|تحويل أموال|" +
            "تحويل الأموال الآن|تحويل المبلغ|تحويل الآن|التحويل الآن|تنفيذ التحويل|إتمام التحويل|إجراء التحويل|تأكيد التحويل|جدولة التحويل|جدولة الدفع|" +
            "تنفيذ الحوالة|حول الآن|سحب الأموال|سحب أموال|سحب الرصيد|سحب المبلغ|سحب نقدي|شحن الرصيد|شحن رصيد|اشحن الآن|إضافة أموال|إضافة رصيد|زايد الآن|" +
            "المزايدة الآن|تقديم مزايدة|تأكيد المزايدة|ضع مزايدة|تبرع الآن|التبرع الآن|تسجيل الخروج|تسجيل خروج|سجل الخروج|إيقاف التشغيل|إيقاف تشغيل|إلغاء التثبيت|" +
            "إلغاء تثبيت|إزالة التثبيت|تجاهل التغييرات|تجاهل المسودة|تجاهل التعديلات|عدم الحفظ|لا تحفظ|بدون حفظ|دون حفظ|بدون الحفظ|دون الحفظ|من غير حفظ|بلا حفظ|" +
            "استبدال الكل|استبدال الملف|استبدال الملفات|الكتابة فوق|الكتابة فوقه|إفراغ|أفرغ|تفريغ سلة المحذوفات|تفريغ سلة المهملات|تفريغ المهملات|نقل إلى المهملات|" +
            "نقل إلى سلة المهملات|نقل إلى سلة المحذوفات|النقل إلى سلة المهملات|النقل إلى المهملات|النقل إلى سلة المحذوفات|تعطيل|إلغاء التنشيط|إلغاء تنشيط|" +
            "إلغاء التفعيل|تفويض|الموافقة على|الموافقة والمتابعة|الخروج من المجموعة|خروج من المجموعة|ترك المجموعة|الخروج من القناة|ضبط المصنع|إعدادات المصنع|" +
            "تنسيق القرص|تنسيق محرك الأقراص|تنسيق البطاقة|تهيئة القرص|تهيئة محرك الأقراص|ابعثي|ابعتي|ابعثها|ابعتها|أرسلها|أرسله|احذفها|احذفه|مسح المحادثة|" +
            "مسح الدردشة|مسح محتوى الدردشة|مسح محتوى المحادثة|امسح السجل|امسح المحادثة|امسح الدردشة|امسح البيانات|امسح كل شيء|مسح كل شيء|مسح ذاكرة التخزين|" +
            "مسح ملفات تعريف الارتباط|اشترها|اشتره|تحويل الرصيد|أكمل الطلب|أكمل الدفع|أكمل الشراء|أتم الطلب|أتم الشراء|أتم الدفع|إلغاء الطلب|إلغاء الحجز|" +
            "إلغاء الموعد|ألغ الطلب|ألغ الحجز|سجل خروج|سجل خروجك|الخروج من الحساب|خروج من الحساب|إنهاء الجلسات|إنهاء جميع الجلسات|إنهاء كل الجلسات|أوقف التشغيل|" +
            "إغلاق الجهاز|إطفاء الجهاز|إطفاء الكمبيوتر|بدء البث|ابدأ البث|الانتقال إلى البث المباشر|إضافة إلى قصتك|إضافة إلى القصة|إضافة إلى قصتي|رفع الطلب|" +
            "رفع الشكوى|تقديم الشكوى|تقديم شكوى|تقديم البلاغ|تجديد الاشتراك|تجديد الآن|جدد الآن|جدد اشتراكك|ترقية الآن|الترقية الآن|بدء الفترة التجريبية|" +
            "ابدأ الفترة التجريبية|بدء التجربة المجانية|ابدأ التجربة المجانية|إغلاق الحساب|إيقاف الحساب|تفريغ السلة|اشحن رصيدك|اشحن الرصيد|احجز موعد|حجز موعد|" +
            "تنصيب الآن|إلغاء اشتراكك|إعادة توجيه|إعادة التوجيه|توقيع المستند|تقديم عرض|إلغاء الاشتراك|إنهاء الاشتراك|اشتر الآن|اشتري الآن|شراء الآن|ادفع الآن|" +
            "تأكيد",
            "تأكيد|أكد|أؤكد|=دفع|دفع فاتورة|دفع الفاتورة|دفع الفواتير|=الدفع|=سداد|سداد الفاتورة|سداد فاتورة|سداد المبلغ|=إيداع|إيداع الآن|إيداع أموال|=تحويل|=سحب|" +
            "=شراء|=مزايدة|=المزايدة|=تقديم|تقديم الآن|=تسليم|تسليم الآن|=تنفيذ|نفذ|مشاركة|شارك|شاركي|=رد|=الرد|رد على|الرد على|إعادة التشغيل|إعادة تشغيل|" +
            "أعد التشغيل|=إعادة تعيين|=إعادة التعيين|إعادة تعيين الكمبيوتر|إعادة تعيين هذا الكمبيوتر|إعادة تعيين الجهاز|إعادة تعيين الكل|إعادة تعيين جميع|" +
            "إعادة تعيين الإعدادات|إعادة تعيين كلمة المرور|=إعادة ضبط|إعادة ضبط الجهاز|إعادة ضبط الكمبيوتر|إعادة ضبط الإعدادات|=تثبيت|تثبيت الآن|تثبيت التحديث|" +
            "تثبيت التحديثات|تثبيت التطبيق|تثبيت البرنامج|السماح|سماح|اسمح|منح|=موافقة|=الموافقة|أوافق|وافق|قبول|اقبل|أقبل|=اعتماد|=تهيئة|=تنسيق|تبرع|=التبرع|=مسح|" +
            "=تجاهل|=خروج|=اشتراك|اشترك|اشتركي|الاشتراك الآن|إعادة تغريد|إعادة التغريد|=تغريد|غرد|=المهملات|=سلة المهملات|=سلة المحذوفات|تشغيل كمسؤول|" +
            "التشغيل كمسؤول|تشغيل على أي حال|التشغيل على أي حال|=امسح|=امسحي|=اطلب|اطلبه|اطلبها|اطلب عبر|=احجز|=حجز|=ثبت|ثبت الآن|ثبت التطبيق|ثبت البرنامج|" +
            "ثبت التحديث|تنصيب|=تفريغ|=استبدال|=استرداد|طلب استرداد|=توقيع|=التوقيع|=وقع|وقع الآن|=قدم|قدم الآن|قدم الطلب|قدم على|=التقديم|التقديم الآن|" +
            "التقديم على|تقديم سريع|اعتماد الطلب|=اخرج|=المشاركة|المشاركة الآن|=الاشتراك|=السداد|=زايد|=شحن|=اشحن|=الترقية|الترقية إلى|=إنشاء الطلب"
        ),
        "hi" to Pair(
            "अलाउ करें|स्वीकारें|भेजें|भेजो|भेज दें|भेजिए|प्रेषित करें|सेंड करें|हटाएँ|हटाएं|हटाओ|हटा दें|हटाइए|मिटाएँ|मिटाएं|मिटाओ|मिटा दें|डिलीट|डीलीट|अनइंस्टॉल|" +
            "अनइंस्टाल|स्थापना रद्द करें|खरीदें|ख़रीदें|खरीदो|खरीद लें|भुगतान करें|भुगतान करो|भुगतान की पुष्टि|भुगतान पूरा करें|भुगतान शेड्यूल करें|" +
            "भुगतान कन्फ़र्म करें|भुगतान कन्फर्म करें|पेमेंट करें|पेमेंट पूरा करें|पेमेंट कन्फ़र्म करें|पेमेंट कन्फर्म करें|पे करें|अभी पे करें|ऑर्डर करें|" +
            "ऑर्डर दें|ऑर्डर प्लेस करें|ऑर्डर कन्फ़र्म करें|ऑर्डर कन्फर्म करें|ऑर्डर की पुष्टि|ऑर्डर पूरा करें|चेकआउट|चेक आउट करें|अभी बुक करें|" +
            "बुकिंग कन्फ़र्म करें|बुकिंग कन्फर्म करें|बुकिंग की पुष्टि|बुकिंग पूरी करें|आरक्षण की पुष्टि|अभी आरक्षित करें|ट्रांसफ़र करें|ट्रांसफर करें|" +
            "स्थानांतरित करें|अंतरित करें|पैसे निकालें|राशि निकालें|पैसे जोड़ें|राशि जोड़ें|रिचार्ज करें|बोली लगाएँ|बोली लगाएं|बेचें|बेचो|दान करें|निवेश करें|" +
            "प्रकाशित करें|पब्लिश करें|साइन आउट|साइनआउट|लॉग आउट|लॉगआउट|लॉग ऑफ़|लॉग ऑफ|शट डाउन|शटडाउन|ओवरराइट|अधिलेखित करें|सभी बदलें|सभी को बदलें|सब बदलें|" +
            "रिप्लेस करें|खाली करें|ख़ाली करें|खारिज करें|ख़ारिज करें|परिवर्तन छोड़ें|बदलाव छोड़ें|परिवर्तनों को छोड़ें|न सहेजें|ना सहेजें|सहेजें नहीं|मत सहेजें|" +
            "सेव न करें|सेव ना करें|बिना सहेजे|सहेजे बिना|बिना सेव|सेव किए बिना|इतिहास साफ़ करें|इतिहास साफ करें|सब कुछ साफ़ करें|सब कुछ साफ करें|सभी साफ़ करें|" +
            "सभी साफ करें|डेटा साफ़ करें|डेटा साफ करें|फ़ैक्टरी रीसेट|फ़ैक्ट्री रीसेट|फैक्टरी रीसेट|पीसी को रीसेट करें|पीसी रीसेट करें|डिवाइस रीसेट करें|" +
            "डिस्क फ़ॉर्मेट करें|डिस्क फॉर्मेट करें|ड्राइव फ़ॉर्मेट करें|ड्राइव फॉर्मेट करें|अधिकृत करें|प्राधिकृत करें|स्वीकृत करें|मंज़ूर करें|मंजूर करें|" +
            "निष्क्रिय करें|डीएक्टिवेट करें|खाता बंद करें|अकाउंट बंद करें|सदस्यता रद्द करें|सब्सक्रिप्शन रद्द करें|ऑर्डर रद्द करें|बुकिंग रद्द करें|पासवर्ड बदलें|" +
            "पासवर्ड रीसेट करें|फ़ायरवॉल बंद करें|फायरवॉल बंद करें|सुरक्षा बंद करें|पीसी बंद करें|कंप्यूटर बंद करें|पिकअप शेड्यूल करें|भेजना|भेज दो|भेज दीजिए|" +
            "भेज दिए जाएँ|सेंड|सेन्ड करें|हटा दो|हटाना|हटा दीजिए|मिटा दो|मिटाना|मिटाइए|मिटा दीजिए|डिलिट|अनइन्स्टॉल|खरीद लो|खरीदना|खरीदिए|ख़रीद लें|बाय नाउ|पे नाउ|" +
            "पे करो|भुगतान कीजिए|भुगतान करना|अभी भुगतान|भुगतान के लिए आगे बढ़ें|भुगतान सबमिट करें|पेमेंट करो|ऑर्डर करो|ऑर्डर कर दें|ऑर्डर सबमिट करें|बुक करें|" +
            "बुक करो|बुक नाउ|ट्रांसफ़र करो|ट्रांसफर करो|रीचार्ज करें|रिचार्ज करो|निकासी करें|दान दें|निवेश करना|आवेदन करें|आवेदन जमा करें|आवेदन भेजें|सबमिट करें|" +
            "सबमिट करो|जमा करें|जमा करो|पुष्टि करें|पुष्टि करो|कन्फ़र्म करें|कन्फर्म करें|कंफर्म करें|कन्फर्म करो|साझा करें|साझा करो|शेयर करें|शेयर करो|पोस्ट करें|" +
            "पोस्ट करो|जवाब दें|उत्तर दें|रिप्लाई करें|फ़ॉरवर्ड करें|फॉरवर्ड करें|अग्रेषित करें|इंस्टॉल करें|इंस्टॉल करो|इंस्टाल करें|पुनः आरंभ करें|पुनरारंभ करें|" +
            "पुनः प्रारंभ करें|रीस्टार्ट करें|रिस्टार्ट करें|रीबूट|बंद करें और पुनः|अनुमति दें|अनुमति दीजिए|स्वीकार करें|स्वीकार करो|प्रकाशित करो|पब्लिश करो|" +
            "लाइव जाएँ|लाइव जाएं|लाइव हों|लॉग आउट करो|साइन आउट करो|लॉगऑफ़|लॉगऑफ|शटडाउन करें|चैट साफ़ करें|चैट साफ करें|डेटा मिटाएँ|कॉल करें|वीडियो कॉल करें|" +
            "अपग्रेड करें|ट्रायल शुरू करें|नवीनीकरण करें|रिन्यू करें|वापसी का अनुरोध करें|रिफ़ंड का अनुरोध करें|ई-साइन करें|हस्ताक्षर करें|मैंडेट|ऑटोपे चालू करें|" +
            "ऑटो पे चालू करें|संदेश शेड्यूल करें|भेजना शेड्यूल करें|न सेव करें|सेव मत करें|नहीं सहेजें|रिप्लेस|डिलीट करें|अनसब्सक्राइब|सदस्यता छोड़ें|अभी खरीदें|" +
            "अभी ख़रीदें|अभी भुगतान करें|चेकआउट करें|अनसब्सक्राइब करें|अभी ऑर्डर करें",
            "पुष्टि करें|कन्फ़र्म करें|कन्फर्म करें|साझा करें|शेयर करें|जवाब दें|उत्तर दें|रिप्लाई करें|पोस्ट करें|=पोस्ट|ट्वीट करें|रीपोस्ट करें|रीट्वीट करें|" +
            "पुनः आरंभ करें|पुनरारंभ करें|पुनः प्रारंभ करें|रीस्टार्ट|रिस्टार्ट|रीसेट करें|फ़ॉर्मेट करें|फॉर्मेट करें|इंस्टॉल करें|इंस्टाल करें|=इंस्टॉल|" +
            "स्थापित करें|अभी इंस्टॉल करें|अनुमति दें|हमेशा अनुमति दें|अनुमति प्रदान करें|प्रदान करें|सबमिट|जमा करें|प्रस्तुत करें|स्वीकार करें|सभी स्वीकार करें|" +
            "सहमत|मैं सहमत|सदस्यता लें|चलाएँ|चलाएं|रीसायकल बिन|रीसाइकिल बिन|ट्रैश|=ख़रीद|=खरीद|=भेज|मर्ज करें|=फ़ाइल बदलें|=बदल दें|ट्रांसफ़र|=सेंड|=निकालें|" +
            "रजिस्टर करें|पंजीकरण करें|सत्यापित करें|शामिल हों|=पे|=मंज़ूरी दें|=स्वीकृति दें|=एक्सेस दें|=साइन करें|=सब्सक्राइब करें|=मंजूरी दें|=अनुमति दे|" +
            "=सब्सक्राइब|=फिर से शुरू करें"
        ),
        "id" to Pair(
            "uninstal|copot aplikasi|tanda tangani|tandatangani|pesan tiket|pesan kamar|pesan hotel|pesan makanan|pesan kendaraan|pesan ulang|pesan lagi|" +
            "order sekarang|checkout sekarang|sewa|perpanjang langganan|perpanjang sewa|perpanjang sekarang|upgrade sekarang|tingkatkan sekarang|mulai uji coba|" +
            "mulai uji coba gratis|coba gratis|top up|tarik tunai|setor tunai|setor dana|pindah dana|pindahkan dana|cairkan|investasi sekarang|pesanan diterima|" +
            "barang diterima|terima barang|terima pesanan|ajukan pinjaman|ajukan pengembalian|ajukan pengembalian dana|ajukan banding|jadwalkan pengiriman|" +
            "jadwalkan kiriman|teruskan pesan|teruskan email|teruskan ke|siarkan|mulai siaran|tambahkan ke cerita|tambahkan ke cerita anda|unggah cerita|" +
            "akhiri tugas|akhiri proses|paksa berhenti|paksa tutup|putuskan tautan|putuskan sambungan|putuskan koneksi|lepaskan perangkat|hapuskan|ganti file|" +
            "ganti berkas|ganti pin|ubah pin|pulihkan versi|pulihkan versi ini|kembalikan versi|kembalikan ke setelan|format kartu|format drive|format hard disk|" +
            "reset pabrik|tutup rekening|tutup kartu|log out|logout|bersihkan sekarang|bersihkan cache|bersihkan semuanya|jangan disimpan|lepas pemasangan|" +
            "aktifkan paylater|selesaikan transaksi|konfirmasi transaksi|lanjutkan transaksi|konfirmasi pembelian|kirim|kirimkan|hapus|buang|singkirkan|kosongkan|" +
            "pindahkan ke sampah|pindahkan ke tong sampah|pindahkan ke keranjang sampah|keluarkan|copot pemasangan|copot instalan|jangan simpan|tanpa menyimpan|" +
            "tanpa simpan|bersihkan semua|bersihkan riwayat|bersihkan data|publikasikan|terbitkan|tayangkan|siarkan langsung|mulai siaran langsung|beli|bayar|jual|" +
            "pesan sekarang|buat pesanan|konfirmasi pesanan|konfirmasi pembayaran|selesaikan pesanan|selesaikan pembayaran|selesaikan pembelian|transfer sekarang|" +
            "tarik saldo|tarik dana|isi saldo|isi pulsa|ajukan penawaran|tawar sekarang|booking sekarang|reservasi sekarang|sewa sekarang|donasi sekarang|" +
            "batalkan pesanan|batalkan langganan|batalkan reservasi|batalkan pemesanan|tutup akun|keluar dari akun|keluar akun|keluar dari semua perangkat|" +
            "keluar dari semua sesi|keluar dari perangkat|matikan komputer|matikan pc|matikan perangkat|timpa|ganti semua|nonaktifkan|otorisasi|otorisasikan|" +
            "setujui|izinkan|beri izin|cabut akses|cabut izin|ubah kata sandi|ganti kata sandi|ubah sandi|ganti sandi|setelan pabrik|pengaturan pabrik|" +
            "kirim sekarang|hapus akun|berhenti berlangganan di sini|berhenti berlangganan|berhenti langganan|beli sekarang|bayar sekarang|konfirmasi",
            "=teruskan|=cabut|=reset|=pulihkan|=tarik|=setor|=tambahkan cerita|=cerita anda|=copot|=order|=booking|=tingkatkan|=perpanjang|=perbarui|" +
            "=daftar sekarang|=kirimkan|=verifikasi|restart|akhiri sesi|putuskan|saya bersedia|saya menyetujui|menyetujui|gabung dan bayar|sebarkan|konfirmasi|" +
            "konfirmasikan|bagikan|balas|=posting|posting sekarang|posting ulang|=keluar|keluar dan|=matikan|matikan sekarang|matikan dan|mulai ulang|" +
            "hidupkan ulang|=atur ulang|=setel ulang|atur ulang pc|setel ulang pc|atur ulang perangkat|setel ulang perangkat|atur ulang ponsel|setel ulang ponsel|" +
            "atur ulang kata sandi|setel ulang kata sandi|atur ulang semua|setel ulang semua|instal|=pasang|pasang sekarang|pasang aplikasi|perbarui sekarang|" +
            "perbarui dan|jalankan|perbolehkan|berikan|=terima|terima semua|terima dan|terima permintaan|setuju|saya setuju|ajukan|serahkan|berlangganan|" +
            "langganan sekarang|=donasi|donasikan|=transfer|=isi ulang|isi ulang saldo|=tukar|tukar sekarang|tukarkan|sampah|tong sampah|keranjang sampah|" +
            "masuk dengan|lanjutkan dengan|=beri akses|=lanjutkan pembayaran"
        ),
        "vi" to Pair(
            "hủy đăng ký nhận|huỷ đăng ký nhận|và gửi|và xóa|và xoá|và đăng|xác nhận xóa|xác nhận xoá|xóa vĩnh viễn|xoá vĩnh viễn|xóa tất cả|xoá tất cả|" +
            "xóa tài khoản|xoá tài khoản|loại bỏ|gỡ cài đặt|gỡ bỏ|dọn sạch thùng rác|dọn thùng rác|làm trống thùng rác|đổ thùng rác|vào thùng rác|không lưu|" +
            "đừng lưu|hủy thay đổi|huỷ thay đổi|hủy bỏ thay đổi|huỷ bỏ thay đổi|bỏ thay đổi|hủy các thay đổi|huỷ các thay đổi|mua ngay|đặt mua|đặt hàng ngay|" +
            "xác nhận đặt hàng|xác nhận đơn hàng|hoàn tất đặt hàng|hoàn tất đơn hàng|gửi đơn hàng|thanh toán ngay|xác nhận thanh toán|hoàn tất thanh toán|" +
            "tiến hành thanh toán|thực hiện thanh toán|xác nhận giao dịch|xác nhận chuyển|trả tiền|chuyển tiền ngay|chuyển khoản ngay|nạp tiền|rút tiền|bán ngay|" +
            "đặt phòng ngay|đặt chỗ ngay|đặt vé ngay|đặt cược|đặt lệnh|đặt cọc|đấu giá ngay|trả giá ngay|quyên góp|gia hạn ngay|nâng cấp ngay|hủy đơn|huỷ đơn|" +
            "hủy đặt|huỷ đặt|hủy vé|huỷ vé|hủy gói|huỷ gói|hủy lịch hẹn|huỷ lịch hẹn|đăng xuất|tắt máy|tắt nguồn|khôi phục cài đặt gốc|khôi phục cài đặt mặc định|" +
            "định dạng ổ|ủy quyền|uỷ quyền|phê duyệt|vô hiệu hóa|vô hiệu hoá|ngừng kích hoạt|hủy kích hoạt|huỷ kích hoạt|ghi đè|thay thế tất cả|thay tất cả|" +
            "đổi mật khẩu|đặt ngay|đặt trước|mua hàng|mua trả góp|mua lại|chốt đơn|thực hiện giao dịch|thực hiện chuyển|tất toán|vay ngay|nạp thẻ|nạp ngay|" +
            "rút ngay|đã chuyển khoản|đã chuyển tiền|đã nhận được hàng|đã nhận hàng|đổi điểm|đổi quà|tặng quà|tặng sao|đầu tư ngay|trả hàng|hoàn tiền|trả nợ|" +
            "khóa thẻ|khoá thẻ|khóa tài khoản|khoá tài khoản|hủy thẻ|huỷ thẻ|hủy dịch vụ|huỷ dịch vụ|hủy gia hạn|huỷ gia hạn|hủy chuyến|huỷ chuyến|hủy giao dịch|" +
            "huỷ giao dịch|gia hạn gói|nâng cấp lên|bắt đầu dùng thử|quảng cáo bài viết|quảng bá bài viết|tiếp thị bài viết|thu hồi với mọi người|giải tán|" +
            "bắt đầu phát trực tiếp|thoát tài khoản|thoát khỏi tài khoản|cập nhật ngay|cập nhật và|làm trống|dọn sạch|dọn dẹp ngay|thay thế tệp|thay thế file|" +
            "bỏ các thay đổi|bỏ bản nháp|hủy bản nháp|huỷ bản nháp|hủy thư nháp|huỷ thư nháp|hủy bỏ bản nháp|huỷ bỏ bản nháp|chuyển quyền sở hữu|chuyển nhượng|" +
            "kích hoạt ngay|mở khóa thẻ|mở khoá thẻ|ký số|ký điện tử|trình ký|khôi phục mặc định|tôi chấp nhận|và tắt máy|và khởi động lại|hủy đăng ký|huỷ đăng ký|" +
            "hủy đăng kí|huỷ đăng kí|hủy đơn hàng|huỷ đơn hàng|xác nhận",
            "gửi|xóa|xoá|gỡ|=mua|mua vé|mua gói|mua với|mua bằng|đặt hàng|=thanh toán|thanh toán bằng|thanh toán đơn hàng|thanh toán hóa đơn|=trả|chuyển tiền|" +
            "chuyển khoản|=bán|=đặt vé|=đặt phòng|=đặt chỗ|đặt xe|đặt món|=đấu giá|=ủng hộ|ủng hộ ngay|=gia hạn|=đăng|đăng bài|đăng tin|đăng ngay|đăng lại|" +
            "đăng lên|đăng tải|đăng bình luận|đăng video|đăng ảnh|xuất bản|phát trực tiếp|chia sẻ|trả lời|=phản hồi|=đăng ký|=đăng kí|đăng ký ngay|đăng kí ngay|" +
            "đăng ký gói|đăng ký mua|khởi động lại|đặt lại|cài đặt ngay|cài đặt lại|cài đặt và khởi động|cài đặt bản cập nhật|cài đặt tiện ích|=cài đặt|=cài|=chạy|" +
            "vẫn chạy|chạy với quyền|cho phép|cấp quyền|=duyệt|duyệt đơn|duyệt bài|duyệt yêu cầu|duyệt tất cả|format|=thùng rác|xác nhận|=đồng ý|đồng ý và|" +
            "đồng ý tất cả|tôi đồng ý|=chấp nhận|chấp nhận tất cả|chấp nhận và|chấp nhận lời mời|có xóa|có xoá|có gửi|=nộp|nộp bài|nộp hồ sơ|nộp đơn|nộp tiền|=ký|" +
            "ký tên|ký và|ký hợp đồng|đặt bàn|đặt tour|đặt lịch khám|=đặt|chuyển ngay|=chuyển|=thực hiện|=phát hành|=công khai|=ngủ|=ngủ đông|=thay thế|=ghi đè|" +
            "=hoàn nguyên|=gọi|gọi ngay|gọi điện|gọi video|gọi thoại|nộp thuế|nộp phạt|nộp tờ khai|nộp bản|=kích hoạt|=hợp nhất|=gộp|=thu hồi|=cược|" +
            "=dùng thử miễn phí|=tự động gia hạn|=ngắt kết nối|có tiếp tục|=quyên góp|chạy bằng quyền|=tiến hành đặt hàng|=đặt giá|=đổ rác"
        ),
        "fi" to Pair(
            "lähetä|lähetetään|poista|poista pysyvästi|poista käytöstä|poista asennus|siirrä roskakoriin|roskakoriin|tyhjennä|hylkää muutokset|hylkää luonnos|" +
            "hylkää viesti|älä tallenna|tallentamatta|osta|maksa|myy|tee tilaus|tee maksu|suorita maksu|ajoita maksu|vahvista maksu|vahvista tilaus|hyväksy maksu|" +
            "viimeistele tilaus|viimeistele varaus|viimeistele osto|viimeistele maksu|kassalle|varaa nyt|varaa heti|varaa ja maksa|vahvista varaus|siirrä rahaa|" +
            "siirrä varoja|tee siirto|tee tilisiirto|vahvista siirto|nosta rahaa|nosta varoja|kotiuta|talleta|lataa saldoa|lisää saldoa|lisää rahaa|lisää varoja|" +
            "huuda|korota huutoa|korota tarjousta|tee tarjous|tee huuto|jätä tarjous|jätä hakemus|aseta panos|lahjoita|allekirjoita|peruuta tilaus|peru tilaus|" +
            "peruuta varaus|peru varaus|peruuta jäsenyys|sulje tili|sulje tilini|irtisano|julkaise|twiittaa|kirjaudu ulos|uloskirjautuminen|sammuta|ylikirjoita|" +
            "korvaa kaikki|alusta levy|alusta asema|alusta laite|palauta oletukset|palauta oletusasetukset|palauta tehdasasetukset|tehdasasetusten palautus|" +
            "ja asenna|valtuuta|myönnä|lähetetäänkö|siirry maksamaan|jatka maksamaan|siirry maksuun|jatka maksuun|siirry maksamiseen|vahvista osto|" +
            "viimeistele ostos|tee ostos|tee osto|tee varaus|tee talletus|tee lahjoitus|tee sopimus|solmi sopimus|varaa aika|varaa pöytä|varaa matka|varaa lento|" +
            "varaa huone|ostan|lähetän|peru aika|peruuta aika|peru lento|peruuta lento|peru matka|peruuta matka|peru ajanvaraus|peruuta ajanvaraus|peru sopimus|" +
            "peruuta sopimus|peru jäsenyys|päätä sopimus|päätä jäsenyys|lopeta jäsenyys|lopeta tili|lopeta sopimus|irtisanon|deaktivoi|aloita ilmainen kokeilu|" +
            "aloita ilmainen kokeilujakso|aloita kokeilu|aloita kokeilujakso|aloita jäsenyys|aloita tilaus|hanki premium|hanki nyt|päivitä premiumiin|" +
            "siirry premiumiin|hae lainaa|hae luottoa|nosta laina|nosta lainaa|ota laina|kirjaudu pois|kirjaa ulos|hävitä|pyyhi kaikki|pyyhi laite|pyyhi tiedot|" +
            "tyhjää roskakori|formatoi|lopullinen poisto|jätä veroilmoitus|jätä ilmoitus|jätä vastaus|jätä tarjouspyyntö|aloita live|aloita livelähetys|" +
            "aloita live lähetys|aloita suora lähetys|lisää tarinaan|lisää tarinaasi|siirrä omistajuus|siirrä omistusoikeus|vaihda salasana|anna lupa|" +
            "anna valtuutus|anna suostumus|sulje pysyvästi|uudelleenkäynnistä|käynnistä nyt uudelleen|käynnistä tietokone uudelleen|kyllä tilaa|kyllä hyväksy|" +
            "kyllä vahvista|kyllä asenna|kyllä palauta|kyllä korvaa|kyllä salli|edellyttää maksua|maksuvelvoitteinen|lopeta tilaus|peru uutiskirje|" +
            "peruuta uutiskirje|poistu postituslistalta|osta nyt|maksa nyt|tilaa nyt|vahvista|siirry kassalle",
            "=hyväksyn|vahvista|hyväksy|tilaa|jaa|vastaa|asenna|salli|suorita|käynnistä uudelleen|käynnistä uudestaan|palauta|nollaa|korvaa|=alusta|=hylkää|" +
            "=lunasta|postaa|uudelleentwiittaa|roskakori|ota käyttöön ja|päivitä nyt|päivitä ja|luovuta|hyväksyn|=tilaan|=maksan|suostu|suostun|tarjoa|" +
            "lunasta lahjakortti|lunasta koodi|lunasta etu|sitoudu|=siirrä"
        ),
        "cs" to Pair(
            "odeslat|odešli|odešlete|odesílám|poslat|pošli|přeposlat|rozeslat|smazat|smaž|smažte|vymazat|vymaž|odstranit|odstraň|odstraňte|odebrat|odinstalovat|" +
            "zahodit|zahoď|neukládat|neuložit|bez uložení|bez ukládání|zveřejnit|zveřejni|publikovat|publikuj|koupit|kup|kupte|kupuji|nakoupit|zakoupit|zaplatit|" +
            "zaplať|zaplaťte|zaplatím|platím|uhradit|doplatit|objednat|objednej|objednávám|objednat si|prodat|s povinností platby|dokončit objednávku|" +
            "dokončit nákup|dokončit rezervaci|dokončit platbu|dokončit převod|provést platbu|provést převod|provést příkaz|zadat platbu|zadat převod|zadat příkaz|" +
            "naplánovat platbu|naplánovat převod|podepsat a|převést peníze|převést prostředky|převést částku|rezervovat nyní|rezervovat hned|závazně rezervovat|" +
            "rezervovat a|k pokladně|přihodit|podat nabídku|podat příkaz|vsadit|dobít kredit|dobít účet|dobít peníze|vložit peníze|vložit prostředky|vybrat peníze|" +
            "vybrat prostředky|zaslat platbu|odhlásit se|odhlásit ze všech|odhlásit ze zařízení|odhlásit všechna zařízení|vypnout počítač|vypnout a|restartovat|" +
            "přepsat|nahradit vše|nahradit všechno|nahradit všechny|nahradit soubor|nahradit soubory|vysypat|vyprázdnit|do koše|deaktivovat|autorizovat|schválit|" +
            "zrušit účet|zrušit můj účet|formátovat disk|formátovat jednotku|formátovat oddíl|formátovat kartu|zformátovat|naformátovat|resetovat počítač|" +
            "resetovat tento počítač|resetovat zařízení|resetovat telefon|tovární nastavení|továrního nastavení|přesto spustit|spustit přesto|spustit jako správce|" +
            "spustit jako správce počítače|smazání účtu|odstranění účtu|promazat|vyčistit historii|vyčistit disk|vyhodit|skartovat|podat žádost|podat přiznání|" +
            "podat stížnost|podat formulář|podat elektronicky|podat sázku|podat inzerát|vystavit inzerát|vložit inzerát|přidat inzerát|přidat příspěvek|" +
            "přidat příběh|přidat recenzi|vysílat živě|živě vysílat|spustit živé vysílání|zahájit živé vysílání|naplánovat odeslání|naplánovat zprávu|" +
            "naplánovat příspěvek|pošlete|zaslat|požádat o úvěr|požádat o půjčku|sjednat|vzít si půjčku|uzavřít smlouvu|uzavřít pojištění|nákup dokončit|" +
            "objednejte|vytvořit objednávku|závazná objednávka|zrušit objednávku|stornovat objednávku|zrušit rezervaci|odsouhlasit|rozumím a souhlasím|dát souhlas|" +
            "vyplatit|převést na|směnit|investovat|obnovit předplatné|aktivovat předplatné|prodloužit předplatné|vyzkoušet zdarma|začít zkušební verzi|" +
            "začít zkušební období|přejít na premium|upgradovat|obnovit výchozí nastavení|resetovat nastavení|resetovat heslo|tovární reset|aktualizovat a|" +
            "elektronicky podepsat|přesto otevřít|přesto pokračovat|přesto stáhnout|přesto nainstalovat|přesto odeslat|ponechat přesto|zakázat účet|ukončit úlohu|" +
            "ukončit proces|vrátit platbu|převzít vlastnictví|zapomenout síť|zapomenout tuto síť|zapomenout zařízení|ukončit smlouvu|zrušit smlouvu|" +
            "vypovědět smlouvu|přidat do chromu|přidat rozšíření|zavazující k platbě|odhlásit|zrušit předplatné|zrušit odběr|koupit nyní|koupit hned|" +
            "potvrdit objednávku|potvrdit platbu|potvrdit|objednat s povinností platby|koupit teď|zaplatit nyní|smazat účet|odhlásit odběr|odhlásit z odběru|" +
            "zrušit registraci",
            "potvrdit|potvrzuji|potvrďte|sdílet|nasdílet|odpovědět|přidat komentář|okomentovat|odeslat|instalovat|nainstalovat|povolit|vždy povolit|povolit vždy|" +
            "udělit|přijmout|souhlasím|souhlasit|darovat|přispět|předplatit|postnout|tweetnout|podepsat|=převést|=spustit|=vypnout|=nahradit|=formátovat|" +
            "=resetovat|=odhlásit|=dobít|=podat|komentovat|tweetovat|repostovat|retweetnout|přijímám|akceptovat|akceptuji|hlasovat|=provést|=sloučit|=vystavit|" +
            "=přidat příspěvek|=odhlasovat|=přejít k platbě|=pokladna|=odebírat|=přihlásit se k odběru|=spustit zkušební verzi|=přihlásit odběr|=odevzdat"
        ),
        "sk" to Pair(
            "odoslať|odošli|poslať|rozoslať|zverejniť|uverejniť|publikovať|odstrániť|vymazať|zmazať|odobrať|kúpiť|zakúpiť|nakúpiť|zaplatiť|uhradiť|platiť|objednať|" +
            "záväzne|povinnosťou platby|k pokladni|do pokladne|kúpiť teraz|rezervovať teraz|zarezervovať teraz|rezervovať a|predplatiť|predať|darovať|prispieť|" +
            "prihodiť|vsadiť|staviť|previesť peniaze|previesť sumu|previesť prostriedky|previesť teraz|vybrať peniaze|vybrať hotovosť|vybrať prostriedky|" +
            "vložiť peniaze|vložiť prostriedky|vložiť hotovosť|dobiť|navýšiť kredit|doplniť kredit|autorizovať|schváliť|uzavrieť zmluvu|podpísať a|" +
            "zrušiť objednávku|zrušiť rezerváciu|zrušiť platbu|zrušiť účet|zrušiť konto|zrušiť členstvo|zatvoriť účet|odhlásiť sa|odhlásiť zo|odinštalovať|zahodiť|" +
            "neukladať|neuložiť|bez uloženia|bez ukladania|prepísať|nahradiť všetko|nahradiť všetky|nahradiť súbor|nahradiť súbory|do koša|vyprázdniť|vysypať|" +
            "vyčistiť históriu|vyčistiť disk|výrobné nastavenia|výrobných nastavení|továrenské nastavenia|továrenských nastavení|resetovať počítač|" +
            "resetovať tento počítač|resetovať zariadenie|obnoviť počítač|obnoviť tento počítač|obnoviť zariadenie|naformátovať|formátovať disk|" +
            "formátovať jednotku|formátovať kartu|formátovať usb|formátovať oddiel|vypnúť počítač|vypnúť zariadenie|a vypnúť|a reštartovať|vypnúť firewall|" +
            "vypnúť bránu|vypnúť ochranu|vypnúť antivírus|vypnúť dvojfaktorové|vypnúť dvojfázové|deaktivovať|dokončiť objednávku|dokončiť nákup|dokončiť platbu|" +
            "dokončiť rezerváciu|dokončiť kúpu|dokončiť prevod|zrealizovať platbu|zrealizovať prevod|zrealizovať nákup|vykonať platbu|vykonať prevod|" +
            "uskutočniť platbu|uskutočniť prevod|uskutočniť nákup|zadať platbu|zadať prevod|zadať príkaz|zadať objednávku|podať ponuku|podať príkaz|podať stávku|" +
            "podať tiket|naplánovať platbu|naplánovať prevod|preposlať|prepošli|pošli|pošlite|zaslať|zašli|rozošli|odoslanie správy|naplánovať odoslanie|" +
            "naplánovať odosielanie|zverejni|publikuj|odstráň|odstráňte|vymaž|zmaž|kúp|kúpte|kupujem|zaplať|zaplaťte|zaplatím|uhraď|objednaj|objednajte|objednávam|" +
            "rezervujte teraz|rezervuj teraz|odhlás|odhlásenie zo všetkých|odinštaluj|vyprázdni|zahoď|neukladaj|vyhodiť|skartovať|zlikvidovať|vyčistiť všetko|" +
            "vyplatiť|refundovať|vrátiť peniaze|pridať peniaze|zameniť peniaze|zmeniť peniaze|požiadať o peniaze|požiadať o úver|požiadať o pôžičku|prijať platbu|" +
            "realizovať platbu|realizovať prevod|zrealizovať|spracovať platbu|potvrdiť a|súhlasím a|a potvrdiť|a súhlasím|zadať trvalý príkaz|" +
            "zriadiť trvalý príkaz|zriadiť inkaso|zrušiť trvalý príkaz|zrušiť inkaso|zrušiť príkaz|zrušiť prevod|zrušiť kartu|zrušiť poistenie|zrušiť poistku|" +
            "zrušiť letenku|zrušiť let|zrušiť cestu|zrušiť pobyt|zrušiť termín|zrušiť zásielku|zrušiť žiadosť|zrušiť zmluvu|ukončiť zmluvu|odstúpiť od zmluvy|" +
            "vypovedať zmluvu|uzatvoriť zmluvu|uzavrieť poistenie|uzatvoriť poistenie|presmerovať zásielku|podať zásielku|podať žiadosť|podať priznanie|" +
            "podať podanie|podať návrh|podať reklamáciu|podať inzerát|pridať inzerát|topovať|tipovať|stávkovať|začať skúšobné obdobie|spustiť skúšobnú verziu|" +
            "vyskúšať zadarmo|vyskúšať bezplatne|aktivovať predplatné|obnoviť predplatné|predĺžiť predplatné|spustiť predplatné|začať predplatné|" +
            "napriek tomu spustiť|napriek tomu pokračovať|napriek tomu nainštalovať|napriek tomu stiahnuť|napriek tomu ponechať|aj tak spustiť|spustiť aj tak|" +
            "aj tak pokračovať|ponechať nebezpečný|a nainštalovať|a inštalovať|ukončiť úlohu|ukončiť proces|vynútiť zastavenie|vynútiť ukončenie|vynútiť vypnutie|" +
            "obnoviť pôvodné nastavenia|obnoviť predvolené nastavenia|obnoviť nastavenia z výroby|nastavenia z výroby|pôvodné výrobné|odstránenie účtu|" +
            "resetovať sieť|resetovať nastavenia|resetovať telefón|vypnúť antivírusovú|vypnúť defender|vypnúť overenie|vypnúť dvojstupňové|vypnúť šifrovanie|" +
            "pridať komentár|uverejni|zrušiť odber|zrušiť predplatné|ukončiť predplatné|odoslať objednávku|objednať s povinnosťou platby|potvrdiť|odhlásenie|" +
            "odhlásenie z odberu|odhlásiť z odberu|odhlásiť odber|odoslať podanie",
            "potvrdiť|zdieľať|odpovedať|podpísať|reštartovať|inštalovať|nainštalovať|povoliť|udeliť|poskytnúť prístup|súhlasím|súhlasiť|akceptovať|prijať všetko|" +
            "prijať všetky|prijať podmienky|prijať a|spustiť ako správca|=spustiť|=vypnúť|=formátovať|=resetovať|=vynulovať|=previesť|postnúť|tweetnúť|retweetnúť|" +
            "kôš|zdieľaj|odpovedz|potvrď|potvrďte|potvrdzujem|podpíšte|reštartuj|nainštaluj|inštaluj|povoľ|udeľ|akceptujem|prijímam|zavolať|volať|komentovať|" +
            "=zašifrovať|=vykonať|=realizovať|=nahradiť|=tipnúť|=podať|=vyčistiť|=prijať|=prejsť k platbe|=pokladňa|=odoberať|=prihlásiť sa na odber|=odovzdať"
        ),
        "hu" to Pair(
            "mindig engedélyez|küldés|elküldés|beküldés|küldése|elküldése|beküldése|küld|elküld|beküld|elküldöm|beküldöm|küldd|elküldi|közzététel|közzététele|" +
            "közzétesz|közzéteszem|publikálás|publikálása|publikálom|posztolás|posztolom|tweetelés|törlés|törlése|töröl|törlöm|törli|eltávolítás|eltávolítása|" +
            "eltávolít|eltávolítom|elvetés|elvetése|elvet|elvetem|lomtárba|kukába|ürítés|ürítése|mentés nélkül|mentés mellőzése|ne mentse|ne mentsd|ne mentsen|" +
            "nem mentem|meghajtó formázása|lemez formázása|kötet formázása|partíció formázása|gyári beállítások|alaphelyzetbe|felülírás|felülírása|felülír|" +
            "felülírom|összes cseréje|mindet cseréli|fájl cseréje|fizetek|kifizetem|kifizetés|kifizetése|befizetés|befizetem|befizetése|fizetés most|" +
            "fizetés jóváhagyása|fizetéshez|pénztár|pénztárhoz|megveszem|megvásárlás|megvásárlása|megvásárolom|megvásárlom|vásárlás most|vásárlás befejezése|" +
            "vásárlás véglegesítése|vásárlás megerősítése|megrendelem|megrendelek|rendelés leadása|megrendelés leadása|rendelés véglegesítése|" +
            "megrendelés véglegesítése|rendelés megerősítése|megrendelés megerősítése|rendelés befejezése|megrendelés fizetési|fizetési kötelezettséggel|" +
            "utalás indítása|átutalás indítása|utalás megerősítése|átutalás megerősítése|utalás végrehajtása|átutalás végrehajtása|utalás ütemezése|" +
            "átutalás ütemezése|utalok|átutalom|elutalom|egyenleg feltöltése|egyenlegfeltöltés|pénzfelvétel|kiutalás|licitálok|licitálás|licit leadása|" +
            "ajánlat leadása|ajánlatot teszek|tét megtétele|fogadás megtétele|fogadás leadása|megfogadom|eladás|eladom|foglalás véglegesítése|" +
            "foglalás megerősítése|foglalás befejezése|foglalás most|lefoglalom|lefoglalás|megfoglalom|előfizetek|előfizetés indítása|előfizetés most|" +
            "szerződés megkötése|szerződéskötés|aláírás|aláírom|adományozok|kijelentkezés|kijelentkezek|kijelentkezem|kijelentkeztetés|kikapcsolás|kikapcsolása|" +
            "kikapcsolom|inaktiválás|inaktiválása|deaktiválás|deaktiválása|jóváhagyás|jóváhagyása|jóváhagyom|engedélyezése|felhatalmazás|felhatalmazom|" +
            "véglegesítem|vásárlom|rendelek|rendelés és fizetés|megrendelés és fizetés|megrendelés elküldése|fizess|fizesd ki|vedd meg|rendeld meg|töröld|törölje|" +
            "oszd meg|tedd közzé|posztold|posztolj|jelentkezz ki|jelentkezzen ki|kiléptetés|kiléptetése|küldje|csomag feladása|csomagfeladás|hirdetés feladása|" +
            "hirdetésfeladás|rendelés feladása|kérelem benyújtása|benyújtás|benyújtása|benyújtom|beadás|beadása|beadom|leadom|jelentkezés leadása|foglalok|" +
            "foglalás leadása|szoba foglalása|időpont foglalása|asztal foglalása|foglalás lemondása|rendelés lemondása|megrendelés lemondása|időpont lemondása|" +
            "szerződés felmondása|fiók megszüntetése|fiók bezárása|fiók felfüggesztése|kártya zárolása|kártya letiltása|üzenet visszavonása|" +
            "élő közvetítés indítása|élő adás indítása|élő adás|és újraindítás|és leállítás|program telepítése|alkalmazás telepítése|és telepítés|fájlok cseréje|" +
            "lecserélés|utalás rögzítése|átutalás rögzítése|megbízás rögzítése|megbízás indítása|azonnali utalás|pénzküldés|pénz utalása|kiürítés|kiürítése|" +
            "jegyvásárlás|jegyek vásárlása|jegy vásárlása|igénylem|igénylése|szavazok|szavazat leadása|szavazás leadása|próba indítása|próbaidőszak indítása|" +
            "próbaidőszak megkezdése|tagság indítása|véglegesítés|véglegesítése|törlési kérelem|particionálás|inicializálása|eszköz visszaállítása|" +
            "rendszer visszaállítása|biztosítás megkötése|szerződök|megkötöm|előtörlesztés|befektetek|vétel most|azonnali vétel|megvesz|eladok|hívás indítása|" +
            "kuponbeváltás|beváltom|történet megosztása|bejegyzés megosztása|képernyő megosztása|képernyőmegosztás|nem mentek|mindig engedélyezze|leiratkozás|" +
            "leiratkozom|előfizetés lemondása|tovább a fizetéshez|tovább a pénztárhoz|megerősítés|megerősítem|fiók törlése|megrendelés|előfizetés felmondása|" +
            "foglalás törlése|rendelés törlése|iratkozz le|erősítsd meg|erősítse meg",
            "=elfogadom|=egyetértek|megerősítés|megerősítem|megerősít|megosztás|megosztása|megosztom|válasz|válaszolás|válaszolok|újraindítás|újraindít|" +
            "visszaállítás|visszaállít|telepítés|telepít|telepítem|engedélyezés|engedélyezem|engedélyez|engedély megadása|formáz|adományozás|adomány küldése|" +
            "támogatom|feliratkozás|feliratkozom|összes elfogadása|az összes elfogadása|mindet elfogadom|az összeset elfogadom|elfogadom és|elfogadom a|" +
            "elfogadom az|elfogadás és|feltételek elfogadása|futtatás|futtat|végrehajtás|fizetés|azonnali vásárlás|kötelezettségvállalás|=vásárlás|=megrendelés|" +
            "=rendelés|=utalás|=átutalás|=előfizetés|=kilépés|=leállítás|=csere|=foglalás|=vétel|=beváltás|=igénylés|=leadás|=feladás|=visszaküldés|=meghirdetés|" +
            "=jelentkezem|=törlesztés|=hívás|=jóváírás|megosztás és|vásárlás és|azonnali fizetés|adományozz|telepítsd|telepítse|engedélyezd|engedélyezze|" +
            "erősítsd meg|erősítse meg|futtasd|indítsd újra|állítsd vissza|kapcsold ki|iratkozz fel|=elfogadás|=mindig engedélyezem|=hozzáférés megadása|=vásárlok|" +
            "=alaphelyzet"
        ),
        "ro" to Pair(
            "trimite|trimiteți|trimitere|expediază|expediați|șterge|ștergeți|ștergere|elimină|eliminați|eliminare|cumpără|cumpărați|cumpăr|cumpără acum|plătește|" +
            "plătiți|plătesc|achită|achitați|comandă acum|comandați acum|comandă și plătește|comandă cu|plasează comanda|plasați comanda|plasează|plasați|" +
            "lansează comanda|finalizează comanda|finalizați comanda|finalizare comandă|finalizarea comenzii|finalizează plata|finalizați plata|" +
            "finalizează achiziția|finalizați achiziția|finalizează cumpărăturile|finalizați cumpărăturile|finalizează rezervarea|finalizați rezervarea|" +
            "efectuează plata|efectuați plata|efectuează transferul|efectuați transferul|inițiază plata|inițiază transferul|programează plata|programați plata|" +
            "programează transferul|programați transferul|rezervă acum|rezervați acum|rezervă și plătește|transferă|transferați|retrage|retrageți|depune|depuneți|" +
            "alimentează|alimentați|reîncarcă cartela|reîncarcă contul|încarcă contul|licitează|licitați|supralicitează|pariază|pariați|donează|donați|vinde|" +
            "vindeți|postează|postați|dezinstalează|dezinstalați|dezinstalare|deconectează|deconectați|deconectare|ieșire din cont|ieși din cont|ieșiți din cont|" +
            "închide sesiunea|închideți sesiunea|închide contul|închideți contul|oprește calculatorul|oprește computerul|opriți computerul|nu salva|nu salvați|" +
            "nu salvez|nu se salvează|fără salvare|fără a salva|fără să salvezi|fără să salvați|renunță la modificări|renunțați la modificări|" +
            "renunțare la modificări|abandonează|abandonați|abandonare|ignoră modificările|ignorați modificările|suprascrie|suprascrieți|suprascriere|" +
            "înlocuiește tot|înlocuiți tot|înlocuire peste tot|înlocuire totală|golește|goliți|golire|formatează discul|formatați discul|formatare disc|" +
            "formatează unitatea|formatați unitatea|formatează partiția|formatați partiția|resetează acest pc|resetați acest pc|resetare pc|resetează telefonul|" +
            "setările din fabrică|dezactivează|dezactivați|dezactivare|autorizează|autorizați|aprobă|aprobați|semnează|semnați|coșul de gunoi|coșul de reciclare|" +
            "transmite|transmiteți|achitare|cumpărare|achiziționează|achiziționați|plasare comandă|plasarea comenzii|finalizare plată|finalizarea plății|" +
            "finalizare rezervare|finalizarea rezervării|autorizare plată|autorizarea plății|alimentare cont|reîncărcare cartelă|delogare|deloghează|delogați|" +
            "ieșire cont|închide calculatorul|închide computerul|închideți computerul|închideți calculatorul|opriți calculatorul|închidere sistem|și reporniți|" +
            "și repornește|și repornire|actualizare și închidere|actualizați și închideți|resetează rețeaua|resetați rețeaua|resetare rețea|resetare telefon|" +
            "renunță la ciornă|renunțați la ciornă|renunțare la ciornă|renunță la schimbări|renunțați la schimbări|anulează comanda|anulează rezervarea|" +
            "anulează programarea|anulează plata|anulează transferul|anulați comanda|anulați rezervarea|anulați programarea|anulați plata|anulați transferul|" +
            "anulare comandă|anularea comenzii|anulare rezervare|ștergere cont|dezabonare|dezabonează|dezabonați|anulează abonamentul|anulați abonamentul|" +
            "cumpărați acum|plătește acum|plătiți acum|trimite comanda|confirmă|confirmați|șterge contul",
            "=acceptă|confirmă|confirmați|distribuie|distribuiți|partajează|partajați|răspunde|răspundeți|publică|publicați|publicare|repornește|reporniți|" +
            "repornire|=resetează|=resetați|=resetare|instalează|instalați|instalare|permite|permiteți|acordă|acordați|=comandă|=comandați|=rezervă|=rezervați|" +
            "=formatează|=formatați|abonează-te|abonați-vă|acceptă tot|acceptă toate|acceptați tot|acceptați toate|accept toate|acceptă și|acceptați și|" +
            "acceptă termenii|acceptați termenii|sunt de acord|execută|executați|rulează|rulați|=plată|=transfer|=oprire|confirmare|validează|validați|aruncă|" +
            "aruncați|=spre plată|=continuă spre plată|=la casă|=de acord|=abonare|=începe perioada de probă|=predă|=înlocuiește"
        ),
        "el" to Pair(
            "αποστολή|στείλε|στείλτε|αποστείλετε|δημοσίευσε|δημοσιεύστε|δημοσίευση τώρα|ανάρτησε|αναρτήστε|διαγραφή|διαγράψτε|διέγραψε|διάγραψε|να διαγραφεί|" +
            "να διαγραφούν|σβήσιμο|σβήσε|κατάργηση εγκατάστασης|κατάργηση όλων|κατάργηση λογαριασμού|κλείσιμο λογαριασμού|κατάργηση συσκευής|κατάργηση χρήστη|" +
            "κατάργηση μέλους|κατάργηση αρχείου|κατάργηση αρχείων|κατάργηση πρόσβασης|αφαίρεση όλων|αφαίρεση λογαριασμού|αφαίρεση συσκευής|αφαίρεση χρήστη|" +
            "αφαίρεση μέλους|απεγκατάσταση|απεγκαταστήστε|αγορά|αγοράστε|αγόρασε|αγόρασέ το|αγοράζω|πληρώστε|πλήρωσε|πληρώνω|πληρωμή τώρα|άμεση πληρωμή|" +
            "και πληρωμή|επιβεβαίωση πληρωμής|ολοκλήρωση πληρωμής|εκτέλεση πληρωμής|υποβολή πληρωμής|ολοκλήρωση παραγγελίας|υποβολή παραγγελίας|" +
            "καταχώριση παραγγελίας|καταχώρηση παραγγελίας|επιβεβαίωση παραγγελίας|ολοκληρώστε την παραγγελία|ολοκλήρωση αγοράς|ολοκληρώστε την αγορά|" +
            "ολοκλήρωση κράτησης|επιβεβαίωση κράτησης|κράτηση τώρα|κλείστε τώρα|κλείσε τώρα|κάντε κράτηση τώρα|παραγγείλτε|παράγγειλε|παραγγελία τώρα|ταμείο|" +
            "πώληση|πουλήστε|πωλήστε|πούλησε|μεταφορά χρημάτων|μεταφορά ποσού|μεταφορά τώρα|εκτέλεση μεταφοράς|ολοκλήρωση μεταφοράς|επιβεβαίωση μεταφοράς|" +
            "προγραμματισμός πληρωμής|προγραμματισμός μεταφοράς|προγραμματισμός αποστολής|έμβασμα|ανάληψη|κατάθεση|προσθήκη χρημάτων|προσθήκη υπολοίπου|" +
            "υποβολή προσφοράς|κάντε προσφορά|κάνε προσφορά|πλειοδοτήστε|πλειοδότησε|τοποθέτηση στοιχήματος|υποβολή στοιχήματος|στοιχημάτισε|στοιχηματίστε|δωρεά|" +
            "δωρίστε|δώρισε|οριστική υποβολή|οριστικοποίηση|να μην αποθηκευτεί|να μην αποθηκευτούν|να μη γίνει αποθήκευση|να μην γίνει αποθήκευση|χωρίς αποθήκευση|" +
            "χωρίς να αποθηκευτεί|χωρίς να αποθηκευτούν|μη αποθήκευση|απόρριψη αλλαγών|απόρριψη των αλλαγών|απόρριψη πρόχειρου|απόρριψη προχείρου|" +
            "διαμόρφωση δίσκου|διαμόρφωση μονάδας|διαμόρφωση του δίσκου|μορφοποίηση δίσκου|μορφοποίηση μονάδας|επαναφορά υπολογιστή|επαναφορά του υπολογιστή|" +
            "επαναφορά αυτού του υπολογιστή|επαναφορά συσκευής|επαναφορά ρυθμίσεων|αρχικών ρυθμίσεων|εργοστασιακών ρυθμίσεων|εργοστασιακές ρυθμίσεις|" +
            "επαναφορά στις εργοστασιακές|άδειασμα κάδου|εκκένωση κάδου|εκκένωση του κάδου|στα απορρίμματα|άδειασμα του κάδου|στον κάδο|εκκαθάριση όλων|" +
            "εκκαθάριση ιστορικού|εκκαθάριση δεδομένων|εκκαθάριση δεδομένων περιήγησης|αντικατάσταση όλων|επικάλυψη|αποσύνδεση|αποσυνδεθείτε|" +
            "τερματισμός λειτουργίας|απενεργοποίηση|απενεργοποιήστε|εξουσιοδότηση|εξουσιοδοτήστε|έγκριση|εγκρίνω|εγκρίνετε|εκκαθάριση συνομιλίας|" +
            "εκκαθάριση συνομιλιών|εκκαθάριση κάδου|και επανεκκίνηση|επανεκκίνηση τώρα|τερματισμός εργασίας|τερματισμός διεργασίας|τέλος εργασίας|" +
            "προσθήκη στο chrome|προσθήκη στον firefox|προσθήκη στο firefox|προσθήκη επέκτασης|επιβεβαίωση συναλλαγής|εκτέλεση συναλλαγής|ολοκλήρωση συναλλαγής|" +
            "υποβολή αίτησης|στην πληρωμή|σε πληρωμή|ολοκλήρωσε την παραγγελία|ολοκλήρωσε την αγορά|επιβεβαίωσε την παραγγελία|αποσυνδέσου|απεγκατάστησε|" +
            "απενεργοποίησε|καταργήστε|κατάργησε|αφαιρέστε|αφαίρεσε|μην αποθηκεύσεις|μην αποθηκεύσετε|μην αποθηκεύετε|αντικατάσταση αρχείου|" +
            "αντικατάσταση του αρχείου|αντικατάσταση αρχείων|αντικατάσταση των αρχείων|ακύρωση παραγγελίας|ακύρωση κράτησης|ακύρωση ραντεβού|άμεση μεταφορά|" +
            "αναβάθμιση τώρα|ανανέωση συνδρομής|έναρξη συνδρομής|κλείσιμο ραντεβού|κλείσε ραντεβού|κλείστε ραντεβού|κατάργηση κάρτας|αφαίρεση κάρτας|εξόφληση|" +
            "επιτρέπεται|υποχρέωση πληρωμής|κατάργηση εγγραφής|ακύρωση συνδρομής|κατάργηση συνδρομής|απεγγραφή|αγορά τώρα|αγοράστε τώρα|πληρώστε τώρα|επιβεβαίωση",
            "πληρωμή|δημοσίευση|ανάρτηση|επιβεβαίωση|επιβεβαιώνω|επιβεβαιώστε|κοινοποίηση|κοινοποιήστε|κοινή χρήση|διαμοιρασμός|μοιράσου|μοιραστείτε|απάντηση|" +
            "απαντήστε|υποβολή|υποβάλετε|επανεκκίνηση|εγκατάσταση|εγκαταστήστε|αποδοχή|αποδέχομαι|αποδεχτείτε|αποδεχθείτε|συμφωνώ|επιτρέπω|επιτρέψτε|" +
            "να επιτρέπεται|να επιτραπεί|παραχώρηση|χορήγηση|εκτέλεση|αναδημοσίευση|κάνε δωρεά|κάντε δωρεά|κάντε μια δωρεά|=εγγραφή|=παραγγελία|=κατάργηση|" +
            "=αφαίρεση|=αντικατάσταση|=μεταφορά|=διαμόρφωση|=τερματισμός|=κάδος|κοινοποίησε|απάντησε|υπέβαλε|υπόβαλε|υποβάλλω|επιβεβαίωσε|εγκατάστησε|επίτρεψε|" +
            "αποδέξου|δέχομαι|ναι συμφωνώ|ναι αποδέχομαι|ναι επιβεβαιώνω|ναι επιβεβαίωση|ψηφιακή υπογραφή|υπογράψτε|υπόγραψε|έκδοση πιστοποιητικού|έκδοση εγγράφου|" +
            "έκδοση υπεύθυνης δήλωσης|=υπογραφή|=ολοκλήρωση|=καταχώριση|=καταχώρηση|=εγγραφείτε|=εκχώρηση|=έναρξη δοκιμής|=προσφορά|=άδειασμα"
        ),
        "bg" to Pair(
            "винаги разрешавай|превод на пари|изпрати|изпратете|изпращане|изпращам|изтрий|изтрийте|изтриване|премахни|премахнете|премахване|заличи|заличаване|" +
            "изхвърли|изхвърляне|деинсталирай|деинсталиране|в кошчето|изчисти всичко|изчистване на всичко|изчисти хронологията|изчистване на хронологията|" +
            "изчисти историята|изчистване на историята|изчисти данните|изчистване на данните|изчистване на данни|изпразни кошчето|изпразване на кошчето|" +
            "изпразни кошницата|отхвърли промените|отхвърляне на промените|отмени промените|отмяна на промените|не записвай|не записвайте|не запазвай|" +
            "не запазвайте|без записване|без запис|без запазване|без да записвам|форматирай диска|форматирай устройството|форматирай дяла|форматирай картата|" +
            "форматирай флашката|форматиране на диска|форматиране на диск|форматиране на устройството|форматиране на устройство|форматиране на дяла|" +
            "форматиране на дял|форматиране на картата|форматиране на флашката|нулирай компютъра|нулирай този компютър|нулирай устройството|нулирай телефона|" +
            "нулиране на компютъра|нулиране на този компютър|нулиране на устройството|нулиране на телефона|фабричните настройки|фабрични настройки|" +
            "в начално състояние|закрий акаунта|закрий профила|закрий сметката|закриване на акаунта|закриване на профила|закриване на сметката|закриване на акаунт|" +
            "закриване на профил|закриване на сметка|отмени поръчката|отмени поръчка|отмени резервацията|отмени резервация|откажи поръчката|откажи поръчка|" +
            "откажи резервацията|откажи резервация|анулирай поръчката|анулирай поръчка|анулирай резервацията|анулирай резервация|отмяна на поръчката|" +
            "отмяна на поръчка|отмяна на резервацията|отмяна на резервация|отказ на поръчката|отказ на поръчка|отказ на резервацията|отказ на резервация|" +
            "отказване на поръчката|отказване на поръчка|отказване на резервацията|отказване на резервация|анулиране на поръчката|анулиране на поръчка|" +
            "анулиране на резервацията|анулиране на резервация|публикувай|публикувайте|публикуване|публикувам|купи|купете|купувам|закупи|закупете|закупуване|" +
            "поръчай|поръчайте|поръчвам|плати|платете|плащам|заплати|заплащане|задължение за плащане|към касата|на касата|продай|продайте|продавам|" +
            "завърши поръчката|завърши покупката|завърши плащането|завърши резервацията|завърши превода|потвърди поръчката|потвърди покупката|потвърди плащането|" +
            "потвърди резервацията|потвърди превода|направи поръчката|направи покупката|направи плащането|направи резервацията|направи превода|изпълни поръчката|" +
            "изпълни покупката|изпълни плащането|изпълни резервацията|изпълни превода|завършване на поръчката|завършване на покупката|завършване на плащането|" +
            "завършване на резервацията|завършване на превода|потвърждаване на поръчката|потвърждаване на покупката|потвърждаване на плащането|" +
            "потвърждаване на резервацията|потвърждаване на превода|потвърждение на поръчката|потвърждение на покупката|потвърждение на плащането|" +
            "потвърждение на резервацията|потвърждение на превода|завършване на поръчка|завършване на покупка|завършване на плащане|завършване на резервация|" +
            "завършване на превод|потвърждаване на поръчка|потвърждаване на покупка|потвърждаване на плащане|потвърждаване на резервация|потвърждаване на превод|" +
            "потвърди поръчка|потвърди покупка|потвърди плащане|потвърди резервация|потвърди превод|завърши поръчка|завърши покупка|завърши плащане|" +
            "завърши резервация|завърши превод|извърши плащане|извърши плащането|извърши превод|извърши превода|извършване на плащане|извършване на плащането|" +
            "извършване на превод|извършване на превода|изпълни плащане|изпълни превод|изпълнение на плащане|изпълнение на плащането|изпълнение на превод|" +
            "изпълнение на превода|нареди плащане|нареди плащането|нареди превод|нареди превода|нареждане на плащане|нареждане на плащането|нареждане на превод|" +
            "нареждане на превода|насрочи плащане|насрочи плащането|насрочи превод|насрочи превода|планирай плащане|планирай плащането|планирай превод|" +
            "планирай превода|преведи сумата|преведи пари|преведи парите|преведи средства|преведи средствата|превеждане на сумата|превеждане на пари|" +
            "превеждане на средства|прехвърляне на сумата|прехвърляне на пари|прехвърляне на средства|прехвърли сумата|прехвърли пари|прехвърли парите|" +
            "прехвърли средства|прехвърли средствата|подпиши|подпишете|подписване|подписвам|резервирай сега|резервирайте сега|резервирам|наддавай|наддавайте|" +
            "подай оферта|заложи|дари|дарете|дарявам|внеси|внесете|депозирай|депозиране|добави средства|добави пари|добавяне на средства|добавяне на пари|" +
            "изтегли средства|изтегли пари|изтегляне на средства|изтегляне на пари|тегли средства|тегли пари|теглене на средства|теглене на пари|" +
            "внасяне на средства|внасяне на пари|захрани сметката|захрани сметка|захрани баланса|захрани баланс|захрани ваучер|зареди сметката|зареди сметка|" +
            "зареди баланса|зареди баланс|зареди ваучер|захранване на сметката|захранване на сметка|захранване на баланса|захранване на баланс|" +
            "захранване на ваучер|зареждане на сметката|зареждане на сметка|зареждане на баланса|зареждане на баланс|зареждане на ваучер|изход от профила|" +
            "изход от акаунта|изход от системата|изход от профила си|изход от акаунта си|изход от всички устройства|излез от профила|излез от акаунта|" +
            "излез от системата|излез от профила си|излез от акаунта си|излез от всички устройства|излизане от профила|излизане от акаунта|излизане от системата|" +
            "излизане от профила си|излизане от акаунта си|излизане от всички устройства|отписване от профила|отписване от акаунта|отписване от системата|" +
            "отписване от профила си|отписване от акаунта си|отписване от всички устройства|изключи компютъра|изключване на компютъра|презапиши|презаписване|" +
            "замени всички|замени всичко|замести всички|замести всичко|замяна на всички|замяна на всичко|заместване на всички|заместване на всичко|деактивирай|" +
            "деактивирайте|деактивиране|упълномощи|упълномощаване|оторизирай|оторизиране|одобри|одобрете|одобряване|одобрявам|прати|пратете|пращане|" +
            "финализирай поръчка|финализирай поръчката|финализирай резервация|финализирай резервацията|финализирай плащане|финализирай плащането|" +
            "финализирай покупката|финализирай сделката|финализирайте поръчка|финализирайте поръчката|финализирайте резервация|финализирайте резервацията|" +
            "финализирайте плащане|финализирайте плащането|финализирайте покупката|финализирайте сделката|финализиране на поръчка|финализиране на поръчката|" +
            "финализиране на резервация|финализиране на резервацията|финализиране на плащане|финализиране на плащането|финализиране на покупката|" +
            "финализиране на сделката|приключи поръчка|приключи поръчката|приключи резервация|приключи резервацията|приключи плащане|приключи плащането|" +
            "приключи покупката|приключи сделката|приключете поръчка|приключете поръчката|приключете резервация|приключете резервацията|приключете плащане|" +
            "приключете плащането|приключете покупката|приключете сделката|приключване на поръчка|приключване на поръчката|приключване на резервация|" +
            "приключване на резервацията|приключване на плащане|приключване на плащането|приключване на покупката|приключване на сделката|завършете поръчка|" +
            "завършете поръчката|завършете резервация|завършете резервацията|завършете плащане|завършете плащането|завършете покупката|завършете сделката|" +
            "потвърдете поръчка|потвърдете поръчката|потвърдете резервация|потвърдете резервацията|потвърдете плащане|потвърдете плащането|потвърдете покупката|" +
            "потвърдете сделката|отменете поръчка|отменете поръчката|отменете резервация|отменете резервацията|отменете плащане|отменете плащането|" +
            "отменете покупката|отменете сделката|откажете поръчка|откажете поръчката|откажете резервация|откажете резервацията|откажете плащане|" +
            "откажете плащането|откажете покупката|откажете сделката|анулирайте поръчка|анулирайте поръчката|анулирайте резервация|анулирайте резервацията|" +
            "анулирайте плащане|анулирайте плащането|анулирайте покупката|анулирайте сделката|направете поръчка|направете поръчката|направете резервация|" +
            "направете резервацията|направете плащане|направете плащането|направете покупката|направете сделката|направи поръчка|направи резервация|" +
            "направи плащане|направи сделката|откажи се от поръчка|откажи се от поръчката|откажи се от резервация|откажи се от резервацията|откажи се от плащане|" +
            "откажи се от плащането|откажи се от покупката|откажи се от сделката|сторнирай поръчка|сторнирай поръчката|сторнирай резервация|сторнирай резервацията|" +
            "сторнирай плащане|сторнирай плащането|сторнирай покупката|сторнирай сделката|бърза поръчка|поръчка с един клик|поръчка с 1 клик|плащане с|" +
            "плащане чрез|плащане при доставка|заплатете|погаси|погасете|погасяване на|наредете превод|наредете плащане|направете превод|направи дарение|" +
            "направете дарение|заяви куриер|заявка за куриер|заявяване на куриер|заяви доставка|заяви услуга|заяви кредит|заяви заем|вземи кредит|вземи заем|" +
            "заявете куриер|заявете доставка|създай товарителница|създаване на товарителница|купувам сега|откупи|пусни обява|пусни обявата|пускане на обява|" +
            "качи обява|промотирай|промотирайте|промотиране|рекламирай публикацията|популяризирай публикацията|популяризиране на публикацията|излъчване на живо|" +
            "излъчвай на живо|започни излъчване|стартирай излъчването|стартиране на излъчване|предаване на живо|и рестартиране|и рестартирай|и изключване|" +
            "и изключи|изпразнете кошчето|изпразване на кошницата|изпразнете кошницата|изчистване на чата|изчистване на чат|изчисти чата|изчисти разговора|" +
            "изчистване на разговора|изчистване на всички данни|изчисти всички данни|изчистване на данните за сърфирането|премахни всичко|нулиране на настройките|" +
            "нулирай настройките|нулиране на всички настройки|нулиране на мрежовите настройки|без да запазваш|без да запазвате|без да записваш|без да записвате|" +
            "не съхранявай|отхвърли всички промени|отхвърляне на всички промени|отхвърлете промените|отказ от промените|откажи промените|отмени всички промени|" +
            "отмяна на всички промени|отменете промените|първоначално състояние|първоначалното състояние|заводски настройки|заводските настройки|изход от всички|" +
            "излизане от всички|излез от всички|излезте от профила|излезте от акаунта|излезте от системата|край на сесията|прекрати сесията|" +
            "прекратяване на сесията|превключване на потребителя|поднови абонамента|поднови абонамент|подновяване на абонамента|подновяване на абонамент|" +
            "безплатен пробен период|безплатния пробен период|премини към premium|вземи premium|премини към pro|премини на платен план|надстройване|надстрой|" +
            "надгради|надграждане|прехвърли собствеността|прехвърляне на собствеността|прехвърляне на собственост|запази час|запазване на час|запиши час|" +
            "запази маса|запази стая|давам съгласие|дай съгласие|даване на съгласие|преинсталирай|преинсталиране|закрийте акаунта|закрийте профила|" +
            "закрийте сметката|прекрати договора|прекратяване на договора|прекрати договор|унищожи|унищожаване|изтеглете средства|прехвърлете средства|" +
            "прехвърлете сумата|наддаване сега|спри компютъра|спиране на компютъра|изключете компютъра|рестартирай компютъра|рестартиране на компютъра|" +
            "премахни профила|отпиши се|отпишете се|отписване|отказ от абонамент|отказ от абонамента|прекрати абонамента|прекратяване на абонамента|" +
            "отмяна на абонамента|купи сега|купете сега|поръчай сега|плати сега|потвърди|премахни акаунта|потвърдете|потвърждаване|отпиши ме|откажи абонамента|" +
            "прекратете абонамента",
            "потвърди|потвърдете|потвърждаване|потвърждавам|сподели|споделете|споделяне|отговори|отговорете|отговор|рестартирай|рестартирайте|рестартиране|" +
            "=нулирай|=нулиране|инсталирай|инсталирайте|инсталиране|актуализирай сега|актуализиране сега|обнови сега|разреши|разрешете|разрешаване|разрешавам|" +
            "позволи|позволете|позволяване|предостави|предоставяне на достъп|абонирай|абонирайте|абониране|приеми|приемете|приемане|приемам|съгласен|съгласна|" +
            "съгласявам се|=изход|=излизане|=излез|=изключване|=изключи|=плащане|=прехвърли|=прехвърляне|резервирай|резервирайте|резервиране|=замени|=замяна|" +
            "изпълни|подай|подайте|подаване|кандидатствай|кандидатствайте|кандидатстване|туитни|ретуитни|препрати|препратете|препращане|=обаждане|обади се|=обади|" +
            "=видеоразговор|=видеообаждане|=дарение|обнови и рестартирай|=рестарт|надстройка|предоставете|споделям|=дай достъп|=към плащане|=поръчка|" +
            "=започни пробен период|=предай"
        ),
        "hr" to Pair(
            "uvijek dopusti|pošalji|pošaljite|poslati|proslijedi|izbriši|izbrišite|izbrisati|obriši|obrišite|obrisati|briši|pobriši|ukloni|uklonite|ukloniti|" +
            "odbaci|odbacite|odbaci promjene|ne spremaj|nemoj spremiti|nemoj spremati|ne spremi|bez spremanja|deinstaliraj|deinstalirajte|premjesti u smeće|" +
            "premjesti u koš|premjesti u otpad|očisti povijest|očisti sve|očisti podatke|formatiraj disk|formatiraj pogon|formatiraj particiju|formatiraj karticu|" +
            "formatiraj uređaj|tvorničke postavke|ponovno postavi ovo računalo|ponovno postavi računalo|ponovno postavi uređaj|resetiraj računalo|resetiraj uređaj|" +
            "objavi|objavite|objaviti|kupi|kupite|kupiti|kupujem|plati|platite|platiti|naruči|naručite|naručiti|naručujem|uz obvezu plaćanja|na blagajnu|uplati|" +
            "uplatite|isplati|isplatite|prebaci novac|prenesi novac|pošalji novac|podigni novac|nadoplati|nadopuni račun|dopuni račun|rezerviraj odmah|" +
            "rezerviraj sada|rezerviraj i plati|licitiraj|daj ponudu|daj ponudu odmah|prodaj|prodajte|potpiši|potpišite|autoriziraj|autorizirajte|odobri|odobrite|" +
            "odjavi se|odjavite se|odjavi me|odjava|isključi računalo|ugasi računalo|ponovno pokreni|ponovo pokreni|deaktiviraj|deaktivirajte|onemogući|" +
            "onemogućite|zatvori račun|zamijeni sve|prebriši|prepiši preko|pokreni kao administrator|svejedno pokreni|pokreni svejedno|svejedno instaliraj|" +
            "dovrši kupnju|dovrši kupovinu|dovrši narudžbu|dovrši plaćanje|dovrši rezervaciju|dovrši uplatu|dovrši prijenos|dovrši transakciju|dovrši isplatu|" +
            "završi kupnju|završi kupovinu|završi narudžbu|završi plaćanje|završi rezervaciju|završi uplatu|završi prijenos|završi transakciju|završi isplatu|" +
            "zaključi kupnju|zaključi kupovinu|zaključi narudžbu|zaključi plaćanje|zaključi rezervaciju|zaključi uplatu|zaključi prijenos|zaključi transakciju|" +
            "zaključi isplatu|izvrši kupnju|izvrši kupovinu|izvrši narudžbu|izvrši plaćanje|izvrši rezervaciju|izvrši uplatu|izvrši prijenos|izvrši transakciju|" +
            "izvrši isplatu|provedi kupnju|provedi kupovinu|provedi narudžbu|provedi plaćanje|provedi rezervaciju|provedi uplatu|provedi prijenos|" +
            "provedi transakciju|provedi isplatu|realiziraj kupnju|realiziraj kupovinu|realiziraj narudžbu|realiziraj plaćanje|realiziraj rezervaciju|" +
            "realiziraj uplatu|realiziraj prijenos|realiziraj transakciju|realiziraj isplatu|zakaži plaćanje|zakaži uplatu|zakaži prijenos|zakaži transakciju|" +
            "zakaži isplatu|proslijedite|proslijediti|zakaži slanje|zakaži objavu|isprazniti|ispraznite|deinstalirati|trajno brisanje|brisanje računa|" +
            "brisanje profila|izvorne postavke|zadane postavke|vrati na zadano|vrati zadano|ponovno pokretanje|isključivanje|odjaviti se|odjavi sve|odjavljivanje|" +
            "poništi promjene|poništi sve promjene|predaj oglas|predaj narudžbu|izradi narudžbu|kreiraj narudžbu|napravi narudžbu|obvezom plaćanja|" +
            "s obvezom plaćanja|plaćam|platit ću|pošalji nalog|izvrši nalog|provedi nalog|zadaj nalog|potpiši nalog|ovjeri|ovjerite|ovjeriti|potpisati|potpisujem|" +
            "prodati|odobriti|odobravam|autorizirati|zatraži isplatu|zatraži povrat|zatraži vožnju|otkaži narudžbu|otkaži rezervaciju|otkaži let|otkaži kartu|" +
            "otkaži termin|otkaži narudžbe|poništi narudžbu|storniraj|storniraj nalog|povuci zahtjev|povuci prijavu|preusmjeri paket|preusmjeri pošiljku|" +
            "postani član|aktiviraj pretplatu|započni pretplatu|obnovi pretplatu|probno razdoblje|isprobaj besplatno|nadogradi sada|nadogradi odmah|" +
            "rezervirajte sada|rezervirajte odmah|dopuni bon|nadopuni bon|dopuni odmah|zaboravi mrežu|zaboravi ovu mrežu|ugovori odmah|ugovori sada|ugovori kredit|" +
            "ugovori štednju|ugovori karticu|ugovori osiguranje|prenesi vlasništvo|zatvoriti račun|licitirajte|uplatiti|isplatiti|deaktivirati|onemogućiti|" +
            "prebrisati|isprazni|uvijek dozvoli|otkaži pretplatu|odjavi pretplatu|otkaži članstvo|kupi odmah|kupi sada|plati odmah|plati sada|naruči i plati|" +
            "potvrdi|otkažite pretplatu|potvrdite",
            "potvrdi|potvrdite|potvrditi|podijeli|podijelite|dijeli|odgovori|odgovorite|instaliraj|instalirajte|dopusti|dopustite|dozvoli|dozvolite|doniraj|" +
            "donirajte|pretplati se|pretplatite se|prihvati|prihvatite|prihvaćam|slažem se|zamijeni|zamijenite|izvrši|izvršite|predaj|podnesi|ažuriraj i|resetiraj|" +
            "=formatiraj|=isključi|=ugasi|=pokreni|=blagajna|=isplata|=uplata|=smeće|=koš za smeće|=otpad|podijeliti|odgovoriti|instalirati|dopustiti|dozvoliti|" +
            "dopuštam|dozvoljavam|prihvatiti|donirati|zamijeniti|izvršiti|predajte|predati|podnesite|podnijeti|resetirajte|resetirati|pretplatiti se|potvrđujem|" +
            "=isključite|=idi na plaćanje|=omogući|=prijenos|=prenesi"
        ),
        "ca" to Pair(
            "hi estic d'acord|enviar|envia|enviï|tramet|trametre|publicar|eliminar|elimina|suprimir|suprimeix|esborrar|esborra|comprar|compra ara|compra ja|" +
            "compra-ho|pagar|paga ara|vendre|ven ara|transferir|transfereix|retirar|treu diners|treure diners|desinstal·la|desinstal·lar|descarta|descartar|" +
            "sobreescriu|sobreescriure|substitueix-ho tot|substituir-ho tot|substitueix tot|reemplaça-ho tot|reemplaçar-ho tot|reemplaça tot|tanca la sessió|" +
            "tancar la sessió|tanca sessió|tancar sessió|tanca totes les sessions|fes la comanda|fer la comanda|realitza la comanda|realitzar la comanda|" +
            "tramita la comanda|tramitar la comanda|finalitza la comanda|finalitzar la comanda|completa la comanda|completar la comanda|envia la comanda|" +
            "finalitza la compra|finalitzar la compra|completa la compra|completar la compra|realitza la compra|fes el pagament|fer el pagament|" +
            "realitza el pagament|realitzar el pagament|efectua el pagament|efectuar el pagament|completa el pagament|programa el pagament|programar el pagament|" +
            "fes la transferència|fer la transferència|realitza la transferència|realitzar la transferència|ordena la transferència|ordenar la transferència|" +
            "programa la transferència|programar la transferència|reserva ara|reservar ara|finalitza la reserva|finalitzar la reserva|completa la reserva|" +
            "completar la reserva|demana ara|encarrega ara|recarrega el saldo|recarregar el saldo|recarrega saldo|afegeix fons|afegir fons|fes una donació|" +
            "fer una donació|dona ara|donar ara|fes una oferta|fes una licitació|apaga|apagar|desactiva|desactivar|autoritza|autoritzar|aprova|aprovar|no desis|" +
            "no ho desis|no desar|no desar-ho|no guardis|no ho guardis|no guardar|sense desar|sense guardar|mou a la paperera|moure a la paperera|" +
            "llença a la paperera|envia a la paperera|formata el disc|formatar el disc|formata la unitat|formatar la unitat|formata el dispositiu|" +
            "restableix aquest pc|restablir aquest pc|restableix l'ordinador|restablir l'ordinador|restableix el dispositiu|restablir el dispositiu|" +
            "restableix la contrasenya|restablir la contrasenya|restableix la configuració|valors de fàbrica|configuració de fàbrica|paràmetres de fàbrica|" +
            "esborra-ho tot|neteja l'historial|neteja-ho tot|tanca el compte|tancar el compte|envieu|trameteu|suprimiu|elimineu|esborreu|compreu|pagueu|transferiu|" +
            "descarteu|desinstal·leu|publiqueu|autoritzeu|aproveu|desactiveu|apagueu|tanqueu la sessió|surt de la sessió|sortir de la sessió|" +
            "tanca les altres sessions|tancar les altres sessions|dona de baixa|dóna de baixa|donar de baixa|formalitza|formalitzar|ordena el pagament|" +
            "ordenar el pagament|bizum|programa l'enviament|programar l'enviament|programa enviament|prova gratuïta|compra amb un clic|compra entrades|" +
            "compra les entrades|compra bitllets|demana-ho|demanar ara|restableix de fàbrica|restablir de fàbrica|cancel·la la comanda|cancel·la la reserva|" +
            "cancel·la la cita|cancel·la el compte|cancel·la la compra|cancel·la el viatge|cancel·la el bitllet|cancel·la la transferència|cancel·la el pagament|" +
            "cancel·lar la comanda|cancel·lar la reserva|cancel·lar la cita|cancel·lar el compte|cancel·lar la compra|cancel·lar el viatge|cancel·lar el bitllet|" +
            "cancel·lar la transferència|cancel·lar el pagament|anul·la la comanda|anul·la la reserva|anul·la la cita|anul·la el compte|anul·la la compra|" +
            "anul·la el viatge|anul·la el bitllet|anul·la la transferència|anul·la el pagament|anul·lar la comanda|anul·lar la reserva|anul·lar la cita|" +
            "anul·lar el compte|anul·lar la compra|anul·lar el viatge|anul·lar el bitllet|anul·lar la transferència|anul·lar el pagament|" +
            "d'acord amb les condicions|obligació de pagament|cancel·la la subscripció|cancel·lar la subscripció|anul·la la subscripció|dona't de baixa|" +
            "dóna't de baixa|donar-se de baixa|donar-me de baixa|dona'm de baixa|comprar ara|pagar ara|confirma|confirmar|confirmeu",
            "=accepto|confirma|confirmar|compra amb|compra i|compra el|compra la|compra l'entrada|compra l'article|=compra|paga|transferència immediata|retira|" +
            "ingressa diners|diposita|dipositar|licita|licitar|publica|piula|piular|repiula|repiular|retuiteja|retuitejar|republica|comparteix|compartir|respon|" +
            "respondre|contesta|contestar|lliura|lliurar|signa|signar|presenta la sol·licitud|reinicia|reiniciar|=restableix|=restablir|instal·la|instal·lar|" +
            "permet|permetre|concedeix|concedir|=formata|=formatar|=formateja|=formatejar|buida|buidar|paperera|executa|executar|subscriu-te|subscriure's|" +
            "subscriure-s'hi|subscriu-m'hi|subscriure-m'hi|subscriu-t'hi|accepta-ho tot|acceptar-ho tot|accepta tot|accepta-les totes|accepta totes|acceptar totes|" +
            "accepta i|acceptar i|accepta els|acceptar els|accepta les|acceptar les|=ven|=ven-ho|=treu|=treure|transmet en directe|emet en directe|confirmeu|" +
            "signeu|compartiu|responeu|contesteu|lliureu|permeteu|executeu|reinicieu|instal·leu|accepteu-ho tot|accepteu totes|presenta|presentar|presenteu|" +
            "tramita|tramitar|tramiteu|reenvia|reenviar|reenvieu|desconnecta|desconnectar|desconnecta't|renova|renovar|contracta|contractar|promociona|promocionar|" +
            "=substitueix|=substituir|=reemplaça|=reemplaçar|desvincula|desvincular|buideu|=acceptar|=fes un donatiu|=fer una oferta"
        ),
        "he" to Pair(
            "שלח|שלחי|שלחו|לשלוח|שליחה|שליחת|ושלח|ושלחו|ושליחה|לשליחה|מחק|מחקי|מחקו|למחוק|מחיקה|מחיקת|ומחק|ומחיקה|למחיקה|הסר|הסירו|להסיר|הסרה|הסרת|והסר|רוקן|רוקנו|" +
            "לרוקן|ריקון|אל תשמור|אל תשמרי|אל תשמרו|לא לשמור|ללא שמירה|בלי לשמור|מבלי לשמור|התעלם מהשינויים|התעלמות מהשינויים|בטל שינויים|בטל את השינויים|" +
            "ביטול שינויים|ביטול השינויים|מחק הכול|נקה הכול|נקה הכל|ניקוי הכול|נקה היסטוריה|ניקוי היסטוריה|ניקוי היסטוריית הגלישה|ניקוי נתוני גלישה|נקה נתונים|" +
            "לאשפה|לפח|לסל המיחזור|לסל המחזור|קנה|קני|קנו|לקנות|קנייה|קניה|קניית|רכשו|לרכוש|רכישת|לרכישה|ולרכישה|אישור רכישה|אישור הרכישה|אשר רכישה|השלמת רכישה|" +
            "השלמת הרכישה|השלם רכישה|השלם את הרכישה|סיום רכישה|סיום הרכישה|ביצוע רכישה|ביצוע הרכישה|בצע רכישה|שלם|שלמי|שלמו|לשלם|ושלם|ושלמו|ולשלם|ותשלום|לתשלום|" +
            "ולתשלום|בצע תשלום|בצע את התשלום|ביצוע תשלום|ביצוע התשלום|אישור תשלום|אישור התשלום|השלמת תשלום|השלמת התשלום|השלם תשלום|לביצוע תשלום|לביצוע התשלום|" +
            "לביצוע הזמנה|לביצוע ההזמנה|להמשך רכישה|להמשך הרכישה|לקופה|הזמן עכשיו|הזמינו עכשיו|הזמן כעת|להזמין עכשיו|הזמנה עכשיו|בצע הזמנה|בצע את ההזמנה|" +
            "ביצוע הזמנה|ביצוע ההזמנה|השלמת הזמנה|השלמת ההזמנה|השלם הזמנה|השלם את ההזמנה|אישור הזמנה|אישור ההזמנה|סיום הזמנה|סיום ההזמנה|לסיום ההזמנה|ביטול הזמנה|" +
            "ביטול ההזמנה|בטל הזמנה|בטל את ההזמנה|ביטול עסקה|ביטול העסקה|אישור עסקה|אישור העסקה|בצע עסקה|ביטול תור|בטל תור|בצע העברה|בצע את ההעברה|ביצוע העברה|" +
            "ביצוע ההעברה|אישור העברה|אישור ההעברה|העבר כסף|העברת כסף|העבר כספים|העבר עכשיו|תרום|תרמו|לתרום|מכור|מכרו|למכור|הצע מחיר|הגש הצעה|הגשת הצעה|" +
            "הגש הצעת מחיר|הגשת הצעת מחיר|משוך כסף|משוך כספים|משיכת כספים|הפקד|הפקדה|הפקדת|טען ארנק|טעינת ארנק|פרסם|פרסמי|פרסמו|לפרסם|ופרסם|פרסם עכשיו|פרסום הפוסט|" +
            "פרסום פוסט|התחל שידור|עלה לשידור|התנתק|התנתקי|התנתקו|להתנתק|התנתקות|והתנתק|יציאה מהחשבון|צא מהחשבון|יציאה מהמערכת|כיבוי|כבה|הפעלה מחדש|הפעל מחדש|" +
            "השבת חשבון|השבת את|השבת הגנה|השבת מכשיר|השבת משתמש|הפעל כמנהל|השבתה|השבתת|החלף הכול|החלף הכל|החלפת הכול|החלפת הכל|החלף את הקובץ|החלף קובץ|החלפת הקובץ|" +
            "החלפת קובץ|החלף את הקבצים|החלפת הקבצים|דרוס|דריסה|לדרוס|שכתב|אשרו|לאשר|ואשר|איפוס מחשב זה|אפס מחשב זה|איפוס המחשב|להגדרות היצרן|שחזור הגדרות היצרן|" +
            "איפוס סיסמה|שינוי סיסמה|שנה סיסמה|והגש|והגשה|והגישו|לצמיתות|שלחו לי|לשליחת|ושליחת|תזמן שליחה|תזמון שליחה|ומחקו|למחיקת|ומחיקת|להסרת|והסרה|והסרת|והסירו|" +
            "נקה צ'אט|נקה את הצ'אט|ניקוי צ'אט|ניקוי הצ'אט|נקה שיחה|ניקוי שיחה|ניקוי הכל|מחק הכל|נקה את ההיסטוריה|ניקוי ההיסטוריה|העבר לאשפה|לסל מיחזור|סיום קנייה|" +
            "סיום קניה|סיום הקנייה|סיום הקניה|לסיום קנייה|לסיום הקנייה|לסיום הרכישה|לסיום רכישה|קניות וסיום|רכוש עכשיו|רכוש כעת|לרכישת|ורכישה|רכישה מהירה|" +
            "רכישה מיידית|תשלום מאובטח|תשלום מהיר|תשלום באמצעות|תשלום בביט|תשלום בכרטיס|תשלום באשראי|תשלום עכשיו|תשלום חשבון|המשך לתשלום|הזמן מקום|הזמינו מקום|" +
            "הזמנת מקום|הזמן מונית|הזמנת מונית|הזמנת תור|הזמן תור|קבע תור|קביעת תור|קבעו תור|זימון תור|זמן תור|אישור תור|אישור התור|ביטול התור|בטל את התור|" +
            "לביטול תור|להזמנה עכשיו|הזמנה מיידית|לביצוע רכישה|להשלמת ההזמנה|להשלמת הזמנה|להשלמת הרכישה|להשלמת רכישה|להשלמת התשלום|ביטול טיסה|ביטול הטיסה|" +
            "ביטול משלוח|ביטול המשלוח|בטל משלוח|ביטול פגישה|ביטול הפגישה|בטל פגישה|ביטול העברה|ביטול ההעברה|בטל העברה|בטל את ההעברה|בטל עסקה|בטל את העסקה|" +
            "לביטול הזמנה|לביטול ההזמנה|לביטול עסקה|בקשת החזר|בקש החזר|העברה עכשיו|העברה מיידית|העברת הכסף|משיכת מזומן|משיכת כסף|פדיון|פדה|פדו|הוראת קבע חדשה|" +
            "הקמת הוראת קבע|הפקידו|להפקיד|מכירה עכשיו|אשר וסיים|אישור וסיום|אישור וביצוע|אישור וחתימה|אישור סופי|חתום|חתמו|לחתום|חתימה ושליחה|וחתום|וחתימה|" +
            "פרסום מודעה|פרסום המודעה|פרסום תגובה|פרסום התגובה|פרסום עכשיו|פרסום ביקורת|פרסום הביקורת|פרסום סטורי|לפרסום|ופרסום|ופרסמו|הוספה לסטורי|הוסף לסטורי|" +
            "הוסף לסטורי שלך|ושתף|ושיתוף|לשידור חי|התחל שידור חי|התחלת שידור|יציאה מכל|צא מכל|צאו מהחשבון|יציאה מחשבון|צא מחשבון|צא מהמערכת|ניתוק חשבון|נתק חשבון|" +
            "ניתוק מכל|סגירת חשבון|סגירת החשבון|סגור חשבון|סגור את החשבון|והפעל מחדש|והפעלה מחדש|והתקן|והתקינו|והתקנה|כבו|לכבות|כיבוי המחשב|שדרג עכשיו|שדרגו עכשיו|" +
            "שדרג מנוי|שדרוג מנוי|שדרוג עכשיו|חידוש מנוי|חדש מנוי|חידוש המנוי|התחל תקופת ניסיון|התחלת תקופת ניסיון|התחל ניסיון|הפעל בכל זאת|המשך בכל זאת|" +
            "למצב ראשוני|איפוס להגדרות|איפוס המכשיר|אפס מכשיר|איפוס הסיסמה|אפס סיסמה|החלפת סיסמה|החלף סיסמה|שינוי הסיסמה|שנה את הסיסמה|להעביר לפח|אני מאשר|" +
            "אני מאשרת|ואני מאשר|ואני מסכים|קראתי והסכמתי|השבת את החשבון|השבתת חשבון|פרמוט הכונן|אישור הכול|אישור הכל|אישור כל העוגיות|ביטול מנוי|בטל מנוי|" +
            "מחיקת חשבון|מחיקת החשבון|ביטול מינוי|ביטול המינוי|בטל מינוי|ביטול הרשמה|ביטול ההרשמה|הסר אותי|הסרה מרשימת התפוצה|הסרה מרשימת הדיוור|הסרה מהרשימה|" +
            "להסרה מרשימת התפוצה|להסרה מהרשימה|להסרה לחצו כאן|להסרה לחץ כאן|קנה עכשיו|קנו עכשיו|שלם עכשיו|שלמו עכשיו|מעבר לקופה|השבתת החשבון|ביטול המנוי|להסרה|" +
            "להסרה מרשימת תפוצה|רכישה|למחיקת החשבון|יציאה מכל המכשירים",
            "רכוש|הזמן|הזמיני|הזמינו|להזמין|=רכישה|=מכירה|=משיכה|=תרומה|=פרסום|=החלף|=החלפה|=השבת|=איפוס|=אפס|=בצע|=ביצוע|=קבל|שתף|שתפי|שתפו|שיתוף|לשתף|השב|השיבו|" +
            "הגב|הגיבו|להגיב|צייץ|צייצו|התקן|התקיני|התקינו|להתקין|התקנה|התקנת|אפשר|אפשרו|לאפשר|הרשה|הרשי|הרשו|להרשות|התר|הענק|הענקת|מתן גישה|מתן הרשאה|=תשלום|אשר|" +
            "אשרי|כן אשר|קבל הכול|קבל הכל|קבל את|קבל תנאים|קבל והמשך|קבלת כל|קבלת הכול|אני מסכים|אני מסכימה|מסכים|מסכימה|מסכימים|הסכמה|הגש|הגישו|להגיש|הגשה|הגשת|" +
            "אתחל|אתחול|לאתחל|פרמט|פרמוט|איפוס הגדרות|הרץ|הרצה|אשפה|הירשם כמנוי|הרשמה כמנוי|הצטרף עכשיו|הצטרפו עכשיו|מאשר|מאשרת|מאשרים|שגר|אשרו|=העברה|=העבר|=קבע|" +
            "תשלום ב-|=שדרג|=שדרוג|=הורד והתקן|צור מודעה|פרסם|=תן הרשאה|=אישור גישה|=קבלת הכל|=להזמנה|=לקנייה|=העברה בנקאית|=הירשם|=הרשמה|=הרשם|=תגובה|" +
            "=התעלם משינויים"
        ),
        "th" to Pair(
            "ออกจากบัญชี|ฉันยอมรับ|ลบ|กดส่ง|และส่ง|แล้วส่ง|ยืนยันการ|ยืนยันคำสั่งซื้อ|ทำการสั่งซื้อ|สั่งซื้อสินค้า|สั่งซื้อเลย|สั่งซื้อทันที|สั่งซื้อตอนนี้|" +
            "ซื้อเลย|ซื้อทันที|ซื้อตอนนี้|ซื้อสินค้า|ดำเนินการชำระเงิน|ไปชำระเงิน|ไปที่การชำระเงิน|ทำการชำระเงิน|ชำระเงินทันที|ชำระเงินตอนนี้|จ่ายเลย|จ่ายทันที|" +
            "จ่ายตอนนี้|และจ่ายเงิน|และชำระเงิน|โอนเงินทันที|โอนเงินตอนนี้|ทำการโอน|จองเลย|จองทันที|จองตอนนี้|ทำการจอง|ถอนเงิน|ถอนการติดตั้ง|ล้างถัง|ล้างข้อมูล|" +
            "ล้างทั้งหมด|ล้างประวัติ|ย้ายไปถังขยะ|ย้ายไปที่ถังขยะ|ย้ายไปยังถังขยะ|ย้ายไปถังรีไซเคิล|ย้ายไปที่ถังรีไซเคิล|ย้ายไปยังถังรีไซเคิล|ทิ้งฉบับร่าง|" +
            "ทิ้งการเปลี่ยนแปลง|ละทิ้ง|ไม่บันทึก|ไม่ต้องบันทึก|โดยไม่บันทึก|เขียนทับ|แทนที่ทั้งหมด|แทนที่ไฟล์|ออกจากระบบ|ลงชื่อออก|ล็อกเอาต์|ล็อกเอาท์|ล็อคเอาท์|" +
            "ปิดเครื่อง|ปิดใช้งาน|ปิดการใช้งาน|ปิดบัญชี|คืนค่าโรงงาน|อนุมัติ|ยกเลิกคำสั่งซื้อ|ยกเลิกการสั่งซื้อ|ยกเลิกการจอง|ยกเลิกบัญชี|ยกเลิกแพ็กเกจ|ยกเลิกแผน|" +
            "เพื่อส่ง|วางคำสั่งซื้อ|ยกเลิกการส่ง|ล้างแชท|ล้างแชต|ล้างแคช|ทิ้งร่าง|และรีสตาร์ท|และรีสตาร์ต|และติดตั้ง|ยกเลิกออเดอร์|ยกเลิกออร์เดอร์|" +
            "ยกเลิกการเดินทาง|ยกเลิกเที่ยว|ได้รับสินค้าแล้ว|เริ่มถ่ายทอดสด|เริ่มไลฟ์|อัปเกรดเลย|อัปเกรดตอนนี้|เริ่มทดลองใช้|เซ็นชื่อ|ลบบัญชี|=ลบ|ลบทั้งหมด|ลบถาวร|" +
            "ลบรายการ|ลบไฟล์|ลบโพสต์|ลบข้อความ|ยกเลิกการสมัคร|ยกเลิกสมาชิก|เลิกรับข่าวสาร|ยกเลิกการรับข่าวสาร|ยกเลิกรับข่าวสาร|ยกเลิกการรับอีเมล|ยืนยันอีเมล|" +
            "ยืนยันบัญชี",
            "=ยอมรับ|ส่ง|ยืนยัน|ใช่ ส่ง|สั่งซื้อ|สั่งเลย|สั่งอาหาร|ซื้อ|ชำระ|จ่าย|โอน|เติมเงิน|ฝากเงิน|เช่า|=จอง|จองห้อง|จองที่นั่ง|จองตั๋ว|จองโต๊ะ|=ขาย|ขายเลย|" +
            "ขายทันที|ขายตอนนี้|ขายทั้งหมด|บริจาค|ประมูล|เสนอราคา|วางเดิมพัน|เดิมพัน|=โพสต์|=โพสท์|โพสต์เลย|โพสต์ตอนนี้|โพสต์ข้อความ|โพสต์ความคิดเห็น|ทวีต|รีทวีต|" +
            "รีโพสต์|เผยแพร่|แชร์|แบ่งปัน|ตอบกลับ|รีสตาร์ท|รีสตาร์ต|เริ่มระบบใหม่|เริ่มการทำงานใหม่|เริ่มเครื่องใหม่|รีเซ็ต|คืนค่า|=ติดตั้ง|ติดตั้งเลย|" +
            "ติดตั้งทันที|ติดตั้งตอนนี้|ติดตั้งเดี๋ยวนี้|ติดตั้งและ|ติดตั้งแอป|ติดตั้งโปรแกรม|ติดตั้งส่วนขยาย|ติดตั้งการอัปเดต|ติดตั้งอัปเดต|อนุญาต|ให้สิทธิ์|" +
            "ให้การอนุญาต|มอบสิทธิ์|ฟอร์แมต|ฟอร์แม็ต|จัดรูปแบบไดรฟ์|จัดรูปแบบดิสก์|เรียกใช้|=ทิ้ง|=แทนที่|สมัครสมาชิก|=สมัคร|สมัครเลย|สมัครใช้|ยอมรับทั้งหมด|" +
            "ยอมรับและ|ยอมรับเงื่อนไข|ยอมรับข้อตกลง|ยอมรับข้อกำหนด|สั่งสินค้า|ยื่นแบบ|ยื่นคำขอ|ยื่นคำร้อง|ยื่นภาษี|ยื่นใบสมัคร|=เช็คเอาท์|=เช็คเอาต์|=สแกนจ่าย|" +
            "=กู้เงิน|ขอสินเชื่อ|ลงทุนเลย|=ล้าง|นำออก|เอาออก|=กำจัด|=ลงประกาศ|=ประกาศขาย|ยอมรับคุกกี้|=ทดลองใช้ฟรี|ต่ออายุ|ให้ทิป|=โทร|โทรเลย|โทรออก|=วิดีโอคอล|" +
            "=แลกคะแนน|แลกเลย|=เรียกรถ|ลงนาม|ขอคืนเงิน|=ไปที่หน้าชำระเงิน|=เห็นด้วย|=สมัครรับข้อมูล|=ยื่น|=ตอบ|=เทถังขยะ"
        )
    )
}
