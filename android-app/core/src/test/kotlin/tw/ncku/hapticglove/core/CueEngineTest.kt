package tw.ncku.hapticglove.core

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotEquals

class CueEngineTest {

    private fun right(d: Int?, road: String = "右轉進入大學路") = NavEvent.Maneuver(Direction.RIGHT, d, road)

    @Test fun `距離遞減時依序經過四個階段`() {
        val e = CueEngine()
        assertEquals(CueStage.IDLE, e.onEvent(right(800)).stage)
        assertEquals(CueStage.PREVIEW, e.onEvent(right(450)).stage)
        assertEquals(CueStage.APPROACH, e.onEvent(right(180)).stage)
        val c = e.onEvent(right(40))
        assertEquals(CueStage.NEXT_TURN, c.stage)
        assertEquals(Hand.RIGHT, c.hand)
    }

    @Test fun `同一轉彎點 GPS 跳動不會退回前一階段`() {
        val e = CueEngine()
        e.onEvent(right(190))
        val id = e.current.maneuverId
        val c = e.onEvent(right(210))
        assertEquals(CueStage.APPROACH, c.stage)
        assertEquals(id, c.maneuverId)
    }

    @Test fun `換到新的轉彎點時編號加一`() {
        val e = CueEngine()
        val a = e.onEvent(right(30))
        val b = e.onEvent(NavEvent.Maneuver(Direction.LEFT, 350, "左轉進入勝利路"))
        assertNotEquals(a.maneuverId, b.maneuverId)
        assertEquals(CueStage.PREVIEW, b.stage)
        assertEquals(Hand.LEFT, b.hand)
    }

    @Test fun `同方向同路名但距離突然變大 視為新轉彎點`() {
        val e = CueEngine()
        val a = e.onEvent(right(20))
        val b = e.onEvent(right(400))
        assertNotEquals(a.maneuverId, b.maneuverId)
        assertEquals(CueStage.PREVIEW, b.stage)
    }

    @Test fun `抵達與偏離為雙手 且重複收到不換編號`() {
        val e = CueEngine()
        e.onEvent(right(30))
        val a = e.onEvent(NavEvent.Arrived)
        assertEquals(CueStage.ARRIVED, a.stage)
        assertEquals(Hand.BOTH, a.hand)
        assertEquals(a, e.onEvent(NavEvent.Arrived))

        val r = e.onEvent(NavEvent.Rerouting)
        assertEquals(CueStage.OFF_ROUTE, r.stage)
        assertNotEquals(a.maneuverId, r.maneuverId)
    }

    @Test fun `導航結束回到待機`() {
        val e = CueEngine()
        e.onEvent(right(30))
        assertEquals(CueStage.IDLE, e.onEvent(NavEvent.Ended).stage)
        assertEquals(Hand.NONE, e.current.hand)
    }
}
