package com.devaraj.maya.service

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class PhoneCpuLoadTest {

    @Test
    fun parseProcStat_readsAggregateCpuLine() {
        val text = """
            cpu  100 10 50 800 20 5 3 2 0 0
            cpu0 50 5 25 400 10 2 1 1 0 0
        """.trimIndent()
        val sample = PhoneCpuLoad.parseProcStat(text)
        assertEquals(990L, sample!!.total)
        assertEquals(820L, sample.idle)
        assertNull(PhoneCpuLoad.parseProcStat("cpu0 1 2 3 4"))
        assertNull(PhoneCpuLoad.parseProcStat("cpu  0 0 0 0"))
        assertNull(PhoneCpuLoad.parseProcStat("garbage"))
    }

    @Test
    fun percent_isBusyShareBetweenSamples() {
        val previous = PhoneCpuLoad.StatSample(total = 1000, idle = 800)
        val current = PhoneCpuLoad.StatSample(total = 1200, idle = 900)
        // 200 ticks elapsed, 100 idle -> 50% busy
        assertEquals(50, PhoneCpuLoad.percent(previous, current))
        assertNull(PhoneCpuLoad.percent(previous, previous))
        assertEquals(0, PhoneCpuLoad.percent(previous, PhoneCpuLoad.StatSample(1200, 1000)))
        assertEquals(100, PhoneCpuLoad.percent(previous, PhoneCpuLoad.StatSample(1200, 800)))
    }

    @Test
    fun processPercent_normalisesByCoreCount() {
        // 8 cores, 2 s wall, 400 ms CPU -> 2.5% of total capacity
        assertEquals(3, PhoneCpuLoad.processPercent(cpuDeltaMs = 400, wallDeltaMs = 2000, cores = 8))
        assertEquals(0, PhoneCpuLoad.processPercent(cpuDeltaMs = 0, wallDeltaMs = 2000, cores = 8))
        assertEquals(100, PhoneCpuLoad.processPercent(cpuDeltaMs = 99_999, wallDeltaMs = 2000, cores = 1))
        assertNull(PhoneCpuLoad.processPercent(100, 0, 8))
        assertNull(PhoneCpuLoad.processPercent(-1, 2000, 8))
    }
}
