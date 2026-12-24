@echo off
setlocal
cd /d "%~dp0"

set "VENV_DIR=%~dp0venv"
set "PYTHON_EXE=%VENV_DIR%\Scripts\python.exe"
set "PYTHONW_EXE=%VENV_DIR%\Scripts\pythonw.exe"

if not exist "%PYTHON_EXE%" goto create_environment

"%PYTHON_EXE%" -c "import sys" >nul 2>&1
if errorlevel 1 goto repair_environment

"%PYTHON_EXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 goto install_dependencies
goto launch_application

:create_environment
where py >nul 2>&1
if not errorlevel 1 goto create_with_py
where python >nul 2>&1
if errorlevel 1 goto python_not_found
python -m venv "%VENV_DIR%"
if errorlevel 1 goto environment_failed
goto install_dependencies

:create_with_py
py -3 -m venv "%VENV_DIR%"
if errorlevel 1 goto environment_failed
goto install_dependencies

:repair_environment
echo O ambiente virtual existente nao iniciou. Tentando repara-lo...
where py >nul 2>&1
if not errorlevel 1 goto repair_with_py
where python >nul 2>&1
if errorlevel 1 goto python_not_found
python -m venv --upgrade "%VENV_DIR%"
if errorlevel 1 goto environment_failed
goto install_dependencies

:repair_with_py
py -3 -m venv --upgrade "%VENV_DIR%"
if errorlevel 1 goto environment_failed
goto install_dependencies

:install_dependencies
echo Preparando a interface grafica (PySide6). Aguarde...
"%PYTHON_EXE%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto dependency_failed
"%PYTHON_EXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 goto repair_dependencies

:launch_application
if /I "%~1"=="--check" goto environment_ready

where ffmpeg >nul 2>&1
if errorlevel 1 echo AVISO: FFmpeg nao foi encontrado no PATH. A interface abrira, mas as conversoes ficarao indisponiveis.

if not exist "%PYTHONW_EXE%" goto pythonw_not_found
start "" "%PYTHONW_EXE%" "%~dp0convertFilme.py"
if errorlevel 1 goto application_failed
exit /b 0

:environment_ready
echo Ambiente pronto: Python e PySide6 estao instalados.
where ffmpeg >nul 2>&1
if errorlevel 1 echo AVISO: FFmpeg nao foi encontrado no PATH.
exit /b 0

:python_not_found
echo ERRO: Python 3 nao foi encontrado. Instale Python e habilite o launcher py ou adicione python ao PATH.
goto failed

:environment_failed
echo ERRO: Nao foi possivel criar ou reparar o ambiente virtual.
goto failed

:dependency_failed
echo ERRO: Nao foi possivel instalar PySide6. Verifique sua conexao e tente novamente.
goto failed

:repair_dependencies
echo A instalacao do PySide6 esta corrompida. Reparando...
"%PYTHON_EXE%" -m pip install --upgrade --force-reinstall --no-cache-dir -r "%~dp0requirements.txt"
if errorlevel 1 goto dependency_failed
"%PYTHON_EXE%" -c "import PySide6" >nul 2>&1
if errorlevel 1 goto dependency_failed
goto launch_application

:pythonw_not_found
echo ERRO: pythonw.exe nao foi encontrado dentro do ambiente virtual.
goto failed

:application_failed
echo ERRO: Nao foi possivel abrir a aplicacao.

:failed
echo.
pause
exit /b 1
