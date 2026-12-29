"""Hecos Tray Control Center Dashboard entrypoint and navigation shell."""

import os
import subprocess
import sys
import threading
import traceback
import customtkinter as ctk

from tray.browser_manager import intelligent_open_webui
from tray.config import _ROOT
from tray.dashboard.context import DashboardContext
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.keyboard import KeyboardNavigator
from tray.dashboard.tabs.about import build_about
from tray.dashboard.tabs.browser import build_browser
from tray.dashboard.tabs.guide import build_guide
from tray.dashboard.tabs.logs import build_logs
from tray.dashboard.tabs.mobile import build_mobile
from tray.dashboard.tabs.processes import build_processes
from tray.dashboard.tabs.settings import build_settings
from tray.dashboard.tabs.status import build_status
from tray.dashboard.tabs.update import build_update
from tray.dashboard.tabs.webui import build_webui
from tray.dashboard.theme import ACCENT, ACCENT2, BG, BORDER, RED, SURFACE, TEXT, apply_theme
from tray.dashboard.window_lifecycle import (
    acquire_single_instance_lock,
    apply_app_icons,
    apply_win32_icon,
    apply_win32_taskbar_identity,
    destroy_splash,
    get_logo_and_ico_paths,
    read_tray_version,
    set_windows_app_id,
    show_splash,
)
from tray.system_utils import get_named_executable, play_beep

_proc = None

NAV_ITEMS = [
    ("status",    "Status",        "circle-dot"),
    ("settings",  "Settings",      "gear"),
    ("webui",     "Web UI",        "desktop"),
    ("browser",   "Browser",       "globe"),
    ("mobile",    "Remote Access", "mobile-screen"),
    ("logs",      "Live Logs",     "scroll"),
    ("processes", "Processes",     "screwdriver-wrench"),
    ("update",    "Install",       "box-open"),
    ("guide",     "Guide & Help",  "book-open"),
    ("about",     "About",         "circle-info"),
]


def show_control_center(icon=None, item=None):
    """Launch the dashboard in a separate subprocess (non-blocking)."""
    global _proc
    with threading.Lock():
        if "_proc" in globals() and _proc and _proc.poll() is None:
            return
        env = os.environ.copy()
        dashboard_exe_nuitka = os.path.join(_ROOT, "bin", "hecos_dashboard.exe")

        if os.path.exists(dashboard_exe_nuitka) and getattr(sys, "compiled", False):
            cmd = [dashboard_exe_nuitka]
        else:
            exe = get_named_executable("hecos_dashboard", sys.executable)
            cmd = [exe, "-m", "tray.control_center"]

        tray_repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        _proc = subprocess.Popen(
            cmd,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            env=env,
            cwd=tray_repo_root,
        )


def _create_tab_builders(ctx: DashboardContext) -> dict:
    """Return mapping from navigation tab keys to their builder callbacks."""
    return {
        "status":    lambda: build_status(ctx),
        "settings":  lambda: build_settings(ctx),
        "webui":     lambda: build_webui(ctx),
        "browser":   lambda: build_browser(ctx),
        "mobile":    lambda: build_mobile(ctx),
        "logs":      lambda: build_logs(ctx),
        "processes": lambda: build_processes(ctx),
        "update":    lambda: build_update(ctx),
        "guide":     lambda: build_guide(ctx),
        "about":     lambda: build_about(ctx),
    }


def _render_tab_error(content_frame, content_widgets, key: str, tab_err: Exception):
    """Persist tab traceback to log and show an inline error panel."""
    err_msg = traceback.format_exc()
    try:
        log_path = os.path.join(_ROOT, "hecos", "logs", "dashboard_tab_error.log")
        os.makedirs(os.path.dirname(log_path), exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"\n[TAB ERROR: {key}]\n{err_msg}\n")
    except Exception:
        pass

    err_frame = ctk.CTkFrame(content_frame, fg_color="transparent")
    err_frame.pack(fill="both", expand=True, padx=30, pady=30)
    content_widgets.append(err_frame)
    ctk.CTkLabel(
        err_frame,
        text=f"⚠ Error loading tab '{key}':",
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color="#ef4444",
    ).pack(anchor="w", pady=(0, 8))
    ctk.CTkLabel(
        err_frame,
        text=str(tab_err),
        font=ctk.CTkFont(size=11),
        text_color="#aaaaaa",
        wraplength=600,
        justify="left",
    ).pack(anchor="w")


