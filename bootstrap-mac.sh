#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$PWD" = "/Volumes/Storage/AI Projects/projects/klipp-skill" ]; then
 python3 -B "../../tools/storage/external_run.py" status >/dev/null
fi
test "$(uname -sm)" = "Darwin arm64"
test ! -e .runtime/env
mkdir -p .runtime/tmp
export TMPDIR="$PWD/.runtime/tmp" MAMBA_ROOT_PREFIX="$PWD/.runtime/tmp/mamba" XDG_CACHE_HOME="$PWD/.runtime/tmp"
if [ -z "${MAMBA_EXE:-}" ]; then
 curl -fsSL --retry 2 https://micro.mamba.pm/api/micromamba/osx-arm64/latest -o "$TMPDIR/mamba.tar.bz2"
 tar -xjf "$TMPDIR/mamba.tar.bz2" -C "$TMPDIR" bin/micromamba
 MAMBA_EXE="$TMPDIR/bin/micromamba"
fi
"$MAMBA_EXE" --no-rc create -y -p "$PWD/.runtime/env" -c conda-forge ffmpeg=9.1
