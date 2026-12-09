$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Add-UserPath([string]$dir) {
    if (-not (Test-Path -LiteralPath $dir -PathType Container)) { throw "Missing directory: $dir" }
    $dir = (Resolve-Path -LiteralPath $dir).Path.TrimEnd('\')
    $old = [Environment]::GetEnvironmentVariable('Path','User')
    $rest = @($old -split ';' | Where-Object { $_ -and $_.Trim().TrimEnd('\') -ne $dir })
    [Environment]::SetEnvironmentVariable('Path', ((@($dir)+$rest) -join ';'), 'User')
    $saved = [Environment]::GetEnvironmentVariable('Path','User')
    if (($saved -split ';') -notcontains $dir) { throw "PATH write failed: $dir" }
    $env:Path = (@($dir)+@($env:Path -split ';' | Where-Object { $_ -and $_.TrimEnd('\') -ne $dir })) -join ';'
    Write-Host "[PATH SAVED] $dir"
}
function Invoke-Checked([string]$exe, [string[]]$arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $exe $arguments ($LASTEXITCODE)" }
}
function Find-Python {
    $candidates = @("$PSScriptRoot\.venv\Scripts\python.exe", "$PSScriptRoot\venv\Scripts\python.exe")
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        # Listing installed runtimes does not request an automatic installation.
        try { $candidates += @(& py -0p 2>$null | ForEach-Object { if ($_ -match '([A-Za-z]:\\.*python\.exe)\s*$') { $Matches[1] } }) } catch {}
    }
    $candidates += @(Get-Command python.exe -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    foreach ($root in @("$env:LOCALAPPDATA\Python", "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles, 'C:\')) {
        if ($root -and (Test-Path $root)) { $candidates += @(Get-ChildItem $root -Directory -Filter 'Python*' -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'python.exe' }) }
    }
    foreach ($p in ($candidates | Select-Object -Unique)) {
        if ($p -and $p -notlike '*\WindowsApps\*' -and (Test-Path -LiteralPath $p -PathType Leaf)) {
            try { & $p -c 'import sys; assert sys.version_info.major == 3' 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { return $p } } catch {}
        }
    }
    return $null
}
try {
    $python = Find-Python
    if (-not $python) { $python = (Read-Host 'Enter full path to existing python.exe').Trim().Trim('"') }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf) -or $python -like '*\WindowsApps\*') { throw 'Existing Python executable required.' }
    $base = & $python -c 'import sys; print(sys._base_executable)'
    if ($LASTEXITCODE -ne 0 -or -not $base) { throw 'Cannot locate base Python.' }
    $base = (Resolve-Path -LiteralPath $base).Path
    Invoke-Checked $base @('-m','ensurepip','--upgrade','--default-pip')
    $scripts = & $base -c "import sysconfig; print(sysconfig.get_path('scripts'))"
    if ($LASTEXITCODE -ne 0 -or -not $scripts) { throw 'Cannot locate Scripts.' }
    if (-not (Test-Path (Join-Path $scripts 'pip.exe'))) { Invoke-Checked $base @('-m','pip','install','--force-reinstall','pip') }
    if (-not (Test-Path (Join-Path $scripts 'pip.exe'))) { throw 'Global pip.exe missing.' }
    Add-UserPath $scripts
    Add-UserPath (Split-Path $base -Parent)
    $venv = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
    $valid = $false
    if (Test-Path $venv) { try { & $venv -c 'import sys' 2>$null | Out-Null; $valid = ($LASTEXITCODE -eq 0) } catch {} }
    if (-not $valid) { Invoke-Checked $base @('-m','venv', (Join-Path $PSScriptRoot '.venv')) }
    Invoke-Checked $venv @('-m','ensurepip','--upgrade','--default-pip')
    Invoke-Checked $venv @('-m','pip','install','-r','requirements.txt')
    Invoke-Checked $venv @('-c','import tkinter; import sympy')
    & (Join-Path $PSScriptRoot 'install_miktex.ps1')
    if (-not $?) { throw 'LaTeX setup failed.' }
    Write-Host 'Setup completed. Restart PyCharm to refresh PATH.'
    exit 0
} catch { Write-Host $_ -ForegroundColor Red; exit 1 }
