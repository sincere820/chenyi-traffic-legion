"""Automatic face-aware host framing & viewport-safe crop calculator.

Prevents head clipping behind borders/titles and ensures horizontal + vertical centering.
Uses FFmpeg pipe + OpenCV in-memory cascade loading so Unicode Windows paths never fail.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


def _load_face_cascade():
    import cv2

    xml_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
    xml_str = xml_path.read_text(encoding="utf-8")
    fs = cv2.FileStorage(xml_str, cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
    cascade = cv2.CascadeClassifier()
    cascade.read(fs.getFirstTopLevelNode())
    if cascade.empty():
        raise RuntimeError("Failed to load Haar frontalface cascade from memory")
    return cascade


def detect_face_box(
    video_path: str | Path,
    ffmpeg: str = "ffmpeg",
    sample_times: tuple[float, ...] = (0.5, 2.0, 4.5),
) -> tuple[float, float, float, float] | None:
    """Return median normalized (cx, cy, w, h) in [0, 1] across sampled frames."""
    import cv2
    import numpy as np

    cascade = _load_face_cascade()
    boxes: list[tuple[float, float, float, float]] = []
    for t in sample_times:
        proc = subprocess.run(
            [
                ffmpeg,
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                str(t),
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-f",
                "image2pipe",
                "-vcodec",
                "png",
                "-",
            ],
            capture_output=True,
        )
        if proc.returncode != 0 or not proc.stdout:
            continue
        arr = np.frombuffer(proc.stdout, np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            continue
        ih, iw = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(60, 60))
        if len(faces) == 0:
            continue
        # Pick largest detected face
        fx, fy, fw, fh = max(faces, key=lambda r: int(r[2]) * int(r[3]))
        boxes.append(((fx + fw / 2) / iw, (fy + fh / 2) / ih, fw / iw, fh / ih))

    if not boxes:
        return None
    boxes_arr = np.array(boxes, dtype=float)
    med = np.median(boxes_arr, axis=0)
    return float(med[0]), float(med[1]), float(med[2]), float(med[3])


def style_safe_bounds(profile: dict[str, Any] | None) -> tuple[int, int, int, int, int, int]:
    """Return (vp_x0, vp_y0, vp_x1, vp_y1, title_bottom_y, caption_top_y)."""
    if not profile:
        return 0, 0, 1080, 1920, 320, 1180
    vp = profile.get("viewport") or [0, 0, 1080, 1920]
    x0, y0, x1, y1 = int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3])
    title_bottom = y0 + 20
    caption_top = y1 - 120
    for layer in profile.get("text_layers", []):
        role = layer.get("role")
        cy = float((layer.get("center") or [540, 960])[1])
        sz = float(layer.get("size_px") or 60)
        lines = max(1, len(str(layer.get("text") or "").split("\n")))
        half_h = sz * lines * 0.65
        if role == "title":
            title_bottom = max(title_bottom, int(cy + half_h))
        elif role == "caption":
            caption_top = min(caption_top, int(cy - half_h))
    return x0, y0, x1, y1, title_bottom, caption_top


def compute_viewport_crop_xy(
    face_box: tuple[float, float, float, float] | None,
    src_w: int,
    src_h: int,
    vp_w: int,
    vp_h: int,
) -> tuple[int, int]:
    """Compute (crop_x, crop_y) after scale=vp_w:vp_h:increase so head is never chopped."""
    scale = max(vp_w / src_w, vp_h / src_h)
    scaled_w = round(src_w * scale)
    scaled_h = round(src_h * scale)
    max_x = max(0, scaled_w - vp_w)
    max_y = max(0, scaled_h - vp_h)

    if face_box is None:
        # Head-safe default: centered horizontally, top-biased vertically (0.18 instead of 0.50)
        return max_x // 2, round(max_y * 0.18)

    cx, cy, _, fh = face_box
    head_top_px = (cy - 0.55 * fh) * scaled_h
    desired_head_top = max(28.0, vp_h * 0.07)
    crop_x = round(max(0.0, min(float(max_x), cx * scaled_w - vp_w / 2.0)))
    crop_y = round(max(0.0, min(float(max_y), head_top_px - desired_head_top)))
    return crop_x, crop_y


def compute_auto_host_framing(
    video_path: str | Path,
    profile: dict[str, Any] | None = None,
    ffmpeg: str = "ffmpeg",
) -> dict[str, float]:
    """Compute {'zoom', 'crop_x', 'crop_y'} for render_edit.py host_framing."""
    face = detect_face_box(video_path, ffmpeg=ffmpeg)
    if face is None:
        return {"zoom": 1.0, "crop_x": 0.5, "crop_y": 0.5}

    cx, cy, _, fh = face
    x0, y0, x1, y1, title_bottom, caption_top = style_safe_bounds(profile)
    vp_h = max(1, y1 - y0)
    head_top_norm = max(0.0, cy - 0.55 * fh)
    chin_norm = min(1.0, cy + 0.58 * fh)

    # Check if already well-centered & head-safe at zoom=1.0
    if vp_h >= 1800:
        head_top_px = head_top_norm * 1920
        chin_px = chin_norm * 1920
        if abs(cx - 0.5) <= 0.035 and head_top_px >= title_bottom + 20 and chin_px <= caption_top - 30:
            return {"zoom": 1.0, "crop_x": 0.5, "crop_y": 0.5}

    # Apply gentle zoom to give pan room while keeping natural proportions
    zoom = 1.12 if abs(cx - 0.5) > 0.035 else 1.08
    # Desired head top inside full 1080x1920 frame (below title bar)
    target_head_y = max(title_bottom + 36, y0 + round(vp_h * 0.08))
    if target_head_y + (chin_norm - head_top_norm) * 1920 * zoom > caption_top - 20:
        # Don't push chin into subtitles
        target_head_y = max(y0 + 30, int(caption_top - 20 - (chin_norm - head_top_norm) * 1920 * zoom))

    crop_x = 0.5 + (cx - 0.5) * zoom / max(0.001, zoom - 1.0)
    crop_y = (head_top_norm * 1920 * zoom - target_head_y) / max(1.0, 1920.0 * (zoom - 1.0))

    return {
        "zoom": round(zoom, 3),
        "crop_x": round(max(0.0, min(1.0, crop_x)), 3),
        "crop_y": round(max(0.0, min(1.0, crop_y)), 3),
    }
