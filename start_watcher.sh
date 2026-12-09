#!/usr/bin/env bash
# start_watcher.sh - Arranca el Adobe Enhance Watcher en Linux.
set -euo pipefail

cd "$(dirname "$0")"

VENV_PY="./.venv/bin/python"

if [ ! -x "$VENV_PY" ]; then
    echo "[ERROR] No existe el entorno virtual (.venv)."
    echo "        Ejecuta primero:  ./install_deps.sh"
    exit 1
fi

mkdir -p input enhanced

echo "===================================================="
echo " Adobe Enhance Watcher - En ejecucion"
echo " Carpeta vigilada: $(pwd)/input/"
echo " Videos mejorados: $(pwd)/enhanced/"
echo " Log:              $(pwd)/enhance_log.txt"
echo
echo " Copia tus videos MP4 o MOV a la carpeta input/ y el"
echo " proceso comienza automaticamente."
echo
echo " Para detener: Ctrl+C"
echo "===================================================="
echo

exec "$VENV_PY" enhance_watcher.py
