# Установка «Пневмотрубки» на любой ПК.
#   - копирует ВСЮ папку (panel.bat, pnevmotrubki_app.py, build_tube.py, tube_lib.dll) в %LOCALAPPDATA%\Pnevmotrubki
#   - прописывает библиотеку в настройки КОМПАСа (с бэкапом .bak)
# Пути не зависят от того, где лежит установочная папка: всё берётся от самого скрипта.
# КОМПАС при установке должен быть закрыт.
# Запуск: install_simple.bat   или   powershell -ExecutionPolicy Bypass -File install_simple.ps1
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dst = Join-Path $env:LOCALAPPDATA 'Pnevmotrubki'

function Say($t) { Write-Host "== $t" -ForegroundColor Cyan }

Say "Установка в $dst"
if (Get-Process KOMPAS -ErrorAction SilentlyContinue) {
    Write-Host 'КОМПАС запущен — закройте его и запустите установку снова.' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $here 'tube_lib.dll'))) {
    Write-Host 'Рядом со скриптом нет tube_lib.dll' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $here 'pnevmotrubki_app.py'))) {
    Write-Host 'Рядом со скриптом нет pnevmotrubki_app.py' -ForegroundColor Red
    exit 1
}
if (-not (Test-Path (Join-Path $here 'build_tube.py'))) {
    Write-Host 'Рядом со скриптом нет build_tube.py' -ForegroundColor Red
    exit 1
}
if (-not (Get-Command pythonw.exe -ErrorAction SilentlyContinue)) {
    Write-Host 'Не найден Python (pythonw.exe): панель запускается через Python 3.13 x64 + pywin32.' -ForegroundColor Yellow
    Write-Host '  Установите Python 3.13 x64 и выполните: pip install pywin32' -ForegroundColor Yellow
} else {
    # проверяем pywin32: без него панель построит трубку не сможет
    $py = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($py) {
        & $py.Source -c "import win32com.client" 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Host 'В Python нет pywin32 — панель не сможет подключиться к КОМПАСу.' -ForegroundColor Yellow
            Write-Host '  Выполните: python -m pip install pywin32' -ForegroundColor Yellow
        }
    }
}

New-Item -ItemType Directory -Force -Path $dst | Out-Null
Say 'Копирование файлов панели'
Copy-Item (Join-Path $here '*') $dst -Recurse -Force
$dllDst = Join-Path $dst 'tube_lib.dll'
if (-not (Test-Path $dllDst)) {
    Write-Host "Не удалось скопировать $dllDst" -ForegroundColor Red
    exit 1
}
Say 'Файлы скопированы (панель запускается прямо из этой папки, ничего не распаковывается)'

# --- прописываем библиотеку в настройки КОМПАСа ---
# Версия не зашита: берём самый новый профиль %APPDATA%\ASCON\KOMPAS-3D\<версия>\KOMPAS.kit.config
$ascon = Join-Path $env:APPDATA 'ASCON\KOMPAS-3D'
$cfg = $null
if (Test-Path $ascon) {
    $cfg = Get-ChildItem -LiteralPath $ascon -Directory -ErrorAction SilentlyContinue |
        Sort-Object { $n = $_.Name -replace '\D', ''; if ($n) { [int]$n } else { 0 } } -Descending |
        ForEach-Object { Join-Path $_.FullName 'KOMPAS.kit.config' } |
        Where-Object { Test-Path -LiteralPath $_ } |
        Select-Object -First 1
}
if (-not $cfg) {
    Write-Host "Не найден KOMPAS.kit.config в $ascon" -ForegroundColor Yellow
    Write-Host "  Добавьте вручную: Приложения → Добавить приложения… → $dllDst"
    exit 0
}
Say "Настройки КОМПАСа: $cfg"

Copy-Item $cfg "$cfg.bak" -Force
$text = [IO.File]::ReadAllText($cfg, [Text.Encoding]::Unicode)
# libType="lbt_rtw_ocx" — проверено на живом КОМПАСе v23: запись с lbt_dll он молча
# игнорирует (библиотека не грузится), а с lbt_rtw_ocx tube_lib.dll попадает в модули процесса.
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
