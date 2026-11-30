# Android (Waydroid) settings changed for the bot

Changed 2026-11-02 so nothing in Android pops up over the game or puts the
display to sleep (the user asked for "everything that could disrupt the bot
off"). Trigger: a Calendar (Etar) reminder popped up over the game.

`A` below = `adb -s 192.168.240.112:5555 shell`.

## Global settings

| Setting | Original | Changed to | Restore with |
|---|---|---|---|
| Heads-up (pop-up) notifications | on (`global heads_up_notifications_enabled 1`) | off (0) | `A settings put global heads_up_notifications_enabled 1` |
| Do Not Disturb | off (`global zen_mode 0`) | total silence | `A cmd notification set_dnd off` |
| Screen timeout | 60 s (`system screen_off_timeout 60000`) | never (2147483647) | `A settings put system screen_off_timeout 60000` |
| Stay awake while plugged in | off (`global stay_on_while_plugged_in 0`) | always (7) | `A settings put global stay_on_while_plugged_in 0` |

Already fine, left alone: lock screen disabled (`locksettings get-disabled`
= true), auto-rotate off (`system accelerometer_rotation 0`).

## Notification permission revoked

All of these had `android.permission.POST_NOTIFICATIONS` granted. Restore
one with `A pm grant <package> android.permission.POST_NOTIFICATIONS`.

- `org.lineageos.etar`
- `com.checkbox.minershminer`
- `com.android.vending`
- `com.google.android.gms`
- `com.google.android.gsf`
- `com.google.android.googlequicksearchbox`
- `com.google.android.apps.messaging`
- `com.google.android.dialer`
- `com.android.deskclock`
- `com.stevesoltys.seedvault`
- `com.google.android.projection.gearhead`
- `com.google.android.as`
- `com.google.android.apps.restore`

Could not be revoked (system-fixed): `org.lineageos.waydroidupdater`,
`com.android.providers.downloads`, `com.android.mms.service`. For the last
one `appops set com.android.mms.service POST_NOTIFICATION ignore` worked
(restore: `... POST_NOTIFICATION allow`). These are covered by heads-up off
+ Do Not Disturb anyway: their notifications can't appear over the game.

Note: revoking the permission makes Android stop that app, so only do this
while the bot is between sessions.

## adb key no longer expires (2026-11-26)

Android 11+ forgets an approved adb key after 7 days by default. On
2026-11-24 03:29 it deleted `/data/misc/adb/adb_keys`. The bot's open
connection kept working until the Waydroid restart on 2026-11-26 18:48.
After that every start failed with `device unauthorized`.

| Setting | Original | Changed to | Restore with |
|---|---|---|---|
| adb authorization timeout | unset (default 7 days) | never (`global adb_allowed_connection_time 0`) | `A settings delete global adb_allowed_connection_time` |

If it happens again, put the Pi's key back from the Pi itself (no sudo; the
folder is owned by `raspberry`):

    cp ~/.android/adbkey.pub ~/.local/share/waydroid/data/misc/adb/adb_keys
    chmod 0640 ~/.local/share/waydroid/data/misc/adb/adb_keys

The bot connects on its next restart (within a minute).

## Google app disabled (2026-11-29)

On 2026-11-29 22:30 the Play Store auto-updated the Google app
(`com.google.android.googlequicksearchbox`). Its post-install compile
(dexopt) hung, so Android's watchdog killed system_server at 22:40 and again
at 22:42. That dropped adb until Waydroid was restarted at 22:47. The crash
reports are in `~/.local/share/waydroid/data/system/dropbox/system_server_watchdog@*`.
The game doesn't need the Google app, and a disabled app gets no
auto-updates. Play Store auto-updates stay on so the game keeps up with the
phone's version.

| Setting | Original | Changed to | Restore with |
|---|---|---|---|
| Google app | enabled | disabled (`A pm disable-user --user 0 com.google.android.googlequicksearchbox`) | `A pm enable com.google.android.googlequicksearchbox` |
