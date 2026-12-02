package tw.ncku.hapticglove.ui.screens

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import tw.ncku.hapticglove.glove.BleGloveClient
import tw.ncku.hapticglove.glove.GloveController
import tw.ncku.hapticglove.glove.GloveScanner
import tw.ncku.hapticglove.ui.AppIcons
import tw.ncku.hapticglove.ui.components.AppCard
import tw.ncku.hapticglove.ui.components.ButtonRow
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.components.IconBadge
import tw.ncku.hapticglove.ui.components.SectionHeader
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand

@Composable
fun GloveRoute() {
    val connection by GloveController.ble.state.collectAsStateWithLifecycle()
    val battery by GloveController.ble.battery.collectAsStateWithLifecycle()
    val packet by GloveController.lastPacket.collectAsStateWithLifecycle()
    var picker by remember { mutableStateOf(false) }

    GloveScreen(
        connection = connection,
        battery = battery,
        lastPacket = packet,
        lastAddress = GloveController.lastAddress,
        onSearch = { picker = true },
        onReconnect = { GloveController.lastAddress?.let(GloveController::connect) },
        onDisconnect = GloveController::disconnect,
    )
    if (picker) DevicePicker(onDismiss = { picker = false })
}

@Composable
fun GloveScreen(
    connection: BleGloveClient.ConnState,
    battery: Int?,
    lastPacket: String,
    lastAddress: String?,
    onSearch: () -> Unit = {},
    onReconnect: () -> Unit = {},
    onDisconnect: () -> Unit = {},
) {
    val status = connection.status
    val color = when (status) {
        BleGloveClient.Status.READY -> Brand.SignalGreen
        BleGloveClient.Status.CONNECTING, BleGloveClient.Status.DISCOVERING -> Brand.Amber
        BleGloveClient.Status.NO_SERVICE -> Brand.SignalRed
        BleGloveClient.Status.DISCONNECTED -> Brand.SignalIdle
    }
    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            AppCard(topBar = color) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconBadge(AppIcons.Bluetooth, color.copy(alpha = 0.16f), color, size = 56.dp)
                    Spacer(Modifier.width(16.dp))
                    Column(Modifier.weight(1f)) {
                        Eyebrow("左手手套（主控）")
                        Text(status.label, style = MaterialTheme.typography.headlineSmall)
                        Text(
                            listOfNotNull(connection.name, connection.address).joinToString(" · ").ifEmpty { "尚未選擇裝置" },
                            style = MaterialTheme.typography.bodySmall,
                            color = AppTheme.extra.muted,
                        )
                    }
                    if (status == BleGloveClient.Status.CONNECTING || status == BleGloveClient.Status.DISCOVERING) {
                        CircularProgressIndicator(Modifier.size(24.dp), strokeWidth = 3.dp)
                    }
                }
                if (battery != null) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(AppIcons.Battery, null, tint = AppTheme.extra.muted, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        LinearProgressIndicator(
                            progress = { battery / 100f },
                            modifier = Modifier.weight(1f).height(8.dp),
                            color = if (battery < 20) Brand.SignalRed else Brand.SignalGreen,
                            trackColor = MaterialTheme.colorScheme.surfaceVariant,
                        )
                        Spacer(Modifier.width(10.dp))
                        Text("$battery%", style = MaterialTheme.typography.labelLarge)
                    }
                }
                if (status == BleGloveClient.Status.NO_SERVICE) {
                    Text("這個裝置沒有手套的服務，可能選錯裝置，或手套韌體版本不符。",
                        style = MaterialTheme.typography.bodySmall, color = Brand.SignalRed)
                }
                ButtonRow {
                    Button(onClick = onSearch, modifier = Modifier.weight(1f)) {
                        Icon(AppIcons.Search, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("搜尋手套")
                    }
                    if (status == BleGloveClient.Status.DISCONNECTED) {
                        OutlinedButton(onClick = onReconnect, enabled = lastAddress != null, modifier = Modifier.weight(1f)) {
                            Text("連回上次")
                        }
                    } else {
                        OutlinedButton(onClick = onDisconnect, modifier = Modifier.weight(1f)) { Text("中斷連線") }
                    }
                }
            }
        }

        item {
            AppCard {
                SectionHeader("怎麼連線", "第一次使用手套")
                ConnectStep("1", "手套開機", "藍燈每 3 秒閃一下，表示正在等手機。")
                ConnectStep("2", "在手機藍牙設定配對", "設定 → 藍牙 → 配對新裝置 → 選「HapticGlove-L」。")
                ConnectStep("3", "回到這裡搜尋", "按「搜尋手套」，從「已配對」清單選它。之後開 App 會記得這隻手套。")
                Text("右手手套不用配對，它會透過左手接收提示。", style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.muted)
            }
        }

        if (lastPacket.isNotEmpty()) {
            item {
                Surface(shape = MaterialTheme.shapes.medium, color = AppTheme.extra.heroBackground) {
                    Column(Modifier.fillMaxWidth().padding(18.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        Eyebrow("最後送出的封包", color = Brand.Amber)
                        Text(lastPacket, fontFamily = FontFamily.Monospace, style = MaterialTheme.typography.titleMedium,
                            color = AppTheme.extra.heroContent)
                        Text("每秒送一次目前狀態；格式見 docs/ble-protocol.md", style = MaterialTheme.typography.bodySmall,
                            color = AppTheme.extra.heroMuted)
                    }
                }
            }
        }
    }
}

