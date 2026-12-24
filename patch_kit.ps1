<#
Прописывает tube_lib.dll в настройки КОМПАСа (без Python).
Запуск: powershell -ExecutionPolicy Bypass -File patch_kit.ps1 "C:\path\tube_lib.dll"
#>
param([Parameter(Mandatory=$true)][string]$DllPath)

$ErrorActionPreference = 'Stop'
if (-not (Test-Path $DllPath)) { throw "Нет файла: $DllPath" }
if (Get-Process KOMPAS -ErrorAction SilentlyContinue) {
    throw 'КОМПАС запущен — закройте его и повторите.'
}

$cfg = Join-Path $env:APPDATA 'ASCON\KOMPAS-3D\23\KOMPAS.kit.config'
if (-not (Test-Path $cfg)) {
    Write-Warning "Не найден $cfg"
    Write-Host "  Добавьте вручную: Приложения → Добавить приложения… → $DllPath"
    exit 1
}

Copy-Item $cfg "$cfg.bak" -Force
$text = [IO.File]::ReadAllText($cfg, [Text.Encoding]::Unicode)
$entry = '			<Application libType="lbt_rtw_ocx" path="' + $DllPath +
         '" id="tube_lib.dll" libName="Пневмотрубки" displayName="Пневмотрубки" autostart="true"/>'
if ($text -match 'id="tube_lib\.dll"') {
    $text = [regex]::Replace($text, '<Application[^>]*id="tube_lib\.dll"[^>]*/>', { param($m) $entry })
} else {
    $text = $text.Replace('</Groups>', "	<Group>`r`n$entry`r`n	</Group>`r`n	</Groups>")
}
[IO.File]::WriteAllText($cfg, $text, [Text.Encoding]::Unicode)

$check = [IO.File]::ReadAllText($cfg, [Text.Encoding]::Unicode)
$count = ([regex]::Matches($check, 'id="tube_lib\.dll"')).Count
Write-Host "  записей tube_lib.dll: $count (бэкап: $cfg.bak)"
