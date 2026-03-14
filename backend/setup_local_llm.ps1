# Local LLM Setup (PowerShell)
# Usage: Open PowerShell in backend folder and run: .\setup_local_llm.ps1

Write-Host "=== AutoAnalyst Local LLM Quick Setup ===" -ForegroundColor Green

# 1) Ensure Python environment installed and active
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python not found. Install Python 3.11+ and re-run this script."
    exit 1
}

Write-Host "Installing required packages..." -ForegroundColor Cyan
python -m pip install --upgrade pip
python -m pip install llama-cpp-python

# 2) Download a quantized model if not existing.
$defaultPath = "$PSScriptRoot\models"
if (-not (Test-Path $defaultPath)) {
    New-Item -ItemType Directory -Path $defaultPath | Out-Null
}

$modelFile = "$defaultPath\llama-2-7b-q4_0.bin"
if (Test-Path $modelFile) {
    Write-Host "Local model already present: $modelFile" -ForegroundColor Yellow
} else {
    Write-Host "Please download a quantized LLaMA 2 7B model (q4_0) and place it at:" -ForegroundColor Cyan
    Write-Host "    $modelFile" -ForegroundColor White
    Write-Host "Suggested source: https://huggingface.co/eachadea/llama-2-7b-ggml" -ForegroundColor White
    Write-Host "(Download may require Hugging Face account.)" -ForegroundColor White
}

Write-Host "\nNow set LOCAL_LLM_MODEL_PATH in backend\\.env to the model file path." -ForegroundColor Green
Write-Host "example: LOCAL_LLM_MODEL_PATH=D:\\JONAS\\PROJECTS\\autoanalyst\\backend\\models\\llama-2-7b-q4_0.bin" -ForegroundColor White
Write-Host "\nThen run your pipeline with ai_model=local-llama." -ForegroundColor Green
