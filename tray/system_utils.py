import sys
import subprocess
import os
import shutil
from tray.config import VERSION_FILE, _ROOT

# Global list of Popen objects for tracked console windows
_managed_consoles = []

def play_beep(freq: int, duration_ms: int):
    """Universal cross-platform audio helper for system beeps/cues (respects stealth setting)."""
    try:
        from tray.config import load_settings
        if not load_settings().get("enable_beep_sounds", True):
            return
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            import winsound
            winsound.Beep(int(freq), int(duration_ms))
        except Exception:
            pass
    else:
        try:
            subprocess.run(["beep", "-f", str(freq), "-l", str(duration_ms)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            print('\a', end='', flush=True)

def get_version():
    # Try tray-specific version first (hecos/tray/version)
    _this_dir = os.path.dirname(os.path.abspath(__file__))
    _tray_ver_file = os.path.join(_this_dir, "version")
    try:
        with open(_tray_ver_file, "r", encoding="utf-8-sig") as f:
            v = f.read().strip()
            if v:
                return v
    except Exception:
        pass
    # Fallback: read from hecos/core/version
    try:
        with open(VERSION_FILE, "r", encoding="utf-8-sig") as f:
            return f.read().strip()
    except Exception:
        return "1.0.1"

def launch_console(script_path: str):
    """Launches a script in a new tracked console window."""
    global _managed_consoles
    _managed_consoles = [p for p in _managed_consoles if p.poll() is None]
    try:
        if sys.platform == "win32":
            p = subprocess.Popen(
                ["cmd.exe", "/c", script_path],
                creationflags=0x00000010,  # CREATE_NEW_CONSOLE
                cwd=_ROOT
            )
            _managed_consoles.append(p)
        else:
            p = subprocess.Popen(["x-terminal-emulator", "-e", script_path], cwd=_ROOT)
            _managed_consoles.append(p)
    except Exception as e:
        print(f"[TRAY] Failed to launch console: {e}")

def terminate_consoles():
    """Closes all console windows tracked by the Tray App."""
    global _managed_consoles
    for p in _managed_consoles:
        if p.poll() is None:
            try:
                p.terminate()
            except Exception:
                pass
    _managed_consoles = []

def get_named_executable(name: str, base_exe: str = None) -> str:
    if base_exe is None:
        base_exe = sys.executable
    if not name.lower().endswith(".exe"):
        name += ".exe"
    base_dir = os.path.dirname(base_exe)
    target_path = os.path.join(base_dir, name)
    if os.path.exists(target_path):
        return target_path
    try:
        shutil.copy2(base_exe, target_path)
        return target_path
    except Exception:
        return base_exe

# Backwards-compatible re-exports from extracted subsystem modules
from tray.os_startup import set_os_startup  # noqa: E402,F401
from tray.process_utils import (  # noqa: E402,F401
    _OLLAMA_PROCESS_NAMES,
    _PROC_CACHE,
    _SWARMUI_PROCESS_NAMES,
    _get_cached_proc,
    _is_ollama_proc,
    _is_swarmui_proc,
    get_hecos_processes,
    get_ollama_processes,
    get_swarmui_processes,
    is_ollama_api_responding,
    is_swarmui_api_responding,
    kill_all_hecos_processes,
    kill_duplicate_hecos_processes,
    kill_ollama_processes,
    kill_swarmui_processes,
    start_swarmui,
)
from tray.tts_control_utils import (  # noqa: E402,F401
    _read_tts_control_endpoint,
    _tts_loopback_request,
    control_tts_engine,
    get_tts_engines_status,
)
from tray.stt_control_utils import (  # noqa: E402,F401
    control_stt_engine,
    get_stt_engine_status,
)
