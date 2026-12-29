# Flipendo original Switch — HP2 porting status

**Updated:** 2026-12-29 Europe/Moscow  
**Verdict:** Playable original Switch HP2 NRO SHA-256 `7222d0273a9cfb24c9829a995462a850e8e848df3c79b110903a321a9534f3a0` (33070928 bytes). Runtime files live under `sdmc:/switch/flipendo2-nx`. If `Settings.json` is missing or `SearchList` is empty, the NRO uses `"SearchList": ["sdmc:/switch/flipendo2-nx/games/HP2"]`. A leftover Switch 2 `SearchList` entry `sdmc:/switch/flipendo2/games/HP2` is rewritten to that path. Logs stay off unless `"SwitchLog": true`. The FPS counter stays hidden unless `"ShowFpsCounter": true`. The copyright splash names this original Switch port and https://github.com/cyberpunkych/hp2-nx.

Game files are not in this repository. Users copy their own install to `sdmc:/switch/flipendo2-nx/games/HP2/`.

| Milestone | Status |
| --- | --- |
| Switch 1 compile and NRO packaging | Done |
| Playable HP2 | Playable on hardware after supplying user-owned game files |
| Level load times | Loads no longer slow down over a session. Ninth save load in a row: 25.1 s before, 10.0 s after, measured on a build with test switches |
| Second launch in one hbmenu session | Fixed: the sound and music threads now end at exit. Before, they kept 288 KB of the shared heap blocked, and a new game started from the same hbmenu could crash |
| Known limits | Wide views of the crowded main hall drop to about 30 FPS; the start of a cutscene can still hitch; about 26 MB of memory per save reload and 30-40 MB per level change is not released until the game is closed; black screens in scenes without a level change have not been measured |

Pins:

- SurrealEngine `e679ce6f9f914eef3209b484971aa56bceb4d54b`
- HP2 Switch 2 base `848fe03`
- HP1 original Switch base `5307120`
