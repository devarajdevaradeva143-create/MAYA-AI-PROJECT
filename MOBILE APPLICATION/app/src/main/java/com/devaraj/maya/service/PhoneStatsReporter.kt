package com.devaraj.maya.service

import android.app.ActivityManager
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.BatteryManager
import android.os.Environment
import android.os.StatFs
import android.os.SystemClock
import com.devaraj.maya.data.remote.DeviceStatusRequest
import com.devaraj.maya.data.remote.MayaApi
import com.devaraj.maya.data.remote.PhoneStatsDto

/**
 * Reads the phone's own battery/storage/RAM and reports it to the paired laptop.
 *
 * The Monitor screen used to be the only sender, so the laptop card froze at
 * whatever value was last shown there. The accessibility service now calls
 * [send] on a timer, which keeps the laptop's "Paired Phones" card live while
 * the app is connected in the background.
 */
object PhoneStatsReporter {
    const val INTERVAL_MS = 30_000L

    fun snapshot(context: Context): PhoneStatsDto = PhoneStatsDto(
        batteryPercent = readBatteryPercent(context),
        storageUsedPercent = readStoragePercent(),
        ramUsedPercent = readRamPercent(context),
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
}
