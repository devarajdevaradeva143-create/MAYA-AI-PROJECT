package com.devaraj.maya.service

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Environment
import android.os.Process
import android.os.StatFs
import android.os.SystemClock
import com.devaraj.maya.data.remote.DeviceStatusRequest
import com.devaraj.maya.data.remote.MayaApi
import com.devaraj.maya.data.remote.PhoneStatsDto
import java.io.File

/**
 * Reads the phone's own battery/storage/RAM/CPU and reports it to the paired laptop.
 *
 * The Monitor screen used to be the only sender, so the laptop card froze at
 * whatever value was last shown there. Now the app process heartbeat
 * ([com.devaraj.maya.MayaApp]) also calls [send] every [INTERVAL_MS] while
 * connected, so the laptop's "Paired Phones" card stays live without the
 * Accessibility service. The Monitor page still reports every 2 s while open.
 */
object PhoneStatsReporter {
    const val INTERVAL_MS = 30_000L
    private const val CPU_CACHE_MS = 1_200L
    private const val PROC_STAT_MIN_GAP_MS = 200L

    private val cpuLock = Any()
    private var cpuCachedAtMs = 0L
    private var cpuCachedPercent: Int? = null
    private var lastProcSample: PhoneCpuLoad.StatSample? = null
    private var lastProcAtMs = 0L
    private var lastProcessCpuMs: Long? = null
    private var lastProcessAtMs = 0L

    fun snapshot(context: Context): PhoneStatsDto = PhoneStatsDto(
        batteryPercent = readBatteryPercent(context),
        storageUsedPercent = readStoragePercent(),
        ramUsedPercent = readRamPercent(context),
        cpuPercent = readCpuPercent(),
        uptimeHours = (SystemClock.elapsedRealtime() / 3_600_000L).toInt(),
    )

    suspend fun send(api: MayaApi, deviceId: String, context: Context) {
        api.deviceStatus(
            DeviceStatusRequest(
                deviceId = deviceId,
                stats = snapshot(context),
            ),
        )
    }

    private fun readBatteryPercent(context: Context): Int? {
        val intent = context.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED)) ?: return null
        val level = intent.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
        val scale = intent.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
        if (level < 0 || scale <= 0) return null
        return (level * 100 / scale).coerceIn(0, 100)
    }

    private fun readStoragePercent(): Int? {
        return try {
            val stat = StatFs(Environment.getDataDirectory().path)
            val total = stat.blockCountLong * stat.blockSizeLong
            val avail = stat.availableBlocksLong * stat.blockSizeLong
            if (total <= 0) null else (((total - avail) * 100) / total).toInt().coerceIn(0, 100)
        } catch (_: Exception) {
            null
        }
    }

    private fun readRamPercent(context: Context): Int? {
        return try {
            val am = context.getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager
            val info = ActivityManager.MemoryInfo()
            am.getMemoryInfo(info)
            if (info.totalMem <= 0) null else (((info.totalMem - info.availMem) * 100) / info.totalMem).toInt().coerceIn(0, 100)
        } catch (_: Exception) {
            null
        }
    }

    private fun readCpuPercent(): Int? = synchronized(cpuLock) {
        val now = SystemClock.elapsedRealtime()
        if (cpuCachedAtMs != 0L && now - cpuCachedAtMs < CPU_CACHE_MS) {
            return@synchronized cpuCachedPercent
        }
        val value = sampleCpu(now)
        cpuCachedAtMs = now
        cpuCachedPercent = value
        value
    }

    private fun sampleCpu(nowMs: Long): Int? {
        return readProcStatCpu(nowMs) ?: readProcessCpu(nowMs)
    }

    /**
     * Total device CPU from `/proc/stat`. Android 8+ usually blocks this file
     * for apps; when readable (older/custom ROMs) it is real system-wide CPU
     * utilisation between two reports.
     */
    private fun readProcStatCpu(nowMs: Long): Int? {
        val sample = try {
            PhoneCpuLoad.parseProcStat(File("/proc/stat").readText())
        } catch (_: Exception) {
            null
        } ?: return null
        val previous = lastProcSample
        val previousAt = lastProcAtMs
        lastProcSample = sample
        lastProcAtMs = nowMs
        if (previous == null || nowMs - previousAt < PROC_STAT_MIN_GAP_MS) return null
        return PhoneCpuLoad.percent(previous, sample)
    }

    /**
     * Fallback on modern Android (SELinux blocks `/proc/stat`): CPU time used
     * by this process from `Process.getElapsedCpuTime()` as a share of total
     * device CPU capacity. Real public-SDK telemetry, never invented.
     */
    private fun readProcessCpu(nowMs: Long): Int? {
        val cpuMs = try {
            Process.getElapsedCpuTime()
        } catch (_: Exception) {
            return null
        }
        val previousCpu = lastProcessCpuMs
        val previousAt = lastProcessAtMs
        lastProcessCpuMs = cpuMs
        lastProcessAtMs = nowMs
        if (previousCpu == null || nowMs <= previousAt) return null
        return PhoneCpuLoad.processPercent(
            cpuDeltaMs = cpuMs - previousCpu,
            wallDeltaMs = nowMs - previousAt,
            cores = Runtime.getRuntime().availableProcessors(),
        )
    }
}
