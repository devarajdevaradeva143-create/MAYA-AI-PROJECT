package com.devaraj.maya.ui.monitor

import com.devaraj.maya.data.remote.PcStatusBattery
import com.devaraj.maya.data.remote.PcStatusCpu
import com.devaraj.maya.data.remote.PcStatusDisk
import com.devaraj.maya.data.remote.PcStatusDto
import com.devaraj.maya.data.remote.PcStatusRam
import java.util.Locale

/** 60-second chart window: 30 samples at the 2 s poll rate (desktop parity). */
internal const val HISTORY_MAX = 30

internal fun fmt1(value: Double): String = String.format(Locale.US, "%.1f", value)

internal fun fmtPercent(value: Double?): String =
    if (value == null || !value.isFinite()) "—" else "${fmt1(value)}%"

internal fun fmtMbps(value: Double?): String =
    if (value == null || !value.isFinite()) "—" else "${fmt1(value)} Mbps"

internal fun fmtUptime(seconds: Long?): String {
    if (seconds == null || seconds < 0) return "—"
    val hours = seconds / 3600
    val minutes = (seconds % 3600) / 60
    val secs = seconds % 60
    return String.format(Locale.US, "%02dh %02dm %02ds", hours, minutes, secs)
}

/** Same thresholds as the desktop Monitoring page. */
internal fun systemStatus(cpuPct: Double?, ramPct: Double?, tempC: Double?): String {
    if (tempC != null && tempC.isFinite() && tempC >= 85.0) return "Hot"
    if (cpuPct != null && cpuPct.isFinite() && cpuPct >= 90.0) return "High load"
    if (ramPct != null && ramPct.isFinite() && ramPct >= 92.0) return "High memory"
    return "Stable"
}

/** 'AMD Radeon(TM) 840M Graphics' -> 'AMD Radeon 840M'. */
internal fun shortGpuName(name: String?): String {
    val text = name.orEmpty()
        .replace(Regex("\\((?:TM|R)\\)", RegexOption.IGNORE_CASE), "")
        .replace(Regex("\\bGraphics\\b", RegexOption.IGNORE_CASE), "")
        .replace(Regex("\\s+"), " ")
        .trim()
    return text.ifBlank { "GPU" }
}

/** Primary disk: first entry that reports a percent, else the first disk. */
internal fun primaryDisk(status: PcStatusDto?): PcStatusDisk? {
    val disks = status?.disks ?: return null
    return disks.firstOrNull { it.percent != null } ?: disks.firstOrNull()
}

internal fun clampPercent(value: Float): Float =
    if (!value.isFinite()) 0f else value.coerceIn(0f, 100f)

internal fun storagePercent(status: PcStatusDto?): Float? =
    primaryDisk(status)?.percent?.let { clampPercent(it.toFloat()) }

internal fun gpuPercent(status: PcStatusDto?): Float? =
    status?.gpu?.percent?.let { clampPercent(it.toFloat()) }

/** Network throughput as % of the adapter link speed (desktop NET chart). */
internal fun netUtilPercent(status: PcStatusDto?): Float? {
    val net = status?.network ?: return null
    val down = net.downMbps ?: return null
    val up = net.upMbps ?: return null
    val link = net.linkMbps ?: return null
    if (!down.isFinite() || !up.isFinite() || !link.isFinite() || link <= 0.0) return null
    return clampPercent(((down + up) / link * 100.0).toFloat())
}

internal fun appendSample(history: List<Float>, value: Float?): List<Float> {
    if (value == null || !value.isFinite()) return history
    return (history + value.coerceIn(0f, 100f)).takeLast(HISTORY_MAX)
}

internal fun fmtCpuDetail(cpu: PcStatusCpu?, tempC: Double?): String {
    val parts = mutableListOf<String>()
    cpu?.cores?.let { if (it > 0) parts += "$it cores" }
    cpu?.freqMhz?.let {
        if (it > 0) parts += String.format(Locale.US, "%.1f GHz", it / 1000.0)
    }
    if (tempC != null && tempC.isFinite()) {
        parts += String.format(Locale.US, "%.0f°C", tempC)
    }
    return parts.joinToString(" · ").ifBlank { "—" }
}

internal fun fmtRamTitle(ram: PcStatusRam?): String {
    val total = ram?.totalGb
    return if (total != null && total.isFinite()) "RAM — ${fmt1(total)} GB" else "RAM"
}

internal fun fmtRamDetail(ram: PcStatusRam?): String {
    val used = ram?.usedGb
    val total = ram?.totalGb
    return if (used != null && total != null && used.isFinite() && total.isFinite()) {
        "${fmt1(used)} / ${fmt1(total)} GB used"
    } else "—"
}

internal fun fmtStorageTitle(disk: PcStatusDisk?): String {
    if (disk == null) return "STORAGE"
    val mount = disk.mount?.takeIf { it.isNotBlank() } ?: "?"
    val total = disk.totalGb
    return if (total != null && total.isFinite()) {
        "STORAGE — $mount ${fmt1(total)} GB"
    } else {
        "STORAGE — $mount"
    }
}

internal fun fmtStorageDetail(disk: PcStatusDisk?): String {
    if (disk == null) return "No disk info"
    val mount = disk.mount?.takeIf { it.isNotBlank() } ?: "?"
    val used = disk.usedGb
    val total = disk.totalGb
    return if (used != null && total != null && used.isFinite() && total.isFinite()) {
        "${fmt1(used)} / ${fmt1(total)} GB used"
    } else {
        mount
    }
}

internal fun fmtPower(battery: PcStatusBattery?): String {
    val pct = battery?.percent
    val plugged = battery?.plugged
    if (pct != null && pct.isFinite()) {
        val text = "Battery (${String.format(Locale.US, "%.0f", pct)}%)"
        return when (plugged) {
            true -> "$text / AC Connected"
            false -> "$text / On Battery"
            null -> text
        }
    }
    return when (plugged) {
        true -> "AC Connected"
        false -> "On Battery"
        null -> "—"
    }
}

/** Phone stat value as shown on cards/legends: e.g. "70%" or em dash. */
internal fun fmtPhonePercent(value: Int?): String =
    if (value == null) "—" else "$value%"

/** Legend chip text for the THIS PHONE 60 s graph. */
internal fun phoneLegend(label: String, value: Int?): String =
    "$label: ${fmtPhonePercent(value)}"
