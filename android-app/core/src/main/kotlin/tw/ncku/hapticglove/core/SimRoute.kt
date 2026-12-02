package tw.ncku.hapticglove.core

/**
 * 模擬路線：不用真的騎車、也不用 Google Maps，就能讓手套跑完一整段導航。
 * 是提案裡「導航資料來源不穩」的備案，也是 12/16 進度報告「雙手＋模擬導航」的展示方式。
 *
 * @param legs 每一段：先直行 lengthMeters，然後在段尾做 turn；turn 為 null 代表段尾是目的地。
 */
class SimRoute(
    val legs: List<Leg>,
    val speedKmh: Double = 30.0,
) {
    data class Leg(val lengthMeters: Int, val turn: Direction?, val road: String)

    init {
        require(legs.isNotEmpty()) { "路線至少要有一段" }
        require(speedKmh > 0) { "速度要大於 0" }
    }

    val totalMeters: Int = legs.sumOf { it.lengthMeters }

    /** 出發後經過 elapsedMs 毫秒時，應該送出的導航事件。 */
    fun eventAt(elapsedMs: Long): NavEvent {
        val traveled = speedKmh / 3.6 * elapsedMs / 1000.0
        var legEnd = 0.0
        for (leg in legs) {
            legEnd += leg.lengthMeters
            if (traveled < legEnd) {
                val remaining = legEnd - traveled
                val turn = leg.turn
                if (turn == null) {
                    // 最後一段：用直行＋距離表示「往目的地」
                    return NavEvent.Maneuver(Direction.STRAIGHT, roundLikeMaps(remaining), "前往目的地")
                }
                return NavEvent.Maneuver(turn, roundLikeMaps(remaining), "${turn.label}進入${leg.road}")
            }
        }
        return NavEvent.Arrived
    }

    /** 總共要跑多久（毫秒）。 */
    val durationMs: Long get() = (totalMeters / (speedKmh / 3.6) * 1000).toLong()

    companion object {
        /** 仿 Google Maps 的距離顯示：近距離以 10 m、遠距離以 50 m 為單位。 */
        fun roundLikeMaps(meters: Double): Int = when {
            meters < 300 -> (Math.round(meters / 10.0) * 10).toInt()
            else -> (Math.round(meters / 50.0) * 50).toInt()
        }

        /** 預設展示路線：左右手各會輪到，也包含迴轉與微靠右。 */
        fun demo(speedKmh: Double = 30.0) = SimRoute(
            legs = listOf(
                Leg(600, Direction.RIGHT, "大學路"),
                Leg(350, Direction.LEFT, "勝利路"),
                Leg(300, Direction.SLIGHT_RIGHT, "長榮路"),
                Leg(450, Direction.UTURN, "東寧路"),
                Leg(250, Direction.LEFT, "小東路"),
                Leg(200, null, "目的地"),
            ),
            speedKmh = speedKmh,
        )
    }
}
