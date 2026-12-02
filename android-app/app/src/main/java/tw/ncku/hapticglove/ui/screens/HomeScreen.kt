package tw.ncku.hapticglove.ui.screens

import android.content.Context
import android.content.Intent
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import tw.ncku.hapticglove.core.GloveCommand
import tw.ncku.hapticglove.glove.BleGloveClient
import tw.ncku.hapticglove.glove.BlePermissions
import tw.ncku.hapticglove.glove.GloveController
import tw.ncku.hapticglove.nav.NavHub
import tw.ncku.hapticglove.nav.NavSource
import tw.ncku.hapticglove.ui.AppIcons
import tw.ncku.hapticglove.ui.AppPrefs
import tw.ncku.hapticglove.ui.Screen
import tw.ncku.hapticglove.ui.components.AppCard
import tw.ncku.hapticglove.ui.components.ButtonRow
import tw.ncku.hapticglove.ui.components.CueHero
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.components.IconBadge
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand

data class HomeUiState(
    val command: GloveCommand = GloveCommand.IDLE,
    val mode: NavSource = NavSource.MAPS,
    val connection: BleGloveClient.ConnState = BleGloveClient.ConnState(BleGloveClient.Status.DISCONNECTED),
    val battery: Int? = null,
    val permissionsOk: Boolean = true,
    val notificationAccessOk: Boolean = true,
    val showFirstUseTip: Boolean = false,
    val simRunning: Boolean = false,
    val simSpeedKmh: Float = 30f,
)

class HomeActions(
    val grantPermissions: () -> Unit = {},
    val openNotificationAccess: () -> Unit = {},
    val dismissTip: () -> Unit = {},
    val open: (Screen) -> Unit = {},
    val useMaps: () -> Unit = {},
    val useSim: () -> Unit = {},
    val setSimSpeed: (Float) -> Unit = {},
    val startSim: () -> Unit = {},
    val stopSim: () -> Unit = {},
    val offRoute: () -> Unit = {},
)

@Composable
fun HomeRoute(onOpen: (Screen) -> Unit) {
    val context = LocalContext.current
    val command by GloveController.command.collectAsStateWithLifecycle()
    val mode by NavHub.mode.collectAsStateWithLifecycle()
    val connection by GloveController.ble.state.collectAsStateWithLifecycle()
    val battery by GloveController.ble.battery.collectAsStateWithLifecycle()
    val simRunning by GloveController.simRunning.collectAsStateWithLifecycle()
    val simSpeed by GloveController.simSpeedKmh.collectAsStateWithLifecycle()

    var permsOk by remember { mutableStateOf(BlePermissions.allGranted(context)) }
    var accessOk by remember { mutableStateOf(hasNotificationAccess(context)) }
    var tip by remember { mutableStateOf(!AppPrefs.helpSeen(context)) }
    LifecycleResumeEffect(Unit) {
        permsOk = BlePermissions.allGranted(context)
        accessOk = hasNotificationAccess(context)
        onPauseOrDispose { }
    }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        permsOk = BlePermissions.allGranted(context)
    }

    HomeScreen(
        state = HomeUiState(command, mode, connection, battery, permsOk, accessOk, tip, simRunning, simSpeed),
        actions = HomeActions(
            grantPermissions = { launcher.launch(BlePermissions.required) },
            openNotificationAccess = { context.startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) },
            dismissTip = {
                tip = false
                AppPrefs.setHelpSeen(context)
            },
            open = onOpen,
            useMaps = GloveController::useMaps,
            useSim = { NavHub.setMode(NavSource.SIM) },
            setSimSpeed = GloveController::setSimSpeed,
            startSim = GloveController::startSim,
            stopSim = GloveController::stopSim,
            offRoute = GloveController::simulateOffRoute,
        ),
    )
}

fun hasNotificationAccess(context: Context): Boolean =
    Settings.Secure.getString(context.contentResolver, "enabled_notification_listeners")
        ?.contains(context.packageName) == true

@Composable
fun HomeScreen(state: HomeUiState, actions: HomeActions) {
    LazyColumn(
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 4.dp, bottom = 32.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        if (!state.permissionsOk || !state.notificationAccessOk) {
            item { SetupCard(state, actions) }
        }
        if (state.showFirstUseTip) {
            item { FirstUseTip(actions) }
        }
        item { CueHero(state.command, state.mode.label) }
        item { GloveStatusRow(state, onClick = { actions.open(Screen.GLOVE) }) }
        item { SourceCard(state, actions) }
    }
}

@Composable
private fun SetupCard(state: HomeUiState, actions: HomeActions) {
    AppCard(topBar = Brand.SignalYellow) {
        Eyebrow("初次設定")
        Text("還差一步就能開始", style = MaterialTheme.typography.titleLarge)
        if (!state.permissionsOk) {
            SetupStep("藍牙與通知權限", "連線手套、在狀態列顯示運作中")
            Button(onClick = actions.grantPermissions, modifier = Modifier.fillMaxWidth()) { Text("授予權限") }
        }
        if (!state.notificationAccessOk) {
            SetupStep("通知存取權", "讀取 Google Maps 的轉彎資訊。在清單中找到「觸覺手套導航」並開啟")
            OutlinedButton(onClick = actions.openNotificationAccess, modifier = Modifier.fillMaxWidth()) {
                Text("開啟通知存取權設定")
            }
        }
    }
}

