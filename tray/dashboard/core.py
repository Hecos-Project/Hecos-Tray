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
from tray.network_utils import is_hecos_online
from tray.config import STATUS_POLL_INTERVAL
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
    """Build sidebar header with live status pill, nav buttons, and state-aware Core buttons."""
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

    core_state = {"online": None, "transition": ""}

    def _apply_core_ui(online: bool | None, transition: str = ""):
        core_state["online"] = online
        core_state["transition"] = transition
        if online is True:
            primary_btn.configure(
                text="  Restart Core",
                image=get_fa_icon("rotate-right", size=13, color="#ffffff"),
                fg_color="#d97706",
                hover_color="#b45309",
                text_color="#ffffff",
                state="normal",
            )
            if not stop_btn.winfo_manager():
                stop_btn.pack(fill="x", pady=(5, 0))
            stop_btn.configure(state="normal")
        else:
            primary_btn.configure(
                text="  Start Core",
                image=get_fa_icon("play", size=12, color="#ffffff"),
                fg_color="#16a34a",
                hover_color="#15803d",
                text_color="#ffffff",
                state="normal",
            )
            if stop_btn.winfo_manager():
                stop_btn.pack_forget()

        if transition == "starting":
            primary_btn.configure(text="  Starting…", state="disabled")
            if stop_btn.winfo_manager():
                stop_btn.configure(state="disabled")
        elif transition == "stopping":
            primary_btn.configure(state="disabled")
            if stop_btn.winfo_manager():
                stop_btn.configure(text="  Stopping…", state="disabled")
        else:
            stop_btn.configure(text="  Stop Core")

    def _open_chat():
        threading.Thread(target=lambda: intelligent_open_webui(None, None), daemon=True).start()

    def _primary_action():
        play_beep(400, 100)
        if core_state["online"] is True:
            from tray.orchestrator import restart_hecos
            _apply_core_ui(True, transition="starting")
            threading.Thread(target=restart_hecos, daemon=True).start()
        else:
            from tray.orchestrator import start_hecos
            _apply_core_ui(False, transition="starting")
            threading.Thread(target=start_hecos, daemon=True).start()

    def _stop_core():
        from tray.orchestrator import stop_hecos
        play_beep(400, 100)
        _apply_core_ui(True, transition="stopping")
        threading.Thread(target=stop_hecos, daemon=True).start()

    chat_icon = get_fa_icon("comments", size=13, color="#000000")
    ctk.CTkButton(
        bottom,
        text="  Open Chat" if chat_icon else "Open Chat",
        image=chat_icon,
        compound="left",
        fg_color=ACCENT, text_color="#000000",
        hover_color=ACCENT2, corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"),
        command=_open_chat,
    ).pack(fill="x", pady=(0, 5))

    primary_btn = ctk.CTkButton(
        bottom,
        text="  Start Core",
        image=get_fa_icon("play", size=12, color="#ffffff"),
        compound="left",
        fg_color="#16a34a", text_color="#ffffff",
        hover_color="#15803d", corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"),
        command=_primary_action,
    )
    primary_btn.pack(fill="x")

    stop_btn = ctk.CTkButton(
        bottom,
        text="  Stop Core",
        image=get_fa_icon("stop", size=12, color="#ffffff"),
        compound="left",
        fg_color=RED, text_color="#ffffff",
        hover_color="#b91c1c", corner_radius=8, font=ctk.CTkFont(size=11, weight="bold"),
        command=_stop_core,
    )

    return nav_btns, _apply_core_ui, core_state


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
    _built_nav, apply_core_ui, core_state = _build_sidebar_chrome(sidebar, _switch_tab)
    nav_btns.update(_built_nav)
    _navigator = KeyboardNavigator(app, sidebar, content_frame)

    _sidebar_stop = threading.Event()
    app.bind("<Destroy>", lambda _e: _sidebar_stop.set(), add="+")

    def _poll_sidebar_core():
        trans_ticks = 0
        while not _sidebar_stop.is_set():
            try:
                online = is_hecos_online(timeout=0.4)
                cur_t = core_state.get("transition", "")
                next_t = cur_t
                if cur_t == "starting":
                    trans_ticks += 1
                    if online or trans_ticks >= 12:
                        next_t = ""
                        trans_ticks = 0
                elif cur_t == "stopping":
                    trans_ticks += 1
                    if (not online) or trans_ticks >= 6:
                        next_t = ""
                        trans_ticks = 0
                else:
                    trans_ticks = 0

                if not _sidebar_stop.is_set():
                    app.after(0, lambda o=online, t=next_t: (not _sidebar_stop.is_set()) and apply_core_ui(o, t))
            except Exception:
                pass
            _sidebar_stop.wait(max(1.5, min(3.0, float(STATUS_POLL_INTERVAL))))

    threading.Thread(target=_poll_sidebar_core, daemon=True).start()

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
