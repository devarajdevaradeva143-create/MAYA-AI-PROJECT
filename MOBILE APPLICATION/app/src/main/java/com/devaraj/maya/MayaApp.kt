package com.devaraj.maya

import android.app.Application
import android.util.Log
import com.devaraj.maya.data.remote.ConnectionState
import com.devaraj.maya.di.AppContainer
import com.devaraj.maya.service.PhoneStatsReporter
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import java.io.IOException
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

/**
 * Application entry point. Owns the manual DI container.
 */
class MayaApp : Application() {

    lateinit var container: AppContainer
        private set

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
        // Encrypt any key saved by older versions (plaintext -> Keystore).
        appScope.launch { container.settingsStore.migrateLegacyGeminiKey() }
        startPhoneStatsHeartbeat()
    }

    /**
     * Keeps the laptop's "Paired Phones" card live while the phone app is
     * connected, without needing the Accessibility service or the Monitor
     * screen to stay open. Runs while this app process is alive; Monitor page
     * adds its faster 2 s reports while visible.
     */
    private fun startPhoneStatsHeartbeat() {
        appScope.launch {
            container.connectionRepository.state.collectLatest { conn ->
                if (conn !is ConnectionState.Connected) return@collectLatest
                while (true) {
                    runCatching {
                        PhoneStatsReporter.send(
                            container.apiClient.api(conn.device.host, conn.device.port),
                            conn.device.id,
                            this@MayaApp,
                        )
                    }.onFailure { error ->
                        Log.w(TAG, "Phone stats heartbeat failed", error)
                        if (error is IOException) {
                            // Let the connection state machine reconnect on the
                            // next tick instead of staying stuck on a dead host.
                            container.connectionRepository.markOffline()
                            return@collectLatest
                        }
                    }
                    delay(PhoneStatsReporter.INTERVAL_MS)
                }
            }
        }
    }

    /** Free the on-device model when Android is under memory pressure. */
    override fun onTrimMemory(level: Int) {
        super.onTrimMemory(level)
        if (::container.isInitialized) container.onDeviceModel.onTrimMemory(level)
    }

    override fun onLowMemory() {
        super.onLowMemory()
        if (::container.isInitialized) container.onDeviceModel.onLowMemory()
    }

    private companion object {
        const val TAG = "MayaApp"
    }
}
