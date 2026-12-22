# Baja ONNX Runtime Web a web/vendor/ para que la app funcione sin conexión y sin CDN.
#   powershell -ExecutionPolicy Bypass -File web\descargar_vendor.ps1
$version = "1.31.1"
$base = "https://cdn.jsdelivr.net/npm/onnxruntime-web@$version/dist"
$destino = Join-Path $PSScriptRoot "vendor"
New-Item -ItemType Directory -Force $destino | Out-Null
foreach ($a in @("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm")) {
    Invoke-WebRequest -Uri "$base/$a" -OutFile (Join-Path $destino $a) -UseBasicParsing
    Write-Output ("{0,-32} {1,8:N0} KB" -f $a, ((Get-Item (Join-Path $destino $a)).Length / 1KB))
}
