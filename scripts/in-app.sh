#!/usr/bin/env bash
# pre-commit runs from the repo root; each app has its own .venv and config,
# so cd into the app and pass the file paths relative to it.
# Usage: [PYTHON=<python>] in-app.sh <app-dir> <python args...> -- <files...>
# An @venv argument becomes the app's own venv python (absolute path).
app="$1"
shift
args=()
while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do
    args+=("$1")
    shift
done
shift
files=()
for file in "$@"; do
    files+=("${file#"$app"/}")
done
cd "$app" || exit 1
for i in "${!args[@]}"; do
    [ "${args[$i]}" = "@venv" ] && args[i]="$PWD/.venv/Scripts/python.exe"
done
exec "${PYTHON:-.venv/Scripts/python.exe}" "${args[@]}" "${files[@]}"
