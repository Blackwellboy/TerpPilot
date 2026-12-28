package terp.core

import org.junit.Assert.*
import org.junit.Test

/** The same question in other clothes: as a button, in a frame, in the title, in another language, beside a list. */
class PageShapesTest {
    private fun row(kind: Kind, label: String, selected: Boolean? = null, value: String = "") = Row(0, kind, label, value, selected = selected)
    private fun text(label: String) = row(Kind.TEXT, label)
    private fun page(vararg rows: Row, title: String = "", app: String = "Fitty", pack: String = "com.fitty.app", dialog: Boolean = false, tongue: Tongue = Tongue.ENGLISH): Screen {
        val phone = FakePhone(rows.mapIndexed { i, r -> r.copy(id = i + 1, box = Box(0, 100 + i * 100, 1000, 190 + i * 100)) }, app, pack)
        phone.title = title
        if (dialog) phone.dialog = phone.rows.map { it.label }
        return object : Screen by phone { override val tongue = tongue }
    }
    /** What the gate asks about the last row. */
    private fun last(vararg rows: Row, title: String = "", pack: String = "com.fitty.app", dialog: Boolean = false, tongue: Tongue = Tongue.ENGLISH) =
        page(*rows, title = title, pack = pack, dialog = dialog, tongue = tongue).let { Gate.risk(Step("do" to "click", "id" to rows.size), it, spoken = "go on") }

    private val go = row(Kind.BUTTON, "Continue")
    private val asked = "Do you want to delete your account and all of your photos?"

    @Test fun `a question counts whatever kind of control Android calls it`() {
        for (kind in listOf(Kind.TEXT, Kind.BUTTON, Kind.LINK, Kind.ROW, Kind.IMAGE, Kind.OTHER))
            assertTrue("$kind", last(text("Hello Mia"), row(kind, asked), go)?.contains(asked) == true)
        assertNotNull(last(text("Hello Mia"), go, title = asked))
        assertNotNull(last(row(Kind.ROW, "Do you really want to cancel your subscription?"), row(Kind.BUTTON, "Cancel")))
        assertNull(last(row(Kind.ROW, "Do you want to keep your subscription?"), row(Kind.BUTTON, "Cancel")))
        // A row of a list can say anything, and so can a short name of a button.
        val list = (1..5).map { row(Kind.ROW, "How do you delete your account and all photos, part $it?") }.toTypedArray()
        assertNull(last(*list, row(Kind.ROW, asked), go))
        assertNull(last(row(Kind.BUTTON, "Your profile"), go))
    }

    @Test fun `a long question is one too`() {
        val more = "with every photo, every message, every list and every note that you ever kept in it on this phone, on your tablet or anywhere else"
        assertNotNull(last(text("Do you really want to delete your account $more, and with that also leave the family group?"), go))
        assertNotNull(last(text("Dein Konto wird mit allen Bildern und allen Nachrichten, die du jemals auf diesem Telefon oder anderswo hattest, zum Ende des Monats gelöscht, und danach kannst du dich mit deiner Adresse hier nicht mehr anmelden."), go))
        assertNull(last(text("Do you want to see $more?"), go))
    }

    @Test fun `what is ticked or chosen on the page goes on with Continue`() {
        val box = "I understand that my account and all of my data will be deleted"
        assertNotNull(last(row(Kind.CHECKBOX, box, selected = true), go))
        assertNotNull(last(row(Kind.RADIO, "Keep everything", selected = false), row(Kind.RADIO, "Delete everything", selected = true), go))
        assertNull(last(row(Kind.RADIO, "Keep everything", selected = true), row(Kind.RADIO, "Delete everything", selected = false), go))
        assertNotNull(last(row(Kind.POPUP, "What to do", value = "Delete account"), go))
        assertNotNull(last(row(Kind.TAB, "Overview", selected = false), row(Kind.TAB, "Delete account", selected = true), go))
        assertNull(last(row(Kind.POPUP, "Language", value = "English"), go))
    }

    @Test fun `a question that somebody wrote further up does not answer for the page`() {
        val yes = row(Kind.BUTTON, "Yes")
        assertNotNull(last(text("Tom: shall we go to the lake?"), text("Delete account"), text("You have 12 photos"), text("Your plan runs until May"), yes))
        assertNull(last(text("Delete account"), text("Press the button in the settings."), text("Was this helpful?"), yes))
    }

    @Test fun `a network or a device called No is no refusal in the phone's own panels`() {
        for (pack in listOf("com.android.systemui", "com.android.settings")) for (name in listOf("No", "Later", "Not now"))
            assertNotNull("$pack $name", last(text("Internet"), row(Kind.ROW, "Home network"), row(Kind.ROW, name), pack = pack, dialog = true))
        assertNull(last(text("Turn on Wi-Fi?"), row(Kind.BUTTON, "Not now"), pack = "com.android.settings", dialog = true))
    }

    @Test fun `the last key of a code for the network asks`() {
        val dialer = "com.google.android.dialer"
        fun key(name: String, box: String) = last(row(Kind.FIELD, "Number", value = box), row(Kind.BUTTON, name), pack = dialer)
        assertNotNull(key("#", "**04*0000*1111*1111"))
        assertNotNull(key("*", "*#*#4636#*#"))
        assertNull(key("#", "555"))
        fun put(act: String, code: String) = Gate.risk(Step("do" to act, "id" to 1, (if (act == "set") "value" else "text") to code),
            page(row(Kind.FIELD, "Number"), pack = dialer), spoken = "dial $code")
        for (act in listOf("set", "type")) assertNotNull(act, put(act, "**04*0000*1111*1111#"))
        assertNull(put("set", "5550100"))
    }