@Composable
private fun ConnectStep(number: String, title: String, detail: String) {
    Row(verticalAlignment = Alignment.Top) {
        Surface(shape = RoundedCornerShape(50), color = MaterialTheme.colorScheme.primaryContainer, modifier = Modifier.size(28.dp)) {
            Text(number, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onPrimaryContainer,
                modifier = Modifier.padding(top = 4.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
        }
        Spacer(Modifier.width(12.dp))
        Column {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun DevicePicker(onDismiss: () -> Unit) {
    val scanner = GloveController.scanner
    val results by scanner.results.collectAsStateWithLifecycle()
    val scanning by scanner.scanning.collectAsStateWithLifecycle()
    LifecycleResumeEffect(Unit) {
        scanner.start()
        onPauseOrDispose { scanner.stop() }
    }
    AlertDialog(
        onDismissRequest = onDismiss,
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        title = {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("選擇手套", modifier = Modifier.weight(1f))
                if (scanning) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
            }
        },
        text = {
            if (results.isEmpty()) {
                Text("還沒找到裝置。手套已經在手機藍牙設定配對過的話，會出現在這裡並標示「已配對」。")
            } else {
                LazyColumn(Modifier.heightIn(max = 420.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    items(results, key = { it.address }) { d -> DeviceRow(d) {
                        scanner.stop()
                        GloveController.connect(d.address)
                        onDismiss()
                    } }
                }
            }
        },
        confirmButton = { TextButton(onClick = { scanner.start() }, enabled = !scanning) { Text("重新搜尋") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("關閉") } },
    )
}

@Composable
private fun DeviceRow(d: GloveScanner.Found, onClick: () -> Unit) {
    val accent: Color = if (d.looksLikeGlove) Brand.Amber else AppTheme.extra.muted
    Surface(
        shape = MaterialTheme.shapes.small,
        color = if (d.looksLikeGlove) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceContainerLow,
        border = BorderStroke(1.dp, AppTheme.extra.cardBorder),
        modifier = Modifier.fillMaxWidth().clickable(onClick = onClick),
    ) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            IconBadge(AppIcons.Bluetooth, accent.copy(alpha = 0.18f), accent, size = 36.dp)
            Spacer(Modifier.width(12.dp))
            Column(Modifier.weight(1f)) {
                Text(d.name ?: "（無名稱）", style = MaterialTheme.typography.titleSmall)
                Text(
                    listOfNotNull(if (d.looksLikeGlove) "手套" else null, if (d.bonded) "已配對" else null,
                        d.rssi?.let { "$it dBm" }).joinToString(" · ").ifEmpty { d.address },
                    style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.muted,
                )
            }
        }
    }
}
