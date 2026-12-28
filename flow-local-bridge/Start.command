#!/bin/sh
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if command -v python3 >/dev/null 2>&1; then
    python3 flow_ext.py check
else
    echo "Install Python 3.9 or newer from https://www.python.org/downloads/ and try again."
fi
printf '\nPress Return to close this window. '
read -r answer
