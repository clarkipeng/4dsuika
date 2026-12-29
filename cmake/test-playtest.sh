#!/bin/bash
# Exercise the hosted Mac's one permitted fallback with a stand-in executable.
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

cat > "$dir/game" <<'GAME'
#!/bin/bash
set -eu
if [[ "$*" == *--playtest-render* ]]; then
    if [[ "$scenario" == missing-frame ]]; then
        echo "playtest render 640x360: 720 frames, median 1"
    else
        echo "Failed to create GLFW window" >&2
        if [[ "$scenario" == combined ]]; then echo "ERROR: shader" >&2; fi
        if [[ "$scenario" == wrong-exit ]]; then exit 1; fi
        exit 255
    fi
fi
echo "scripted playtest 120.0s: frames ${ticks}, attempts 160, hit 150, placed 150, missed 10, full 0, merges 100, losses 2"
if [[ "$scenario" == error ]]; then echo ERROR >&2; fi
if [[ "$scenario" == crash ]]; then exit 1; fi
GAME
chmod +x "$dir/game"

check() {
    GITHUB_ACTIONS=true scenario=$1 ticks=${2:-7200} cmake -DGAME="$dir/game" -DFRAMES="$dir" \
        -P "$(dirname "$0")/playtest.cmake" > "$dir/log" 2>&1
}

check no-window || { cat "$dir/log"; exit 1; }
grep -q 'cpu playtest: exit 0' "$dir/log"
for failure in combined wrong-exit missing-frame error crash short; do
    ticks=7200
    if [[ "$failure" == short ]]; then ticks=60; fi
    if check "$failure" "$ticks"; then
        cat "$dir/log"
        echo "Unexpected pass for $failure" >&2
        exit 1
    fi
    echo "Rejected $failure"
done
