"""
tray/menu_colors.py
Ultra-lightweight (~6 KB) native Win32 colored bitmap dots for pystray menus.
Keeps the genuine Windows native popup menu (zero custom windows, zero bloat,
works instantaneously on slow hardware) while adding crisp true-color status
indicators to key Core lifecycle rows. No-op on Linux/macOS.
"""
from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from typing import Dict, Optional

_INSTALLED = False
_BITMAP_CACHE: Dict[str, int] = {}

# Win32 constants
_MIIM_BITMAP = 0x00000080
_DIB_RGB_COLORS = 0
_BI_RGB = 0

# Key substring -> (shape, RGBA)
_ITEM_RULES = (
    ("CORE ONLINE",          "dot",      (22, 163, 74, 255)),   # Emerald green
    ("CORE OFFLINE",         "dot",      (220, 38, 38, 255)),   # Red
    ("Core Already Running", "check",    (22, 163, 74, 255)),   # Emerald check
    ("Start Core",           "play",     (22, 163, 74, 255)),   # Green play
    ("Restart Core",         "dot",      (217, 119, 6, 255)),   # Amber (when enabled)
    ("Stop Core",            "stop",     (220, 38, 38, 255)),   # Red square (when enabled)
)


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", _BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


class _MENUITEMINFO_BMP(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("fMask", wintypes.UINT),
        ("fType", wintypes.UINT),
        ("fState", wintypes.UINT),
        ("wID", wintypes.UINT),
        ("hSubMenu", wintypes.HMENU),
        ("hbmpChecked", wintypes.HBITMAP),
        ("hbmpUnchecked", wintypes.HBITMAP),
        ("dwItemData", ctypes.c_size_t),
        ("dwTypeData", wintypes.LPWSTR),
        ("cch", wintypes.UINT),
        ("hbmpItem", wintypes.HBITMAP),
    ]


def _make_argb_hbitmap(shape: str, color: tuple[int, int, int, int], size: int = 16) -> Optional[int]:
    """Create a cached top-down 32-bit premultiplied ARGB Win32 HBITMAP with antialiasing."""
    key = f"{shape}_{color}_{size}"
    if key in _BITMAP_CACHE:
        return _BITMAP_CACHE[key]

    try:
        from PIL import Image, ImageDraw
        scale = 4
        big = size * scale
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        if shape == "dot":
            pad = int(big * 0.19)
            d.ellipse([pad, pad, big - pad, big - pad], fill=color)
        elif shape == "check":
            pad = int(big * 0.12)
            d.ellipse([pad, pad, big - pad, big - pad], fill=color)
            w = max(2, int(big * 0.10))
            pts = [
                (int(big * 0.29), int(big * 0.52)),
                (int(big * 0.44), int(big * 0.67)),
                (int(big * 0.72), int(big * 0.35)),
            ]
            d.line(pts, fill=(255, 255, 255, 255), width=w, joint="curve")
        elif shape == "play":
            pts = [
                (int(big * 0.26), int(big * 0.18)),
                (int(big * 0.80), int(big * 0.50)),
                (int(big * 0.26), int(big * 0.82)),
            ]
            d.polygon(pts, fill=color)
        elif shape == "stop":
            pad = int(big * 0.22)
            d.rounded_rectangle([pad, pad, big - pad, big - pad], radius=int(big * 0.12), fill=color)

        small = img.resize((size, size), Image.Resampling.LANCZOS)
        # Convert RGBA -> premultiplied BGRA bytes for Win32 32-bit alpha HBITMAP
        px = bytearray()
        for r, g, b, a in small.getdata():
            px.extend((
                (b * a) // 255,
                (g * a) // 255,
                (r * a) // 255,
                a,
            ))

        bmi = _BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = size
        bmi.bmiHeader.biHeight = -size  # Top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = _BI_RGB

        gdi32 = ctypes.windll.gdi32
        gdi32.CreateDIBSection.restype = wintypes.HBITMAP
        gdi32.CreateDIBSection.argtypes = [
            wintypes.HDC,
            ctypes.POINTER(_BITMAPINFO),
            wintypes.UINT,
            ctypes.POINTER(ctypes.c_void_p),
            wintypes.HANDLE,
            wintypes.DWORD,
        ]
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(None, ctypes.byref(bmi), _DIB_RGB_COLORS, ctypes.byref(bits), None, 0)
        if not hbmp or not bits.value:
            return None
        ctypes.memmove(bits.value, bytes(px), len(px))
        _BITMAP_CACHE[key] = hbmp
        return hbmp
    except Exception:
        return None


def _pick_bitmap(text: str, enabled: bool) -> Optional[int]:
    if not text:
        return None
    for needle, shape, rgba in _ITEM_RULES:
        if needle not in text:
            continue
        # Keep CORE ONLINE / Core Already Running vivid green and CORE OFFLINE vivid red even though disabled!
        if not enabled and needle not in ("CORE ONLINE", "CORE OFFLINE", "Core Already Running"):
            return _make_argb_hbitmap("dot", (160, 174, 192, 255))
        return _make_argb_hbitmap(shape, rgba)
    return None


def is_win32_color_active() -> bool:
    return sys.platform == "win32"


def install_win32_menu_bitmaps() -> bool:
    """Patch pystray._win32.Icon._create_menu once to attach cached true-color bitmaps."""
    global _INSTALLED
    if sys.platform != "win32":
        return False
    if _INSTALLED:
        return True
    try:
        import pystray._win32 as pw

        orig_create_menu = pw.Icon._create_menu
        user32 = ctypes.windll.user32
        user32.SetMenuItemInfoW.argtypes = [
            wintypes.HMENU,
            wintypes.UINT,
            wintypes.BOOL,
            ctypes.POINTER(_MENUITEMINFO_BMP),
        ]
        user32.SetMenuItemInfoW.restype = wintypes.BOOL

        def _patched_create_menu(self, descriptors, callbacks):
            hmenu = orig_create_menu(self, descriptors, callbacks)
            if not hmenu or not descriptors:
                return hmenu
            try:
                for i, desc in enumerate(descriptors):
                    text = str(getattr(desc, "text", "") or "")
                    enabled = bool(getattr(desc, "enabled", True))
                    hbmp = _pick_bitmap(text, enabled)
                    if not hbmp:
                        continue
                    mii = _MENUITEMINFO_BMP()
                    mii.cbSize = ctypes.sizeof(_MENUITEMINFO_BMP)
                    mii.fMask = _MIIM_BITMAP
                    mii.hbmpItem = hbmp
                    user32.SetMenuItemInfoW(hmenu, i, True, ctypes.byref(mii))
            except Exception:
                pass
            return hmenu

        pw.Icon._create_menu = _patched_create_menu
        _INSTALLED = True
        return True
    except Exception:
        return False
