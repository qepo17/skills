"""Decode and fingerprint local UI captures before submission to EffectGuard."""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path

from delivery_tools import reference


IMAGES = {".png": "png_pipe", ".jpg": "jpeg_pipe", ".jpeg": "jpeg_pipe", ".webp": "webp_pipe"}
VIDEOS = {".mp4": "mov", ".mov": "mov", ".webm": "matroska"}


def decode(path: Path, started_ns: int, *, video: bool) -> dict[str, str]:
    path = path.resolve()
    formats = VIDEOS if video else IMAGES
    if not path.is_file() or path.suffix.lower() not in formats:
        raise ValueError(f"Expected a local {'video' if video else 'screenshot'} ({', '.join(formats)}): {path}")
    if not started_ns <= path.stat().st_mtime_ns <= time.time_ns():
        raise ValueError(f"Recapture {path.name} after begin-ui for this revision.")
    item = reference(path)
    # Force a local media demuxer so a mislabeled playlist cannot fetch other inputs.
    command = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-err_detect", "explode",
               "-protocol_whitelist", "file", "-f", formats[path.suffix.lower()], "-i", str(path),
               "-map", "0:V:0", "-vsync", "0", "-progress", "pipe:1", "-nostats", "-f", "null", "-"]
    try:
        result = subprocess.run(command, capture_output=True, timeout=60)
    except FileNotFoundError as error:
        raise ValueError("Install ffmpeg on PATH to validate UI evidence.") from error
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"Decoding {path.name} timed out. Capture a shorter recording.") from error
    frames = re.findall(rb"^frame=(\d+)$", result.stdout, re.MULTILINE)
    if (result.returncode or result.stderr or not frames or
            (int(frames[-1]) < 2 if video else int(frames[-1]) != 1)):
        raise ValueError(f"Cannot decode {path.name} as {'a multi-frame recording' if video else 'a still image'}.")
    if reference(path) != item:
        raise ValueError(f"{path.name} changed during decoding. Finish capture before sealing.")
    return item
