# Idle Obelisk Miner: in-game Options (game v2.2.51)

Recorded 2026-11-01 from screenshots (`screens/32_*`, `screens/33_*`) before
the bot setup changed anything. Path in game: grid menu (bottom bar, centre)
-> Options -> tab.

**Changed** = what the v2 bot setup changed on 2026-11-01, plus the true-time
timers you asked for on 2026-11-06. To restore your original setup, set every
changed row back to its "Original" value: `scripts/set_options.py --restore`
does this for all of them except Cloud Auto-Save (see the end of this page).

## General
| Setting | Original | Changed to |
|---|---|---|
| Mute All Music | ON | |
| Mute All Sound Effects | ON | |
| Mute All Bomb Sounds | ON | |
| Notation | Standard (123m 1.23b) | |
| Extra Notation digits | +0 | |
| Popup When The Game Locally Saves | off | |
| Turn on Battery Saver Screen | off | |

## Gameplay
| Setting | Original | Changed to |
|---|---|---|
| Chain Bomb Ignores Floor Pausing | off | |
| Make Transmuter Bomb Do No Damage | ON | |
| Bomb Cooldown shows time to cap or run out | ON | |
| Disable Confirmation on Fire All Bombs | ON | |
| Auto-Loot free Lootbug offerings | ON | |
| **Remove Lootbug Gem confirmation** | ON | **off** (safety: gem buys in the Lootbug popup ask for confirmation again) |
| Enable Loot-All Banked Lootbugs | ON | |
| Tap any Lootbug to Loot-All | ON | |
| One Click Claim all Banked Freebies | ON | |

## Display
| Setting | Original | Changed to |
|---|---|---|
| **Disable Ore Damage Popups** | off | **ON** |
| More Compact Text Popups | off | |
| **Disable Bomb-Bag/Drone Pause tooltips** | off | **ON** |
| **Hide Void Portal Resource Gain Popups** | off | **ON** |
| **Hide Coal Full Popup** | off | **ON** |
| **Timers Show True Time After Game Speed** | off | **ON** (2026-11-06, your request: timers show real time) |
| Show Miner At Top of UI | ON | |
| Disable Floor Movement Buttons | off | |
| Disable Opening Gifts | off | |
| **Make Pets Invisible** | off | **ON** |
| Enable Pet Free Roam | ON | |
| Always Show Pet Nicknames Above Pets | off | |
| Consistent Ore Position | off | |
| **Minimize Mining Effects To Stop Flashing** | off | **ON** |
| Smoother Frame Pacing (Uses More Battery) | off | |
| Disable All Bomb Animations | ON | |
| Hide Chest Meters | off | |
| **Hide Golden Floor Effects** | off | **ON** |
| **Hide Rainbow Floor Effects** | off | **ON** |
| **Hide All Vein Effects (Golden etc.)** | off | **ON** |
| Hide Veins Entirely (Show Ore Instead) | off | |
| Cloud Zone Brightness Reduction | ON | |
| **Disable Drone radius display** | off | **ON** |

## Offline
| Setting | Original | Changed to |
|---|---|---|
| Consume Buff Timers and Items Buffs offline | off | |
| Consume Drone Fuel Timers offline | off | |
| Show Last Offline Results | off | |
| Notify When Offline Timer Caps | off | |
| Notify When Banked Freebies Full | off | |
| Notify When Banked Lootbugs Full | off | |

## Menus
| Setting | Original | Changed to |
|---|---|---|
| Hide Maxed Drone/Coal Upgrades | off | |
| **Make Drones Invisible** | off | **ON** |
| Hide Maxed Artifact Upgrades | off | |
| Hide Maxed Challenge Upgrades | off | |
| Hide Maxed Workshop Upgrades | ON | |
| Hide Maxed Upgrades | ON | |
| Hide Maxed Store Upgrades | off | |
| Hide Crafting Popups | ON | |
| Hide Maxed Contract Upgrades | off | |
| Enable Bulk Contract Auto-Complete | ON | |
| Hide Max Level Pets (With Cards Complete) | off | |
| Hide Max Level Pet Quests | off | |
| Make Stars Invisible | Off | |
| Hide Maxed Stars in Stars Tab | off | |
| Hide All Maxed Stargazing Upgrades | off | |
| Hide Unowned Cards | off | |
| Hide Maxed Cards | off | |
| Skip Confirm When Opening Item Chests | off | |
| Hide All Maxed Archaeology Upgrades | off | |
| Hide All Maxed Idols | off | |

## Cloud screen (grid menu -> Cloud)
| Setting | Original | Changed to |
|---|---|---|
| **Toggle Cloud Auto-Save** | ON | **off** (2026-11-01 12:52; the bot uploads itself, only when no other device has uploaded since its last upload) |

## Prestige menu (grid menu -> Prestige)
| Setting | Original | Changed to |
|---|---|---|
| **Auto Prestige** | off | **ON** (2026-11-16 04:00, at your request) |
| **Toggle Interval** | 10s | **30s** (2026-12-10; was 180s from 2026-11-16. Press the red interval button to step: 10, 15 ... 55, 60, 90, 120, 180, 240, 300, 360, 420, 600, then back to 10) |

30 s comes from re-timing on 2026-12-10 (the account levels far faster than in
November, when 180 s won at ~420-520 rolls/h). The metric is Happy-Bot rolls per
hour: only level-ups at level 100+ roll, so rolls/h = (level at T - 99) x 3600 / T.
Level badge read at ~4 fps after an auto prestige: level 100 at 8.7 s, 110 at 18 s,
115 at 26 s, 120 at 35 s, 130 at 61 s, 179 at 600 s. Rolls/h by interval:
15 s 1680, 20 s ~2000-2160, 25 s 2160, 30 s 2160, 35 s 2060, 40 s 2070,
60 s 1800, 90 s 1520, 120 s ~1400, 180 s ~1190, 300 s ~850, 600 s 480.
25 s and 30 s tie; 30 s does it with fewer prestiges. Re-time if leveling speed
changes a lot (the best interval scales with the time to climb past level 100).
Auto Prestige only runs while the game is open (keep-open mode), not offline.

The toggle travels with the save: on 2026-12-10 it was found off with a 10 s
interval (from a downloaded phone save). Check it after any phone-save download.
