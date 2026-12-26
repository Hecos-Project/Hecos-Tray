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


def set_windows_app_id(app_id: str = "Hecos.Tray.Dashboard.App"):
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


def apply_win32_taskbar_identity(
    win,
    ico_path: str,
    display_name: str = "Hecos Tray Dashboard",
    app_id: str = "Hecos.Tray.Dashboard.App",
) -> bool:
    """
    Set Windows Taskbar jump-list properties (IPropertyStore) on the top-level HWND
    so right-clicking the taskbar button displays "Hecos Tray Dashboard" and the Hecos
    icon instead of "Python" with the default Python icon (and Pin to taskbar
    pins Hecos cleanly).
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

            @classmethod
            def from_string(cls, s: str):
                import uuid
                u = uuid.UUID(s)
                g = cls()
                g.Data1 = u.time_low
                g.Data2 = u.time_mid
                g.Data3 = u.time_hi_version
                g.Data4 = (ctypes.c_ubyte * 8)(*u.bytes[8:])
                return g

        class PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]

        class PROPVARIANT(ctypes.Structure):
            _fields_ = [
                ("vt", wintypes.WORD),
                ("wReserved1", wintypes.WORD),
                ("wReserved2", wintypes.WORD),
                ("wReserved3", wintypes.WORD),
                ("pwszVal", wintypes.LPWSTR),
                ("pad", ctypes.c_void_p),
            ]

        VT_LPWSTR = 31
        IID_IPropertyStore = GUID.from_string("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")
        FMTID_AUM = GUID.from_string("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3")
        PKEY_AUM_RELAUNCH_CMD = PROPERTYKEY(FMTID_AUM, 2)
        PKEY_AUM_RELAUNCH_ICON = PROPERTYKEY(FMTID_AUM, 3)
        PKEY_AUM_RELAUNCH_NAME = PROPERTYKEY(FMTID_AUM, 4)
        PKEY_AUM_ID = PROPERTYKEY(FMTID_AUM, 5)

        win.update_idletasks()
        hwnd = 0
        try:
            hwnd = int(win.wm_frame(), 16)
        except Exception:
            pass
        if not hwnd:
            user32 = ctypes.windll.user32
            child = int(win.winfo_id())
            hwnd = user32.GetParent(child) or child
        if not hwnd:
            return False

        shell32 = ctypes.windll.shell32
        shell32.SHGetPropertyStoreForWindow.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(GUID),
            ctypes.POINTER(ctypes.c_void_p),
        ]
        shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long

        store_ptr = ctypes.c_void_p()
        hr = shell32.SHGetPropertyStoreForWindow(
            wintypes.HWND(hwnd),
            ctypes.byref(IID_IPropertyStore),
            ctypes.byref(store_ptr),
        )
        if hr != 0 or not store_ptr.value:
            return False

        # COM vtable layout for IPropertyStore:
        # 0: QueryInterface, 1: AddRef, 2: Release,
        # 3: GetCount, 4: GetAt, 5: GetValue, 6: SetValue, 7: Commit
        vtable = ctypes.cast(store_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        SetValueProto = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT)
        )
        CommitProto = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)
        ReleaseProto = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)

        set_value = SetValueProto(vtable[6])
        commit = CommitProto(vtable[7])
        release = ReleaseProto(vtable[2])

        tray_root = os.path.abspath(os.path.join(_TRAY_DIR, ".."))
        relaunch_cmd = (
            f'"{sys.executable}" -c "import sys; sys.path.insert(0, r\'{tray_root}\'); '
            f'import runpy; runpy.run_module(\'tray.control_center\', run_name=\'__main__\')"'
        )
        icon_resource = f"{os.path.abspath(ico_path)},0" if ico_path and os.path.exists(ico_path) else ""

        def _set_str(pkey, value: str):
            pv = PROPVARIANT()
            pv.vt = VT_LPWSTR
            pv.pwszVal = value
            return set_value(store_ptr, ctypes.byref(pkey), ctypes.byref(pv))

        hrs = [
            _set_str(PKEY_AUM_ID, app_id),
            _set_str(PKEY_AUM_RELAUNCH_CMD, relaunch_cmd),
            _set_str(PKEY_AUM_RELAUNCH_NAME, display_name),
        ]
        if icon_resource:
            hrs.append(_set_str(PKEY_AUM_RELAUNCH_ICON, icon_resource))
        hrs.append(commit(store_ptr))
        release(store_ptr)
        return all(h == 0 for h in hrs)
    except Exception as e:
        print(f"[Taskbar] apply_win32_taskbar_identity error: {e}")
        return False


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
            text="Loading Hecos Tray Dashboard...",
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
