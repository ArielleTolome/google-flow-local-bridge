#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$#" -eq 0 ]; then
    if [ -t 0 ]; then
        trap 'printf "\nPress Return to close. "; read -r answer || true' EXIT
    fi
    echo 'Setting up Flow Local Bridge. The first run downloads the tools into .flow.'
    set -- check
fi
if [ ! -x .flow/uv ]; then
    case "$(uname -s)-$(uname -m)" in
        Darwin-arm64) target=aarch64-apple-darwin; hash=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 ;;
        Darwin-x86_64) target=x86_64-apple-darwin; hash=07fdb9ee2c47f75a690aa112499a47795d16f4d4c6003e1fb039d129a7f75f45 ;;
        Linux-aarch64) target=aarch64-unknown-linux-gnu; hash=8c02faed8eca1fba99194a9ee56c4795ff78d894bb28559cc2898257d7a88fef ;;
        Linux-x86_64) target=x86_64-unknown-linux-gnu; hash=5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 ;;
        *) echo 'Unsupported system. See manual installation in README.md.' >&2; exit 1 ;;
    esac
    mkdir -p .flow
    (
        work=$(mktemp -d .flow/download.XXXXXX)
        trap 'rm -rf "$work"' EXIT
        url="https://github.com/astral-sh/uv/releases/download/0.14.0/uv-$target.tar.gz"
        if command -v curl >/dev/null; then
            curl -fLsS --retry 2 "$url" -o "$work/uv.tar.gz"
        else
            wget -q --show-progress "$url" -O "$work/uv.tar.gz"
        fi
        if command -v sha256sum >/dev/null; then
            actual=$(sha256sum "$work/uv.tar.gz")
        else
            actual=$(shasum -a 256 "$work/uv.tar.gz")
        fi
        [ "${actual%% *}" = "$hash" ] || { echo 'Download verification failed.' >&2; exit 1; }
        tar -xzf "$work/uv.tar.gz" -C "$work" "uv-$target/uv"
        mv "$work/uv-$target/uv" .flow/uv
    )
fi
export UV_CACHE_DIR="$PWD/.flow/cache" UV_PYTHON_INSTALL_DIR="$PWD/.flow/runtime"
.flow/uv run --no-config --managed-python --python 3.12 --script flow_mcp.py "$@"
