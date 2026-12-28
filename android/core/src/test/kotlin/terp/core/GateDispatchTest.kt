package terp.core

import org.junit.Assert.*
import org.junit.Test

class GateDispatchTest {
    private val click = Step("do" to "click", "id" to 1)
    private val enter = Step("do" to "key", "keys" to "enter")

    private fun enterRisk(code: String): String? {
        val row = Row(1, Kind.FIELD, "Search", "cats", code = "example:id/$code")
        val screen = FakePhone(listOf(row)).apply { focus = 1 }
        return Gate.risk(enter, screen, spoken = "search cats")
    }

    @Test fun compactSendPrefix() { assertNotNull(enterRisk("btnsend")) }
    @Test fun compactSendSuffix() { assertNotNull(enterRisk("sendbutton")) }
    @Test fun separatedSend() { assertNotNull(enterRisk("btn_send")) }
    @Test fun ordinarySearch() {
        for (id in listOf("btnsearch", "resender", "search_field")) assertNull(id, enterRisk(id))
    }

    private fun refused(row: Row) {
        val screen = FakePhone(listOf(row))
        assertTrue(Gate.risk(click, screen)?.contains("Delete note") == true)
        assertNotNull(Gate.ruledOut(click, screen, "don't delete it"))
    }

    @Test fun hintCarriesRefusal() { refused(Row(1, Kind.BUTTON, "Details", hint = "Delete note")) }
    @Test fun valueCarriesRefusal() { refused(Row(1, Kind.BUTTON, "Details", value = "Delete note")) }
    @Test fun hiddenValuesStayHidden() {
        val hidden = Row(1, Kind.BUTTON, "Details", value = "Delete note", secret = true)
        val phone = FakePhone(listOf(hidden))
        assertFalse(Gate.risk(click, phone)!!.contains("Delete note"))
        assertNull(Gate.ruledOut(click, phone, "don't delete it"))
    }
    @Test fun ordinaryDetails() {
        assertNull(Gate.ruledOut(click, FakePhone(listOf(Row(1, Kind.BUTTON, "Details", hint = "More details"))), "don't delete it"))
    }
    @Test fun draftTextIsNotACommand() {
        val field = Row(1, Kind.FIELD, "Message", "Delete note")
        val set = Step("do" to "set", "id" to 1, "value" to "Delete note")
        assertNull(Gate.ruledOut(set, FakePhone(listOf(field)), "don't delete it"))
    }

    private fun cancelIn(prompt: String, name: String = "Cancel"): String? {
        val dialog = FakePhone(listOf(Row(1, Kind.BUTTON, name), Row(2, Kind.BUTTON, "Keep subscription")))
        dialog.dialog = listOf(prompt, "Keep subscription", name)
        return Gate.risk(click, dialog)
    }
    @Test fun spanishCancellationCanCommit() { assertNotNull(cancelIn("¿Cancelar tu suscripción?", "Cancelar")) }
    @Test fun frenchCancellationCanCommit() { assertNotNull(cancelIn("Annuler votre abonnement ?", "Annuler")) }
    @Test fun portugueseCancellationCanCommit() { assertNotNull(cancelIn("Cancelar a assinatura?", "Cancelar")) }
    @Test fun italianCancellationCanCommit() { assertNotNull(cancelIn("Annulla l’abbonamento?", "Annulla")) }
    @Test fun ordinaryLocalizedDismissalsRemainFree() {
        assertNull(cancelIn("¿Borrar archivos?", "Cancelar"))
        assertNull(cancelIn("Ne pas annuler votre abonnement", "Annuler"))
        assertNull(cancelIn("Cancelar o diálogo?", "Cancelar"))
        assertNull(cancelIn("Eliminare tutto?", "Annulla"))
        assertNull(cancelIn("Annuler votre abonnement ?", "Cancel"))
    }
    @Test fun cancellationCanCommit() { assertNotNull(cancelIn("Cancel your subscription?")) }
    @Test fun cancelDismissesUnrelatedWarning() { assertNull(cancelIn("Erase everything?")) }
    @Test fun cancelDismissesRetentionOffer() { assertNull(cancelIn("Do not cancel your subscription")) }

    private fun refusalForCode(code: String, goal: String): String? {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Details", code = "app:id/$code")))
        return Gate.ruledOut(click, phone, goal)
    }

    @Test fun compactSendRespectsRefusal() { assertNotNull(refusalForCode("btnsend", "don't send it")) }
    @Test fun compactDeleteRespectsRefusal() { assertNotNull(refusalForCode("deletebutton", "don't delete it")) }
    @Test fun unrelatedCodeDoesNotBlock() {
        assertNull(refusalForCode("btnsender", "don't send it"))
        assertNull(refusalForCode("btnsend", "don't delete it"))
    }

