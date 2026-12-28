#!/bin/bash
# Runs a command in a labwc of its own that nobody sees: lab/desks/labwc.sh python3 lab/wlr_live.py
# OUTPUTS=2 gives several screens. Everything it starts is gone at the end.
exec "$(dirname "$0")/wlroots.sh" labwc "$@"
