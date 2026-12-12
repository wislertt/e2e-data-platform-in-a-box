#!/bin/sh
# Stage 5 stub job: build the Astro site in /src for SITE_BASE, with the exports in /exp, into /out. Runs inside the Node image.
set -eu

rm -rf /work/site
mkdir -p /work/site
# the project without host leftovers, so every build starts clean
tar -C /src --exclude=./build --exclude=./node_modules --exclude=./dist --exclude=./.astro \
	--exclude=./public/exp -cf - . | tar -C /work/site -xf -
cd /work/site
mkdir -p public/exp
cp /exp/*.parquet public/exp/

npm ci --prefer-offline --cache /work/npm-cache
npm run build

find /out -mindepth 1 -delete
cp -R dist/. /out/
chown -R "$HOST_UID:$HOST_GID" /out
