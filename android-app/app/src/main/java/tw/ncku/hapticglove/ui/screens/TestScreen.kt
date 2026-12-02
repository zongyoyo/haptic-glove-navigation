package tw.ncku.hapticglove.ui.screens

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import tw.ncku.hapticglove.core.CueStage
import tw.ncku.hapticglove.core.Hand
import tw.ncku.hapticglove.glove.BleGloveClient
import tw.ncku.hapticglove.glove.GloveController
import tw.ncku.hapticglove.ui.AppIcons
import tw.ncku.hapticglove.ui.StageInfo
import tw.ncku.hapticglove.ui.components.AppCard
import tw.ncku.hapticglove.ui.components.ButtonRow
import tw.ncku.hapticglove.ui.components.Callout
import tw.ncku.hapticglove.ui.components.KeyValueRow
import tw.ncku.hapticglove.ui.components.SectionHeader
import tw.ncku.hapticglove.ui.stageGuide
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.NumeralStyle
import tw.ncku.hapticglove.ui.theme.signalColor

@Composable
fun TestRoute() {
    val connection by GloveController.ble.state.collectAsStateWithLifecycle()
    TestScreen(connected = connection.status == BleGloveClient.Status.READY, onTest = GloveController::test)
}

@Composable
fun TestScreen(connected: Boolean, onTest: (CueStage, Hand) -> Unit = { _, _ -> }) {
    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            SectionHeader(
                eyebrow = "練習",
                title = "先熟悉每一種震動",
                subtitle = "按下按鈕，手套會立刻播放該階段的震動與燈號，4 秒後恢復成導航狀態。",
            )
        }
        if (!connected) {
            item { Callout("手套尚未連線，按鈕會沒有反應。請先到「手套連線」。", icon = AppIcons.Warning) }
        }
        items(stageGuide, key = { it.stage }) { info -> StageTestCard(info, onTest) }
        item {
            OutlinedButton(onClick = { onTest(CueStage.IDLE, Hand.NONE) }, modifier = Modifier.fillMaxWidth()) {
                Text("全部停止")
            }
        }
    }
}

@Composable
private fun StageTestCard(info: StageInfo, onTest: (CueStage, Hand) -> Unit) {
    AppCard(topBar = info.stage.signalColor()) {
        Row(verticalAlignment = Alignment.Bottom) {
            Text(info.number, style = NumeralStyle.copy(fontSize = MaterialTheme.typography.headlineMedium.fontSize),
                color = AppTheme.extra.eyebrow)
            Spacer(Modifier.width(12.dp))
            Column {
                Text(info.title, style = MaterialTheme.typography.titleLarge)
                Text(info.whenText, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
            }
        }
        KeyValueRow("震動", info.vibration, keyWidth = 48.dp)
        KeyValueRow("燈號", info.light, keyWidth = 48.dp)
        val bothHands = info.stage == CueStage.ARRIVED || info.stage == CueStage.OFF_ROUTE
        ButtonRow {
            if (bothHands) {
                Button(onClick = { onTest(info.stage, Hand.BOTH) }, modifier = Modifier.weight(1f)) { Text("雙手試震") }
            } else {
                Button(onClick = { onTest(info.stage, Hand.LEFT) }, modifier = Modifier.weight(1f)) { Text("左手") }
                Button(
                    onClick = { onTest(info.stage, Hand.RIGHT) },
                    modifier = Modifier.weight(1f),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.inverseSurface,
                        contentColor = MaterialTheme.colorScheme.inverseOnSurface,
                    ),
                ) { Text("右手") }
            }
        }
    }
}

