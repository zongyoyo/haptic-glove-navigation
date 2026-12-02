package tw.ncku.hapticglove.ui.screens

import android.content.ClipData
import android.content.ClipboardManager
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import tw.ncku.hapticglove.nav.NavHub
import tw.ncku.hapticglove.nav.RawMapsNotification
import tw.ncku.hapticglove.ui.components.ButtonRow
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.components.SectionHeader
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun LogRoute() {
    val context = LocalContext.current
    val log by NavHub.rawLog.collectAsStateWithLifecycle()
    LogScreen(
        log = log,
        onCopy = { text ->
            context.getSystemService(ClipboardManager::class.java)
                .setPrimaryClip(ClipData.newPlainText("maps-log", text))
        },
        onClear = NavHub::clearLog,
    )
}

@Composable
fun LogScreen(log: List<RawMapsNotification>, onCopy: (String) -> Unit = {}, onClear: () -> Unit = {}) {
    val fmt = remember { SimpleDateFormat("HH:mm:ss", Locale.getDefault()) }
    fun render(e: RawMapsNotification) = "${fmt.format(Date(e.atMillis))}  nav=${e.isNavigation}\n${e.extrasDump}→ ${e.parsed}"

    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            SectionHeader("開發者工具", "Google Maps 通知紀錄",
                subtitle = "記錄最近 50 則 Google Maps 通知的原始內容，用來對照與調整解析規則。實際導航一段路後按「全部複製」，貼給開發者即可。")
        }
        item {
            ButtonRow {
                Button(onClick = { onCopy(log.joinToString("\n----\n", transform = ::render)) },
                    enabled = log.isNotEmpty(), modifier = Modifier.weight(1f)) { Text("全部複製（${log.size}）") }
                OutlinedButton(onClick = onClear, enabled = log.isNotEmpty(), modifier = Modifier.weight(1f)) { Text("清除") }
            }
        }
        if (log.isEmpty()) {
            item {
                Text("目前沒有紀錄。開啟通知存取權並在 Google Maps 開始導航後就會出現。",
                    style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            }
        }
        items(log.take(20)) { e ->
            Surface(shape = MaterialTheme.shapes.small, color = AppTheme.extra.heroBackground) {
                Column(Modifier.fillMaxWidth().padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Row {
                        Eyebrow(fmt.format(Date(e.atMillis)), color = Brand.Amber)
                        Spacer(Modifier.width(10.dp))
                        Eyebrow(if (e.isNavigation) "導航通知" else "其他通知", color = AppTheme.extra.heroMuted)
                    }
                    Text(e.extrasDump.trimEnd(), fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.heroContent)
                    Text("→ ${e.parsed}", fontFamily = FontFamily.Monospace,
                        style = MaterialTheme.typography.bodySmall, color = Brand.Amber)
                }
            }
        }
    }
}
