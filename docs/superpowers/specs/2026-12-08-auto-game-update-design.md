# Auto game update on a cloud version block — design

Date: 2026-12-08. Size: small change (one new module + a hook in the session flow).

## Why

The user plays on an iPhone, which gets game updates first. Once the phone
uploads a save from a newer game version, the game on the Pi greys out
Download (`CloudSync._version_block`), the bot pauses with a
`cloud_version_block`, and sessions are skipped until someone updates the
Pi's game through the Play Store by hand (done 2026-11-05 and 2026-11-30).
Play Store auto-update is on but did not arrive in time on 2026-11-30.

## Goal

When a session hits a version block **and the cloud save is the newer
version**, the bot updates the Pi's game through the Play Store itself, then
runs a session so the phone save gets downloaded, with no user involvement.

## Non-goals

- No daily or scheduled check for updates (approach B was not chosen).
- No action when the Pi is the newer side (phone older): alert as today.
- No sideloading of game install files from outside the Play Store.

## Anti-goals

- Opening the Play Store every 50-minute session while Google hasn't offered
  the update to the Pi yet.
- Fighting the bot's own watchdog (which relaunches the game) while the
  update installs.
- Carrying on silently after an update: updates can move buttons (v2.2.52
  moved the Lootbug X by about 1 px).

## Approaches

- **A. Update when blocked (chosen).** On the version block, open the game's
  Play Store page, find and press Update, wait for the new version, restart
  the game, run a session (which downloads the phone save). Covers exactly the
  case the user described.
- B. A plus a daily Play Store check. Rejected: opens the Play Store daily for
  an update that rarely exists. The phone moves first anyway, so A covers it.
- C. Install an APK fetched from a third-party mirror. Rejected: unofficial,
  security risk.

## Design

1. **Trigger.** In `CloudSync._decide`, when `_version_block` says the game
   refuses the cloud save, compare the versions it read: update when
   `cloud_v > local_v`, or when either is unreadable (the update attempt
   itself then tells us whether one exists). When `local_v > cloud_v`, keep
   today's behaviour (alert, wait). The block is recorded as today. The
   update runs after the session has ended (`end_session(upload=False)`), not
   in the middle of the Cloud screen.
2. **Rate limit.** At most one attempt per 6 hours (state key, e.g.
   `game_update_tried_at`), so a rollout that hasn't reached the Pi yet doesn't
   open the Play Store every session. The existing 6-hourly "still held up"
   reminder continues.
3. **Open the store page.**
   `am start -a android.intent.action.VIEW -d market://details?id=com.checkbox.minershminer`
   (the method used by hand both times).
4. **Find the button.** Poll `uiautomator dump` of the Play Store's view tree
   for a clickable node whose text is "Update" and press its centre. Play
   Store is a normal Android app, so this works there although it can't work
   in the GameMaker game. If the page shows "Play"/"Open" and no "Update", no
   update is offered: log, alert once, go HOME. **Unverified on Waydroid:**
   `uiautomator dump` must be tried live first. Fallback if it doesn't work: a
   template of the green Update button.
5. **Wait for the install.** Poll `game_version()` (every ~10 s, up to ~10 min)
   until it differs from the version before. The bot's game watchdog must not
   relaunch the game during this.
6. **Afterwards.** Go HOME, restart the game, start a session at once
   (`session_now`). The existing version-block-over path clears the block and
   downloads the phone save. `note_game_version` already alerts
   "game updated to vX". The usual failure alerts catch moved buttons.
7. **Alerts** (new ntfy key `game_update`, switchable on the dashboard's Phone
   alerts card like the others): "updating the game to match the phone's
   save" is not sent (noise); send on failure only: no update offered, the
   Update button not found (with screenshot), or the install timed out (with
   screenshot). Success is covered by the existing `game_updated` alert.
8. **Dry run / tests.** Offline tests with a fake device: the trigger
   (cloud newer → update, Pi newer → no update), the 6 h rate limit, parsing a
   saved `uiautomator dump` XML for the Update button, install-wait timeout.

## Left to the builder

- Exact module layout (likely `obelisk/game_update.py` plus a `Device` method
  for the view-tree dump) and how the scheduler pauses its watchdog.
- Poll intervals and timeouts within the ranges above.
- README and dashboard text: change "Update the game on the older device
  (Pi: Play Store)" to say the Pi updates itself when it's the older one.

## Live verification (needs the user's OK at the time)

Pause the bot via state (keeps its adb server alive), open the store page,
take a `uiautomator dump` and a screenshot, go HOME, unpause. A real update
can only be tested end-to-end when the next game version ships.
