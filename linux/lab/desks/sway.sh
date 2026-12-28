#!/bin/bash
# Runs a command in a sway of its own that nobody sees: lab/desks/sway.sh python3 lab/wlr_live.py
# OUTPUTS=2 gives several screens, CONFIG=file more settings. Everything it starts is gone at the end.
exec "$(dirname "$0")/wlroots.sh" sway "$@"
