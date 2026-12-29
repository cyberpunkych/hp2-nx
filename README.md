# Flipendo for the original Nintendo Switch — Harry Potter 2

This repository is the original Nintendo Switch port of [Flipendo](https://github.com/kroplabeskidu/flipendo) for KnowWonder's **Harry Potter and the Chamber of Secrets**, built on [SurrealEngine](https://github.com/dpjudas/SurrealEngine).

**You need your own copy of the game.** This repository and the release NRO contain no Harry Potter maps, packages, music, textures, movies, or other purchased game files.

Flipendo's own code is GPL-3.0. `src/engine/` is SurrealEngine (zlib). Harry Potter is a trademark of Warner Bros. Entertainment. Game data is copyright EA / KnowWonder and is not included.

The Switch 2 port is a separate repository: https://github.com/cyberpunkych/hp2-nx2
The HP1 original Switch port is a separate repository: https://github.com/cyberpunkych/hp1-nx

## What the release contains

A GitHub release for this port contains only:

| File | Purpose |
| --- | --- |
| `Flipendo-HP2-Switch.nro` | Playable homebrew binary. SHA-256 `7222d0273a9cfb24c9829a995462a850e8e848df3c79b110903a321a9534f3a0` (33070928 bytes). Romfs inside the NRO holds original SurrealEngine UI resources (`SurrealEngine.pk3` and Noto fonts) and the copyright splash, not game data. |
| `SHA256SUMS` | Checksums of the NRO and this README. |
| `README.md` | These instructions. |
| Release bundle `.zip` | The same three files in one archive. |

Do not attach maps, packages, music, textures, movies, `Game.exe`, `HP2.exe`, or a dumped game folder.

Logs stay off unless `Settings.json` sets `"SwitchLog": true`. The FPS counter and FPS graph stay hidden unless `Settings.json` sets `"ShowFpsCounter": true`. On launch this NRO shows an English copyright splash that names cyberpunkych and https://github.com/cyberpunkych/hp2-nx. The splash stays until A is pressed and shows the prompt `Press A to continue`. That A opens the HP2 front end: New Game, Load Game, Options, and Quit, with save slots. The homebrew icon is the original Chamber of Secrets drawing from the Switch 2 port. Neither image uses purchased game art.

The copyright splash source is `tools/switch/release-art/copyright-splash.bmp`. The NRO icon source is `tools/switch2/release-art/nro-icon.jpg`.

Start this homebrew by holding R and launching a title. Album / applet mode cannot run the game.

## Supply your own game files

Copy the install folder from a PC copy of **Harry Potter and the Chamber of Secrets** (2002). The folder must contain at least:

```
HP2/
  System/     Game.exe, *.u, *.ini, *.int
  Maps/       *.unr
  Textures/   *.utx
  Sounds/     *.uax
  Music/      *.umx
```

Only `System/Game.exe` is recognised. A copy whose exe has another name, such as `HP2.exe`, is not found.

On the original Switch SD card, place that folder at:

```
sdmc:/switch/flipendo2-nx/games/HP2/
```

Runtime files stay under `sdmc:/switch/flipendo2-nx`, so this NRO can sit beside the HP1 original Switch port in `sdmc:/switch/flipendo-nx`.

The engine looks up the folder from `Games.SearchList` in:

```
sdmc:/switch/flipendo2-nx/SurrealEngine/Settings.json
```

If that file is missing, or `SearchList` is empty, the original Switch NRO uses exactly:

```json
"SearchList": ["sdmc:/switch/flipendo2-nx/games/HP2"]
```

A leftover Switch 2 `SearchList` entry `sdmc:/switch/flipendo2/games/HP2` is rewritten to `sdmc:/switch/flipendo2-nx/games/HP2`.

A working example is in [`tools/switch/Settings.json.example`](tools/switch/Settings.json.example):

```json
{
  "Games": {
    "LastSelected": 0,
    "SearchList": ["sdmc:/switch/flipendo2-nx/games/HP2"]
  },
  "RenderDevice": {
    "Antialias": "MSAA4x",
    "Bloom": false,
    "BloomAmount": 128,
    "Gamma": "D3D9",
    "GammaCorrectScreenshots": false,
    "Hdr": false,
    "HdrScale": 128,
    "Light": "Normal",
    "Type": "Vulkan",
    "UseDebugLayer": false,
    "UseVSync": true
  },
  "ShowFpsCounter": false
}
```

If `Settings.json` is missing, the NRO creates it with `"ShowFpsCounter": false` and the default `SearchList`. The FPS counter and FPS graph stay hidden unless that field is `true`. A missing field is treated as `false`. A UTF-8 BOM on `Settings.json` is accepted, and `"ShowFpsCounter": true` is kept across launches.

HP2 saves are written under the game folder's `Save/` directory, for example `sdmc:/switch/flipendo2-nx/games/HP2/Save/`.

Log files stay off unless `Settings.json` has `"SwitchLog": true`. A missing `SwitchLog` field is treated as off. With the default, the NRO writes no `startup.log` and no `SE-Log-LastRun.txt`.

## Run the NRO on the original Switch

1. Copy `Flipendo-HP2-Switch.nro` to the SD card, for example `sdmc:/switch/Flipendo-HP2-Switch.nro`.
2. Copy your game files to `sdmc:/switch/flipendo2-nx/games/HP2/` as above.
3. Leave `sdmc:/switch/flipendo2-nx/SurrealEngine/Settings.json` absent, or with an empty `SearchList`.
4. Keep `sdmc:/switch/flipendo2-nx/` writable for settings and saves.
5. Hold R, launch a title, and open Harry Potter 2 from the homebrew menu. The copyright splash stays up until you press A. That A opens the HP2 menu.

Confirm the file hash before copying:

```sh
sha256sum Flipendo-HP2-Switch.nro
# 7222d0273a9cfb24c9829a995462a850e8e848df3c79b110903a321a9534f3a0
```

Controls used on this port:

| Input | Action |
| --- | --- |
| Left stick | Move in game; move the menu cursor |
| Right stick | Look |
| R | Jump |
| ZR | Click / cast (same as left mouse) |
| A | Enter |
| B or Plus | Escape |
| L | Hold to run the game 2.5 times as fast |
| Touch screen | Move the cursor and hold click |

## Build

You need:

- Git
- Docker
- The public `devkitpro/devkita64` image. This repository uses `devkitpro/devkita64:20260219`.
- `third_party/turbo-switch-vulkan/lib/libvulkan.a`. That archive is about 118 MB, above GitHub's file limit, so it is not in this repository. Place the matching Turbo Switch Vulkan 2.0 library (SHA-256 `0490c8780d04253e03c2af5cc14465680f60d9e2fab00ccbba3cbb2a92fc75a8`) at that path before building. The published NRO already contains the linked result.

Clone with the SurrealEngine submodule, then build:

```sh
git clone --recursive https://github.com/cyberpunkych/hp2-nx.git
cd hp2-nx
bash tools/switch/build-switch.sh
```

`tools/switch/build-switch.sh`:

1. Resets the pinned SurrealEngine submodule and applies `src/surreal-patches/`.
2. Applies the original Switch overlay in `tools/switch/apply-switch1-overlay.sh`, then the performance and cutscene camera changes in `tools/switch/apply-switch1-performance.py`.
3. Cross-compiles inside `devkitpro/devkita64`.
4. Packs original SurrealEngine UI resources into `SurrealEngine.pk3`.
5. Writes `dist/switch/Flipendo-HP2-Switch.nro`.

A rebuild is not expected to match the published SHA-256 byte for byte. The NRO embeds the `git describe` version of the checkout, a few source paths, the file times inside `SurrealEngine.pk3`, and a linker build ID.

Do not commit game files. `.gitignore` already rejects `*.u`, `*.unr`, `*.utx`, `*.uax`, `*.umx`, and `*.usa`.

## Source layout

| Path | Role |
| --- | --- |
| `src/knowwonder/`, `src/hp1/`, `src/hp2/` | Flipendo game code, including the HP2 front end |
| `src/engine/` | SurrealEngine submodule |
| `src/surreal-patches/` | Flipendo engine patches |
| `tools/switch/` | Original Switch NRO build scripts and copyright splash |
| `tools/switch2/release-art/nro-icon.jpg` | Original NRO icon |
