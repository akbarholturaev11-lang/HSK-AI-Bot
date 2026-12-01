package com.pomp.hskai.core.network

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network

/**
 * Tells when the phone's default network is no longer the one pooled HTTP
 * connections were opened on: another network took over, or it was lost.
 * The first network reported is the starting point, not a change.
 */
internal class DefaultNetworkChanges<N : Any>(private val onChange: () -> Unit) {
    private var current: N? = null

    @Synchronized
    fun available(network: N) {
        val previous = current
        current = network
        if (previous != null && previous != network) onChange()
    }

    @Synchronized
    fun lost(network: N) {
        if (network != current) return
        current = null
        onChange()
    }
}

/**
 * Calls [evictIdleConnections] whenever the default network changes.
 *
 * The API client never retries on a connection failure, so that a POST
 * cannot reach the server twice. Without this, the first request after
 * Wi-Fi hands over to mobile data (or back, or after airplane mode) rides a
 * pooled socket of the network the phone just left and fails as "no
 * internet" on a working connection (NXT-001 3.6, lab account-switch run).
 * Only idle connections are closed; calls in flight are not touched.
 */
fun evictPooledConnectionsOnNetworkChange(context: Context, evictIdleConnections: () -> Unit) {
    val manager = context.getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager ?: return
    val changes = DefaultNetworkChanges<Network>(evictIdleConnections)
    runCatching {
        manager.registerDefaultNetworkCallback(object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) = changes.available(network)
            override fun onLost(network: Network) = changes.lost(network)
        })
    }
}
