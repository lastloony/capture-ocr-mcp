# Local setup on Windows

You need Windows 10/11, Python 3.11 or newer, a UVC capture card with a video signal, and an MCP client that can launch a local stdio server on the capture host. This package does not provide a hosted endpoint, a server executable, or runtime dependencies.

## Install from upstream

Review the [upstream repository](https://github.com/lastloony/capture-ocr-mcp) and install in PowerShell:

```powershell
git clone https://github.com/lastloony/capture-ocr-mcp.git
Set-Location capture-ocr-mcp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

RapidOCR may download its models on first startup. The repository README documents the capture hardware and OCR configuration. Windows on ARM is not validated by this package.

## Connect the MCP client

Use the [local stdio JSON template](../assets/mcp-config.example.json) if your client uses an `mcpServers` object. Replace both example paths with absolute paths on the Windows capture host, merge the entry into your existing config, and restart or reload that client. For another schema, map the same command, arguments, and environment variables to its equivalent local stdio configuration. Do not configure this as an HTTP URL.

Confirm that `read_screen` and `screenshot` appear in the client's tool list, then try `read_screen` on a small, non-sensitive area of a display you control. No capture is needed just to confirm the tool list.

- No device or signal: check the capture source and the `CAPTURE_DEVICE` index (default `0`); close OBS or another app holding the same card.
- GPU OCR fails: try `OCR_GPU=0` for CPU inference, provided the upstream dependencies installed correctly.
- Rotated, clipped, or very small text: check the source resolution and capture signal before changing OCR settings. For the recognized device and validated resolution, see the upstream README.
