# Adobe Podcast Automator

File watcher that automates the full [Adobe Podcast Enhance](https://podcast.adobe.com/enhance) audio enhancement workflow for video files. Drop a `.mp4` or `.mov` into the watched folder and the pipeline runs end-to-end without manual interaction.

## What it does

1. **Detects** new `.mp4` / `.mov` files dropped into the watched folder (via `watchdog`).
2. **Extracts** the audio track as a 44.1 kHz mono WAV using `ffmpeg`.
3. **Uploads** the WAV to Adobe Podcast Enhance via a Playwright-automated Chrome instance.
4. **Waits** for processing and **downloads** the enhanced audio automatically.
5. **Reassembles** the original video with the enhanced audio (copy video stream, AAC 192k audio).
6. **Saves** the result to `enhanced/<filename>_enhanced.<ext>`.
7. **Notifies** via a Windows desktop notification when done.

The Chrome session is persisted in `.browser_profile/` so login is only required once.

## Features

- Zero-click operation after first-time login
- Handles Adobe Podcast UI modals and upsell dialogs automatically
- Multi-locale support (`/es/`, `/en/` and others)
- 2FA-compatible login flow with 10-minute window
- Automatic retry on upload failure (page reload + second attempt)
- 3-attempt download loop with selector fallbacks
- Structured logs to `enhance_log.txt` with timestamps
- Desktop notifications on success and failure

## Prerequisites

- Python 3.10+
- [ffmpeg](https://ffmpeg.org/) in PATH
- Google Chrome installed on the system
- An [Adobe account](https://www.adobe.com/) with access to Podcast Enhance (free tier works)

## Installation

```bash
git clone https://github.com/mateo-ortega/adobe-podcast-automator.git
cd adobe-podcast-automator
```

**Option A — Automated installer (Windows):**

```cmd
install_deps.bat
```

This installs `watchdog`, `playwright`, `plyer`, configures Playwright's Chrome driver, and attempts to install `ffmpeg` via `winget` if not already present.

**Option B — Manual:**

```bash
pip install -r requirements.txt
python -m playwright install chrome
```

Install `ffmpeg` separately from [ffmpeg.org](https://ffmpeg.org/download.html) and add it to PATH.

## First-time setup

The first time the watcher processes a file, Chrome will open and navigate to Adobe Podcast. You have 10 minutes to complete the login (including 2FA if enabled). After a successful login the session is saved to `.browser_profile/` and subsequent runs start immediately without any manual step.

To reset the session (e.g. after a password change):

```cmd
reset_browser_session.bat
```

## Usage

**Start the watcher:**

```cmd
start_watcher.bat
```

or directly:

```bash
python enhance_watcher.py
```

Drop any `.mp4` or `.mov` file into the folder. The pipeline starts automatically within seconds. Enhanced videos are saved to `enhanced/`.

**Test the Playwright automation in isolation:**

```python
from pathlib import Path
from adobe_enhance import enhance_audio

enhance_audio(
    audio_input=Path("test_audio.wav"),
    audio_output=Path("test_audio_enhanced.wav"),
)
```

## Project structure

```
adobe-podcast-automator/
├── enhance_watcher.py      Entry point: watchdog observer + video pipeline
├── adobe_enhance.py        Playwright automation for Adobe Podcast Enhance
├── install_deps.bat        One-click dependency installer (Windows)
├── start_watcher.bat       Launcher with Python auto-detection
├── reset_browser_session.bat  Clears the saved Chrome session
├── test_audio.wav          Sample WAV for testing the enhance_audio() function
├── requirements.txt
└── LICENSE
```

## How the automation works

`adobe_enhance.py` drives Chrome with `playwright.sync_api` using a **persistent context** (`launch_persistent_context`) so cookies survive between runs. The automation sequence:

1. Navigate to `https://podcast.adobe.com/enhance`
2. If not on the enhance page, poll every 2 s until the user completes login (up to 10 min)
3. Close any upsell/upgrade modals via a list of known selectors
4. Set the file on `#enhance-file-upload` input; fall back to `input[type="file"]` if needed
5. Poll for the download button or audio element to detect processing completion
6. Click the download button and intercept the browser download event
7. Move the downloaded file to the specified output path

## Notes

- Adobe Podcast Enhance has a daily processing limit on the free tier.
- The watcher ignores files already in `enhanced/` and `.temp_enhance/` to avoid re-processing.
- A file is considered fully written once its size stops changing for 1 second (prevents processing incomplete copies).
- Error screenshots are saved as `error_login.png`, `error_upload.png`, and `error_download.png` for debugging.

## License

[MIT](LICENSE)

## Author

**Mateo Ortega**
[teo.ritmos@gmail.com](mailto:teo.ritmos@gmail.com) · [github.com/mateo-ortega](https://github.com/mateo-ortega)
