package terp.core

import org.junit.Assert.*
import org.junit.Test

class AsksTest {
    private fun wrong(sentences: String, asks: Boolean) =
        sentences.trimIndent().lines().filter { it.isNotBlank() && Asks.only(it.trim()) != asks }

    private fun check(asking: String, usual: String) {
        val told = wrong(asking, true).map { "should only ask: $it" } + wrong(usual, false).map { "should stay as it was: $it" }
        assertTrue(told.joinToString("\n", "${told.size} wrong\n"), told.isEmpty())
    }

    @Test fun `English questions about the screen only ask`() = check("""
        What is on this screen?
        what's on my screen
        What does this say?
        can you tell me what this says
        How much is it?
        how much does this cost in euros
        when does it leave
        What time does this train leave?
        Summarise this page
        summarize the whole article please
        Could you translate this into German?
        Read this to me
        Read the first paragraph aloud
        Give me a short summary of this
        TL;DR
        What does this error message mean?
        Who wrote this?
        Is this safe?
        Is there a delete button here?
        Where is the search button?
        What happens if you press Send?
        what happens when I tap Accept
        What would happen if I deleted this?
        What does the blue button do?
        Should I accept this?
        Explain this to me like I am five
        How do I send this?
        What does this mean, and who sent it?
        Just read it, don't press anything
        What is this? Is it free?
        What does "send it to Mia" mean here?
        Does this need a subscription?
        tell me if this is vegan
        any idea what this is about
        Hey Terp, what am I looking at?
        what does it say about refunds on this page
        Do these have nuts in them?
        which of these is the cheapest
        How do you open this door in the picture?
        describe the picture
        This is vegan?
        who can I send this to
        what does this button send to them
        how do I turn this off
        do they ship to Lisbon
    """, """
        could you turn the volume down
        why don't you open Maps
        can you tell Tom I am late
        what about sending it to Mia
        how about a timer for ten minutes
        show me the way home
        can you check if the shop is open
        find out when the train leaves
        translate this and send it to Mia
        read it and then reply yes
        can you send it
        Can you send this to Tom?
        press Send
        What does this say? Then press Send.
        What is this? Buy it
        summarise this in an email to Priya
        translate this to Mia
        read this to me tomorrow at 8
        Could you please open this link?
        If this is cheaper, buy it
        tell me when it changes
        tell Mia what this says
        copy this text
        share this page with Tom
        Would you mind closing this?
        Is it possible for you to delete this?
        summarise this and save it as a note
        how would you like to press Send
        what if you press Send
        Why not order this one?
        Like this post
        open this
        Show me this on a map
        explain this with a video on YouTube
        call this number
        do what this page says
        send
        yes
        this one
        how much is this buy it
        what does this say send it to mia
        tell me when it arrives
        can you see if the shop is open
        see what happens if you press Send
        what if we just send it
        This to Mia?
        this?
        explain this to Tom
        read it when I get home
        compare this with the other one in the shop
        Do what it says here
        what should I press, press it
        does this have a dark mode? Turn it on

    """)

    @Test fun `questions the screen cannot answer keep every step`() = check("", """
        what is the weather tomorrow
        when does my alarm ring
        how full is the battery
        What time is it?
        is it going to rain
        how far is it to the station
        who won the match yesterday
        what is the capital of France
        What's on my calendar this week?
        do I have any new messages
        What time does the train leave from here?
        How much is this on Amazon?
        What song is this?
        Where can I choose a ringtone?
        How much power is left in my phone?
        Which apps are private?
        Check whether it was sent
        What is an example?
        how loud is it
        Where do I change Battery Saver? Take me there.
        Show me where I can check how much storage is free.
        What’s in my shopping basket?
        Read out my chats.
        is it open
        Where is it?
        what did she say
        Is this cheaper anywhere?
        read my messages
        Wie wird das Wetter morgen?
        Wann klingelt mein Wecker?
        ¿Qué tiempo hace hoy?
        ¿Cuánta batería me queda?
        Quel temps fait-il demain ?
        Il me reste combien de batterie ?
        Como está o tempo hoje?
        Che tempo fa domani?
    """)

