# Porting Harry Potter 2 (Flipendo / SurrealEngine) to the original Nintendo Switch

Russian version: [PORTING.ru.md](PORTING.ru.md)

Standalone note for the repository `cyberpunkych/hp2-nx`. It repeats the shared process, so you need no other file. Written on 2026-12-30 from the project notes and the public repository.

This is a handoff for an agent that will port a similar PC game from the Unreal Engine 1 era to the original Switch. It covers *Harry Potter and the Chamber of Secrets* (PC, 2002). It is the best-measured of the Harry Potter ports.

Evidence labels used in this file:

- **Measured / hardware**: a number or result recorded from a console run.
- **Host**: seen only on a PC build or by static inspection. Not proof for the console.
- **Source**: read from the published source tree on 2026-12-30.
- **Release text**: stated in a GitHub release or README.
- **Not measured / not verified**: nobody recorded a result. Treat it as an open question, not as a pass.

## 1. Status in one page

| Item | Value |
| --- | --- |
| Repository | [cyberpunkych/hp2-nx](https://github.com/cyberpunkych/hp2-nx) |
| Upstream | [Flipendo](https://github.com/kroplabeskidu/flipendo) on [SurrealEngine](https://github.com/dpjudas/SurrealEngine), pinned at `e679ce6f9f914eef3209b484971aa56bceb4d54b` |
| Made from | [hp2-nx2](https://github.com/cyberpunkych/hp2-nx2) at `848fe03` (game) and [hp1-nx](https://github.com/cyberpunkych/hp1-nx) at `5307120` (original Switch parts) |
| Latest release checked (2026-12-30, 02:30 Moscow time) | `v1.0.3`, commits `d354f63`, `88d71ef`, `a708354` |
| NRO | `Flipendo-HP2-Switch.nro`, 33075024 bytes, SHA-256 `8d269018d70fe1c82e6f5ea1cafb09025b314697297e7064cb212cd64243f79c` |
| Speed at stock clocks, 1280x720 | Indoor Entrance Hall 48.1 FPS, outdoor Willow 45.2 FPS on an optimised test build |
| Known limits | Crowded wide hall about 30 FPS; the first frame of a cutscene still hitches |
| Not measured | Full playthrough, docked mode |

| Release | What changed |
| --- | --- |
| `v1.0.0` (2026-12-29) | First public build |
| `v1.0.1` (2026-12-29) | Castle and grounds keep their state |
| `v1.0.2` (2026-12-29) | Loads no longer slow down during a session |
| `v1.0.3` (2026-12-29) | No crash when starting a new game after a second launch from the same hbmenu |

## 2. The process in order

1. Copy the Switch 2 port of this game to a new tree and add the original Switch build files from the first game.
2. Change every path to `flipendo2-nx`. Remap old paths that users may copy over.
3. First launch with logging on. Then splash, menu, new game, save, load.
4. Fix controls that depend on frame rate.
5. Measure by stage at stock clocks and optimise the largest item. Repeat.
6. Remove single stalls: footsteps, cutscene starts, music.
7. Check cutscene cameras after slowing down hidden objects.
8. Test long sessions: many loads, hub levels, exit and restart.
9. Publish, then fix one problem per release and state what was tested.

## 3. Original Switch environment: toolchain, launch, limits

### Toolchain

| Item | Value |
| --- | --- |
| Docker image | `devkitpro/devkita64:20260219` (public) |
| Environment | `source /opt/devkitpro/switchvars.sh`, compiler wrapper `aarch64-none-elf-cmake` |
| Vulkan | Turbo Switch Vulkan 2.0, a static NVK build: `third_party/turbo-switch-vulkan/lib/libvulkan.a` |
| That library | 123225474 bytes, SHA-256 `0490c8780d04253e03c2af5cc14465680f60d9e2fab00ccbba3cbb2a92fc75a8`. Too large for GitHub, so it is git-ignored. You must place it yourself before building. |
| Vulkan headers | Official Switch 1 portlibs have none. Use the engine's own Khronos headers. |
| Build command | `bash tools/switch/build-switch.sh` |

The build stops with a clear message if the Docker image or `libvulkan.a` is missing. Both have happened.

### Launching homebrew

1. Boot Atmosphère. The test console was an Erista unit on firmware 18.1.0 with Atmosphère 1.12.2.
2. Hold **R** while starting an installed title. hbmenu opens with full application memory.
3. Start the NRO.
4. Album or applet mode cannot run the game. The NRO checks `appletGetAppletType` and shows a message instead of dying later.

### Hardware budget

| Item | Value |
| --- | --- |
| Handheld stock clocks | CPU 1020 MHz, GPU 307 MHz, memory 1331 MHz |
| Output used | 1280x720 |
| Frame budget | 33.3 ms for 30 FPS, 16.7 ms for 60 FPS |
| Usual limit | CPU. In the first HP1 measurements the fence wait was 0 ms. |

Do not plan to fix performance with clocks. See the clock section below.

## 4. How this port was made: from the Switch 2 port to the original Switch

The direction matters. The Harry Potter ports were **first made for Switch 2 and then brought back to the original Switch**. The older console did not provide a base to copy from.

What was reused: the engine patches, the platform layer (window, pad, touch, splash, `audout` sound), the game code and the settings format. What was replaced: the toolchain, the Vulkan library, the paths, the log key, and everything related to speed.

| Step | Where |
| --- | --- |
| 1. Reset the pinned engine and apply `src/surreal-patches/` | `tools/apply_patches.sh --reset` |
| 2. Apply the original Switch changes on top | `tools/switch/apply-switch1-overlay.sh`, then `tools/switch/apply-switch1-performance.py` |
| 3. Compile with `FLIPENDO_SWITCH1=ON` | `tools/switch/docker-switch-build-inner.sh` |
| 4. Package | `tools/switch/package-nro.sh` |

**Trap:** `FLIPENDO_SWITCH1` also turns on `FLIPENDO_SWITCH2`. Any limit, counter or diagnostic written for Switch 2 is active here unless you exclude it. This leaked particle caps into test builds and an always-on FPS counter into the first two releases of the first game.

**Trap:** the overlay edits files after patching, by text replacement. If you change a patch, build again from a clean reset and check that every edit still applies.

```bash
git clone --recursive https://github.com/cyberpunkych/hp2-nx.git
cd hp2-nx
# put libvulkan.a at third_party/turbo-switch-vulkan/lib/
bash tools/switch/build-switch.sh          # -> dist/switch/Flipendo-HP2-Switch.nro
```

### SD card layout and settings

```text
sdmc:/switch/Flipendo-HP2-Switch.nro
sdmc:/switch/flipendo2-nx/SurrealEngine/Settings.json
sdmc:/switch/flipendo2-nx/games/HP2/      System, Maps, Textures, Sounds, Music (your PC copy)
sdmc:/switch/flipendo2-nx/games/HP2/Save/ slots Slot1-Slot6
```

If `Settings.json` is missing, the NRO creates it with that folder. `"ShowFpsCounter": true` shows the counter and graph. `"SwitchLog": true` turns on `startup.log` and `SE-Log-LastRun.txt`. Only `System/Game.exe` is recognised, with any checksum; `HP2.exe` is not found.

Controls: left stick moves, right stick looks, **R jumps**, ZR or touch clicks and casts, A is Enter, B and Plus are Escape, X is Space, L held runs the game 2.5 times as fast.

## 5. Lessons from the first original Switch build of this engine

These were found on the first game of the series and were already fixed in the code this port started from. They are repeated because a new port will meet them again. The numbers and place names come from the first game.

### Lost effects

The player's trail in spell training disappeared. Particle caps written for speed on Switch 2 exempted systems with a `Pattern`, but this trail (`TemplateSparkle01`, drawing `DrawBadPoint` and `GoodDrawPoint`) has no `Pattern` and is meant to live for 60 s. The caps set both its live count and its `ParticlesMax` to 6, so drawing stopped after a short trail. Lesson figures are now exempt by class. The first explanation, about pattern systems, was wrong for this console. Look at the finished figure on the console after every cap you add.

### Frame time: what was expensive

| Finding | Evidence | Fix |
| --- | --- | --- |
| Holding a spell dropped 47 to 28 FPS | Timers per stage | A search for visible actors ran a full line trace for each one. A BSP-only line check brought it to 0.4 ms or less. |
| Outdoor drawing slow | Counters | Two bugs in the software visibility code: wrong edge clipping in the non-SSE path and wrong span merging (1991 of 20000 random cases). Fixing them cut visible surfaces from 959 to 891 and from 263 to 220. |
| Too many spans | Counters | Skip triangles already covered (101104 to 73110 spans). Merge sky spans (14705 to 1174). |
| Fog lights | Host timer, 0.90 to 0.09 ms | Reject lights that cannot touch the surface |
| Visibility buffer larger than the screen | Source | 2048x1080 down to 1280x720 |

ARM uses the scalar path, not SSE. Test that path on the PC as well, with random input against a simple reference.

### Clocks are not a solution

A clock request was reset to stock within a second. Holding it every frame gave about 31 FPS at the gate and 24-26 at the hut, then the clock services failed: `pcv` died with `OutOfSessionMemory`, followed by `ptm` and `hoc-clk`, an overclock module installed on that console. All clock code was removed.

### Spikes made by the profiler

Once a second a frame took 57.6-69.8 ms. The cause was the timing log itself: three flushes to the SD card. Moving it to a writer thread caused a startup crash with the text "error": `std::thread::detach` throws on this platform. The thread is now joinable. Logs are off unless `"SwitchLog": true`.

### A one-second stop near a ledge

Entering part of a level froze the game for 1058.5 ms, of which `audio=1015.2`. The first guess (voice sounds) was wrong. Logging the sound name showed the first decode of `AMB_cave1`, a 43.73 s stereo ambient sound. All ambient sounds of the level are now decoded during loading, and the owner confirmed the fix.

### Dialogue lost its last word

Voice clips are MPEG Layer II with zero padding after the last frame, so the decoder stopped early: 1387 of 1395 clips in the first game were short by up to 0.522 s. The loader now trims to the last whole frame and reads until the decoder stops. The fix is in `0210-hp1-dialog-length.patch`.

### Inherited from the Switch 2 work

- Saves write each step through to `SaveN.tmp`. A version that kept the package in memory hung on Switch 2; do not bring it back.
- The old save is removed before `rename`.
- One stick, one job: left moves, right looks. Aiming and cursor speed are timed, not per frame.
- The splash appears only in the launch window and closes on A.
- A BOM in `Settings.json` is stripped.

## 6. Test loop on the original Switch

- **Large files over USB, small files over Wi-Fi.** Use DBI in MTP mode for the NRO and game data. Use the remote kit for logs and settings.
- **Remote kit:** [nx-autodev](https://github.com/SebasKitten/nx-autodev) 0.9.0. The PC tool `swkit` can take screenshots (`shot`), press buttons (`press`), open hbmenu with full memory (`launch`), send an NRO (`run`) and close a title (`close`).
- **Trust screenshots, not the screen classifier.** `launch` and `close` failed on a Russian HOME screen because it was classified as `other`. Closing by hand is HOME, X, A.
- `launch` stops at hbmenu. Picking an NRO already on the card still needs button presses and a screenshot.
- Button presses have no acknowledgement. Take a screenshot after each important one.
- **Read the file back and compare SHA-256** after every copy.
- Back up `Settings.json` and saves, and confirm they are byte-identical after the test.
- A black screen that returns to hbmenu without an Atmosphère crash report usually means a handled startup error. Turn on the log (`"SwitchLog": true`) before guessing.
- Keep every NRO that ran on hardware under its hash.

## 7. Diagnosis rules

1. **Match the log to the build.** Check for a string that only the new build prints.
2. **Measure the measurement.** A once-a-second timing log with three flushes produced the very spikes it was reporting.
3. **Attribute by stage, then by call.** Split a slow frame into tick, draw, audio and wait. Then log the one slow function with its argument, for example the sound name.
4. **Host milliseconds are not Switch milliseconds.** Use the PC for correctness and counts. Decide speed on the console.
5. **Same save, same place, same duration.** FPS from two different rooms cannot be compared.
6. **A first guess is only a guess.** Two confident ones on this project were wrong; both are described in this file.
7. **Revert what does not help.** A change with no measured gain is only risk.

### Platform rules

- `std::thread::detach` throws. `pthread_detach` in libnx always returns 88 (ENOSYS), so libstdc++ throws `std::system_error`; the visible message may be only `error`. Keep threads joinable and join them at exit.
- A thread that is still alive at exit keeps heap pages of its stack blocked. hbmenu starts the next homebrew in the same process with the same heap, so the **next** launch can crash. Join every worker.
- `rename` does not replace an existing file. Remove or move the old one first.
- `std::filesystem::copy_file` leaves an empty file. libstdc++ truncates the target, then calls `fchmod`, which the SD driver refuses, and returns before any data is copied.
- Flushing a log line is an SD write. Keep logs off by default.
- Strip a UTF-8 BOM from settings files.

## 8. First launch and controls

**Black screen, then back to hbmenu, no crash report.** With the log on, the message was clear: the old settings file still pointed to the Switch 2 folder `sdmc:/switch/flipendo2/games/HP2`. The port now rewrites that entry to `flipendo2-nx`.

**Camera turned half as fast.** The stick sent up to 12 mouse counts *per frame*, tuned at 60 FPS. At 30 FPS the turn was half as fast. Counts are now scaled by frame time times 60. Check every per-frame input when the frame rate changes.

**"Jump does not work."** The tester pressed X. Jump is on R in this game. It was a test mistake, and a change that moved jump was reverted. Read the key map before you file a bug.

## 9. Performance

### The wrong conclusion

The first pass compared stages on a PC, found nothing "clearly wasted", and concluded that about 30 FPS was the ceiling at stock clocks. Two days later the same scenes ran at 45-48 FPS. **Many small costs add up. Do not call a ceiling from a host profile.**

### Results at stock clocks

| Scene | First build | Optimised | After the outdoor pass |
| --- | ---: | ---: | ---: |
| Indoor, Entrance Hall | 22.8 FPS | 46.5 FPS | 48.1 FPS |
| Outdoor, Willow | not measured in this scene | 37.3 FPS | 45.2 FPS |

What did it, in `tools/switch/apply-switch1-performance.py` (the `-O3` flag is set in `src/flipendo-platform.cmake`):

- `-O3`, inlined matrix code, caches for rotations, bounds, skeletal geometry, collision, script event lookup and textures.
- Software visibility buffer 640x360. The picture stays 1280x720.
- Lighting and fog only for vertices of visible triangles.
- GPU fence wait moved later, so the GPU works while the next step is simulated. Three swapchain images.
- The scene image is presented directly, without a full-screen copy. Writes to an unused attachment are off.
- Pickups, decorations and distant hidden characters update less often, with accumulated time.

### Footsteps: a stall every step

Moving sideways made red bars on the graph. `Actor.MakeNoise` took 33-35 ms: for each of 466 characters it traced a line to see whether they could hear Harry. None of them had a hearing function. Skipping those, in `tools/switch/apply-switch1-overlay.sh`, cut it to 0.41-0.45 ms. Frames over 33.3 ms while moving: 3.67% down to 0.23%.

### Cutscenes

| Change | Result |
| --- | --- |
| Load cutscene files and dialogue during the loading screen; music on one background worker; common script operations in native code | Frames of 33.3 ms or more: 49 of 5699, later 4 of 3425 (different routes and lengths) |
| Skip unused light lists; update props and lights less often during cutscenes | House Point Ceremony: 49-64 slow frames, later 26-27, over about 17 s |
| Decode dialogue in the background, faster parsing | First ceremony frame 134.5 to 79.6 ms |
| Batch skeletal triangles | No gain. Removed. |

- One build crashed when music started, because it detached a thread. This platform does not support `detach`.
- The first two ceremony builds had no effect because the code did not recognise the class `CutScriptDisk`. **Check that your optimisation is active before you judge it.**
- Preloading costs loading time: about 330 ms in the clean build.
- Wide views of the crowded hall stay near 30 FPS.

### The speed fix that froze the camera

Slowing down hidden objects also slowed the invisible objects that carry the cutscene camera. The camera stood still for most frames, then jumped. The camera and everything that drives it now update every frame.

| Measured scene | Still frames before | After | Cost |
| --- | ---: | ---: | --- |
| House Point Ceremony | 79-82% | 0% | 50.9 to 49.7 FPS |
| Crime scene, two long moves | 77-79% | 0% | 43.2 to 42.6 FPS |
| Crime scene, slow push-in | 81% | 4% | same scene |

**FPS cannot show this fault.** Measure whether the camera moves on each frame.

## 10. Long-session bugs

### Loads became slower each time

| Load | Before | After |
| --- | ---: | ---: |
| First save load | 12.6 s | 12.0 s |
| Ninth in a row | 25.1 s | 10.0 s |
| Grand Staircase after ten level changes | 40.9 s | 15.0 s |

The main thread was sampled every 5 ms. The memory library asked the driver how much memory was free each time graphics memory was created or freed. The driver answered with `mallinfo()`, which walks every free block in the heap, and the heap kept splitting. Heap size reached about 3.1 GB. The fix (`0006-switch1-load-time.patch`) does not enable the memory-budget query and keeps empty blocks between levels. The first change alone gives nearly all of the gain: 10.2 s at the ninth load. These times come from a build with test switches. About 26 MB per reload is still never released.

### The castle forgot what you did

Hub state lives in `*_pa.usa` files. The copies were empty, because `std::filesystem::copy_file` truncates the target, then fails on `fchmod`, which the SD driver refuses. The fix is `src/knowwonder/KWSafeFile.*` and `src/hp2/HP2HubFiles.cpp`: write `<name>-new.<ext>`, check the size, move the old file to `<name>-old.<ext>`, move the new one into place, and recover leftovers at startup. If a save fails, the slot keeps the level state of its last good save. Tests are in `src/tests/TestHubFiles.cpp`. State lost earlier cannot be restored.

### Crash on the second launch

Play, exit to hbmenu, start again, begin a new game: crash. Loading a save instead did not trigger it for the owner. hbmenu runs the next homebrew in the same process with the same heap. Two worker threads (sound decode and music) were still alive at exit and left 288 KB of memory blocked; the next launch could be given that memory. Both are now stopped and joined. A scripted run started six new games in a row with no blocked memory, and the owner confirmed the fix by hand.

## 11. Checklist before you call it done

- [ ] NRO structure (`HOMEBREW` at 0x08, `NRO0` at 0x10), size and SHA-256 recorded; card copy read back and equal.
- [ ] Album launch shows a message. Launch with **R** works.
- [ ] Starts with no `Settings.json`, with a valid one, with a BOM, and with the old Switch 2 path.
- [ ] Front end by pad and touch, all six slots, new game, load game.
- [ ] Camera speed is the same at 30 and 60 FPS. R jumps.
- [ ] Walk sideways for a minute: no red bars.
- [ ] House Point Ceremony and one other cutscene: the camera moves on every frame.
- [ ] Open a chest in a hub, leave and return, save, restart, load: still open. No `*_pa.usa` file is 0 bytes.
- [ ] Nine loads in a row: the last is not slower than the first.
- [ ] Exit and start again from the same hbmenu, new game, at least twice.
- [ ] Frame-time record at stock clocks: indoor, outdoor, crowded hall.
- [ ] Logs and FPS counter off by default. No game files and no `libvulkan.a` in the repository.

## 12. What carries over and what does not

**To any port to the original Switch:** the toolchain image and static NVK library; full-memory check; stage timers before opinions; correctness tests for the non-SSE path; joinable threads; safe file replacement; no free-memory query on every graphics allocation; no clock overrides; logs off by default.

**To another UE1 / SurrealEngine game:** engine patches `0003`-`0005` and `0010`, the visibility fixes, ambient-sound preloading, the smaller visibility buffer, the noise check.

**Check again for each game:** which hidden objects drive the camera, which effects rely on capped particles, front end and save format, executable name, audio formats, paths.

**Does not carry over:** FPS figures, class names used for exemptions, map names, and Switch 2 facts such as six cores for the game or 1080p presets.

## 13. Publishing

1. Get the owner's approval for each release.
2. Publish from a clean tree. Leave out game files, `libvulkan.a`, `dist/`, logs and machine paths.
3. Attach the NRO, `SHA256SUMS` and `README.md`. Put SHA-256 and size in the README.
4. Download the published NRO and compare it with the tested file.
5. Say which file was tested. If measurements come from a build with extra logging, say that too.
6. Rebuilds do not match byte for byte: the NRO embeds the `git describe` version, some source paths, file times inside `SurrealEngine.pk3`, and a linker build id.

## 14. Open questions and thin evidence

- Slot 3 was labelled Empty, but choosing it asked to replace a game, and B did not cancel. Not fixed.
- Crowded wide halls stay near 30 FPS, and cutscene starts still hitch.
- A memory leak of about 26 MB per reload and 30-40 MB per level switch remains.
- The two black screens in the owner's videos were not measured with the load fix.
- Many figures come from test builds with extra logging, not from the exact release file.
- Docked mode and a full playthrough are not recorded.

## 15. Where the evidence came from

Project notes: the `hp2-switch1-*` series (build, first launch, playtest, controls, FPS, strafe stutter, cutscenes, ceremony, load slowdown), `hp1-switch1-nro.md`, `nx-autodev-direct-commands.md`, and the `flipendo-*` series for the shared engine. Public text and source: this repository, read on 2026-12-30. The project notes are private and are not in this repository. No new console run was made for this file.
