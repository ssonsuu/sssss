$ErrorActionPreference = 'Stop'
function Find-Latex {
    $paths = @(Get-Command pdflatex.exe -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    foreach ($root in @("$env:LOCALAPPDATA\Programs\MiKTeX", "$env:ProgramFiles\MiKTeX", "${env:ProgramFiles(x86)}\MiKTeX")) {
        $paths += Join-Path $root 'miktex\bin\x64\pdflatex.exe'
        $paths += Join-Path $root 'miktex\bin\pdflatex.exe'
    }
    foreach ($p in $paths) { if ($p -and (Test-Path -LiteralPath $p -PathType Leaf)) { return $p } }
}
$latex = Find-Latex
if (-not $latex) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw 'winget unavailable. Install MiKTeX manually.' }
    & winget install --id MiKTeX.MiKTeX --exact --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw 'MiKTeX installation failed.' }
    $env:Path += ';' + [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
    $latex = Find-Latex
}
if (-not $latex) { $latex = (Read-Host 'Enter full path to pdflatex.exe').Trim().Trim('"') }
if (-not (Test-Path -LiteralPath $latex -PathType Leaf)) { throw 'pdflatex not found.' }
& $latex --version
if ($LASTEXITCODE -ne 0) { throw 'LaTeX verification failed.' }
$dir = (Resolve-Path -LiteralPath (Split-Path $latex -Parent)).Path.TrimEnd('\')
$old = [Environment]::GetEnvironmentVariable('Path','User')
$rest = @($old -split ';' | Where-Object { $_ -and $_.Trim().TrimEnd('\') -ne $dir })
[Environment]::SetEnvironmentVariable('Path', ((@($dir)+$rest) -join ';'), 'User')
if (([Environment]::GetEnvironmentVariable('Path','User') -split ';') -notcontains $dir) { throw 'LaTeX PATH write failed.' }
$env:Path = "$dir;$env:Path"
Write-Host "[PATH SAVED] $dir"
Write-Host 'In MiKTeX Console enable automatic installation of missing packages.'
