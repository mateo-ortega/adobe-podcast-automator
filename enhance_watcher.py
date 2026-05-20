"""
enhance_watcher.py
==================
Vigila la carpeta en busca de videos nuevos (.mp4, .mov).
Cuando detecta uno:
  1. Extrae el audio con ffmpeg.
  2. Sube el audio a Adobe Podcast Enhance (navegador automatizado).
  3. Descarga el audio mejorado.
  4. Re-ensambla el video con el audio mejorado.
  5. Mueve el resultado a la subcarpeta "enhanced".
  6. Envía una notificación de escritorio.
"""

import os
import sys
import time
import shutil
import logging
import subprocess
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# ── Rutas ───────────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).parent.resolve()
ENHANCED_DIR  = BASE_DIR / "enhanced"
TEMP_DIR      = BASE_DIR / ".temp_enhance"
LOG_FILE      = BASE_DIR / "enhance_log.txt"

# Extensiones de video a vigilar
VIDEO_EXTENSIONS = {".mp4", ".mov"}

# Subcarpetas a ignorar (no procesar videos que ya están ahí)
IGNORE_DIRS = {"enhanced", ".temp_enhance"}

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger(__name__)


# ── Notificación ─────────────────────────────────────────────────────────────
def notify(title: str, message: str):
    """Muestra una notificación de escritorio en Windows."""
    try:
        from plyer import notification
        notification.notify(
            title=title,
            message=message,
            app_name="Adobe Enhance Bot",
            timeout=10,
        )
    except Exception as e:
        log.warning(f"No se pudo enviar notificación: {e}")


# ── ffmpeg helpers ────────────────────────────────────────────────────────────
def run_ffmpeg(*args, check=True):
    cmd = ["ffmpeg", "-y"] + list(args)
    log.info("ffmpeg: " + " ".join(str(a) for a in cmd))
    result = subprocess.run(cmd, capture_output=True, text=True)
    if check and result.returncode != 0:
        raise RuntimeError(f"ffmpeg falló:\n{result.stderr}")
    return result


def extract_audio(video_path: Path, audio_out: Path):
    """Extrae el audio del video y lo guarda como WAV de alta calidad."""
    log.info(f"Extrayendo audio de: {video_path.name}")
    run_ffmpeg(
        "-i", str(video_path),
        "-vn",                  # Sin video
        "-acodec", "pcm_s16le", # WAV sin compresión
        "-ar", "44100",         # 44.1 kHz (requerido por Adobe Podcast)
        "-ac", "1",             # Mono (Adobe Podcast trabaja mejor así)
        str(audio_out),
    )
    log.info(f"Audio extraído: {audio_out.name}")


def merge_audio(video_path: Path, audio_path: Path, output_path: Path):
    """Combina el video original (sin audio) con el audio mejorado."""
    log.info(f"Re-ensamblando video con audio mejorado…")
    run_ffmpeg(
        "-i", str(video_path),
        "-i", str(audio_path),
        "-c:v", "copy",          # Copia el video sin re-encodear
        "-c:a", "aac",           # Codifica el audio en AAC
        "-b:a", "192k",
        "-map", "0:v:0",         # Video del primer input
        "-map", "1:a:0",         # Audio del segundo input
        "-shortest",
        str(output_path),
    )
    log.info(f"Video ensamblado: {output_path.name}")


# ── Pipeline de procesamiento ─────────────────────────────────────────────────
def process_video(video_path: Path):
    """Ejecuta el pipeline completo para un video."""
    log.info("=" * 60)
    log.info(f"NUEVO VIDEO DETECTADO: {video_path.name}")
    log.info("=" * 60)

    # Crear carpetas necesarias
    ENHANCED_DIR.mkdir(exist_ok=True)
    TEMP_DIR.mkdir(exist_ok=True)

    stem = video_path.stem
    suffix = video_path.suffix.lower()

    audio_raw      = TEMP_DIR / f"{stem}_raw.wav"
    audio_enhanced = TEMP_DIR / f"{stem}_enhanced.wav"
    output_video   = ENHANCED_DIR / f"{stem}_enhanced{suffix}"

    try:
        # 1. Extraer audio
        extract_audio(video_path, audio_raw)

        # 2. Mejorar audio con Adobe Podcast
        log.info("Iniciando Adobe Podcast Enhance…")
        from adobe_enhance import enhance_audio
        success = enhance_audio(audio_raw, audio_enhanced)

        if not success or not audio_enhanced.exists():
            raise RuntimeError("Adobe Podcast no devolvió el audio mejorado.")

        log.info("Audio mejorado descargado correctamente.")

        # 3. Re-ensamblar video
        merge_audio(video_path, audio_enhanced, output_video)

        # 4. Notificar
        log.info(f"✓ Proceso completado: {output_video.name}")
        notify(
            "✓ Video mejorado listo",
            f"{video_path.name} → enhanced/{output_video.name}",
        )

    except Exception as exc:
        log.error(f"ERROR procesando {video_path.name}: {exc}", exc_info=True)
        notify(
            "✗ Error al mejorar video",
            f"Fallo con {video_path.name}. Revisa enhance_log.txt",
        )

    finally:
        # Limpiar temporales
        for tmp in [audio_raw, audio_enhanced]:
            if tmp.exists():
                tmp.unlink()
        log.info("Archivos temporales eliminados.")


# ── Watchdog ──────────────────────────────────────────────────────────────────
class VideoHandler(FileSystemEventHandler):
    """Maneja eventos de creación de archivos en la carpeta vigilada."""

    def __init__(self):
        # Set para no procesar el mismo archivo dos veces
        self._seen = set()

    def on_created(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path).resolve()

        # Ignorar subcarpetas
        try:
            rel = path.relative_to(BASE_DIR)
            if rel.parts[0] in IGNORE_DIRS:
                return
        except ValueError:
            return

        if path.suffix.lower() not in VIDEO_EXTENSIONS:
            return

        if path in self._seen:
            return
        self._seen.add(path)

        # Esperar a que el archivo termine de escribirse
        self._wait_for_file(path)
        process_video(path)

    @staticmethod
    def _wait_for_file(path: Path, timeout: int = 60):
        """Espera hasta que el archivo deje de crecer (escritura completa)."""
        prev_size = -1
        for _ in range(timeout):
            try:
                curr_size = path.stat().st_size
            except FileNotFoundError:
                time.sleep(1)
                continue
            if curr_size == prev_size and curr_size > 0:
                return
            prev_size = curr_size
            time.sleep(1)
        log.warning(f"Timeout esperando que {path.name} termine de escribirse.")


# ── Entrada principal ─────────────────────────────────────────────────────────
def main():
    log.info("=" * 60)
    log.info("Adobe Enhance Watcher arrancado")
    log.info(f"Vigilando: {BASE_DIR}")
    log.info(f"Salida:    {ENHANCED_DIR}")
    log.info("=" * 60)

    event_handler = VideoHandler()
    observer = Observer()
    observer.schedule(event_handler, str(BASE_DIR), recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Deteniendo watcher…")
        observer.stop()
    observer.join()
    log.info("Watcher detenido.")


if __name__ == "__main__":
    main()