@Composable
private fun SetupStep(title: String, detail: String) {
    Row(verticalAlignment = Alignment.Top) {
        Icon(AppIcons.Warning, null, tint = Brand.AmberDeep, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(10.dp))
        Column {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = AppTheme.extra.muted)
        }
    }
}

@Composable
private fun FirstUseTip(actions: HomeActions) {
    Surface(shape = MaterialTheme.shapes.medium, color = MaterialTheme.colorScheme.primaryContainer) {
        Row(Modifier.fillMaxWidth().clickable { actions.open(Screen.HELP) }, verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f).padding(18.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Eyebrow("第一次使用？")
                Text("三分鐘看懂手套怎麼提示", style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onPrimaryContainer)
                Text("點這裡打開使用說明 →", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onPrimaryContainer)
            }
            IconButton(onClick = actions.dismissTip) {
                Icon(AppIcons.Close, contentDescription = "不再顯示", tint = MaterialTheme.colorScheme.onPrimaryContainer)
            }
        }
    }
}

private fun statusColor(status: BleGloveClient.Status): Color = when (status) {
    BleGloveClient.Status.READY -> Brand.SignalGreen
    BleGloveClient.Status.CONNECTING, BleGloveClient.Status.DISCOVERING -> Brand.Amber
    BleGloveClient.Status.NO_SERVICE -> Brand.SignalRed
    BleGloveClient.Status.DISCONNECTED -> Brand.SignalIdle
}

@Composable
private fun GloveStatusRow(state: HomeUiState, onClick: () -> Unit) {
    val status = state.connection.status
    val color = statusColor(status)
    AppCard(modifier = Modifier.clickable(onClick = onClick)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            IconBadge(AppIcons.Bluetooth, background = color.copy(alpha = 0.16f), tint = color)
            Spacer(Modifier.width(14.dp))
            Column(Modifier.weight(1f)) {
                Text("左手手套", style = MaterialTheme.typography.labelMedium, color = AppTheme.extra.muted)
                Text(status.label, style = MaterialTheme.typography.titleMedium)
                val detail = listOfNotNull(
                    state.connection.name,
                    state.battery?.let { "電量 $it%" },
                ).joinToString(" · ")
                Text(
                    detail.ifEmpty { if (status == BleGloveClient.Status.DISCONNECTED) "點這裡連線手套" else "" },
                    style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.muted,
                )
            }
            Icon(AppIcons.ChevronRight, null, tint = AppTheme.extra.muted)
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun SourceCard(state: HomeUiState, actions: HomeActions) {
    AppCard {
        Eyebrow("導航來源")
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            val options = listOf(NavSource.MAPS to actions.useMaps, NavSource.SIM to actions.useSim)
            options.forEachIndexed { i, (source, onClick) ->
                SegmentedButton(
                    selected = state.mode == source,
                    onClick = onClick,
                    shape = SegmentedButtonDefaults.itemShape(i, options.size),
                    colors = SegmentedButtonDefaults.colors(
                        activeContainerColor = MaterialTheme.colorScheme.primaryContainer,
                        activeContentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    ),
                ) { Text(source.label) }
            }
        }
        if (state.mode == NavSource.MAPS) {
            Text("在 Google Maps 設定目的地並開始導航，轉彎資訊會自動傳到手套。App 可以留在背景、螢幕可以關閉。",
                style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            Row(verticalAlignment = Alignment.CenterVertically) {
                val ok = state.notificationAccessOk
                Icon(if (ok) AppIcons.Check else AppIcons.Warning, null,
                    tint = if (ok) Brand.SignalGreen else Brand.SignalRed, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(if (ok) "通知存取權已開啟" else "尚未開啟通知存取權，讀不到導航資訊",
                    style = MaterialTheme.typography.labelLarge)
            }
        } else {
            Text("跑一段約 2.2 公里的示範路線（右轉、左轉、微靠右、迴轉、抵達），不用出門也能熟悉震動節奏。",
                style = MaterialTheme.typography.bodyMedium, color = AppTheme.extra.muted)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("模擬車速", style = MaterialTheme.typography.labelLarge, modifier = Modifier.weight(1f))
                Text("${state.simSpeedKmh.toInt()} km/h", style = MaterialTheme.typography.titleMedium,
                    color = AppTheme.extra.eyebrow)
            }
            @Suppress("DEPRECATION")
            Slider(value = state.simSpeedKmh, onValueChange = actions.setSimSpeed, valueRange = 10f..120f,
                enabled = !state.simRunning)
            ButtonRow {
                if (state.simRunning) {
                    Button(
                        onClick = actions.stopSim,
                        modifier = Modifier.weight(1f),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = MaterialTheme.colorScheme.inverseSurface,
                            contentColor = MaterialTheme.colorScheme.inverseOnSurface,
                        ),
                    ) {
                        Icon(AppIcons.Stop, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("停止")
                    }
                } else {
                    Button(onClick = actions.startSim, modifier = Modifier.weight(1f)) {
                        Icon(AppIcons.Play, null, Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("開始模擬")
                    }
                }
                OutlinedButton(onClick = actions.offRoute, enabled = state.simRunning, modifier = Modifier.weight(1f)) {
                    Text("模擬偏離")
                }
            }
        }
    }
}
