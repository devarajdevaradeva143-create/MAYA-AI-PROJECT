package com.devaraj.maya.ui.monitor

import android.content.Context
import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.devaraj.maya.data.remote.ApiClient
import com.devaraj.maya.data.remote.ConnectionRepository
import com.devaraj.maya.data.remote.ConnectionState
import com.devaraj.maya.data.remote.EventsMessage
import com.devaraj.maya.data.remote.EventsSocket
import com.devaraj.maya.data.remote.PcStatusDto
import com.devaraj.maya.service.PhoneStatsReporter
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

data class PhoneStats(
    val batteryPercent: Int? = null,
    val storageUsedPercent: Int? = null,
    val ramUsedPercent: Int? = null,
    val cpuPercent: Int? = null,
    val uptimeHours: Long? = null,
)

data class MonitorUiState(
    val laptop: PcStatusDto? = null,
    val laptopName: String? = null,
    val phone: PhoneStats = PhoneStats(),
    val laptopError: String? = null,
    val polling: Boolean = false,
    val cpuHistory: List<Float> = emptyList(),
    val ramHistory: List<Float> = emptyList(),
    val storageHistory: List<Float> = emptyList(),
    val gpuHistory: List<Float> = emptyList(),
    val netHistory: List<Float> = emptyList(),
    val phoneBatteryHistory: List<Float> = emptyList(),
    val phoneStorageHistory: List<Float> = emptyList(),
    val phoneRamHistory: List<Float> = emptyList(),
    val phoneCpuHistory: List<Float> = emptyList(),
    val events: List<String> = emptyList(),
    val eventsConnected: Boolean = false,
)

private const val POLL_INTERVAL_MS = 2000L

/** Both the 2 s poll and the WS status stream deliver snapshots; keep one
 * sample per window so the 60 s chart holds ~30 points instead of double. */
private const val HISTORY_MIN_GAP_NANOS = 1_500_000_000L

