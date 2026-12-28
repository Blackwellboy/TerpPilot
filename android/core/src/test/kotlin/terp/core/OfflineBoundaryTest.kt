package terp.core
import org.junit.Assert.*
import org.junit.Test

class OfflineBoundaryTest {
    private fun read(q: String, apps: List<AppInfo> = emptyList()) = Reflexes.read(q, null, apps)
    @Test fun recurringAlarmIsNotOneOrdinaryAlarm() {
        for (s in listOf("biweekly","fortnightly","recurring","hourly","nightly","annually","quarterly","repeating","biannually","everyday")) {
            assertNull(s, read("set an alarm for 7 am for $s"))
            assertNull(s, read("set a timer for ten minutes for $s"))
        }
    }
    @Test fun preserveNamedLabels() {
        for (s in listOf("biweekly","fortnightly","recurring","work","pasta")) {
            assertEquals(s,(read("set an alarm for 7 am named $s") as Move.Do).steps.single().string("for"))
            assertEquals(s,(read("set a timer for ten minutes called $s") as Move.Do).steps.single().string("for"))
        }
        assertEquals("pasta",(read("set a ten minute timer for pasta") as Move.Do).steps.single().string("for"))
        assertEquals("work",(read("set an alarm for 7 am for work") as Move.Do).steps.single().string("for"))
    }
    @Test fun launchingAnAbsentPackageIsNotBrowsing() {
        for (id in listOf("net.fake.notes","io.example.player","dev.example.chat","me.example.editor")) {
            assertNull(id, read("launch $id"))
            assertNull(id, read("launch $id",listOf(AppInfo("Notes","com.example.notes"))))
            assertEquals("open",(read("launch $id",listOf(AppInfo("Notebook",id))) as Move.Do).steps.single().act)
        }
    }
    @Test fun explicitSitesStillOpen() {
        for (url in listOf("open net.example.org","go to example.net","open https://net.example.org","launch https://net.example.org","open example dot com","launch example.org"))
            assertEquals(url,"go",(read(url) as Move.Do).steps.single().act)
    }
}
