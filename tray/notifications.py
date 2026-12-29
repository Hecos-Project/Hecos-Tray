"""
MODULE: tray/notifications.py (Hecos-Tray repository)
PURPOSE: Lightweight background consumer polling Hecos Core's loopback-only
         `os_tray` queue and displaying native OS notifications via pystray.
"""
from __future__ import annotations

import json
import ssl
import threading
import time
import urllib.error
import urllib.request
from typing import Optional

from tray.config import HECOS_PORT, load_settings
from tray.network_utils import get_scheme, is_hecos_online

_POLL_ONLINE_SEC = 2.0
_POLL_OFFLINE_SEC = 4.0
_POLL_ERROR_SEC = 5.0
_MIN_NOTIFY_GAP_SEC = 0.6
_MAX_BATCH_SHOW = 3

_lock = threading.RLock()
_stop_event = threading.Event()
_thread: Optional[threading.Thread] = None
_last_seq = -1  # -1 means "sync head on first poll without replaying old events"
_last_notify_ts = 0.0

_UNVERIFIED_SSL = ssl.create_default_context()
_UNVERIFIED_SSL.check_hostname = False
_UNVERIFIED_SSL.verify_mode = ssl.CERT_NONE


def _fetch_pending(after_seq: int) -> Optional[dict]:
    scheme = get_scheme()
    url = f"{scheme}://127.0.0.1:{HECOS_PORT}/api/ext/companion/tray/pending?after={max(0, after_seq)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
    kwargs = {"timeout": 2.0}
    if scheme == "https":
        kwargs["context"] = _UNVERIFIED_SSL
    with urllib.request.urlopen(req, **kwargs) as resp:
        if resp.status != 200:
            return None
        data = json.loads(resp.read().decode("utf-8"))
        return data if isinstance(data, dict) and data.get("ok") else None


def _show_os_notification(icon, title: str, message: str) -> bool:
    global _last_notify_ts
    if icon is None or not hasattr(icon, "notify"):
        return False
    now = time.monotonic()
    gap = now - _last_notify_ts
    if gap < _MIN_NOTIFY_GAP_SEC:
        time.sleep(_MIN_NOTIFY_GAP_SEC - gap)
    try:
        # Safe lengths for Windows Toast / pystray backends
        safe_title = str(title or "HECOS")[:64]
        safe_msg = str(message or "")[:240]
        if not safe_msg:
            return False
        icon.notify(safe_msg, safe_title)
        _last_notify_ts = time.monotonic()
        return True
    except Exception as exc:
        print(f"[TRAY:NOTIFY] Failed to show OS notification: {exc}")
        return False


def _poll_loop(icon) -> None:
    global _last_seq
    was_online = False

    while not _stop_event.is_set():
        delay = _POLL_OFFLINE_SEC
        try:
            settings = load_settings()
            if not settings.get("show_os_notifications", True):
                _stop_event.wait(_POLL_OFFLINE_SEC)
                continue

            if not is_hecos_online(timeout=0.25):
                if was_online:
                    _last_seq = -1  # Core restarted -> re-sync head safely
                    was_online = False
                _stop_event.wait(_POLL_OFFLINE_SEC)
                continue

            if not was_online:
                was_online = True
                _last_seq = -1

            cursor = 0 if _last_seq < 0 else _last_seq
            data = _fetch_pending(cursor)
            if data is not None:
                head_seq = int(data.get("seq", 0) or 0)
                items = data.get("items") or []

                if _last_seq < 0:
                    # First sync after connect: jump to head without replaying stale backlog
                    _last_seq = head_seq
                else:
                    if head_seq < _last_seq:
                        # Server restarted and counter reset to 0
                        _last_seq = 0
                    for item in items[-_MAX_BATCH_SHOW:]:
                        if _stop_event.is_set():
                            break
                        _show_os_notification(
                            icon,
                            str(item.get("title") or "HECOS"),
                            str(item.get("message") or ""),
                        )
                    _last_seq = max(_last_seq, head_seq)
                delay = _POLL_ONLINE_SEC
            else:
                delay = _POLL_ERROR_SEC
        except (urllib.error.URLError, TimeoutError, OSError):
            delay = _POLL_ERROR_SEC
        except Exception as exc:
            print(f"[TRAY:NOTIFY] Poll error: {exc}")
            delay = _POLL_ERROR_SEC

        _stop_event.wait(delay)


def start(icon) -> bool:
    """Start the background OS notification bridge thread."""
    global _thread
    with _lock:
        if _thread and _thread.is_alive():
            return True
        _stop_event.clear()
        _thread = threading.Thread(target=_poll_loop, args=(icon,), daemon=True, name="HecosTrayNotify")
        _thread.start()
        print("[TRAY:NOTIFY] Proactive os_tray notification bridge started.")
        return True


def stop() -> None:
    """Stop the background OS notification bridge thread."""
    global _thread
    with _lock:
        _stop_event.set()
        t = _thread
        _thread = None
    if t and t.is_alive():
        t.join(timeout=1.5)


def send_test_notification(icon, message: str = "Hecos Tray notifications are connected!") -> bool:
    """Helper to verify native OS notification rendering manually."""
    return _show_os_notification(icon, "HECOS — Test", message)
