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
}
