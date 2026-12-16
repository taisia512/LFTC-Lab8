$ErrorActionPreference = 'Stop'
$python = 'python'
if (Get-Command py -ErrorAction SilentlyContinue) { $python = 'py' }
foreach ($path in '.venv\Scripts\python.exe', '..\L6\.venv\Scripts\python.exe') {
    $candidate = Join-Path $PSScriptRoot $path
    if (Test-Path $candidate) {
        $python = $candidate
        break
    }
}

# prefer msys2 when several gcc versions are installed
$oldPath = $env:Path
$gcc = Get-Command gcc -All | Where-Object { $_.Source -like '*\ucrt64\bin\gcc.exe' } | Select-Object -First 1
try {
    if ($gcc -and !$env:CC) {
        $env:Path = "$(Split-Path $gcc.Source);$oldPath"
    }
    & $python -B -u (Join-Path $PSScriptRoot 'compare.py')
    if ($LASTEXITCODE) { throw 'Comparison failed' }
} finally {
    $env:Path = $oldPath
}