class MonitorViewModel(
    private val appContext: Context,
    private val connectionRepository: ConnectionRepository,
    private val apiClient: ApiClient,
) : ViewModel() {

    private val _state = MutableStateFlow(MonitorUiState())
    val state: StateFlow<MonitorUiState> = _state.asStateFlow()

    private val eventsSocket = EventsSocket(apiClient, viewModelScope)
    private var pollJob: Job? = null
    private var eventsJob: Job? = null
    private var messagesJob: Job? = null
    private var lastHistoryAtNanos = 0L
    private var lastPhoneHistoryAtNanos = 0L

    fun start() {
        refreshPhone()
        viewModelScope.launch { sendDeviceStatus() }
        if (pollJob?.isActive == true) return
        pollJob = viewModelScope.launch {
            _state.update { it.copy(polling = true) }
            while (isActive) {
                refreshPhone()
                fetchLaptop()
                sendDeviceStatus()
                delay(POLL_INTERVAL_MS)
            }
        }
        eventsJob?.cancel()
        eventsJob = viewModelScope.launch {
            val conn = connectionRepository.state.value
            if (conn !is ConnectionState.Connected) return@launch
            eventsSocket.connect(conn.device.host, conn.device.port)
            eventsSocket.connected.collect { connected ->
                _state.update { it.copy(eventsConnected = connected) }
            }
        }
        messagesJob?.cancel()
        messagesJob = viewModelScope.launch {
            eventsSocket.messages.collect { msg ->
                when (msg) {
                    is EventsMessage.Status -> applyLaptop(msg.data)
                    is EventsMessage.Event -> {
                        _state.update { it.copy(events = (listOf(msg.text) + it.events).take(30)) }
                    }
                    is EventsMessage.Ping -> Unit
                    is EventsMessage.Closed -> {
                        _state.update { it.copy(eventsConnected = false) }
                    }
                }
            }
        }
    }

    fun stop() {
        pollJob?.cancel()
        pollJob = null
        eventsJob?.cancel()
        eventsJob = null
        messagesJob?.cancel()
        messagesJob = null
        eventsSocket.disconnect()
        lastHistoryAtNanos = 0L
        lastPhoneHistoryAtNanos = 0L
        _state.update { it.copy(polling = false, eventsConnected = false) }
    }

    private suspend fun fetchLaptop() {
        val conn = connectionRepository.state.value
        if (conn !is ConnectionState.Connected) {
            _state.update {
                it.copy(laptop = null, laptopName = null, laptopError = "Laptop not connected")
            }
            return
        }
        try {
            val status = apiClient.api(conn.device.host, conn.device.port).pcStatus()
            applyLaptop(status, conn.device.name)
        } catch (e: Exception) {
            _state.update { it.copy(laptopError = e.message ?: "Failed to load laptop status") }
        }
    }

    /** Apply a fresh laptop snapshot and sample the 60 s chart histories. */
    private fun applyLaptop(status: PcStatusDto, name: String? = null) {
        val record = shouldRecordHistory()
        _state.update { current ->
            val next = current.copy(
                laptop = status,
                laptopError = null,
                laptopName = name ?: current.laptopName,
            )
            if (!record) {
                next
            } else {
                next.copy(
                    cpuHistory = appendSample(current.cpuHistory, status.cpu?.percent?.toFloat()),
                    ramHistory = appendSample(current.ramHistory, status.ram?.percent?.toFloat()),
                    storageHistory = appendSample(current.storageHistory, storagePercent(status)),
                    gpuHistory = appendSample(current.gpuHistory, gpuPercent(status)),
                    netHistory = appendSample(current.netHistory, netUtilPercent(status)),
                )
            }
        }
    }

    private fun shouldRecordHistory(nowNanos: Long = System.nanoTime()): Boolean {
        if (lastHistoryAtNanos != 0L && nowNanos - lastHistoryAtNanos < HISTORY_MIN_GAP_NANOS) {
            return false
        }
        lastHistoryAtNanos = nowNanos
        return true
    }

    private fun refreshPhone() {
        val stats = PhoneStatsReporter.snapshot(appContext)
        val record = shouldRecordPhoneHistory()
        _state.update { current ->
            current.copy(
                phone = PhoneStats(
                    batteryPercent = stats.batteryPercent,
                    storageUsedPercent = stats.storageUsedPercent,
                    ramUsedPercent = stats.ramUsedPercent,
                    cpuPercent = stats.cpuPercent,
                    uptimeHours = stats.uptimeHours?.toLong(),
                ),
                phoneBatteryHistory = if (record) {
                    appendSample(current.phoneBatteryHistory, stats.batteryPercent?.toFloat())
                } else {
                    current.phoneBatteryHistory
                },
                phoneStorageHistory = if (record) {
                    appendSample(current.phoneStorageHistory, stats.storageUsedPercent?.toFloat())
                } else {
                    current.phoneStorageHistory
                },
                phoneRamHistory = if (record) {
                    appendSample(current.phoneRamHistory, stats.ramUsedPercent?.toFloat())
                } else {
                    current.phoneRamHistory
                },
                phoneCpuHistory = if (record) {
                    appendSample(current.phoneCpuHistory, stats.cpuPercent?.toFloat())
                } else {
                    current.phoneCpuHistory
                },
            )
        }
    }

    private fun shouldRecordPhoneHistory(nowNanos: Long = System.nanoTime()): Boolean {
        if (lastPhoneHistoryAtNanos != 0L &&
            nowNanos - lastPhoneHistoryAtNanos < HISTORY_MIN_GAP_NANOS
        ) {
            return false
        }
        lastPhoneHistoryAtNanos = nowNanos
        return true
    }

    private suspend fun sendDeviceStatus() {
        val conn = connectionRepository.state.value ?: return
        if (conn !is ConnectionState.Connected) return
        try {
            PhoneStatsReporter.send(
                apiClient.api(conn.device.host, conn.device.port),
                conn.device.id,
                appContext,
            )
        } catch (e: Exception) {
            // Best effort: laptop may not be running or might be offline
        }
    }

    override fun onCleared() {
        stop()
        super.onCleared()
    }

    class Factory(
        private val appContext: Context,
        private val connectionRepository: ConnectionRepository,
        private val apiClient: ApiClient,
    ) : ViewModelProvider.Factory {
        @Suppress("UNCHECKED_CAST")
        override fun <T : ViewModel> create(modelClass: Class<T>): T {
            require(modelClass.isAssignableFrom(MonitorViewModel::class.java)) {
                "Unknown ViewModel: ${modelClass.name}"
            }
            return MonitorViewModel(appContext, connectionRepository, apiClient) as T
        }
    }
}