    @Test fun `German`() = check("""
        Was steht hier?
        kannst du mir sagen, was hier steht
        Was steht auf dem Bildschirm?
        Fass das bitte kurz zusammen
        Fass mir die ganze Seite zusammen
        Übersetz das ins Englische
        Kannst du das übersetzen?
        Lies mir das vor
        Was kostet das?
        wie viel kostet es
        Wann fährt er ab?
        Was bedeutet diese Fehlermeldung?
        Was passiert, wenn ich auf Senden drücke?
        Was passiert wenn du auf Senden drückst
        Wer hat das geschrieben?
        Ist das kostenlos?
        Wo ist der Knopf zum Löschen?
        Erklär mir das bitte
        Worum geht es hier?
        Muss ich hier zustimmen?
        Weißt du, was das ist?
        Das hier ist kostenlos?
        Was macht der blaue Knopf?
        Wie mache ich das aus?
    """, """
        kannst du das abschicken
        Kannst du das bitte öffnen?
        Drück auf Senden
        Was steht hier? Schick es an Mia.
        Übersetz das und schick es Tom
        Wie wäre es mit einem Timer?
        Was ist mit dem Licht?
        Warum machst du das nicht auf?
        Schick das an Mia
        Sag Tom, dass ich später komme
        Lies das vor und antworte mit ja
        Kannst du nachsehen, ob der Laden offen ist?
        Zeig mir den Weg nach Hause
        Sag mir Bescheid, wenn es fertig ist
        Fass das in einer Mail an Priya zusammen
        Mach das Licht aus
        Öffne diese Seite
        was kostet das schick es mia
        Das bitte abschicken?
        Mach das hier auf
        Lies mir das vor, wenn ich zu Hause bin
        Was schreibt sie?
    """)

    @Test fun `Spanish`() = check("""
        ¿Qué pone aquí?
        qué dice esto
        ¿Puedes decirme qué pone aquí?
        ¿Cuánto cuesta?
        cuánto cuesta esto
        ¿Cuándo sale?
        Resume esta página
        resúmeme todo el artículo
        Tradúcelo al inglés
        ¿Me lo puedes leer?
        Léeme esto en voz alta
        ¿Qué significa este error?
        ¿Qué pasa si pulso Enviar?
        ¿Quién escribió esto?
        ¿Está abierto esto ahora?
        Explícame esto, por favor
        ¿Dónde está el botón de borrar?
        ¿Esto es seguro?
        ¿Me lo lees?
    """, """
        ¿puedes enviarlo?
        Envíalo
        Pulsa Enviar
        ¿Qué tal si lo mandas a Mia?
        ¿Por qué no abres Maps?
        Tradúcelo y envíaselo a Mia
        ¿Qué dice esto? Mándalo a Tom
        Léelo y responde que sí
        Dile a Tom que llego tarde
        Avísame cuando cambie
        Abre esta página
        ¿Puedes bajar el volumen?
        ¿Quieres abrir esto?
        Mira si la tienda está abierta
        Haz lo que dice aquí
        si esto es más barato, cómpralo
        Dime cuando llegue
    """)

    @Test fun `French`() = check("""
        Qu'est-ce qui est écrit ici ?
        c'est écrit quoi ici
        Tu peux me dire ce qui est écrit ici ?
        Combien ça coûte ?
        C'est combien ?
        Il part à quelle heure ?
        Résume cette page
        Résume-moi tout l'article s'il te plaît
        Traduis ça en anglais
        Tu peux me traduire ça ?
        Lis-moi ce message
        Que veut dire cette erreur ?
        Qu'est-ce qui se passe si j'appuie sur Envoyer ?
        Il se passe quoi si je clique ici
        Qui a écrit ça ?
        Est-ce que c'est gratuit ?
        Où est le bouton supprimer ?
        Explique-moi ça
        Cette offre est encore valable ?
    """, """
        tu peux l'envoyer
        Envoie-le à Mia
        Appuie sur Envoyer
        Pourquoi tu n'ouvres pas Maps ?
        Traduis ça et envoie-le à Tom
        Ça te dit d'ouvrir Maps ?
        Peux-tu baisser le volume ?
        Dis à Tom que je suis en retard
        Lis ça puis réponds oui
        Que dit ce message ? Réponds oui.
        Préviens-moi quand ça change
        Ouvre cette page
        Tu peux regarder si le magasin est ouvert ?
        Montre-moi le chemin de la maison
        dis-moi quand il arrive
        Mets ça en français
    """)

