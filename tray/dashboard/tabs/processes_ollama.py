"""
tray/dashboard/tabs/processes_ollama.py
Process manager section extracted from tabs/processes.py.
"""
import threading

import customtkinter as ctk

from tray.dashboard.theme import ACCENT, BG, BORDER, CARD, MUTED, RED, TEXT
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.ui import make_card
from tray.system_utils import get_ollama_processes, is_ollama_api_responding, kill_ollama_processes

_GREEN = "#22c55e"
_DIMMED = "#6b7280"
_AMBER = "#f59e0b"


def build_ollama_section(outer, ui):
    _schedule_ui = ui["schedule_ui"]
    _schedule_delayed = ui["schedule_delayed"]
    _run_async_section = ui["run_async_section"]
    _set_textbox = ui["set_textbox"]
    _append_log = ui["append_log"]

    # ══════════════════════════════════════════════════════════════════════════
    # ── OLLAMA SECTION ────────────────────────────────────────────────────────
    # ══════════════════════════════════════════════════════════════════════════
    ollama_card = make_card(outer)
    ollama_card.pack(fill="x", pady=(10, 0))

    ol_header = ctk.CTkFrame(ollama_card, fg_color="transparent")
    ol_header.pack(fill="x", padx=15, pady=(12, 4))

    _ol_icon = get_fa_icon("microchip", size=16, color=ACCENT)
    ctk.CTkLabel(
        ol_header,
        text="  Ollama" if _ol_icon else "Ollama",
        image=_ol_icon,
        compound="left",
        font=ctk.CTkFont(size=13, weight="bold"),
        fg_color="transparent",
        text_color=TEXT,
    ).pack(side="left")

    ol_badge = ctk.CTkLabel(
        ol_header,
        text="● Checking...",
        font=ctk.CTkFont(size=11, weight="bold"),
        fg_color="transparent",
        text_color=_DIMMED,
    )
    ol_badge.pack(side="left", padx=(12, 0))

    btn_ol_stop = ctk.CTkButton(
        ol_header,
        text="⏹  Stop & Free VRAM",
        fg_color=RED, text_color="#fff", hover_color="#b91c1c",
        width=140, height=26,
        font=ctk.CTkFont(size=11),
    )
    btn_ol_stop.pack(side="right", padx=(6, 0))

    btn_ol_start = ctk.CTkButton(
        ol_header,
        text="▶  Start Server",
        fg_color="#16a34a", text_color="#fff", hover_color="#15803d",
        width=110, height=26,
        font=ctk.CTkFont(size=11),
    )
    btn_ol_start.pack(side="right")

    ol_txt = ctk.CTkTextbox(
        ollama_card,
        height=80,
        fg_color=BG,
        text_color=TEXT,
        font=ctk.CTkFont("Consolas", size=12),
        wrap="none",
        state="disabled",
    )
    ol_txt.pack(fill="x", padx=10, pady=(4, 4))
    _set_textbox(ol_txt, "ollama", "  Checking Ollama processes...\n")

    ol_log = ctk.CTkTextbox(
        ollama_card,
        height=60,
        fg_color=BG,
        text_color="#a3e4a3",
        font=ctk.CTkFont("Consolas", size=11),
        wrap="word",
        state="disabled",
    )
    ol_log.pack(fill="x", padx=10, pady=(0, 12))

    def _ol_log(msg: str):
        _append_log(ol_log, msg)

    def _fetch_ollama():
        procs = get_ollama_processes()
        api_ok = is_ollama_api_responding(timeout=1.0)
        return procs, api_ok

    def _apply_ollama(data, err):
        if err is not None:
            ol_badge.configure(text=f"● Error: {err}", text_color=RED)
            return
        procs, api_ok = data
        if api_ok:
            badge_txt, badge_color = "● API Online", _GREEN
        elif procs:
            badge_txt, badge_color = "● Running (API not ready)", _AMBER
        else:
            badge_txt, badge_color = "● Offline", _DIMMED

        ol_badge.configure(text=badge_txt, text_color=badge_color)

        if not procs:
            content = "  No Ollama processes found.\n"
        else:
            lines = []
            for p in procs:
                mem_str = f"{p['vram_mb']} MB RAM" if p['vram_mb'] else "—"
                lines.append(
                    f"  {p['type']:<22} PID: {p['pid']:<8} "
                    f"CPU: {p['cpu_percent']:>5.1f}%   Mem: {mem_str:<10}  [{p['status']}]\n"
                )
            content = "".join(lines)
        _set_textbox(ol_txt, "ollama", content)

    def _refresh_ollama():
        """Asynchronously refresh the Ollama section without blocking the UI thread."""
        _run_async_section("ollama", _fetch_ollama, _apply_ollama)

    def _on_ol_stop():
        btn_ol_stop.configure(state="disabled", text="Stopping...")
        _ol_log("Sending stop signal to Ollama (unload + taskkill)...")

        def _bg():
            try:
                n = kill_ollama_processes()
                _schedule_ui(lambda: _ol_log(
                    f"Done — {n} process group(s) terminated. VRAM freed." if n else "No Ollama processes were running."
                ))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _ol_log(f"Error: {e}"))
            _schedule_ui(lambda: btn_ol_stop.configure(state="normal", text="⏹  Stop & Free VRAM"))
            _refresh_ollama()

        threading.Thread(target=_bg, daemon=True).start()

    def _on_ol_start():
        """Start Ollama via Hecos config (reads binary_path from system.yaml)."""
        btn_ol_start.configure(state="disabled", text="Starting...")
        _ol_log("Looking up Ollama executable from Hecos config...")

        def _bg():
            try:
                import sys as _sys, os as _os
                from tray.config import _ROOT as hecos_root
                if hecos_root not in _sys.path:
                    _sys.path.insert(0, hecos_root)
                import yaml as _yaml
                cfg_path = _os.path.join(hecos_root, "hecos", "config", "data", "system.yaml")
                with open(cfg_path, encoding="utf-8") as _f:
                    _cfg = _yaml.safe_load(_f)
                bin_path = _cfg.get("backend", {}).get("ollama", {}).get("binary_path", "")
                from hecos.core.llm.ollama_lifecycle import find_ollama_executable, OllamaLifecycleManager
                exe = find_ollama_executable(bin_path)
                if not exe:
                    _schedule_ui(lambda: _ol_log("❌ Ollama executable not found. Set path in Hecos backend config."))
                    return
                _schedule_ui(lambda p=exe: _ol_log(f"Launching: {p}"))
                _cfg2 = dict(_cfg)
                _cfg2.setdefault("backend", {}).setdefault("ollama", {})["auto_start_server"] = True
                mgr = OllamaLifecycleManager.get_instance()
                mgr.maybe_auto_start_server(_cfg2)
                if _cfg2.get("backend", {}).get("ollama", {}).get("warmup_model", False):
                    mgr.maybe_warmup_model(_cfg2, delay=4.5)
                    _schedule_ui(lambda: _ol_log("✅ Start + model warm-up scheduled (~5–10 s)."))
                else:
                    _schedule_ui(lambda: _ol_log("✅ Start signal sent. Server should be online in ~5 s."))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _ol_log(f"Error: {e}"))
            finally:
                _schedule_ui(lambda: btn_ol_start.configure(state="normal", text="▶  Start Server"))
                _schedule_delayed(3000, _refresh_ollama)

        threading.Thread(target=_bg, daemon=True).start()

    btn_ol_stop.configure(command=_on_ol_stop)
    btn_ol_start.configure(command=_on_ol_start)

    return _refresh_ollama
