# Lote reduzido (25 perfis) dos 4 modos do item 13, com checagem antes de cada lote.
# Uso: .\roda_amostra.ps1 [-Sufixo a1] [-Modos padrao,sementes,cadastro,ambos]
param(
    [string]$Sufixo = "a1",
    [string[]]$Modos = @("padrao", "sementes", "cadastro", "ambos")
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path amostra25.txt)) { python amostra.py selecionar }
$ids = (Get-Content amostra25.txt -Raw).Trim()

if (($Modos -contains "cadastro") -or ($Modos -contains "ambos") -or ($Modos -contains "ambos150")) {
    $idade = (New-TimeSpan -Start (Get-Item empresas_ats.json -ErrorAction Stop).LastWriteTime -End (Get-Date)).Days
    if ($idade -ge 7) { throw "empresas_ats.json tem $idade dias; o motor ignora cadastro com mais de 7 dias. Rode rastreio_empresas.py antes." }
}

$flags = @{
    padrao    = @()
    sementes  = @("--com-prioridade-area", "--semente-filtro-titulo", "estrito")
    cadastro  = @("--com-cadastro")
    ambos     = @("--com-prioridade-area", "--semente-filtro-titulo", "estrito", "--com-cadastro")
    padrao150 = @("--teto-vagas", "150")
    ambos150  = @("--com-prioridade-area", "--semente-filtro-titulo", "estrito", "--com-cadastro", "--teto-vagas", "150")
}
$comCadastro = "cadastro", "ambos", "ambos150"
$pastas = @()
foreach ($m in $Modos) {
    $dir = "massa-v810-$m-$Sufixo"
    $pastas += $dir
    Remove-Item cache_fontes.json -ErrorAction SilentlyContinue
    python teste_massa.py --planner openai --sem-esperas --teto-total 1.5 --so $ids --sem-repeticao @($flags[$m]) --dir $dir
    python teste_massa.py --analisar --dir $dir
    if ($m -in $comCadastro) { python amostra.py checar $dir --cadastro } else { python amostra.py checar $dir }
}
python amostra.py comparar @pastas
