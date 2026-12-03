package com.pomp.hskai.core.network

import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * NXT-001 3.6: pooled connections are dropped when the default network
 * changes, and only then. The lab account-switch run failed sign-in with
 * "no internet" after airplane mode because a request reused a socket of
 * the mobile network that Wi-Fi had replaced.
 */
class NetworkHandoverTest {
    private var evictions = 0
    private val changes = DefaultNetworkChanges<String> { evictions++ }

    @Test fun theFirstNetworkIsTheStartNotAChange() {
        changes.available("wifi")
        changes.available("wifi")
        assertEquals(0, evictions)
    }

    @Test fun anotherNetworkTakingOverDropsThePool() {
        changes.available("cell")
        changes.available("wifi")
        assertEquals(1, evictions)
    }

    @Test fun losingTheDefaultNetworkDropsThePoolOnce() {
        changes.available("wifi")
        changes.lost("wifi")
        changes.lost("wifi")
        assertEquals(1, evictions)
        changes.available("cell")
        assertEquals("a network after none is a fresh start", 1, evictions)
    }

    @Test fun losingANetworkThatIsNotTheDefaultChangesNothing() {
        changes.available("wifi")
        changes.lost("cell")
        assertEquals(0, evictions)
    }
}
