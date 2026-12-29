import customtkinter as ctk
import threading
import datetime as _dt

from tray.dashboard.theme import BG, CARD, BORDER, MUTED, ACCENT, RED, AMBER, TEXT
from tray.dashboard.ui import make_card, title, subtitle
from tray.dashboard.tabs.processes_ollama import build_ollama_section
from tray.dashboard.tabs.processes_swarmui import build_swarmui_section
from tray.dashboard.tabs.processes_tts import build_tts_section
from tray.dashboard.tabs.processes_stt import build_stt_section
from tray.system_utils import (
    get_hecos_processes,
    kill_all_hecos_processes,
    kill_duplicate_hecos_processes,
)

# ── Colour palette for status badges ─────────────────────────────────────────
_GREEN  = "#22c55e"
_DIMMED = "#6b7280"
_AMBER  = "#f59e0b"


def build_processes(ctx):
    outer = ctk.CTkScrollableFrame(
        ctx.content_frame,
        fg_color="transparent",
        corner_radius=0,
        scrollbar_button_color=BORDER,
        scrollbar_button_hover_color=ACCENT,
    )
    outer.pack(fill="both", expand=True, padx=20, pady=20)
    ctx.append_widget(outer)

    # ── Async lifecycle & UI scheduling helpers ───────────────────────────────
    _stop_event = threading.Event()
    _inflight_lock = threading.Lock()
    _inflight = {"ollama": False, "tts": False, "stt": False, "swarmui": False, "hecos": False}
    _last_text = {"ollama": None, "swarmui": None, "hecos": None}

    outer.bind("<Destroy>", lambda _e: _stop_event.set(), add="+")

    def _tab_active_bg() -> bool:
        """Safe check for background threads (never touches Tk widgets)."""
        return (not _stop_event.is_set()) and (ctx.active_tab.get("key") == "processes")

    def _tab_alive_ui() -> bool:
        """Main-thread check verifying the tab is still active and widgets exist."""
        if not _tab_active_bg():
            return False
        try:
            return bool(outer.winfo_exists())
        except Exception:
            return False

    def _schedule_ui(fn):
        """Schedule fn on the Tkinter main thread only if this tab is still alive."""
        if not _tab_active_bg():
            return

        def _run():
            if _tab_alive_ui():
                fn()

        try:
            ctx.app.after(0, _run)
        except Exception:
            pass

    def _schedule_delayed(delay_ms: int, fn):
        """Schedule fn after delay_ms on the main thread, guarded by tab liveness."""
        _schedule_ui(lambda: ctx.app.after(delay_ms, lambda: _tab_alive_ui() and fn()))

    def _run_async_section(key: str, fetch_fn, apply_fn):
        """Run fetch_fn in a daemon thread (with per-section overlap guard) and apply on main thread."""
        if not _tab_active_bg():
            return
        with _inflight_lock:
            if _inflight.get(key):
                return
            _inflight[key] = True

        def _worker():
            data = None
            err = None
            try:
                if _tab_active_bg():
                    data = fetch_fn()
            except Exception as ex:
                err = ex
            finally:
                with _inflight_lock:
                    _inflight[key] = False
            if _tab_active_bg():
                _schedule_ui(lambda d=data, e=err: apply_fn(d, e))

        threading.Thread(target=_worker, daemon=True).start()

    def _set_textbox(widget, cache_key: str, content: str):
        """Update a disabled/read-only CTkTextbox only when its text changed."""
        if _last_text.get(cache_key) == content:
            return
        _last_text[cache_key] = content
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("end", content)
        widget.configure(state="disabled")

    def _append_log(widget, msg: str):
        ts = _dt.datetime.now().strftime("%H:%M:%S")
        widget.configure(state="normal")
        widget.insert("end", f"[{ts}] {msg}\n")
        widget.see("end")
        widget.configure(state="disabled")

    title(ctx, outer, "Process Manager")
    subtitle(ctx, outer, "Monitor and manage Ollama, TTS neural engines/daemons, and Hecos subsystems.")


    ui = {
        "schedule_ui": _schedule_ui,
        "schedule_delayed": _schedule_delayed,
        "run_async_section": _run_async_section,
        "set_textbox": _set_textbox,
        "append_log": _append_log,
        "refresh_hecos": lambda: _refresh_hecos(),
    }
    _refresh_ollama = build_ollama_section(outer, ui)
    _refresh_tts = build_tts_section(outer, ui)
    _refresh_stt = build_stt_section(outer, ui)
    _refresh_swarmui = build_swarmui_section(outer, ui)

    # ══════════════════════════════════════════════════════════════════════════
    # ── HECOS PROCESSES SECTION ───────────────────────────────────────────────
    # ══════════════════════════════════════════════════════════════════════════
    hecos_card = make_card(outer)
    hecos_card.pack(fill="both", expand=True, pady=(12, 0))

    top_bar = ctk.CTkFrame(hecos_card, fg_color="transparent")
    top_bar.pack(fill="x", padx=15, pady=(15, 0))

    status_lbl = ctk.CTkLabel(
        top_bar,
        text="Scanning Hecos processes...",
        fg_color="transparent",
        font=ctk.CTkFont(size=12, weight="bold"),
    )
    status_lbl.pack(side="left")

    btn_dupes = ctk.CTkButton(
        top_bar, text="Kill Duplicates",
        fg_color=AMBER, text_color="#000", hover_color="#d97706", width=110,
    )
    btn_dupes.pack(side="right", padx=(10, 0))
    btn_all = ctk.CTkButton(
        top_bar, text="Kill All",
        fg_color=RED, text_color="#fff", hover_color="#b91c1c", width=100,
    )
    btn_all.pack(side="right")

    txt_frame = ctk.CTkFrame(hecos_card, fg_color="transparent", corner_radius=0)
    txt_frame.pack(fill="both", expand=True, padx=10, pady=(15, 5))

    textbox = ctk.CTkTextbox(
        txt_frame,
        height=130,
        fg_color=BG, text_color=TEXT,
        font=ctk.CTkFont("Consolas", size=13),
        wrap="none",
        state="disabled",
    )
    textbox.pack(fill="both", expand=True)
    _set_textbox(textbox, "hecos", "  Scanning Hecos processes...\n")

    log_frame = ctk.CTkFrame(hecos_card, fg_color=BG, corner_radius=6)
    log_frame.pack(fill="x", padx=10, pady=(5, 15))

    log_box = ctk.CTkTextbox(
        log_frame,
        height=80,
        fg_color=BG, text_color="#a3e4a3",
        font=ctk.CTkFont(family="Consolas", size=11),
        wrap="word", state="disabled",
    )
    log_box.pack(fill="x", padx=4, pady=4)

    def _log(msg: str):
        _append_log(log_box, msg)

    _log("Process Manager initialized.")

    def _apply_hecos(procs, err):
        if err is not None:
            status_lbl.configure(text=f"Error scanning: {err}", text_color=RED)
            return
        status_lbl.configure(
            text=f"Hecos Processes: {len(procs)}",
            text_color=ACCENT,
        )
        if not procs:
            content = "  No Hecos processes found.\n"
        else:
            lines = []
            for p in procs:
                cmd_short = p['cmd'].replace('\n', ' ')
                if len(cmd_short) > 130:
                    cmd_short = cmd_short[:127] + "..."
                lines.append(f"  {p['type']:<20} PID: {p['pid']:<8} {cmd_short}\n")
            content = "".join(lines)
        _set_textbox(textbox, "hecos", content)

    def _refresh_hecos():
        _run_async_section("hecos", get_hecos_processes, _apply_hecos)

    def _run_hecos_kill(label: str, kill_fn, action_msg: str, result_fmt: str):
        btn_all.configure(state="disabled")
        btn_dupes.configure(state="disabled")
        _log(action_msg)

        def _bg():
            try:
                killed = kill_fn()
                _schedule_ui(lambda k=killed: _log(result_fmt.format(k)))
            except Exception as ex:
                _schedule_ui(lambda e=ex: _log(f"Error ({label}): {e}"))
            finally:
                def _finish():
                    btn_all.configure(state="normal")
                    btn_dupes.configure(state="normal")
                _schedule_ui(_finish)
                _refresh_hecos()
                _refresh_tts()
                _refresh_stt()

        threading.Thread(target=_bg, daemon=True).start()

    def on_kill_all():
        _run_hecos_kill(
            "kill_all",
            kill_all_hecos_processes,
            "Executing Kill All command...",
            "Result: Killed {} process(es).",
        )

    def on_kill_dupes():
        _run_hecos_kill(
            "kill_dupes",
            kill_duplicate_hecos_processes,
            "Scanning for duplicate processes...",
            "Result: Killed {} duplicate process(es).",
        )

    btn_dupes.configure(command=on_kill_dupes)
    btn_all.configure(command=on_kill_all)

    # ── Initial async paint (non-blocking) ────────────────────────────────────
    _refresh_ollama()
    _refresh_tts()
    _refresh_stt()
    _refresh_swarmui()
    _refresh_hecos()

    # ── Background refresh loop (every 3 s, fully asynchronous) ───────────────
    def _loop():
        while not _stop_event.wait(3.0):
            if not _tab_active_bg():
                break
            _refresh_ollama()
            _refresh_tts()
            _refresh_stt()
            _refresh_swarmui()
            _refresh_hecos()

    threading.Thread(target=_loop, daemon=True).start()
