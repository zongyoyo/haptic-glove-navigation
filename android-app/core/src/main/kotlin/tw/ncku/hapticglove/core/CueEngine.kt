package tw.ncku.hapticglove.core

/** 提示階段，對應提案簡報「導航輔助提示」四個階段。code 即 BLE 封包裡的 stage 欄位。 */
enum class CueStage(val code: Int, val label: String) {
    IDLE(0, "待機"),
    PREVIEW(1, "遠距預告"),
    APPROACH(2, "接近路口"),
    NEXT_TURN(3, "就是下一個路口"),
    ARRIVED(4, "抵達"),
    OFF_ROUTE(5, "偏離路線");

    companion object {
        fun fromCode(code: Int): CueStage? = entries.firstOrNull { it.code == code }
    }
}

/** 階段切換的距離門檻（公尺）。之後可依實測調整。 */
data class CueConfig(
    val previewMeters: Int = 500,
    val approachMeters: Int = 200,
    val nextTurnMeters: Int = 50,
    /** 距離突然變大超過這個值，視為已經過上一個轉彎、換到新的轉彎點。 */
    val newManeuverJumpMeters: Int = 80,
)

/** 送給手套的指令。 */
data class GloveCommand(
    val stage: CueStage,
    val direction: Direction,
    val distanceMeters: Int?,
    val hand: Hand,
    /** 轉彎點編號（0–255 循環）。韌體用 (stage, maneuverId) 改變與否決定一次性提示要不要再播。 */
    val maneuverId: Int,
) {
    companion object {
        val IDLE = GloveCommand(CueStage.IDLE, Direction.UNKNOWN, null, Hand.NONE, 0)
    }
}

/**
 * 把導航事件轉成手套指令的狀態機。
 *
 * - 同一個轉彎點內，階段只會往前（預告 → 接近 → 下一個路口），不會因 GPS 跳動退回去。
 * - 換到新的轉彎點（方向或指示文字改變、距離突然變大）時 maneuverId 加一，階段重新計算。
 * - 抵達、偏離：雙手提示，並開始新的編號。
 */
class CueEngine(private val config: CueConfig = CueConfig()) {

    var current: GloveCommand = GloveCommand.IDLE
        private set

    private var maneuverId = 0
    private var lastManeuver: NavEvent.Maneuver? = null

    fun onEvent(event: NavEvent): GloveCommand {
        current = when (event) {
            is NavEvent.Maneuver -> onManeuver(event)
            NavEvent.Arrived -> special(CueStage.ARRIVED)
            NavEvent.Rerouting -> special(CueStage.OFF_ROUTE)
            NavEvent.Ended -> {
                lastManeuver = null
                GloveCommand.IDLE.copy(maneuverId = maneuverId)
            }
        }
        return current
    }

    fun reset() {
        lastManeuver = null
        current = GloveCommand.IDLE.copy(maneuverId = maneuverId)
    }

    private fun special(stage: CueStage): GloveCommand {
        // 同一個抵達／偏離狀態重複收到時，不要一直換編號（避免韌體重播）
        if (current.stage == stage && lastManeuver == null) return current
        lastManeuver = null
        maneuverId = (maneuverId + 1) and 0xFF
        return GloveCommand(stage, Direction.UNKNOWN, null, Hand.BOTH, maneuverId)
    }

    private fun onManeuver(m: NavEvent.Maneuver): GloveCommand {
        val prev = lastManeuver
        val isNew = prev == null ||
            prev.direction != m.direction ||
            prev.instruction != m.instruction ||
            (m.distanceMeters != null && prev.distanceMeters != null &&
                m.distanceMeters > prev.distanceMeters + config.newManeuverJumpMeters)
        lastManeuver = m

        val distanceStage = stageForDistance(m.distanceMeters)
        val stage = if (isNew) {
            maneuverId = (maneuverId + 1) and 0xFF
            distanceStage
        } else {
            // 同一個轉彎點：只前進不後退
            if (current.stage in progressStages && distanceStage.ordinal < current.stage.ordinal) current.stage
            else distanceStage
        }
        val hand = if (stage == CueStage.IDLE) Hand.NONE else m.direction.hand
        return GloveCommand(stage, m.direction, m.distanceMeters, hand, maneuverId)
    }

    private fun stageForDistance(d: Int?): CueStage = when {
        d == null -> CueStage.PREVIEW
        d <= config.nextTurnMeters -> CueStage.NEXT_TURN
        d <= config.approachMeters -> CueStage.APPROACH
        d <= config.previewMeters -> CueStage.PREVIEW
        else -> CueStage.IDLE
    }

    private companion object {
        val progressStages = setOf(CueStage.PREVIEW, CueStage.APPROACH, CueStage.NEXT_TURN)
    }
}
