"""
tray/process_utils.py
Process inspection, termination, and launch helpers for Ollama, Hecos, and SwarmUI.
"""
import os
import sys
from tray.config import _ROOT

# ── Ollama Process Utilities ──────────────────────────────────────────────────

_OLLAMA_PROCESS_NAMES = {"ollama.exe", "ollama_llama_server.exe", "ollama app.exe", "llama-server.exe", "llama-server"}
_PROC_CACHE = {}


def _get_cached_proc(proc):
    """Return a cached psutil.Process for matched PIDs so cpu_percent(interval=None) stays accurate and fast."""
    try:
        pid = proc.pid
        ctime = proc.create_time()
        cached = _PROC_CACHE.get(pid)
        if cached is not None and getattr(cached, "_hecos_ctime", None) == ctime:
            return cached
        proc._hecos_ctime = ctime
        _PROC_CACHE[pid] = proc
        if len(_PROC_CACHE) > 64:
            for old_pid in list(_PROC_CACHE.keys()):
                if old_pid != pid and not _PROC_CACHE[old_pid].is_running():
                    _PROC_CACHE.pop(old_pid, None)
    except Exception:
        pass
    return proc


def _is_ollama_proc(proc) -> bool:
    """Returns True if proc belongs to Ollama (verifying path/cmdline for llama-server)."""
    try:
        name_lower = (proc.info.get('name') or '').lower()
        if name_lower in {"ollama.exe", "ollama_llama_server.exe", "ollama app.exe", "ollama"}:
            return True
        if name_lower in {"llama-server.exe", "llama-server"}:
            exe_l = ""
            cmd_l = ""
            try:
                exe_l = (proc.exe() or "").lower()
            except Exception:
                pass
            try:
                cmd_l = " ".join(proc.cmdline() or []).lower()
            except Exception:
                pass
            return ("ollama" in exe_l) or (".ollama" in cmd_l)
    except Exception:
        pass
    return False


