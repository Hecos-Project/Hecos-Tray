import customtkinter as ctk
import urllib.request
import json as _json
import threading
import time as _time
from tray.dashboard.theme import TEXT, MUTED, ACCENT, GREEN, AMBER, RED, SURFACE, BORDER
from tray.dashboard.ui import make_card, title, section_label
from tray.network_utils import is_hecos_online, get_scheme
from tray.browser_manager import _get_cdp_port, is_ai_ready_browser_running
from tray.config import HECOS_PORT, STATUS_POLL_INTERVAL


def _make_live_row(card, label: str, initial_val: str = "Checking…", initial_color=MUTED):
    row = ctk.CTkFrame(card, fg_color="transparent")
    row.pack(fill="x", padx=14, pady=5)
    ctk.CTkLabel(
        row, text=label, fg_color="transparent",
        font=ctk.CTkFont(size=11), text_color=MUTED, anchor="w",
    ).pack(side="left", expand=True, fill="x")
    val_lbl = ctk.CTkLabel(
        row, text=initial_val, fg_color="transparent",
        font=ctk.CTkFont(size=11, weight="bold"), text_color=initial_color, anchor="e",
    )
    val_lbl.pack(side="right")
    return val_lbl


def _fetch_status_snapshot():
    """Run all network/port probes off the UI thread."""
    online = is_hecos_online()
    scheme = get_scheme().upper()
    cdp_p = _get_cdp_port()
    cdp_ok = is_ai_ready_browser_running(cdp_p)

    if cdp_ok:
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{cdp_p}/json/version", timeout=1) as r:
                data = _json.loads(r.read().decode())
            engine_val = data.get("Browser", "") or "Unknown Engine"
            engine_col = TEXT
        except Exception:
            engine_val = "Active (Engine Unknown)"
            engine_col = AMBER
    else:
        engine_val = "Not Detected"
        engine_col = MUTED

    return {
        "online": online,
        "scheme": scheme,
        "port": str(HECOS_PORT),
        "cdp_p": cdp_p,
        "cdp_ok": cdp_ok,
        "engine_val": engine_val,
        "engine_col": engine_col,
        "checked_at": _time.strftime("%H:%M:%S"),
    }


def build_status(ctx):
    sc = ctk.CTkFrame(ctx.content_frame, fg_color="transparent", corner_radius=0)
    sc.pack(fill="both", expand=True, padx=20, pady=20)
    ctx.append_widget(sc)

    title(ctx, sc, "System Status")

    _stop_event = threading.Event()
    _inflight_lock = threading.Lock()
    _inflight = {"busy": False}
    sc.bind("<Destroy>", lambda _e: _stop_event.set(), add="+")

    def _tab_active_bg() -> bool:
        return (not _stop_event.is_set()) and (ctx.active_tab.get("key") == "status")

    def _tab_alive_ui() -> bool:
        if not _tab_active_bg():
            return False
        try:
            return bool(sc.winfo_exists())
        except Exception:
            return False

    section_label(ctx, sc, "CORE")
    c1 = make_card(sc)
    c1.pack(fill="x", pady=(0, 8))
    status_lbl = _make_live_row(c1, "Status")
    proto_lbl = _make_live_row(c1, "Protocol", get_scheme().upper(), TEXT)
    port_lbl = _make_live_row(c1, "Port", str(HECOS_PORT), TEXT)

    section_label(ctx, sc, "BROWSER (CDP)")
    c2 = make_card(sc)
    c2.pack(fill="x", pady=(0, 8))
    cdp_lbl = _make_live_row(c2, "Connection")
    browser_lbl = _make_live_row(c2, "Active Engine", "Detecting…", MUTED)

    ctrl_row = ctk.CTkFrame(sc, fg_color="transparent")
    ctrl_row.pack(fill="x", pady=(8, 0))

    meta_lbl = ctk.CTkLabel(
        ctrl_row,
        text=f"Auto-refresh every {STATUS_POLL_INTERVAL}s",
        fg_color="transparent",
        font=ctk.CTkFont(size=10),
        text_color=MUTED,
    )

    def _apply_snapshot(snap: dict):
        if not _tab_alive_ui():
            return
        online = snap["online"]
        cdp_ok = snap["cdp_ok"]
        status_lbl.configure(
            text="●  Online" if online else "●  Offline",
            text_color=GREEN if online else RED,
        )
        proto_lbl.configure(text=snap["scheme"], text_color=TEXT)
        port_lbl.configure(text=snap["port"], text_color=TEXT)
        cdp_lbl.configure(
            text=f"●  Port {snap['cdp_p']} Open" if cdp_ok else f"●  Port {snap['cdp_p']} Closed",
            text_color=GREEN if cdp_ok else RED,
        )
        browser_lbl.configure(text=snap["engine_val"], text_color=snap["engine_col"])
        meta_lbl.configure(text=f"Auto-refresh every {STATUS_POLL_INTERVAL}s · Last check {snap['checked_at']}")

    def _trigger_refresh():
        if not _tab_active_bg():
            return
        with _inflight_lock:
            if _inflight["busy"]:
                return
            _inflight["busy"] = True

        def _worker():
            snap = None
            try:
                if _tab_active_bg():
                    snap = _fetch_status_snapshot()
            finally:
                with _inflight_lock:
                    _inflight["busy"] = False
            if snap and _tab_active_bg():
                try:
                    ctx.app.after(0, _apply_snapshot, snap)
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    ctk.CTkButton(
        ctrl_row, text="↻ Refresh", fg_color=SURFACE, text_color=TEXT,
        hover_color=BORDER, corner_radius=8, command=_trigger_refresh,
    ).pack(side="left")
    meta_lbl.pack(side="left", padx=(10, 0))

    # Immediate non-blocking initial check + background polling loop
    _trigger_refresh()

    def _loop():
        while not _stop_event.wait(max(1.0, float(STATUS_POLL_INTERVAL))):
            if not _tab_active_bg():
                break
            _trigger_refresh()

    threading.Thread(target=_loop, daemon=True).start()
