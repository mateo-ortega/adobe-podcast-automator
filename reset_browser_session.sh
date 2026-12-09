#!/usr/bin/env bash
# reset_browser_session.sh - Elimina el perfil del navegador guardado.
# Tras esto habra que volver a iniciar sesion en Adobe Podcast.
set -euo pipefail

cd "$(dirname "$0")"

echo "Este script elimina el perfil del navegador guardado (.browser_profile)."
echo "Deberas volver a iniciar sesion en Adobe Podcast la proxima vez."
echo
read -r -p "Continuar? (s/n): " confirm
if [[ "$confirm" == "s" || "$confirm" == "S" ]]; then
    if [ -d ".browser_profile" ]; then
        rm -rf .browser_profile
        echo "Perfil eliminado. La proxima ejecucion pedira login de nuevo."
    else
        echo "No habia perfil guardado."
    fi
else
    echo "Cancelado."
fi
