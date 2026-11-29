# Arranca el proyecto y muestra un enlace publico a la interfaz.
# Uso: powershell -ExecutionPolicy Bypass -File .\publicar.ps1
# Archivo sin tildes a proposito: Windows PowerShell 5.1 las leeria mal.
Set-Location $PSScriptRoot

if (-not (Test-Path .env)) {
    $clave = "jarvis-" + [guid]::NewGuid().ToString("N").Substring(0, 12)
    @"
ANTHROPIC_API_KEY=
CLAUDE_MODEL=claude-sonnet-5-5
MODO_DEMO=false
UMBRAL_RELEVANCIA=0.40
WEB_PASSWORD=$clave
"@ | Set-Content .env -Encoding ascii
}

function Test-Linea($patron) { [bool](Select-String -Path .env -Pattern $patron -Quiet) }

if (-not (Test-Linea '^WEB_PASSWORD=\S{10,}')) {
    Write-Host "Pon en .env una WEB_PASSWORD de al menos 10 caracteres y vuelve a ejecutar."
    notepad .env
    exit 1
}
if (-not (Test-Linea '^ANTHROPIC_API_KEY=\S') -and -not (Test-Linea '^MODO_DEMO=true')) {
    Write-Host "Pega tu clave despues de ANTHROPIC_API_KEY=, guarda y vuelve a ejecutar."
    notepad .env
    exit 1
}

# El enlace publico siempre pide contrasena (en uso local no se pide).
$env:CLAVE_PUBLICA = (Select-String -Path .env -Pattern '^WEB_PASSWORD=(\S+)').Matches[0].Groups[1].Value

docker compose --profile publico up -d --build servicio n8n web tunel-web
if ($LASTEXITCODE -ne 0) { Write-Host "Docker fallo. Esta abierto Docker Desktop?"; exit 1 }

$url = $null
foreach ($intento in 1..30) {
    $registro = cmd /c "docker compose --profile publico logs tunel-web 2>&1" | Out-String
    $hallados = [regex]::Matches($registro, 'https://[a-z0-9-]+\.trycloudflare\.com')
    if ($hallados.Count -gt 0) { $url = $hallados[$hallados.Count - 1].Value; break }
    Start-Sleep -Seconds 2
}
if (-not $url) { Write-Host "No encontre el enlace. Revisa: docker compose logs tunel-web"; exit 1 }

Write-Host ""
Write-Host "Enlace:      $url"
Write-Host "Usuario:     docente"
Write-Host "Contrasena:  el valor de WEB_PASSWORD en .env"
Write-Host "Para cerrar el enlace: docker compose --profile publico stop tunel-web"
