#!/bin/sh
set -eu
root="$HOME/.local/share/pi-sbx"
exec "$root/venv/bin/python" -I "$root/pi-sbx" "$@"
