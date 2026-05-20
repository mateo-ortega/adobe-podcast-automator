@echo off
title Adobe Enhance Watcher - Activo

cd /d "%~dp0"

rem --- Buscar Python ---
set PYTHON_CMD=

rem Leer el comando guardado por install_deps
if exist "%~dp0python_cmd.txt" (
    set /p PYTHON_CMD=<"%~dp0python_cmd.txt"
    goto check_python
)

py --version >nul 2>&1
if %errorlevel%==0 ( set PYTHON_CMD=py & goto check_python )

python --version >nul 2>&1
if %errorlevel%==0 ( set PYTHON_CMD=python & goto check_python )

python3 --version >nul 2>&1
if %errorlevel%==0 ( set PYTHON_CMD=python3 & goto check_python )

for %%V in (313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        set PYTHON_CMD="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
        goto check_python
    )
)

echo [ERROR] Python no encontrado. Ejecuta install_deps.bat primero.
pause
exit /b 1

:check_python
echo.
echo ====================================================
echo  Adobe Enhance Watcher - En ejecucion
echo  Carpeta vigilada: %~dp0
echo  Videos mejorados: %~dp0enhanced\
echo  Log:              %~dp0enhance_log.txt
echo.
echo  Copia tus videos MP4 o MOV a esta carpeta y el
echo  proceso comienza automaticamente.
echo.
echo  Para detener: Ctrl+C o cierra esta ventana
echo ====================================================
echo.

%PYTHON_CMD% enhance_watcher.py

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] El watcher termino con errores.
    echo Revisa enhance_log.txt para mas detalles.
    pause
)
