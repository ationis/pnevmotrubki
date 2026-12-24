<#
Установка «Пневмотрубки» на новом ПК (Windows, КОМПАС-3D v23, Python 3.13 x64).

Запуск (PowerShell, из папки проекта):
    powershell -ExecutionPolicy Bypass -File install.ps1

Что делает:
  1) проверяет Python 3.13 x64 и КОМПАС-3D v23;
  2) ставит пакеты pywin32, ziglang, pyinstaller (если их нет);
  3) собирает tube_lib.dll и Пневмотрубки.exe;
  4) прописывает библиотеку в %APPDATA%\ASCON\KOMPAS-3D\23\KOMPAS.kit.config
     (с резервной копией .bak);
  5) печатает, что осталось сделать (перезапустить КОМПАС).
#>

$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $here
function Say($t) { Write-Host "== $t" -ForegroundColor Cyan }

# ---------- 1. проверки ----------
Say 'Проверка окружения'
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { throw 'Python не найден в PATH. Поставьте Python 3.13 x64 и включите «Add to PATH».' }
$ver = & python -c "import sys; print('%d.%d %s' % (sys.version_info[0], sys.version_info[1], '64' if sys.maxsize > 2**32 else '32'))"
Write-Host "  Python: $ver"
if ($ver -notmatch '^3\.1[0-9] 64$') { throw "Нужен Python 3.13 x64, найден: $ver" }

$kompas = 'C:\Program Files\ASCON\KOMPAS-3D v23\Bin\KOMPAS.exe'
if (-not (Test-Path $kompas)) { Write-Warning "КОМПАС-3D v23 не найден: $kompas" }

# ---------- 2. пакеты ----------
Say 'Пакеты Python'
& python -c "import win32com.client" 2>$null
if ($LASTEXITCODE -ne 0) { & python -m pip install --disable-pip-version-check pywin32 }
& python -c "import ziglang" 2>$null
if ($LASTEXITCODE -ne 0) { & python -m pip install --disable-pip-version-check ziglang }
& python -c "import PyInstaller" 2>$null
if ($LASTEXITCODE -ne 0) { & python -m pip install --disable-pip-version-check pyinstaller }

# ---------- 3. сборка ----------
$force = $args -contains '-Force'
if ((-not (Test-Path (Join-Path $here 'tube_lib.dll'))) -or $force) {
    Say 'Сборка tube_lib.dll'
    & cmd /c build_dll.bat
    if (-not (Test-Path (Join-Path $here 'tube_lib.dll'))) { throw 'tube_lib.dll не собрался' }
}
if ((-not (Test-Path (Join-Path $here 'Пневмотрубки.exe'))) -or $force) {
    Say 'Сборка Пневмотрубки.exe (1-2 минуты)'
    & cmd /c build_exe.bat
    if (-not (Test-Path (Join-Path $here 'Пневмотрубки.exe'))) { throw 'Пневмотрубки.exe не собрался' }
}

# ---------- 4. регистрация библиотеки ----------
Say 'Регистрация библиотеки в КОМПАСе'
$dll = Join-Path $here 'tube_lib.dll'
$cfg = Join-Path $env:APPDATA 'ASCON\KOMPAS-3D\23\KOMPAS.kit.config'
if (-not (Test-Path $cfg)) {
    Write-Warning "Не найден $cfg"
    Write-Host "  Добавьте вручную: Приложения → Добавить приложения… → $dll"
} else {
    if (Get-Process KOMPAS -ErrorAction SilentlyContinue) {
        throw 'КОМПАС запущен. Закройте его и повторите install.ps1.'
    }
    Copy-Item $cfg "$cfg.bak" -Force
    $patch = @'
import re, sys, xml.etree.ElementTree as ET

cfg, dll = sys.argv[1], sys.argv[2]
s = open(cfg, 'rb').read().decode('utf-16-le').lstrip('\ufeff')
entry = ('\t\t\t<Application libType="lbt_rtw_ocx" path="%s" id="tube_lib.dll" '
         'libName="Пневмотрубки" displayName="Пневмотрубки" autostart="true"/>' % dll)
if 'id="tube_lib.dll"' in s:
    s = re.sub(r'<Application[^>]*id="tube_lib\.dll"[^>]*/>', lambda m: entry, s, count=1)
else:
    s = s.replace('</Groups>', '\t<Group>\n' + entry + '\n\t</Group>\n\t</Groups>', 1)
open(cfg, 'wb').write('\ufeff'.encode('utf-16-le') + s.encode('utf-16-le'))
root = ET.fromstring(open(cfg, 'rb').read().decode('utf-16-le').lstrip('\ufeff'))
apps = [a for a in root.iter('Application') if a.get('id') == 'tube_lib.dll']
print('  записей tube_lib.dll:', len(apps))
'@
    $tmp = Join-Path $env:TEMP 'pnevmotrubki_kit_patch.py'
    Set-Content -Path $tmp -Value $patch -Encoding UTF8
    & python $tmp $cfg $dll
}

Say 'Готово'
Write-Host "  Библиотека: $dll"
Write-Host '  Перезапустите КОМПАС: «Приложения → Пневмотрубки → Построить трубку».'
Write-Host '  Если пункта нет — Приложения → Добавить приложения… → tube_lib.dll'
