"""Window lifecycle helpers for Hecos Tray Dashboard (lock, icons, Win32 taskbar, splash)."""

import os
import socket as _sock
import sys
import tkinter as tk

from tray.config import _TRAY_DIR


def acquire_single_instance_lock(port: int = 54321):
    """Bind a local TCP socket to enforce a single Dashboard instance."""
    try:
        lock_socket = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
        lock_socket.bind(("127.0.0.1", port))
        return lock_socket
    except _sock.error:
        print("[Tray Dashboard] Already running.")
        sys.exit(0)


def set_windows_app_id(app_id: str = "hecos.tray.dashboard"):
    """Set Windows AppUserModelID before any Tk/CTk instance is created."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def read_tray_version(default: str = "1.0.1") -> str:
    """Read Tray version string from tray/version."""
    try:
        ver_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "version")
        with open(ver_file, encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return default


def get_logo_and_ico_paths():
    """Return absolute (logo_png_path, ico_path) for the Tray Dashboard."""
    assets_dir = os.path.abspath(os.path.join(_TRAY_DIR, "..", "assets"))
    logo_path = os.path.join(assets_dir, "Hecos_Logo_SQR_NBG_LogoOnly.png")
    ico_path = os.path.join(assets_dir, "Hecos_Logo_SQR_NBG_LogoOnly.ico")
    return logo_path, ico_path


def apply_app_icons(app, logo_path: str, ico_path: str):
    """Apply both iconphoto (PNG) and iconbitmap (ICO) for custom taskbar icon in Tk 9.0+."""
    if os.path.exists(logo_path):
        try:
            icon_photo_ref = tk.PhotoImage(file=logo_path)
            app.iconphoto(True, icon_photo_ref)
            app._icon_photo_ref = icon_photo_ref  # Prevent GC
        except Exception as e:
            print(f"[Icon] iconphoto error: {e}")

    if os.path.exists(ico_path):
        try:
            app.iconbitmap(ico_path)
        except Exception:
            pass


def apply_win32_icon(win, ico_path: str):
    """Directly set Win32 WM_SETICON for Windows Taskbar reliability."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        if os.path.exists(ico_path):
            hwnd = int(win.wm_frame(), 16)
            hicon_big = user32.LoadImageW(None, ico_path, IMAGE_ICON, 32, 32, LR_LOADFROMFILE)
            hicon_small = user32.LoadImageW(None, ico_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
            if hicon_big:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
            if hicon_small:
                user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
    except Exception:
        pass


def show_splash(app, logo_path: str):
    """Create and display the centered splash Toplevel; return [splash_or_None]."""
    splash_ref = [None]
    try:
        splash = tk.Toplevel(app)
        splash.overrideredirect(True)
        splash.configure(bg="#111318")
        sw, sh = splash.winfo_screenwidth(), splash.winfo_screenheight()
        splash.geometry(f"280x280+{(sw - 280) // 2}+{(sh - 280) // 2}")
        try:
            img = tk.PhotoImage(file=logo_path)
            img = img.subsample(max(1, img.width() // 150))
            lbl = tk.Label(splash, image=img, bg="#111318")
            lbl.image = img
            lbl.pack(expand=True, pady=(30, 0))
        except Exception:
            pass
        tk.Label(
            splash,
            text="Loading Hecos Dashboard...",
            fg="#00b4d8",
            bg="#111318",
            font=("Helvetica", 11, "bold"),
        ).pack(pady=20)
        splash_ref[0] = splash
        app.update()
    except Exception:
        pass
    return splash_ref


def destroy_splash(splash_ref):
    """Safely destroy the splash window if still alive."""
    try:
        splash = splash_ref[0]
        if splash:
            splash.destroy()
            splash_ref[0] = None
    except Exception:
        pass
