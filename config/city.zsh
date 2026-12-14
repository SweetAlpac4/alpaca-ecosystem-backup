# Limit idle art to Pinfetch's interactive Ghostty prompt.
[[ -o interactive && ${PINFETCH_GHOSTTY:-} == 1 && -n ${TMUX_PANE:-} ]] || return 0
zmodload zsh/sched || return 0
autoload -Uz add-zle-hook-widget

_pinfetch_idle_cancel() {
  emulate -L zsh
  # Sched numbers can change when other plugins add or remove events.
  local -i n=${zsh_scheduled_events[(I)*::zle && zle _pinfetch_idle_show]}
  (( n )) && sched -$n
  return 0
}

_pinfetch_idle_arm() {
  emulate -L zsh
  _pinfetch_idle_cancel
  local delay=${PINFETCH_IDLE_SECONDS:-60}
  if (( ${_pinfetch_city_preview:-0} )); then
    unset _pinfetch_city_preview
    _pinfetch_idle_show
    return 0
  fi
  if [[ $delay == <1-> && $CONTEXT == start && -z $PREBUFFER$BUFFER ]]; then
    sched +$delay 'zle && zle _pinfetch_idle_show'
  fi
  return 0
}

_pinfetch_idle_show() {
  emulate -L zsh
  [[ $CONTEXT == start && -z $PREBUFFER$BUFFER && -r $HOME/.config/pinfetch/city.py ]] || return 0
  (( PENDING || KEYS_QUEUED_COUNT )) && return 0
  /usr/bin/python3 "$HOME/.config/pinfetch/city.py" </dev/tty >/dev/tty 2>/dev/null
  # A signal can close the scene without sending a key back to ZLE.
  _pinfetch_idle_arm
  return 0
}

if ! (( $+functions[kota] || $+commands[kota] || $+aliases[kota] )); then
  function kota { typeset -g _pinfetch_city_preview=1; }
fi

zle -N _pinfetch_idle_show
add-zle-hook-widget line-init _pinfetch_idle_arm
add-zle-hook-widget line-pre-redraw _pinfetch_idle_arm
add-zle-hook-widget line-finish _pinfetch_idle_cancel
