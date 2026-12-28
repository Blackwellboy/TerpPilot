package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.brains.AddressBrain

class AddressBrainTest {
    @Test fun `plain addresses stay inside the network`() {
        for (host in listOf("127.0.0.1", "127.55.1.2", "10.22.0.1", "172.16.0.1", "172.31.255.255",
            "192.168.3.1", "169.254.1.2", "100.64.0.1", "100.127.255.255", "localhost", "pc.LOCAL",
            "pc.net.ts.net", "[::1]", "[0:0:0:0:0:0:0:1]", "[fc00::4]", "[fdff::1]", "[fe80::1]", "[febf::2]")) {
            val address = "http://$host:8000/v1"
            assertNull(host, AddressBrain.wrong(address))
        }
        for (host in listOf("localhost.test", "ts.net", "local", "host", "pc.local.example", "pc.ts.net.example",
            "172.15.255.255", "172.32.0.0", "100.63.255.255", "100.128.0.0", "169.255.0.0", "192.169.0.0",
            "11.0.0.1", "10.0.0.256", "127.0.1", "0177.0.0.1", "127.0.0.1.example", "[::]", "[2001:db8::1]",
            "[::ffff:192.0.2.3]", "[feb::1]", "[fec0::1]", "[ff02::1]", "127.0.0.1@example.test")) {
            val address = "http://$host/v1"
            assertNotNull(host, AddressBrain.wrong(address))
        }
        assertNull(AddressBrain.wrong("https://server.example/v1"))
    }
}
