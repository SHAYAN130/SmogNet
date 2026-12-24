param(
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 5500,
    [switch]$IncludeStreamlit
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw "Python is not installed or is not available on PATH."
}
if (-not (Test-Path ".\venv\Scripts\python.exe")) {
    python -m venv venv
}

& ".\venv\Scripts\python.exe" -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }

$Python = Join-Path $ProjectRoot "venv\Scripts\python.exe"
$FrontendPath = Join-Path $ProjectRoot "frontend"
$OutputPath = Join-Path $ProjectRoot "outputs"
New-Item -ItemType Directory -Force -Path $OutputPath | Out-Null

$frontendListener = Get-NetTCPConnection -LocalPort $FrontendPort -State Listen -ErrorAction SilentlyContinue
if (-not $frontendListener) {
    $frontendArguments = "-m http.server $FrontendPort --directory `"$FrontendPath`""
    Start-Process -FilePath $Python -ArgumentList $frontendArguments -WorkingDirectory $ProjectRoot `
        -RedirectStandardOutput (Join-Path $OutputPath "frontend.log") `
        -RedirectStandardError (Join-Path $OutputPath "frontend-error.log") | Out-Null

    $frontendReady = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        Start-Sleep -Milliseconds 500
        $frontendReady = [bool](Get-NetTCPConnection -LocalPort $FrontendPort -State Listen -ErrorAction SilentlyContinue)
        if ($frontendReady) { break }
    }
    if (-not $frontendReady) { throw "Frontend did not start on port $FrontendPort. Check outputs\frontend-error.log." }
}

$backendListener = Get-NetTCPConnection -LocalPort $BackendPort -State Listen -ErrorAction SilentlyContinue
if ($backendListener) { throw "Port $BackendPort is already in use. Run .\stop_smognet.ps1 or choose another port." }

if ($IncludeStreamlit) {
    $streamlitListener = Get-NetTCPConnection -LocalPort 8501 -State Listen -ErrorAction SilentlyContinue
    if (-not $streamlitListener) {
        Start-Process -FilePath $Python -ArgumentList "-m streamlit run dashboard/app.py --server.port 8501" `
            -WorkingDirectory $ProjectRoot -RedirectStandardOutput (Join-Path $OutputPath "streamlit.log") `
            -RedirectStandardError (Join-Path $OutputPath "streamlit-error.log") | Out-Null
    }
}

Write-Host "Frontend: http://127.0.0.1:$FrontendPort/"
Write-Host "Backend:  http://127.0.0.1:$BackendPort/"
Write-Host "API docs: http://127.0.0.1:$BackendPort/docs"
& ".\venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port $BackendPort
