package tw.ncku.hapticglove.core

/**
 * 手機 → 左手手套的 BLE 封包格式（v1）。韌體端規格見 docs/ble-protocol.md，兩邊要一起改。
 *
 * 指令封包 8 bytes，寫入 CMD 特徵值（Write Without Response）：
 *
 * | byte | 欄位        | 說明                                   |
 * |------|-------------|----------------------------------------|
 * | 0    | version     | 固定 0x01                               |
 * | 1    | seq         | 每送一包 +1（0–255 循環），除錯用        |
 * | 2    | stage       | [CueStage.code]                         |
 * | 3    | direction   | [Direction.code]                        |
 * | 4–5  | distance    | 公尺，uint16 little-endian，0xFFFF=未知 |
 * | 6    | handMask    | bit0 左手、bit1 右手                     |
 * | 7    | maneuverId  | 轉彎點編號                               |
 */
object GloveProtocol {
    const val VERSION = 0x01
    const val PACKET_SIZE = 8
    const val DISTANCE_UNKNOWN = 0xFFFF

    const val SERVICE_UUID = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01000"
    /** 手機寫入指令封包。 */
    const val CMD_CHAR_UUID = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01001"
    /** 手套回報狀態（Notify，可選）：byte0 version、byte1 電量 %（0xFF=未知）。 */
    const val STATUS_CHAR_UUID = "7a1d0c9e-5f3e-4c8a-9e2f-b5a6c1d01002"

    /** 手機每隔這麼久重送目前指令；韌體超過 [FIRMWARE_TIMEOUT_MS] 沒收到就停止提示。 */
    const val HEARTBEAT_MS = 1000L
    const val FIRMWARE_TIMEOUT_MS = 3000L

    fun encode(cmd: GloveCommand, seq: Int): ByteArray {
        val dist = cmd.distanceMeters?.coerceIn(0, DISTANCE_UNKNOWN - 1) ?: DISTANCE_UNKNOWN
        return byteArrayOf(
            VERSION.toByte(),
            (seq and 0xFF).toByte(),
            cmd.stage.code.toByte(),
            cmd.direction.code.toByte(),
            (dist and 0xFF).toByte(),
            ((dist shr 8) and 0xFF).toByte(),
            cmd.hand.mask.toByte(),
            (cmd.maneuverId and 0xFF).toByte(),
        )
    }

    data class Decoded(val seq: Int, val command: GloveCommand)

    /** 主要給測試與除錯畫面用。 */
    fun decode(bytes: ByteArray): Decoded? {
        if (bytes.size < PACKET_SIZE || bytes[0].toInt() != VERSION) return null
        fun u8(i: Int) = bytes[i].toInt() and 0xFF
        val stage = CueStage.fromCode(u8(2)) ?: return null
        val dist = u8(4) or (u8(5) shl 8)
        val hand = Hand.entries.firstOrNull { it.mask == u8(6) } ?: return null
        return Decoded(
            seq = u8(1),
            command = GloveCommand(
                stage = stage,
                direction = Direction.fromCode(u8(3)),
                distanceMeters = if (dist == DISTANCE_UNKNOWN) null else dist,
                hand = hand,
                maneuverId = u8(7),
            ),
        )
    }

    fun toHex(bytes: ByteArray): String = bytes.joinToString(" ") { "%02X".format(it.toInt() and 0xFF) }
}
