"""Phone alerts via ntfy (https://ntfy.sh): install the ntfy app and subscribe
to the topic in notify.conf (kept out of git; anyone who knows it can read the
messages, so they only carry bot status).

Each alert has a key; the same key is sent at most once per REPEAT_AFTER
seconds (remembered in logs/state.json), so a stuck bot doesn't spam. Sending
never raises: a failed alert is only logged.

Each key belongs to one of TYPES; the dashboard's Phone alerts card turns a
type off (its ids are kept in state.json "alerts_off"). Keys of no type, like
the notify-test alert, are always sent.
"""

from __future__ import annotations

import logging
import time
import urllib.request
from pathlib import Path

log = logging.getLogger("obelisk.notify")

CONF = Path(__file__).resolve().parent.parent / "notify.conf"
SERVER = "https://ntfy.sh"
REPEAT_AFTER = 6 * 3600
OFF_KEY = "alerts_off"

# (id, label, what it covers, alert keys: exact, or a prefix ending in "_" or ":")
TYPES = [
    ("stopped", "Bot stopped", "Gems dropped, repeated failures, the game crashing at "
     "every start, or down for 2 h: the bot stops until you restart it.",
     ("gem_guard", "repeated_failures", "android_audio_stop", "outage_gave_up")),
    ("outage", "Bot down / OK again", "The bot can't start (retried every minute), "
     "reminders at 30 min and 1 h, and OK again after the next good session.",
     ("crash", "outage_reminder", "outage_over")),
    ("restarts", "Automatic restarts", "The bot restarts Waydroid or reboots the Pi "
     "by itself (frozen screen, game sound crash).",
     ("freeze_restart", "freeze_reboot", "freeze_reboot_failed", "android_audio")),
    ("health", "Health check problems", "The 50-min health check finds the bot not "
     "running, or Android needing a restart or the Pi a reboot.", ("health_",)),
    ("cloud", "Cloud save", "Cloud save conflicts, a game version mismatch, and loading "
     "your newer save from the cloud.",
     ("cloud_conflict", "cloud_version_block", "cloud_download")),
    ("game", "Game problems", "Stuck on an unknown screen, a session that couldn't "
     "finish, or keep-open ending early.",
     ("stuck_screen", "session_timeout", "keep_open_stuck")),
    ("game_updated", "Game updated", "The game on the Pi updated to a new version.",
     ("game_updated",)),
    ("game_update", "Game auto-update", "The bot couldn't update the game to match your "
     "phone's newer save (no update offered yet, or the install failed).", ("game_update_",)),
    ("codes", "New reward codes", "A new code on the wiki's Codes page (or the page "
     "can't be read any more).", ("codes:", "codes_unreadable")),
    ("boot", "Pi rebooted", "The check 8 min after the Pi starts.", ("bootcheck_",)),
    ("daily", "Daily summary", "The report just after midnight.", ("daily_",)),
]


def type_of(key: str) -> str | None:
    """The TYPES id an alert key belongs to (None: always sent)."""
    for tid, _label, _what, keys in TYPES:
        if any(key == k or (k[-1] in "_:" and key.startswith(k)) for k in keys):
            return tid
    return None


def enabled(key: str, state=None) -> bool:
    """False when the key's type was turned off on the dashboard."""
    if state is None:
        from .jobs import State
        state = State()
    tid = type_of(key)
    return tid is None or tid not in (state.get(OFF_KEY) or [])


def set_enabled(tid: str, on: bool, state) -> None:
    if tid not in {t[0] for t in TYPES}:
        raise ValueError(tid)
    off = set(state.get(OFF_KEY) or [])
    off.discard(tid) if on else off.add(tid)
    state.set(OFF_KEY, sorted(off))


def topic() -> str | None:
    try:
        for line in CONF.read_text().splitlines():
            if line.startswith("topic="):
                return line.split("=", 1)[1].strip() or None
    except OSError:
        pass
    return None


DASHBOARD_CONF = Path(__file__).resolve().parent.parent / "dashboard.conf"


def dashboard_url() -> str | None:
    """Link opened when an alert is tapped (dashboard.conf 'url=')."""
    try:
        for line in DASHBOARD_CONF.read_text().splitlines():
            if line.startswith("url="):
                return line.split("=", 1)[1].strip() or None
    except OSError:
        pass
    return None


def _ascii(text: str) -> str:
    return text.encode("ascii", "replace").decode().replace("\n", " ")


def _post(title: str, message: str, priority: str, tags: str, image=None,
          click: str | None = None, actions: str | None = None) -> None:
    t = topic()
    if not t:
        log.info("no notify.conf topic; alert not sent: %s", title)
        return
    headers = {"Title": _ascii(title), "Priority": priority, "Tags": tags}
    if url := (dashboard_url() if click is None else click):     # "" = no link
        headers["Click"] = url
    if actions:                                 # ntfy buttons: "view, Open game, app://"
        headers["Actions"] = _ascii(actions)
    data = message.encode("utf-8")
    if image is not None and Path(image).exists():
        import cv2                                  # attach a small JPEG of the screenshot
        img = cv2.imread(str(image))
        if img is not None:
            if img.shape[1] > 720:          # health pictures are 720 wide: keep text readable
                img = cv2.resize(img, (720, int(img.shape[0] * 720 / img.shape[1])),
                                 interpolation=cv2.INTER_AREA)
            ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok:
                data = buf.tobytes()
                headers["Filename"] = "screen.jpg"
                headers["Message"] = _ascii(message)[:1000]
    req = urllib.request.Request(f"{SERVER}/{t}", data=data, method="PUT" if "Filename" in headers
                                 else "POST", headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def alert(key: str, title: str, message: str, priority: str = "default",
          tags: str = "robot", state=None, force: bool = False, sender=_post,
          image=None, click: str | None = None, actions: str | None = None) -> bool:
    """Send unless the same key was sent within REPEAT_AFTER or its type is
    turned off (see TYPES). Returns True if sent.
    `click`: link opened when the alert is tapped (default: the dashboard; "" = none,
    so the iPhone ntfy app copies the message text when the alert is tapped).
    `actions`: ntfy action buttons (shown on iPhone when the alert is long-pressed)."""
    if state is None:
        from .jobs import State
        state = State()
    if not enabled(key, state):
        log.info("alert not sent (turned off on the dashboard): %s", title)
        return False
    sent = state.get("alerts_sent") or {}
    now = time.time()
    if not force and now - sent.get(key, 0) < REPEAT_AFTER:
        return False
    try:
        kw = {"click": click} if click is not None else {}
        if actions:
            kw["actions"] = actions
        if image is not None:
            sender(title, message, priority, tags, image, **kw)
        else:
            sender(title, message, priority, tags, **kw)
    except Exception as e:                      # never let an alert break the bot
        log.warning("alert %r not sent: %s", key, e)
        return False
    sent[key] = now
    state.set("alerts_sent", sent)
    log.info("alert sent: %s", title)
    return True
