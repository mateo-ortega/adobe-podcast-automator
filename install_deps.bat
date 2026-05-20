@echo off
title Instalador - Adobe Enhance Watcher
echo.
echo ====================================================
echo  Instalador - Adobe Enhance Watcher
echo ====================================================
echo.

cd /d "%~dp0"

rem --- Buscar Python (py launcher, python, o rutas comunes) ---
set PYTHON_CMD=

py --version >nul 2>&1
if %errorlevel%==0 (
    set PYTHON_CMD=py
    goto python_found
)

python --version >nul 2>&1
if %errorlevel%==0 (
    set PYTHON_CMD=python
    goto python_found
)

python3 --version >nul 2>&1
if %errorlevel%==0 (
    set PYTHON_CMD=python3
    goto python_found
)

rem Rutas comunes de instalacion de Python
for %%V in (313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        set PYTHON_CMD="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
        goto python_found
    )
)

echo [ERROR] Python no encontrado en el sistema.
echo.
echo Opciones:
echo   1. Descarga Python desde https://python.org
echo      IMPORTANTE: marca "Add Python to PATH" durante la instalacion.
echo   2. Si ya tienes Python instalado, agrega su carpeta al PATH.
echo.
pause
exit /b 1

:python_found
echo [OK] Python encontrado: %PYTHON_CMD%
%PYTHON_CMD% --version

echo.

rem --- Verificar ffmpeg ---
ffmpeg -version >nul 2>&1
if %errorlevel%==0 (
    echo [OK] ffmpeg detectado.
    goto ffmpeg_ok
)

echo [AVISO] ffmpeg no encontrado. Intentando instalar con winget...
winget install --id Gyan.FFmpeg -e --silent 2>nul
if %errorlevel%==0 (
    echo [OK] ffmpeg instalado via winget.
    goto ffmpeg_ok
)

echo.
echo [AVISO] No se pudo instalar ffmpeg automaticamente.
echo Instala ffmpeg manualmente:
echo   1. Ve a https://ffmpeg.org/download.html
echo   2. Descarga la version para Windows
echo   3. Extrae y agrega la carpeta bin al PATH del sistema
echo.
echo El resto de la instalacion continua, pero el watcher
echo necesita ffmpeg para procesar los videos.
echo.

:ffmpeg_ok

rem --- Instalar dependencias Python ---
echo Instalando paquetes Python...
echo.

%PYTHON_CMD% -m pip install --upgrade pip --quiet
%PYTHON_CMD% -m pip install watchdog playwright plyer --quiet

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Fallo al instalar paquetes.
    echo Intenta correr este script como Administrador.
    pause
    exit /b 1
)

echo [OK] Paquetes instalados: watchdog, playwright, plyer

rem --- Instalar Chrome para Playwright ---
echo.
echo Configurando Playwright con Chrome...
%PYTHON_CMD% -m playwright install chrome >nul 2>&1
if %errorlevel% neq 0 (
    echo [AVISO] No se pudo instalar Chrome via Playwright.
    echo Asegurate de tener Google Chrome instalado en el sistema.
) else (
    echo [OK] Playwright configurado correctamente.
)

rem --- Guardar comando Python para start_watcher ---
echo %PYTHON_CMD% > "%~dp0python_cmd.txt"

echo.
echo ====================================================
echo  Instalacion completada!
echo.
echo  SIGUIENTE PASO:
echo  Ejecuta "start_watcher.bat" para arrancar.
echo  La primera vez abrira Chrome para que inicies
echo  sesion en Adobe Podcast (podcast.adobe.com).
echo ====================================================
echo.
pause
