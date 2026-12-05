# capture-ocr MCP

**English** | [Русский](docs/README.ru.md)

A local MCP server (stdio) for Windows that captures frames from a capture card
(any UVC device, such as `USB3.0 Video`) and recognizes text on the screen of
the connected computer.

- Primary OCR: **RapidOCR** (PP-OCRv5, `eslav` model: Russian + English),
  accelerated on the GPU via DirectML. A full 1920x1080 screen takes ~0.5 s.
- Fallback: built-in Windows OCR (`engine="windows"`), which is less accurate
  on small text.

## Tools

- `read_screen(region="", scale=1.0, with_boxes=False, engine="", min_score=0.5)` —
  reads text from the screen. Lines are ordered top to bottom; fragments at the
  same height (different columns/windows) are separated by three spaces.
  - `region` = `"x,y,w,h"` in pixels of the 1920x1080 frame;
  - `scale` — enlargement (use 1.0 for the full screen; 2–3 for a small region);
  - `with_boxes` — adds `[x,y,w,h]` coordinates to each fragment.
- `screenshot(region="", max_width=1600)` — returns a screenshot (JPEG).

## Installation

Windows 10/11 and Python 3.11+ are required.

```powershell
git clone <repository-url> capture-ocr-mcp
cd capture-ocr-mcp
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

RapidOCR models (~20 MB) are downloaded automatically on the first run.
Without a DirectML-compatible GPU, set `OCR_GPU=0` (CPU, ~3 s per frame).

## Setup

Claude Code (for all projects; use the paths to your copy of the repository):

```powershell
claude mcp add capture-ocr -s user -- <path>\capture-ocr-mcp\.venv\Scripts\python.exe <path>\capture-ocr-mcp\server.py
```

Then open a new `claude` session and check `/mcp`.

Other clients (Claude Desktop, Cursor, etc.) — add this to their MCP config:

```json
{
  "mcpServers": {
    "capture-ocr": {
      "command": "<path>\\capture-ocr-mcp\\.venv\\Scripts\\python.exe",
      "args": ["<path>\\capture-ocr-mcp\\server.py"],
      "env": { "CAPTURE_DEVICE": "0" }
    }
  }
}
```

## Settings (environment variables)

| Variable | Default | Description |
|---|---|---|
| `CAPTURE_DEVICE` | `0` | DirectShow device index |
| `CAPTURE_WIDTH` / `CAPTURE_HEIGHT` | `1920` / `1080` | Capture resolution |
| `OCR_ENGINE` | `rapid` | `rapid` or `windows` |
| `OCR_GPU` | `1` | Run RapidOCR on the GPU via DirectML |
| `OCR_LANG` | `ru` | Language for Windows OCR |
| `KEEP_OPEN` | `0` | `1` — keep the capture card open between calls (faster, but blocks OBS) |

## Tested hardware

Generic USB 3.0 HDMI capture card with an HDMI pass-through to a monitor:

| | |
|---|---|
| Windows device name | `USB3.0 Video` / `USB3.0 Audio` |
| USB VID:PID | `345F:2131` (REV 3100) |
| Chip | MacroSilicon (VID `345F`); probably **MS2131** based on the PID |
| Driver | Standard Microsoft UVC driver |
| Capture modes | Up to 3840x2160, YUY2/MJPG; the server uses 1920x1080 |

Note: if the card is opened at the default resolution (OpenCV uses 640x480)
and the resolution is changed afterwards, its scaler malfunctions — the live
image appears scaled down in the upper-left corner of the frame, while the rest
contains an old buffer or noise. Therefore, the server sets the resolution when
opening the device (as OBS does), which always produces a clean frame.

Set the source computer to **1920x1080 @ 60 Hz** for best results:
the card transmits frames without scaling, and larger text improves OCR accuracy.

## Limitations

- Only one application can use the capture card at a time — close OBS
  (or point `CAPTURE_DEVICE` to an OBS virtual camera).
- Text with letters approximately 3–4 px high in the frame (for example, in
  scaled-down window previews) cannot be recovered: the pixels contain no
  information to restore.
