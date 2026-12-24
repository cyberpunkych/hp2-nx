# Flipendo Switch 2 — HP2 porting status

**Updated:** 2026-12-24 Europe/Moscow  
**Verdict:** Playable HP2 NRO SHA-256 `cd90dfea4ce19948b285dd3d6639d98dd2fb23ec8c927d2671785b50dc6902b5`. Runtime files live under `sdmc:/switch/flipendo2`. If `Settings.json` is missing or `SearchList` is empty, the NRO uses `"SearchList": ["sdmc:/switch/flipendo2/games/HP2"]`. If `Settings.json` is missing, the NRO creates it with `"ShowFpsCounter": false`. The FPS counter and graph stay hidden unless that field is `true`. A UTF-8 BOM on `Settings.json` is accepted, and `"ShowFpsCounter": true` is kept. A failed load of an existing `Settings.json` does not rewrite that file. HP2 detection accepts `Game.exe` / `HP2.exe` without matching a checksum. The release NRO has no NX2 Capture, shows an English copyright splash with `Press A to continue`, opens the HP2 front end on that A press, and embeds an original NRO icon.

The published NRO keeps:

- write-through save packages (`PackageStreamWriter::WriteBytes` writes the temp file during serialize)
- authored live particles on the spell-training pattern
- ZR-release hitch gate (`SwitchStartupClickTrace()` returns false)
- left stick movement and right stick camera

Game files are not in this repository. Users copy their own install to `sdmc:/switch/flipendo2/games/HP2/`. If `Settings.json` is missing or `SearchList` is empty, the NRO uses `"SearchList": ["sdmc:/switch/flipendo2/games/HP2"]`. If `Settings.json` is missing, the NRO creates it with `"ShowFpsCounter": false`. See `README.md`.

| Milestone | Status |
| --- | --- |
| Switch compile and NRO packaging | Done |
| Vulkan present, pad, touch, audio | In the playable NRO |
| Playable HP2 | Playable after supplying user-owned game files |

Pins:

- SurrealEngine `e679ce6f9f914eef3209b484971aa56bceb4d54b`
- Flipendo desktop base `v1.11`
