"""
tray/dashboard/tabs/processes_tts.py
Process manager section extracted from tabs/processes.py.
"""
import threading

import customtkinter as ctk

from tray.dashboard.theme import ACCENT, BG, BORDER, CARD, MUTED, RED, TEXT
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.ui import make_card
from tray.system_utils import control_tts_engine, get_tts_engines_status

_GREEN = "#22c55e"
_DIMMED = "#6b7280"
_AMBER = "#f59e0b"


def build_tts_section(outer, ui):
    _schedule_ui = ui["schedule_ui"]
    _schedule_delayed = ui["schedule_delayed"]
    _run_async_section = ui["run_async_section"]
    _set_textbox = ui["set_textbox"]
    _append_log = ui["append_log"]

    # ══════════════════════════════════════════════════════════════════════════
    # ── TTS ENGINES & DAEMONS SECTION ─────────────────────────────────────────
    # ══════════════════════════════════════════════════════════════════════════
    tts_card = make_card(outer)
    tts_card.pack(fill="x", pady=(12, 0))

    tts_header = ctk.CTkFrame(tts_card, fg_color="transparent")
    tts_header.pack(fill="x", padx=15, pady=(12, 6))

    _tts_icon = get_fa_icon("volume-up", size=16, color=ACCENT)
    ctk.CTkLabel(
        tts_header,
        text="  TTS Engines" if _tts_icon else "TTS Engines",
        image=_tts_icon,
        compound="left",
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="transparent",
        text_color=TEXT,
    ).pack(side="left")

    tts_badge = ctk.CTkLabel(
        tts_header,
        text="● Checking...",
        font=ctk.CTkFont(size=11, weight="bold"),
        fg_color="transparent",
        text_color=_DIMMED,
    )
    tts_badge.pack(side="left", padx=(12, 0))

    btn_tts_stop_all = ctk.CTkButton(
        tts_header,
        text="⏹  Stop All & Free RAM/VRAM",
        fg_color=RED, text_color="#fff", hover_color="#b91c1c",
        width=175, height=26,
        font=ctk.CTkFont(size=11),
    )
    btn_tts_stop_all.pack(side="right")

    tts_rows_box = ctk.CTkFrame(tts_card, fg_color=BG, corner_radius=8)
    tts_rows_box.pack(fill="x", padx=10, pady=(2, 6))

    tts_log = ctk.CTkTextbox(
        tts_card,
        height=56,
        fg_color=BG,
        text_color="#a3e4a3",
        font=ctk.CTkFont("Consolas", size=11),
        wrap="word",
        state="disabled",
    )
    tts_log.pack(fill="x", padx=10, pady=(0, 12))

    def _tts_log(msg: str):
        _append_log(tts_log, msg)

    _tts_row_widgets = {}
    _TTS_ORDER = [
        ("piper", "Piper TTS"),
        ("kokoro", "Kokoro-82M"),
        ("xtts2", "Coqui XTTSv2"),
        ("fish_speech", "Fish Speech S2"),
    ]

    for idx, (eng_key, eng_title) in enumerate(_TTS_ORDER):
        row = ctk.CTkFrame(tts_rows_box, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(6 if idx == 0 else 3, 6 if idx == len(_TTS_ORDER) - 1 else 3))

        dot_lbl = ctk.CTkLabel(
            row, text="●", width=14,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=_DIMMED, fg_color="transparent",
        )
        dot_lbl.pack(side="left")

        name_lbl = ctk.CTkLabel(
            row, text=eng_title, width=120, anchor="w",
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

        is_daemon_eng = eng_key in ("piper", "fish_speech")
        stop_btn = ctk.CTkButton(
            row,
            text="⏹ Stop" if is_daemon_eng else "⏹ Unload",
            fg_color=RED, text_color="#fff", hover_color="#b91c1c",
            width=68, height=24, font=ctk.CTkFont(size=10),
        )
        stop_btn.pack(side="right", padx=(4, 0))

        restart_btn = ctk.CTkButton(
            row,
            text="↻",
            fg_color="#374151", text_color="#fff", hover_color="#4b5563",
            width=30, height=24, font=ctk.CTkFont(size=11),
        )
        restart_btn.pack(side="right", padx=(4, 0))

        start_btn = ctk.CTkButton(
            row,
            text="▶ Start" if is_daemon_eng else "▶ Load",
            fg_color="#16a34a", text_color="#fff", hover_color="#15803d",
            width=64, height=24, font=ctk.CTkFont(size=10),
        )
        start_btn.pack(side="right")

        _tts_row_widgets[eng_key] = {
            "dot": dot_lbl,
            "name": name_lbl,
            "role": role_lbl,
            "info": info_lbl,
            "start": start_btn,
            "restart": restart_btn,
            "stop": stop_btn,
            "is_daemon": is_daemon_eng,
        }

    def _apply_tts_snapshot(snap: dict, err=None):
        if err is not None or not isinstance(snap, dict):
            tts_badge.configure(text=f"● Error: {err or 'unavailable'}", text_color=RED)
            return
        core_online = bool(snap.get("core_online"))
        engines = snap.get("engines") or {}
        online_count = sum(1 for v in engines.values() if v.get("status") in ("online", "cloud"))
        starting_count = sum(1 for v in engines.values() if v.get("status") == "starting")

        if core_online:
            if starting_count:
                tts_badge.configure(text=f"● {online_count} Online · {starting_count} Loading...", text_color=_AMBER)
            elif online_count:
                tts_badge.configure(text=f"● {online_count} Active in Memory", text_color=_GREEN)
            else:
                tts_badge.configure(text="● All Idle (RAM Free)", text_color=_DIMMED)
        else:
            if online_count:
                tts_badge.configure(text=f"● Core Offline ({online_count} Orphan Daemon)", text_color=_AMBER)
            else:
                tts_badge.configure(text="● Core Offline", text_color=_DIMMED)

        for eng_key, w in _tts_row_widgets.items():
            st = engines.get(eng_key) or {}
            state = st.get("status", "offline")
            is_active = bool(st.get("active"))
            is_fb = bool(st.get("fallback"))
            autostart = bool(st.get("autostart", True))

            if is_active:
                w["role"].configure(text="[ACTIVE]", text_color=ACCENT)
            elif is_fb:
                w["role"].configure(text="[FALLBACK]", text_color=MUTED)
            else:
                w["role"].configure(text="[BOOT:ON]" if autostart else "[MANUAL]", text_color=_DIMMED)

            details = []
            if state == "online":
                w["dot"].configure(text_color=_GREEN)
                if st.get("mode") == "daemon" and st.get("pid"):
                    details.append(f"PID {st['pid']}")
                elif st.get("mode") == "in-process":
                    details.append("In-Proc")
                if st.get("port"):
                    details.append(f":{st['port']}")
                if st.get("device") and st.get("device") != "—":
                    details.append(str(st["device"]))
                ram = float(st.get("ram_mb") or 0.0)
                vram = float(st.get("vram_mb") or 0.0)
                if ram > 0:
                    details.append(f"{ram:.0f}MB RAM")
                if vram > 0:
                    details.append(f"{vram:.0f}MB VRAM")
                w["info"].configure(text=" · ".join(details) or "Online", text_color=TEXT)
                w["start"].configure(state="disabled")
                w["restart"].configure(state="normal" if core_online else "disabled")
                w["stop"].configure(state="normal")
            elif state == "cloud":
                w["dot"].configure(text_color=_GREEN)
                w["info"].configure(text="Cloud API Endpoint", text_color=TEXT)
                w["start"].configure(state="disabled")
                w["restart"].configure(state="disabled")
                w["stop"].configure(state="disabled")
            elif state == "starting":
                w["dot"].configure(text_color=_AMBER)
                w["info"].configure(text="Loading model / starting daemon...", text_color=_AMBER)
                w["start"].configure(state="disabled")
                w["restart"].configure(state="disabled")
                w["stop"].configure(state="normal")
            else:
                w["dot"].configure(text_color=_DIMMED)
                off_txt = "Stopped" if w["is_daemon"] else "Unloaded (RAM Free)"
                w["info"].configure(text=off_txt, text_color=_DIMMED)
                w["start"].configure(state="normal" if core_online else "disabled")
                w["restart"].configure(state="disabled")
                w["stop"].configure(state="disabled")

    def _refresh_tts():
        _run_async_section("tts", get_tts_engines_status, _apply_tts_snapshot)

    _refresh_hecos = ui.get("refresh_hecos")

    def _make_tts_cmd(eng_key: str, action: str):
        def _handler():
            _tts_log(f"Sending '{action}' to {eng_key}...")

            def _bg():
                try:
                    ok, msg = control_tts_engine(eng_key, action)
                    prefix = "✅" if ok else "❌"
                    _schedule_ui(lambda m=f"{prefix} {msg}": _tts_log(m))
                except Exception as ex:
                    _schedule_ui(lambda e=ex: _tts_log(f"❌ {e}"))
                _schedule_delayed(200, _refresh_tts)
                if _refresh_hecos:
                    _schedule_delayed(500, _refresh_hecos)

            threading.Thread(target=_bg, daemon=True).start()
        return _handler

    for _ek, _w in _tts_row_widgets.items():
        _w["start"].configure(command=_make_tts_cmd(_ek, "start"))
        _w["restart"].configure(command=_make_tts_cmd(_ek, "restart"))
        _w["stop"].configure(command=_make_tts_cmd(_ek, "stop"))

    def _on_tts_stop_all():
        btn_tts_stop_all.configure(state="disabled", text="Stopping...")
        _tts_log("Stopping all TTS daemons and unloading models from RAM/VRAM...")

        def _bg():
            try:
                ok, msg = control_tts_engine("all", "stop")
                prefix = "✅" if ok else "❌"
                _schedule_ui(lambda m=f"{prefix} {msg}": _tts_log(m))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _tts_log(f"❌ {e}"))
            _schedule_ui(lambda: btn_tts_stop_all.configure(state="normal", text="⏹  Stop All & Free RAM/VRAM"))
            _schedule_delayed(200, _refresh_tts)
            if _refresh_hecos:
                _schedule_delayed(500, _refresh_hecos)

        threading.Thread(target=_bg, daemon=True).start()

    btn_tts_stop_all.configure(command=_on_tts_stop_all)

    return _refresh_tts
