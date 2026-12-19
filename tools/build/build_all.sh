#!/usr/bin/env bash
# Build, verify and package BOTH editions in one go (29 Nov 2026).
# Pass 5: the OG file is 'Project 05 Revive - OG Movie Sounds'; in-game description text:.
# Usage (from the project root): bash tools/build/build_all.sh TAG [VERSION [ONLY]]
#   TAG      a test build (e.g. test-i) goes to scratch/builds/TAG/; a release tag starting with v (e.g. v2.2.0) goes to release-2.2.0/ in the main folder. Two files either way.
#   VERSION  mod.json version for both editions, default 2.2.0 (user, 5 Dec: every build, test builds included, reads 2.2;
#            the published 2.0.0 is never rebuilt). The inner bundle file is renamed legacy05-VERSION.bundle to match.
#   ONLY     all (default), movie or og: build just that edition; the other zip in the output folder is left as it is.
# Steps per edition: build_201.py --edition=E -> verify_values.py (final values of every fix) -> verify_diff.py -> package.py -> check_sdk_package.py
# (the Mod SDK 1.12.2 packer's rules for a complete 2005 package; the public SDK cannot rebuild this bundle, so its packer rules are the SDK's part here).
# Needs ~6 GB RAM per build; the two builds run one after the other. Takes about 10 minutes. Intermediate bundles go to scratch/ and are deleted.
# Only ONE edition may be installed in the game's mods folder (LocalLow/FlipSwitch Games/War of the Worlds/Mods since build 27020470) at a time.
# OG edition identity (6 Dec 2026): its mod id ends in -og, so its creatureId must too (ModCatalog.Validate: creatureId starts with
# "mod.id:"); build_201.py RED_OPTOUT_CREATURE_ID gives the bundle's red-lamp definition asset the same value.
set -euo pipefail
TAG="${1:?tag}"; VERSION="${2:-2.2.0}"; ONLY="${3:-all}"
PY="${PYTHON:-python} -I"
SRC="${WOTW_SOURCE_BUNDLE:-source/source-bundle-1.3.1.bundle}"
DONOR="${WOTW_DONOR_DATA:-donor/War of the Worlds_Data}"
case "$TAG" in v[0-9]*) OUT="release-${TAG#v}";; *) OUT="scratch/builds/$TAG";; esac   # releases live in the main folder, test builds in scratch
mkdir -p "$OUT" "scratch/build-$TAG"
# Game build 27459165 (17 Dec 2026) runs Unity 6000.7.0f1 and ModCatalog.Validate compares mod.json unityVersion to it exactly; hideRiseLava is a new manifest flag
# (user confirmed 17 Dec, test-u8: the rubble and lava caps on the head are gone with it).
VSET=(--set "version=$VERSION" --set "bundleFile=legacy05-$VERSION.bundle" --set "unityVersion=6000.7.0f1" --add-json "hideRiseLava=true")
# every build gets the in-game description and the per-edition README
DESC_MOVIE="Project 05 Revive - the original 2005 tripods brought back and overhauled: arrival and rise, cages, tentacles, aliens, probe, heat rays and horns, with a bigger storm, a rise shaft and many fixes."
DESC_OG="Project 05 Revive - OG Movie Sounds: the same mod with the original movie sounds for the horns, rise horn and blood spray. Install only one edition."
build_one () {  # edition, zip name, extra package args...
  local ED="$1" NAME="$2"; shift 2
  local RD DESC=()
  RD="tools/build/readme-$ED.txt"; [ "$ED" = movie ] && DESC=(--set "description=$DESC_MOVIE") || DESC=(--set "description=$DESC_OG")
  local B="scratch/build-$TAG/$ED.bundle"
  $PY tools/build/build_201.py "$SRC" "$DONOR" "$B" --edition="$ED" | tail -3
  $PY tools/build/verify_values.py "$B" "$ED" | tail -2
  $PY tools/build/verify_diff.py "$SRC" "$B" | cut -c1-80
  $PY tools/build/package.py "$B" tools/build/mod.template.json "$RD" "$OUT/$NAME" "${VSET[@]}" "${DESC[@]}" "$@"
  $PY tools/build/check_sdk_package.py "$OUT/$NAME" | tail -4
  rm -f "$B"; sha256sum "$OUT/$NAME"
}
if [ "$ONLY" != og ]; then build_one movie "Project-05-Revive-$TAG.wotwmod"; fi
if [ "$ONLY" != movie ]; then
  build_one og "Project-05-Revive-OG-Movie-Sounds-$TAG.wotwmod" --set "id=legacy05.module3-active-26369083-og" \
    --set "creatureId=legacy05.module3-active-26369083-og:tripod" --set "displayName=Project 05 Revive - OG Movie Sounds"
fi
echo "done: $OUT ($ONLY)"
