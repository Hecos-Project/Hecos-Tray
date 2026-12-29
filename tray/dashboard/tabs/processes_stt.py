"""
tray/dashboard/tabs/processes_stt.py
Process manager section for local Whisper STT / Cloud Speech-to-Text.
"""
import threading

import customtkinter as ctk

from tray.dashboard.theme import ACCENT, BG, BORDER, CARD, MUTED, RED, TEXT
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.ui import make_card
from tray.system_utils import control_stt_engine, get_stt_engine_status

_GREEN = "#22c55e"
_DIMMED = "#6b7280"
_AMBER = "#f59e0b"


def build_stt_section(outer, ui):
    _schedule_ui = ui["schedule_ui"]
    _schedule_delayed = ui["schedule_delayed"]
    _run_async_section = ui["run_async_section"]
    _append_log = ui["append_log"]

    stt_card = make_card(outer)
    stt_card.pack(fill="x", pady=(12, 0))

    stt_header = ctk.CTkFrame(stt_card, fg_color="transparent")
    stt_header.pack(fill="x", padx=15, pady=(12, 6))

    _stt_icon = get_fa_icon("microphone", size=16, color=ACCENT)
    ctk.CTkLabel(
        stt_header,
        text="  STT Engine (Listening)" if _stt_icon else "STT Engine (Listening)",
        image=_stt_icon,
        compound="left",
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="transparent",
        text_color=TEXT,
    ).pack(side="left")

    stt_badge = ctk.CTkLabel(
        stt_header,
        text="● Checking...",
        font=ctk.CTkFont(size=11, weight="bold"),
        fg_color="transparent",
        text_color=_DIMMED,
    )
    stt_badge.pack(side="left", padx=(12, 0))

    stt_rows_box = ctk.CTkFrame(stt_card, fg_color=BG, corner_radius=8)
    stt_rows_box.pack(fill="x", padx=10, pady=(2, 6))

    row = ctk.CTkFrame(stt_rows_box, fg_color="transparent")
    row.pack(fill="x", padx=10, pady=8)

    dot_lbl = ctk.CTkLabel(
        row, text="●", width=14,
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color=_DIMMED, fg_color="transparent",
    )
    dot_lbl.pack(side="left")

    name_lbl = ctk.CTkLabel(
        row, text="Whisper Local", width=120, anchor="w",
        font=ctk.CTkFont(size=12, weight="bold"),
        text_color=TEXT, fg_color="transparent",
    )
    name_lbl.pack(side="left", padx=(4, 4))

    role_lbl = ctk.CTkLabel(
        row, text="", width=72, anchor="w",
        font=ctk.CTkFont("Consolas", size=10, weight="bold"),
        text_color=MUTED, fg_color="transparent",
    )
    role_lbl.pack(side="left", padx=(0, 6))

    info_lbl = ctk.CTkLabel(
        row, text="Checking...", anchor="w",
        font=ctk.CTkFont("Consolas", size=11),
        text_color=MUTED, fg_color="transparent",
    )
    info_lbl.pack(side="left", fill="x", expand=True)

    stop_btn = ctk.CTkButton(
        row, text="⏹ Unload",
        fg_color=RED, text_color="#fff", hover_color="#b91c1c",
        width=68, height=24, font=ctk.CTkFont(size=10),
    )
    stop_btn.pack(side="right", padx=(4, 0))

    restart_btn = ctk.CTkButton(
        row, text="↻",
        fg_color="#374151", text_color="#fff", hover_color="#4b5563",
        width=30, height=24, font=ctk.CTkFont(size=11),
    )
    restart_btn.pack(side="right", padx=(4, 0))

    start_btn = ctk.CTkButton(
        row, text="▶ Load",
        fg_color="#16a34a", text_color="#fff", hover_color="#15803d",
        width=64, height=24, font=ctk.CTkFont(size=10),
    )
    start_btn.pack(side="right")

    stt_log = ctk.CTkTextbox(
        stt_card,
        height=44,
        fg_color=BG,
        text_color="#a3e4a3",
        font=ctk.CTkFont("Consolas", size=11),
        wrap="word",
        state="disabled",
    )
    stt_log.pack(fill="x", padx=10, pady=(0, 12))

    def _stt_log(msg: str):
        _append_log(stt_log, msg)

    def _apply_stt_snapshot(snap: dict, err=None):
        if err is not None or not isinstance(snap, dict):
            stt_badge.configure(text=f"● Error: {err or 'unavailable'}", text_color=RED)
            return

        core_online = bool(snap.get("core_online"))
        active_engine = snap.get("active_engine", "whisper_local")
        state = snap.get("status", "offline")
        model_size = snap.get("model_size", "small")
        backend = snap.get("backend", "auto")
        device = snap.get("device", "CPU")
        autostart = bool(snap.get("autostart", True))

        if active_engine == "google":
            name_lbl.configure(text="Google Cloud STT")
            role_lbl.configure(text="[CLOUD]", text_color=ACCENT)
        else:
            name_lbl.configure(text=f"Whisper ({model_size})")
            role_lbl.configure(text="[BOOT:ON]" if autostart else "[MANUAL]", text_color=ACCENT if autostart else _DIMMED)

        if not core_online:
            stt_badge.configure(text="● Core Offline", text_color=_DIMMED)
            dot_lbl.configure(text_color=_DIMMED)
            info_lbl.configure(text=f"{active_engine} · {model_size} · Core Offline", text_color=_DIMMED)
            start_btn.configure(state="disabled")
            restart_btn.configure(state="disabled")
            stop_btn.configure(state="disabled")
            return

        if state == "online":
            stt_badge.configure(text="● Loaded in Memory", text_color=_GREEN)
            dot_lbl.configure(text_color=_GREEN)
            parts = ["In-Proc", model_size, backend, device]
            if snap.get("compute_type"):
                parts.append(str(snap["compute_type"]))
            info_lbl.configure(text=" · ".join(parts), text_color=TEXT)
            start_btn.configure(state="disabled")
            restart_btn.configure(state="normal")
            stop_btn.configure(state="normal")
        elif state == "downloading":
            pct = float(snap.get("progress_pct") or 0.0)
            stt_badge.configure(text=f"● Downloading ({pct:.0f}%)", text_color=_AMBER)
            dot_lbl.configure(text_color=_AMBER)
            info_lbl.configure(text=f"Downloading / loading '{model_size}' ({pct:.0f}%)...", text_color=_AMBER)
            start_btn.configure(state="disabled")
            restart_btn.configure(state="disabled")
            stop_btn.configure(state="disabled")
        elif state == "cloud":
            stt_badge.configure(text="● Cloud Endpoint", text_color=_GREEN)
            dot_lbl.configure(text_color=_GREEN)
            info_lbl.configure(text="Cloud API (Google Web Speech)", text_color=TEXT)
            start_btn.configure(state="disabled")
            restart_btn.configure(state="disabled")
            stop_btn.configure(state="disabled")
        else:
            cache_lbl = "Cached · Unloaded (RAM Free)" if snap.get("model_cached") else "Not Downloaded · RAM Free"
            stt_badge.configure(text="● Idle (RAM Free)", text_color=_DIMMED)
            dot_lbl.configure(text_color=_DIMMED)
            info_lbl.configure(text=f"{model_size} · {backend} · {cache_lbl}", text_color=_DIMMED)
            start_btn.configure(state="normal")
            restart_btn.configure(state="disabled")
            stop_btn.configure(state="disabled")

    def _refresh_stt():
        _run_async_section("stt", get_stt_engine_status, _apply_stt_snapshot)

    def _make_stt_cmd(action: str):
        def _handler():
            _stt_log(f"Sending '{action}' to Whisper STT...")

            def _bg():
                try:
                    ok, msg = control_stt_engine(action)
                    prefix = "✅" if ok else "❌"
                    _schedule_ui(lambda m=f"{prefix} {msg}": _stt_log(m))
                except Exception as ex:
                    _schedule_ui(lambda e=ex: _stt_log(f"❌ {e}"))
                _schedule_delayed(300, _refresh_stt)

            threading.Thread(target=_bg, daemon=True).start()
        return _handler

    start_btn.configure(command=_make_stt_cmd("start"))
    restart_btn.configure(command=_make_stt_cmd("restart"))
    stop_btn.configure(command=_make_stt_cmd("stop"))

    return _refresh_stt
