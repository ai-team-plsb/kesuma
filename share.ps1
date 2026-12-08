# Share the prototype with colleagues through a temporary public HTTPS link (Cloudflare quick tunnel).
# No login: anyone with the link can open it. The link works while this window stays open and this PC is on.
# Run: powershell -ExecutionPolicy Bypass -File .\share.ps1      (close the window or press Ctrl+C to stop sharing)
Set-Location $PSScriptRoot
$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force .\tools\bin, .\data\logs | Out-Null

$bin = ".\tools\bin\cloudflared.exe"
if (-not (Test-Path $bin)) {
    Write-Host "Downloading cloudflared (official Cloudflare release)..."
    Invoke-WebRequest -UseBasicParsing -OutFile $bin `
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
}

$server = Start-Process .\.venv\Scripts\python.exe -PassThru -WindowStyle Hidden `
    -ArgumentList "-m", "uvicorn", "app.server:app", "--host", "127.0.0.1", "--port", "8001" `
    -RedirectStandardOutput .\data\logs\share_server.log -RedirectStandardError .\data\logs\share_server.err
Remove-Item .\data\logs\tunnel.log -ErrorAction SilentlyContinue
$tunnel = Start-Process $bin -PassThru -WindowStyle Hidden `
    -ArgumentList "tunnel", "--no-autoupdate", "--url", "http://127.0.0.1:8001" `
    -RedirectStandardOutput .\data\logs\tunnel.out -RedirectStandardError .\data\logs\tunnel.log

$url = $null
for ($i = 0; $i -lt 60 -and -not $url; $i++) {
    Start-Sleep 1
    if (Test-Path .\data\logs\tunnel.log) {
        $m = Select-String -Path .\data\logs\tunnel.log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1
        if ($m) { $url = $m.Matches[0].Value }
    }
}
try {
    if (-not $url) { throw "No link from cloudflared; see data\logs\tunnel.log" }
    Write-Host ""
    Write-Host "Share this link with your colleague:" -ForegroundColor Green
    Write-Host "  $url/kesuma-ai"
    Write-Host ""
    Write-Host "Keep this window open. Press Ctrl+C to stop sharing."
    Wait-Process -Id $tunnel.Id
} finally {
    Stop-Process -Id $tunnel.Id, $server.Id -ErrorAction SilentlyContinue
}
