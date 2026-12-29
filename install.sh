#!/bin/sh
# The release workflow pins these values to the ZIP built in the same run.
install_flow() (
    set -eu
    umask 077
    tag='@TAG@'
    digest='@SHA256@'
    url="https://github.com/ArielleTolome/google-flow-local-bridge/releases/download/$tag/flow-local-bridge.zip"
    target="${HOME:?}/FlowBridge"
    echo "Flow Local Bridge $tag"
    if [ -L "$target" ] || [ -e "$target" ]; then
        if [ -L "$target" ] || [ ! -f "$target/bridge-release.json" ] || [ ! -f "$target/flow" ]; then
            echo "Cannot install over $target. Move the existing folder aside first." >&2
            exit 1
        fi
        echo "Using your installation in $target"
        if [ "$(sh "$target/flow" --version)" != "$tag" ]; then
            sh "$target/flow" update
        fi
    else
        echo "Downloading and verifying the release..."
        work=$(mktemp -d "$HOME/.flow-install.XXXXXXXX")
        trap 'rm -rf "$work"' EXIT
        curl -fLsS --retry 2 --proto '=https' "$url" -o "$work/bridge.zip"
        if command -v sha256sum >/dev/null; then
            actual=$(sha256sum "$work/bridge.zip")
        else
            actual=$(shasum -a 256 "$work/bridge.zip")
        fi
        [ "${actual%% *}" = "$digest" ] || { echo 'ZIP verification failed. Nothing installed.' >&2; exit 1; }
        if command -v unzip >/dev/null; then
            unzip -q "$work/bridge.zip" -d "$work"
        elif command -v bsdtar >/dev/null; then
            bsdtar -xf "$work/bridge.zip" -C "$work"
        else
            echo 'Install unzip and run this command again.' >&2
            exit 1
        fi
        mv "$work/flow-local-bridge" "$target"
    fi
    echo "Preparing Python and media tools in $target. The first run can take a few minutes."
    if [ -t 1 ] && ( : </dev/tty ) 2>/dev/null; then
        sh "$target/flow" setup </dev/tty
    else
        sh "$target/flow" setup </dev/null
    fi
)
install_flow
