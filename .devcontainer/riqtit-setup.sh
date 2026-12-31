#!/bin/bash
# Riqtit Codespace deploy: MongoDB + build bundle + run server on :3000.
# Runs as devcontainer postStartCommand; idempotent — completed phases are
# skipped via markers keyed on the current commit / lockfile so re-starts
# after a code change only redo what changed.
set -u

REPO_DIR="${REPO_DIR:-$HOME/riqtit-chat}"
[ -d "$REPO_DIR" ] || REPO_DIR="/workspaces/riqtit-chat"
LOG=/tmp/riqtit-setup.log
STATUS=/tmp/riqtit-status.json
APP_LOG=/tmp/riqtit-app.log
PUBLIC_URL="https://${CODESPACE_NAME}-3000.app.github.dev"

exec >>"$LOG" 2>&1
echo "=== riqtit-setup start $(date -u +%FT%TZ) ==="

set_phase() {
	PHASE="$1"
	STATE="$2"
	printf '{"phase": "%s", "status": "%s", "url": "%s", "updated": "%s"}\n' \
		"$PHASE" "$STATE" "$PUBLIC_URL" "$(date -u +%FT%TZ)" >"$STATUS"
}

push_log() {
	# Publish the status + log tail to refs/heads/codespace-deploy-log without
	# touching the worktree (plumbing only), so it can be read via the API.
	{
		echo "# Riqtit codespace deploy log"
		echo
		echo "- codespace: ${CODESPACE_NAME}"
		echo "- public url: ${PUBLIC_URL}"
		echo "- commit: $(git -C "$REPO_DIR" rev-parse HEAD 2>/dev/null || echo 'n/a')"
		echo
		echo '## status'
		cat "$STATUS" 2>/dev/null || echo '(no status)'
		echo
		echo '## setup log (tail)'
		echo '```'
		tail -c 8000 "$LOG" 2>/dev/null
		echo '```'
		echo '## app log (tail)'
		echo '```'
		tail -c 4000 "$APP_LOG" 2>/dev/null
		echo '```'
	} >/tmp/riqtit-log-snapshot.md

	cd "$REPO_DIR" || return 0
	BLOB=$(git hash-object -w /tmp/riqtit-log-snapshot.md)
	TREE=$(git mktree <<EOF
100644 blob $BLOB	log.md
EOF
)
	PARENT=$(git rev-parse origin/codespace-deploy-log 2>/dev/null || true)
	if [ -n "${PARENT:-}" ]; then
		COMMIT=$(git commit-tree "$TREE" -p "$PARENT" -m "deploy log: $(date -u +%FT%TZ)")
	else
		COMMIT=$(git commit-tree "$TREE" -m "deploy log: $(date -u +%FT%TZ)")
	fi
	git push origin "$COMMIT:refs/heads/codespace-deploy-log" 2>/dev/null || echo "(log push skipped)"
	cd / >/dev/null
}

set_phase "git" "running"
cd "$REPO_DIR" || {
	set_phase "git" "failed: repo dir missing"
	push_log
	exit 1
}
CURRENT_BRANCH=$(git rev-parse --abbrev-ref HEAD)
if [ "$CURRENT_BRANCH" != "feat/riqtit-purple-ui" ]; then
	git fetch origin feat/riqtit-purple-ui
	git checkout feat/riqtit-purple-ui
fi
git fetch origin feat/riqtit-purple-ui
git reset --hard origin/feat/riqtit-purple-ui
HEAD_HASH=$(git rev-parse HEAD)
set_phase "git" "ok"

# ---------------------------------------------------------------- MongoDB ---
set_phase "mongo" "running"
if ! grep -q "127.0.0.1 mongo" /etc/hosts; then
	echo "127.0.0.1 mongo" | sudo tee -a /etc/hosts >/dev/null
fi
if ! docker ps --format '{{.Names}}' | grep -qx riqtit-mongo; then
	docker rm -f riqtit-mongo >/dev/null 2>&1 || true
	docker run -d --name riqtit-mongo --hostname mongo \
		-p 27017:27017 \
		-e MONGO_REPLICA_SET_NAME=rs0 \
		docker.io/bitnami/mongodb:7.0
