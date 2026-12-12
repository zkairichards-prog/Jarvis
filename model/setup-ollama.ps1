param(
    [ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,31}$')]
    [string]$Version = "baseline-v1"
)
$ErrorActionPreference = "Stop"
$Ollama = Get-Command ollama -CommandType Application -ErrorAction SilentlyContinue
if (!$Ollama) {
    throw "Install and start Ollama from https://ollama.com/download/windows, then rerun this script."
}
if ($env:OLLAMA_HOST -and $env:OLLAMA_HOST -notin @("127.0.0.1:11434", "http://127.0.0.1:11434", "localhost:11434", "http://localhost:11434")) {
    throw "This setup requires Ollama on local port 11434."
}
$Candidate = "jarvis-candidate:${Version}"
$Models = Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 5
if ($Models.models.name -contains $Candidate) {
    throw "$Candidate already exists. Specify a new -Version to create another candidate."
}
& $Ollama.Source pull qwen3-vl:4b-instruct
if ($LASTEXITCODE -ne 0) { throw "Model download failed." }
& $Ollama.Source create $Candidate -f (Join-Path $PSScriptRoot "Modelfile")
if ($LASTEXITCODE -ne 0) { throw "Candidate creation failed." }
Write-Output "Created $Candidate. Evaluate it before making it your stable model."
