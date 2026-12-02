package tw.ncku.hapticglove.core

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertIs

class GoogleMapsParserTest {

    private fun maneuver(n: MapsNotification): NavEvent.Maneuver = assertIs(GoogleMapsParser.parse(n))

    @Test fun `中文 標題是距離 內文是指示`() {
        val m = maneuver(MapsNotification(title = "200 公尺", text = "右轉進入大學路", subText = "12 分鐘 · 3.4 公里 · 下午3:41"))
        assertEquals(Direction.RIGHT, m.direction)
        assertEquals(200, m.distanceMeters)
        assertEquals("右轉進入大學路", m.instruction)
    }

    @Test fun `距離與指示在同一行`() {
        val m = maneuver(MapsNotification(title = "150 公尺後左轉", text = "往勝利路"))
        assertEquals(Direction.LEFT, m.direction)
        assertEquals(150, m.distanceMeters)
        assertEquals("左轉 往勝利路", m.instruction)
    }

    @Test fun `公里換算`() {
        assertEquals(1200, GoogleMapsParser.parseDistanceMeters("1.2 公里"))
        assertEquals(1200, GoogleMapsParser.parseDistanceMeters("1.2 km"))
        assertEquals(1200, GoogleMapsParser.parseDistanceMeters("1,200 m"))
        assertEquals(30, GoogleMapsParser.parseDistanceMeters("100 ft"))
        assertNull(GoogleMapsParser.parseDistanceMeters("Main St"))
    }

    @Test fun `不使用 subText 的全程距離`() {
        val m = maneuver(MapsNotification(title = "右轉進入大學路", subText = "3.4 公里"))
        assertNull(m.distanceMeters)
        assertEquals(Direction.RIGHT, m.direction)
    }

    @Test fun `稍微向左轉 判成微靠左而不是左轉`() {
        assertEquals(Direction.SLIGHT_LEFT, maneuver(MapsNotification(title = "80 公尺", text = "稍微向左轉進入長榮路")).direction)
    }

    @Test fun `路名裡的左字不影響判斷`() {
        assertEquals(Direction.RIGHT, maneuver(MapsNotification(title = "300 公尺", text = "右轉進入左營大路")).direction)
    }

    @Test fun `迴轉與圓環`() {
        assertEquals(Direction.UTURN, maneuver(MapsNotification(title = "50 公尺", text = "迴轉")).direction)
        assertEquals(Direction.ROUNDABOUT, maneuver(MapsNotification(title = "100 公尺", text = "在圓環走第 2 個出口")).direction)
    }

    @Test fun `英文介面`() {
        val m = maneuver(MapsNotification(title = "0.3 mi", text = "Turn left onto Main St"))
        assertEquals(Direction.LEFT, m.direction)
        assertEquals(483, m.distanceMeters)
        assertEquals(Direction.SLIGHT_RIGHT, maneuver(MapsNotification(title = "200 m", text = "Slight right toward Exit 3")).direction)
        assertEquals(Direction.KEEP_LEFT, maneuver(MapsNotification(title = "400 m", text = "Keep left at the fork")).direction)
    }

    @Test fun `重新規劃路線與抵達`() {
        assertEquals(NavEvent.Rerouting, GoogleMapsParser.parse(MapsNotification(title = "正在重新規劃路線…")))
        assertEquals(NavEvent.Rerouting, GoogleMapsParser.parse(MapsNotification(title = "Rerouting…")))
        assertEquals(NavEvent.Arrived, GoogleMapsParser.parse(MapsNotification(title = "已抵達目的地")))
    }

    @Test fun `沒有導航資訊時回傳 null`() {
        assertNull(GoogleMapsParser.parse(MapsNotification()))
        assertNull(GoogleMapsParser.parse(MapsNotification(title = "Google 地圖", text = "正在搜尋 GPS 訊號")))
    }

    @Test fun `只有距離沒有方向`() {
        val m = maneuver(MapsNotification(title = "250 公尺", text = "往中正路"))
        assertEquals(Direction.UNKNOWN, m.direction)
        assertEquals(250, m.distanceMeters)
    }
}
