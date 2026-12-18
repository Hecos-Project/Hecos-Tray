"""
tray/tts_control_utils.py
Loopback status and lifecycle helpers for Tray TTS Engines (Piper, Kokoro, XTTS, Fish).
"""
import os

from tray.config import _ROOT

# ── TTS Engines Loopback & Process Utilities ─────────────────────────────────

def _read_tts_control_endpoint():
    """Reads loopback control URL and token from hecos/data/run/tts_control.json."""
    import json
    from tray.config import get_webui_config
    ctrl_file = os.path.join(_ROOT, "hecos", "data", "run", "tts_control.json")
    port = 7070
    scheme = "http"
    token = ""
    try:
        wcfg = get_webui_config()
        port = int(wcfg.get("port", 7070))
        if wcfg.get("https_enabled"):
            scheme = "https"
    except Exception:
        pass
    try:
        if os.path.isfile(ctrl_file):
            with open(ctrl_file, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
            token = str(data.get("token") or "")
            if data.get("port"):
                port = int(data["port"])
            if data.get("scheme") in ("http", "https"):
                scheme = data["scheme"]
    except Exception:
        pass
    return f"{scheme}://127.0.0.1:{port}", token


def _tts_loopback_request(path: str, method: str = "GET", payload: dict = None, timeout: float = 2.5):
    import json
    import ssl
    import urllib.request
    base_url, token = _read_tts_control_endpoint()
    url = f"{base_url}{path}"
    headers = {"Accept": "application/json"}
    if token:
        headers["X-Hecos-Local-Token"] = token
    body = None
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    ctx = ssl._create_unverified_context() if url.startswith("https://") else None
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_tts_engines_status() -> dict:
    """
    Queries Hecos Core for live TTS engine runtime status (Piper, Kokoro, XTTSv2, Fish Speech).
    Falls back to local psutil process inspection + audio.yaml when Core is offline.
    """
    try:
        data = _tts_loopback_request("/api/audio/engines/status", method="GET", timeout=2.0)
        if isinstance(data, dict) and data.get("ok") and "engines" in data:
            data["core_online"] = True
            return data
    except Exception:
        pass

    # Offline fallback: inspect audio.yaml + lingering daemon processes via psutil
    active = "piper"
    cfg = {}
    try:
        import yaml
        audio_yaml = os.path.join(_ROOT, "hecos", "config", "data", "audio.yaml")
        if os.path.isfile(audio_yaml):
            with open(audio_yaml, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            active = str(cfg.get("active_engine") or "piper").lower()
            if active == "fish":
                active = "fish_speech"
    except Exception:
        pass

    piper_pid, piper_ram = None, 0.0
    fish_pid, fish_ram = None, 0.0
    try:
        import psutil
        for proc in psutil.process_iter(["pid", "name", "cmdline"]):
            try:
                nm = (proc.info.get("name") or "").lower()
                cmd = " ".join(proc.info.get("cmdline") or []).lower()
                if "piper" in nm and "--json-input" in cmd:
                    piper_pid = proc.info["pid"]
                    piper_ram = round(proc.memory_info().rss / (1024 * 1024), 1)
                elif "fish_speech_server.py" in cmd:
                    fish_pid = proc.info["pid"]
                    fish_ram = round(proc.memory_info().rss / (1024 * 1024), 1)
            except Exception:
                continue
    except Exception:
        pass

    return {
        "ok": True,
        "core_online": False,
        "active_engine": active,
        "engines": {
            "piper": {
                "engine": "piper", "label": "Piper TTS",
                "status": "online" if piper_pid else "offline",
                "loaded": bool(piper_pid), "mode": "daemon",
                "pid": piper_pid, "ram_mb": piper_ram, "vram_mb": 0.0,
                "device": "CPU (ONNX)", "active": active == "piper", "fallback": True,
                "autostart": bool(cfg.get("piper_autostart", True)),
            },
            "kokoro": {
                "engine": "kokoro", "label": "Kokoro-82M",
                "status": "offline", "loaded": False, "mode": "in-process",
                "pid": None, "ram_mb": 0.0, "vram_mb": 0.0,
                "device": "—", "active": active == "kokoro", "fallback": False,
                "autostart": bool((cfg.get("kokoro") or {}).get("autostart", True)),
            },
            "xtts2": {
                "engine": "xtts2", "label": "Coqui XTTSv2",
                "status": "offline", "loaded": False, "mode": "in-process",
                "pid": None, "ram_mb": 0.0, "vram_mb": 0.0,
                "device": "—", "active": active == "xtts2", "fallback": False,
                "autostart": bool((cfg.get("xtts") or {}).get("autostart", True)),
            },
            "fish_speech": {
                "engine": "fish_speech", "label": "Fish Speech S2",
                "status": "online" if fish_pid else "offline",
                "loaded": bool(fish_pid), "mode": "daemon",
                "pid": fish_pid, "ram_mb": fish_ram, "vram_mb": 0.0,
                "device": "CUDA" if fish_pid else "—", "active": active == "fish_speech", "fallback": False,
                "autostart": bool((cfg.get("fish_speech") or {}).get("autostart", True)),
            },
        },
    }


def control_tts_engine(engine: str, action: str):
    """
    Sends a runtime lifecycle action ('start', 'stop', 'restart') to Hecos Core.
    When Core is offline, supports 'stop' to kill lingering Piper / Fish Speech daemons.
    """
    try:
        data = _tts_loopback_request(
            f"/api/audio/engines/{engine}/action",
            method="POST",
            payload={"action": action},
            timeout=15.0,
        )
        if isinstance(data, dict):
            ok = bool(data.get("ok"))
            msg = data.get("message") or data.get("error") or ("Completed." if ok else "Action failed.")
            return ok, str(msg)
    except Exception:
        pass

    # Core is offline — allow killing orphan subprocess daemons directly
    if action in ("stop", "unload"):
        killed = 0
        try:
            import psutil
            for proc in psutil.process_iter(["pid", "name", "cmdline"]):
                try:
                    nm = (proc.info.get("name") or "").lower()
                    cmd = " ".join(proc.info.get("cmdline") or []).lower()
                    match_piper = engine in ("piper", "all") and "piper" in nm and "--json-input" in cmd
                    match_fish = engine in ("fish_speech", "all") and "fish_speech_server.py" in cmd
                    if match_piper or match_fish:
                        for ch in proc.children(recursive=True):
                            try:
                                ch.kill()
                            except Exception:
                                pass
                        proc.kill()
                        killed += 1
                except Exception:
                    continue
        except Exception as ex:
            return False, f"Core offline; process cleanup error: {ex}"
        if killed:
            return True, f"Core offline — terminated {killed} lingering TTS daemon process(es)."
        return True, "Core is offline — no lingering TTS processes were running."

    return False, "Hecos Core is offline. Start Hecos Core first to load TTS engines."
