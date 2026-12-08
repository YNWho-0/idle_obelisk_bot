"""Update the game from the Play Store when the phone's save needs a newer version.

The user plays on an iPhone, which gets game updates first. Once it uploads a
save from a newer version, the game on the Pi greys out Download (see
CloudSync._version_block) and every session is skipped until the Pi's game is
updated. Play Store auto-update is on but didn't arrive in time on 2026-11-30,
so the bot does what was done by hand then: open the game's store page, press
Update, wait for the new version.

The Update button moves between visits (515,200 on 2026-11-05, 515,445 on
2026-11-30), so it is found in the Play Store's view tree (uiautomator), which
works there although it can't in the game (GameMaker draws everything itself).
Runs between sessions, from Scheduler.update_game; the game watchdog only runs
inside sessions, so nothing relaunches the game while it installs.

Alerts only on failure; success is the scheduler's "game updated to vX" alert.
"""

from __future__ import annotations

import logging
import re
import time
import xml.etree.ElementTree as ET

from .device import DeviceError
from .jobs import save_failure
from .notify import alert

log = logging.getLogger("obelisk.game_update")

STORE_PACKAGE = "com.android.vending"
GAME_TITLE = "Idle Obelisk Miner"
RETRY_AFTER = 6 * 3600     # a rollout that hasn't reached the Pi: one store visit per 6 h
STORE_POLLS = 5            # view-tree dumps while the store page loads
STORE_POLL_S = 3
INSTALL_POLL_S = 10        # version checks while it downloads and installs: 10 min
INSTALL_POLLS = 60

TRIED_KEY = "game_update_tried_at"
WANTED_KEY = "game_update_wanted"   # set by CloudSync when the Pi is the older side

MESSAGES = {
    "not_offered": ("Obelisk bot: game update not offered yet",
                    "Your phone's save is from a newer game version, but the Play Store isn't "
                    "offering the Pi the update yet. The bot tries again every 6 h; sessions "
                    "are skipped until then."),
    "no_button": ("Obelisk bot: couldn't update the game",
                  "The Play Store page didn't show an Update button the bot recognises. "
                  "Screenshot attached. Update the game on the Pi by hand (Play Store); the "
                  "next session then loads your phone's save."),
    "timeout": ("Obelisk bot: game update didn't finish",
                "Pressed Update, but the new version wasn't installed after 10 min. The bot "
                "tries again in 6 h, or update by hand (Play Store)."),
    "error": ("Obelisk bot: couldn't update the game",
              "Android didn't answer while updating the game ({error}). The bot tries "
              "again in 6 h."),
}


def pi_needs_update(cloud_v, local_v) -> bool:
    """Update when the cloud save's version is newer, or either can't be read
    (the store page then says whether an update exists). Pi newer: the phone
    is the one to update."""
    return cloud_v is None or local_v is None or tuple(cloud_v) > tuple(local_v)


def _centre(bounds: str):
    m = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", bounds or "")
    if not m:
        return None
    x1, y1, x2, y2 = map(int, m.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def store_button(xml: str):
    """("update", (x, y)) if the game's store page offers an update,
    ("installed", None) if it shows Play/Open instead, else (None, None)
    (still loading, or not the game's page)."""
    try:
        root = ET.fromstring(xml.encode())
    except ET.ParseError:
        return None, None
    nodes = [n for n in root.iter("node") if n.get("package") == STORE_PACKAGE]
    if not any(n.get("text") == GAME_TITLE for n in nodes):
        return None, None
    for n in nodes:
        if n.get("text") == "Update":
            centre = _centre(n.get("bounds"))
            if centre:
                return "update", centre
    if any(n.get("text") in ("Play", "Open") for n in nodes):
        return "installed", None
    return None, None


def _find_button(dev):
    """Retries while the page loads; a failed dump is retried too, and only
    raises when every one failed."""
    error = None
    for _ in range(STORE_POLLS):
        dev.sleep(STORE_POLL_S)
        try:
            kind, centre = store_button(dev.ui_dump())
        except DeviceError as e:
            log.info("game update: view-tree dump failed (%s); retrying", e)
            error = error or e
            continue
        error = False
        if kind:
            return kind, centre
    if error:
        raise error
    return None, None


def _install(dev, before: str) -> bool:
    for _ in range(INSTALL_POLLS):
        dev.sleep(INSTALL_POLL_S)
        v = dev.game_version()
        if v is not None and v != before:
            log.warning("game update: v%s -> v%s", before, v)
            return True
    return False


def _attempt(dev, state) -> str:
    before = dev.game_version()
    if before is None:
        raise DeviceError("the installed game version can't be read")
    dev.open_store_page()
    kind, centre = _find_button(dev)
    if kind == "installed":
        return "not_offered"
    if kind is None:
        return "no_button"
    log.info("game update: pressing Update on the Play Store page")
    dev.tap(*centre)
    if not _install(dev, before):
        return "timeout"
    state.set(WANTED_KEY, None)
    return "updated"


def run(dev, state, clock=time.time) -> str:
    """One update attempt. Returns "updated", "waiting" (tried < 6 h ago),
    "not_offered", "no_button", "timeout" or "error". Never raises a device
    error and always ends with HOME."""
    now = clock()
    tried = state.get(TRIED_KEY)
    if tried is not None and now - tried < RETRY_AFTER:
        log.info("game update: last tried %.0f min ago; waiting", (now - tried) / 60)
        return "waiting"
    state.set(TRIED_KEY, now)
    log.warning("game update: the phone's save needs a newer game; updating from the Play Store")
    error = ""
    try:
        outcome = _attempt(dev, state)
    except DeviceError as e:
        outcome, error = "error", str(e)
    shot = None
    if outcome != "updated":
        log.error("game update: %s %s", outcome, error)
        try:
            shot = save_failure(dev.capture(), f"game_update_{outcome}")
        except Exception as e:          # never let the screenshot hide the outcome
            log.debug("no game update screenshot: %s", e)
    try:
        dev.go_home()
    except Exception as e:
        log.warning("game update: could not go HOME: %s", e)
    if outcome != "updated":
        title, message = MESSAGES[outcome]
        alert(f"game_update_{outcome}", title, message.format(error=error),
              priority="high", tags="warning", image=shot, state=state)
    return outcome
