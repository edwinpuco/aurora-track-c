# Sirve la carpeta web/ en http://localhost:8080 (sin instalar nada: solo PowerShell).
#   powershell -ExecutionPolicy Bypass -File web\servir.ps1            # 1 hilo WASM
#   powershell -ExecutionPolicy Bypass -File web\servir.ps1 -Aislado   # COOP/COEP: habilita hilos WASM (requiere vendor/ local)
# Para probar en un teléfono hace falta https (WebCrypto y service worker): publiquen web/ en GitHub Pages.
param([int]$Puerto = 8080, [switch]$Aislado)
$raiz = $PSScriptRoot
$tipos = @{ ".html" = "text/html; charset=utf-8"; ".js" = "text/javascript; charset=utf-8"; ".mjs" = "text/javascript; charset=utf-8";
            ".json" = "application/json; charset=utf-8"; ".wasm" = "application/wasm"; ".onnx" = "application/octet-stream";
            ".css" = "text/css; charset=utf-8"; ".png" = "image/png"; ".ico" = "image/x-icon" }
$http = New-Object System.Net.HttpListener
$http.Prefixes.Add("http://localhost:$Puerto/")
$http.Start()
Write-Output "Sirviendo $raiz en http://localhost:$Puerto/  (Ctrl+C para terminar)"
try {
    while ($http.IsListening) {
        $ctx = $http.GetContext()
        $ruta = [Uri]::UnescapeDataString($ctx.Request.Url.AbsolutePath.TrimStart("/"))
        if ($ruta -eq "") { $ruta = "index.html" }
        $archivo = [IO.Path]::GetFullPath((Join-Path $raiz $ruta))
        $resp = $ctx.Response
        if ($Aislado) {
            $resp.Headers.Add("Cross-Origin-Opener-Policy", "same-origin")
            $resp.Headers.Add("Cross-Origin-Embedder-Policy", "require-corp")
        }
        if ($archivo.StartsWith($raiz) -and (Test-Path $archivo -PathType Leaf)) {
            $bytes = [IO.File]::ReadAllBytes($archivo)
            $ext = [IO.Path]::GetExtension($archivo).ToLower()
            $resp.ContentType = $(if ($tipos.ContainsKey($ext)) { $tipos[$ext] } else { "application/octet-stream" })
            $resp.ContentLength64 = $bytes.Length
            $resp.OutputStream.Write($bytes, 0, $bytes.Length)
        } else {
            $resp.StatusCode = 404
        }
        $resp.Close()
        Write-Output ("{0} {1} {2}" -f (Get-Date -Format HH:mm:ss), $resp.StatusCode, $ruta)
    }
} finally { $http.Stop() }
