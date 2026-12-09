package tw.ncku.hapticglove.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import tw.ncku.hapticglove.ui.BrandMark
import tw.ncku.hapticglove.ui.components.AppCard
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.components.KeyValueRow
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand

@Composable
fun AboutScreen() {
    val context = LocalContext.current
    val version = remember {
        runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull() ?: "—"
    }
    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 40.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Surface(shape = MaterialTheme.shapes.large, color = Brand.Ink) {
                Column(Modifier.fillMaxWidth().padding(24.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                    Eyebrow("單晶片 × 工業設計 合作期末專題", color = Brand.Amber)
                    BrandMark(Modifier.size(width = 120.dp, height = 60.dp))
                    Text("機車用\n觸覺輔助手套", style = MaterialTheme.typography.headlineLarge, color = Brand.Cream)
                    Text("不用看、不用聽，雙手不離把手的導航與手機操控", style = MaterialTheme.typography.bodyMedium,
                        color = AppTheme.extra.heroMuted)
                }
            }
        }
        item {
            AppCard {
                Eyebrow("我們的切入點")
                Text("觸覺，是騎車時唯一空閒的感官", style = MaterialTheme.typography.titleLarge)
                KeyValueRow("視覺", "看路況、號誌、後照鏡")
                KeyValueRow("聽覺", "聽車流、喇叭、風切聲")
                KeyValueRow("觸覺", "閒置 → 用震動提供導航輔助")
            }
        }
        item {
            AppCard {
                Eyebrow("系統架構")
                ArchBox("手機（Android）", "本 App：讀取 Google Maps 導航通知", Brand.Amber)
                ArchArrow("BLE：轉彎方向＋距離 ／ 媒體鍵")
                ArchBox("左手手套（主控）", "ESP32：BLE 主控、播放按鈕、震動、燈號", Brand.AmberDeep)
                ArchArrow("ESP-NOW：提示指令")
                ArchBox("右手手套", "ESP32-C3：震動、燈號、音量按鈕", Brand.AmberDeep)
            }
        }
        item {
            AppCard {
                Eyebrow("版本資訊")
                KeyValueRow("App", version)
                KeyValueRow("協定", "BLE v1（docs/ble-protocol.md）")
                KeyValueRow("團隊", "第九組")
                KeyValueRow("圖示", "Material Icons（Apache License 2.0）")
            }
        }
    }
}

@Composable
private fun ArchBox(title: String, detail: String, accent: Color) {
    Surface(
        shape = MaterialTheme.shapes.small,
        color = MaterialTheme.colorScheme.surfaceContainerLowest,
        border = BorderStroke(1.5.dp, accent),
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(14.dp)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun ArchArrow(label: String) {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
        Text("↓  $label", style = MaterialTheme.typography.labelMedium, color = AppTheme.extra.eyebrow,
            textAlign = TextAlign.Center)
    }
}
