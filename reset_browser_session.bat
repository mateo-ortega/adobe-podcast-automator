@echo off
chcp 65001 >nul
echo Este script elimina el perfil del navegador guardado.
echo Deberás volver a iniciar sesion en Adobe Podcast la proxima vez.
echo.
set /p confirm="¿Continuar? (s/n): "
if /i "%confirm%"=="s" (
    if exist "%~dp0.browser_profile" (
        rmdir /s /q "%~dp0.browser_profile"
        echo Perfil eliminado. La proxima ejecucion pedira login de nuevo.
    ) else (
        echo No habia perfil guardado.
    )
)
pause
