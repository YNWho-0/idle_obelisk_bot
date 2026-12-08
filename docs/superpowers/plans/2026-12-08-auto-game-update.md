# Auto Game Update Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** When a session hits a cloud version block and the phone's save is the newer version, the bot updates the Pi's game through the Play Store and starts the next session at once, so the phone save gets downloaded.

**Architecture:** `CloudSync` records in state whether the Pi is the older side (`game_update_wanted`). After the session ends, the scheduler calls a new module `obelisk/game_update.py`. It opens the game's Play Store page, finds "Update" in the Play Store's view tree (`uiautomator dump`), taps it, polls the installed version, and returns an outcome. Runs synchronously between sessions (the game watchdog only runs inside `tick()`, so nothing relaunches the game meanwhile).

**Tech Stack:** Python 3, adb, `xml.etree.ElementTree`, the project's own test runner (`venv/bin/python -I tests/test_offline.py`; no pytest).

**Spec:** `docs/superpowers/specs/2026-12-08-auto-game-update-design.md`

## Global Constraints

- Store page: `am start -a android.intent.action.VIEW -d market://details?id=com.checkbox.minershminer`.
- At most one attempt per 6 hours (`RETRY_AFTER = 6 * 3600`, state key `game_update_tried_at`, epoch seconds).
- Install wait: poll `game_version()` every 10 s, up to 10 min (`INSTALL_POLL_S = 10`, `INSTALL_POLLS = 60`).
- Update only when cloud version > Pi version, or either is unreadable. Pi newer → no update.
- Alerts on failure only. Keys start with `game_update_` (new TYPES entry, id `game_update`). Success is the existing `game_updated` alert. Note that `"game_updated"` must NOT match the `game_update_` prefix (it doesn't: `type_of` needs the trailing `_`).
- Always end with HOME (`dev.go_home()`), even on errors.
- Tests never send alerts (`notify.CONF` already points at a missing file in the test module).
- Live Play Store dump verified 2026-12-08: the node `text="Update"`, `package="com.android.vending"`, `clickable="false"`, `bounds="[490,434][542,457]"` (button centre ≈ 516,445). Saved as `tests/data/playstore_update.xml`.

## Review Focus

1. A Play Store page for a different app (an intent that lands elsewhere): must not tap anything. Test: `test_store_button_ignores_other_apps_pages`.
2. The page still loading on the first dumps: retry a few times before deciding. Test: `test_game_update_waits_for_the_store_page`.
3. `uiautomator dump` failing (DeviceError) or `game_version()` returning None mid-install: an error outcome with HOME, never a crash of the bot loop. Tests: `test_game_update_survives_device_errors`, plus None versions not counting as "changed" in `test_game_update_installs_and_reports_updated`.
4. Repeated version-block sessions every 50 min: only one store visit per 6 h. Test: `test_game_update_waits_6_hours_between_tries`.
5. The Pi being the newer side: no store visit. Test: `test_pi_needs_update`.

---

### Task 1: Device helpers for the Play Store

**Files:**
- Modify: `obelisk/device.py` (add methods to `Device`, after `game_version`)
- Test: `tests/test_offline.py` (near `test_device_reads_the_game_version`); add `version`, `store_opens`, `taps`, `dumps` support to `FakeDevice` only if Task 2's fake needs it (Task 2 defines its own fake, so leave `FakeDevice` alone)

**Interfaces:**
- Produces:
  - `Device.open_store_page() -> None`: runs the `am start` above (dry run: log only).
  - `Device.ui_dump() -> str`: `uiautomator dump /sdcard/obelisk_ui.xml` then `exec-out cat /sdcard/obelisk_ui.xml`, decoded; timeout 20 s; raises `DeviceError` like `_adb`.
  - `Device.tap(x: int, y: int) -> None`: `input tap` (Play Store accepts it; the game doesn't, which is why `press` swipes). Same bounds check and dry-run logging as `press`.

- [ ] **Step 1: Write the failing test** `test_device_play_store_helpers`: replace `dev._adb` with a recorder returning `b"<hierarchy/>"`; assert `open_store_page()` sent `("shell","am","start","-a","android.intent.action.VIEW","-d","market://details?id=com.checkbox.minershminer")`, `ui_dump() == "<hierarchy/>"` after a `uiautomator dump` call, `tap(516, 445)` sent `("shell","input","tap","516","445")`, and `tap(900, 10)` raises `DeviceError`.
- [ ] **Step 2: Run it, expect FAIL** (`AttributeError`): `venv/bin/python -I tests/test_offline.py 2>&1 | grep -A3 play_store_helpers`
- [ ] **Step 3: Implement the three methods** in `obelisk/device.py`.
- [ ] **Step 4: Run all tests, expect all PASS**: `venv/bin/python -I tests/test_offline.py | tail -1`
- [ ] **Step 5: Commit** `Device: open the game's Play Store page, dump its view tree, plain tap`

### Task 2: `obelisk/game_update.py`

**Files:**
- Create: `obelisk/game_update.py`
- Modify: `obelisk/notify.py` (`TYPES`: add after the `game_updated` entry: `("game_update", "Game auto-update", "The bot couldn't update the game to match your phone's newer save (no update offered yet, or the install failed).", ("game_update_",))`)
- Test: `tests/test_offline.py` (new section `# ---- game auto-update`); fixture `tests/data/playstore_update.xml` (already there, uncommitted)

**Interfaces:**
- Consumes: Task 1's `open_store_page`, `ui_dump`, `tap`; existing `dev.game_version()`, `dev.go_home()`, `dev.capture()`, `dev.sleep()`; `jobs.save_failure(frame, name) -> path`; `notify.alert(key, title, message, priority=, tags=, image=, state=)`.
- Produces:
  - `pi_needs_update(cloud_v: tuple|None, local_v: tuple|None) -> bool`
  - `store_button(xml: str) -> tuple[str|None, tuple[int,int]|None]`: `("update", centre)` when a `com.android.vending` node has `text == "Update"` and some node has `text == "Idle Obelisk Miner"`; `("installed", None)` when the game's page shows `text` "Play" or "Open" and no Update; else `(None, None)`.
  - `run(dev, state, clock=time.time) -> str`, returning one of `"updated" | "waiting" | "not_offered" | "no_button" | "timeout" | "error"`.
  - Constants `RETRY_AFTER`, `INSTALL_POLL_S`, `INSTALL_POLLS`, `STORE_POLLS = 5`, `STORE_POLL_S = 3`.

`run` order: rate-limit check (`"waiting"`, touches nothing) → `state.set("game_update_tried_at", clock())` → `before = dev.game_version()` → `open_store_page` → up to `STORE_POLLS` dumps (sleep `STORE_POLL_S` before each) until `store_button` gives a kind → `"installed"` ⇒ `"not_offered"`; no kind ⇒ `"no_button"`; `"update"` ⇒ `tap(centre)`, then up to `INSTALL_POLLS` × (sleep `INSTALL_POLL_S`, `v = game_version()`), `v` not None and `v != before` ⇒ `"updated"` (log `game update: v%s -> v%s`), else `"timeout"`. `DeviceError` anywhere ⇒ `"error"`. `finally: go_home()` (guarded). On `"updated"` set `game_update_wanted` to None. For `not_offered`/`no_button`/`timeout`/`error`: `save_failure(dev.capture(), f"game_update_{outcome}")` (guarded, capture may fail) before HOME, then `alert(f"game_update_{outcome}", title, message, priority="high", tags="warning", image=shot, state=state)`.

Alert copy (exact):
- `not_offered`: title "Obelisk bot: game update not offered yet"; "Your phone's save is from a newer game version, but the Play Store isn't offering the Pi the update yet. The bot tries again every 6 h; sessions are skipped until then."
- `no_button`: title "Obelisk bot: couldn't update the game"; "The Play Store page didn't show an Update button the bot recognises. Screenshot attached. Update the game on the Pi by hand (Play Store); the next session then loads your phone's save."
- `timeout`: title "Obelisk bot: game update didn't finish"; "Pressed Update, but the new version wasn't installed after 10 min. The bot tries again in 6 h, or update by hand (Play Store)."
- `error`: title "Obelisk bot: couldn't update the game"; "Android didn't answer while updating the game ({error}). The bot tries again in 6 h."

Test fake (define in the test file): `StoreDevice` with `dumps` (list of XML strings, last one repeats), `versions` (list returned by successive `game_version()` calls, last repeats), records `taps`, `store_opens`, `homes`; `capture()` returns `FRAMES["grid"]`; `sleep` no-op. Tests monkeypatch `game_update.alert` to a recorder and `game_update.save_failure` to return None.

- [ ] **Step 1: Write the failing tests**
  - `test_pi_needs_update`: `((2,2,62),(2,2,61)) → True`, `((2,2,61),(2,2,62)) → False`, `((2,2,61),(2,2,61)) → False`, `(None,(2,2,61)) → True`, `((2,2,62),None) → True`.
  - `test_store_button_reads_the_live_dump`: fixture → `("update", (516, 445))`.
  - `test_store_button_sees_an_installed_game`: fixture with `text="Update"` → `text="Play"` (and content-desc) → `("installed", None)`.
  - `test_store_button_ignores_other_apps_pages`: fixture with "Idle Obelisk Miner" replaced → `(None, None)`.
  - `test_game_update_installs_and_reports_updated`: dumps=[fixture], versions=["2.2.61", None, "2.2.61", "2.2.62"] → `"updated"`, `taps == [(516, 445)]`, `homes == 1`, no alert, `game_update_tried_at` set, `game_update_wanted` None.
  - `test_game_update_waits_for_the_store_page`: dumps=["<hierarchy/>", "<hierarchy/>", fixture] → `"updated"` with one tap.
  - `test_game_update_not_offered`: "Play" fixture → `"not_offered"`, no taps, alert key `game_update_not_offered`, `homes == 1`.
  - `test_game_update_no_button`: dumps=["<hierarchy/>"] → `"no_button"`, no taps, alert key `game_update_no_button`.
  - `test_game_update_timeout`: versions always "2.2.61" → `"timeout"`, alert key `game_update_timeout`, exactly `1 + INSTALL_POLLS` version reads.
  - `test_game_update_waits_6_hours_between_tries`: clock 1000 → runs; second run at clock 1000 + 6*3600 - 1 → `"waiting"`, `store_opens` still 1; at 1000 + 6*3600 → runs again.
  - `test_game_update_survives_device_errors`: `ui_dump` raises `DeviceError("offline")` → `"error"`, `homes == 1`, alert key `game_update_error`.
  - `test_game_update_alerts_have_their_own_switch`: `notify.type_of("game_update_timeout") == "game_update"` and `notify.type_of("game_updated") == "game_updated"`.
- [ ] **Step 2: Run, expect FAIL** (`ModuleNotFoundError: obelisk.game_update`).
- [ ] **Step 3: Implement** `obelisk/game_update.py` (module docstring: the why, from the spec) and the `TYPES` entry.
- [ ] **Step 4: Run all tests, expect all PASS.** Also check the dashboard's Phone alerts card lists the new type: `test_dashboard*` tests still pass.
- [ ] **Step 5: Commit** `Game auto-update: update the game from the Play Store` (include `tests/data/playstore_update.xml`)

### Task 3: Wire it into the cloud check and the session

**Files:**
- Modify: `obelisk/jobs.py` (`CloudSync._version_blocked` ~line 555; `_decide` ~line 613; alert copy ~line 560)
- Modify: `obelisk/scheduler.py` (`begin_session` ~line 294; new method `update_game`)
- Modify: copy in `obelisk/dashboard.py:424`, `obelisk/__main__.py:143-144`, `README.md:174`
- Test: `tests/test_offline.py`

**Interfaces:**
- Consumes: `game_update.pi_needs_update`, `game_update.run`; `playtime.read_version`, `CLOUD_VERSION_ROW`, `LOCAL_VERSION_ROW`.
- Produces: state key `game_update_wanted` (bool/None); `Scheduler.update_game() -> None`.

Behaviour:
- `_version_blocked(frame, why)`: also `self.state.set("game_update_wanted", pi_needs_update(cloud_v, local_v))` with the versions read from `frame`.
- `_decide`, where the block ends ("version block over"): also set `game_update_wanted` to None.
- `begin_session`, right after `self.end_session(upload=False)` in the conflict branch: `if State().get("game_update_wanted"): self.update_game()`.
- `update_game()`: `outcome = game_update.run(self.dev, State())`; log it; if `"updated"`: `self.planner.next_start = self.planner.earliest` (next session restarts the game, the cloud check clears the block and downloads).
- Copy: version-block alert (jobs.py) becomes "…nothing was overwritten. If the Pi is the older one it updates itself from the Play Store; if your phone is older, update the game there. The next session then loads the cloud save by itself. Don't use --keep-pi." Dashboard line: "The Pi updates its game by itself when it's the older one; otherwise update the phone." `__main__` refusal and README line: same meaning, short.

- [ ] **Step 1: Write the failing tests**
  - `test_version_block_asks_for_a_game_update`: rerun the flow of `test_cloud_version_block_never_presses_download_or_upload` (fixture is cloud v2.2.52, Pi v2.2.51) → `st.get("game_update_wanted") is True`.
  - `test_version_block_over_clears_the_update_request`: the flow of `test_cloud_version_block_ends_with_a_download_after_the_update` with `game_update_wanted` preset True → None afterwards.
  - `test_blocked_session_updates_the_game_then_starts_again`: a `Scheduler` with a `SessionPlanner` (fake clock) and a `CloudSync` whose `check` returns `"conflict"` (stub object), state `game_update_wanted=True`; monkeypatch `scheduler.game_update.run` to record calls and return `"updated"`; after `begin_session()`: run called once, `planner.next_start == planner.earliest`. Second case: run returns `"waiting"` → `next_start == started + EVERY`. Third: `game_update_wanted` None → run not called.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement** the jobs.py, scheduler.py and copy changes.
- [ ] **Step 4: Run all tests, expect all PASS**; grep that no "Pi: Play Store" instruction remains: `grep -rn "Pi: Play Store" obelisk README.md` → no output.
- [ ] **Step 5: Commit** `Version block: the Pi updates its game by itself when it's the older side`

### Task 4: Deploy and the real update (live, user already approved letting the feature do it)

The bot is blocked right now (cloud v2.2.62, Pi v2.2.61), and the Play Store offers the update (checked 2026-12-08 00:28).

- [ ] **Step 1:** `systemctl --user restart obelisk-bot` (user unit, no sudo). Its own adb server restarts with it.
- [ ] **Step 2:** Request a session: `venv/bin/python -c "from obelisk.jobs import State; State().set('session_now', True)"`.
- [ ] **Step 3:** Watch `logs/obelisk.log` for: `cloud: VERSION BLOCK` → `game update: v2.2.61 -> v2.2.62` → next session → `version block over` → a download. Expected within ~15 min.
- [ ] **Step 4:** Check `venv/bin/python -c "from obelisk.jobs import State; s=State(); print(s.get('game_version'), s.get('cloud_version_block'), s.get('game_update_wanted'))"` → `2.2.62 None None`, and that the following sessions' jobs (lootbug, freebie, founder) still succeed (buttons may have moved).
- [ ] **Step 5:** If an outcome other than "updated" occurs, read the failure screenshot in `logs/failures/game_update_*`, report to the user, and don't retry by hand without asking.
- [ ] **Step 6:** Update memory `obelisk-v2-device-facts.md` (auto-update exists; uiautomator works in the Play Store) and `git push`.
