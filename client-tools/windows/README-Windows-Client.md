# Path-B v8.0 — Windows Client Test

These PowerShell helpers are for the isolated lab client only.
The generated `PathB-Client-Settings.txt` is read automatically by the test scripts.

Typical sequence:

```powershell
.\Install-PathB-CA.ps1
.\Set-PathB-SystemProxy.ps1
.\Test-PathB-Proxy.ps1
.\Test-PathB-EICAR.ps1
```

Expected proxy endpoint in this lab:

```text
http://192.168.0.232:3128
```

Disable the WinINET proxy again:

```powershell
.\Set-PathB-SystemProxy.ps1 -Disable
```

Do not import lab CA material on production systems.