def _build_sidebar_chrome(sidebar, switch_tab_fn):
    """Build sidebar header, nav buttons, and bottom action buttons; return nav buttons dict."""
    hdr = ctk.CTkFrame(sidebar, fg_color="transparent")
    hdr.pack(fill="x", padx=12, pady=(20, 8))
    ctk.CTkLabel(
        hdr, text="HECOS", font=ctk.CTkFont(size=22, weight="bold"), text_color=ACCENT
    ).pack(anchor="w")

    nav_btns = {}
    nav_area = ctk.CTkFrame(sidebar, fg_color="transparent", corner_radius=0)
    nav_area.pack(fill="both", expand=True, padx=4)
    for key, label, icon_name in NAV_ITEMS:
        icon_img = get_fa_icon(icon_name, size=15, color=TEXT)
        btn = ctk.CTkButton(
            nav_area,
            text=f"  {label}" if icon_img else label,
            image=icon_img,
            compound="left",
            anchor="w",
            fg_color="transparent",
            text_color=TEXT,
            hover_color=BORDER,
            corner_radius=8,
            font=ctk.CTkFont(size=12),
            command=lambda k=key: switch_tab_fn(k),
        )
        btn.pack(fill="x", pady=2, ipady=4)
        nav_btns[key] = (btn, icon_name)

    bottom = ctk.CTkFrame(sidebar, fg_color="transparent")
    bottom.pack(fill="x", padx=8, pady=(0, 12))

    def _open_chat():
        threading.Thread(target=lambda: intelligent_open_webui(None, None), daemon=True).start()

    def _restart_core():
        from tray.orchestrator import restart_hecos
        play_beep(400, 100)
        threading.Thread(target=restart_hecos, daemon=True).start()

    ctk.CTkButton(
        bottom, text="Open Chat", fg_color=ACCENT, text_color="#000000",
        hover_color=ACCENT2, corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"),
        command=_open_chat,
    ).pack(fill="x", pady=(0, 5))
    ctk.CTkButton(
        bottom, text="Restart Core", fg_color=RED, text_color="#ffffff",
        hover_color="#b91c1c", corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"),
        command=_restart_core,
    ).pack(fill="x")

    return nav_btns


def run_dashboard():
    """Main entry point for the Dashboard subprocess."""
    __lock_socket = acquire_single_instance_lock()  # Keep reference alive for process lifetime
    set_windows_app_id()
    tray_ver = read_tray_version()
    logo_path, ico_path = get_logo_and_ico_paths()

    app = ctk.CTk()
    app.withdraw()
    app.title(f"Hecos Tray Dashboard v{tray_ver}")
    app.geometry("780x540")
    app.minsize(680, 480)
    app.configure(fg_color=BG)
    app.resizable(True, True)

    apply_app_icons(app, logo_path, ico_path)
    apply_win32_taskbar_identity(app, ico_path, display_name="Hecos Tray Dashboard")
    splash_ref = show_splash(app, logo_path)
    apply_theme()

    sidebar = ctk.CTkFrame(app, width=190, fg_color=SURFACE, corner_radius=0)
    sidebar.pack(side="left", fill="y", padx=(0, 1))
    sidebar.pack_propagate(False)
    ctk.CTkFrame(app, width=1, fg_color=BORDER, corner_radius=0).pack(side="left", fill="y")

    content_frame = ctk.CTkFrame(app, fg_color=BG, corner_radius=0)
    content_frame.pack(side="left", fill="both", expand=True)

    active_tab = {"key": None}
    nav_btns = {}
    content_widgets = []

    def _clear_content():
        for w in content_widgets:
            try:
                w.destroy()
            except Exception:
                pass
        content_widgets.clear()

    def _highlight(active_key):
        for k, entry in nav_btns.items():
            btn, icon_name = entry
            if k == active_key:
                btn.configure(fg_color=ACCENT2, text_color="#ffffff", image=get_fa_icon(icon_name, size=15, color="#ffffff"))
            else:
                btn.configure(fg_color="transparent", text_color=TEXT, image=get_fa_icon(icon_name, size=15, color=TEXT))

    tab_builders = {}

    def _rebuild_tab(key):
        active_tab["key"] = key
        _highlight(key)
        _clear_content()
        try:
            tab_builders[key]()
        except Exception as tab_err:
            _render_tab_error(content_frame, content_widgets, key, tab_err)

    def _switch_tab(key):
        if active_tab["key"] != key:
            _rebuild_tab(key)

    ctx = DashboardContext(
        app=app,
        content_frame=content_frame,
        content_widgets=content_widgets,
        active_tab=active_tab,
        rebuild_tab_fn=_rebuild_tab,
        switch_tab_fn=_switch_tab,
    )
    tab_builders.update(_create_tab_builders(ctx))
    nav_btns.update(_build_sidebar_chrome(sidebar, _switch_tab))
    _navigator = KeyboardNavigator(app, sidebar, content_frame)

    _switch_tab("status")

    def _reveal_main_window():
        destroy_splash(splash_ref)
        apply_win32_taskbar_identity(app, ico_path, display_name="Hecos Tray Dashboard")
        app.deiconify()
        apply_win32_icon(app, ico_path)

    app.after(300, _reveal_main_window)
    app.after(600, lambda: (apply_win32_icon(app, ico_path), apply_win32_taskbar_identity(app, ico_path, display_name="Hecos Tray Dashboard")))

    try:
        app.mainloop()
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"[ControlCenter] UI crashed: {e}")
        destroy_splash(splash_ref)
