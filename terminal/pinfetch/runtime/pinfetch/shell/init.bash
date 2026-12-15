# kitty-pinfetch shell setup for bash (made by the installer)
pinfetch_bin="@PINFETCH@"

# An alias can wrap the toggle. Keep any existing function or executable.
if ! declare -F fv >/dev/null && ! type -P fv >/dev/null; then
  function fv { "$pinfetch_bin" toggle "$@"; }
fi

# Open the panel in new kitty tabs (needs remote control).
if [[ $- == *i* && -n "$KITTY_WINDOW_ID" && -n "$KITTY_LISTEN_ON" ]]; then
  ( "$pinfetch_bin" attach >/dev/null 2>&1 & )
fi