def get_ollama_processes():
    """Returns a list of dicts describing running Ollama-related processes.
    Each dict: {pid, name, type, vram_mb, cpu_percent, status}
    type is one of: 'Ollama Server' | 'Ollama GPU Runner' | 'Ollama App'
    """
    try:
        import psutil
    except ImportError:
        return []

    matched = []
    has_runner = False
    # Iterate only pid+name first (~1ms on Windows vs ~1.9s when fetching status/cpu_percent for all processes).
    for proc in psutil.process_iter(['pid', 'name']):
        try:
            name_lower = (proc.info.get('name') or '').lower()
            if name_lower not in _OLLAMA_PROCESS_NAMES:
                continue
            if not _is_ollama_proc(proc):
                continue
            is_runner = ('llama_server' in name_lower or 'llama-server' in name_lower)
            if is_runner:
                has_runner = True
            matched.append((proc, name_lower, is_runner))
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not matched:
        return []

    # Query /api/ps for loaded model & GPU VRAM residency only when a runner is present
    loaded_vram_mb = 0
    loaded_model_short = ""
    if has_runner:
        try:
            import json, urllib.request
            req = urllib.request.Request("http://127.0.0.1:11434/api/ps", method="GET")
            with urllib.request.urlopen(req, timeout=0.4) as resp:
                ps_data = json.loads(resp.read().decode("utf-8", errors="replace"))
                models = ps_data.get("models") or []
                if models:
                    loaded_vram_mb = sum(round((m.get("size_vram") or 0) / (1024 * 1024)) for m in models)
                    mname = (models[0].get("name") or "").split("/")[-1]
                    loaded_model_short = mname[:24]
        except Exception:
            pass

    results = []
    for proc, name_lower, is_runner in matched:
        try:
            cproc = _get_cached_proc(proc)
            if is_runner:
                p_type = f"GPU Runner ({loaded_model_short})" if loaded_model_short else 'Ollama GPU Runner'
            elif 'ollama app' in name_lower:
                p_type = 'Ollama App (GUI)'
            else:
                p_type = 'Ollama Server'

            vram_mb = 0
            try:
                mem = cproc.memory_info()
                rss_mb = round(mem.rss / (1024 * 1024))
                vram_mb = loaded_vram_mb if (is_runner and loaded_vram_mb > 0 and rss_mb > 50) else rss_mb
            except Exception:
                pass

            try:
                cpu_pct = round(cproc.cpu_percent(interval=None) or 0.0, 1)
            except Exception:
                cpu_pct = 0.0

            try:
                st = cproc.status()
            except Exception:
                st = 'unknown'

            results.append({
                'pid':         proc.info['pid'],
                'name':        proc.info.get('name', ''),
                'type':        p_type,
                'vram_mb':     vram_mb,
                'cpu_percent': cpu_pct,
                'status':      st,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return results


def is_ollama_api_responding(url: str = "http://127.0.0.1:11434", timeout: float = 1.0) -> bool:
    """Returns True if Ollama's HTTP API is actually responding (model can accept requests)."""
    try:
        import urllib.request
        req = urllib.request.Request(f"{url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def kill_ollama_processes():
    """Kills all Ollama-related processes cleanly (including modern 'llama-server.exe' GPU runners).
    First asks Ollama API to unload loaded models (keep_alive=0), then terminates processes via psutil.
    Returns number of processes killed.
    """
    import subprocess, sys, json, urllib.request
    killed = 0

    # 0. Best-effort graceful VRAM unload before killing processes
    try:
        req = urllib.request.Request("http://127.0.0.1:11434/api/ps", method="GET")
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            ps_data = json.loads(resp.read().decode("utf-8", errors="replace"))
        for m in ps_data.get("models", []):
            mname = m.get("name")
            if mname:
                body = json.dumps({"model": mname, "prompt": "", "keep_alive": 0, "stream": False}).encode("utf-8")
                ureq = urllib.request.Request(
                    "http://127.0.0.1:11434/api/generate",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(ureq, timeout=4) as _:
                    pass
    except Exception:
        pass

    # 1. Pure Python termination via psutil (completely silent on all platforms)
    try:
        import psutil
        to_wait = []
        for proc in psutil.process_iter(['pid', 'name']):
            if (proc.info.get('name') or '').lower() in _OLLAMA_PROCESS_NAMES and _is_ollama_proc(proc):
                try:
                    proc.kill()
                    to_wait.append(proc)
                    killed += 1
                except Exception:
                    pass
        if to_wait:
            psutil.wait_procs(to_wait, timeout=3)
    except Exception:
        pass

    # 2. Windows fallback if psutil was not available
    if sys.platform == 'win32' and killed == 0:
        for exe in ('ollama.exe', 'ollama_llama_server.exe', 'ollama app.exe'):
            try:
                result = subprocess.run(
                    ['taskkill', '/F', '/T', '/IM', exe],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5,
                    creationflags=subprocess.CREATE_NO_WINDOW
                )
                if result.returncode == 0:
                    killed += 1
            except Exception:
                pass

    return killed


def get_hecos_processes():
    import os
    try:
        import psutil
    except ImportError:
        return []
        
    hecos_procs = []
    my_pid = os.getpid()
    
    for proc in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            pid = proc.info['pid']
            if pid == my_pid:
                continue
                
            name = proc.info.get('name', '').lower()
            cmdline = proc.info.get('cmdline') or []
            cmd_str = " ".join(cmdline).lower()
            
            p_type = None
            
            if "pyrefly" in name or "antigravity" in cmd_str:
                continue

            if not ("python" in name or "piper" in name or "hecos" in name):
                continue
                
            if "piper" in name:
                p_type = "Piper TTS"
            elif "fish_speech_server" in cmd_str:
                p_type = "Fish Speech TTS"
            elif "hecos.core.daemon" in cmd_str:
                p_type = "Hecos Daemon"
            elif "monitor.py" in cmd_str:
                p_type = "Monitor"
            elif "hecos.app.main" in cmd_str or "hecos_core" in name or ("main.py" in cmd_str and "hecos" in cmd_str):
                p_type = "Hecos Core"
            elif "web_ui.server" in cmd_str or "hecos_web" in name:
                p_type = "Web Server"
            elif "tray" in cmd_str or "hecos_tray" in name:
                p_type = "Hecos Tray"
            elif "hecos_sdk.runner" in cmd_str or "hecos_module_" in name:
                p_type = "HPM Subprocess"
            elif "python" in name or "hecos" in name:
                if "hecos" in name or "hecos" in cmd_str:
                    p_type = "Hecos (Generic)"
                else:
                    continue

            if p_type:
                hecos_procs.append({
                    "pid": pid,
                    "type": p_type,
                    "cmd": " ".join(cmdline) or name
                })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    # Also surface in-process TTS neural engines (Kokoro-82M / XTTSv2) loaded inside Web Server RAM/VRAM
    try:
        tts_data = _tts_loopback_request("/api/audio/engines/status", method="GET", timeout=2.2)
        if isinstance(tts_data, dict) and tts_data.get("ok"):
            for ek, label in (("kokoro", "Kokoro TTS (RAM)"), ("xtts2", "XTTSv2 TTS (RAM)")):
                st = (tts_data.get("engines") or {}).get(ek) or {}
                if st.get("mode") == "in-process" and st.get("status") == "online":
                    parts = ["In-Memory in Web Server"]
                    if st.get("device") and st.get("device") != "—":
                        parts.append(str(st["device"]))
                    ram = float(st.get("ram_mb") or 0.0)
                    vram = float(st.get("vram_mb") or 0.0)
                    if ram > 0:
                        parts.append(f"{ram:.0f}MB RAM")
                    if vram > 0:
                        parts.append(f"{vram:.0f}MB VRAM")
                    hecos_procs.append({
                        "pid": st.get("pid") or "in-mem",
                        "type": label,
                        "cmd": f"[{' · '.join(parts)}] {st.get('model') or st.get('label') or ek}",
                        "virtual": True,
                    })
    except Exception:
        pass

    return hecos_procs

def kill_all_hecos_processes():
    try:
        import psutil
    except ImportError:
        return 0
        
    procs = get_hecos_processes()
    killed = 0
    for p in procs:
        if p['type'] == "Hecos Tray" or p.get("virtual"):
            continue
        try:
            psutil.Process(p['pid']).kill()
            killed += 1
        except: pass
    return killed

def kill_duplicate_hecos_processes():
    try:
        import psutil
    except ImportError:
        return 0
        
    procs = [p for p in get_hecos_processes() if not p.get("virtual")]
    counts = {}
    for p in procs:
        counts[p['cmd']] = counts.get(p['cmd'], 0) + 1
        
    killed = 0
    for p in procs:
        if p['type'] == "Hecos Tray":
            continue
        if counts[p['cmd']] > 1:
            try:
                psutil.Process(p['pid']).kill()
                counts[p['cmd']] -= 1
                killed += 1
            except: pass
    return killed


# ── SwarmUI helpers ────────────────────────────────────────────────────────────

_SWARMUI_PROCESS_NAMES = {"swarmui", "swarmui.exe", "dotnet", "dotnet.exe"}


def _is_swarmui_proc(proc) -> bool:
    """Return True if the process looks like a SwarmUI or SwarmUI dotnet process."""
    try:
        name_lower = (proc.info.get("name") or "").lower()
        if "swarmui" in name_lower:
            return True
        if "dotnet" in name_lower:
            cmdline = " ".join(proc.cmdline()).lower()
            return "swarmui" in cmdline
    except Exception:
        pass
    return False


def get_swarmui_processes() -> list:
    """Return a list of dicts describing active SwarmUI / dotnet-SwarmUI processes."""
    import psutil
    results = []
    # Iterate only pid+name first (~1ms on Windows vs ~0.7s when querying status/cpu_percent for all processes).
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name_lower = (proc.info.get("name") or "").lower()
            if not any(n in name_lower for n in ("swarmui", "dotnet")):
                continue
            if not _is_swarmui_proc(proc):
                continue
            cproc = _get_cached_proc(proc)
            p_type = "SwarmUI.exe" if "swarmui" in name_lower else "SwarmUI (dotnet)"
            ram_mb = 0
            try:
                ram_mb = round(cproc.memory_info().rss / (1024 * 1024))
            except Exception:
                pass
            try:
                cpu_pct = round(cproc.cpu_percent(interval=None) or 0.0, 1)
            except Exception:
                cpu_pct = 0.0
            try:
                st = cproc.status()
            except Exception:
                st = "unknown"
            results.append({
                "pid":         proc.info["pid"],
                "name":        proc.info.get("name", ""),
                "type":        p_type,
                "ram_mb":      ram_mb,
                "cpu_percent": cpu_pct,
                "status":      st,
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    return results


def is_swarmui_api_responding(url: str = "http://127.0.0.1:7801", timeout: float = 1.0) -> bool:
    """Return True if SwarmUI's HTTP API is responding."""
    import urllib.request
    import urllib.error
    try:
        req = urllib.request.Request(f"{url}/API/GetNewSession", method="POST",
                                     data=b"{}", headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status < 500
    except urllib.error.HTTPError as he:
        return he.code < 500
    except (urllib.error.URLError, TimeoutError, OSError):
        return False
    except Exception:
        pass
    # Fallback: simple TCP connect only when HTTP parsing failed after TCP handshake
    try:
        import socket
        host = url.split("//")[-1].split(":")[0]
        port_str = url.split(":")[-1].split("/")[0]
        port = int(port_str) if port_str.isdigit() else 7801
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def kill_swarmui_processes() -> int:
    """
    Kill all SwarmUI-related processes.
    Returns the number of processes killed.
    """
    import psutil
    killed = 0
    to_wait = []

    for proc in psutil.process_iter(["pid", "name"]):
        if not _is_swarmui_proc(proc):
            continue
        try:
            proc.terminate()
            to_wait.append(proc)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    import time
    deadline = time.monotonic() + 4.0
    for proc in to_wait:
        try:
            remaining = max(0.1, deadline - time.monotonic())
            proc.wait(timeout=remaining)
            killed += 1
        except (psutil.TimeoutExpired, psutil.NoSuchProcess):
            try:
                proc.kill()
                killed += 1
            except Exception:
                pass

    # Windows fallback: taskkill by image name
    if sys.platform == "win32":
        try:
            subprocess.call(
                ["taskkill", "/F", "/IM", "SwarmUI.exe"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        except Exception:
            pass

    return killed


def start_swarmui() -> tuple:
    """
    Try to launch SwarmUI from the Hecos image_gen config or auto-discovered path.
    Returns (ok: bool, message: str).
    """
    from tray.config import _ROOT as _hecos_root
    if _hecos_root not in sys.path:
        sys.path.insert(0, _hecos_root)
    try:
        from hecos.hpm.image_gen.plugin.local.launcher import SwarmUILauncher
        launcher = SwarmUILauncher.get_instance()
        try:
            from hecos.hpm.image_gen.igen_config.config_manager import get_image_gen_config
            local_cfg = get_image_gen_config().get("local", {})
        except Exception:
            local_cfg = {}
        ok, code, msg = launcher.ensure_running(local_cfg, force_start=True)
        return ok, msg
    except Exception as exc:
        return False, f"Could not import Hecos image_gen launcher: {exc}"
