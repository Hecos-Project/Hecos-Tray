"""
tray/dashboard/tabs/update_maintenance.py
Environment Inspector and Uninstall/Cleanup sections extracted from tabs/update.py.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import threading

import customtkinter as ctk

from tray.config import _ROOT, _TRAY_DIR
from tray.dashboard.theme import ACCENT, BORDER, MUTED, RED, TEXT


def _get_python_info():
    """Returns a dict with python info for system, core, and tray environments."""
    results = {}

    # --- System Python ---
    sys_exe = ""
    for cmd in [["py", "-3", "--version"], ["python3", "--version"], ["python", "--version"]]:
        try:
            out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)).decode().strip()
            path_cmd = cmd[:-1] + ["-c", "import sys; print(sys.executable)"]
            sys_exe = subprocess.check_output(path_cmd, stderr=subprocess.STDOUT, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)).decode().strip()
            results["system"] = {"version": out, "path": sys_exe, "ok": True}
            break
        except Exception:
            continue
    if "system" not in results:
        results["system"] = {"version": "Not found", "path": "", "ok": False}

    # --- Core Python ---
    core_py = os.path.join(_ROOT, "python_env", "python.exe")
    core_venv = os.path.join(_ROOT, "venv", "Scripts", "python.exe")
    core_type = "Portable"
    if os.path.exists(core_py):
        core_exe = core_py
    elif os.path.exists(core_venv):
        core_exe = core_venv
        core_type = "Venv"
    else:
        core_exe = sys_exe if sys_exe else "python"
        core_type = "System Fallback"

    try:
        out = subprocess.check_output([core_exe, "--version"], stderr=subprocess.STDOUT, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)).decode().strip()
        results["core"] = {"version": out, "path": core_exe if core_exe != "python" else "", "ok": True, "type": core_type}
    except Exception as e:
        results["core"] = {"version": f"Not found \u2014 install Python or run Core Setup Wizard", "path": "", "ok": False, "type": core_type}

    # --- Tray Python ---
    tray_root_dir = os.path.abspath(os.path.join(_TRAY_DIR, ".."))
    tray_py = os.path.join(tray_root_dir, "python_env", "python.exe")
    tray_type = "Portable"
    if os.path.exists(tray_py):
        tray_exe = tray_py
    else:
        tray_exe = sys.executable
        tray_type = "System Fallback"
        
    try:
        out = subprocess.check_output([tray_exe, "--version"], stderr=subprocess.STDOUT, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)).decode().strip()
        results["tray"] = {"version": out, "path": tray_exe, "ok": True, "type": tray_type}
    except Exception as e:
        results["tray"] = {"version": f"Error: {e}", "path": tray_exe, "ok": False, "type": tray_type}

    return results


def _check_packages(python_exe, packages):
    result = {}
    for pkg in packages:
        try:
            out = subprocess.check_output(
                [python_exe, "-c", f"import importlib.metadata; print(importlib.metadata.version('{pkg}'))"],
                stderr=subprocess.DEVNULL, timeout=5, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
            ).decode().strip()
            result[pkg] = out
        except Exception:
            result[pkg] = None
    return result


def build_env_inspector_section(container, card_fn):
    _card = card_fn

    # ══════════════════════════════════════════════════════════════════════════
    # SECTION 4 — Environment Inspector
    # ══════════════════════════════════════════════════════════════════════════
    env_card = _card(container, "\U0001f50d  Environment Inspector")

    ctk.CTkLabel(
        env_card,
        text="Verifies the Python environments and key packages for each Hecos component.",
        font=ctk.CTkFont(size=11), text_color=MUTED
    ).pack(anchor="w", padx=16, pady=(0, 8))

    env_box = ctk.CTkTextbox(
        env_card, height=200, fg_color="#1e1e1e", text_color="#a3e4a3",
        font=ctk.CTkFont(family="Consolas", size=10), wrap="word"
    )
    env_box.pack(fill="x", padx=16, pady=(0, 8))
    env_box.configure(state="disabled")

    def _env_log(msg):
        def _do():
            env_box.configure(state="normal")
            env_box.insert("end", msg + "\n")
            env_box.see("end")
            env_box.configure(state="disabled")
        env_box.after(0, _do)

    def run_env_check():
        env_scan_btn.configure(state="disabled", text="Scanning\u2026")
        env_box.configure(state="normal")
        env_box.delete("1.0", "end")
        env_box.configure(state="disabled")

        def _task():
            info = _get_python_info()
            _env_log("\u2500\u2500\u2500 PYTHON ENVIRONMENTS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")

            sys_i = info["system"]
            _env_log(f"{'✅' if sys_i['ok'] else '❌'} System Python: {sys_i['version']}")
            if sys_i["path"]:
                _env_log(f"   Path: {sys_i['path']}")

            core_i = info["core"]
            core_status = '✅' if core_i['ok'] else '❌'
            _env_log(f"{core_status} Core  Python:  [{core_i.get('type', 'Unknown')}] {core_i['version']}")
            if core_i["path"]:
                _env_log(f"   Path: {core_i['path']}")
                pkgs = _check_packages(core_i["path"], ["flask", "dotenv", "pydantic", "litellm", "yaml"])
                ok_p = [f"{k} ({v})" for k, v in pkgs.items() if v]
                miss = [k for k, v in pkgs.items() if not v]
                if ok_p:   _env_log(f"   Packages: {', '.join(ok_p)}")
                if miss:   _env_log(f"   \u26a0 Missing: {', '.join(miss)}")

            tray_i = info["tray"]
            tray_status = '✅' if tray_i['ok'] else '❌'
            _env_log(f"{tray_status} Tray  Python:  [{tray_i.get('type', 'Unknown')}] {tray_i['version']}")
            if tray_i["path"]:
                _env_log(f"   Path: {tray_i['path']}")
                pkgs = _check_packages(tray_i["path"], ["pystray", "PIL", "customtkinter", "psutil", "tomli_w"])
                ok_p = [f"{k} ({v})" for k, v in pkgs.items() if v]
                miss = [k for k, v in pkgs.items() if not v]
                if ok_p:   _env_log(f"   Packages: {', '.join(ok_p)}")
                if miss:   _env_log(f"   \u26a0 Missing: {', '.join(miss)}")

            _env_log("\u2500\u2500\u2500 DISK PATHS \u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500\u2500")
            _env_log(f"Core root: {_ROOT}  {'✅' if os.path.isdir(_ROOT) else '❌ Not found'}")
            tray_rp = os.path.abspath(os.path.join(_TRAY_DIR, ".."))
            _env_log(f"Tray root: {tray_rp}  {'✅' if os.path.isdir(tray_rp) else '❌ Not found'}")
            _env_log("\u2500" * 50)
            _env_log("Scan complete.")
            
            def _reset_btn():
                env_scan_btn.configure(state="normal", text="\U0001f50d  Scan Environment")
            env_scan_btn.after(0, _reset_btn)

        threading.Thread(target=_task, daemon=True).start()

    env_scan_btn = ctk.CTkButton(
        env_card, text="\U0001f50d  Scan Environment",
        fg_color=BORDER, text_color=TEXT, hover_color=ACCENT,
        height=32, corner_radius=8, command=run_env_check
    )
    env_scan_btn.pack(anchor="e", padx=16, pady=(0, 14))


def build_uninstall_section(container, card_fn, core_ok: bool = False):
    _card = card_fn

    # ══════════════════════════════════════════════════════════════════════════
    # SECTION 5 — Uninstall & Cleanup
    # ══════════════════════════════════════════════════════════════════════════
    uni_card = _card(container, "\U0001f5d1  Uninstall & Cleanup")

    uni_info_frame = ctk.CTkFrame(uni_card, fg_color="transparent")
    uni_info_frame.pack(fill="x", padx=16, pady=(0, 8))
    ctk.CTkLabel(
        uni_info_frame,
        text="Permanently remove Hecos from your system.\nThe selected components will be uninstalled while you watch.",
        font=ctk.CTkFont(size=11), text_color=MUTED, justify="left"
    ).pack(anchor="w", pady=(0, 10))

    uni_buttons = ctk.CTkFrame(uni_info_frame, fg_color="transparent")
    uni_buttons.pack(anchor="e")

    log_box = ctk.CTkTextbox(
        uni_card, height=180, fg_color="#1e1e1e", text_color="#a3a3a3",
        font=ctk.CTkFont(family="Consolas", size=10), wrap="word"
    )

    _TRAY_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
    _TERMINATOR_SRC = os.path.normpath(os.path.join(_TRAY_PKG_DIR, "..", "..", "uninstall_terminator.py"))

    def _append_log(text):
        log_box.insert("end", text)
        log_box.see("end")

    def _suicide_and_quit():
        _append_log("\n[!] Tray self-destruct initiated. Closing in 3 seconds...\n")
        log_box.update()

        # __file__ is: C:\Hecos-Tray\tray\dashboard\tabs\update.py
        # So 3 levels up -> C:\Hecos-Tray
        tray_root = os.path.abspath(os.path.join(_TRAY_PKG_DIR, "..", "..", ".."))
        _append_log(f"[i] Will delete: {tray_root}\n")
        log_box.update()

        tmp_dir = tempfile.gettempdir()
        bat_path = os.path.join(tmp_dir, "hecos_suicide.bat")
        with open(bat_path, "w") as f:
            f.write(
                f"@echo off\r\n"
                f"setlocal enabledelayedexpansion\r\n"
                f"rem Wait for the Python process to fully exit\r\n"
                f"timeout /t 6 /nobreak >nul\r\n"
                f"rem Retry loop: try up to 5 times with 2s gaps\r\n"
                f"set RETRIES=5\r\n"
                f":RETRY\r\n"
                f"rmdir /s /q \"{tray_root}\" >nul 2>&1\r\n"
                f"if exist \"{tray_root}\" (\r\n"
                f"    if !RETRIES! GTR 0 (\r\n"
                f"        set /a RETRIES-=1\r\n"
                f"        timeout /t 2 /nobreak >nul\r\n"
                f"        goto RETRY\r\n"
                f"    )\r\n"
                f")\r\n"
                f"del \"%~f0\" >nul 2>&1\r\n"
            )

        try:
            subprocess.Popen(
                ["cmd.exe", "/c", bat_path],
                creationflags=subprocess.DETACHED_PROCESS,
                close_fds=True,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            _append_log(f"[!] Could not launch cleanup script: {e}\n")

        import time
        time.sleep(3)
        try:
            os._exit(0)
        except Exception:
            pass

        # Fallback: if still running, tell the user to close manually
        log_box.after(0, lambda: _append_log(
            "\n[!] Window did not close automatically.\n"
            "    You can safely close this window manually.\n"
            "    The cleanup will continue in the background.\n"
        ))

    def _run_terminator_thread(mode, dest):
        try:
            exe_cmd = sys.executable
            if exe_cmd.lower().endswith("pythonw.exe"):
                exe_cmd = exe_cmd[:-len("pythonw.exe")] + "python.exe"

            from tray.config import _ROOT, _TRAY_DIR as core_root, _TRAY_ROOT as tray_root
            proc = subprocess.Popen(
                [
                    exe_cmd, dest,
                    "--mode", mode,
                    "--wait", "4",
                    "--skip-tray-delete",
                    "--core-dir", core_root,
                    "--tray-dir", tray_root,
                ],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            )
            for line in proc.stdout:
                log_box.after(0, _append_log, line)
            proc.wait()

            if proc.returncode == 0:
                log_box.after(0, _append_log, "\n✅ Phase 1 Cleanup Complete.\n")
                if mode in ("full", "tray"):
                    threading.Thread(target=_suicide_and_quit, daemon=True).start()
                else:
                    log_box.after(0, _append_log, "\n[!] Core has been removed. The Tray is still installed.\n    You may safely close this window.")
            else:
                log_box.after(0, _append_log, f"\n❌ Terminator exited with error code {proc.returncode}\n")
        except Exception as e:
            log_box.after(0, _append_log, f"\n❌ Error launching terminator: {e}\n")

    def _launch_live_terminator(mode):
        try:
            uni_buttons.pack_forget()
            uni_info_frame.pack_forget()
            confirm_btn.pack_forget()
            log_box.pack(fill="x", padx=16, pady=(10, 14))
            _append_log(f"Initializing {mode.upper()} wipe...\n")
            
            # CRITICAL: Stop Hecos Core backend BEFORE wipe to release file locks!
            try:
                from tray.orchestrator import stop_hecos
                _append_log("Stopping background processes...\n")
                stop_hecos()
            except Exception as e:
                _append_log(f"⚠ Could not stop Hecos processes: {e}\n")

            dest = os.path.join(tempfile.gettempdir(), "hecos_uninstall_terminator.py")
            shutil.copy2(_TERMINATOR_SRC, dest)
            threading.Thread(target=_run_terminator_thread, args=(mode, dest), daemon=True).start()
        except Exception as e:
            _append_log(f"⚠ Failed to initialize: {e}\n")

    def _confirm_and_run(mode, label):
        for btn in _uninstall_buttons:
            btn.configure(state="disabled")
        confirm_btn.pack(fill="x", padx=16, pady=(4, 14))
        confirm_btn.configure(state="normal", text=f"CONFIRM: {label}", command=lambda: _launch_live_terminator(mode))

    _uninstall_buttons = []
    uni_cfg = dict(height=28, width=80, corner_radius=8, font=ctk.CTkFont(size=11))

    b1 = ctk.CTkButton(
        uni_buttons, text="Remove Core",
        fg_color=BORDER, text_color=TEXT if core_ok else MUTED,
        hover_color="#8b5cf6",
        state="normal" if core_ok else "disabled",
        command=lambda: _confirm_and_run("core", "Remove Core"), **uni_cfg
    )
    b1.pack(side="left", padx=(0, 6))

    b2 = ctk.CTkButton(
        uni_buttons, text="Remove Tray",
        fg_color=BORDER, text_color=TEXT, hover_color="#f97316",
        command=lambda: _confirm_and_run("tray", "Remove Tray"), **uni_cfg
    )
    b2.pack(side="left", padx=(0, 6))

    b3 = ctk.CTkButton(
        uni_buttons, text="Full Wipe",
        fg_color="transparent", border_width=1, border_color=RED,
        text_color=RED, hover_color="#3a1a1a",
        command=lambda: _confirm_and_run("full", "Full Wipe"), **uni_cfg
    )
    b3.pack(side="left")
    _uninstall_buttons.extend([b1, b2, b3])

    confirm_btn = ctk.CTkButton(
        uni_card, text="", state="disabled",
        fg_color=RED, hover_color="#7f1d1d", text_color="white",
        height=32, corner_radius=8, font=ctk.CTkFont(size=11, weight="bold")
    )
