@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo Run setup.cmd first.
    goto failed
)
"%PYTHON%" -m pip install -r requirements.txt -r requirements-build.txt
if errorlevel 1 goto failed
"%PYTHON%" -m PyInstaller --clean --noconfirm --onefile --windowed --name MathGenerator question_generator_v18.py
if errorlevel 1 goto failed
"%PYTHON%" -m PyInstaller --clean --noconfirm --onefile --windowed --name ExpansionGenerator expansion_generator.py
if errorlevel 1 goto failed
for %%F in (question_generator_presets.json question_generator_question_presets.json install_miktex.cmd install_miktex.ps1) do if exist "%%F" copy /Y "%%F" "dist\" >nul
explorer "%~dp0dist"
echo Build completed.
pause
exit /b 0
:failed
echo Build failed.
pause
exit /b 1
