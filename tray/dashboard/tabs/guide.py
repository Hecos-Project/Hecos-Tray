import webbrowser
import customtkinter as ctk

from tray.dashboard.icons import get_fa_icon
from tray.dashboard.theme import SURFACE, CARD, ACCENT, ACCENT2, TEXT, MUTED, BORDER


WIKI_URL = "https://github.com/Hecos-Project/Hecos/wiki"

QUICK_STEPS = [
    ("1", "Open the Install tab", "Select Install in the left sidebar to pick an update source and manage Hecos Core."),
    ("2", "Download Core & run Setup", "Click Download (or Update) to fetch Hecos Core, then click Setup to launch the centralized Setup Wizard."),
    ("3", "Start / Restart Hecos Core", "Click Restart Core at the bottom of the sidebar (or enable auto-start in Settings). Status updates to Online every 3s automatically."),
    ("4", "Open Home & Config Hub", "Click Open Home at the bottom of the sidebar (or Browser → Open Hecos-Home). Use the Web UI tab only for port, HTTPS, and login settings."),
]

INSTALL_METHODS = [
    (
        "box-open",
        "Method A — From Hecos Tray Dashboard",
        "Open Install → click Download / Update → then Setup. Recommended for first-time installs and one-click Core updates.",
    ),
    (
        "screwdriver-wrench",
        "Method B — Centralized Setup Wizard (CLI)",
        "Run scripts/windows/setup/HECOS_SETUP_WIZARD.bat (or .sh on Linux) inside the Hecos folder to install or repair Python, TTS/STT, and link Tray.",
    ),
]

LINKS = [
    ("User Guide (Wiki)", "Step-by-step guides for every module and feature.", WIKI_URL),
]


def _section_header(parent, icon_name: str, text: str, pad_top: int = 14):
    hdr = ctk.CTkFrame(parent, fg_color="transparent")
    hdr.pack(fill="x", padx=16, pady=(pad_top, 8))
    ic = get_fa_icon(icon_name, size=15, color=ACCENT)
    ctk.CTkLabel(
        hdr,
        text=f"  {text}" if ic else text,
        image=ic,
        compound="left",
        font=ctk.CTkFont(size=13, weight="bold"),
        text_color=TEXT,
    ).pack(side="left")
    return hdr


