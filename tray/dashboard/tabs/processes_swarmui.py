"""
tray/dashboard/tabs/processes_swarmui.py
Process manager section extracted from tabs/processes.py.
"""
import threading

import customtkinter as ctk

from tray.dashboard.theme import ACCENT, BG, BORDER, CARD, MUTED, RED, TEXT
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.ui import make_card
from tray.system_utils import get_swarmui_processes, is_swarmui_api_responding, kill_swarmui_processes, start_swarmui

_GREEN = "#22c55e"
_DIMMED = "#6b7280"
_AMBER = "#f59e0b"


def build_swarmui_section(outer, ui):
    _schedule_ui = ui["schedule_ui"]
    _schedule_delayed = ui["schedule_delayed"]
    _run_async_section = ui["run_async_section"]
    _set_textbox = ui["set_textbox"]
    _append_log = ui["append_log"]

    # ══════════════════════════════════════════════════════════════════════════
    # ── SWARMUI SECTION ───────────────────────────────────────────────────────
    # ══════════════════════════════════════════════════════════════════════════
    swarm_card = make_card(outer)
    swarm_card.pack(fill="x", pady=(12, 0))

    swarm_header = ctk.CTkFrame(swarm_card, fg_color="transparent")
    swarm_header.pack(fill="x", padx=15, pady=(12, 4))

    _sw_icon = get_fa_icon("image", size=16, color=ACCENT)
    ctk.CTkLabel(
        swarm_header,
        text="  SwarmUI" if _sw_icon else "SwarmUI",
        image=_sw_icon,
        compound="left",
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="transparent",
        text_color=TEXT,
    ).pack(side="left")

    swarm_badge = ctk.CTkLabel(
        swarm_header,
        text="● Checking...",
        font=ctk.CTkFont(size=11, weight="bold"),
        fg_color="transparent",
        text_color=_DIMMED,
    )
    swarm_badge.pack(side="left", padx=(12, 0))

    btn_swarm_stop = ctk.CTkButton(
        swarm_header,
        text="⏹  Stop & Free RAM",
        fg_color=RED, text_color="#fff", hover_color="#b91c1c",
        width=135, height=26,
        font=ctk.CTkFont(size=11),
    )
    btn_swarm_stop.pack(side="right", padx=(6, 0))

    btn_swarm_start = ctk.CTkButton(
        swarm_header,
        text="▶  Start",
        fg_color="#16a34a", text_color="#fff", hover_color="#15803d",
        width=70, height=26,
        font=ctk.CTkFont(size=11),
    )
    btn_swarm_start.pack(side="right")

    swarm_txt = ctk.CTkTextbox(
        swarm_card,
        height=72,
        fg_color=BG,
        text_color=TEXT,
        font=ctk.CTkFont("Consolas", size=12),
        wrap="none",
        state="disabled",
    )
    swarm_txt.pack(fill="x", padx=10, pady=(4, 4))
    _set_textbox(swarm_txt, "swarmui", "  Checking SwarmUI processes...\n")

    swarm_log = ctk.CTkTextbox(
        swarm_card,
        height=52,
        fg_color=BG,
        text_color="#a3e4a3",
        font=ctk.CTkFont("Consolas", size=11),
        wrap="word",
        state="disabled",
    )
    swarm_log.pack(fill="x", padx=10, pady=(0, 12))

    def _swarm_log(msg: str):
        _append_log(swarm_log, msg)

    def _fetch_swarmui():
        procs = get_swarmui_processes()
        api_ok = is_swarmui_api_responding(timeout=1.0)
        return procs, api_ok

    def _apply_swarmui(data, err):
        if err is not None:
            swarm_badge.configure(text=f"● Error: {err}", text_color=RED)
            return
        procs, api_ok = data
        if api_ok:
            badge_txt, badge_color = "● API Online", _GREEN
        elif procs:
            badge_txt, badge_color = "● Running (API not ready)", _AMBER
        else:
            badge_txt, badge_color = "● Offline", _DIMMED

        swarm_badge.configure(text=badge_txt, text_color=badge_color)
        btn_swarm_stop.configure(state="normal" if (procs or api_ok) else "disabled")
        btn_swarm_start.configure(state="disabled" if (procs or api_ok) else "normal")

        if not procs:
            content = "  No SwarmUI processes found.\n"
        else:
            lines = []
            for p in procs:
                mem_str = f"{p['ram_mb']} MB RAM" if p["ram_mb"] else "—"
                lines.append(
                    f"  {p['type']:<22} PID: {p['pid']:<8} "
                    f"CPU: {p['cpu_percent']:>5.1f}%   Mem: {mem_str:<10}  [{p['status']}]\n"
                )
            content = "".join(lines)
        _set_textbox(swarm_txt, "swarmui", content)

    def _refresh_swarmui():
        """Asynchronously refresh the SwarmUI section without blocking the UI thread."""
        _run_async_section("swarmui", _fetch_swarmui, _apply_swarmui)

    def _on_swarm_stop():
        btn_swarm_stop.configure(state="disabled", text="Stopping...")
        _swarm_log("Sending stop signal to SwarmUI (taskkill + process scan)...")

        def _bg():
            try:
                n = kill_swarmui_processes()
                _schedule_ui(lambda: _swarm_log(
                    f"Done — {n} process(es) terminated. RAM freed." if n else "No SwarmUI processes were running."
                ))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _swarm_log(f"Error: {e}"))
            _schedule_ui(lambda: btn_swarm_stop.configure(state="normal", text="⏹  Stop & Free RAM"))
            _refresh_swarmui()

        threading.Thread(target=_bg, daemon=True).start()

    def _on_swarm_start():
        btn_swarm_start.configure(state="disabled", text="Starting...")
        _swarm_log("Launching SwarmUI via Hecos image_gen launcher...")

        def _bg():
            try:
                ok, msg = start_swarmui()
                prefix = "✅" if ok else "❌"
                _schedule_ui(lambda m=f"{prefix} {msg}": _swarm_log(m))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _swarm_log(f"Error: {e}"))
            _schedule_ui(lambda: btn_swarm_start.configure(state="normal", text="▶  Start"))
            _schedule_delayed(3000, _refresh_swarmui)

        threading.Thread(target=_bg, daemon=True).start()

    btn_swarm_stop.configure(command=_on_swarm_stop)
    btn_swarm_start.configure(command=_on_swarm_start)

    return _refresh_swarmui
