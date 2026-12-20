package com.pomp.hskai.core.auth

import com.pomp.hskai.core.navigation.DeepLinkRouter
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ShopContinuityTest {

    private val testOrigin = "https://shop.example.test"
    private val otherOrigin = "https://parent.example.test"

    @Test
    fun `direct and play flavors use standard browser whenever continuity is unproven`() {
        listOf("direct" to ShopSwitchHost.ANDROID_DIRECT, "play" to ShopSwitchHost.ANDROID_PLAY)
            .forEach { (flavor, expectedHost) ->
                val plan = ShopContinuity.planSwitch(
                    flavor = flavor,
                    destination = "/tj/catalog?lang=tj&token=leak&code=secret",
                    nativeContinuityVerified = false,
                    switchId = "switch-123",
                    initiatingGeneration = 4L,
                    initiatingAccountId = "acc-1",
                    allowedOrigin = testOrigin,
                )
                assertEquals(
                    ShopSwitchPlan.StandardBrowser(
                        host = expectedHost,
                        url = "$testOrigin/tj/catalog?lang=tj",
                    ),
                    plan,
                )
            }
    }

    @Test
    fun `verified continuity binds initiating owner and rechecks on return`() {
        val plan = ShopContinuity.planSwitch(
            flavor = "direct",
            destination = "/product/hsk1-book?lang=ru",
            nativeContinuityVerified = true,
            switchId = "switch-xyz",
            initiatingGeneration = 7L,
            initiatingAccountId = "acc-owner",
            allowedOrigin = testOrigin,
        ) as ShopSwitchPlan.VerifiedContinuity

        assertEquals(ShopSwitchHost.ANDROID_DIRECT, plan.host)
        assertEquals("$testOrigin/product/hsk1-book?lang=ru", plan.url)

        // Same owner and clean wake-up URI -> verified.
        assertEquals(
            ShopReturnOutcome.OwnerVerified,
            ShopContinuity.verifyReturn(
                plan = plan,
                currentGeneration = 7L,
                currentAccountId = "acc-owner",
                returnUri = "${DeepLinkRouter.SCHEME}://shop-return",
            ),
        )

        // Owner switched or session generation advanced -> rejected.
        assertEquals(
            ShopReturnOutcome.Rejected("owner_mismatch"),
            ShopContinuity.verifyReturn(
                plan = plan,
                currentGeneration = 8L,
                currentAccountId = "acc-owner",
                returnUri = "${DeepLinkRouter.SCHEME}://shop-return",
            ),
        )
        assertEquals(
            ShopReturnOutcome.Rejected("owner_mismatch"),
            ShopContinuity.verifyReturn(
                plan = plan,
                currentGeneration = 7L,
                currentAccountId = "acc-other",
                returnUri = "${DeepLinkRouter.SCHEME}://shop-return",
            ),
        )

        // Logged out before return -> rejected.
        assertEquals(
            ShopReturnOutcome.Rejected("session_missing"),
            ShopContinuity.verifyReturn(
                plan = plan,
                currentGeneration = null,
                currentAccountId = null,
            ),
        )
    }

    @Test
    fun `custom uri alone cannot sign in or pass as destination`() {
        assertNull(ShopContinuity.shopDestination("${DeepLinkRouter.SCHEME}://shop-return", testOrigin))
        assertNull(ShopContinuity.shopDestination("${DeepLinkRouter.SCHEME}://oauth-return?token=1", testOrigin))
        assertNull(ShopContinuity.shopDestination("$otherOrigin/catalog", testOrigin))
        assertNull(ShopContinuity.shopDestination("/api/auth/callback", testOrigin))
        assertNull(ShopContinuity.shopDestination("/catalog#t=secret", testOrigin))

        assertTrue(DeepLinkRouter.isShopReturn("${DeepLinkRouter.SCHEME}://shop-return"))
        assertNull(DeepLinkRouter.resolve("${DeepLinkRouter.SCHEME}://shop-return"))
        assertFalse(DeepLinkRouter.isShopReturn("${DeepLinkRouter.SCHEME}://shop-return?token=abc"))
        assertFalse(DeepLinkRouter.isShopReturn("${DeepLinkRouter.SCHEME}://shop-return#proof"))
        assertFalse(DeepLinkRouter.isShopReturn("${DeepLinkRouter.SCHEME}://shop-return/extra"))

        val plan = ShopContinuity.planSwitch(
            flavor = "play",
            destination = "/orders",
            nativeContinuityVerified = true,
            switchId = "switch-play",
            initiatingGeneration = 2L,
            initiatingAccountId = "acc-play",
            allowedOrigin = testOrigin,
        ) as ShopSwitchPlan.VerifiedContinuity

        assertEquals(
            ShopReturnOutcome.Rejected("custom_uri_not_auth"),
            ShopContinuity.verifyReturn(
                plan = plan,
                currentGeneration = 2L,
                currentAccountId = "acc-play",
                returnUri = "${DeepLinkRouter.SCHEME}://shop-return?token=forged",
            ),
        )
    }
}
