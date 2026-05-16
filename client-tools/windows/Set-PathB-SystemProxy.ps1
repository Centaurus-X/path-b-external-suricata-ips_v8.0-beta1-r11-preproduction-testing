<#
Path-B v8.0 — optional WinINET system proxy for the signed-in user.
The generated Windows client kit writes PathB-Client-Settings.txt next to this script.
This script reads that file first, so the system proxy uses the real lab IP.
#>
param(
    [string]$ProxyHost = "",
    [int]$ProxyPort = 0,
    [switch]$Disable
)

function Import-PathBSettings {
    $settingsFile = Join-Path $PSScriptRoot "PathB-Client-Settings.txt"
    if (-not (Test-Path $settingsFile)) {
        return
    }
    $settings = @{}
    Get-Content $settingsFile | ForEach-Object {
        if ($_ -match '^([^=]+)=(.*)$') {
            $settings[$matches[1].Trim()] = $matches[2].Trim()
        }
    }
    if ((-not $ProxyHost) -and $settings.ContainsKey("ProxyHost") -and $settings["ProxyHost"]) {
        Set-Variable -Name ProxyHost -Scope 1 -Value $settings["ProxyHost"]
    }
    if (($ProxyPort -le 0) -and $settings.ContainsKey("ProxyPort") -and $settings["ProxyPort"]) {
        Set-Variable -Name ProxyPort -Scope 1 -Value ([int]$settings["ProxyPort"])
    }
}

$regPath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings"
$backupPath = "$env:TEMP\PathB-WinINET-Proxy-Backup.reg"

if ($Disable) {
    Set-ItemProperty -Path $regPath -Name ProxyEnable -Value 0
    Write-Host "WinINET proxy disabled." -ForegroundColor Green
    Write-Host "Backup, if present: $backupPath"
    return
}

Import-PathBSettings

if (-not $ProxyHost) {
    $ProxyHost = "192.168.0.232"
}
if ($ProxyPort -le 0) {
    $ProxyPort = 3128
}

reg.exe export "HKCU\Software\Microsoft\Windows\CurrentVersion\Internet Settings" $backupPath /y | Out-Null
$proxyServer = "{0}:{1}" -f $ProxyHost, $ProxyPort
$bypass = "<local>;localhost;127.0.0.1"

Set-ItemProperty -Path $regPath -Name ProxyEnable -Value 1
Set-ItemProperty -Path $regPath -Name ProxyServer -Value $proxyServer
Set-ItemProperty -Path $regPath -Name ProxyOverride -Value $bypass

Write-Host "WinINET proxy enabled: $proxyServer" -ForegroundColor Green
Write-Host "Backup: $backupPath"
Write-Host "Disable: .\Set-PathB-SystemProxy.ps1 -Disable" -ForegroundColor Yellow
