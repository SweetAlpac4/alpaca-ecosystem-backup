# Isolated feasibility and microbenchmark results

Date: 2026-12-19. Branch: `research/ghostty-native-workspace`.

## Direct Kitty graphics and Pinfetch

Ghostty 1.4.0 GTK rendered the Ayame GIF through Pinfetch's one-shot `preview()` path with no tmux variables set and no tmux server. The probe used the existing Pinfetch Python module and image file, a fresh Ghostty process, temporary HOME/XDG paths, and a private Xvfb display. Two captures 1.2 seconds apart differed by 64,944 pixels, confirming animated frames. The direct `kitten icat` control also rendered successfully (57,057 changed pixels in the prior direct-icat capture pair). This confirms direct Kitty file transfer, placement and GIF playback in Ghostty GTK.

Validated: image placement at 34×10 cells, direct file transfer, animated frame updates. Not yet validated: transparency over the production background, deletion/cleanup, terminal resize, Sonora cover and spectrum artwork, Calico's multi-image animation/combining placeholders, and the persistent Pinfetch panel lifecycle. The persistent Ghostty code still requires tmux for split identity, resizing, visibility, image deletion wrapping and Calico/Sonora transport. Therefore image protocol compatibility does not itself complete a no-tmux migration.

## Native workspace prototype

`native-prototype.ghostty` passes `ghostty +validate-config` when placed in a disposable XDG config. The key sequence Ctrl+B then `n` creates the top/bottom split; Ctrl+B then `s` creates a right split in the lower pane. Chained resize actions put the top near one quarter of the window and the lower right near one third. `native_workspace_probe.py` triggers the actions under private Xvfb and captures three native Ghostty surfaces in `native-workspace.png`.

This replicates the geometry closely enough for feasibility. The existing Pinfetch and Sonora code still cannot open, find, resize, toggle or close a specific Ghostty surface from an external process. Native keybind actions support user-driven surface layout but do not expose the GTK 1.4 remote-control API needed by current orchestration. Persistent Codex sessions and automatic shell startup also remain unverified.

## Three-way resource microbenchmark

Each sample used a fresh Xvfb + Ghostty GTK 1.4 window, temporary HOME/XDG directories, clean tmux environment variables, a 120×40 PTY, and a deterministic 10 Hz truecolor redraw workload with an RGB clear-to-end-of-line sequence, emoji, combining mark and CJK text. Run duration was 30 seconds; three repetitions per configuration. Processes were Ghostty, Xvfb, workload, and a private tmux server when applicable. Metrics are aggregate across those PIDs; Ghostty/Xvfb software rendering dominates totals. CPU is process CPU time divided by 29 seconds, expressed as percent of one core, and can exceed 100% because several processes run concurrently.

| Configuration | Startup median | Aggregate PSS start → end | PSS growth | USS growth | SwapPss | CPU median | Extended grid bytes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Installed tmux 3.6a | 1.416 s | 234.8 → 285.4 MiB | +50.5 MiB | +49.7 MiB | 0 | 220.4% | 2,898 → 2,898 |
| tmux 3.6a + `fedd4440` | 1.416 s | 232.7 → 285.5 MiB | +52.9 MiB | +52.0 MiB | 0 | 218.3% | 2,898 → 2,875 |
| Ghostty native, no tmux | 1.415 s | 232.6 → 284.0 MiB | +51.5 MiB | +50.7 MiB | 0 | 182.0% | not applicable |

The tmux backport reduced the visible allocated extended-cell array by one entry (23 B) after 30 seconds, consistent with reusing an existing slot. The chosen workload did **not** reproduce sustained extended-cell growth in the installed binary; it therefore does not establish whether the local package already has the upstream fix in another form, nor does it validate leak elimination. Installed Debian/Ubuntu changelog does not list the backport, and pristine 3.6a source lacks it.

Native mode used three sampled processes versus four for tmux configurations. Startup medians were effectively identical. CPU was lower by about 17% in native mode in this software-renderer test, but this is not an N100 hardware result and includes Xvfb/Ghostty overhead. Aggregate PSS/USS growth was similar for all three cases, dominated by the renderer/Xvfb path; no tmux memory savings can be claimed. SwapPss stayed zero. These PSS/USS growth values are allocations retained during a short run, not proof of a leak. Cgroup memory, shared-memory breakdown and disk writes were not measured.

### Limits and next benchmark

This container host is not confirmed to be the target Intel N100 / Ubuntu 26.04.1 / 7 GiB machine. Xvfb uses software rendering and is not suitable for a GPU or visual smoothness comparison. The simulated workload is not Codex itself and did not trigger the historical growth mechanism, so the short A/B is a harness check, not a performance decision. The existing 30-minute Pinfetch/Sonora baseline in `docs/terminal-performance.md` is relevant context, but it compares Pinfetch revisions, not these three architectures.

The user authorized up to 30 minutes per scenario. A target-device 30-minute run should follow only after using actual Codex/Pinfetch/Sonora redraw workloads and confirming the extended-grid sampler observes the expected bug. No long run is needed to validate the GTK native split API or direct GIF protocol, and no target-device benchmark has been performed in this phase.

## tmux backport build

`tmux-rgb-cell-fix.patch` is the exact upstream commit `fedd4440f0760ba55a0aff2f917ccc033b930ade` (one-file patch, no prerequisite commits) applied to the official tmux 3.6a release source. The isolated binary is at `tmux-fixed-install/bin/tmux` and reports `tmux 3.6a`. Build dependencies were downloaded and unpacked under the research directory only; no packages were installed and `/usr/bin/tmux` was not replaced. Each benchmark server used an explicit unique `-S` socket, then was killed and removed at run cleanup.

## Recommendation

Keep tmux as the production fallback while prototyping native user-driven workspaces. Direct GIF display and a close native layout are feasible, but Pinfetch/Sonora automation and lifecycle parity are incomplete. The short microbenchmark shows no stable RAM reduction and is not representative enough to justify migration. The backport addresses a known tmux grid defect, but measured benefit in this workload is only one cell. A long target-device comparison must use a workload that first reproduces the grid growth.
