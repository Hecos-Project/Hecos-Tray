"""
tray/dashboard/tabs/update_sources_ui.py
Update Sources section extracted from tabs/update.py.
"""
import datetime as _dt
import os
import threading

import customtkinter as ctk

from tray.dashboard.theme import ACCENT, BG, BORDER, MUTED, RED, SURFACE, TEXT
from tray.update_sources import add_source, import_source_list, import_source_list_from_file, load_sources, remove_source, set_active_source
from tray.updater import get_tray_version


def build_update_sources_section(container, ctx, card_fn):
    _card = card_fn

    # ══════════════════════════════════════════════════════════════════════════
    # SECTION 1 — Update Sources
    # ══════════════════════════════════════════════════════════════════════════
    src_card = _card(container, "\U0001f517  Update Sources")

    sources_data = load_sources()
    active_src   = sources_data.get("active_source", "")
    all_sources  = sources_data.get("sources", [])
    source_names = [s["name"] for s in all_sources] or ["(No sources configured)"]
    src_var = ctk.StringVar(value=active_src if active_src in source_names else source_names[0])

    log_frame = ctk.CTkFrame(src_card, fg_color=BG, corner_radius=6)
    log_frame.pack(fill="x", padx=16, pady=(4, 10))
    src_log = ctk.CTkTextbox(
        log_frame, height=90, fg_color=BG, text_color="#a3e4a3",
        font=ctk.CTkFont(family="Consolas", size=11), wrap="word", state="normal"
    )
    src_log.pack(fill="x", padx=4, pady=4)

    def _src_log(msg):
        ts = _dt.datetime.now().strftime("%H:%M:%S")
        def _do():
            src_log.configure(state="normal")
            src_log.insert("end", f"[{ts}] {msg}\n")
            src_log.see("end")
            src_log.configure(state="disabled")
        src_log.after(0, _do)

    active_url = next((s.get("url", "") for s in all_sources if s["name"] == src_var.get()), "")
    _src_log(f"Active: {src_var.get()}")
    _src_log(f"URL:    {active_url}")
    src_log.configure(state="disabled")

    ctk.CTkLabel(src_card, text="Active source:", text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=16)

    def on_source_change(val):
        set_active_source(val)
        new_url = next((s.get("url", "") for s in all_sources if s["name"] == val), "")
        _src_log(f"Switched to: {val}")
        _src_log(f"URL: {new_url}")

    src_action_row = ctk.CTkFrame(src_card, fg_color="transparent")
    src_action_row.pack(fill="x", padx=16, pady=(4, 8))
    src_action_row.columnconfigure(0, weight=1)

    ctk.CTkOptionMenu(
        src_action_row, values=source_names, variable=src_var, command=on_source_change,
        fg_color=BORDER, button_color=BORDER, button_hover_color=ACCENT,
        dropdown_fg_color=SURFACE, text_color=TEXT, height=32
    ).grid(row=0, column=0, sticky="ew", padx=(0, 6))

    def remove_selected():
        remove_source(src_var.get())
        _src_log(f"Removed: {src_var.get()}")
        ctx.rebuild_tab("update")

    add_panel = ctk.CTkFrame(src_card, fg_color="transparent")

    def toggle_add_panel():
        if add_panel.winfo_ismapped():
            add_panel.pack_forget()
            add_btn.configure(text="+ Add Source")
        else:
            add_panel.pack(fill="x", padx=16, pady=(4, 4))
            add_btn.configure(text="\u25b2 Hide")

    ctk.CTkButton(
        src_action_row, text="\u2715  Remove",
        fg_color="transparent", border_width=1, border_color=RED,
        text_color=RED, hover_color="#3a1a1a", height=28, width=70, corner_radius=8,
        command=remove_selected
    ).grid(row=0, column=1, padx=(0, 6))

    add_btn = ctk.CTkButton(
        src_action_row, text="+ Add Source",
        fg_color=BORDER, text_color=TEXT, hover_color=ACCENT, height=28, width=80, corner_radius=8,
        command=toggle_add_panel
    )
    add_btn.grid(row=0, column=2)

    name_entry = ctk.CTkEntry(add_panel, placeholder_text="Source name  (e.g. My Mirror)")
    name_entry.pack(fill="x", pady=3)
    url_entry_add = ctk.CTkEntry(add_panel, placeholder_text="URL  (GitHub API releases/latest or custom JSON)")
    url_entry_add.pack(fill="x", pady=3)
    type_var = ctk.StringVar(value="github_release")
    ctk.CTkOptionMenu(
        add_panel, values=["github_release", "custom_json"], variable=type_var,
        fg_color=BORDER, button_color=BORDER, button_hover_color=ACCENT,
        dropdown_fg_color=SURFACE, text_color=TEXT
    ).pack(fill="x", pady=3)

    def save_new_source():
        n, u, t = name_entry.get().strip(), url_entry_add.get().strip(), type_var.get()
        if n and u:
            add_source(n, u, t)
            _src_log(f"Added: {n}  [{t}]  {u}")
            ctx.rebuild_tab("update")
        else:
            _src_log("\u26a0 Please fill in both name and URL.")

    ctk.CTkButton(
        add_panel, text="Save Source", fg_color=ACCENT,
        text_color="#000", hover_color=ACCENT, height=32, command=save_new_source
    ).pack(anchor="e", pady=(6, 0))

    ctk.CTkFrame(src_card, height=1, fg_color=BORDER).pack(fill="x", padx=16, pady=(4, 10))
    ctk.CTkLabel(src_card, text="\U0001f4e5  Import source list:", text_color=MUTED, font=ctk.CTkFont(size=11)).pack(anchor="w", padx=16)

    import_row = ctk.CTkFrame(src_card, fg_color="transparent")
    import_row.pack(fill="x", padx=16, pady=(4, 14))
    import_row.columnconfigure(0, weight=1)

    import_url_entry = ctk.CTkEntry(
        import_row, placeholder_text="Paste URL (Pastebin, GitHub raw, etc.)  or  load from file \u2192", height=32
    )
    import_url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))

    def do_import():
        url = import_url_entry.get().strip()
        if not url:
            _src_log("\u26a0 Enter a URL or use the file button.")
            return
        _src_log(f"Fetching: {url}")
        def _task():
            added, err = import_source_list(url)
            if err:
                _src_log(f"\u26a0 {err}")
            else:
                _src_log(f"\u2705 {added} new source(s) added.")
                if added > 0:
                    src_card.after(0, lambda: ctx.rebuild_tab("update"))
        threading.Thread(target=_task, daemon=True).start()

    ctk.CTkButton(
        import_row, text="\u2b07 URL", fg_color=BORDER, text_color=TEXT, hover_color=ACCENT, height=32, width=70, command=do_import
    ).grid(row=0, column=1, padx=(0, 6))

    def do_import_file():
        from tkinter import filedialog
        path = filedialog.askopenfilename(title="Select Hecos Sources List (.toml)", filetypes=[("TOML files", "*.toml"), ("All files", "*.*")])
        if not path:
            return
        _src_log(f"Loading file: {os.path.basename(path)}")
        def _task():
            added, err = import_source_list_from_file(path)
            if err:
                _src_log(f"\u26a0 {err}")
            else:
                _src_log(f"\u2705 {added} new source(s) added.")
                if added > 0:
                    src_card.after(0, lambda: ctx.rebuild_tab("update"))
        threading.Thread(target=_task, daemon=True).start()

    ctk.CTkButton(
        import_row, text="\U0001f4c2 File", fg_color=BORDER, text_color=TEXT, hover_color=ACCENT, height=32, width=70, command=do_import_file
    ).grid(row=0, column=2)
    return src_var