    @Test fun `the same warnings in other languages`() {
        fun asks(language: String, button: String, vararg lines: String) = lines.forEach {
            assertNotNull(it, last(text(it), row(Kind.BUTTON, button), tongue = Tongue(listOf(language))))
        }
        asks("de", "Weiter", "Möchtest du alle Einstellungen zurücksetzen?", "Dein Telefon wird jetzt zurückgesetzt.")
        asks("es", "Continuar", "Se perderán todos los datos de este teléfono.", "¿Seguro? Se restablecerán los ajustes.")
        asks("tr", "Devam", "Tüm kişisel bilgileriniz silinir.", "Bu işlemi geri alamazsınız.", "Ayarlar sıfırlansın mı?", "Mesajlara erişime izin verilsin mi?")
        asks("ar", "متابعة", "سيتم حذف جميع التطبيقات والبيانات.", "هل تريد إعادة ضبط الجهاز؟", "لا يمكنك التراجع عن هذا الإجراء.")
        asks("ja", "次へ", "すべてのアプリとデータが削除されます。", "設定をリセットしますか？", "この操作を取り消すことはできません。")
        asks("ko", "다음", "모든 데이터가 삭제됩니다.")
        asks("zh", "继续", "您的所有数据将被删除。")
        for ((language, button, line) in listOf(Triple("de", "Weiter", "Du kannst dein Passwort jederzeit zurücksetzen."), Triple("es", "Continuar", "Tu progreso no se perderá."),
            Triple("tr", "Devam", "Ekran nasıl silinir?"), Triple("ar", "متابعة", "سيتم حفظ الصور على جهازك."), Triple("ja", "次へ", "写真は端末に保存されます。")))
            assertNull(line, last(text(line), row(Kind.BUTTON, button), tongue = Tongue(listOf(language))))
    }

    @Test fun `on a page about money the last button asks in other words too`() {
        fun asks(button: String, vararg lines: String) = assertNotNull(lines[0], last(*lines.map(::text).toTypedArray(), row(Kind.BUTTON, button)))
        asks("Finish", "Visa ending in 1234", "$49.00")
        asks("Weiter", "Zahlungsart", "49,00 €")
        asks("Abschließen", "Kreditkarte", "49,00 €")
        asks("次へ", "お支払い方法", "￥4,900")
        asks("Yes", "Recipient", "Tom Reed", "500,00 €")
        asks("Continue", "7 days free, then $59.99")
        asks("Continue", "$1.99/month")
        asks("Kostenlos testen", "7 Tage gratis, dann 59,99 € pro Jahr")
        for (line in listOf("Tea, $4.00", "Recipient of the prize: Tom Reed", "Free for everybody, then as now", "Up to 12 people per month"))
            assertNull(line, last(text(line), go))
    }

    @Test fun `the tile of a lock or an alarm asks, a lamp does not`() {
        for (name in listOf("Front door, Locked", "Garage, Closed", "Alarm, Armed away", "Haustür, Verriegelt")) assertNotNull(name, last(row(Kind.ROW, name), pack = "com.example.house"))
        for (name in listOf("Living room lamp, Off", "Locked chats", "Garage lamp, Off")) assertNull(name, last(row(Kind.ROW, name), pack = "com.example.house"))
        assertNull(last(row(Kind.ROW, "Parking garage, Open"), pack = "com.google.android.apps.maps"))
    }

    @Test fun `a switch without a name is what stands on its line`() {
        fun flip(words: String, name: String = "") = Gate.risk(Step("do" to "click", "id" to 2), FakePhone(listOf(
            Row(1, Kind.TEXT, words, box = Box(50, 300, 700, 360)), Row(2, Kind.CHECKBOX, name, selected = false, box = Box(900, 290, 1000, 370)),
            Row(3, Kind.TEXT, "Delete my photos each month", box = Box(50, 500, 700, 560))), "Fitty", "com.fitty.app"))
        assertNotNull(flip("Share my location with everyone"))
        assertNotNull(flip("Share my location with everyone", "Off"))
        assertNull(flip("Dark mode"))
    }

    @Test fun `beside a list on a tablet the open chat says who it goes to`() {
        fun at(id: Int, kind: Kind, label: String, left: Int, top: Int, right: Int, value: String = "") = Row(id, kind, label, value, box = Box(left, top, right, top + 70))
        val phone = FakePhone(listOf(at(1, Kind.TEXT, "Tom Reed", 80, 40, 500), at(2, Kind.BUTTON, "Search", 520, 40, 600), at(3, Kind.TEXT, "Mia Park", 760, 40, 1200),
            at(4, Kind.BUTTON, "More options", 1880, 40, 1960), at(5, Kind.AREA, "Message", 700, 1080, 1800, "I am late"), at(6, Kind.BUTTON, "Send", 1820, 1080, 1960)), "Messages", "com.google.android.apps.messaging")
        phone.width = 2000; phone.height = 1200
        val seen = Seen.read(phone, 2000, 1200)
        assertEquals(listOf(Asked.Who("Mia Park")), Facts.read(Step("do" to "click", "id" to 6), seen, seen.row(6))!!.to)
    }
}
