"""
tray/dashboard/icons.py
Crisp, HiDPI Font Awesome 6 Solid icons for CustomTkinter (zero Windows font
registry hacks, works identically on Windows/Linux/macOS, graceful fallback).
Glyph codepoints match Hecos Web UI (`static/vendor/fontawesome/css/all.min.css`).
"""
from __future__ import annotations

import os
from typing import Dict, Optional, Tuple

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageFont

from tray.config import _TRAY_ROOT

_FONT_PATH = os.path.join(_TRAY_ROOT, "assets", "fonts", "fa-solid-900.ttf")

# Canonical Font Awesome 6 Solid codepoints aligned with `docs_ai/ICON_MAP.md`
FA_GLYPHS: Dict[str, str] = {
    "bolt":               "\uf0e7",  # RESERVED: Global Presets
    "masks-theater":      "\uf630",  # RESERVED: Soul / Persona
    "brain":              "\uf5dc",  # AI Brain / Directives
    "microchip":          "\uf2db",  # Ollama / LLM Backend
    "volume-up":          "\uf028",  # Voice / TTS (Speaking)
    "microphone":         "\uf130",  # Mic / STT (Listening)
    "image":              "\uf03e",  # SwarmUI / Image Generation
    "circle-dot":         "\uf192",  # Status
    "gear":               "\uf013",  # Settings
    "desktop":            "\uf390",  # Web UI
    "globe":              "\uf0ac",  # Browser
    "mobile-screen":      "\uf3cd",  # Remote Access / Mobile
    "scroll":             "\uf70e",  # Live Logs
    "screwdriver-wrench": "\uf7d9",  # Processes
    "box-open":           "\uf49e",  # Install / Packages
    "book-open":          "\uf518",  # Guide & Help
    "circle-info":        "\uf05a",  # About
    "diagram-project":    "\uf542",  # Flows
    "paper-plane":        "\uf1d8",  # External Notifications
    "shield-halved":      "\uf3ed",  # Security / Guards
    "address-book":       "\uf2b9",  # Contacts
    "file-lines":         "\uf15c",  # Templates / Logs
    "server":             "\uf233",  # Server
    "robot":              "\uf544",  # Bot
    "play":               "\uf04b",  # Start Core
    "rotate-right":       "\uf2f9",  # Restart Core
    "stop":               "\uf04d",  # Stop Core
    "comments":           "\uf086",  # Comments / Chat
    "house":              "\uf015",  # Open Home
}

_FONT_CACHE: Dict[int, Optional[ImageFont.FreeTypeFont]] = {}
_IMG_CACHE: Dict[Tuple[str, int, str], Optional[ctk.CTkImage]] = {}


def _load_font(px: int) -> Optional[ImageFont.FreeTypeFont]:
    if px in _FONT_CACHE:
        return _FONT_CACHE[px]
    font: Optional[ImageFont.FreeTypeFont] = None
    try:
        if os.path.isfile(_FONT_PATH):
            font = ImageFont.truetype(_FONT_PATH, px)
    except Exception:
        font = None
    _FONT_CACHE[px] = font
    return font


def get_fa_icon(name: str, size: int = 16, color: str = "#e2e8f0") -> Optional[ctk.CTkImage]:
    """Return a cached supersampled `CTkImage` for a Font Awesome 6 Solid icon, or None on fallback."""
    key = (name, int(size), str(color))
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    glyph = FA_GLYPHS.get(name)
    if not glyph:
        _IMG_CACHE[key] = None
        return None
    scale = 2
    canvas_px = max(12, int(size) * scale)
    font = _load_font(int(canvas_px * 0.82))
    if font is None:
        _IMG_CACHE[key] = None
        return None
    try:
        img = Image.new("RGBA", (canvas_px, canvas_px), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        bbox = draw.textbbox((0, 0), glyph, font=font)
        gw = bbox[2] - bbox[0]
        gh = bbox[3] - bbox[1]
        tx = (canvas_px - gw) / 2.0 - bbox[0]
        ty = (canvas_px - gh) / 2.0 - bbox[1]
        draw.text((tx, ty), glyph, font=font, fill=color)
        ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(int(size), int(size)))
        _IMG_CACHE[key] = ctk_img
        return ctk_img
    except Exception:
        _IMG_CACHE[key] = None
        return None
