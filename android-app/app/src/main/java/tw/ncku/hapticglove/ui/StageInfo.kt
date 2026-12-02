package tw.ncku.hapticglove.ui

import tw.ncku.hapticglove.core.CueStage

/** 各提示階段給使用者看的說明（使用說明、震動測試共用；內容對應提案簡報與韌體 cue_player.cpp）。 */
data class StageInfo(
    val stage: CueStage,
    val number: String,
    val title: String,
    val whenText: String,
    val vibration: String,
    val light: String,
)

val stageGuide = listOf(
    StageInfo(CueStage.PREVIEW, "01", "遠距預告", "距離轉彎約 500 公尺", "單次短震", "黃燈慢閃"),
    StageInfo(CueStage.APPROACH, "02", "接近路口", "約 200 公尺內", "間斷短震，越近越密", "黃燈，越近閃越快"),
    StageInfo(CueStage.NEXT_TURN, "03", "就是下一個路口", "約 50 公尺內", "長−短−長，重複", "綠燈"),
    StageInfo(CueStage.ARRIVED, "04", "抵達目的地", "雙手同時", "兩下＋一長", "綠燈"),
    StageInfo(CueStage.OFF_ROUTE, "05", "偏離路線", "雙手同時", "急促五下", "紅燈"),
)
