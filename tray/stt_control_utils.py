"""
tray/stt_control_utils.py
Loopback status and lifecycle helpers for Tray Whisper Local / Cloud STT Engine.
"""
import os

from tray.config import _ROOT
from tray.tts_control_utils import _tts_loopback_request


def _normalize_stt_payload(raw: dict) -> dict:
    w = raw.get("whisper") or {}
    loaded = bool(w.get("loaded"))
    spec = w.get("loaded_spec") or {}
    active_engine = str(raw.get("active_engine") or "whisper_local").strip().lower()
    downloading = bool(raw.get("downloading"))
    task = raw.get("task") or {}
    pct = float(task.get("percent") or 0.0) if isinstance(task, dict) else 0.0
    model_size = str(spec.get("model_size") or w.get("model_size") or "small").strip()
    backend = str(spec.get("backend") or (
        "faster_whisper" if w.get("faster_whisper_installed") else (
            "transformers" if w.get("transformers_installed") else "auto"
        )
    ))
    device = str(spec.get("device") or ("CUDA" if w.get("cuda_available") else "CPU")).upper()
    compute_type = str(spec.get("compute_type") or "")

    if active_engine == "google":
        state = "cloud"
    elif downloading:
        state = "downloading"
    elif loaded:
        state = "online"
    else:
        state = "offline"

    return {
        "ok": True,
        "core_online": True,
        "active_engine": active_engine,
        "status": state,
        "loaded": loaded,
        "downloading": downloading,
        "progress_pct": round(pct, 1),
        "model_size": model_size,
        "model_cached": bool(w.get("model_cached")),
        "backend": backend,
        "device": device,
        "compute_type": compute_type,
        "autostart": bool(raw.get("autostart", True)),
        "cloud_allowed": bool(raw.get("cloud_allowed", False)),
    }


def get_stt_engine_status() -> dict:
    """
    Queries Hecos Core for live Whisper STT runtime status.
    Falls back to inspecting hecos/config/data/audio.yaml when Core is offline.
    """
    try:
        data = _tts_loopback_request("/api/audio/stt-status", method="GET", timeout=2.0)
        if isinstance(data, dict) and data.get("ok"):
            return _normalize_stt_payload(data)
    except Exception:
        pass

    active_engine = "whisper_local"
    wcfg = {}
    try:
        import yaml
        audio_yaml = os.path.join(_ROOT, "hecos", "config", "data", "audio.yaml")
        if os.path.isfile(audio_yaml):
            with open(audio_yaml, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            active_engine = str(cfg.get("stt_engine") or "whisper_local").strip().lower()
            wcfg = cfg.get("stt_whisper") if isinstance(cfg.get("stt_whisper"), dict) else {}
    except Exception:
        pass

    return {
        "ok": True,
        "core_online": False,
        "active_engine": active_engine,
        "status": "offline",
        "loaded": False,
        "downloading": False,
        "progress_pct": 0.0,
        "model_size": str(wcfg.get("model_size") or "small"),
        "model_cached": False,
        "backend": str(wcfg.get("backend") or "auto"),
        "device": str(wcfg.get("device") or "auto").upper(),
        "compute_type": str(wcfg.get("compute_type") or ""),
        "autostart": bool(wcfg.get("autostart", True)),
        "cloud_allowed": False,
    }


def control_stt_engine(action: str):
    """Sends a runtime lifecycle action ('start'|'load', 'stop'|'unload', 'restart') to Hecos Core."""
    act = (action or "").strip().lower()
    if act in ("start", "load"):
        payload = {"action": "preload", "async": True}
    elif act == "restart":
        payload = {"action": "restart", "async": True}
    else:
        payload = {"action": "unload"}

    try:
        data = _tts_loopback_request(
            "/api/audio/stt/runtime",
            method="POST",
            payload=payload,
            timeout=10.0,
        )
        if isinstance(data, dict):
            ok = bool(data.get("ok"))
            msg = data.get("message") or data.get("error") or ("Completed." if ok else "Action failed.")
            return ok, str(msg)
    except Exception as ex:
        return False, f"Hecos Core unreachable: {ex}"
    return False, "Invalid response from Hecos Core."