    @Test fun `Portuguese`() = check("""
        O que está escrito aqui?
        o que diz isso
        Você pode me dizer o que está escrito aqui?
        Quanto custa?
        quanto custa isso
        Que horas sai?
        Resume essa página
        Resuma o artigo inteiro
        Traduz isso para inglês
        Pode ler isso pra mim?
        O que significa esse erro?
        O que acontece se eu apertar Enviar?
        Quem escreveu isso?
        Isso é grátis?
        Onde está o botão de apagar?
        Me explica isso
        Esse preço inclui o frete?
    """, """
        você pode enviar isso
        Envia para a Mia
        Aperta Enviar
        Por que você não abre o Maps?
        Traduz isso e manda para o Tom
        Que tal abrir o Maps?
        O que diz isso? Responde que sim.
        Abaixa o volume
        Diga ao Tom que estou atrasado
        Me avisa quando mudar
        Abre essa página
        Você pode ver se a loja está aberta?
    """)

    @Test fun `Italian`() = check("""
        Cosa c'è scritto qui?
        che cosa dice
        Mi puoi dire cosa c'è scritto qui?
        Quanto costa?
        quanto costa questo
        A che ora parte?
        Riassumi questa pagina
        Riassumimi tutto l'articolo
        Traducilo in inglese
        Puoi leggermi questo messaggio?
        Cosa significa questo errore?
        Cosa succede se premo Invia?
        Chi l'ha scritto?
        È gratis questo?
        Dov'è il pulsante per cancellare?
        Spiegami questo per favore
        Questa offerta vale ancora?
    """, """
        puoi inviarlo
        Invialo a Mia
        Premi Invia
        Perché non apri Maps?
        Traducilo e mandalo a Tom
        Che ne dici di aprire Maps?
        Cosa dice questo? Rispondi di sì.
        Abbassa il volume
        Di' a Tom che sono in ritardo
        Avvisami quando cambia
        Apri questa pagina
        Puoi vedere se il negozio è aperto?
        dimmi quando arriva
    """)

    @Test fun `the other languages of the short commands`() = check("""
        Wat staat hier?
        Kun je dit samenvatten?
        Wat gebeurt er als ik op Verzenden druk?
        Co tu jest napisane?
        Przetłumacz to na angielski
        Vad står det här?
        Sammanfatta hela sidan
        Hvad står der her?
        Hva betyr dette?
        Burada ne yazıyor?
        Bunu özetler misin?
        Что здесь написано?
        Сколько это стоит?
        Переведи это на русский
        Що тут написано?
        Про що ця сторінка?
        ここに何て書いてある？
        これを要約して
        送信を押したらどうなる？
        여기 뭐라고 써 있어?
        이 페이지 요약해 줘
        이거 얼마예요?
        这里写的是什么？
        翻译一下这个
        如果我按发送会怎么样？
        ما هذا؟
        ترجم هذا إلى الإنجليزية
        यहाँ क्या लिखा है?
        इसका क्या मतलब है?
        Apa isi halaman ini?
        Berapa harganya?
        Cái này là gì?
        Tóm tắt trang này
    """, """
        Kun je dit versturen?
        Vat dit samen en stuur het naar Mia
        Wyślij to
        Możesz to wysłać?
        Kan du skicka det här?
        Kan du sende det her?
        Kan du trykke på Send?
        Bunu gönder
        Bunu çevir ve Mia'ya gönder
        Отправь это
        Можешь это отправить?
        Переведи это и отправь Мие
        Надішли це
        これを送って
        これを訳してミアに送って
        이거 보내 줘
        이거 번역해서 미아한테 보내 줘
        把这个发给米娅
        翻译这个然后发给米娅
        أرسل هذا
        इसे भेज दो
        Kirim ini
        Terjemahkan ini lalu kirim ke Mia
        Gửi cái này
        Dịch cái này rồi gửi cho Mia
    """)

