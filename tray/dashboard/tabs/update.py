import datetime as _dt
import os
import sys
import threading

import customtkinter as ctk

from tray.config import VERSION_FILE, _ROOT
from tray.core_installer import install_core_from_scratch, run_setup_wizard
from tray.dashboard.tabs.update_maintenance import build_env_inspector_section, build_uninstall_section
from tray.dashboard.tabs.update_sources_ui import build_update_sources_section
from tray.dashboard.theme import ACCENT, BORDER, MUTED, RED, SURFACE, TEXT
from tray.updater import apply_update_and_restart, check_for_updates, download_asset, get_tray_version

def _card(parent, title):
    """Helper: creates a titled section card."""
    frame = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=10)
    frame.pack(fill="x", pady=(0, 14), ipadx=2, ipady=2)
    ctk.CTkLabel(
        frame, text=title,
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color=TEXT
    ).pack(anchor="w", padx=16, pady=(14, 6))
    return frame


def _is_core_installed() -> bool:
    return os.path.exists(VERSION_FILE)


def build_update(ctx):
    container = ctk.CTkScrollableFrame(ctx.content_frame, fg_color="transparent")
    container.pack(fill="both", expand=True, padx=20, pady=16)
    ctx.content_widgets.append(container)

    ctk.CTkLabel(
        container, text="Install",
        font=ctk.CTkFont(size=22, weight="bold"), text_color=TEXT
    ).pack(anchor="w", pady=(0, 2))
    ctk.CTkLabel(
        container,
        text="Manage update sources, install or update Hecos Core, and clean up your system.",
        font=ctk.CTkFont(size=12), text_color=MUTED
    ).pack(anchor="w", pady=(0, 18))

    core_ok = _is_core_installed()

    src_var = build_update_sources_section(container, ctx, _card)

    # ══════════════════════════════════════════════════════════════════════════
    # SECTION 2 — Core Installation & Updates
    # ══════════════════════════════════════════════════════════════════════════
    install_card = _card(container, "\U0001f4e5  Core Installation & Updates")

    info_frame = ctk.CTkFrame(install_card, fg_color="transparent")
    info_frame.pack(fill="x", padx=16, pady=(0, 10))

    info_frame.columnconfigure(0, weight=1)

    if core_ok:
        try:
            core_ver = open(VERSION_FILE, encoding="utf-8").read().strip()
        except Exception:
            core_ver = "?"
        curr_tray_v = get_tray_version()
        
        v_lbl = ctk.CTkLabel(info_frame, text=f"✅ Core v{core_ver}   •   ✅ Tray v{curr_tray_v}\nInstalled at: {_ROOT}", 
                             font=ctk.CTkFont(size=11), text_color="#4ade80", justify="left")
        v_lbl.grid(row=0, column=0, sticky="w")
    else:
        v_lbl = ctk.CTkLabel(info_frame, text=f"⚠ Core not found at: {_ROOT}\nDownload it to get started.", 
                             font=ctk.CTkFont(size=11), text_color=ACCENT, justify="left")
        v_lbl.grid(row=0, column=0, sticky="w")

    btn_row = ctk.CTkFrame(info_frame, fg_color="transparent")
    btn_row.grid(row=0, column=1, sticky="e")
    
    btn_cfg = dict(height=28, width=70, corner_radius=8, font=ctk.CTkFont(size=12))
    
    setup_btn = ctk.CTkButton(
        btn_row, text="Setup", fg_color=BORDER, text_color=TEXT if core_ok else MUTED,
        hover_color=ACCENT, state="normal" if core_ok else "disabled", **btn_cfg
    )
    setup_btn.pack(side="left", padx=(0, 6))
    
    dl_btn = ctk.CTkButton(
        btn_row, text="Download", fg_color=BORDER, text_color=TEXT, hover_color=ACCENT, **btn_cfg
    )
    dl_btn.pack(side="left", padx=(0, 6))
    
    upd_btn = ctk.CTkButton(
        btn_row, text="Update", fg_color=ACCENT if core_ok else BORDER,
        text_color="#000" if core_ok else MUTED, hover_color=ACCENT,
        state="normal" if core_ok else "disabled", **btn_cfg
    )
    upd_btn.pack(side="left")

    status_lbl = ctk.CTkLabel(install_card, text="", text_color=MUTED, font=ctk.CTkFont(size=11))
    status_lbl.pack(anchor="w", padx=16)
    prog_bar = ctk.CTkProgressBar(install_card, fg_color=BORDER, progress_color=ACCENT)
    prog_bar.set(0)

    _dl_files = {}

    def do_download():
        dl_btn.configure(state="disabled", text="Downloading\u2026")
        if setup_btn: setup_btn.configure(state="disabled")
        if upd_btn: upd_btn.configure(state="disabled")
        prog_bar.pack(fill="x", padx=16, pady=(0, 8))
        prog_bar.set(0)
        def _task():
            def prog(p): prog_bar.set(p)
            def stat(msg): status_lbl.configure(text=msg, text_color=RED if "\u26a0" in msg else MUTED)
            success = install_core_from_scratch(prog, stat)
            prog_bar.pack_forget()
            if success:
                install_card.after(0, lambda: ctx.rebuild_tab("update"))
            else:
                dl_btn.configure(state="normal", text="\U0001f4e5 Download Core" if not core_ok else "Download")
                if setup_btn: setup_btn.configure(state="disabled" if not core_ok else "normal")
                if upd_btn: upd_btn.configure(state="normal")
        threading.Thread(target=_task, daemon=True).start()

    def do_setup():
        setup_btn.configure(state="disabled", text="Launching\u2026")
        def stat(msg): status_lbl.configure(text=msg, text_color=RED if "\u26a0" in msg else "#4ade80")
        run_setup_wizard(status_callback=stat)
        setup_btn.configure(state="normal", text="\u2699 Setup Wizard")

    def do_check():
        src = src_var.get()
        if not src or src == "(No sources configured)":
            status_lbl.configure(text="\u26a0 No update source selected.", text_color=RED)
            return
        upd_btn.configure(state="disabled", text="Checking\u2026")
        status_lbl.configure(text="Contacting update server\u2026", text_color=MUTED)
        def _task():
            res = check_for_updates()
            err = res.get("error")
            if err:
                status_lbl.configure(text=f"\u26a0 {err}", text_color=RED)
                upd_btn.configure(state="normal", text="\U0001f504 Check Updates", command=do_check)
            elif res.get("update_available"):
                lv = res["latest_version"]
                status_lbl.configure(text=f"\u2705 Update available: v{lv}", text_color="#4ade80")
                upd_btn.configure(state="normal", text=f"\u2b07 Download v{lv}", command=lambda: do_download_update(res["assets"]))
            else:
                status_lbl.configure(text="\u2713 You are on the latest version.", text_color="#4ade80")
                upd_btn.configure(state="normal", text="\U0001f504 Check Updates", command=do_check)
        threading.Thread(target=_task, daemon=True).start()

    def do_download_update(assets):
        upd_btn.configure(state="disabled", text="Downloading\u2026")
        if setup_btn: setup_btn.configure(state="disabled")
        dl_btn.configure(state="disabled")
        prog_bar.pack(fill="x", padx=16, pady=(0, 8))
        def _task():
            try:
                temp_dir = os.path.join(_ROOT, "bin", "update_temp")
                os.makedirs(temp_dir, exist_ok=True)
                target_assets = [a for a in assets if (sys.platform == "win32" and a["name"].lower().endswith(".exe")) or (sys.platform != "win32" and not a["name"].lower().endswith(".exe") and any(k in a["name"].lower() for k in ("linux", "darwin", "mac")))]
                if not target_assets:
                    status_lbl.configure(text="\u26a0 No compatible assets found for this OS.", text_color=RED)
                    prog_bar.pack_forget()
                    upd_btn.configure(state="normal", text="\U0001f504 Check Updates", command=do_check)
                    if setup_btn: setup_btn.configure(state="normal")
                    dl_btn.configure(state="normal")
                    return
                for i, asset in enumerate(target_assets):
                    status_lbl.configure(text=f"Downloading {asset['name']} ({i+1}/{len(target_assets)})\u2026", text_color=MUTED)
                    def cb(done, total, bar=prog_bar):
                        if total > 0: bar.set(done / total)
                    dest = os.path.join(temp_dir, asset["name"])
                    download_asset(asset["url"], dest, cb)
                    nl = asset["name"].lower()
                    if "tray" in nl: _dl_files["tray"] = dest
                    elif "dashboard" in nl or "control" in nl: _dl_files["dashboard"] = dest
                status_lbl.configure(text="\u2705 Download complete \u2014 ready to apply.", text_color="#4ade80")
                prog_bar.pack_forget()
                upd_btn.configure(state="normal", text="\u26a1 Restart & Apply", command=do_apply)
            except Exception as e:
                status_lbl.configure(text=f"\u26a0 Download failed: {e}", text_color=RED)
                prog_bar.pack_forget()
                upd_btn.configure(state="normal", text="\U0001f504 Check Updates", command=do_check)
                if setup_btn: setup_btn.configure(state="normal")
                dl_btn.configure(state="normal")
        threading.Thread(target=_task, daemon=True).start()

    def do_apply():
        upd_btn.configure(state="disabled", text="Applying\u2026")
        status_lbl.configure(text="Launching updater and restarting\u2026", text_color=MUTED)
        apply_update_and_restart(_dl_files.get("tray", ""), _dl_files.get("dashboard", ""))

    dl_btn.configure(command=do_download)
    if setup_btn: setup_btn.configure(command=do_setup)
    if upd_btn: upd_btn.configure(command=do_check)


    build_env_inspector_section(container, _card)
    build_uninstall_section(container, _card, core_ok=core_ok)
