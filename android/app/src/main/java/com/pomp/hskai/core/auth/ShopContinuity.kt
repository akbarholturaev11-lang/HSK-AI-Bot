package com.pomp.hskai.core.auth

import com.pomp.hskai.core.navigation.DeepLinkRouter
import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder
import java.nio.charset.StandardCharsets

/**
 * H01.1 parent switch from Android (Direct or Play flavor) into Shop.
 *
 * Existing website handoff (`AuthRepository.websiteDestination` / `isWebsiteHandoffUrl`)
 * and OAuth wake-up (`DeepLinkRouter.isAuthReturn`) stay untouched.
 *
 * Rules:
 * - Use the standard browser route whenever native continuity is unproven.
 * - A custom URI alone can never sign in or carry tokens.
 * - Recheck the initiating owner and session generation on return.
 */
enum class ShopSwitchHost(val wireValue: String) {
    ANDROID_DIRECT("android_direct"),
    ANDROID_PLAY("android_play"),
    ;

    companion object {
        fun fromBuildFlavor(flavor: String?): ShopSwitchHost? = when (flavor?.trim()?.lowercase()) {
            "direct" -> ANDROID_DIRECT
            "play" -> ANDROID_PLAY
            else -> null
        }
    }
}

sealed interface ShopSwitchPlan {
    val host: ShopSwitchHost
    val url: String

    data class VerifiedContinuity(
        override val host: ShopSwitchHost,
        override val url: String,
        val switchId: String,
        val initiatingGeneration: Long,
        val initiatingAccountId: String,
    ) : ShopSwitchPlan

    data class StandardBrowser(
        override val host: ShopSwitchHost,
        override val url: String,
    ) : ShopSwitchPlan
}

sealed interface ShopReturnOutcome {
    data object OwnerVerified : ShopReturnOutcome
    data class Rejected(val reason: String) : ShopReturnOutcome
}

object ShopContinuity {

    const val DEFAULT_SHOP_ORIGIN = "https://shop.hskai.app"

    private val SAFE_PUBLIC_PATH = Regex(
        "^/(?:(?:tj|ru)/)?(?:|catalog|cart|account|orders|(?:p|product|products)/[A-Za-z0-9_-]{1,80})/?$"
    )
    private val SAFE_QUERY_KEYS = setOf(
        "lang", "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content"
    )

    /**
     * Validates a Shop destination against the pinned HTTPS origin and public path allowlist.
     * Rejects custom URIs, userinfo, fragments, control chars, and unknown hosts/paths.
     * Strips non-allowlisted query parameters so tokens or proofs cannot travel in URLs.
     */
    fun shopDestination(raw: String?, allowedOrigin: String = DEFAULT_SHOP_ORIGIN): String? {
        val originUri = runCatching { URI(allowedOrigin.trim().trimEnd('/')) }.getOrNull() ?: return null
        if (originUri.scheme != "https" || originUri.host.isNullOrBlank() || originUri.userInfo != null) {
            return null
        }
        val normalizedOrigin = buildString {
            append("https://")
            append(originUri.host.lowercase())
            if (originUri.port != -1 && originUri.port != 443) {
                append(':').append(originUri.port)
            }
        }

        val input = raw?.trim().orEmpty().ifEmpty { "/" }
        if (input.any { it.code < 32 || it.code == 127 }) return null

        val uri = runCatching { URI(input) }.getOrNull() ?: return null
        if (uri.rawFragment != null || uri.rawUserInfo != null) return null

        val path = if (uri.scheme != null || uri.rawAuthority != null) {
            if (uri.scheme?.lowercase() != "https" || uri.host.isNullOrBlank()) return null
            val candidateOrigin = buildString {
                append("https://")
                append(uri.host.lowercase())
                if (uri.port != -1 && uri.port != 443) {
                    append(':').append(uri.port)
                }
            }
            if (candidateOrigin != normalizedOrigin) return null
            uri.rawPath?.ifEmpty { "/" } ?: "/"
        } else {
            if (!input.startsWith("/") || input.startsWith("//")) return null
            uri.rawPath?.ifEmpty { "/" } ?: "/"
        }

        if (path.contains("..") || path.contains("//") || !SAFE_PUBLIC_PATH.matches(path)) {
            return null
        }

        val safeQuery = filterQuery(uri.rawQuery)
        return if (safeQuery.isEmpty()) {
            "$normalizedOrigin$path"
        } else {
            "$normalizedOrigin$path?$safeQuery"
        }
    }

    /**
     * Builds the switch plan for Direct or Play.
     * Falls back to [ShopSwitchPlan.StandardBrowser] whenever native continuity is unproven.
     */
    fun planSwitch(
        flavor: String?,
        destination: String?,
        nativeContinuityVerified: Boolean,
        switchId: String?,
        initiatingGeneration: Long?,
        initiatingAccountId: String?,
        allowedOrigin: String = DEFAULT_SHOP_ORIGIN,
    ): ShopSwitchPlan? {
        val host = ShopSwitchHost.fromBuildFlavor(flavor) ?: return null
        val url = shopDestination(destination, allowedOrigin) ?: return null
        if (
            !nativeContinuityVerified ||
            switchId.isNullOrBlank() ||
            initiatingGeneration == null ||
            initiatingAccountId.isNullOrBlank()
        ) {
            return ShopSwitchPlan.StandardBrowser(host = host, url = url)
        }
        return ShopSwitchPlan.VerifiedContinuity(
            host = host,
            url = url,
            switchId = switchId,
            initiatingGeneration = initiatingGeneration,
            initiatingAccountId = initiatingAccountId,
        )
    }

    /**
     * Rechecks the initiating owner on return from Shop.
     * A custom URI alone never authenticates; any non-wake-up URI is rejected.
     */
    fun verifyReturn(
        plan: ShopSwitchPlan.VerifiedContinuity,
        currentGeneration: Long?,
        currentAccountId: String?,
        returnUri: String? = null,
    ): ShopReturnOutcome {
        if (returnUri != null && !DeepLinkRouter.isShopReturn(returnUri)) {
            return ShopReturnOutcome.Rejected("custom_uri_not_auth")
        }
        if (currentGeneration == null || currentAccountId.isNullOrBlank()) {
            return ShopReturnOutcome.Rejected("session_missing")
        }
        if (currentGeneration != plan.initiatingGeneration || currentAccountId != plan.initiatingAccountId) {
            return ShopReturnOutcome.Rejected("owner_mismatch")
        }
        return ShopReturnOutcome.OwnerVerified
    }

    private fun filterQuery(rawQuery: String?): String {
        if (rawQuery.isNullOrBlank()) return ""
        val pairs = mutableListOf<String>()
        for (part in rawQuery.split('&')) {
            if (part.isEmpty()) continue
            val idx = part.indexOf('=')
            if (idx <= 0) continue
            val key = decode(part.substring(0, idx)) ?: continue
            val value = decode(part.substring(idx + 1)) ?: continue
            if (key !in SAFE_QUERY_KEYS) continue
            if (key == "lang") {
                if (value == "tj" || value == "ru") {
                    pairs.add("lang=$value")
                }
            } else if (value.isNotEmpty() && value.length <= 100 && value.none { it.code < 32 || it.code == 127 }) {
                pairs.add("${encode(key)}=${encode(value)}")
            }
        }
        return pairs.joinToString("&")
    }

    private fun decode(value: String): String? =
        runCatching { URLDecoder.decode(value, StandardCharsets.UTF_8.name()) }.getOrNull()

    private fun encode(value: String): String =
        URLEncoder.encode(value, StandardCharsets.UTF_8.name())
}
