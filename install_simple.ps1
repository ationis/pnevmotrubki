<#
Установка «Пневмотрубки» ОДНИМ файлом (tube_lib.dll, внутри уже лежит панель).
  - копирует tube_lib.dll в %LOCALAPPDATA%\Pnevmotrubki
  - прописывает библиотеку в настройки КОМПАСа (с бэкапом .bak)
КОМПАС при установке должен быть закрыт.
Запуск: install_simple.bat   или   powershell -ExecutionPolicy Bypass -File install_simple.ps1
#>
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dst = Join-Path $env:LOCALAPPDATA 'Pnevmotrubki'
$dllSrc = Join-Path $here 'tube_lib.dll'

function Say($t) { Write-Host "== $t" -ForegroundColor Cyan }

Say "Установка в $dst"
if (Get-Process KOMPAS -ErrorAction SilentlyContinue) {
    Write-Host 'КОМПАС запущен — закройте его и запустите установку снова.' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path $dllSrc)) {
    Write-Host "Рядом со скриптом нет tube_lib.dll" -ForegroundColor Red
    exit 1
}

New-Item -ItemType Directory -Force -Path $dst | Out-Null
$dllDst = Join-Path $dst 'tube_lib.dll'
Copy-Item $dllSrc $dllDst -Force
Say 'Библиотека скопирована (панель внутри неё, распакуется при первом запуске)'

# --- прописываем библиотеку в настройки КОМПАСа ---
$cfg = Join-Path $env:APPDATA 'ASCON\KOMPAS-3D\23\KOMPAS.kit.config'
if (-not (Test-Path $cfg)) {
    Write-Host "Не найден $cfg" -ForegroundColor Yellow
    Write-Host "  Добавьте вручную: Приложения → Добавить приложения… → $dllDst"
    exit 0
}

Copy-Item $cfg "$cfg.bak" -Force
$text = [IO.File]::ReadAllText($cfg, [Text.Encoding]::Unicode)
$entry = '			<Application libType="lbt_rtw_ocx" path="' + $dllDst +
         '" id="tube_lib.dll" libName="Пневмотрубки" displayName="Пневмотрубки" autostart="true"/>'
if ($text -match 'id="tube_lib\.dll"') {
    $text = [regex]::Replace($text, '<Application[^>]*id="tube_lib\.dll"[^>]*/>', { param($m) $entry })
} else {
    $text = $text.Replace('</Groups>', "	<Group>`r`n$entry`r`n	</Group>`r`n	</Groups>")
}
[IO.File]::WriteAllText($cfg, $text, [Text.Encoding]::Unicode)

$count = ([regex]::Matches([IO.File]::ReadAllText($cfg, [Text.Encoding]::Unicode), 'id="tube_lib\.dll"')).Count
Say "Библиотека прописана (записей: $count, бэкап: $cfg.bak)"
Write-Host 'Готово. Запустите КОМПАС: Приложения → Пневмотрубки → Построить трубку.'
