#!/usr/bin/env bash
# install_deps.sh - Instalador para Linux del Adobe Enhance Watcher
# Crea/actualiza el .venv, instala dependencias Python, descarga el Chromium
# de Playwright y verifica ffmpeg + notify-send.
set -euo pipefail

cd "$(dirname "$0")"

echo "===================================================="
echo " Instalador - Adobe Enhance Watcher (Linux)"
echo "===================================================="
echo

# --- Crear/usar el entorno virtual ---
if command -v uv >/dev/null 2>&1; then
    echo "[OK] uv detectado. Creando/actualizando .venv..."
    uv venv .venv --python 3.12 2>/dev/null || uv venv .venv
    VENV_PY="./.venv/bin/python"
    uv pip install --python "$VENV_PY" -r requirements.txt
else
    echo "[AVISO] uv no encontrado. Usando python3 + venv estandar."
    python3 -m venv .venv
    VENV_PY="./.venv/bin/python"
    "$VENV_PY" -m pip install --upgrade pip --quiet
    "$VENV_PY" -m pip install -r requirements.txt
fi
echo "[OK] Dependencias Python instaladas."

# --- Descargar Chromium de Playwright ---
echo
echo "Descargando Chromium de Playwright..."
"$VENV_PY" -m playwright install chromium
echo "[OK] Chromium de Playwright listo."

# --- Verificar ffmpeg ---
echo
if command -v ffmpeg >/dev/null 2>&1; then
    echo "[OK] ffmpeg detectado: $(ffmpeg -version | head -1)"
else
    echo "[AVISO] ffmpeg no encontrado. Instalalo con:  sudo pacman -S ffmpeg"
fi

# --- Verificar notify-send (notificaciones de escritorio) ---
if command -v notify-send >/dev/null 2>&1; then
    echo "[OK] notify-send detectado."
else
    echo "[AVISO] notify-send no encontrado. Instalalo con:  sudo pacman -S libnotify"
fi

echo
echo "===================================================="
echo " Instalacion completada."
echo
echo " SIGUIENTE PASO:"
echo "   ./start_watcher.sh"
echo " La primera vez abrira Chromium para que inicies"
echo " sesion en Adobe Podcast (podcast.adobe.com)."
echo "===================================================="
