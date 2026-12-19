# Ghostty native workspace research prototype

This directory contains a disposable prototype for Ghostty 1.4 GTK and a local tmux RGB-cell backport. It does not modify the production launcher or terminal configuration.

## Files

- `native-prototype.ghostty`: isolated keybinds for a top split, lower right split, resizing, focus, zoom and equalizing.
- `native_workspace_probe.py`: launches a fresh Ghostty GTK instance under private Xvfb, uses `xdotool` (or `XDO_PATH`) to trigger the two split keybinds, captures the layout, and closes only those processes.
- `render_probe.py`: launches private Ghostty/Xvfb with a temporary HOME, clears inherited tmux variables, and tests direct Kitty graphics. `RAW_KITTEN=1` tests `kitten icat` directly; default mode invokes Pinfetch's current `preview()` path.
- `benchmark.py`, `workload.py`, `benchmark-results.jsonl`: short three-configuration resource run and its raw samples.
- `tmux-rgb-cell-fix.patch`: upstream fix applied to a pristine tmux 3.6a release build.
- `tmux-fixed-install/bin/tmux`: isolated binary. It uses the system runtime libraries and a unique socket per benchmark run.
- `AUDIT.md`, `RESULTS.md`: dependency map, capability assessment, evidence, blockers and recommendation.

## Run the native workspace by hand

The existing prototype key sequence is Ctrl+B then `n` (make the top/bottom split), followed by Ctrl+B then `s` (split the lower pane). The chained resize actions set the top panel near 25% and the right panel near 30%. Arrow keys focus; Shift+arrow resizes; Ctrl+B then `z` zooms. `native_workspace_probe.py` performs this sequence automatically on an isolated display and saves `native-workspace.png`. It requires `xdotool`; the probe used a temporary extracted binary and did not install it system-wide.

The split geometry is reproducible, but this is not feature parity: Pinfetch and Sonora do not yet have native surface identity, external lifecycle hooks, automatic start/close coordination, or a direct cleanup path for their persistent animated layers. The probe tests layout capability, not production app orchestration. Pinfetch's one-shot `preview()` image path does work without tmux when run in a clean Ghostty environment.

## Safety

No tmux system binary is replaced. Benchmark sessions use private sockets and kill only their own tmux server. Ghostty probes use temporary HOME/XDG locations, a dynamically allocated Xvfb display, and terminate their own process groups. The current comparison is a 30-second workload with three repetitions; a 30-minute-per-configuration follow-up is authorized but was not needed for this initial feasibility decision because the harness workload did not reproduce sustained extended-cell growth and this host is not the specified N100 target.
