# Alpaca terminal architecture audit: Ghostty native workspace vs tmux

Date: 2026-12-19 (Asia/Jakarta)
Repository baseline: `053e9da` on `main`; research branch: `research/ghostty-native-workspace`.

## Decision from the evidence collected so far

Do not migrate the production workspace yet. Ghostty 1.4.0 GTK has native splits, tabs, sizing, focus navigation, zoom and close actions, so tmux is not inherently required for a static multi-pane layout. However, the current Alpaca Pinfetch/Sonora interaction depends on tmux pane discovery, dynamic split creation/removal, hooks, options, key tables, status messages and passthrough. Ghostty's documented CLI starts windows/tabs but does not expose an external IPC API to construct/manage a split tree. Native automation from an independent process is therefore the key unresolved blocker. A user-triggered native layout using chained Ghostty actions is feasible; a full programmatic equivalent needs a Ghostty app API integration or retained tmux.

The most plausible end state is hybrid only if persistent Codex sessions are required across terminal closure. That requirement has not yet been established. For the currently integrated dashboard (Pinfetch + workspace + Sonora), tmux provides both multiplexing and orchestration; a native replacement is a meaningful project, not a config-only substitution.

## Environment and method

Installed terminal: Ghostty 1.4.0, `.gtk` runtime, OpenGL renderer; installed tmux 3.6. Local host/kernel is not the stated Ubuntu 26.04.1/N100 target, so measurements from this host must not be represented as target-device benchmarks. Production Ghostty/Zsh/tmux configuration was not changed. No active terminal processes were signalled or attached to. A research branch was created from the clean main worktree. `kitty-pinfetch` was inspected read-only at local branch `fix/ghostty-doctor-no-image` and fetched `origin/main` (upstream feature commit is `8f08717`, follow-up doctor fix `8f8e834`).

## Dependency map

| Component / use | tmux function | User requirement? | Ghostty 1.4 GTK alternative | Class / effort / risk |
|---|---|---|---|---|
| Pinfetch startup (`pinfetch ghostty`) | Private server/session, top split, shell lifecycle, env marker | Persistent header is desired; tmux itself is implementation | Ghostty split action + shell launcher; no external split-tree IPC found | Convenience; high effort to automate; risk startup/toggle parity |
| Pinfetch sizing | `window_height`, `resize-pane`, PTY resize wait | Exact auto-fit is feature | `resize_split` action is native but no target selection/control API | Convenience; medium/high; risk fit behavior |
| Pinfetch visibility | pane marker, `kill-pane`, conditional split, pane count | Toggle is desired | Native close/new split actions; external process cannot reliably identify matching split | Convenience; high; risk duplicate/stale panels |
| Pinfetch image | passthrough allowance and `tmux;` wrapping; placeholder-cell handling | Image/GIF and full quality are strict | Ghostty 1.4 release notes announce Kitty graphics protocol including animation and relative placements; direct protocol is plausible | Convenience; medium; rendering needs actual visual validation |
| Pinfetch Calico | tmux-wrapped Kitty image upload, cell-relative drawing | Animated cat is strict | Direct Kitty graphics possible in principle; coordinates and image deletion must change | Convenience; medium; risk stale image/Unicode cell mapping |
| Sonora panel | Right split, conditional close/reopen, tmux status message, mouse/key controls | Music panel is desired | Native split plus keybinds; external lifecycle and stable surface identity unavailable | Convenience; high; risk toggle/focus/cleanup |
| Background switch (`latar`) | tmux broadcast/status message and custom key | Toggle is desired | Ghostty config reload or action; existing helper reloads Ghostty process config | Convenience; low/medium, behavior needs validation |
| Pintasan/F1 and documented tmux shortcuts | tmux key forwarding, discoverability, window/pane/copy mode | Shortcut convenience; many are tmux-specific | Ghostty keybinds, command palette and tabs/split actions | Convenience; medium, muscle-memory regression |
| Mayrell/Codex | Main process is a TUI in a PTY; smoke uses private tmux server for test harness | TUI is required, tmux persistence not established | Run directly in Ghostty; native split for dashboard | Hard only for current smoke harness; runtime tmux use not found in inspected integration |
| Ramtop | GTK desktop application/popup, process scanner; no runtime tmux dependency located | App is required | Independent of terminal multiplexer | No dependency; no savings attributable |
| Session persistence | tmux server survives client/window closure | Requirement not established | Ghostty session restore/process survival behavior must be independently verified | Potential hard requirement; high risk to remove without product decision |
| GitHub contribution display | Pinfetch/Rose view toggled using window option and redraw signal | Display feature is desired | Native command/action can invoke helper, but target pane signaling lacks IPC | Convenience; medium/high |
| Process cleanup | `exit-unattached`, pane hooks, `kill-window` and panel process checks | Clean teardown is required | Shell traps/process group cleanup; Ghostty surface close terminates child PTY | Native possible; medium; orphan risk |

