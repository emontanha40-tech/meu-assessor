# Cópia segura semanal do Meu Assessor (pedido do pastor, 29/10/2026).
#
# Junta num único arquivo trancado com senha (7-Zip, AES-256, até os nomes dos arquivos ficam escondidos):
#   - o .env (chaves) e a pasta credenciais/, se existir;
#   - uma cópia nova do banco do assessor (feita pelo serviço "backup" do Docker);
#   - app/dados (importações, PDFs, comprovantes, conhecimento), sem as cópias antigas do banco.
# Leva o arquivo para o Google Drive e guarda as 4 mais novas lá.
#
# A senha é a COPIA_SENHA do .env, colocada pelo pastor. Ela nunca aparece na tela nem no registro.
# O pastor guarda a senha também fora do PC (papel): sem ela, a cópia não abre.
#
# Uso:  powershell -ExecutionPolicy Bypass -File scripts\copia-segura.ps1
param(
    [string]$Destino = "G:\Meu Drive\Meu Assessor - copias",
    [int]$Guardar = 4
)
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$registro = Join-Path $raiz "app\dados\copia-segura.log"
$sete = "C:\Program Files\7-Zip\7z.exe"

function Anotar([string]$texto) {
    $linha = "{0:yyyy-MM-dd HH:mm}  {1}" -f (Get-Date), $texto
    Write-Output $linha
    Add-Content -Path $registro -Value $linha -Encoding UTF8
}

try {
    $linhaSenha = Get-Content (Join-Path $raiz ".env") | Where-Object { $_ -match '^COPIA_SENHA=' } | Select-Object -First 1
    $senha = if ($linhaSenha) { $linhaSenha.Substring(12).Trim() } else { "" }
    if ($senha.Length -lt 8) { throw "falta a COPIA_SENHA no .env (no mínimo 8 caracteres)" }
    if (-not (Test-Path $sete)) { throw "7-Zip não encontrado em $sete" }
    if (-not (Test-Path (Split-Path -Qualifier $Destino))) { throw "Google Drive não está aberto (unidade $(Split-Path -Qualifier $Destino) não encontrada)" }

    # Cópia nova do banco, feita dentro do Docker (o serviço backup já tem acesso ao banco).
    $dump = Join-Path $raiz "app\dados\backups\assessor-semanal.sql.gz"
    docker exec meu-assessor-backup-1 sh -c "pg_dump -h postgres -U assessor -d assessor --no-owner | gzip > /backups/assessor-semanal.sql.gz.tmp && mv /backups/assessor-semanal.sql.gz.tmp /backups/assessor-semanal.sql.gz"
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path $dump) -or (Get-Item $dump).Length -lt 1000) { throw "a cópia do banco falhou (o Docker está ligado?)" }

    $nome = "meu-assessor-{0:yyyy-MM-dd}.7z" -f (Get-Date)
    $temp = Join-Path $env:TEMP $nome
    if (Test-Path $temp) { Remove-Item $temp -Force }

    Push-Location $raiz
    try {
        $itens = @(".env", "app\dados")
        if (Test-Path "credenciais") { $itens += "credenciais" }
        # As cópias antigas do banco ficam de fora; a semanal entra.
        & $sete a -t7z -mhe=on -mx=5 "-p$senha" $temp @itens "-xr!backups" "-x!app\dados\copia-segura.log" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "o 7-Zip não conseguiu montar a cópia" }
        & $sete a -t7z -mhe=on "-p$senha" $temp "app\dados\backups\assessor-semanal.sql.gz" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "o 7-Zip não conseguiu incluir o banco" }
        & $sete t "-p$senha" $temp | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "a conferência da cópia falhou" }
    } finally { Pop-Location }

    New-Item -ItemType Directory -Force -Path $Destino | Out-Null
    Move-Item $temp (Join-Path $Destino $nome) -Force
    Get-ChildItem $Destino -Filter "meu-assessor-*.7z" | Sort-Object Name -Descending | Select-Object -Skip $Guardar |
        Remove-Item -Force
    $mb = [math]::Round((Get-Item (Join-Path $Destino $nome)).Length / 1MB, 1)
    Anotar "OK: $nome ($mb MB) no Google Drive, conferida"
} catch {
    Anotar "ERRO: $($_.Exception.Message)"
    exit 1
}
