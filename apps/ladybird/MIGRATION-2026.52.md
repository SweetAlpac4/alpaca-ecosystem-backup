# Ladybird 2026.52.0 migration

The launcher now uses the official Ubuntu amd64 package `2026.52.0-1~ubuntu26.04` through `/usr/bin/ladybird`. The manual 2026.51.2 installation remains on disk for reference. The installer and launcher switch leave existing profile files and APT-managed files alone.

The executable's RUNPATH is `$ORIGIN:$ORIGIN/../lib`. Its loader resolves Qt Core, GUI, Widgets, Positioning and DBus from `/usr/lib/x86_64-linux-gnu`, with QtCore reporting 6.10.2 through `qVersion()`. The directory under `/opt/ladybird/lib` contains bundled non-Qt libraries. The previous plugin already targeted Qt 6.10. Its replacement was built against the matching Ubuntu 6.10.2 SDK to adapt the widget integration. A fresh browser release using the same runtime can reuse this compiled plugin after the isolated compatibility probe succeeds.

The upstream 2026.52.0 source contains the explicit descriptor close added by [b8403019](https://github.com/LadybirdBrowser/ladybird/commit/b8403019a47915331b2e0a472f15cfacbf83247d). The installed `ladybird-gpu` (build ID `23a98cf27cdb4a94d849000173ef94eae06dab1b`) populates `EGL_DMA_BUF_PLANE0_FD_EXT` from the descriptor stored at `-0x17c(%rbp)`, imports using target `0x3270` at `0x59302f`, then passes that descriptor to `close@plt` at `0x593116` before branching on the import result. `dpkg -V ladybird` reports no differences. The GUI performance run uses CPU painting, so it does not measure GPU descriptor retention.

## Temporary-profile validation

- Confirmed the traffic lights and original RAMtop cat in the horizontal layout and the expanded left sidebar. The cat's context menu returned RAMtop's PSS and process snapshot.
- Exercised native manual hibernation across two sites. The moon marker appeared, and reselecting the tab restored its contents. The process tree went from 9 processes and 51 threads to 7 and 41, then returned to 9 and 51. PSS went from 176.3 MiB to 151.3 MiB and back to 177.9 MiB.
- With the production build set to a one-minute native idle timeout, automatic unloading reduced the tree from 9 to 7 processes and PSS from 164.3 to 139.6 MiB. Selecting the tab brought the tree back to 9 processes and 166.4 MiB. A separate test build with a simulated 5% available-memory reading and an accelerated clock also unloaded one eligible tab and restored it on selection.
- Confirmed that a background tab sharing its renderer with the visible tab offered the blocked-action explanation. With two hidden tabs on that renderer, the menu counted the other tab before offering to unload the group. Automatic adaptation uses only the native single-tab action.
- The offline ChatGPT extension fixture passed. A new tab in a disposable profile loaded the existing Rosé page through the loopback socket, and the HTTP body matched the locally rendered file. The existing Ghostty path unit and socket were active.
- Validated install and reapply in a disposable home, restored the preexisting command symlink and desktop file twice, and exercised stock fallback with a deliberately overridden loader environment. The daily profile settings checksum was identical across launcher activation.

## APT versus Rosé performance

Three paired runs on Intel N100 used fresh self-contained profiles in Xvfb, the same local HTTP fixture and forced CPU painting. The active sample used a continuous Canvas 2D animation. The table reports medians. CPU is the sum over the browser process tree as a percentage of one logical core over about four seconds. Memory comes from `smaps_rollup` and USS is the sum of private clean and dirty pages. Startup ends when the first document title appears. Navigation ends when the next title appears after Return in the address bar. The title observer sampled about every 25 ms.

| Metric | APT | Rosé |
| --- | ---: | ---: |
| Startup | 389 ms | 451 ms |
| Navigation | 29 ms | 32 ms |
| Idle CPU | 0.25% | 0.49% |
| Active CPU | 36.0% | 37.5% |
| Idle PSS / RSS / USS | 129.9 / 324.5 / 69.8 MiB | 130.5 / 325.3 / 70.2 MiB |
| Active PSS / RSS / USS | 138.8 / 339.6 / 75.6 MiB | 139.4 / 340.2 / 76.2 MiB |
| Idle processes / threads | 7 / 41 | 7 / 41 |
| Active processes / threads | 7 / 43 | 7 / 43 |

The runs showed a roughly 62 ms startup cost and no additional resident processes or threads. The active CPU range across Rosé runs was 35.5–43.5%. The short samples and Xvfb setup limit conclusions about native Wayland responsiveness and GPU workloads.

See the [installer and rollback instructions](README.md).
