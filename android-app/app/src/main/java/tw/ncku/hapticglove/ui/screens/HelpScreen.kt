package tw.ncku.hapticglove.ui.screens

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tw.ncku.hapticglove.ui.AppIcons
import tw.ncku.hapticglove.ui.AppPrefs
import tw.ncku.hapticglove.ui.Screen
import tw.ncku.hapticglove.ui.components.AppCard
import tw.ncku.hapticglove.ui.components.ColorLegend
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.components.KeyValueRow
import tw.ncku.hapticglove.ui.components.SectionHeader
import tw.ncku.hapticglove.ui.stageGuide
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand
import tw.ncku.hapticglove.ui.theme.NumeralStyle
import tw.ncku.hapticglove.ui.theme.signalColor

private data class Step(val number: String, val title: String, val body: String, val action: Pair<String, Screen>? = null)

private val steps = listOf(
    Step("01", "開啟權限",
        "在「導航」頁按「授予權限」，再到系統設定開啟「通知存取權」。App 要靠它讀取 Google Maps 的轉彎資訊。"),
    Step("02", "配對手套",
        "左手手套開機（藍燈每 3 秒閃一下），到手機「設定 → 藍牙」配對「HapticGlove-L」，再到 App 的「手套連線」頁選它。右手不用配對。",
        "前往手套連線" to Screen.GLOVE),
    Step("03", "開始導航",
        "在 Google Maps 設定目的地並按「開始」。App 會自動把轉彎資訊傳到手套，可以留在背景、螢幕也可以關掉。"),
    Step("04", "戴上出發",
        "跟著手上的震動騎就好。第一次使用建議先用「震動測試」或首頁的「模擬路線」熟悉節奏。",
        "前往震動測試" to Screen.TEST),
)

private data class Faq(val q: String, val a: String)

private val faqs = listOf(
    Faq("手套完全不震？",
        "先看「手套連線」是否顯示「已連線」，再到「震動測試」按一下。都沒反應的話，確認手套有電並重新開機。"),
    Faq("開始導航了，「目前提示」卻一直是待機？",
        "確認通知存取權已開啟，且 Google Maps 是在「導航中」而不是只顯示路線。距離下一個轉彎超過 500 公尺時本來就不會提示。"),
    Faq("左手正常、右手不震？",
        "右手藍燈每 3 秒閃一下，代表收不到左手。確認兩隻手套都已開機；轉彎方向是左邊時也只有左手會震。"),
    Faq("找不到手套？",
        "已在手機藍牙設定配對過的手套會出現在清單並標示「已配對」。沒有的話，先到手機藍牙設定配對「HapticGlove-L」。"),
    Faq("App 在背景會被關掉？",
        "部分手機會限制背景程式。請到系統設定 → 應用程式 → 觸覺手套導航 → 電池，改成「不限制」。"),
)

