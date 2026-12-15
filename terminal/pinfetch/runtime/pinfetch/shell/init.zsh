# kitty-pinfetch shell setup for zsh (made by the installer)
pinfetch_bin="@PINFETCH@"

# An alias can wrap the toggle. Keep any existing function or executable.
if ! (( $+functions[fv] || $+commands[fv] )); then
  function fv { "$pinfetch_bin" toggle "$@"; }
fi

# Open the panel in new kitty tabs (needs remote control).
if [[ -o interactive && -n "$KITTY_WINDOW_ID" && -n "$KITTY_LISTEN_ON" ]]; then
  ( "$pinfetch_bin" attach >/dev/null 2>&1 & )
fi

if [[ -r "$HOME/.config/pinfetch/city.zsh" ]]; then
  source "$HOME/.config/pinfetch/city.zsh"
fi