fi
MONGO_OK=0
for _ in $(seq 1 60); do
	if docker exec riqtit-mongo mongosh --quiet --eval "rs.status().ok" 2>/dev/null | grep -q "^1$"; then
		MONGO_OK=1
		break
	fi
	if docker exec riqtit-mongo mongosh --quiet --eval "rs.initiate().ok" 2>/dev/null | grep -q "^1$"; then
		MONGO_OK=1
		break
	fi
	sleep 3
done
if [ "$MONGO_OK" = "1" ]; then
	set_phase "mongo" "ok"
else
	set_phase "mongo" "failed: replica set not healthy"
	push_log
	exit 1
fi

# --------------------------------------------------------------- yarn install ---
LOCK_HASH=$(git hash-object apps/meteor/package.json package.json yarn.lock 2>/dev/null | head -1)
INSTALL_MARKER="/tmp/.riqtit-installed-$LOCK_HASH"
if [ ! -f "$INSTALL_MARKER" ]; then
	set_phase "install" "running"
	corepack enable >/dev/null 2>&1 || true
	corepack prepare yarn@4.18.1 --activate >/dev/null 2>&1 || true
	if yarn install --immutable; then
		touch "$INSTALL_MARKER"
		set_phase "install" "ok"
	else
		set_phase "install" "failed: yarn install"
		push_log
		exit 1
	fi
else
	set_phase "install" "cached"
fi

# ------------------------------------------------------------- bundle build ---
BUILD_MARKER="/tmp/.riqtit-built-$HEAD_HASH"
if [ ! -f "$BUILD_MARKER" ]; then
	set_phase "build" "running"
	rm -rf /tmp/dist
	if NODE_OPTIONS="--max-old-space-size=6144" yarn workspace @riqtit/meteor run build:ci; then
		touch "$BUILD_MARKER"
		set_phase "build" "ok"
	else
		set_phase "build" "failed: meteor build"
		push_log
		exit 1
	fi
else
	set_phase "build" "cached"
fi

# ------------------------------------------------------ bundle server deps ---
BUNDLE_DEPS="/tmp/dist/bundle/programs/server"
if [ -f "$BUNDLE_DEPS/.riqtit-deps-done" ]; then
	set_phase "bundle-deps" "cached"
else
	set_phase "bundle-deps" "running"
	if (
		cd "$BUNDLE_DEPS" &&
			npm install --omit=dev &&
			cd npm/node_modules/isolated-vm &&
			npm install --omit=dev
	); then
		npm cache clean --force >/dev/null 2>&1 || true
		touch "$BUNDLE_DEPS/.riqtit-deps-done"
		set_phase "bundle-deps" "ok"
	else
		set_phase "bundle-deps" "failed: npm install in bundle"
		push_log
		exit 1
	fi
fi

# -------------------------------------------------------------------- run ---
set_phase "run" "running"
pkill -f "node main.js" >/dev/null 2>&1 || true
sleep 2
cd /tmp/dist/bundle || exit 1
nohup env \
	PORT=3000 \
	ROOT_URL="$PUBLIC_URL" \
	MONGO_URL="mongodb://mongo:27017/riqtit" \
	NODE_ENV=production \
	DEPLOY_METHOD=docker \
	HOME=/tmp \
	node main.js >"$APP_LOG" 2>&1 &
echo "server started pid $!"

APP_UP=0
for _ in $(seq 1 120); do
	CODE=$(curl -s -o /dev/null -w '%{http_code}' "http://localhost:3000/api/info" 2>/dev/null || echo 000)
	if [ "$CODE" != "000" ] && [ "$CODE" != "503" ]; then
		APP_UP=1
		break
	fi
	sleep 3
done
if [ "$APP_UP" = "1" ]; then
	set_phase "run" "ok"
	echo "=== APP UP on $PUBLIC_URL ==="
else
	set_phase "run" "failed: server did not answer"
fi

set_phase "done" "$([ "$APP_UP" = "1" ] && echo ok || echo failed)"
push_log
echo "=== riqtit-setup end $(date -u +%FT%TZ) ==="
