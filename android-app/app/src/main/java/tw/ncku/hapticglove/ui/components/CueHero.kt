package tw.ncku.hapticglove.ui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.rotate
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tw.ncku.hapticglove.core.CueStage
import tw.ncku.hapticglove.core.Direction
import tw.ncku.hapticglove.core.GloveCommand
import tw.ncku.hapticglove.core.Hand
import tw.ncku.hapticglove.ui.theme.AppTheme
import tw.ncku.hapticglove.ui.theme.Brand
import tw.ncku.hapticglove.ui.theme.NumeralStyle
import tw.ncku.hapticglove.ui.theme.signalColor

/** 首頁最上方的大卡片：目前送給手套的提示。 */
@Composable
fun CueHero(command: GloveCommand, sourceLabel: String, modifier: Modifier = Modifier) {
    val extra = AppTheme.extra
    val stage = command.stage
    val active = stage != CueStage.IDLE
    val signal = stage.signalColor()

    Surface(modifier = modifier.fillMaxWidth(), shape = MaterialTheme.shapes.large, color = extra.heroBackground) {
        Column {
            Box(Modifier.fillMaxWidth().height(8.dp).background(signal))
            Column(Modifier.padding(22.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Eyebrow("目前提示", color = Brand.Amber)
                    Spacer(Modifier.weight(1f))
                    Text("來源 · $sourceLabel", style = MaterialTheme.typography.labelMedium, color = extra.heroMuted)
                }

                Row(verticalAlignment = Alignment.CenterVertically) {
                    val pulse = if (stage == CueStage.APPROACH || stage == CueStage.NEXT_TURN) pulseAlpha() else 1f
                    DirectionGlyph(
                        command = command,
                        color = if (active) Brand.Amber else extra.heroMuted,
                        modifier = Modifier.size(112.dp).alpha(pulse),
                    )
                    Spacer(Modifier.width(20.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(
                            if (active) stage.label else "待機中",
                            style = MaterialTheme.typography.titleLarge,
                            color = extra.heroContent,
                        )
                        DistanceText(command.distanceMeters, active)
                        Text(
                            if (active) command.direction.label else "導航開始後顯示轉彎",
                            style = MaterialTheme.typography.bodyMedium,
                            color = extra.heroMuted,
                        )
                    }
                }

                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    HandPill("左手", lit = active && (command.hand.mask and Hand.LEFT.mask) != 0, Modifier.weight(1f))
                    HandPill("右手", lit = active && (command.hand.mask and Hand.RIGHT.mask) != 0, Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
private fun DistanceText(meters: Int?, active: Boolean) {
    val extra = AppTheme.extra
    if (!active || meters == null) {
        Text("—", style = NumeralStyle.copy(fontSize = 44.sp), color = extra.heroMuted)
        return
    }
    val (value, unit) = if (meters >= 1000) "%.1f".format(meters / 1000.0) to "公里" else "$meters" to "公尺"
    Text(
        buildAnnotatedString {
            withStyle(SpanStyle(fontSize = 48.sp, color = Brand.Amber)) { append(value) }
            withStyle(SpanStyle(fontSize = 18.sp, color = extra.heroContent)) { append(" $unit") }
        },
        style = NumeralStyle,
    )
}

@Composable
private fun HandPill(label: String, lit: Boolean, modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(50),
        color = if (lit) Brand.Amber else Brand.InkSoft,
    ) {
        Row(
            Modifier.padding(vertical = 10.dp),
            horizontalArrangement = Arrangement.Center,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                if (lit) "● $label 震動" else "○ $label",
                style = MaterialTheme.typography.labelLarge,
                color = if (lit) Brand.Ink else AppTheme.extra.heroMuted,
            )
        }
    }
}

@Composable
private fun pulseAlpha(): Float {
    val t = rememberInfiniteTransition(label = "pulse")
    val a by t.animateFloat(
        initialValue = 1f,
        targetValue = 0.45f,
        animationSpec = infiniteRepeatable(tween(700, easing = LinearEasing), RepeatMode.Reverse),
        label = "alpha",
    )
    return a
}

/** 方向圖形：塊狀箭頭（同簡報封面），迴轉、圓環、抵達、偏離有各自的圖形。 */
@Composable
fun DirectionGlyph(command: GloveCommand, color: Color, modifier: Modifier = Modifier) {
    Canvas(modifier) {
        when {
            command.stage == CueStage.IDLE -> drawIdle(color)
            command.stage == CueStage.ARRIVED -> drawCheck(color)
            command.stage == CueStage.OFF_ROUTE -> drawAlert(color)
            command.direction == Direction.UTURN -> drawUTurn(color)
            command.direction == Direction.ROUNDABOUT -> drawRoundabout(color)
            else -> rotate(rotationOf(command.direction)) { drawBlockArrow(color) }
        }
    }
}

private fun rotationOf(d: Direction): Float = when (d) {
    Direction.LEFT -> -90f
    Direction.RIGHT -> 90f
    Direction.SLIGHT_LEFT, Direction.KEEP_LEFT -> -40f
    Direction.SLIGHT_RIGHT, Direction.KEEP_RIGHT -> 40f
    Direction.SHARP_LEFT -> -135f
    Direction.SHARP_RIGHT -> 135f
    else -> 0f
}

private fun DrawScope.drawBlockArrow(color: Color) {
    val w = size.width
    val h = size.height
    val p = Path().apply {
        moveTo(w * 0.5f, h * 0.06f)
        lineTo(w * 0.94f, h * 0.5f)
        lineTo(w * 0.67f, h * 0.5f)
        lineTo(w * 0.67f, h * 0.94f)
        lineTo(w * 0.33f, h * 0.94f)
        lineTo(w * 0.33f, h * 0.5f)
        lineTo(w * 0.06f, h * 0.5f)
        close()
    }
    drawPath(p, color)
}

private fun DrawScope.drawUTurn(color: Color) {
    val w = size.width
    val h = size.height
    val stroke = Stroke(width = w * 0.17f, cap = StrokeCap.Butt, join = StrokeJoin.Round)
    val p = Path().apply {
        moveTo(w * 0.72f, h * 0.94f)
        lineTo(w * 0.72f, h * 0.42f)
        cubicTo(w * 0.72f, h * 0.12f, w * 0.30f, h * 0.12f, w * 0.30f, h * 0.42f)
        lineTo(w * 0.30f, h * 0.58f)
    }
    drawPath(p, color, style = stroke)
    val head = Path().apply {
        moveTo(w * 0.08f, h * 0.56f)
        lineTo(w * 0.52f, h * 0.56f)
        lineTo(w * 0.30f, h * 0.90f)
        close()
    }
    drawPath(head, color)
}

private fun DrawScope.drawRoundabout(color: Color) {
    val w = size.width
    drawCircle(color, radius = w * 0.28f, center = center, style = Stroke(width = w * 0.13f))
    val head = Path().apply {
        moveTo(w * 0.62f, w * 0.06f)
        lineTo(w * 0.94f, w * 0.24f)
        lineTo(w * 0.62f, w * 0.42f)
        close()
    }
    drawPath(head, color)
}

private fun DrawScope.drawCheck(color: Color) {
    val w = size.width
    drawCircle(color, radius = w * 0.46f, center = center, style = Stroke(width = w * 0.08f))
    val p = Path().apply {
        moveTo(w * 0.28f, w * 0.52f)
        lineTo(w * 0.44f, w * 0.68f)
        lineTo(w * 0.74f, w * 0.36f)
    }
    drawPath(p, color, style = Stroke(width = w * 0.1f, cap = StrokeCap.Round, join = StrokeJoin.Round))
}

private fun DrawScope.drawAlert(color: Color) {
    val w = size.width
    val tri = Path().apply {
        moveTo(w * 0.5f, w * 0.06f)
        lineTo(w * 0.96f, w * 0.9f)
        lineTo(w * 0.04f, w * 0.9f)
        close()
    }
    drawPath(tri, Brand.SignalRed)
    drawLine(color = Brand.Ink, start = Offset(w * 0.5f, w * 0.36f), end = Offset(w * 0.5f, w * 0.64f),
        strokeWidth = w * 0.09f, cap = StrokeCap.Round)
    drawCircle(Brand.Ink, radius = w * 0.05f, center = Offset(w * 0.5f, w * 0.78f))
}

private fun DrawScope.drawIdle(color: Color) {
    val w = size.width
    drawCircle(color.copy(alpha = 0.5f), radius = w * 0.42f, center = center, style = Stroke(width = w * 0.05f))
    drawCircle(color.copy(alpha = 0.5f), radius = w * 0.08f, center = center)
}
