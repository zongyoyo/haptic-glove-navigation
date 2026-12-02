package tw.ncku.hapticglove.core

import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertIs
import kotlin.test.assertNull

class GloveProtocolAndSimTest {

    @Test fun `封包位元組排列`() {
        val cmd = GloveCommand(CueStage.APPROACH, Direction.RIGHT, 300, Hand.RIGHT, 7)
        val bytes = GloveProtocol.encode(cmd, seq = 258)
        // 300 = 0x012C → little-endian 2C 01；seq 258 & 0xFF = 2
        assertContentEquals(byteArrayOf(0x01, 0x02, 0x02, 0x03, 0x2C, 0x01, 0x02, 0x07), bytes)
        assertEquals("01 02 02 03 2C 01 02 07", GloveProtocol.toHex(bytes))
    }

    @Test fun `封包編碼後可解回`() {
        val cmd = GloveCommand(CueStage.ARRIVED, Direction.UNKNOWN, null, Hand.BOTH, 255)
        val decoded = GloveProtocol.decode(GloveProtocol.encode(cmd, 9))!!
        assertEquals(9, decoded.seq)
        assertEquals(cmd, decoded.command)
    }

    @Test fun `錯誤版本或長度不足時解不出來`() {
        assertNull(GloveProtocol.decode(byteArrayOf(0x02, 0, 0, 0, 0, 0, 0, 0)))
        assertNull(GloveProtocol.decode(byteArrayOf(0x01, 0, 0)))
    }

    @Test fun `模擬路線依時間推進並抵達`() {
        val route = SimRoute.demo(speedKmh = 36.0) // 10 m/s
        val start = assertIs<NavEvent.Maneuver>(route.eventAt(0))
        assertEquals(Direction.RIGHT, start.direction)
        assertEquals(600, start.distanceMeters)

        // 第 65 秒：走了 650 m，已過第一個右轉，在第二段，距左轉還有 300 m
        val second = assertIs<NavEvent.Maneuver>(route.eventAt(65_000))
        assertEquals(Direction.LEFT, second.direction)
        assertEquals(300, second.distanceMeters)

        assertEquals(NavEvent.Arrived, route.eventAt(route.durationMs + 1000))
    }

    @Test fun `模擬路線餵給狀態機會經過各階段`() {
        val route = SimRoute.demo(speedKmh = 36.0)
        val engine = CueEngine()
        val stages = (0..route.durationMs + 2000 step 500).map { engine.onEvent(route.eventAt(it)).stage }.toSet()
        assertEquals(
            setOf(CueStage.IDLE, CueStage.PREVIEW, CueStage.APPROACH, CueStage.NEXT_TURN, CueStage.ARRIVED),
            stages,
        )
    }
}
