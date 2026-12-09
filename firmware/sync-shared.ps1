# 把左右手共用的程式檔從 glove_left 複製到 glove_right。
# Arduino IDE 無法讓兩個 sketch 共用同一個檔案，所以共用檔只在 glove_left 修改，改完執行本腳本。
#
#   .\firmware\sync-shared.ps1          複製
#   .\firmware\sync-shared.ps1 -Check   只檢查兩邊是否一致（不一致時結束碼為 1）
param([switch]$Check)

$shared = @('protocol.h', 'haptics.h', 'haptics.cpp', 'leds.h', 'leds.cpp', 'cue_player.h', 'cue_player.cpp', 'buttons.h', 'buttons.cpp')
$src = Join-Path $PSScriptRoot 'glove_left'
$dst = Join-Path $PSScriptRoot 'glove_right'

$different = @()
foreach ($f in $shared) {
    $a = Join-Path $src $f
    $b = Join-Path $dst $f
    $same = (Test-Path $b) -and ((Get-FileHash $a).Hash -eq (Get-FileHash $b).Hash)
    if (-not $same) {
        $different += $f
        if (-not $Check) { Copy-Item $a $b -Force }
    }
}

if ($different.Count -eq 0) {
    Write-Output '共用檔一致。'
} elseif ($Check) {
    Write-Output ('不一致：' + ($different -join ', ') + '。請執行 sync-shared.ps1。')
    exit 1
} else {
    Write-Output ('已複製：' + ($different -join ', '))
}
