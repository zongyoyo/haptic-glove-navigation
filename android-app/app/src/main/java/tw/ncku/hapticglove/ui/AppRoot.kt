package tw.ncku.hapticglove.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationDrawerItem
import androidx.compose.material3.NavigationDrawerItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import tw.ncku.hapticglove.ui.components.Eyebrow
import tw.ncku.hapticglove.ui.screens.AboutScreen
import tw.ncku.hapticglove.ui.screens.GloveRoute
import tw.ncku.hapticglove.ui.screens.HelpScreen
import tw.ncku.hapticglove.ui.screens.HomeRoute
import tw.ncku.hapticglove.ui.screens.LogRoute
import tw.ncku.hapticglove.ui.screens.TestRoute
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand

/** 選單裡的頁面。 */
enum class Screen(val title: String, val icon: ImageVector, val group: String) {
    HOME("導航", AppIcons.Navigation, "主要功能"),
    GLOVE("手套連線", AppIcons.Bluetooth, "主要功能"),
    TEST("震動測試", AppIcons.Vibration, "主要功能"),
    HELP("使用說明", AppIcons.Help, "說明"),
    ABOUT("關於專題", AppIcons.Info, "說明"),
    LOG("通知紀錄", AppIcons.Code, "開發者工具"),
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun AppRoot(initialScreen: Screen = Screen.HOME, initialDrawerOpen: Boolean = false) {
    val drawerState = rememberDrawerState(if (initialDrawerOpen) DrawerValue.Open else DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    var screen by rememberSaveable { mutableStateOf(initialScreen) }

    fun open(s: Screen) {
        screen = s
        scope.launch { drawerState.close() }
    }

    // 返回鍵：先關選單，再回首頁，最後才離開 App
    BackHandler(enabled = drawerState.isOpen || screen != Screen.HOME) {
        if (drawerState.isOpen) scope.launch { drawerState.close() } else screen = Screen.HOME
    }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = { AppDrawer(current = screen, onSelect = ::open) },
    ) {
        Scaffold(
            containerColor = MaterialTheme.colorScheme.background,
            topBar = {
                TopAppBar(
                    title = {
                        Column {
                            if (screen == Screen.HOME) Eyebrow("觸覺手套導航")
                            Text(if (screen == Screen.HOME) "騎車，不用看手機" else screen.title,
                                style = MaterialTheme.typography.titleLarge)
                        }
                    },
                    navigationIcon = {
                        IconButton(onClick = { scope.launch { drawerState.open() } }) {
                            Icon(AppIcons.Menu, contentDescription = "開啟選單")
                        }
                    },
                    colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.background),
                )
            },
        ) { padding ->
            Box(Modifier.fillMaxSize().padding(padding)) {
                when (screen) {
                    Screen.HOME -> HomeRoute(onOpen = ::open)
                    Screen.GLOVE -> GloveRoute()
                    Screen.TEST -> TestRoute()
                    Screen.HELP -> HelpScreen(onOpen = ::open)
                    Screen.ABOUT -> AboutScreen()
                    Screen.LOG -> LogRoute()
                }
            }
        }
    }
}

@Composable
private fun AppDrawer(current: Screen, onSelect: (Screen) -> Unit) {
    ModalDrawerSheet(drawerContainerColor = MaterialTheme.colorScheme.surfaceContainerLow) {
        Column(Modifier.verticalScroll(rememberScrollState())) {
            DrawerHeader()
            Spacer(Modifier.height(8.dp))
            Screen.entries.groupBy { it.group }.forEach { (group, items) ->
                Eyebrow(group, Modifier.padding(start = 28.dp, top = 16.dp, bottom = 6.dp))
                items.forEach { s ->
                    NavigationDrawerItem(
                        label = { Text(s.title, style = MaterialTheme.typography.titleSmall) },
                        icon = { Icon(s.icon, contentDescription = null) },
                        selected = s == current,
                        onClick = { onSelect(s) },
                        modifier = Modifier.padding(horizontal = 12.dp),
                        colors = NavigationDrawerItemDefaults.colors(
                            selectedContainerColor = MaterialTheme.colorScheme.primaryContainer,
                            selectedIconColor = MaterialTheme.colorScheme.onPrimaryContainer,
                            selectedTextColor = MaterialTheme.colorScheme.onPrimaryContainer,
                        ),
                    )
                }
            }
            Spacer(Modifier.height(20.dp))
            HorizontalDivider(Modifier.padding(horizontal = 28.dp), color = AppTheme.extra.cardBorder)
            Row(Modifier.padding(28.dp), verticalAlignment = Alignment.Top) {
                Icon(AppIcons.Shield, null, tint = AppTheme.extra.eyebrow, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(10.dp))
                Text(
                    "騎車時請勿操作手機。所有設定請在停車時完成。",
                    style = MaterialTheme.typography.bodySmall,
                    color = AppTheme.extra.muted,
                )
            }
        }
    }
}

@Composable
private fun DrawerHeader() {
    Surface(color = Brand.Ink, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(horizontal = 28.dp, vertical = 28.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            BrandMark(Modifier.size(width = 72.dp, height = 36.dp))
            Column {
                Text("觸覺手套導航", style = MaterialTheme.typography.titleLarge, color = Brand.Cream)
                Text("單晶片 × 工業設計 · 第九組", style = MaterialTheme.typography.bodySmall, color = Brand.Amber)
            }
        }
    }
}

/** 品牌標誌：左右兩個塊狀箭頭（同 App 圖示）。 */
@Composable
fun BrandMark(modifier: Modifier = Modifier) {
    Canvas(modifier) {
        val w = size.width
        val h = size.height
        fun arrow(left: Boolean) = Path().apply {
            val tip = if (left) 0f else w
            val headEnd = if (left) w * 0.26f else w * 0.74f
            val shaftEnd = if (left) w * 0.47f else w * 0.53f
            moveTo(tip, h * 0.5f)
            lineTo(headEnd, 0f)
            lineTo(headEnd, h * 0.32f)
            lineTo(shaftEnd, h * 0.32f)
            lineTo(shaftEnd, h * 0.68f)
            lineTo(headEnd, h * 0.68f)
            lineTo(headEnd, h)
            close()
        }
        drawPath(arrow(true), Brand.Amber)
        drawPath(arrow(false), Brand.AmberDeep)
    }
}
