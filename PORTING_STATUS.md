# Flipendo original Switch — HP2 porting status

**Updated:** 2026-12-29 Europe/Moscow  
**Verdict:** Playable original Switch HP2 NRO SHA-256 `b78faf8caf1a8619728e5615e26ae444e956f4a2ba9bbff0f44bcc9a81c0395a` (33070928 bytes). Runtime files live under `sdmc:/switch/flipendo2-nx`. If `Settings.json` is missing or `SearchList` is empty, the NRO uses `"SearchList": ["sdmc:/switch/flipendo2-nx/games/HP2"]`. A leftover Switch 2 `SearchList` entry `sdmc:/switch/flipendo2/games/HP2` is rewritten to that path. Logs stay off unless `"SwitchLog": true`. The FPS counter stays hidden unless `"ShowFpsCounter": true`. The copyright splash names this original Switch port and https://github.com/cyberpunkych/hp2-nx.

Game files are not in this repository. Users copy their own install to `sdmc:/switch/flipendo2-nx/games/HP2/`.

| Milestone | Status |
| --- | --- |
| Switch 1 compile and NRO packaging | Done |
| Playable HP2 | Playable on hardware after supplying user-owned game files |
| Known limits | Wide views of the crowded main hall drop to about 30 FPS; the start of a cutscene can still hitch |

Pins:

- SurrealEngine `e679ce6f9f914eef3209b484971aa56bceb4d54b`
- HP2 Switch 2 base `848fe03`
- HP1 original Switch base `5307120`
