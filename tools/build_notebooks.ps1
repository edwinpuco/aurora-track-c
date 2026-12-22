# Construye los .ipynb a partir de notebooks/fuentes/*.nbsrc
#   ##> md            empieza una celda markdown
#   ##> code          empieza una celda de código
#   ##> include ruta  (dentro de una celda de código) pega el contenido de ruta (relativa a la raíz)
# Uso:  powershell -ExecutionPolicy Bypass -File tools\build_notebooks.ps1
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
$utf8 = New-Object System.Text.UTF8Encoding($false)

function New-Celda($tipo, $lineas) {
    while ($lineas.Count -gt 0 -and $lineas[$lineas.Count - 1].Trim() -eq "") { $lineas.RemoveAt($lineas.Count - 1) }
    $texto = ($lineas -join "`n")
    if ($tipo -eq "code") {
        return [ordered]@{ cell_type = "code"; execution_count = $null; metadata = @{}; outputs = @(); source = $texto }
    }
    return [ordered]@{ cell_type = "markdown"; metadata = @{}; source = $texto }
}

Get-ChildItem (Join-Path $raiz "notebooks\fuentes") -Filter *.nbsrc | ForEach-Object {
    $lineas = [IO.File]::ReadAllLines($_.FullName, $utf8)
    $celdas = New-Object System.Collections.ArrayList
    $tipo = $null
    $actual = New-Object System.Collections.Generic.List[string]
    foreach ($l in $lineas) {
        if ($l -match '^##> (md|code)\s*$') {
            if ($tipo) { [void]$celdas.Add((New-Celda $tipo $actual)) }
            $tipo = $Matches[1]; if ($tipo -eq "md") { $tipo = "markdown" }
            $actual = New-Object System.Collections.Generic.List[string]
        } elseif ($l -match '^##> include (.+)$') {
            $ruta = Join-Path $raiz $Matches[1].Trim()
            foreach ($x in [IO.File]::ReadAllLines($ruta, $utf8)) { $actual.Add($x) }
        } else {
            $actual.Add($l)
        }
    }
    if ($tipo) { [void]$celdas.Add((New-Celda $tipo $actual)) }
    $nb = [ordered]@{
        cells = $celdas
        metadata = [ordered]@{
            colab = @{ provenance = @() }
            kernelspec = @{ display_name = "Python 3"; language = "python"; name = "python3" }
            language_info = @{ name = "python" }
        }
        nbformat = 4
        nbformat_minor = 0
    }
    $json = $nb | ConvertTo-Json -Depth 20
    $salida = Join-Path $raiz ("notebooks\" + $_.BaseName + ".ipynb")
    [IO.File]::WriteAllText($salida, $json, $utf8)
    $null = [IO.File]::ReadAllText($salida, $utf8) | ConvertFrom-Json   # valida que sea JSON
    Write-Output ("{0}: {1} celdas" -f (Split-Path $salida -Leaf), $celdas.Count)
}
