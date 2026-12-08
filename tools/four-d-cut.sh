#!/bin/sh
# The 4D cut (docs/recording.md): renders docs/recording/paths/four-d.path with the HUD on,
# then encodes it with the captions below burned in. Run from the repo root after `make build`:
#     tools/four-d-cut.sh <out.mp4> [work dir]
# Frames go to <work dir>/frames (default .context/four-d-cut).
set -eu
out=$1
work=${2:-.context/four-d-cut}
font=resources/fonts/Fredoka-SemiBold.ttf

# start end text: one line per caption, seconds into the cut
captions='0.5 4.5 One 3D slice of a 4D bowl
4.5 10.5 Slice turns x into w
11 18.5 Slice turns y into w
19 26.5 Slice turns z into w
45.5 55 Side view, solid bowl'

rm -rf "$work/frames"
mkdir -p "$work/frames"
~/.agentworld/bin/heavy ./build/4d_game.app/Contents/MacOS/4d_game --headless --mute \
    --camera-path docs/recording/paths/four-d.path --play 1.3 --warmup 15 --fps 30 \
    --size 1920x1080 --lane-snap --bg-soft 0 --seconds 55 --log-events --record "$work/frames"

filter=$(printf '%s\n' "$captions" | while read -r a b text; do
    printf "drawtext=fontfile=%s:text='%s':enable='between(t,%s,%s)':fontsize=44:fontcolor=0xfff3e3:box=1:boxcolor=0x2a1820@0.82:boxborderw=14:x=(w-text_w)/2:y=h*0.74," \
        "$font" "$(printf '%s' "$text" | sed "s/,/\\\\,/g")" "$a" "$b"
done)
first=$(ls "$work/frames" | head -1)
pattern=$(printf '%s' "$first" | sed 's/[0-9][0-9]*\./%06d./')
~/.agentworld/bin/heavy ffmpeg -loglevel error -y -framerate 30 -i "$work/frames/$pattern" \
    -vf "${filter%,}" -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p -movflags +faststart "$out"
echo "$out: $(ls "$work/frames" | wc -l | tr -d ' ') frames"