def build_guide(ctx):
    sc = ctk.CTkScrollableFrame(ctx.content_frame, fg_color="transparent", corner_radius=0)
    sc.pack(fill="both", expand=True, padx=20, pady=16)
    ctx.append_widget(sc)

    # ── Page Header ────────────────────────────────────────────────────────────
    ctk.CTkLabel(
        sc, text="Guide & Help",
        font=ctk.CTkFont(size=22, weight="bold"), text_color=TEXT,
    ).pack(anchor="w", pady=(0, 2))
    ctk.CTkLabel(
        sc, text="New here? Follow the Quick Start below — updated for the current Hecos & Tray structure.",
        font=ctk.CTkFont(size=12), text_color=MUTED,
    ).pack(anchor="w", pady=(0, 16))

    # ── Quick Start Card ───────────────────────────────────────────────────────
    qs_card = ctk.CTkFrame(sc, fg_color=SURFACE, corner_radius=10)
    qs_card.pack(fill="x", pady=(0, 12))
    qs_hdr = _section_header(qs_card, "circle-info", "Quick Start (First Time Users)")
    ctk.CTkButton(
        qs_hdr, text="Go to Install →", width=110, height=26,
        fg_color=CARD, hover_color=BORDER, text_color=ACCENT,
        corner_radius=6, font=ctk.CTkFont(size=10, weight="bold"),
        command=lambda: ctx.switch_tab("update"),
    ).pack(side="right")

    for num, step_title, step_desc in QUICK_STEPS:
        row = ctk.CTkFrame(qs_card, fg_color=CARD, corner_radius=8)
        row.pack(fill="x", padx=16, pady=(0, 6))

        badge = ctk.CTkFrame(row, fg_color=ACCENT2, corner_radius=6, width=28, height=28)
        badge.pack(side="left", padx=(12, 10), pady=10)
        badge.pack_propagate(False)
        ctk.CTkLabel(
            badge, text=num, font=ctk.CTkFont(size=11, weight="bold"),
            text_color="#ffffff",
        ).place(relx=0.5, rely=0.5, anchor="center")

        txt_block = ctk.CTkFrame(row, fg_color="transparent")
        txt_block.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=10)
        ctk.CTkLabel(
            txt_block, text=step_title,
            font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            txt_block, text=step_desc,
            font=ctk.CTkFont(size=11), text_color=MUTED,
            anchor="w", wraplength=440, justify="left",
        ).pack(anchor="w")

    ctk.CTkFrame(qs_card, height=8, fg_color="transparent").pack()

    # ── Two Ways to Install Card ───────────────────────────────────────────────
    inst_card = ctk.CTkFrame(sc, fg_color=SURFACE, corner_radius=10)
    inst_card.pack(fill="x", pady=(0, 12))
    _section_header(inst_card, "box-open", "Two Ways to Install Hecos")

    for icon_name, m_title, m_desc in INSTALL_METHODS:
        row = ctk.CTkFrame(inst_card, fg_color=CARD, corner_radius=8)
        row.pack(fill="x", padx=16, pady=(0, 6))
        ic = get_fa_icon(icon_name, size=14, color=ACCENT)
        if ic:
            ctk.CTkLabel(row, text="", image=ic, fg_color="transparent").pack(side="left", padx=(12, 8), pady=10)
        txt = ctk.CTkFrame(row, fg_color="transparent")
        txt.pack(side="left", fill="x", expand=True, padx=(0 if ic else 12, 12), pady=9)
        ctk.CTkLabel(txt, text=m_title, font=ctk.CTkFont(size=11, weight="bold"), text_color=TEXT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(txt, text=m_desc, font=ctk.CTkFont(size=10), text_color=MUTED, anchor="w", wraplength=450, justify="left").pack(anchor="w")

    ctk.CTkFrame(inst_card, height=8, fg_color="transparent").pack()

    # ── Online Documentation Card ──────────────────────────────────────────────
    doc_card = ctk.CTkFrame(sc, fg_color=SURFACE, corner_radius=10)
    doc_card.pack(fill="x", pady=(0, 12))
    _section_header(doc_card, "book-open", "Online Documentation")
    ctk.CTkLabel(
        doc_card,
        text="The official Hecos Wiki on GitHub — always up to date, available even if Hecos is not installed.",
        font=ctk.CTkFont(size=11), text_color=MUTED, wraplength=460, justify="left",
    ).pack(anchor="w", padx=16, pady=(0, 10))

    for link_label, link_desc, link_url in LINKS:
        link_row = ctk.CTkFrame(doc_card, fg_color=CARD, corner_radius=8)
        link_row.pack(fill="x", padx=16, pady=(0, 6))

        inner = ctk.CTkFrame(link_row, fg_color="transparent")
        inner.pack(side="left", fill="both", expand=True, padx=12, pady=8)
        ic = get_fa_icon("book-open", size=13, color=TEXT)
        ctk.CTkLabel(
            inner, text=f"  {link_label}" if ic else link_label, image=ic, compound="left",
            fg_color="transparent", font=ctk.CTkFont(size=12, weight="bold"), text_color=TEXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner, text=link_desc, fg_color="transparent",
            font=ctk.CTkFont(size=10), text_color=MUTED, anchor="w",
        ).pack(anchor="w")

        ctk.CTkButton(
            link_row, text="Open ↗", width=72,
            fg_color="transparent", text_color=ACCENT,
            hover_color=BORDER, corner_radius=6,
            font=ctk.CTkFont(size=11),
            command=lambda u=link_url: webbrowser.open(u),
        ).pack(side="right", padx=10)

    ctk.CTkFrame(doc_card, height=8, fg_color="transparent").pack()