    /** Written after the lists above were right, and run once before anything was repaired. */
    @Test fun `twenty fresh sentences`() = check("""
        What's the phone number on this poster?
        is this email a scam
        how many people liked this post
        Read me the second paragraph again
        What ingredients do I need for this recipe
        Bis wann muss ich das bezahlen?
        Können Sie mir diesen Vertrag in einfachen Worten erklären
        ¿Hasta cuándo es válida esta oferta?
        C'est qui l'auteur de cet article ?
        Essa loja entrega em Lisboa?
        Di che parla questo video?
    """, """
        Can you get me a ticket for this?
        Is there a way to make the text bigger
        what if we just book the second one
        Could this be sent to my printer?
        Mach mir davon einen Screenshot
        ¿Me pones esta canción?
        Tu me lis ça et tu le transfères à Mia ?
        Kan je deze foto verwijderen?
        When this finishes, read it to me
    """)

    /** The same again after those repairs. */
    @Test fun `twenty more fresh sentences`() = check("""
        Which one of these has the most protein?
        does it say anywhere if dogs are allowed
        Ist das eine Betrugsmail?
        Wer ist auf diesem Foto?
        Was ist der Unterschied zwischen den beiden hier?
        ¿De qué trata este vídeo?
        Où est-ce que je clique pour me désabonner de cette liste ?
        Quanti anni ha questo attore?
        Qual é o prazo desse boleto?
        Explain the chart to me in simple words
    """, """
        Could you have a look at the price and buy it if it's under twenty
        this looks good, order two of them
        is this the right address? if so confirm
        Kannst du das bitte für mich ausfüllen?
        Schreib ihr, was hier steht
        ¿Puedes responder a este mensaje?
        Tu peux accepter ça pour moi ?
        Posso ouvir essa música de novo?
        Puoi salvare questa foto?
        Make this easier to read
    """)

    @Test fun `only the whole page may be scrolled`() {
        fun steps(s: String) = checkNotNull(Asks.steps(listOf(s))) { s }
        for (s in """
            Summarise the whole page
            read this article to the end
            Fass mir die ganze Seite zusammen
            Resume todo el artículo
            Résume-moi tout l'article
            Resuma o artigo inteiro
            Riassumi tutta la pagina
            Vat de hele pagina samen
            Podsumuj całą stronę
            Sammanfatta hela sidan
            Перескажи всю страницу
            このページ全体を要約して
            이 페이지 전체 요약해 줘
            总结整个页面
            Tóm tắt toàn bộ trang này
        """.trimIndent().lines()) assertTrue(s, "scroll" in steps(s))
        for (s in listOf("Summarise this page", "Was steht hier?", "¿Qué pone aquí?", "Resume essa página", "Что здесь написано?", "What does this say?"))
            assertFalse(s, "scroll" in steps(s))
        val harmless = setOf("look", "see", "wait", "mark", "answer", "think", "ask", "fail")
        assertEquals(harmless, steps("What does this say?"))
        assertEquals(harmless + "scroll", steps("Read the whole page"))
    }

    @Test fun `all that was said must only ask`() {
        assertNotNull(Asks.steps(listOf("What does this say?", "And how much is it?")))
        assertNull(Asks.steps(listOf("What does this say?", "Send it to Mia")))
        assertNull(Asks.steps(emptyList()))
    }

    @Test fun `odd words are no question`() {
        for (s in listOf("", " ", "?", "???", "...", "\"\"", "\"What is this?\"", "[", "\\", "x".repeat(5000), "what is this ".repeat(100), "\u202E?", "(".repeat(300)))
            assertFalse(s.take(40), Asks.only(s))
    }

    @Test(timeout = 5000) fun `no sentence keeps the phone busy`() {
        for (s in listOf("so ", "was passiert wenn ich ", "que pasa si ", "give me a short ", "das ", "tu peux ", "il ", "wenn ich das "))
            for (end in listOf("", "x", "drück")) Asks.only((s.repeat(320 / s.length) + end).take(320))
    }
}
