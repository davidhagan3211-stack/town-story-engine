#!/usr/bin/env bash
# Render a video in the cloud (GitHub Actions) instead of on this computer.
#
#   ./cloud_render.sh <name> [final|preview] [extra -f key=value for the workflow...]
#
# Copies bounce/clips/<name>/{script.txt,plan.json,story.py,audio/music.*} to videos/<name>/ (never the voice file),
# commits and pushes it, starts the "render" workflow, waits (~40 min for a 60 s final), and downloads the
# finished video to finished/<name>.mp4 (finished/<name>_preview.mp4 for a preview).
#
# Voice files are never committed in the clear. Your local take goes up ENCRYPTED as videos/<name>/audio/voice-mp3.enc
# (AES-256, key = VOICE_KEY in keys.env, the same key is the VOICE_KEY GitHub secret); the cloud unlocks it, so it
# renders exactly the take your local `check` passed with. No VOICE_KEY = the cloud makes a new take from the
# ElevenLabs secrets (costs credits again, and its timing can fail the check). The voice length from
# bounce/clips/<name>/timings.json is still sent as target_seconds (unless you pass your own).
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"

name="${1:?usage: ./cloud_render.sh <name> [final|preview]}"
quality="${2:-final}"
shift $(( $# >= 2 ? 2 : 1 ))
[[ "$name" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "name may only use letters, digits, - and _"; exit 1; }
src="bounce/clips/$name"
dst="videos/$name"

if [ -f "$src/plan.json" ]; then            # sync the working copy into the committed folder
  mkdir -p "$dst/audio"
  for f in script.txt plan.json story.py; do [ -f "$src/$f" ] && cp "$src/$f" "$dst/"; done
  for f in "$src"/audio/music.* "$src"/audio/voice_used.txt; do [ -f "$f" ] && cp "$f" "$dst/audio/"; done
  rmdir "$dst/audio" 2>/dev/null || true
fi
[ -f "$dst/plan.json" ] || { echo "no $src/plan.json or $dst/plan.json: stage the video first"; exit 1; }

# the voice that belongs with the plan being rendered, encrypted (the clear file is git-ignored and stays here)
if [ -f "$src/plan.json" ]; then vsrc="$src"; else vsrc="$dst"; fi
voice=$(ls "$vsrc"/audio/vo_raw.mp3 "$vsrc"/audio/vo_raw.wav 2>/dev/null | head -1 || true)
key=$(grep -s '^VOICE_KEY=' keys.env | cut -d= -f2- || true)
if [ -n "$voice" ] && [ -n "$key" ]; then
  mkdir -p "$dst/audio"
  rm -f "$dst"/audio/voice-*.enc
  VOICE_KEY="$key" openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -in "$voice" \
    -out "$dst/audio/voice-${voice##*.}.enc" -pass env:VOICE_KEY
  echo "your local voice take goes up encrypted: $dst/audio/voice-${voice##*.}.enc"
elif [ -n "$voice" ]; then
  echo "no VOICE_KEY in keys.env: the cloud will make a new voice take (it may not match your local check)"
fi

extra=("$@")
if [ -f "$src/timings.json" ] && [[ " $* " != *"target_seconds="* ]]; then
  t=$(python3 -c "import json,math,sys; print('%.1f' % (math.ceil(json.load(open(sys.argv[1]))['duration'] * 10) / 10))" \
      "$src/timings.json")
  extra+=(-f "target_seconds=$t")
  echo "voice length ${t}s (matches the local check)"
fi

git add "$dst"
git diff --cached --quiet || git commit -q -m "video: $name"
git push -q origin HEAD

repo=$(git remote get-url origin | sed -E 's#(https://github.com/|git@github.com:)##; s#\.git$##')
started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
gh workflow run render.yml -R "$repo" --ref "$(git rev-parse --abbrev-ref HEAD)" -f clip="$name" -f quality="$quality" \
  ${extra[@]+"${extra[@]}"}

echo "waiting for the run to start..."
id=""
for _ in $(seq 1 30); do
  id=$(gh run list -R "$repo" -w render.yml -e workflow_dispatch -L 5 --json databaseId,createdAt \
       -q "[.[] | select(.createdAt >= \"$started\")][-1].databaseId" 2>/dev/null || true)
  [ -n "$id" ] && break
  sleep 4
done
[ -n "$id" ] || { echo "could not find the run; check https://github.com/$repo/actions"; exit 1; }
echo "rendering: https://github.com/$repo/actions/runs/$id"

if gh run watch "$id" -R "$repo" --exit-status --interval 60 >/dev/null; then
  tmp=$(mktemp -d)
  gh run download "$id" -R "$repo" -n "video-$name" -D "$tmp"
  mkdir -p finished
  out="finished/$name$([ "$quality" = final ] || echo "_$quality").mp4"
  mv "$tmp/out.mp4" "$out"
  [ -f "$tmp/cover.jpg" ] && mv "$tmp/cover.jpg" "${out%.mp4}_cover.jpg"   # the thumbnail
  rm -rf "$tmp"
  echo "DONE: $(pwd)/$out"
else
  echo "the cloud render failed: https://github.com/$repo/actions/runs/$id"
  echo "see why:  gh run view $id -R $repo --log-failed | tail -50"
  exit 1
fi
