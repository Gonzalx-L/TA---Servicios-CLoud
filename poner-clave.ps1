# Guarda tu clave de Claude en .env sin mostrarla en pantalla y reinicia el servicio.
# Uso: powershell -ExecutionPolicy Bypass -File .\poner-clave.ps1
# Archivo sin tildes a proposito: Windows PowerShell 5.1 las leeria mal.
Set-Location $PSScriptRoot

if (-not (Test-Path .env)) { Copy-Item .env.example .env }

$segura = Read-Host "Pega tu clave de Claude (no se vera) y pulsa Enter" -AsSecureString
$clave = (New-Object System.Net.NetworkCredential("", $segura)).Password.Trim()
if ($clave -notmatch '^sk-ant-[A-Za-z0-9_-]{20,}$') {
    Write-Host "Eso no parece una clave completa (empieza por sk-ant-). No cambie nada."
    exit 1
}

$ruta = Join-Path $PSScriptRoot ".env"
$lineas = @(Get-Content $ruta -Encoding UTF8 |
    Where-Object { $_ -notmatch '^\s*(ANTHROPIC_API_KEY|MODO_DEMO)\s*=' })
$lineas += "ANTHROPIC_API_KEY=$clave"
$lineas += "MODO_DEMO=false"
[System.IO.File]::WriteAllLines($ruta, [string[]]$lineas, (New-Object System.Text.UTF8Encoding($false)))
Write-Host "Clave guardada en .env"

docker compose up -d servicio n8n web
if ($LASTEXITCODE -ne 0) { Write-Host "Docker fallo. Esta abierto Docker Desktop?"; exit 1 }
Write-Host "Listo. Abre http://localhost:7860 y haz una pregunta."
