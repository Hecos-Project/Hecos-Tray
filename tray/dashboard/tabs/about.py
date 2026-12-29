import os
import platform
import subprocess
import sys
import webbrowser

import customtkinter as ctk

from tray.config import VERSION_FILE, _ROOT, _TRAY_DIR, _TRAY_ROOT
from tray.dashboard.icons import get_fa_icon
from tray.dashboard.theme import CARD, ACCENT, ACCENT2, MUTED, BORDER, SURFACE, TEXT
from tray.dashboard.ui import title, info_row

REPO_URL = "https://github.com/Hecos-Project/Hecos"
ISSUES_URL = "https://github.com/Hecos-Project/Hecos/issues"


def get_tray_version() -> str:
    try:
        vfile = os.path.join(_TRAY_DIR, "version")
        with open(vfile, "r", encoding="utf-8") as f:
            ver = f.read().strip()
            return ver or "unknown"
    except Exception:
        return "unknown"


def get_core_version() -> str:
    try:
        with open(VERSION_FILE, "r", encoding="utf-8") as f:
            ver = f.read().strip()
            return ver or "not installed"
    except Exception:
        return "not installed"


def _open_folder(path: str):
    if not path or not os.path.isdir(path):
        return
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


def build_about(ctx):
    sc = ctk.CTkScrollableFrame(ctx.content_frame, fg_color="transparent", corner_radius=0)
    sc.pack(fill="both", expand=True, padx=20, pady=20)
    ctx.append_widget(sc)

    title(ctx, sc, "About Hecos")

    core_ver = get_core_version()
    tray_ver = get_tray_version()
    os_info = f"{platform.system()} {platform.release()} ({platform.machine()})"
    py_ver = platform.python_version()

    # ── Identity & Versions Card ───────────────────────────────────────────────
    card = ctk.CTkFrame(sc, fg_color=CARD, corner_radius=14)
    card.pack(fill="x", pady=(8, 12))

    ic = get_fa_icon("circle-info", size=22, color=ACCENT)
    ctk.CTkLabel(
        card,
        text="  HECOS" if ic else "HECOS",
        image=ic,
        compound="left",
        fg_color="transparent",
        font=ctk.CTkFont(size=30, weight="bold"),
        text_color=ACCENT,
    ).pack(pady=(18, 0))
    ctk.CTkLabel(
        card,
        text="Helping Companion System",
        fg_color="transparent",
        font=ctk.CTkFont(size=12),
        text_color=MUTED,
    ).pack()

    ctk.CTkFrame(card, height=1, fg_color=BORDER).pack(fill="x", padx=20, pady=12)

    info_row(card, "Core Version", f"v{core_ver}")
    info_row(card, "Tray Version", f"v{tray_ver}")
    info_row(card, "Project Status", "Ghost Fire")
    info_row(card, "Creator", "Antonio Meloni")
    info_row(card, "License", "GNU GPL v3")
    info_row(card, "System", os_info)
    info_row(card, "Core Path", _ROOT)
    info_row(card, "Tray Path", _TRAY_ROOT)

    ctk.CTkFrame(card, height=10, fg_color="transparent").pack()

    # ── Quick Links & Diagnostics Card ─────────────────────────────────────────
    actions_card = ctk.CTkFrame(sc, fg_color=SURFACE, corner_radius=12)
    actions_card.pack(fill="x", pady=(0, 8))

    btn_row = ctk.CTkFrame(actions_card, fg_color="transparent")
    btn_row.pack(fill="x", padx=14, pady=(12, 8))

    ctk.CTkButton(
        btn_row, text="GitHub Repo ↗", fg_color=CARD, hover_color=BORDER,
        text_color=TEXT, corner_radius=8, height=30,
        command=lambda: webbrowser.open(REPO_URL),
    ).pack(side="left", padx=(0, 6))

    ctk.CTkButton(
        btn_row, text="Report Issue ↗", fg_color=CARD, hover_color=BORDER,
        text_color=TEXT, corner_radius=8, height=30,
        command=lambda: webbrowser.open(ISSUES_URL),
    ).pack(side="left", padx=(0, 6))

    ctk.CTkButton(
        btn_row, text="Open Core Folder", fg_color=CARD, hover_color=BORDER,
        text_color=ACCENT, corner_radius=8, height=30,
        command=lambda: _open_folder(_ROOT),
    ).pack(side="left", padx=(0, 6))

    ctk.CTkButton(
        btn_row, text="Open Logs", fg_color=CARD, hover_color=BORDER,
        text_color=ACCENT, corner_radius=8, height=30,
        command=lambda: _open_folder(os.path.join(_ROOT, "hecos", "logs")),
    ).pack(side="left")

    diag_row = ctk.CTkFrame(actions_card, fg_color="transparent")
    diag_row.pack(fill="x", padx=14, pady=(0, 12))

    diag_lbl = ctk.CTkLabel(
        diag_row, text="Copy versions & system info for bug reports.",
        fg_color="transparent", font=ctk.CTkFont(size=10), text_color=MUTED,
    )
    diag_lbl.pack(side="left")

    def _copy_diag():
        txt = (
            f"Hecos Core: v{core_ver}\n"
            f"Hecos Tray: v{tray_ver}\n"
            f"System: {os_info}\n"
            f"Tray Python: {py_ver}\n"
            f"Core Path: {_ROOT}\n"
            f"Tray Path: {_TRAY_ROOT}"
        )
        ctx.app.clipboard_clear()
        ctx.app.clipboard_append(txt)
        diag_lbl.configure(text="✓ Diagnostics copied to clipboard!", text_color=ACCENT)
        ctx.app.after(2200, lambda: diag_lbl.configure(
            text="Copy versions & system info for bug reports.", text_color=MUTED
        ))

    ctk.CTkButton(
        diag_row, text="Copy Diagnostics", fg_color=ACCENT2, hover_color=ACCENT,
        text_color="#ffffff", corner_radius=8, height=28, width=130,
        font=ctk.CTkFont(size=11, weight="bold"), command=_copy_diag,
    ).pack(side="right")
