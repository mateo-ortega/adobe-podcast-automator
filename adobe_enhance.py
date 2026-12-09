"""
adobe_enhance.py - Automatiza Adobe Podcast Enhance
- Espera el elemento #enhance-file-upload (no networkidle, que falla con Adobe)
- Maneja login completo con 2FA y cualquier locale (/es/ /en/)
- Reintenta upload si la pagina no responde (recarga y vuelve a intentar)
- Cierra modales de upsell antes de cada accion critica
- Descarga via boton "Descargar" con 3 intentos
"""

import time
import logging
import shutil
from pathlib import Path
from typing import Optional

log = logging.getLogger(__name__)

BROWSER_PROFILE    = Path(__file__).parent / ".browser_profile"
ENHANCE_URL        = "https://podcast.adobe.com/enhance"
PROCESSING_TIMEOUT = 10 * 60 * 1000
LOGIN_TIMEOUT      = 10 * 60 * 1000


def enhance_audio(audio_input: Path, audio_output: Path) -> bool:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout

    BROWSER_PROFILE.mkdir(exist_ok=True)

    with sync_playwright() as p:
        # Linux: usamos el Chromium que descarga Playwright (no hay Google Chrome
        # del sistema). Sin "channel" -> Playwright resuelve su Chromium bundled.
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(BROWSER_PROFILE),
            headless=False,
            accept_downloads=True,
            downloads_path=str(audio_output.parent),
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )

        page = context.pages[0] if context.pages else context.new_page()

        # 1. Navegar a Adobe Podcast
        log.info("Abriendo Adobe Podcast Enhance...")
        try:
            page.goto(ENHANCE_URL, wait_until="domcontentloaded", timeout=45000)
        except Exception as e:
            log.error(f"No se pudo abrir Adobe Podcast: {e}")
            context.close()
            return False

        page.wait_for_timeout(3000)

        # 2. Esperar login (cubre /es/ /en/ y 2FA)
        if not _is_enhance_page(page):
            log.info("=" * 55)
            log.info("ACCION REQUERIDA: Completa el login en el navegador.")
            log.info("Si hay verificacion en 2 pasos, apruebala en tu telefono.")
            log.info("El proceso continua automaticamente al terminar.")
            log.info("Tiempo disponible: 10 minutos.")
            log.info("=" * 55)
            try:
                _wait_for_enhance_ready(page, LOGIN_TIMEOUT)
                log.info("Login completado. Continuando...")
                page.wait_for_timeout(2000)
            except PWTimeout:
                log.error("Tiempo agotado esperando login (10 min).")
                _screenshot(page, "error_login.png")
                context.close()
                return False
        else:
            log.info("Sesion activa detectada.")

        # 3. Cerrar modales de upsell
        _dismiss_modals(page)
        page.wait_for_timeout(1500)

        # 4. Subir audio (con 1 reintento si falla)
        log.info(f"Subiendo: {audio_input.name}  ({audio_input.stat().st_size // 1024} KB)")
        upload_ok = False
        for upload_attempt in range(2):
            try:
                _upload_file(page, audio_input)
                upload_ok = True
                break
            except Exception as e:
                log.warning(f"Intento de upload {upload_attempt + 1} fallo: {e}")
                if upload_attempt == 0:
                    log.info("Recargando pagina y reintentando upload...")
                    try:
                        page.goto(ENHANCE_URL, wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(3000)
                        _dismiss_modals(page)
                        page.wait_for_timeout(1500)
                    except Exception as nav_e:
                        log.warning(f"Error al recargar: {nav_e}")

        if not upload_ok:
            log.error("Upload fallido tras 2 intentos.")
            _screenshot(page, "error_upload.png")
            context.close()
            return False

        # 5. Cerrar modales post-upload
        page.wait_for_timeout(2000)
        _dismiss_modals(page)

        # 6. Esperar procesamiento
        log.info("Esperando que Adobe procese el audio...")
        try:
            _wait_for_processing(page, PROCESSING_TIMEOUT)
        except PWTimeout:
            log.error("Timeout de procesamiento.")
            _screenshot(page, "error_timeout.png")
            context.close()
            return False

        # 7. Descargar resultado
        log.info("Descargando audio mejorado...")
        try:
            downloaded = _download_enhanced(page, audio_output.parent)
        except Exception as e:
            log.error(f"Error al descargar: {e}")
            _screenshot(page, "error_download.png")
            context.close()
            return False

        if downloaded and downloaded.resolve() != audio_output.resolve():
            shutil.move(str(downloaded), str(audio_output))

        context.close()
        return audio_output.exists()


def _is_enhance_page(page) -> bool:
    url = page.url.lower()
    return "podcast.adobe.com" in url and "enhance" in url


def _wait_for_enhance_ready(page, timeout_ms: int):
    """Espera hasta que la URL sea la pagina de enhance."""
    from playwright.sync_api import TimeoutError as PWTimeout
    deadline = time.time() + timeout_ms / 1000
    last_url = ""
    while time.time() < deadline:
        page.wait_for_timeout(2000)
        current = page.url.lower()
        if current != last_url:
            log.info(f"  Navegador en: {page.url[:90]}")
            last_url = current
        if _is_enhance_page(page):
            # Esperar a que la pagina termine de cargar
            try:
                page.wait_for_selector("#enhance-file-upload", state="attached", timeout=8000)
            except Exception:
                pass
            page.wait_for_timeout(1500)
            log.info("Pagina de enhance lista.")
            return
    raise PWTimeout("Login/2FA timeout: no se llego a la pagina de enhance")


def _dismiss_modals(page):
    """Cierra modales de upsell/upgrade. Intenta multiples selectores."""
    selectors = [
        '[data-testid="upsell-dialog-close-button"]',
        'button[aria-label="Close"]',
        'button[aria-label="Cerrar"]',
        '[data-testid*="close"]',
        'button:has-text("No, thanks")',
        'button:has-text("No, gracias")',
    ]
    total_closed = 0
    for sel in selectors:
        try:
            btns = page.locator(sel)
            n = btns.count()
            for i in range(n):
                try:
                    btns.nth(i).click(timeout=800)
                    page.wait_for_timeout(250)
                    total_closed += 1
                except Exception:
                    pass
        except Exception:
            pass
    if total_closed > 0:
        log.info(f"Cerrados {total_closed} modales.")


def _upload_file(page, audio_path: Path):
    """
    Sube el WAV usando #enhance-file-upload.
    Espera el elemento directamente en lugar de networkidle
    (Adobe Podcast tiene peticiones de red continuas que impiden networkidle).
    """
    # Esperar a que el input de upload exista en el DOM
    try:
        page.wait_for_selector("#enhance-file-upload", state="attached", timeout=25000)
        log.info("Input #enhance-file-upload encontrado.")
    except Exception as e:
        log.warning(f"wait_for_selector fallo: {e}  -- intentando de todos modos")

    page.wait_for_timeout(800)

    inp = page.locator("#enhance-file-upload")
    if inp.count() > 0:
        inp.first.set_input_files(str(audio_path))
        log.info("Archivo subido via #enhance-file-upload")
        page.wait_for_timeout(2000)
        return

    # Fallback: hacer visibles todos los inputs file
    log.warning("Fallback: forzando visibilidad del input file...")
    page.evaluate("""
        () => {
            document.querySelectorAll('input[type="file"]').forEach(i => {
                i.style.cssText = 'display:block!important;opacity:1!important;visibility:visible!important';
            });
        }
    """)
    page.wait_for_timeout(500)
    inp2 = page.locator("input[type='file']")
    if inp2.count() > 0:
        inp2.first.set_input_files(str(audio_path))
        log.info("Archivo subido via fallback input[type=file]")
        page.wait_for_timeout(2000)
        return

    raise RuntimeError("No se encontro campo de upload en Adobe Podcast.")


def _wait_for_processing(page, timeout_ms: int):
    """Espera el boton Descargar o el toggle Original/Mejorada."""
    ready_selectors = [
        "button:has-text('Descargar')",
        "button:has-text('Download')",
        "button:has-text('Mejorada')",
        "button:has-text('Enhanced')",
        "[data-testid*='download']",
        "button[aria-label*='escargar']",
        "audio",
    ]
    elapsed = 0
    poll = 4000
    while elapsed < timeout_ms:
        _dismiss_modals(page)
        for sel in ready_selectors:
            try:
                if page.locator(sel).first.is_visible(timeout=600):
                    log.info(f"Procesamiento listo: {sel}")
                    page.wait_for_timeout(1000)
                    return
            except Exception:
                pass
        elapsed += poll
        page.wait_for_timeout(poll)
        mins = elapsed // 60000
        secs = (elapsed % 60000) // 1000
        log.info(f"  Esperando... {mins}m {secs}s")
    from playwright.sync_api import TimeoutError as PWTimeout
    raise PWTimeout("Timeout de procesamiento")


def _download_enhanced(page, download_dir: Path) -> Optional[Path]:
    """
    Cierra modales y hace clic en el boton Descargar.
    Reintenta hasta 3 veces con pausa entre intentos.
    """
    download_selectors = [
        "button:has-text('Descargar')",
        "button:has-text('Download')",
        "button[aria-label*='escargar']",
        "button[aria-label*='ownload']",
        "[data-testid*='download']",
        "[title*='escargar']",
        "a[download]",
    ]

    for attempt in range(3):
        log.info(f"  Intento de descarga {attempt + 1}/3")
        _dismiss_modals(page)
        page.wait_for_timeout(1200)

        for sel in download_selectors:
            try:
                btn = page.locator(sel).first
                if btn.is_visible(timeout=2000):
                    log.info(f"  Clic en: {sel}")
                    with page.expect_download(timeout=60000) as dl_info:
                        btn.click()
                    dl = dl_info.value
                    dest = download_dir / (dl.suggested_filename or "enhanced_audio.wav")
                    dl.save_as(str(dest))
                    log.info(f"Descargado: {dest.name}")
                    return dest
            except Exception as e:
                log.debug(f"  '{sel}' fallo: {e}")

        page.wait_for_timeout(3000)

    raise RuntimeError("No se pudo descargar tras 3 intentos.")


def _screenshot(page, filename: str):
    try:
        path = BROWSER_PROFILE.parent / filename
        page.screenshot(path=str(path))
        log.info(f"Captura: {path}")
    except Exception:
        pass