### Repository-specific observations

- `terminal/pinfetch/runtime/pinfetch/ghostty.py` uses a dedicated tmux server (`-L` unique socket), private config (`/dev/null`), `exit-unattached`, a `PINFETCH_GHOSTTY=1` marker, a split and per-pane option. This isolates the session from the user's default tmux server but still incurs a server and a full terminal grid.
- `terminal/pinfetch/config/ghostty.tmux.conf` owns mouse forwarding, passthrough, F1, background and GitHub toggles, Sonora sourcing, and hooks that close dashboard panes after the working pane exits.
- `terminal/sonora/config/sonora.tmux.conf` creates/labels the right pane and binds Shift+S to close/reopen it.
- `terminal/sonora/bin/spotify-panel` calls `tmux display-message`; `sonora_ui.py` explicitly reuses Pinfetch's tmux image transport and preserves extended cell slots.
- Pinfetch `image.py` uses Kitty `icat --passthrough=tmux`, uses tmux-aware placeholder placement and clears via tmux-wrapped `a=d,d=I`.
- `calico.py` emits tmux-wrapped Kitty graphics images and tmux-relative cursor positions.
- Ramtop is a GTK application and no operational tmux dependency was found in its source.
- `apps/mayrell/scripts/smoke.py` uses an isolated `tmux -S <temporary socket>` solely as a TUI smoke-test host; that test harness can instead be adapted to a PTY without changing production.
- tmux references in apps/nonton, web and wa appear in their documented/implemented browser handoff shortcuts and should be categorized separately from the workspace's core split need during a complete per-command review.

## Ghostty native capabilities: installed GTK 1.4.0

Confirmed from `ghostty --version`, `ghostty +list-actions`, local installed CLI/manpages, and official Ghostty docs/release notes:

- GTK runtime is installed; do not infer macOS functionality. Ghostty 1.4 release notes specifically say GTK can rearrange existing splits by dragging them to other splits; dragging a split out to a new window/tab is macOS-only.
- Native actions include `new_split` (right/down/left/up/auto), `goto_split`, `toggle_split_zoom`, `resize_split`, `equalize_splits`, tabs (`new_tab`, `next_tab`, `previous_tab`, `goto_tab`) and close actions. User keybinds may use these actions.
- `ghostty +new-window` and `+new-tab` are CLI actions, but installed help did not expose split-tree construction or arbitrary surface targeting. No general remote-control/IPC action appears in `+list-actions`.
- Thus native keyboard-driven layout is confirmed; programmatic creation and dynamic lifecycle management from Pinfetch/Sonora are not confirmed as available in GTK 1.4.0.
- Ghostty 1.4 release notes describe Kitty graphics support including animation and relative placements. This is promising for direct Pinfetch rendering, but the existing panel must remove tmux wrappers and validate image sizing, Unicode placeholders, deletion, GIF playback, resize and transparency on actual GTK rendering.
- Native tabs provide organization but not detached persistent processes equivalent to a tmux server. Session restore must be separately tested and is not assumed.

