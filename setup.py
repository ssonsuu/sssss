Set-Location $PSScriptRoot

# Install Python requirements
python -m pip install -r requirements.txt

if ($LASTEXITCODE -ne 0) {
    throw "Python dependency installation failed."
}

# Check LaTeX environment
if (Get-Command pdflatex -ErrorAction SilentlyContinue) {

    Write-Host "LaTeX is already installed."

} else {

    Write-Host "Installing MiKTeX..."

    winget install `
        --id MiKTeX.MiKTeX `
        --exact `
        --accept-package-agreements `
        --accept-source-agreements

    if ($LASTEXITCODE -ne 0) {
        throw "MiKTeX installation failed."
    }

    Write-Host "Please restart PyCharm to refresh PATH."
}

Write-Host "Setup completed."