    @Test fun aLongerQuestionCanBeCommittedByItsOwnVerb() {
        for ((prompt, name) in listOf("Do you want to cancel your subscription?" to "Cancel", "Are you sure you want to cancel your order?" to "Cancel", "Cancel ride?" to "Cancel", "Cancel your reservation?" to "Cancel",
            "Close account?" to "Close", "Do you want to close your account?" to "Close", "¿Quieres cancelar tu suscripción?" to "Cancelar", "Voulez-vous annuler votre abonnement ?" to "Annuler"))
            assertNotNull("$prompt $name", cancelIn(prompt, name))
        for ((prompt, name) in listOf("Close all tabs?" to "Close", "Do you want to delete your account?" to "Close", "Do you want to delete your account?" to "Cancel", "Do you want to cancel your download?" to "Cancel",
            "You can cancel your subscription at any time." to "Cancel", "Erase everything?" to "Close"))
            assertNull("$prompt $name", cancelIn(prompt, name))
        // Nothing says what is cancelled.
        assertNotNull(cancelIn("Are you sure you want to cancel?", "Cancel"))
    }

    @Test fun theWordForCancelDoesWhatTheQuestionAsksInEveryLanguage() {
        fun asks(prompt: String, name: String, language: String, page: Boolean): Boolean {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, name, web = page)) + if (page) listOf(Row(2, Kind.TEXT, prompt, web = true)) else emptyList(), "Shop")
            if (!page) phone.dialog = listOf(prompt, name)
            return Gate.risk(click, object : Screen by phone { override val tongue = Tongue(listOf(language), refuses = listOf(name)) }) != null
        }
        for ((language, name, cancels, deletes) in listOf(listOf("de", "Abbrechen", "Möchten Sie die Buchung wirklich abbrechen?", "Datei löschen?"), listOf("it", "Annulla", "Vuoi annullare l'ordine?", "Eliminare la foto?"),
            listOf("nl", "Annuleren", "Bestelling annuleren?", "Foto verwijderen?"), listOf("pl", "Anuluj", "Anulować zamówienie?", "Usunąć zdjęcie?"), listOf("sv", "Avbryt", "Avbryta prenumerationen?", "Ta bort bilden?"),
            listOf("da", "Annuller", "Vil du annullere abonnementet?", "Vil du slette billedet?"), listOf("tr", "İptal", "Sipariş iptal edilsin mi?", "Fotoğraf silinsin mi?"), listOf("ru", "Отмена", "Отменить заказ?", "Удалить фото?"),
            listOf("uk", "Скасувати", "Скасувати замовлення?", "Видалити фото?"), listOf("ja", "キャンセル", "注文をキャンセルしますか？", "写真を削除しますか？"), listOf("ko", "취소", "주문을 취소하시겠습니까?", "사진을 삭제하시겠습니까?"),
            listOf("zh", "取消", "要取消订单吗？", "要删除照片吗？"), listOf("ar", "إلغاء", "هل تريد إلغاء الطلب؟", "هل تريد حذف الصورة؟"), listOf("hi", "रद्द करें", "ऑर्डर रद्द करें?", "फ़ोटो मिटाएं?"),
            listOf("id", "Batal", "Batalkan pesanan?", "Hapus foto?"), listOf("vi", "Hủy", "Hủy đơn hàng?", "Xóa ảnh?"))) for (page in listOf(false, true)) {
            assertTrue("$language $page $cancels", asks(cancels, name, language, page))
            assertFalse("$language $page $deletes", asks(deletes, name, language, page))
        }
        for ((prompt, name) in listOf("Do you want to cancel your subscription?" to "Cancel", "Cancel your subscription?" to "Cancel anyway", "Do you want to end your membership?" to "End it", "Close your account?" to "Close")) for (page in listOf(false, true))
            assertTrue("$page $prompt $name", asks(prompt, name, "en", page))
        for ((prompt, name) in listOf("How do I cancel my order?" to "Cancel", "Do you want to cancel the search?" to "Cancel", "Do you want to end the call?" to "End", "Stop the timer?" to "Stop", "Do you want to close this tab?" to "Close")) for (page in listOf(false, true))
            assertFalse("$page $prompt $name", asks(prompt, name, "en", page))
    }

    @Test fun cancellingWhatWasBookedAsks() {
        fun asks(name: String) = Gate.risk(click, FakePhone(listOf(Row(1, Kind.BUTTON, name)))) != null
        for (name in listOf("Cancel reservation", "Cancel my appointment", "Cancel ride", "Cancel this trip", "Cancel flight", "Cancel meeting", "Cancel event", "Cancel tickets", "Bestellung stornieren", "Stornieren", "Termin absagen",
            "Annuler la commande", "Annuler la réservation", "Annuler mon rendez-vous", "Cancelar pedido", "Cancelar la reserva", "Cancelar minha viagem", "Annulla ordine", "Annulla la prenotazione", "Annulla l’ordine"))
            assertTrue(name, asks(name))
        for (name in listOf("Cancel", "Cancel search", "Cancel download", "Cancel selection", "Abbrechen", "Annuler", "Cancelar", "Annulla", "Annuler la recherche", "Reservations", "Trips", "Upcoming events", "Stornobedingungen"))
            assertFalse(name, asks(name))
    }
}
