package com.devaraj.maya.service

import kotlin.math.roundToInt

/**
 * Pure CPU-usage math for [PhoneStatsReporter] (no Android imports so it can
 * be unit tested on the JVM).
 */
object PhoneCpuLoad {
    data class StatSample(val total: Long, val idle: Long)

    /** Parse the aggregate `cpu ...` line of `/proc/stat`. */
    fun parseProcStat(text: String): StatSample? {
        val line = text.lineSequence().firstOrNull { it.trimStart().startsWith("cpu ") } ?: return null
        val fields = line.trim().split(Regex("\\s+"))
        if (fields.size < 5) return null
        val numbers = ArrayList<Long>(8)
        // user nice system idle iowait irq softirq steal (guest already counted in user/nice)
        for (i in 1 until minOf(fields.size, 9)) {
            val value = fields[i].toLongOrNull() ?: return null
            numbers.add(value)
        }
        if (numbers.size < 4) return null
        val total = numbers.sum()
        if (total <= 0) return null
        val idle = numbers[3] + (numbers.getOrNull(4) ?: 0L)
        return StatSample(total = total, idle = idle)
    }

    /** System-wide CPU busy percentage between two `/proc/stat` samples. */
    fun percent(previous: StatSample, current: StatSample): Int? {
        val totalDelta = current.total - previous.total
        if (totalDelta <= 0) return null
        val idleDelta = (current.idle - previous.idle).coerceIn(0, totalDelta)
        val busy = totalDelta - idleDelta
        return ((busy * 100.0) / totalDelta).roundToInt().coerceIn(0, 100)
    }

    /**
     * CPU time used by this process as a share of total device CPU capacity.
     * `cpuDeltaMs` comes from `Process.getElapsedCpuTime()` (all threads).
     */
    fun processPercent(cpuDeltaMs: Long, wallDeltaMs: Long, cores: Int): Int? {
        if (wallDeltaMs <= 0) return null
        if (cpuDeltaMs < 0) return null
        val capacity = wallDeltaMs.toDouble() * cores.coerceAtLeast(1)
        if (capacity <= 0) return null
        return ((cpuDeltaMs * 100.0) / capacity).roundToInt().coerceIn(0, 100)
    }
}
