#!/bin/sh
# Stage 5 stub job: build the Evidence site in /src from the exports in /exp into /out. Runs inside the Node image.
set -eu

rm -rf /work/site
mkdir -p /work/site
# the project without host leftovers, so every build starts clean
tar -C /src --exclude=./build --exclude=./node_modules --exclude=./.evidence \
	--exclude=./.svelte-kit --exclude=./exp -cf - . | tar -C /work/site -xf -
cd /work/site
mkdir exp
cp /exp/*.parquet exp/

npm ci --prefer-offline --cache /work/npm-cache
npm run sources
npm run build

find /out -mindepth 1 -delete
cp -R build/. /out/
chown -R "$HOST_UID:$HOST_GID" /out
