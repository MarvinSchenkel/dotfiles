#!/usr/bin/env bash
# Bring the lab checkout and the players image on the VM up to date before a run.
# Prints one line per part; a line starting with WARNING belongs in the chat message.
set -euo pipefail
LAB_DIR="${LAB_DIR:-$HOME/git/music-assistant/lab}"
LAB_SSH_HOST="${LAB_SSH_HOST:-lab}"
LAB_SRC="${LAB_SRC:-/srv/lab/src}"
IMAGE=lab/players:latest
# what the players image installs as a copy, see "Images" in lab/docs/runbook.md
IMAGE_PATHS=(images/players labctl/pacer.py labctl/sendspin_client.py labctl/pipecopy.py pyproject.toml)

cd "$LAB_DIR"
git fetch -q origin
if [ "$(git rev-parse --abbrev-ref HEAD)" != main ] || [ -n "$(git status --porcelain)" ]; then
  echo "WARNING lab checkout: not a clean main, left as is ($(git status -sb | head -1))"
else
  git merge -q --ff-only origin/main
fi
head=$(git rev-parse HEAD)
echo "lab checkout: $(git log -1 --format='%h %s')"

# syncs the checkout to the VM, which is what the image is built from
status=$(bin/lab status)

built=$(ssh "$LAB_SSH_HOST" "docker image inspect -f '{{ index .Config.Labels \"lab.commit\" }}' $IMAGE" 2>/dev/null || true)
if [ -n "$built" ] && git cat-file -e "$built^{commit}" 2>/dev/null \
  && git diff --quiet "$built" -- "${IMAGE_PATHS[@]}"; then
  echo "players image: current, built at ${built:0:7}"
  exit 0
fi

# a build is disk work, which stalls the capture pacers of a run that is up
if ! grep -q "^capacity: 0/" <<<"$status"; then
  echo "WARNING players image: stale (built at ${built:-an unknown commit}), not rebuilt while the lab has runs up"
  exit 0
fi

old=$(ssh "$LAB_SSH_HOST" "docker image inspect -f '{{.Id}}' $IMAGE" 2>/dev/null || true)
ssh "$LAB_SSH_HOST" "cd $LAB_SRC && docker build -q --label lab.commit=$head -f images/players/Dockerfile -t $IMAGE ." >/dev/null
new=$(ssh "$LAB_SSH_HOST" "docker image inspect -f '{{.Id}}' $IMAGE")
if [ -n "$old" ] && [ "$old" != "$new" ]; then
  ssh "$LAB_SSH_HOST" "docker rmi $old" >/dev/null
fi
echo "players image: rebuilt at ${head:0:7}"
