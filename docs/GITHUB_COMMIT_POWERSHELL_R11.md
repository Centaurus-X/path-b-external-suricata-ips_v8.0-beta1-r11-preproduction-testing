# PowerShell Commit Guide — r11 Preproduction Testing

```powershell
$RepoRoot = "D:\Gitea\path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing"
$RemoteUrl = "https://github.com/Centaurus-X/path-b-external-suricata-ips_v8.0-beta1-r11-preproduction-testing.git"

cd $RepoRoot

git init

git branch -M main

git remote remove origin 2>$null
git remote add origin $RemoteUrl

git status

git add .

git commit -m "Release v8.0-beta1-r11 preproduction testing package"

git tag v8.0-beta1-r11-preproduction-testing

git push -u origin main

git push origin v8.0-beta1-r11-preproduction-testing
```

Optional verification before commit:

```powershell
Test-Path .\DESCRIPTION.md
Test-Path .\docs\assets\EICAR-TEST-FireFox.png
git status --short
```
