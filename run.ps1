# Start the KESUMA AI prototype at http://127.0.0.1:8000/kesuma-ai
# Run: powershell -ExecutionPolicy Bypass -File .\run.ps1
Set-Location $PSScriptRoot
if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    python -m venv .venv
    .\.venv\Scripts\pip install -r requirements.txt
}
Start-Process "http://127.0.0.1:8000/kesuma-ai"
.\.venv\Scripts\python -m uvicorn app.server:app --host 127.0.0.1 --port 8000