Official references: [Ghostty 1.4 release notes](https://ghostty.org/docs/install/release-notes/1-4-0), [Ghostty action reference](https://ghostty.org/docs/config/keybind/reference), [Ghostty CLI](https://ghostty.org/docs/help/cli).

## Kitty-Pinfetch upstream investigation

The earlier upstream commit `8f08717 Add Ghostty panel support via tmux` chose tmux because Kitty-specific remote control (`kitten @`) cannot manage Ghostty surfaces. tmux supplied the pinned top pane, resize/toggle, session environment, mouse/key hooks and Kitty graphics passthrough. The README explicitly required tmux for Ghostty. Upstream `main` still has this architecture; the follow-up `8f8e834` only improves doctor behavior when images are disabled.

Direct Kitty graphics are validated on Ghostty GTK 1.4.0: a direct `kitten icat --passthrough=none --transfer-mode=file --place` run rendered the Ayame GIF in disposable Xvfb; two captures 1.2 seconds apart differed by 57,057 pixels. Pinfetch's own `preview()` path did not render the image in that setup even though config and image planning resolved correctly. The protocol is compatible; current Pinfetch integration is not yet validated. A direct implementation must measure cell size, fix/validate row coordinates, delete images with unwrapped graphics escapes, preserve IDs across redraws and test combining placeholders. Sonora and Calico have their own tmux wrappers, so a Pinfetch-only switch is incomplete.

Contribution opportunity: add an opt-in Ghostty-native direct-image backend and a documented user-driven split recipe first; keep tmux orchestration as fallback until Ghostty provides stable external split/surface IPC or the workspace adopts native keybinds and app lifecycle hooks. Do not send a PR without visual, protocol and resource validation.

## Architecture comparison

| Dimension | A: Ghostty + tmux | B: Ghostty native | C: native workspace + tmux only for proven persistence |
|---|---|---|---|
| RAM/PSS | Two terminal grids, tmux server and Ghostty; known incremental overhead but optimized Pinfetch reduces churn | Likely removes tmux process/grid and passthrough; absolute savings not yet measured | Lower for ordinary tabs; tmux overhead only in persistent sessions |
| CPU/render | Extra grid updates and passthrough parsing; recent Pinfetch optimization reduced allocation churn | Fewer grid layers and direct image path; animation needs validation | Native for dashboard, same tmux cost for retained sessions |
| Shared memory | tmux shared memory/socket may exist; quantify separately | Removes tmux shm/socket | Depends on persistent-session use |
| Startup | tmux server/session + split + panels | Ghostty + actions/process starts | Native startup plus optional tmux startup |
| Graphics | Works through tmux passthrough and cell placeholders; tested baseline | Ghostty 1.4 graphics support, but app code currently emits tmux-specific wrapping | Direct images for dashboard, tmux passthrough if a persistent session needs it |
| Automation | Mature external command API and hooks | Strong user keybind/action support; external IPC blocker | Explicit split bindings plus tmux where necessary |
| Persistence | Strong detached sessions | Terminal surface lifetime; restoration unverified | Strong where explicitly retained |
| UX/reliability | Current known behavior and shortcuts; extra layer | Simpler surface model; toggle/orphan behavior must be rebuilt | More than one workflow and support path |
| Maintenance | Existing tmux configs and transport | New native lifecycle integration | Dual paths and test matrix |

No resource win is claimed yet. The previous observed 98.9% decrease in tmux grid extended-cell allocation is not equivalent to 98.9% PSS/RSS savings or proof of a leak.

## Lightweight benchmark status and limits

No comparable A/B resource run has completed. The runtime's active display is `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`, but no Xvfb automation/window capture helpers were found in PATH; launching Ghostty in a protocol PTY probe requires a display and produced only startup logs, so the probe is explicitly inconclusive. We have not changed production processes or config.

A useful short benchmark should use a fresh Ghostty window with a temporary `--config-file` and a unique HOME/XDG runtime/cache, and measure the exact same command workloads under tmux and direct shells. Capture per-PID `smaps_rollup` (RSS/PSS), process tree, cgroup memory if available, `/dev/shm`, CPU deltas and wall startup. Three short repeats are recommended. The host must first be confirmed to match the requested N100 / Ubuntu 26.04.1 / 7 GiB target. Do not infer GPU allocations from process PSS alone.

The requested 30-minute growth run with repeated redraw/GIF/Unicode workloads is intentionally not started: it is long-running and user requested approval before such runs. The existing 30-minute evidence should be linked from `docs/terminal-performance.md` and rechecked against actual PSS/USS and tmux version before root-cause claims.

## Prototype status / blocker

A native layout prototype is validated: isolated Ghostty keybind chains create a top split near 25%, then a right split in the lower area near 30%. The disposable config passes `ghostty +validate-config` and an Xvfb screenshot confirms three surfaces. It cannot yet reproduce dynamic `fv` toggling, Sonora panel reopen, arbitrary pane selection, tmux status notifications and lifecycle hooks programmatically. The screenshot demonstrates layout capability, not app feature parity.

## Recommendation

Keep Architecture A as production fallback for now. The evidence supports tmux as a **convenience dependency for multiplexing but a functional dependency of today's Pinfetch/Sonora automation and image transport implementation**. It is not a fundamental requirement of Ghostty or Codex/Mayrell. Next investigate native image transport in an isolated visible instance and prototype a user-launched Ghostty workspace. If feature parity can be achieved with stable GTK-supported mechanisms and measured savings or material simplification, then consider B. Choose C only if a real workflow requires detached Codex sessions.

## Rollback and follow-up

This research branch does not alter production configuration or launcher. Rollback is `git switch main`; retain or delete the research branch after review. Any later migration must preserve current config, provide a one-command fallback to tmux, validate image/cat/Sonora/Codex/shortcuts and cleanup, and be approved before changing the default launcher.

Outstanding evidence: fix/validate Pinfetch's own direct image path; test transparency, cleanup, resize, Calico and Sonora artwork direct; run on the specified N100/Ubuntu target with cgroup/shared memory accounting; confirm Codex persistence need; exact shortcut parity. The 30-second microbenchmark is too short and host-mismatched to choose architecture on resource savings; user has authorized runs up to 30 minutes per scenario.

## Existing memory-growth evidence and interpretation

`docs/terminal-performance.md` contains two 30-minute combined runs (one per Pinfetch revision) in Xvfb, with active Pinfetch GIF/cat and Sonora offline panel, plus Ramtop. It reports tmux server PSS+SwapPss from minute 1 to minute 30 of 1,592→4,485 KiB in the old run and 1,374→1,582 KiB in the optimized run. At the final grid observation, Pinfetch extra-cell storage was 2,978,040 B old vs 33,626 B new; Sonora 61,755 B vs 11,822 B. This confirms greatly reduced extended-cell growth under those workloads, not a leak diagnosis and not a no-tmux comparison. SwapPss must not be described as physical RAM, and the run itself notes swapping, overlap and different quota timing.

| Candidate explanation | Evidence/status |
|---|---|
| Unbounded tmux extended-cell accumulation | Strongly reduced by application redraw changes; finite test still shows some growth. Not proven to be a tmux core leak. |
| Normal grid/history allocation | History was zero at final observation; active cells and changing text still allocate. |
| Allocator retention/fragmentation | Plausible; cannot be separated from the existing time series. |
| Shared memory | tmux server `Pss_Shmem` reported zero in the table; cgroup shmem includes other runtime pieces. No shared-memory leak established. |
| Ghostty/GPU buffers | Existing Xvfb run cannot attribute physical GPU allocation; PSS is not GPU memory. |
| Image passthrough | Workload uses passthrough; no isolated cost accounting. |
| Issue #4859 applicability | Not yet verified against exact issue content, local tmux 3.6 source/package patches, or reproduction. Do not claim root cause until this comparison is done. |