@Composable
fun HelpScreen(onOpen: (Screen) -> Unit) {
    val context = LocalContext.current
    LaunchedEffect(Unit) { AppPrefs.setHelpSeen(context) }

    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 40.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item { HelpHero() }

        // ---- 四步驟 ----
        item { SectionHeader("開始使用", "四個步驟", modifier = Modifier.padding(top = 10.dp)) }
        items(steps, key = { it.number }) { s -> StepCard(s, onOpen) }

        // ---- 提示怎麼讀 ----
        item {
            SectionHeader("提示怎麼讀", "哪隻手震，就往哪邊轉",
                subtitle = "左轉震左手、右轉震右手；抵達與偏離時雙手一起震。不同階段用「節奏」區分，而不是強弱——把手本身就在震，節奏比較好分辨。",
                modifier = Modifier.padding(top = 10.dp))
        }
        items(stageGuide, key = { "stage-${it.number}" }) { info ->
            AppCard(topBar = info.stage.signalColor(), contentPadding = PaddingValues(16.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(info.number, style = NumeralStyle.copy(fontSize = 26.sp), color = AppTheme.extra.eyebrow)
                    Spacer(Modifier.width(12.dp))
                    Column(Modifier.weight(1f)) {
                        Text(info.title, style = MaterialTheme.typography.titleMedium)
                        Text(info.whenText, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
                    }
                }
                KeyValueRow("震動", info.vibration, keyWidth = 48.dp)
                KeyValueRow("燈號", info.light, keyWidth = 48.dp)
            }
        }

        // ---- 按鈕 ----
        item {
            SectionHeader("拇指按鈕", "左右手各一顆，不放開把手就能控制音樂", modifier = Modifier.padding(top = 10.dp))
        }
        item {
            AppCard {
                Eyebrow("左手按鈕")
                KeyValueRow("按 1 下", "播放／暫停")
                KeyValueRow("按 2 下", "下一首")
                KeyValueRow("按 3 下", "上一首")
                HorizontalDivider(color = AppTheme.extra.cardBorder)
                Eyebrow("右手按鈕")
                KeyValueRow("按 1 下", "音量＋")
                KeyValueRow("按 2 下", "音量－")
                KeyValueRow("長按", "靜音")
                HorizontalDivider(color = AppTheme.extra.cardBorder)
                Text("按下時該隻手套會輕震一下確認。來電時按左手一下可接聽（依手機而定）；通話中不會切歌，避免誤觸。",
                    style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }

        // ---- 燈號 ----
        item {
            SectionHeader("手背燈號", "用眼角餘光就看得到", modifier = Modifier.padding(top = 10.dp))
        }
        item {
            AppCard {
                ColorLegend(Brand.SignalWhite, "白燈＋震兩下", "剛開機")
                ColorLegend(Brand.SignalBlue, "藍燈每 3 秒閃一下", "等待連線（左手：等手機；右手：等左手）")
                ColorLegend(Brand.SignalYellow, "黃燈", "預告、接近路口（越近閃越快）")
                ColorLegend(Brand.SignalGreen, "綠燈", "就是下一個路口，或已抵達")
                ColorLegend(Brand.SignalRed, "紅燈", "偏離路線，正在重新規劃")
                ColorLegend(Brand.SignalOrange, "橘燈閃", "右手手套電量不足，請充電")
            }
        }

        // ---- 常見問題 ----
        item {
            SectionHeader("常見問題", "遇到狀況先看這裡", modifier = Modifier.padding(top = 10.dp))
        }
        items(faqs, key = { it.q }) { FaqCard(it) }

        item { SafetyCard() }
    }
}

@Composable
private fun HelpHero() {
    Surface(shape = MaterialTheme.shapes.large, color = AppTheme.extra.heroBackground) {
        Column(Modifier.fillMaxWidth().padding(24.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Eyebrow("使用說明", color = Brand.Amber)
            Text("不用看、不用聽，\n讓手告訴你往哪轉", style = MaterialTheme.typography.headlineMedium,
                color = AppTheme.extra.heroContent)
            Text("觸覺手套把 Google Maps 的轉彎提示變成震動與燈號，騎車時雙手不離把手。",
                style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.heroMuted)
        }
    }
}

@Composable
private fun StepCard(step: Step, onOpen: (Screen) -> Unit) {
    AppCard {
        Row(verticalAlignment = Alignment.Top) {
            Text(step.number, style = NumeralStyle.copy(fontSize = 34.sp), color = AppTheme.extra.eyebrow)
            Spacer(Modifier.width(16.dp))
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(step.title, style = MaterialTheme.typography.titleLarge)
                Text(step.body, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
                step.action?.let { (label, screen) ->
                    TextButton(onClick = { onOpen(screen) }, contentPadding = PaddingValues(0.dp)) {
                        Text("$label →", color = AppTheme.extra.eyebrow)
                    }
                }
            }
        }
    }
}

@Composable
private fun FaqCard(faq: Faq) {
    var open by remember { mutableStateOf(false) }
    AppCard(modifier = Modifier.clickable { open = !open }, contentPadding = PaddingValues(16.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(faq.q, style = MaterialTheme.typography.titleSmall, modifier = Modifier.weight(1f))
            Icon(AppIcons.ExpandMore, contentDescription = if (open) "收起" else "展開",
                tint = AppTheme.extra.muted, modifier = Modifier.size(22.dp).rotate(if (open) 180f else 0f))
        }
        AnimatedVisibility(open) {
            Text(faq.a, style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun SafetyCard() {
    Surface(shape = MaterialTheme.shapes.medium, color = Brand.Amber) {
        Row(Modifier.fillMaxWidth().padding(20.dp), verticalAlignment = Alignment.Top) {
            Icon(AppIcons.Shield, null, tint = Brand.Ink, modifier = Modifier.size(24.dp))
            Spacer(Modifier.width(14.dp))
            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("安全第一", style = MaterialTheme.typography.titleMedium, color = Brand.Ink)
                Text("手套只是輔助，請依實際路況與號誌行駛。配對、設定與測試請在停車時完成，騎車時不要操作手機。",
                    style = MaterialTheme.typography.bodyMedium, color = Brand.Ink)
            }
        }
    }
}
