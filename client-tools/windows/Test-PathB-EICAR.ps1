<#
Path-B v8.0 — deterministic EICAR smoke test for the Windows client.
Expected result for every URL: HTTP 403 and X-Blocked-By header.
#>
param(
    [string]$ProxyHost = "192.168.0.232",
    [int]$ProxyPort = 3128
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
    if ($settings.ContainsKey("ProxyHost") -and $settings["ProxyHost"]) {
        Set-Variable -Name ProxyHost -Scope 1 -Value $settings["ProxyHost"]
    }
    if ($settings.ContainsKey("ProxyPort") -and $settings["ProxyPort"]) {
        Set-Variable -Name ProxyPort -Scope 1 -Value ([int]$settings["ProxyPort"])
    }
}

function Invoke-EicarTest {
    param(
        [string]$Url,
        [string]$ProxyUrl
    )
    Write-Host "`n==> $Url" -ForegroundColor Cyan
    $tempFile = New-TemporaryFile
    $headerFile = New-TemporaryFile
    try {
        & curl.exe -k --ssl-no-revoke -m 25 -s -D $headerFile.FullName -o $tempFile.FullName -x $ProxyUrl $Url
        $headers = Get-Content $headerFile.FullName -Raw
        $statusOk = $headers -match 'HTTP/1\.1\s+403'
        $blockHeaderOk = $headers -match 'X-Blocked-By:\s*Proxylab-PathB-ICAP-Suricata-FlowBus'
        if ($statusOk -and $blockHeaderOk) {
            Write-Host "PASS blocked" -ForegroundColor Green
        } else {
            Write-Host "FAIL not blocked as expected" -ForegroundColor Red
            Write-Host $headers
        }
    } finally {
        Remove-Item $tempFile.FullName -Force -ErrorAction SilentlyContinue
        Remove-Item $headerFile.FullName -Force -ErrorAction SilentlyContinue
    }
}

Import-PathBSettings
$proxyUrl = "http://{0}:{1}" -f $ProxyHost, $ProxyPort
Write-Host "Path-B EICAR test via explicit curl proxy $proxyUrl" -ForegroundColor Green
try {
    $regPath = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings"
    $proxyEnable = (Get-ItemProperty -Path $regPath -Name ProxyEnable -ErrorAction SilentlyContinue).ProxyEnable
    $proxyServer = (Get-ItemProperty -Path $regPath -Name ProxyServer -ErrorAction SilentlyContinue).ProxyServer
    if ($proxyEnable -ne 1 -or $proxyServer -notmatch [regex]::Escape(("{0}:{1}" -f $ProxyHost, $ProxyPort))) {
        Write-Host "Note: Browser/WinINET proxy is not currently set to $ProxyHost`:$ProxyPort." -ForegroundColor Yellow
        Write-Host "      Run .\Set-PathB-SystemProxy.ps1 before browser tests, or use Start-PathB-Browser-Test.ps1." -ForegroundColor Yellow
    }
} catch {
    Write-Host "Note: WinINET proxy state could not be inspected." -ForegroundColor Yellow
}

$urls = @(
    "https://secure.eicar.org/eicar.com",
    "https://secure.eicar.org/eicar.com.txt",
    "https://secure.eicar.org/eicar_com.zip",
    "https://secure.eicar.org/eicar_com2.zip",
    "https://www.eicar.org/download/308-b/?tmstv=1778950314"
)

foreach ($url in $urls) {
    Invoke-EicarTest -Url $url -ProxyUrl $proxyUrl
}
