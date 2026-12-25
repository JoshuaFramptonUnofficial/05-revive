"""Patch 2.0.1 bundle builder. Applies each confirmed fix to the pristine 1.3.1 bundle; each fix asserts its
starting state so it cannot silently patch the wrong object. Mechanisms (game build 26773269, read with dis108.py):

1. Uberpod Elderpod engine hum. UberPodSwitcher.Start/ConvertToUber do Engine.clip = enginecloseup and play it on an
   Uberpod. The mod's enginecloseup is 'tripod_walk_redux' (the Elderpod close-engine loop; the donor 05 EldePod's
   Hips clip), while the regular 05 tripod's Engine source has no clip. Fix: enginecloseup = null.
   SUPERSEDED 3 Dec (round 3, N4, user decision): the donor 2005 Uberpod ALSO loops tripod_walk_redux on this
   source (P6-C), so nulling it was never donor-faithful; the user wants the hum back exactly as the original
   05/movie, least trade-off. fix_uber_engine() is kept for history but is no longer called; the field is left at
   its pristine 'tripod_walk_redux' value. See N4 below for the real bug (sick/death sounds) found alongside it.
2. Probe Elderpod start sound. ProbeSnakeRigBinder.Build copies the rig's ProbeLogic.StartSound into
   ProbeSnakeVisuals.startSound, and OnSequence plays hum.PlayOneShot(startSound) (ProbeLogic.TurnOn does the same).
   The mod's StartSound is '23 Probe Start' (the Red Horizon/Elderpod probe start). The donor 05 probe's StartSound is
   'probeStart_v1 (1)', which the bundle lacks. Fix: append the donor clip's FSB5 data (byte-identical) to the bundle's
   .resource stream and point the existing clip object (referenced only by that StartSound) at it.

3. Storm blends badly with the scene ('rendered in a separate engine'). The storm materials (Storm Shader, Storm Smoke
   Shader) have _EnableFogOnTransparent = 0, so HDRP does not fog them; the game's own transparent effects have it on
   (the rain material in this bundle too). Both shaders contain the _ENABLE_FOG_ON_TRANSPARENT variant. Fix: turn it on
   (float + keyword) for every material using those two shaders. Sorting/queue is untouched (second step if needed).

4. Thunder too quiet / short range (user 27 Nov: 'could be a decent bit louder and have better range'). The mod's storm
   AudioSources have a shorter range and lower priority than the donor 05's: RisingTripod/StormObjects (1)/LightningSounds
   MaxDistance 1200 / priority 32 (donor 2000 / 0), and .../DistantThunder (the looping rumble) MaxDistance 1200 /
   priority 32 (donor 10000 / 0). The rumble sits ~1250 m above the rise point, i.e. beyond its own range. The rolloff
   curve is normalised to MaxDistance, so a longer range also means a louder thunder at the same distance
   (strike source ~725 m from the tripod: ~0.95 -> ~1.04 of the clip level). Fix: donor MaxDistance and priority.
   (Clip gain is not touched; making it louder still would need re-encoded clips.)

5. Floating hip-arm 'guards' under the chin that never recover (user screenshot 27 Nov). The six arm chains Hips_Arm1..9 (L/R,
   4 bones each) are driven by the game's TripodFingerChains solver (TripodAIController.fingerChains; the AI/an animation event
   enables it during the rise). With bonesAreAnimated = 0, BuildRestPose captures each bone's local rotation ONCE (when the
   component first runs, i.e. mid-rise) and the solver overwrites the bones with that frozen pose every LateUpdate. But
   every locomotion clip (Idle, Walk, Rise, Crouch, Stand, HeatrayDeploy ...) keys all 24 arm bones (tools/inspect/
   clip_bindings.py), so the frozen rise pose permanently fights the animation. The flag is one per component, and the two
   heatray-tube chains (LeftHeatray/RightHeatray, bones keyed by no clip) need it OFF. The donor 05 tripod had all eight as
   plain TailAnimator2 (enabled, reading the animated pose). Fix: arms keep TripodFingerChains with bonesAreAnimated = 1
   (so BuildRestPose re-reads the animated rotations every frame); the two heatray chains are removed from it and their
   original TailAnimator2 components (identical to the donor's, only disabled in the bundle) are enabled again.

6. Uberpod horns (user 28 Nov: the Uberpod horns sound different from the 2005 ones; user approved a 2005-horn swap).
   TripodAIController.UsesLegacy2005CloseHornRoute is false for an Uberpod, so it always plays UberHornClose (close/pilot/
   command, 'Horn' source) and UberHornDistant ('HornFar') = the game's stock Uberpod horn sets (the mod's two arrays equal them).
   Fix: UberHornClose = the 8 05close clips (= healthyhorns), UberHornDistant = the 8 05far clips (= healthydistanthorns).
   UberHornGain30/UberHornDistantGain30 makeup gains still apply.

7. Cage figure defect (workstream D, 28 Nov): TripodPlayerController.HumansInCages[15] is the container GO
   BegForLifeCrouchingStart instead of its figure sportive05_m_highpoly; CageOccupancy.Order appends HumansInCages after the cage
   figures, so the container sits at order index 16 and is hidden whenever fewer than 17 captives exist, which also hides the right
   cage's 6th figure and lets drain/intake pick an invisible figure. Fix: point [15] at the figure GO.
8. Cage 'fill one cage after the other' (Lever A, workstream D; included in test-e, flagged for the user): CageOccupancy.Order is
   slot-major round-robin over ai.Cages and skips null npcs entries. The pilot intake always prefers leftCage (Pivot), but Apply
   hides the order's tail, which is in the right cage when the count is odd (the user's 50% 'figure comes back'). Fix: 6 leading
   null PPtrs in Pivot's CageLogic.npcs, so the order is [R0..R5, L0..L6]: right cage fills first, then left, and the intake
   (left first) always takes the figure that actually disappears. All readers of npcs null-check (checked by workstream D).

5b. (28 Nov, CORRECTS fix 5; workstream B, video frames 16-18 show the rods in the sky). The 30 hip-arm bones each carry an
   ObjectTrackerEx copying the same-named bone of TripodRisingAnimation/Armature (the rise rig); TripodRiseManager.trackers lists
   them; RiseFinished -> AIGo disables them, TripodRiseManager.Deploy (0x180ebc1be) enables them and leaves them on. The rise rig is
   pinned to the prefab root (ResetRiseLocalPose27) which does not walk, so the arms hang over the rise point ~60 m up. The game's own
   EldePod has no such trackers. Fix: TripodRiseManager.trackers = []. bonesAreAnimated stays 0 (SolveChain only writes bone 0's
   rotation; 1 would accumulate the wave rotation).

9. Terraform/harvest tentacles waving in the air (workstream H). The 'swarmy harvest tendrils' are the 10 main NewTentacleBehavior
   tentacles in HarvestBehavior mode: HarvestTentacles turns on IK to ai.harvesttarget (WotWTentacleSolver.SolveIK drives the tips
   there). The mod's Harvest/HarvestTarget local position (-0.71, 3.16, -6.46) (the 2005 author's value) ends ~15 m above the ground
   after RaycastPlacement drops Harvest; the game's own EldePod uses (-14.97, -6.6, -25.92) (~31 m below ground, tentacles reach
   down and lie along the ground). Fix: the EldePod value under the identical Harvest parent. Renderer and collider are disabled.

10. Free-look as a tripod pilot (user's 'Ault' read as 'Alt', workstream F). TripodFreeLookCam.Update reads
   WotWInput.GetButtonOrKey('TripodFreeLook', tpc.freeLookKey); the mod's freeLookKey is 306 (LeftCtrl), the game's EldePod has 308
   (LeftAlt), its only differing scalar. Fix: 306 -> 308. No effect if the user rebound TripodFreeLook (fallback retired).

11. Storm drifts off the rise point (workstream E; TeardownDiag/Player.log). When the sinkhole starts the game enables MoveFlockTowards
   (speed 0.08/frame) on RisingTripod/StormObjects (1) toward StormTarget, 5.75 km away (local 1914, 1097.3, 5096); after 140 s it
   heads for FlyOffMapTarget, at 260 s the storm is destroyed. The tripod itself rises at RisePosition. The 2005 build and the game's
   own rig behave the same. Fix: StormTarget local position -> that of StormObjects (1) (871.532, 1097.343, -733.196) so the storm
   stays centred over the rise and then leaves as before. (Alternative the user may prefer: MoveFlockTowards speed 0.)
12. Storm blending (workstream E): M_Storm_1 is excluded from TAA/upscaler (_ExcludeFromTUAndAA 1, _StencilRef 2), which none of the
   game's own smoke/cloud materials is (only short impact effects); both storm materials draw at queue 3000 while the game's own dust
   and smoke use 2750 (_RenderQueueType 3). Fix: M_Storm_1 _ExcludeFromTUAndAA 1 -> 0, _StencilRef 2 -> 0; M_Storm_1 and M_SmokePortal
   _RenderQueueType 4 -> 3 and m_CustomRenderQueue 3000 -> 2750.

13. Right cage sucker tube sometimes invisible (pass 2, workstream P2-cage). The right cage's sucker SkinnedMeshRenderer has
   m_UpdateWhenOffscreen 0 (left: 1), so Unity culls it by a stored ~4.7 m x 0.12 m box on the root bone while the animated tube is
   ~12 m long; the 2005 donor has the same left 1 / right 0 slip. Fix: 0 -> 1.
BUILD NOTE (28 Nov): UnityPy read_typetree() re-reads the ORIGINAL bytes, so two fixes on one object wiped each other (test-e lacked
   fixes 3 and 7). All fixes now go through tree(o), a per-object dict cache.

14. Alien first-person bob (pass 2): AlienAIController.OnFootPlanted kicks the camera 0.055 m down, +-0.03 m sideways, 1.1 deg roll per
   planted foot (3 feet per stride) when gaitCameraShake = 1; user wants it removed. Fix: 1 -> 0. (9 revised: harvest target ahead.)

4b. (pass 2, supersedes fix 4 for LightningSounds) user: thunder audible across the map (~4.6 x 2.1 km), quieter with distance, loud
   near. LightningSounds MaxDistance 1200 -> 6000, priority 0, rolloff custom curve -> 1.0 to 600 m, ~0.42 at 2.1 km, ~0.15 at 4.8 km, 0 at
   6 km. DistantThunder keeps fix 4's values. No speed-of-sound delay exists in the game (TrueAudio.Updates is an empty stub): developer note.
15. Storm clouds appear 60 s after the storm rig activates (user: storm 1-2 minutes in): startDelay +60 s on the five NewStorm particle
   systems (must stay < 75 s: lightning starts at +75 s, hard-coded). Overcast, wind, rumble, lightning and rise timings need code.

P2a. Probe head permanently rolled ~15 deg (user: the mod, not the game update; screenshot). ProbeSnakeRigBinder.Build bakes the head's
   roll reference from the head bone's own Y axis flattened against the neck direction; the 2005 head bone Bone.015 is 6.2 deg pitched
   and 1.64 deg yawed against Bone.007, so the reference is 14.9 deg off. Fix: Bone.015 local rotation drops the 1.64 deg part (keeps the pitch).
P2b. Probe hum near the tripod: ProbeLogic.Movin was the AudioSource on NewFOVMain (rig root, never follows the head); repointed to the
   AudioSource on Bone.015/Control (child of the head bone, = Starter) with the hum's loop/range/rolloff.
P2c. Steel probe (user feature): material 'metal 2' metallic 1, smoothness 0.6, near-black base map removed, base colour (0.62, 0.63, 0.65).

N4. (3 Dec 2026, round 3;, re-verified on game build 27104697 with
   disfull: TripodAIController.Update offsets 0x1268 walkingsounds / 0x2458 sicksound and AudioSource.set_clip/Stop/Play
   are unchanged; DoDeathFX offsets 0x1fe8 ShutdownAS / 0x2078 deadsound and the call to AudioSource.PlayOneShot with no
   intervening null-check are unchanged). TripodAIController (component -7847938041944315642, on 2005TripodRestored) has
   sicksound = null: the game's sick branch sets every walkingsounds source's clip to sicksound then Stop()/Play(), so a
   null sicksound silences the Root walk loop and Hips Engine loop whenever the pod is sick (TheDweeb's report). The donor
   05 has 05drunkwalk there (same clip object as this mod's own deadsound, path id 7746555519944406013). Fix: sicksound ->
   05drunkwalk. Separately, deadsound (= 05drunkwalk) plays as a PlayOneShot on death (DoDeathFX); this is the original 05
   death sound ('engine comes on after you die') but the user decided an engine-type sound makes no sense once the pod has
   fallen, so deadsound -> null (AudioSource.PlayOneShot with a null clip is a no-op in the disassembly: the call has no
   branch on the clip value, i.e. Unity's native implementation handles it, not game code). tripoddeathsound/tripodexplode
   (the ragdoll head's own death sounds, tripod_death/tripod_dies_1) are untouched.

N2. (3 Dec 2026, round 3;, confirmed on game
   build 27104697 by independent re-disassembly and a direct bundle read, not just the subagent's report). The game update removed
   the isuber rejection from the death gates (Legacy2005DeathProfile.Accepts/UsesModernDeath/ValidateLayout no longer read isuber,
   now at TripodAIController+0x23c1; confirmed absent from both functions' disassembly), so a restored 2005 Uberpod now takes the
   modern main-rig death like a normal 2005 tripod -- the old P6-B 'no data hook' verdict and its 2.2x ragdoll-scale theory are
   SUPERSEDED (the scale mismatch is real but only matters on the now-dead legacy path; not touched). The modern path now fails on
   our data: TripodMainRigRagdoll.Build (0x180e6f88b) has an Uber-only loop reading RagdollTransition.nonRagdollBonesEldeUber[i] for
   each of 95 nonRagdollBones, with an IL2CPP bounds check (confirmed: cmp edi, [list+0x18]; jae <throw>) that throws
   IndexOutOfRangeException at i=0 because the mod's nonRagdollBonesEldeUber is empty (confirmed: direct read of the rc1 bundle).
   Build stops there: no leg-skin/heat-ray-arm attach, no ragdoll params, no death effects; DoDeathFX has already kept the heat-ray
   skin visible, so the arms stay floating where the head was, and the half-built wreck likely also explains the FPS collapse.
   Fix: copy the 95 nonRagdollBones PPtrs into nonRagdollBonesEldeUber (object 5230896124508966523, GameObject 'RagdollSetup'); the
   loop's op_Inequality then sees b == sourceBones[i] and does nothing, so Build finishes and the Uberpod gets the normal 2005
   main-rig wreck at 2.2x (the scale the game already uses for its own EldePod Uberpod wreck), arms attached. No second change is
   needed for the floating arms (ragdollheatrays' objects are all invisible by construction). UNTESTED IN GAME: if the user still
   sees a RagdollManager runaway afterwards, Build returned failure and the legacy path ran; the next lever would be the measured
   scale edit (RagdollSetup/Armature/Root 646928282911894313, m_LocalScale 1 -> 2.2), not yet applied.

Usage: build_201.py SRC_BUNDLE DONOR_DATA_DIR OUT_BUNDLE [--edition=movie|og]
   (EDITIONS, 29 Nov: ONE script builds both. 'movie' = shared fixes only; 'og' = shared fixes + apply_edition_og() which swaps clips for the
   2005 Tripod Sound Pack per tools/build/editions.json. Rising music (fix_rising_music) is shared. Always run verify_values.py with the same edition.)"""
import sys, UnityPy
from UnityPy.streams import EndianBinaryReader
args = [a for a in sys.argv[1:] if not a.startswith('--')]
src, donor, out = args[:3]
EDITION = next((a.split('=', 1)[1] for a in sys.argv[1:] if a.startswith('--edition=')), 'movie')   # movie | og
assert EDITION in ('movie', 'og'), EDITION
env = UnityPy.load(src); objs = {o.path_id: o for o in env.objects}
_TT = {}
def tree(o):
    # UnityPy's read_typetree() re-reads the ORIGINAL bytes, so a second fix on the same object would wipe the first
    # (found 28 Nov: test-e lacked fixes 3 and 7). Cache one dict per object; every fix edits and saves that dict.
    if o.path_id not in _TT: _TT[o.path_id] = o.read_typetree()
    return _TT[o.path_id]
def cls(o):
    try: return o.read().m_Script.read().m_ClassName
    except Exception: return None

# ===== P3-audio (pass 3, 29 Nov 2026): paste into tools/build/build_201.py after tree()/cls() =====================
# Needs: tools/build/make_fsb5.py and tools/build/editions.json (both delivered), and the build's globals env, objs, tree, cls,
# EndianBinaryReader. Call order in the main block: fix_uber_engine() ... fix_probe_start() ... fix_uber_horns() ...
# fix_rising_music(); if EDITION == 'og': apply_edition_og(); then flush_clip_data() ONCE, right before env.file.save().
import os, json, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))          # tools/build (make_fsb5)
from make_fsb5 import make_fsb5, fsb5_info
EDITIONS = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'editions.json'), encoding='utf8'))

# --- shared helper: new audio for an existing AudioClip object ----------------------------------------------------------
# Same mechanism as fix 2 (append FSB5 to the bundle's .resource stream, repoint m_Resource), but batched: every replaced clip
# is queued and flush_clip_data() rewrites each stream ONCE, 32-byte aligned (as every clip offset in the 1.3.1 stream),
# identical blobs stored once. It reads the stream as it is at flush time, so it composes with fix_probe_start's own append.
_CLIP_APPENDS = {}          # m_Source -> [(clip object, fsb5 bytes)]
def replace_clip_data(co, data, name=None):
    assert co.type.name == 'AudioClip', co.type.name
    info = fsb5_info(data); ct = tree(co)
    assert ct['m_CompressionFormat'] == 1 and info['mode'] == 15, (ct['m_Name'], ct['m_CompressionFormat'], info)  # Vorbis only
    ct['m_Channels'] = info['channels']; ct['m_Frequency'] = info['frequency']; ct['m_Length'] = info['length']; ct['m_BitsPerSample'] = 16
    if name: ct['m_Name'] = name
    _CLIP_APPENDS.setdefault(ct['m_Resource']['m_Source'], []).append((co, data))
    co.save_typetree(ct)    # m_Resource offset/size are written by flush_clip_data()
    return info

def flush_clip_data():
    total = 0
    for src, items in _CLIP_APPENDS.items():
        rname = src.rsplit('/', 1)[1]
        old = env.file.files[rname]; ob = bytes(old.bytes)
        parts, pos, seen = [ob], len(ob), {}
        for co, data in items:
            h = hashlib.sha1(data).digest()
            if h not in seen:
                pad = (-pos) % 32
                if pad: parts.append(b'\0' * pad); pos += pad
                seen[h] = pos; parts.append(data); pos += len(data)
            ct = tree(co); ct['m_Resource'] = {'m_Source': src, 'm_Offset': seen[h], 'm_Size': len(data)}; co.save_typetree(ct)
        nr = EndianBinaryReader(b''.join(parts)); nr.flags = old.flags
        env.file.files[rname] = nr; total += pos - len(ob)
        print(f'   clip data: {len(items)} clips, {len(seen)} blobs, stream {rname[-12:]} {len(ob):,} -> {pos:,} B (+{pos - len(ob):,})')
    _CLIP_APPENDS.clear()
    return total

# --- P3a. Rising music (both editions) ------------------------------------------------------------------------------------
# The rise music the user hears today is NOT in the mod: the mod's 'Armature|Rise' clip fires the animation event PlayRise at
# 13.13 s -> AnimationEventsManager.PlayRise (within 400 m) -> MusicManager.PlayTripodRise -> LoadAndPlayClip(Resources
# 'Music/RiseMusic' or 'Music/RisingMusic2', 50/50) -> AudioSourceManager.PlayMusicAtPosition (2D, MusicVol). Resources cannot
# be replaced from a bundle. The mod (and the 2005 donor) has an authored but empty music hook: Sinkhole.musics = AudioSource
# RisingTripod/SinkHole/Music (2D: spatial blend 0, no clip, disabled, GO inactive). <startSinkhole>d__50.MoveNext (host) and
# <ClientFXRoutine>d__52.MoveNext (clients) both do: if (!musics.isPlaying && musics.enabled && musics.gameObject.activeSelf)
# musics.Play() at the sinkhole start (log '[SinkholeStart] host ... music'); nothing stops it (Loop 0: plays once). If musics
# is playing, startSinkhole skips <TakeOver>d__37 (waits 215 s, then acts on Sinkhole.tpm, which is null in the mod: no effect).
# Fix: the clip object 'Loop_Atrocious_Creature' (only referenced by the disabled, muted 'Music 2') gets the movie music (FSB5,
# prepended with lead_silence so it starts ~when the old music did: tripod create = sinkhole +15.8 s, PlayRise at 13.13 s of
# the rise clip -> +29 s); Music source enabled + clip; Music GO active; the PlayRise event is removed so the game's own rise
# music no longer plays on top. Editable in editions.json 'rising_music' (lead_silence 0 = music starts with the earthquake).
SINKHOLE_MB = -7370255387005993108       # Sinkhole on RisingTripod/SinkHole/Sinkhole Objects/Sinkhole (1)
RISE_MUSIC_SRC = 2953550898714604329     # AudioSource RisingTripod/SinkHole/Music (= Sinkhole.musics)
RISE_MUSIC_2_SRC = -1117356062686160329  # AudioSource RisingTripod/SinkHole/Music 2 (disabled, muted; keeps its clip reference)
RISE_ANIM_CLIP = -8778586274648134509    # AnimationClip 'Armature|Rise' (33 s, 21 events; controllers 'Tripod' + 'TripodAIController')
def fix_rising_music():
    cfg = EDITIONS['rising_music']
    sk = objs[SINKHOLE_MB]; assert cls(sk) == 'Sinkhole'
    st = tree(sk); assert st['musics']['m_PathID'] == RISE_MUSIC_SRC and st['music']['m_PathID'] == 0, (st['musics'], st['music'])
    ao = objs[RISE_MUSIC_SRC]; at = tree(ao)
    assert (at['m_Enabled'], at['m_Resource']['m_PathID'], at['Loop'], at['m_PlayOnAwake'], at['Mute']) == (0, 0, False, False, False), at['m_Resource']
    assert [k['value'] for k in at['panLevelCustomCurve']['m_Curve']] == [0.0]          # 2D, like the game's PlayMusicAtPosition
    go = objs[at['m_GameObject']['m_PathID']]; gt = tree(go)
    assert gt['m_Name'] == 'Music' and not gt['m_IsActive'] and len(gt['m_Component']) == 2, (gt['m_Name'], gt['m_IsActive'])
    m2 = tree(objs[RISE_MUSIC_2_SRC]); assert m2['m_Resource']['m_PathID'] == cfg['clip'] and m2['m_Enabled'] == 0 and m2['Mute']
    co = objs[cfg['clip']]; ct = tree(co)
    assert ct['m_Name'] == cfg['old_name'] and ct['m_LoadType'] == 2 and ct['m_CompressionFormat'] == 1, (ct['m_Name'], ct['m_LoadType'])
    an = objs[RISE_ANIM_CLIP]; t = tree(an); ev = t['m_Events']
    idx = [i for i, e in enumerate(ev) if e['functionName'] == 'PlayRise']
    assert t['m_Name'] == 'Armature|Rise' and len(ev) == 21 and len(idx) == 1 and abs(ev[idx[0]]['time'] - 13.13) < 0.01, (t['m_Name'], len(ev), idx)
    data, info = make_fsb5(cfg['src'], quality=cfg['quality'], lead_silence=cfg['lead_silence'])
    replace_clip_data(co, data, cfg['new_name'])
    at['m_Enabled'] = 1; at['m_Resource'] = {'m_FileID': 0, 'm_PathID': cfg['clip']}; ao.save_typetree(at)
    gt['m_IsActive'] = True; go.save_typetree(gt)
    del ev[idx[0]]; an.save_typetree(t)
    print(f"P3a. Rising music: clip {cfg['clip']} {cfg['old_name']} -> {cfg['new_name']} ({info['length']:.2f} s incl. {cfg['lead_silence']:g} s lead, "
          f"{info['channels']} ch {info['frequency']} Hz, {len(data):,} B); Sinkhole Music source on + GO active; 'Armature|Rise' PlayRise event removed")

# ---- P5-C  Rising music is audible only around the rise: volume by distance, still stereo in both ears (user, 29 Nov: full volume to ~300 m, nothing by ~900 m;
# user 6 Dec: NOT a 3D speaker on the tripod, that made it mono and odd; stereo in the ears with only the volume following the distance) ----
# 6 Dec: spatial blend 1 (needed for any distance rolloff) + spread 360 deg (stereo channels stay in their own ear, no panning) + Spatialize off (the Steam
# Audio spatializer would turn it into a positional mono source). fix_rising_music_3d() was defined for test-j/k but is called again only from here on.
# The Music source (Sinkhole.musics) is played unconditionally on every machine at the sinkhole start (Sinkhole.startSinkhole host /
# ClientFXRoutine clients / RisingSequenceSync.SyncGroup for late joiners), so only its own spatial settings can limit who hears it.
# Mod value before: panLevelCustomCurve [0.0] (2D), rolloffMode 2 with a flat curve over 500 m. Doppler already 0, Spatialize true (Steam Audio spatializer,
# as every other rise source). Tunables: editions.json rising_music full_m / max_m (defaults below).
RISE_MUSIC_FULL_M = 300.0     # full volume up to here (metres)
RISE_MUSIC_MAX_M = 900.0      # silent from here (AudioSource.MaxDistance)
def fix_rising_music_3d():
    cfg = EDITIONS['rising_music']; full = float(cfg.get('full_m', RISE_MUSIC_FULL_M)); mx = float(cfg.get('max_m', RISE_MUSIC_MAX_M))
    assert 0 < full < mx, (full, mx)
    ao = objs[RISE_MUSIC_SRC]; assert ao.type.name == 'AudioSource'; at = tree(ao)
    assert at['m_Enabled'] == 1 and at['m_Resource']['m_PathID'] == cfg['clip'], 'run fix_rising_music first'
    assert [k['value'] for k in at['panLevelCustomCurve']['m_Curve']] == [0.0], at['panLevelCustomCurve']          # 2D before
    assert at['rolloffMode'] == 2 and at['MaxDistance'] == 500.0 and at['DopplerLevel'] == 0.0 and at['Spatialize'], (at['rolloffMode'], at['MaxDistance'])
    def key(t, v):
        return {'time': t, 'value': v, 'inSlope': 0.0, 'outSlope': 0.0, 'weightedMode': 0, 'inWeight': 0.3333333432674408, 'outWeight': 0.3333333432674408}
    at['panLevelCustomCurve']['m_Curve'] = [key(0.0, 1.0)]                                    # spatial blend 1: the distance rolloff applies
    at['spreadCustomCurve']['m_Curve'] = [key(0.0, 1.0)]                                      # spread 360 deg: stereo channels stay left / right
    at['Spatialize'] = False                                                                  # no HRTF / positional mono
    rc = at['rolloffCustomCurve']; rc['m_Curve'] = [key(0.0, 1.0), key(full / mx, 1.0), key(1.0, 0.0)]   # flat to `full`, smoothstep to 0 at `mx`
    at['MaxDistance'] = mx
    ao.save_typetree(at)
    print(f'P5-C. Rising music: stereo (spread 360, no spatializer), full volume to {full:g} m, silent at {mx:g} m (smoothstep), MaxDistance 500 -> {mx:g}')


# ---- N1 (6 Dec 2026): the game's rise shell (EldePodRiseShed, 'Earth Cap' + 'Lava Layer') is built from the head SkinnedMeshRenderer with a matrix that
# includes the renderer transform's scale: HeadMesh / BodyMesh had localScale 100, so the shell came out 100x the head (kilometres wide). A skinned mesh is not
# scaled by its own renderer transform, so 1 looks the same (user live test 6 Dec: the head looked normal, a fresh rise had no shell). RagdollSetup / LegsMesh untouched.
# EXPERIMENT (6 Dec, user request): the shell is built at the head renderer's scale (proved: 100 gave a 100x shell), so 0.001 should make BOTH layers
# (Earth Cap and Lava Layer) 1/1000 size = invisible. 1.0 = the shipped N1 fix (shell head-sized). A skinned mesh is not drawn at its renderer's scale.
# 6 Dec night, root cause of 'modded tripods cannot move after a rise': EldePodHeadSurface.FromMesh drops every triangle whose
# edge is under 1e-5 after the renderer scale (matrix scale = renderer scale x 0.005). 0.001 (2.2.0) and 0.05 (test-u) both gave 0 valid cells (live: 'LAB' sweep), so BuildCrumbs
# threw IndexOutOfRange on an empty candidate list, killed RiseUp and left RiseTripod=1 (no movement). Live sweep: 0.05 -> 0 cells, 0.1 -> 0, 0.2 -> 245, 0.4 -> 1154, >=0.8 -> full.
# 0.2 was the smallest size that leaves a few valid cells (enough for the crumb sampler) while the shell stays small and hidden; 1.0 = red cap visible.
# 17 Dec (game build 27459165, user): at 0.2 the Earth Cap is head-sized again and brown flat patches stay on the standing tripod's head; hiding Head/Earth Cap and
# Head/Shed Rubble live removed them. Mechanism (read from EldePodRiseShed.BuildLayers): the cap is a grid of cells that shed during the rise; at 0.2 only ~245 of 1200
# cells have head surface under them, the invalid cells never shed and remain as patches. The red Lava Layer is no longer a reason for the small scale: the manifest
# flag hideRiseLava (build_all.sh) makes BuildLayers skip creating it. TRIED 1.0 (test-u10, 17 Dec): did NOT remove the cap (the shed's soil mass stays at 0.141, the layers
# die only below 0.05; the cap is head-sized at 0.2 and at 1.0). Back to 0.2, the value shipped in 2.2.1 that is proven to let the tripod move after the rise.
N1_HEAD_SHELL_SCALE = 0.2
N1_SCALE_T = {7189446630386173905: '2005TripodRestored/HeadMesh', 484159112650975066: '2005TripodRestored/BodyMesh'}
def fix_n1_renderer_scale():
    for tid, path in N1_SCALE_T.items():
        o = objs[tid]; assert o.type.name == 'Transform'; t = tree(o)
        assert go_path(o.read().m_GameObject.read()) == path, (tid, path)
        assert all(t['m_LocalScale'][a] == 100.0 for a in 'xyz'), t['m_LocalScale']
        tgt = N1_HEAD_SHELL_SCALE if path.endswith('HeadMesh') else 1.0
        for a in 'xyz': t['m_LocalScale'][a] = tgt
        o.save_typetree(t)
    print(f'N1. HeadMesh renderer transform scale 100 -> {N1_HEAD_SHELL_SCALE:g}, BodyMesh 100 -> 1 (the rise shell is built at the HeadMesh renderer scale)')

# ---- EXPERIMENT (6 Dec 2026, user: "just try it"): no rise shell at all on the 2005 tripod (so no red 'Lava Layer'; the 'Earth Cap' goes too) ----
# EldePodRiseShed.BeginForRise (non-EldePod path) takes GetComponentInChildren<UberpodHeadForcer>(ai, true) and reads its field at +0x38 (headToReplace, the
# head SkinnedMeshRenderer); when that reference is null (Object.op_Implicit false) it returns before the shell is built (dis_s of BeginForRise, 6 Dec).
# Side effect (accepted by the user): UberpodHeadForcer loses its head reference (the Uber head swap on this rig may not work). NOT live-verified.
LAVA_FORCER = -4069670275023065964    # UberpodHeadForcer on 2005TripodRestored/.../HeadMesh
LAVA_HEAD_SMR = 3116433708814399686   # the HeadMesh SkinnedMeshRenderer it points to
def fix_rise_shell_off():
    o = objs[LAVA_FORCER]; t = tree(o); assert o.type.name == 'MonoBehaviour' and t['headToReplace']['m_PathID'] == LAVA_HEAD_SMR, t['headToReplace']
    t['headToReplace'] = {'m_FileID': 0, 'm_PathID': 0}; o.save_typetree(t)
    print('EXPERIMENT. UberpodHeadForcer.headToReplace -> null: EldePodRiseShed.BeginForRise finds no head renderer and builds no shell (no Earth Cap, no Lava Layer)')

# --- P3b. OG Movie Sounds edition --------------------------------------------------------------------------------------------------
# Every entry in editions.json editions.og.clips repoints ONE AudioClip object to the pack file. Names are kept (game code
# compares clip references), except entries with new_name: TripodAIController.HornGain29 looks clip NAMES up in a trim table
# (Horn_Clean_1..14 -1.2..-5.3 dB, horn_nrmlRng_healthy_1 -8.4 dB if <= 11.7 s, hornyHorns -10.1, ...), so reused objects with
# such names are renamed (no 05* name is in the table). All arrays sharing an object follow its new sound.
def apply_edition_og():
    ed = EDITIONS['editions']['og']; root = EDITIONS['pack_root']; q = EDITIONS['quality']
    entries = list(ed['clips'])
    cache = {}
    for e in entries:
        co = objs[e['clip']]; ct = tree(co)
        assert co.type.name == 'AudioClip' and ct['m_Name'] == e['old_name'], (e['clip'], ct['m_Name'], e['old_name'])
        key = (e['src'], e.get('quality', q), e.get('gain_db', 0.0), e.get('peak_db'), e.get('limit_db'))
        if key not in cache: cache[key] = make_fsb5(os.path.join(root, e['src']), quality=key[1], gain_db=key[2], peak_db=key[3], limit_db=key[4])
        replace_clip_data(co, cache[key][0], e.get('new_name'))
    print(f'OG edition: {len(entries)} clips repointed to the 2005 Tripod Sound Pack ({len(cache)} encodes)')
# ===== end P3-audio ====================================================================================================
# ---- P11 (5 Dec 2026, test-n batch): the "Recall" horn is mastered about 30 dB too quiet (user, 5 Dec: "the Recall horn doesnt play") ----
# TripodAIController.PlayRecallHornLocal28 (build 27159880 C, 0x180d177c0) plays a random clip of recallHornsClose on the
# 'hornclosest' source with gain HornGain29(clip) (a per-NAME trim table; no 05* name is in it), for the 2005 tripod and for a
# legacy-restored Uberpod alike; recallOrderHorns (the squad's answer, HornOrderClips order 2) holds the same two clips. The bank
# is 05recall1/05recall2, byte-identical to the 2005 donor's clips (decoded PCM sha1 6730020b6659 / 763bd39f56d6) and mastered
# RMS -42.7 / -43.9 dBFS (peak -25.6 / -24.8) against RMS -9.6..-14.6 (mean -13.2), peak 0..-2.8 dBFS for 05close1..8. So the
# horn does play, about 30 dB under the other horns. Fix: re-encode both at the close horns' mean RMS with a -1 dBFS ceiling
# (make_fsb5 limit_db, the P5-E method), appended to the resource stream (replace_clip_data). Movie edition only: the OG edition
# repoints both clips to the sound pack with its own loudness match (editions.json).
RECALL_DB_CEIL = -1.0
HORN_TARGET_LOUD3 = -7.5   # Phase 3 (23 Dec, HO1/HO3): match 05close2..8 and 05recall1..2 active blast to 05close1 (-6.8 dBFS Loud3s)
RECALL_CLIPS = (-5095958807380511965, -4316190508232933374)                 # 05recall1, 05recall2
RECALL_REF_CLIPS = (686922064917568163, -8204749759935919874, -6510141658876996450, 954669750394470403,
                    8406896395525057191, 4139994785874842969, -6284859415981491693, -6414172787241695994)   # 05close1..8
def _p11_pcm(co):
    import io as _io, array as _array, wave as _wave
    w = _wave.open(_io.BytesIO(b''.join(co.read().samples.values())))
    a = _array.array('h'); raw = w.readframes(w.getnframes()); a.frombytes(raw[:len(raw) - len(raw) % 2])
    return a, w
def _p11_rms_db(a):
    import math as _math; s = a[::3]
    return 20 * _math.log10(_math.sqrt(sum(x * x for x in s) / len(s)) / 32768.0)
def _p19_loud3_db(a, ch, fr):
    import math as _math
    mono = a[::ch]; step = max(1, fr // 20); frames = []
    for i in range(0, len(mono) - step, step):
        seg = mono[i:i + step:4]
        frames.append(_math.sqrt(sum(x * x for x in seg) / max(1, len(seg))) / 32768.0)
    top = sorted(frames, reverse=True)[:min(60, len(frames))]
    return 20 * _math.log10(max(1e-9, _math.sqrt(sum(x * x for x in top) / max(1, len(top)))))
def fix_recall_horn_level():
    if EDITION == 'og': print('P11. Recall horn level: skipped (the OG edition repoints 05recall1/2 to the pack)'); return
    import tempfile as _tf, shutil as _sh, wave as _wave
    tmp = _tf.mkdtemp(prefix='p05recall_')
    try:
        for pid, rms0 in zip(RECALL_CLIPS, (-42.7, -43.9)):
            co = objs[pid]; ct = tree(co)
            assert ct['m_Name'].startswith('05recall') and ct['m_LoadType'] == 2 and ct['m_CompressionFormat'] == 1, (pid, ct['m_Name'])
            a, w = _p11_pcm(co); r = _p11_rms_db(a)
            assert abs(r - rms0) < 1.0, (ct['m_Name'], r)                     # the quiet originals, as measured 5 Dec 2026
            l3 = _p19_loud3_db(a, w.getnchannels(), w.getframerate())
            gain = HORN_TARGET_LOUD3 - l3
            src = os.path.join(tmp, ct['m_Name'] + '.wav')
            with _wave.open(src, 'wb') as f:
                f.setnchannels(w.getnchannels()); f.setsampwidth(2); f.setframerate(w.getframerate()); f.writeframes(a.tobytes())
            data, info = make_fsb5(src, quality=EDITIONS['quality'], gain_db=gain, limit_db=RECALL_DB_CEIL)
            assert abs(info['length'] - ct['m_Length']) < 0.05 and info['channels'] == ct['m_Channels'] and info['frequency'] == ct['m_Frequency'], (info, ct['m_Length'])
            replace_clip_data(co, data)
            print(f'P11/HO1. Recall horn {ct["m_Name"]}: Loud3s {l3:.1f} -> about {HORN_TARGET_LOUD3:.1f} dBFS (gain {gain:+.1f} dB, ceiling {RECALL_DB_CEIL:g} dBFS), {len(data):,} B')
    finally:
        _sh.rmtree(tmp, ignore_errors=True)
def fix_close_horn_levels():
    if EDITION == 'og': print('HO3. Close horn levels: skipped (the OG edition repoints 05close1..8 to the pack)'); return
    import tempfile as _tf, shutil as _sh, wave as _wave
    tmp = _tf.mkdtemp(prefix='p05close_')
    try:
        for pid in RECALL_REF_CLIPS[1:]:                                     # 05close2..8 (05close1 is already -6.8 dBFS Loud3s)
            co = objs[pid]; ct = tree(co)
            assert ct['m_Name'].startswith('05close') and ct['m_LoadType'] == 2 and ct['m_CompressionFormat'] == 1, (pid, ct['m_Name'])
            a, w = _p11_pcm(co); l3 = _p19_loud3_db(a, w.getnchannels(), w.getframerate())
            assert -13.5 < l3 < -8.5, (ct['m_Name'], l3)                     # 3..5 dB quieter than 05close1 (-6.8 dBFS)
            gain = HORN_TARGET_LOUD3 - l3
            src = os.path.join(tmp, ct['m_Name'] + '.wav')
            with _wave.open(src, 'wb') as f:
                f.setnchannels(w.getnchannels()); f.setsampwidth(2); f.setframerate(w.getframerate()); f.writeframes(a.tobytes())
            data, info = make_fsb5(src, quality=EDITIONS['quality'], gain_db=gain, limit_db=RECALL_DB_CEIL)
            assert abs(info['length'] - ct['m_Length']) < 0.05 and info['channels'] == ct['m_Channels'] and info['frequency'] == ct['m_Frequency'], (info, ct['m_Length'])
            replace_clip_data(co, data)
            print(f'HO3. Close horn {ct["m_Name"]}: Loud3s {l3:.1f} -> about {HORN_TARGET_LOUD3:.1f} dBFS (gain {gain:+.1f} dB, ceiling {RECALL_DB_CEIL:g} dBFS), {len(data):,} B')
    finally:
        _sh.rmtree(tmp, ignore_errors=True)


def fix_uber_engine():
    sw = [o for o in env.objects if o.type.name == 'MonoBehaviour' and cls(o) == 'UberPodSwitcher']
    assert len(sw) == 1, len(sw)
    o = sw[0]; tt = tree(o)
    ref = tt['enginecloseup']; clip = objs[ref['m_PathID']].peek_name()
    assert clip == 'tripod_walk_redux', clip
    assert not objs[tt['Engine']['m_PathID']].read().m_Resource.path_id, 'regular Engine source has a clip'
    tt['enginecloseup'] = {'m_FileID': 0, 'm_PathID': 0}; o.save_typetree(tt)
    print(f'1. UberPodSwitcher {o.path_id}: enginecloseup {clip} -> null')
# fix_uber_engine() is kept for history but is NO LONGER CALLED (see N4, 3 Dec round 3): the donor Uberpod hum is restored
# by simply leaving enginecloseup untouched (still 'tripod_walk_redux' in the pristine bundle).

TAI_ID = -7847938041944315642   # TripodAIController on 2005TripodRestored (also hosts UberPodSwitcher, the red-lamp opt-out)
DRUNKWALK_CLIP = 7746555519944406013   # AudioClip '05drunkwalk' (= the mod's own deadsound, and the donor's sicksound)
def fix_engine_sounds():
    o = objs[TAI_ID]; assert cls(o) == 'TripodAIController', cls(o)
    tt = tree(o)
    assert tt['sicksound']['m_PathID'] == 0, tt['sicksound']       # pristine: null (the sick-silence bug)
    assert tt['deadsound']['m_PathID'] == DRUNKWALK_CLIP, tt['deadsound']   # pristine: 05drunkwalk (the death one-shot)
    tt['sicksound'] = {'m_FileID': 0, 'm_PathID': DRUNKWALK_CLIP}   # sick tripods/Uberpods now loop 05drunkwalk, as in 05
    tt['deadsound'] = {'m_FileID': 0, 'm_PathID': 0}                # no engine-type sound after death (user, 3 Dec)
    o.save_typetree(tt)
    print(f'N4. TripodAIController {o.path_id}: sicksound null -> 05drunkwalk; deadsound 05drunkwalk -> null')

# ---- Engine hum (6 Dec 2026, user: engine sounds, "re-enable it so they aren't muted"): the Hips 'Engine' AudioSource (UberPodSwitcher.Engine, walksources[1] /
# walkingsounds[0]) has NO clip in the mod (the donor 05 has 05sneak_walk there). The game un-mutes and plays every walk source after the rise
# (TripodRiseManager.AIGo, hot start), so giving it the mod's own engine loop makes an engine hum that runs whenever the tripod is up, standing or walking.
# The clip is the one the ragdoll Hips already use (2.4 s, stereo, loops). NOT live-verified: volume 0.6 is a guess under the walk loop. Undo: delete this call.
ENGINE_SRC = 9036293573639774777            # AudioSource on 2005TripodRestored/Armature/Root/Hips ("Engine")
ENGINE_CLIP = 1628362830989880045           # AudioClip 'tripod_engine_close_loop (1)'
ENGINE_VOLUME = 0.6
def fix_engine_idle_hum():
    ao = objs[ENGINE_SRC]; at = tree(ao); assert ao.type.name == 'AudioSource'
    assert (at['m_Enabled'], at['m_Resource']['m_PathID'], at['Loop'], at['m_PlayOnAwake'], at['Mute']) == (1, 0, True, True, True), at['m_Resource']
    co = objs[ENGINE_CLIP]; assert tree(co)['m_Name'] == 'tripod_engine_close_loop (1)'
    at['m_Resource'] = {'m_FileID': 0, 'm_PathID': ENGINE_CLIP}; at['m_Volume'] = ENGINE_VOLUME; ao.save_typetree(at)
    print(f'Engine hum. Hips Engine AudioSource {ENGINE_SRC}: clip none -> tripod_engine_close_loop (1), volume {ENGINE_VOLUME} (loop, un-muted by the game after the rise)')

# ---- Rise timing (Phase 1, 22 Dec 2026: RI1 lasers before moving, RI2 horn/deploy/engine overlap, shorter rise wait).
# 2.2.1 slowed IdleRaf (0.9 -> 0.5) and moved Horn to 35.5 s, which put Horn only 2.5 s before AIEnable and 4.3 s before RiseFinished (Deploy+StartRays),
# leaving only 4 s before ServerTriggerRiseHotStart unlocked walking (~148 s): the 14.09 s horn, 20.8 s heatray deploy and 23.3 s hot-start all piled up
# and heatrays could not finish deploying before walking.
# Fix (two parts):
#   1. fix_rise_timing(): keep IdleRaf at the 2005 donor speed 0.9, move Horn earlier (21.332 -> 6.0 s, ~6.7 s after standing up instead of 23.7 s / 71 s),
#      AIEnable -> 20.0 s (~1.4 s after the 14.09 s horn finishes), RiseFinished -> 21.0 s (starts Deploy + StartRays), and add a StartTimer event at 21.0 s.
#   2. fix_rise_hotstart_timer(): attach a cloned Timer (startAtRuntime=0, countMethod=1, seconds=21) on TripodRisingAnimation whose onTimerEnd invokes
#      public TripodAIController.ServerTriggerRiseHotStart("RiseDeployDone") right as HeatrayDeployFinal (20.833 s) finishes (~113.5 s from RiseUp instead of ~136 s).
#      Verified in GameAssembly.dll build 27585569 (0x15ab5b0): ServerTriggerRiseHotStart is idempotent (_riseHotStartTriggered guard), cancels the 136 s watchdog,
#      plays HotStart once + broadcasts ClientRpc, clears NetworkRiseTripod to unlock walking, and makes <SprayDust>'s later 136 s call a complete no-op.
RISE_IDLE_CLIP = -7575912052476302901       # AnimationClip 'Armature|NewIdle' 41.71 s (m_LoopTime=False)
RISE_CTRL = 242691819229954753              # AnimatorController 'Tripod' (IdleRaf = name hash 951016368, donor speed 0.9)
RISE_ANIM_GO = 1338187800991017944          # GameObject 2005TripodRestored/TripodRisingAnimation (active, holds Animator + AnimationEventsManager)
RISE_TIMER_TEMPLATE = 6795732217450967851   # Timer on PlayerUI/CapsUI/Heatray Deploy (countMethod=1, startAtRuntime=0, null UI refs)
RISE_HORN_TIME = 6.0
RISE_AIENABLE_TIME = 20.0
RISE_FINISHED_TIME = 21.0
RISE_HOTSTART_DELAY = 21
def _rise_timer_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-rise-hotstart-timer:' + tag).encode()).digest()[:8], 'little', signed=True)
def fix_rise_timing():
    ao = objs[RISE_IDLE_CLIP]; at = tree(ao); assert at['m_Name'] == 'Armature|NewIdle', at['m_Name']
    assert not at['m_MuscleClip']['m_LoopTime'], 'NewIdle must not loop'
    ev = at['m_Events']; assert [(e['functionName'], round(e['time'], 3)) for e in ev] == [('HeadIKOn', 0.0), ('Horn', 21.332), ('AIEnable', 36.764), ('RiseFinished', 37.642)], [(e['functionName'], e['time']) for e in ev]
    ev[1]['time'] = RISE_HORN_TIME
    ev[2]['time'] = RISE_AIENABLE_TIME
    ev[3]['time'] = RISE_FINISHED_TIME
    ev.append({'time': RISE_FINISHED_TIME, 'functionName': 'StartTimer', 'data': '', 'objectReferenceParameter': {'m_FileID': 0, 'm_PathID': 0}, 'floatParameter': 0.0, 'intParameter': 0, 'messageOptions': 0})
    ao.save_typetree(at)
    co = objs[RISE_CTRL]; ct = tree(co); assert co.type.name == 'AnimatorController' and ct['m_Name'] == 'Tripod', ct['m_Name']
    hit = [s['data'] for sm in ct['m_Controller']['m_StateMachineArray'] for s in sm['data']['m_StateConstantArray'] if s['data']['m_NameID'] == 951016368]
    assert len(hit) == 1 and abs(hit[0]['m_Speed'] - 0.9) < 1e-6, [h['m_Speed'] for h in hit]
    print(f'Phase 1 rise timing: IdleRaf kept at donor speed 0.9; NewIdle Horn->{RISE_HORN_TIME}s, AIEnable->{RISE_AIENABLE_TIME}s, RiseFinished+StartTimer->{RISE_FINISHED_TIME}s')
def fix_rise_hotstart_timer():
    orig = objs[RISE_TIMER_TEMPLATE]; sf = orig.assets_file
    assert orig.type.name == 'MonoBehaviour' and cls(orig) == 'Timer'
    go = objs[RISE_ANIM_GO]; tgo = tree(go); assert tgo['m_Name'] == 'TripodRisingAnimation' and tgo['m_IsActive']
    pid = _rise_timer_pid('hotstart'); assert pid not in objs, 'path id clash'
    pp = lambda p: {'m_FileID': 0, 'm_PathID': p}
    data = _copy.deepcopy(tree(orig))
    data['m_GameObject'] = pp(RISE_ANIM_GO)
    data['m_Enabled'] = 1
    data['hours'] = 0; data['minutes'] = 0; data['seconds'] = RISE_HOTSTART_DELAY
    data['startAtRuntime'] = 0; data['countMethod'] = 1; data['outputType'] = 0
    data['timerRunning'] = 0; data['timeRemaining'] = float(RISE_HOTSTART_DELAY)
    data['onTimerEnd'] = {'m_PersistentCalls': {'m_Calls': [{
        'm_Target': pp(AI_ID),
        'm_TargetAssemblyTypeName': 'TripodAIController, Assembly-CSharp',
        'm_MethodName': 'ServerTriggerRiseHotStart',
        'm_Mode': 5,
        'm_Arguments': {
            'm_ObjectArgument': pp(0),
            'm_ObjectArgumentAssemblyTypeName': 'UnityEngine.Object, UnityEngine',
            'm_IntArgument': 0, 'm_FloatArgument': 0.0,
            'm_StringArgument': 'RiseDeployDone', 'm_BoolArgument': 0,
        },
        'm_CallState': 2,
    }]}}
    o = _OR(sf, orig.reader, pid, orig.type_id, orig.serialized_type, orig.class_id, orig.type, 0, 0, None, None)
    o.save_typetree(data); sf.objects[pid] = o
    tgo['m_Component'].append({'component': pp(pid)}); go.save_typetree(tgo)
    ab = [x for x in env.objects if x.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab)
    ent = [v for k, v in tab['m_Container'] if v['asset']['m_PathID'] == NOSHELL_ROOT]; assert len(ent) == 1
    ent = ent[0]; end = ent['preloadIndex'] + ent['preloadSize']
    tab['m_PreloadTable'][end:end] = [pp(pid)]
    for k, v in tab['m_Container']:
        if v is ent: v['preloadSize'] += 1
        elif v['preloadIndex'] >= end: v['preloadIndex'] += 1
    ab.save_typetree(tab)
    print(f'Phase 1 rise hot-start timer: Timer {pid} added to TripodRisingAnimation ({RISE_HOTSTART_DELAY} s -> TripodAIController.ServerTriggerRiseHotStart)')

RAGDOLL_TRANSITION = 5230896124508966523   # 2005TripodRestored/RagdollSetup: RagdollTransition
def fix_uber_death_build():
    o = objs[RAGDOLL_TRANSITION]; assert cls(o) == 'RagdollTransition'
    tt = tree(o)
    assert tt['m_GameObject']['m_PathID'] == -7701442556908469950           # RagdollSetup
    src = tt['nonRagdollBones']
    assert len(src) == 95 and all(p['m_FileID'] == 0 and objs[p['m_PathID']].type.name == 'Transform' for p in src), len(src)
    assert src[0]['m_PathID'] == -6624226683632855699                       # Armature/Root/Hips/Head (visible rig)
    assert tt['nonRagdollBonesEldeUber'] == [], tt['nonRagdollBonesEldeUber']
    assert len(tt['ragdollBones']) == 95 and tt['UberHead']['m_PathID'] == 0 and tt['UberHips']['m_PathID'] == 0
    tt['nonRagdollBonesEldeUber'] = [{'m_FileID': 0, 'm_PathID': p['m_PathID']} for p in src]
    o.save_typetree(tt)
    print(f'N2. RagdollTransition {RAGDOLL_TRANSITION}: nonRagdollBonesEldeUber [] -> copy of nonRagdollBones (95)')

TRIPOD_ROOT_T = -1584121852956033815   # 2005TripodRestored: root Transform (no parent -- its own m_LocalPosition IS its world position)
def fix_prewarm_park_position():
    # N1 (3 Dec round 4, P7-A1): WotWTripodPrewarm.<BuildOne>d__72 (base-game pool-build coroutine) instantiates a
    # fresh pooled tripod clone and only calls SetActive(false) at the very end, after a multi-frame async-load +
    # frame-budget wait, with no SetParent/reposition in between. For that whole window the clone is fully active,
    # fully rendering, at whatever position its prefab asset is authored at -- an arbitrary leftover coordinate from
    # wherever the source object sat in the original scene, never meant to be seen. Confirmed safe to move: every
    # real (non-pool) spawn path reaches the tripod only through WotWTripodPrewarm.Acquire, which has exactly 5
    # callers (all TripodSpawner.ServerSpawn*), and every one sets the tripod's real position BEFORE reactivating it
    # (disassembled both ServerSpawnRiseTripod overloads) -- nothing depends on this raw authored position. Fix:
    # move it from (199.07, 110.0, -477.58) -- a plausible in-world spot, apparently how the user saw it 3 Dec -- to
    # 5000 m straight down, same X/Z, far below any terrain or flight range on this map (player-logged altitudes
    # this round were 110-310). This does not touch the real spawn-site positions (those are set at runtime by
    # ServerSpawnRiseTripod/ServerSpawnTripodAt/etc, not read from this prefab root).
    o = objs[TRIPOD_ROOT_T]; assert o.type.name == 'Transform', o.type.name
    tt = tree(o)
    assert tt['m_Father']['m_PathID'] == 0, tt['m_Father']                      # confirmed: prefab root, no parent
    p = tt['m_LocalPosition']
    assert abs(p['x'] - 199.0670166015625) < 1e-4 and abs(p['y'] - 110.0) < 1e-4 and abs(p['z'] - (-477.5750732421875)) < 1e-4, p
    tt['m_LocalPosition'] = {'x': p['x'], 'y': -5000.0, 'z': p['z']}
    o.save_typetree(tt)
    print(f'N1. Transform {TRIPOD_ROOT_T} (2005TripodRestored root): authored resting position y 110.0 -> -5000.0 (prewarm-pool exposure window, P7-A1)')

DONOR_CLIP = ('probeStart_v1 (1)', 170331072, 121376, 6.119999885559082)  # name, offset, size in sharedassets0.resource, length
def fix_probe_start():
    pls = [o for o in env.objects if o.type.name == 'MonoBehaviour' and cls(o) == 'ProbeLogic']
    pl = [o for o in pls if tree(o)['StartSound']['m_PathID']]
    assert len(pl) == 1, len(pl)
    cid = tree(pl[0])['StartSound']['m_PathID']
    for o in pls:
        if o is not pl[0]: assert tree(o)['StartSound']['m_PathID'] != cid
    co = objs[cid]; ct = tree(co)
    assert ct['m_Name'] == '23 Probe Start' and ct['m_CompressionFormat'] == 1 and ct['m_Channels'] == 2 and ct['m_Frequency'] == 48000, ct
    name, doff, dsize, dlen = DONOR_CLIP
    with open(f'{donor}/sharedassets0.resource', 'rb') as f: f.seek(doff); data = f.read(dsize)
    assert data[:4] == b'FSB5' and len(data) == dsize
    rname = ct['m_Resource']['m_Source'].rsplit('/', 1)[1]
    old = env.file.files[rname]; ob = bytes(old.bytes)
    pad = (-len(ob)) % 32; new_off = len(ob) + pad
    nr = EndianBinaryReader(ob + b'\0' * pad + data); nr.flags = old.flags
    env.file.files[rname] = nr
    ct['m_Name'] = name; ct['m_Length'] = dlen
    ct['m_Resource'] = {'m_Source': ct['m_Resource']['m_Source'], 'm_Offset': new_off, 'm_Size': dsize}
    co.save_typetree(ct)
    print(f'2. AudioClip {cid}: 23 Probe Start -> {name} (donor FSB5 {dsize} B appended at {new_off})')

STORM_SHADERS = {'Shader Graphs/Storm Shader', 'Shader Graphs/Storm Smoke Shader'}
def fix_storm_fog():
    n = 0
    for o in env.objects:
        if o.type.name != 'Material': continue
        m = o.read()
        try: shn = m.m_Shader.read().m_ParsedForm.m_Name
        except Exception: continue
        if shn not in STORM_SHADERS: continue
        tt = tree(o)
        fl = tt['m_SavedProperties']['m_Floats']
        idx = [i for i, (k, v) in enumerate(fl) if k == '_EnableFogOnTransparent']
        assert len(idx) == 1 and fl[idx[0]][1] == 0.0, (m.m_Name, idx)
        assert '_ENABLE_FOG_ON_TRANSPARENT' not in tt['m_ValidKeywords']
        fl[idx[0]] = (fl[idx[0]][0], 1.0)
        tt['m_ValidKeywords'].append('_ENABLE_FOG_ON_TRANSPARENT')
        o.save_typetree(tt); n += 1
        print(f'3. Material {o.path_id} {m.m_Name} ({shn}): fog on transparent 0 -> 1')
    assert n >= 2, n

def go_path(go):
    t = go.m_Transform.read(); parts = []
    while True:
        parts.append(t.m_GameObject.read().m_Name)
        if not t.m_Father.path_id: break
        t = t.m_Father.read()
    return '/'.join(reversed(parts))
THUNDER = {'RisingTripod/StormObjects (1)/DistantThunder': (1200.0, 32, 10000.0, 0)}
def fix_thunder_range():
    done = set()
    for o in env.objects:
        if o.type.name != 'GameObject': continue
        g = o.read()
        if g.m_Name not in ('LightningSounds', 'DistantThunder'): continue
        path = go_path(g)
        if path not in THUNDER: continue
        old_d, old_p, new_d, new_p = THUNDER[path]
        srcs = [c for c in g.m_Components if c.type.name == 'AudioSource']
        assert len(srcs) == 1, (path, len(srcs))
        ao = objs[srcs[0].path_id]; tt = tree(ao)
        assert tt['MaxDistance'] == old_d and tt['Priority'] == old_p, (path, tt['MaxDistance'], tt['Priority'])
        tt['MaxDistance'] = new_d; tt['Priority'] = new_p; ao.save_typetree(tt); done.add(path)
        print(f'4. AudioSource {ao.path_id} {path}: MaxDistance {old_d:g} -> {new_d:g}, priority {old_p} -> {new_p}')
    assert done == set(THUNDER), done

TFC_ID = -1761420645069597822
def fix_arm_chains():
    o = objs[TFC_ID]; assert cls(o) == 'TripodFingerChains'
    tt = tree(o)
    assert len(tt['chains']) == 8 and tt['bonesAreAnimated'] == 0, (len(tt['chains']), tt['bonesAreAnimated'])
    heat = tt['chains'][6:]; assert all(c['endBone']['m_PathID'] for c in heat) and not any(c['endBone']['m_PathID'] for c in tt['chains'][:6])
    heat_starts = {c['startBone']['m_PathID'] for c in heat}
    tt['chains'] = tt['chains'][:6]; o.save_typetree(tt)  # bonesAreAnimated stays 0 (28 Nov: 1 was the failed mechanism)
    n = 0
    for t in env.objects:
        if t.type.name != 'MonoBehaviour' or cls(t) != 'TailAnimator2': continue
        a = tree(t)
        if a['StartBone']['m_PathID'] in heat_starts:
            assert a['m_Enabled'] == 0 and a['StartAfterTPose'] == 1 and a['UseWaving'] == 1 and a['WavingRange'] == 0.5, a['m_Name']
            a['m_Enabled'] = 1; t.save_typetree(a); n += 1
    assert n == 2, n
    print(f'5. TripodFingerChains {TFC_ID}: 8 chains -> 6 arm chains (bonesAreAnimated stays 0); heatray TailAnimator2 x{n} enabled')

AI_ID = -7847938041944315642
def fix_uber_horns():
    o = objs[AI_ID]; assert cls(o) == 'TripodAIController'
    tt = tree(o)
    nm = lambda arr: [objs[r['m_PathID']].peek_name() for r in arr]
    assert len(tt['UberHornClose']) == 27 and len(tt['UberHornDistant']) == 16, (len(tt['UberHornClose']), len(tt['UberHornDistant']))
    assert nm(tt['UberHornClose'])[0].startswith('Horn_-_Horn') or nm(tt['UberHornClose'])[0], 'unexpected'
    close, far = tt['healthyhorns'], tt['healthydistanthorns']
    assert [n for n in nm(close)] == [f'05close{i}' for i in range(1, 9)], nm(close)
    assert [n for n in nm(far)] == [f'05far{i}' for i in range(1, 9)], nm(far)
    tt['UberHornClose'] = [dict(r) for r in close]; tt['UberHornDistant'] = [dict(r) for r in far]
    o.save_typetree(tt)
    print(f'6. TripodAIController {AI_ID}: UberHornClose 27 -> 8 (05close1..8), UberHornDistant 16 -> 8 (05far1..8)')

TRM_ID = -7331443826777326356
def fix_arm_trackers():
    o = objs[TRM_ID]; assert cls(o) == 'TripodRiseManager'
    tt = tree(o); assert len(tt['trackers']) == 30, len(tt['trackers'])
    assert all(cls(objs[r['m_PathID']]) == 'ObjectTrackerEx' for r in tt['trackers'])
    tt['trackers'] = []; o.save_typetree(tt)
    print(f'5b. TripodRiseManager {TRM_ID}: trackers 30 -> 0 (hip-arm bones no longer pinned to the rise rig)')

HARVEST_TARGET_T = -2768898944031174830   # 2005TripodRestored/Armature/Root/Harvest/HarvestTarget
def fix_harvest_target():
    o = objs[HARVEST_TARGET_T]; assert o.type.name == 'Transform'
    tt = tree(o); p = tt['m_LocalPosition']
    assert (round(p['x'], 2), round(p['y'], 2), round(p['z'], 2)) == (-0.71, 3.16, -6.46), p
    tt['m_LocalPosition'] = {'x': -0.71, 'y': -6.6, 'z': -6.46}  # 28 Nov pass 2: 2005 forward direction at the EldePod's depth (user: 'ahead if more normal'; the EldePod's own (-14.97,-6.6,-25.92) left tips hanging in the air)
    o.save_typetree(tt)
    print(f'9. HarvestTarget Transform {HARVEST_TARGET_T}: local position -> (-0.71, -6.6, -6.46) (below ground, ahead)')

TPC_ID = -2084668369288665548; CONTAINER_GO = 419712862442774115; FIGURE_GO = 5019747067920670272
def fix_cage_figure():
    o = objs[TPC_ID]; assert cls(o) == 'TripodPlayerController'
    tt = tree(o); h = tt['HumansInCages']
    assert len(h) == 17 and h[15]['m_PathID'] == CONTAINER_GO, (len(h), h[15])
    assert objs[CONTAINER_GO].read().m_Name == 'BegForLifeCrouchingStart' and objs[FIGURE_GO].read().m_Name == 'sportive05_m_highpoly'
    h[15] = {'m_FileID': 0, 'm_PathID': FIGURE_GO}; o.save_typetree(tt)
    print(f'7. TripodPlayerController {TPC_ID}: HumansInCages[15] container -> figure GO')

def fix_freelook_key():
    o = objs[TPC_ID]; assert cls(o) == 'TripodPlayerController'
    tt = tree(o); assert tt['freeLookKey'] == 306, tt['freeLookKey']
    tt['freeLookKey'] = 308; o.save_typetree(tt)
    print(f'10. TripodPlayerController {TPC_ID}: freeLookKey LeftCtrl 306 -> LeftAlt 308')

STORM_TARGET_T = -8798360544998238997
def fix_storm_target():
    o = objs[STORM_TARGET_T]; assert o.type.name == 'Transform'
    tt = tree(o); p = tt['m_LocalPosition']
    assert (round(p['x'], 1), round(p['y'], 2), round(p['z'], 1)) == (1914.0, 1097.34, 5096.0), p
    tt['m_LocalPosition'] = {'x': 871.53235, 'y': 1097.34326, 'z': -733.19604}; o.save_typetree(tt)
    print(f'11. StormTarget Transform {STORM_TARGET_T}: moved onto StormObjects (1) so the storm stays over the rise')

M_STORM_1, M_SMOKE_PORTAL = -6628243403970353085, -2103877481559300988
def fix_storm_blend():
    for pid, extra in ((M_STORM_1, True), (M_SMOKE_PORTAL, False)):
        o = objs[pid]; assert o.type.name == 'Material'
        tt = tree(o); fl = tt['m_SavedProperties']['m_Floats']
        def setf(key, old, new):
            idx = [i for i, (k, v) in enumerate(fl) if k == key]
            assert len(idx) == 1 and fl[idx[0]][1] == old, (pid, key, idx, [fl[i][1] for i in idx])
            fl[idx[0]] = (fl[idx[0]][0], new)
        if extra: setf('_ExcludeFromTUAndAA', 1.0, 0.0); setf('_StencilRef', 2.0, 0.0)
        setf('_RenderQueueType', 4.0, 3.0)
        assert tt['m_CustomRenderQueue'] == 3000, tt['m_CustomRenderQueue']
        tt['m_CustomRenderQueue'] = 2750
        o.save_typetree(tt)
        print(f'12. Material {pid} {tt["m_Name"]}: queue type 4 -> 3, custom queue 3000 -> 2750' + (', TAA exclusion off' if extra else ''))

SUCKER_R_SMR = 3702593883945516511; SUCKER_L_SMR = 32300605582383712; SUCKER_MESH = 868110952089053870
def fix_right_sucker_culling():
    o = objs[SUCKER_R_SMR]; assert o.type.name == 'SkinnedMeshRenderer'
    tt = tree(o); lt = tree(objs[SUCKER_L_SMR])
    assert not tt['m_UpdateWhenOffscreen'] and lt['m_UpdateWhenOffscreen'], (tt['m_UpdateWhenOffscreen'], lt['m_UpdateWhenOffscreen'])
    assert tt['m_Mesh']['m_PathID'] == lt['m_Mesh']['m_PathID'] == SUCKER_MESH and tt['m_AABB'] == lt['m_AABB']
    go = objs[tt['m_GameObject']['m_PathID']].read(); assert go.m_Name == 'Tentacle'
    assert go.m_Transform.read().m_Father.read().m_GameObject.read().m_Name == 'CageTentacleAnimation (1)'
    tt['m_UpdateWhenOffscreen'] = True; o.save_typetree(tt)
    print(f'13. SkinnedMeshRenderer {SUCKER_R_SMR} (right cage sucker Tentacle): updateWhenOffscreen 0 -> 1 (as the left sucker)')

ALIEN_AI_ID = -1056659070980604316
def fix_alien_gait_shake():
    o = objs[ALIEN_AI_ID]; assert cls(o) == 'AlienAIController'
    tt = tree(o); assert tt['gaitCameraShake'] == 1, tt['gaitCameraShake']
    tt['gaitCameraShake'] = 0; o.save_typetree(tt)
    print(f'14. AlienAIController {ALIEN_AI_ID}: gaitCameraShake 1 -> 0 (no footstep camera kick)')

# 4b. Thunder: audible across the map (quieter with distance), still full volume near the strike.
LIGHTNING_SOUNDS_SRC = 859355710557206671   # AudioSource on RisingTripod/StormObjects (1)/LightningSounds (= lightning_bolt.source)
THUNDER_CURVE = [(0.0, 1.0), (0.1, 1.0), (0.2, 0.65), (0.35, 0.42), (0.55, 0.26), (0.8, 0.15), (0.92, 0.1), (1.0, 0.0)]  # x = d / 6000 m
def _monotone_keys(pts):
    n = len(pts); sec = [(pts[i+1][1]-pts[i][1])/(pts[i+1][0]-pts[i][0]) for i in range(n-1)]
    tan = [sec[0]] + [0.0 if sec[i-1]*sec[i] <= 0 else 2/(1/sec[i-1]+1/sec[i]) for i in range(1, n-1)] + [sec[-1]]
    return [{'time': t, 'value': v, 'inSlope': m, 'outSlope': m, 'weightedMode': 0,
             'inWeight': 0.3333333432674408, 'outWeight': 0.3333333432674408} for (t, v), m in zip(pts, tan)]
def fix_thunder_far():
    o = objs[LIGHTNING_SOUNDS_SRC]; assert o.type.name == 'AudioSource'
    tt = tree(o)
    assert tt['MaxDistance'] == 1200.0 and tt['Priority'] == 32 and tt['rolloffMode'] == 2 and tt['DopplerLevel'] == 0.0, (tt['MaxDistance'], tt['Priority'], tt['rolloffMode'])
    old = [(round(k['time'], 3), round(k['value'], 3)) for k in tt['rolloffCustomCurve']['m_Curve']]
    assert old == [(0.016, 1.1), (0.702, 0.936), (0.999, 0.0), (1.0, 0.0)], old
    tt['MaxDistance'] = 6000.0; tt['Priority'] = 0
    tt['rolloffCustomCurve']['m_Curve'] = _monotone_keys(THUNDER_CURVE)
    o.save_typetree(tt)
    print(f'4b. AudioSource {o.path_id} LightningSounds: MaxDistance 1200 -> 6000, priority 32 -> 0, rolloff flat-then-cliff -> 1.0 to 600 m, 0.42 at 2.1 km, 0.15 at 4.8 km, 0 at 6 km')

# 13. Storm clouds appear 60 s after the storm rig activates (15 s before the first sky bolt) instead of at activation.
STORM_PS = {5364778223046975490: ('Storm 1 Small', 0.0), 1248774364672144610: ('Storm 1 Medium', 0.0),
            6405851588536274732: ('Storm 1 Large', 0.0), -3418991619028338300: ('Smoke Ring', 1.0),
            -702929199751971267: ('Smoke Ring Extra', 0.0)}   # RisingTripod/StormObjects (1)/NewStorm/* (RisingSequenceSync.stormParticles)
STORM_DELAY = 10.0   # P5-A: clouds born at T+10 so they are fully in (T+65) before the sky strikes (T+75, <StartStorm>d__32 waits 60 s + 15 s)
def fix_storm_delay():
    for pid, (name, old) in STORM_PS.items():
        o = objs[pid]; assert o.type.name == 'ParticleSystem'
        tt = tree(o); sd = tt['startDelay']
        assert tt['playOnAwake'] in (1, True) and sd['minMaxState'] == 0 and sd['scalar'] == old, (name, tt['playOnAwake'], sd['minMaxState'], sd['scalar'])
        sd['scalar'] = old + STORM_DELAY; o.save_typetree(tt)
        print(f'15. ParticleSystem {pid} {name}: startDelay {old:g} -> {old + STORM_DELAY:g} s')


PROBE_HEAD_T = 5795712317114935082        # Transform 2005-Probe-Visual/.../Bone.007/Bone.015 (ProbeLogic.bonehead, rig bone 0)
def fix_probe_head_roll():
    # ProbeSnakeRigBinder.Build bakes the head's rest offset O = Inverse(LookRotation(dir0, up0)) * head.rotation with
    # dir0 = rest(head) - rest(Bone.007) (= Bone.007's Y axis via the joint anchors) and up0 = normalize(ProjectOnPlane(head.up,
    # dir0)) (Vector3.up only if that is < 1e-3 long). The 2005 head bone is pitched 6.2 deg AND turned 1.64 deg about its own
    # Z relative to Bone.007, so up0 is the 6-deg residue of the bone's Y axis, 14.9 deg off the head's symmetry plane;
    # Drive writes head = visualFacing * O, i.e. the head is permanently rolled 14.9 deg. The game's own rig (ProbeEmberSpine_114m,
    # head Probe_Head_Seed) has head.up exactly along the chain and gets the Vector3.up fallback (no roll).
    # Fix: drop the 1.64-deg z (and 0.09-deg y) component of the local rotation, keep the author's 6.16-deg pitch.
    o = objs[PROBE_HEAD_T]; assert o.type.name == 'Transform'
    tt = tree(o); r = tt['m_LocalRotation']
    assert objs[tt['m_GameObject']['m_PathID']].read().m_Name == 'Bone.015'
    assert (round(r['x'], 5), round(r['y'], 5), round(r['z'], 5), round(r['w'], 5)) == (-0.05376, 0.00077, 0.0143, 0.99845), r
    tt['m_LocalRotation'] = {'x': -0.0537651, 'y': 0.0, 'z': 0.0, 'w': 0.9985536}; o.save_typetree(tt)
    print(f'P2a. Bone.015 Transform {PROBE_HEAD_T}: local rotation (-0.05376, 0.00077, 0.01430, 0.99845) -> (-0.05377, 0, 0, 0.99855) (head roll 14.9 -> 0 deg)')

# ===== P6-D3 (3 Dec 2026, round 3, N5 probe lag) =====
# Mechanism (27104697; same code shape on 26957277): ProbeSnakeRigBinder.Build (0x183eee7f0) runs synchronously for every 2005 rig:
# ProbeSnakeAgent.Awake -> BuildRig (2005-Probe-Visual, every machine at probe spawn), TentacleGrabAgent.BuildRig (PhysicsBasedAITentacle,
# first capture of each of 4 pool agents), TripodGroundGrab3D.BuildLegacyWrapSlot (PhysicsBasedAITentacle, 6 slots prewarmed 2 s after
# EVERY 2005 tripod spawn, every machine; Player.log 'tentacle N built (gripper + sleeve, 124-142 ms)'). Before stripping the rig it
# computes a joint rest pose: GetComponentsInChildren<Joint>(true) (pre-order), seed rest[bonehead] = bonehead.position, up to 200
# passes; a joint fills the unknown end (rest[t] = rest[ct] + (ct.TransformPoint(connectedAnchor)-ct.position) - (t.TransformPoint(anchor)
# -t.position), or the reverse). Bonehead = chain TIP (depth 91/121), joints child->parent: one link per pass = 91x207 / 179x372 joint
# visits. The rest pose feeds bindings/attachments; then every joint is DestroyImmediate()d before the rig is activated (independently
# re-verified: the joint-reading code runs hundreds of instructions before any of the 4 DestroyImmediate calls, which all run before
# the final SetActive(true) at the end of Build), and both prefabs are only built through this binder (SendAITentacle, the only
# InteriorTentacleAI reader, has no callers) -> the joints never simulate. Fix: star joints around the head body with anchors that
# reproduce the SAME rest pose: pass converges in 2 passes instead of 91/179.
# Must run AFTER fix_probe_head_roll() (reads the head bone's final rotation).
import struct as _p6_struct
P6D3_RIGS = {   # root GameObject, ProbeLogic (bonehead), expected (joints, pre-fix passes)
    '2005-Probe-Visual': (-5939671295570464915, 8228390078299712703, 207, 91),
    'PhysicsBasedAITentacle': (-2663158296478371981, 4579072677827942743, 372, 179),
}
def _p6_f32(x): return _p6_struct.unpack('<f', _p6_struct.pack('<f', x))[0]
def _p6_mat(lp, lr, ls):   # 4x4 TRS (row-major, column vectors) from Unity local position / rotation / scale
    x, y, z, w = lr['x'], lr['y'], lr['z'], lr['w']
    r = [[1 - 2*(y*y + z*z), 2*(x*y - z*w), 2*(x*z + y*w)],
         [2*(x*y + z*w), 1 - 2*(x*x + z*z), 2*(y*z - x*w)],
         [2*(x*z - y*w), 2*(y*z + x*w), 1 - 2*(x*x + y*y)]]
    s = (ls['x'], ls['y'], ls['z']); t = (lp['x'], lp['y'], lp['z'])
    return [[r[i][0]*s[0], r[i][1]*s[1], r[i][2]*s[2], t[i]] for i in range(3)] + [[0.0, 0.0, 0.0, 1.0]]
def _p6_mul(a, b): return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
def _p6_lin(m, v): return [m[i][0]*v[0] + m[i][1]*v[1] + m[i][2]*v[2] for i in range(3)]
def _p6_inv3(m):
    a, b, c = m[0][:3]; d, e, f = m[1][:3]; g, h, i = m[2][:3]
    det = a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g); assert abs(det) > 1e-12, det
    return [[(e*i - f*h)/det, (c*h - b*i)/det, (b*f - c*e)/det],
            [(f*g - d*i)/det, (a*i - c*g)/det, (c*d - a*f)/det],
            [(d*h - e*g)/det, (b*g - a*h)/det, (a*e - b*d)/det]]
def _p6_rig(root_go):
    """Hierarchy pre-order (= GetComponentsInChildren order) -> world matrices relative to the spawned root (root keeps only its
    scale: Instantiate replaces its position/rotation with a rigid spawn transform, which cancels out of every result here)."""
    gos, mats, comps = [], [], []
    def walk(gid, parent_m):
        g = tree(objs[gid]); cl = [c['component']['m_PathID'] for c in g['m_Component']]
        tr = [c for c in cl if objs[c].type.name == 'Transform']; assert len(tr) == 1
        t = tree(objs[tr[0]])
        if parent_m is None:
            s = t['m_LocalScale']; m = [[s['x'], 0, 0, 0], [0, s['y'], 0, 0], [0, 0, s['z'], 0], [0, 0, 0, 1.0]]
        else:
            m = _p6_mul(parent_m, _p6_mat(t['m_LocalPosition'], t['m_LocalRotation'], t['m_LocalScale']))
        gos.append(gid); mats.append(m); comps.append(cl)
        for ch in t['m_Children']: walk(tree(objs[ch['m_PathID']])['m_GameObject']['m_PathID'], m)
    sys.setrecursionlimit(max(sys.getrecursionlimit(), 5000)); walk(root_go, None)
    return gos, mats, comps
def _p6_pass(joints, mats, seed):
    """ProbeSnakeRigBinder.Build's rest-pose loop. joints = [(t_idx, ct_idx or None, anchor, connectedAnchor)] in order."""
    rest = {seed: [mats[seed][i][3] for i in range(3)]}; passes = visits = 0
    while passes < 200:
        passes += 1; changed = False
        for ti, ci, a, ca in joints:
            visits += 1
            if ci is None: continue
            kt, kc = ti in rest, ci in rest
            if kt == kc: continue
            ao = _p6_lin(mats[ti], a); co = _p6_lin(mats[ci], ca)
            if kt: rest[ci] = [rest[ti][k] + ao[k] - co[k] for k in range(3)]
            else:  rest[ti] = [rest[ci][k] + co[k] - ao[k] for k in range(3)]
            changed = True
        if not changed: break
    return rest, passes, visits
def fix_probe_lag_joint_star():
    v3 = lambda d: (d['x'], d['y'], d['z'])
    for name, (root_go, pl_id, n_joints, n_passes) in P6D3_RIGS.items():
        assert objs[root_go].read().m_Name == name, name
        pl = objs[pl_id]; assert cls(pl) == 'ProbeLogic'
        assert tree(pl)['m_GameObject']['m_PathID'] == root_go
        gos, mats, comps = _p6_rig(root_go)
        rb_of = {}; jobs = []
        for gi, cl in enumerate(comps):
            for c in cl:
                tn = objs[c].type.name
                if tn == 'Rigidbody': rb_of[c] = gi
                elif 'Joint' in tn: assert tn == 'ConfigurableJoint', (name, tn); jobs.append((gi, c))
        head_rb = tree(pl)['bonehead']['m_PathID']; head = rb_of[head_rb]
        assert len(jobs) == n_joints, (name, len(jobs))
        old = []
        for gi, c in jobs:
            t = tree(objs[c]); assert not t['m_AutoConfigureConnectedAnchor'] and t['m_ConnectedArticulationBody']['m_PathID'] == 0
            old.append((gi, rb_of.get(t['m_ConnectedBody']['m_PathID']), v3(t['m_Anchor']), v3(t['m_ConnectedAnchor'])))
        rest, passes, visits = _p6_pass(old, mats, head)
        assert passes == n_passes and len(rest) == len(rb_of) == n_joints + 1, (name, passes, len(rest), len(rb_of))
        jointed = {gi for gi, _ in jobs}; loose = [gi for gi in rb_of.values() if gi not in jointed]
        assert len(loose) == 1 and head in jointed and loose[0] != head, (name, loose)
        inv = _p6_inv3(mats[head]); hp = rest[head]; head_body = {v: k for k, v in rb_of.items()}
        new = []
        for gi, c in jobs:
            t = tree(objs[c])
            if gi == head:   # head joint -> the jointless body (Armature)
                tgt = loose[0]; anc = [_p6_f32(x) for x in _p6_lin([r + [0] for r in inv], [rest[tgt][k] - hp[k] for k in range(3)])]; can = [0.0, 0.0, 0.0]
            else:
                tgt = head; anc = [0.0, 0.0, 0.0]; can = [_p6_f32(x) for x in _p6_lin([r + [0] for r in inv], [rest[gi][k] - hp[k] for k in range(3)])]
            t['m_ConnectedBody'] = {'m_FileID': 0, 'm_PathID': head_body[tgt]}
            t['m_Anchor'] = dict(zip('xyz', anc)); t['m_ConnectedAnchor'] = dict(zip('xyz', can))
            objs[c].save_typetree(t)
            new.append((gi, tgt, tuple(anc), tuple(can)))
        rest2, passes2, visits2 = _p6_pass(new, mats, head)
        dev = max(sum((rest2[k][i] - rest[k][i])**2 for i in range(3))**0.5 for k in rest)
        assert passes2 == 2 and set(rest2) == set(rest) and dev < 1e-3, (name, passes2, dev)
        print(f'P6-D3. {name}: {n_joints} ConfigurableJoints re-anchored to the head body; binder rest-pose pass {passes} -> {passes2} passes, '
              f'{visits} -> {visits2} joint visits per build; rest pose max deviation {dev*1000:.4f} mm')
# ===== end P6-D3 ====================================================================================================

PROBE_PL = 8228390078299712703            # ProbeLogic on 2005-Probe-Visual (the snake visual rig)
HUM_OLD_AS = -3871129855090823331         # AudioSource on 2005-Probe-Visual/NewFOVMain (rig-root child; never moves)
HUM_NEW_AS = -7903021005161379560         # AudioSource on .../Bone.015/Control (child of the head bone; = ProbeLogic.Starter)
def fix_probe_hum_on_head():
    # ProbeSnakeRigBinder.Build copies ProbeLogic.Movin into ProbeSnakeVisuals.hum; OnSequence plays hum.PlayOneShot(startSound)
    # and hum.Play(); SetMotionIntensity/StealthTick drive hum.volume. The binder moves only chain bones (and their children);
    # NewFOVMain followed the head only through its ObjectTrackerEx, so the sound stays at the rig root near the tripod port.
    # The game's own rigs put the hum under the head bone (Ember: Probe_Head_Seed/Probe Hum; EldeProbe: Movin = Starter =
    # Bone.015/Control). Fix: Movin -> the Control AudioSource, given the hum source's loop/range/rolloff so it sounds the same.
    pl = objs[PROBE_PL]; assert cls(pl) == 'ProbeLogic'
    pt = tree(pl)
    assert pt['Movin']['m_PathID'] == HUM_OLD_AS and pt['Starter']['m_PathID'] == HUM_NEW_AS, (pt['Movin'], pt['Starter'])
    old = tree(objs[HUM_OLD_AS]); ao = objs[HUM_NEW_AS]; new = tree(ao)
    assert not old['m_audioClip']['m_PathID'] and not new['m_audioClip']['m_PathID']   # legacy field; Unity 6 plays m_Resource: see fix_probe_hum_clip (P4)
    assert (old['Loop'], old['MaxDistance'], old['rolloffMode']) == (True, 40.0, 2), (old['Loop'], old['MaxDistance'], old['rolloffMode'])
    assert (new['Loop'], new['MaxDistance'], new['rolloffMode'], new['m_Volume'], new['MinDistance']) == (False, 20.0, 1, 1.0, 1.0), new['MaxDistance']
    for k in ('Loop', 'MaxDistance', 'rolloffMode'): new[k] = old[k]
    new['rolloffCustomCurve'] = old['rolloffCustomCurve']
    ao.save_typetree(new)
    pt['Movin'] = {'m_FileID': 0, 'm_PathID': HUM_NEW_AS}; pl.save_typetree(pt)
    print(f'P2b. ProbeLogic {PROBE_PL}: Movin NewFOVMain -> Bone.015/Control AudioSource {HUM_NEW_AS} (Loop 0->1, MaxDistance 20->40, rolloff linear->hum custom curve)')

PROBE_METAL = 5136053055696968417         # Material 'metal 2': Body, both Body.003, Body.003 Extension 1-4 (probe body + head shell)
STEEL = {'_Metallic': 1.0, '_Smoothness': 0.82, '_Glossiness': 0.82, '_NormalScale': 0.25}
STEEL_RGB = (0.70, 0.71, 0.73)            # sRGB-space material colour (~0.45-0.49 linear): clear polished steel
def fix_probe_steel():
    # Feature (user 28 Nov 'clear steel look with metallic property'; 29 Nov test-f: 'good texture, but needs to be smooth, and
    # still metallic'; it read as rusted metal). HDRP Lit (keywords _NORMALMAP/_NORMALMAP_TANGENT_SPACE, no _MASKMAP) uses
    # _Metallic/_Smoothness directly, the base colour as the metal's specular colour, and _NormalScale as the tangent-space
    # normal strength (_BumpScale 0.41 is the legacy Standard field, unused by HDRP). The only surface detail left after P2c is
    # the tiling normal map 'metal 2 N' (1024 px DXT5nm, pure hammered/pitted grain, xy std 0.26 = about 15 deg of normal noise
    # at strength 1): on a metallic surface that grain breaks every reflection into speckle = the 'rusted' look. Fix: metallic 1,
    # smoothness 0.82 (polished), normal strength 1 -> 0.25 (faint cast-metal grain, surface reads smooth), base map 'metal 2'
    # (near-black rusty albedo) removed, base colour = steel grey 0.70. No detail map, mask map, emissive or AO is set.
    # No game code writes this material (ProbeMaterial only scrolls the eye material 'Body').
    o = objs[PROBE_METAL]; assert o.type.name == 'Material'
    tt = tree(o); assert tt['m_Name'] == 'metal 2'
    sp = tt['m_SavedProperties']
    fl = sp['m_Floats']; idx = {k: i for i, (k, v) in enumerate(fl)}
    assert (round(fl[idx['_Metallic']][1], 3), round(fl[idx['_Smoothness']][1], 3), round(fl[idx['_Glossiness']][1], 3), round(fl[idx['_NormalScale']][1], 3)) == (0.0, 0.243, 0.409, 1.0)
    for k, v in STEEL.items(): fl[idx[k]] = (k, v)
    co = sp['m_Colors']; cidx = {k: i for i, (k, v) in enumerate(co)}
    for k in ('_BaseColor', '_Color'):
        c = co[cidx[k]][1]; assert round(c['r'], 3) == 0.972 and round(c['g'], 3) == 0.972, (k, c)
        co[cidx[k]] = (k, {'r': STEEL_RGB[0], 'g': STEEL_RGB[1], 'b': STEEL_RGB[2], 'a': 1.0})
    te = sp['m_TexEnvs']; tidx = {k: i for i, (k, v) in enumerate(te)}
    for k in ('_BaseColorMap', '_MainTex'):
        t = te[tidx[k]][1]; assert objs[t['m_Texture']['m_PathID']].peek_name() == 'metal 2', k
        t['m_Texture'] = {'m_FileID': 0, 'm_PathID': 0}
    assert objs[te[tidx['_NormalMap']][1]['m_Texture']['m_PathID']].peek_name() == 'metal 2 N'
    for k in ('_DetailMap', '_MaskMap', '_EmissiveColorMap'): assert te[tidx[k]][1]['m_Texture']['m_PathID'] == 0, k
    assert '_MASKMAP' not in tt['m_ValidKeywords'] and '_DETAIL_MAP' not in tt['m_ValidKeywords']
    o.save_typetree(tt)
    print(f'P2c/P3a. Material {PROBE_METAL} metal 2: metallic 0 -> 1, smoothness 0.243 -> 0.82, normal strength 1 -> 0.25, base map removed, base colour 0.972 -> {STEEL_RGB}')

PROBE_START_CLIP = -9182304872187843152   # AudioClip 'ProbeStart' (3.77 s; Starter's clip, no current code plays Starter)
PROBE_HOVER_CLIP = 4745424344047311122    # AudioClip 'probeHover_v2' (60.70 s loop; the donor 05 Movin clip, byte-identical)
def fix_probe_hum_clip():
    # P2b repointed ProbeLogic.Movin (-> ProbeSnakeVisuals.hum) from NewFOVMain to Bone.015/Control, but only copied
    # Loop/range/rolloff: P2 checked the legacy m_audioClip field (0 on all 113 mod AudioSources); Unity 6 plays
    # m_Resource. NewFOVMain's m_Resource is 'probeHover_v2' (the 05 hover loop), Control's is 'ProbeStart'.
    # <OnSequence>d__49 does hum.PlayOneShot(startSound) then hum.Play(), SetMotionIntensity/StealthTick1102 swing its
    # pitch/volume, so since test-f the probe's moving loop is 'ProbeStart' looped instead of the 05 hover loop.
    # Donor 05 ProbeLogic (sharedassets0 #237102): Starter = Control (ProbeStart), Movin = NewFOVMain (probeHover_v2).
    # Fix: Control's clip = probeHover_v2 (Starter is only registered with WotWIndoorAudioMuffle30, never played).
    pl = objs[PROBE_PL]; assert cls(pl) == 'ProbeLogic'
    pt = tree(pl); assert pt['Movin']['m_PathID'] == HUM_NEW_AS, 'run fix_probe_hum_on_head (P2b) first'
    old = tree(objs[HUM_OLD_AS]); ao = objs[HUM_NEW_AS]; new = tree(ao)
    assert old['m_Resource']['m_PathID'] == PROBE_HOVER_CLIP and objs[PROBE_HOVER_CLIP].peek_name() == 'probeHover_v2', old['m_Resource']
    assert new['m_Resource']['m_PathID'] == PROBE_START_CLIP and objs[PROBE_START_CLIP].peek_name() == 'ProbeStart', new['m_Resource']
    assert bool(new['Loop']) and new['MaxDistance'] == 40.0 and new['m_audioClip']['m_PathID'] == 0, (new['Loop'], new['MaxDistance'])
    new['m_Resource'] = {'m_FileID': 0, 'm_PathID': PROBE_HOVER_CLIP}; ao.save_typetree(new)
    print(f'P4. Probe hum clip: AudioSource {HUM_NEW_AS} (Bone.015/Control = Movin) m_Resource ProbeStart -> probeHover_v2 (the 05 hover loop)')

CAGE_L = -5561569826777952870
def fix_cage_order():
    o = objs[CAGE_L]; assert cls(o) == 'CageLogic'
    tt = tree(o); n = tt['npcs']
    assert len(n) == 7 and all(r['m_PathID'] for r in n), [r['m_PathID'] for r in n]
    tt['npcs'] = [{'m_FileID': 0, 'm_PathID': 0} for _ in range(6)] + [dict(r) for r in n]; o.save_typetree(tt)
    print(f'8. CageLogic {CAGE_L}: npcs 7 -> 6 null + 7 (right cage fills first)')

# P3-R. Uberpod lamps red and too bright (game build 26957277). UberPodSwitcher.ApplyUberRedLamps1118 (from Start and
#   ConvertToUber; the mod pod starts regular and is converted) recolours every Light under ai.UberPodSpotlights and
#   uberspotlights to the static uberSpotlightColor (1, 0.12, 0.08), sets the VolumetricLightBeamHD beams to that flat colour
#   and multiplies Light.intensity and VolumetricLerp bottom/topExposureMultiplier by min(2, 1 + 0.5 * (lum(lamp)/lum(red) - 1))
#   (= x2 for the mod's white lamps). Its gates are static (UberRedSpotlights1118, set only in .cctor) except ONE data gate,
#   read right after _redLampsDone1118 is set (0x180f4357f..0x180f4364d):
#       var a = GetComponent<TripodVisualAdapter>();     // methodSpec 453562, slot 0x189b1b248
#       if (a != null && a.definition != null && a.definition.searchlightColor.a > 0) return;   // TripodVisualDefinition+0xcc
#   (SDK TripodVisualDefinition.cs: 'searchlightColor ... Alpha 0 = the game's own'). The same test skips
#   TripodAIController.AggroLampsGather1125, so the aggro red lamps and the pilot red-lamp toggle (both use the gathered list,
#   AggroLampsApply1125 iterates only it) are off too. Every other reader of a TripodVisualAdapter was traced (all generic
#   GetComponent/AddComponent<TVA> method specs and the TVA TypeInfo slot): ProbeModRegistry.SkinFor / ProbeSkinOwnerWait.Update
#   (probeContentId null -> IsNullOrEmpty -> same fallback as without TVA), TripodModRegistry.CreatureIdFor (returns
#   definition.creatureId -> set to the manifest's creatureId, which is what it returns today via the NetworkIdentity asset-id
#   path), TVA.RefreshSkinSounds (skinSounds null either way), TVA.CreateTemplate (skin mods only). The component is added
#   DISABLED with only `definition` set: its Awake/OnEnable/OnDisable = ApplyPresentationState, a no-op with null arrays;
#   LateUpdate returns at `started == false`; nothing else runs it. TVA.definition is [SerializeField] (attribute data checked).
#   Fix: new MonoScripts TripodVisualAdapter (WotW.Mods, Assembly-CSharp) and TripodVisualDefinition (WotW.ModContracts,
#   WotW.ModContracts), a TripodVisualDefinition asset (creatureId = mod.json creatureId, searchlightColor (1,1,1,1)), a disabled
#   TripodVisualAdapter on 2005TripodRestored (the UberPodSwitcher host) pointing at it, both added to the tripod-restored
#   preload range. New serialized types: script_id = MD4(class+namespace+assembly) and type-tree hash = XXH3-128(blob), both
#   formulas reproduced on the bundle's own 272 / 319 types; old_type_hash zero forces Unity's safe (by-name) read, the path
#   every mod MonoBehaviour already takes on this game build.
import copy as _copy, hashlib as _hashlib, struct as _struct
from UnityPy.helpers.TypeTreeNode import TypeTreeNode as _TTN
from UnityPy.streams import EndianBinaryWriter as _EBW
from UnityPy.enums import ClassIDType as _CID
from UnityPy.files.ObjectReader import ObjectReader as _OR

def _md4(msg):
    rol = lambda x, n: ((x << n) | (x >> (32 - n))) & 0xffffffff
    m = bytearray(msg) + b'\x80'
    while len(m) % 64 != 56: m.append(0)
    m += _struct.pack('<Q', len(msg) * 8)
    h = [0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476]
    F = (lambda x, y, z: (x & y) | (~x & z), lambda x, y, z: (x & y) | (x & z) | (y & z), lambda x, y, z: x ^ y ^ z)
    K = (0, 0x5a827999, 0x6ed9eba1)
    ORD = ((0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15), (0, 4, 8, 12, 1, 5, 9, 13, 2, 6, 10, 14, 3, 7, 11, 15),
           (0, 8, 4, 12, 2, 10, 6, 14, 1, 9, 5, 13, 3, 11, 7, 15))
    SH = ((3, 7, 11, 19), (3, 5, 9, 13), (3, 9, 11, 15))
    for i in range(0, len(m), 64):
        X = _struct.unpack('<16I', m[i:i + 64]); a, b, c, d = h
        for r in range(3):
            for j, k in enumerate(ORD[r]):
                a, b, c, d = d, rol((a + F[r](b, c, d) + X[k] + K[r]) & 0xffffffff, SH[r][j % 4]), b, c
        h = [(x + y) & 0xffffffff for x, y in zip(h, (a, b, c, d))]
    return _struct.pack('<4I', *h)
assert _md4(b'abc').hex() == 'a448017aaf21d8525fc10ae87aa6729d'

_M64 = (1 << 64) - 1
_XS = bytes.fromhex('b8fe6c3923a44bbe7c01812cf721ad1cded46de9839097db7240a4a4b7b3671fcb79e64eccc0e578825ad07dccff7221b8084674f743248e'
                    'e03590e6813a264c3c2852bb91c300cb88d0658b1b532ea371644897a20df94e3819ef46a9deacd8a8fa763fe39c343ff9dcbbc7c70b4f1d'
                    '8a51e04bcdb45931c89f7ec9d9787364eac5ac8334d3ebc3c581a0fffa1363eb170ddd51b7f0da49d316552629d4689e2b16be587d47a1fc'
                    '8ff8b8d17ad031ce45cb3a8f95160428afd7fbcabb4b407e')
def _xxh3_128_long(b):
    """XXH3-128, seed 0, default secret, inputs > 240 bytes (every MonoBehaviour type tree is). Returns Unity's Hash128 bytes."""
    r64 = lambda o, s=b: _struct.unpack_from('<Q', s, o)[0]
    P1, P2, P3, P4, P5, Q1, Q2, Q3 = (0x9E3779B185EBCA87, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x85EBCA77C2B2AE63,
                                      0x27D4EB2F165667C5, 0x9E3779B1, 0x85EBCA77, 0xC2B2AE3D)
    L = len(b); assert L > 240, L
    acc = [Q3, P1, P2, P3, P4, Q2, P5, Q1]
    def stripe(io, so):
        for i in range(8):
            dv = r64(io + 8 * i); dk = dv ^ r64(so + 8 * i, _XS)
            acc[i ^ 1] = (acc[i ^ 1] + dv) & _M64; acc[i] = (acc[i] + (dk & 0xffffffff) * (dk >> 32)) & _M64
    nb = (L - 1) // 1024
    for n in range(nb):
        for s in range(16): stripe(n * 1024 + s * 64, s * 8)
        for i in range(8):
            a = acc[i]; a ^= a >> 47; a ^= r64(128 + 8 * i, _XS); acc[i] = (a * Q1) & _M64
    for s in range(((L - 1) - 1024 * nb) // 64): stripe(nb * 1024 + s * 64, s * 8)
    stripe(L - 64, 121)
    def merge(so, r):
        for i in range(4):
            p = (acc[2 * i] ^ r64(so + 16 * i, _XS)) * (acc[2 * i + 1] ^ r64(so + 16 * i + 8, _XS))
            r = (r + ((p ^ (p >> 64)) & _M64)) & _M64
        r ^= r >> 37; r = (r * 0x165667919E3779F9) & _M64; return r ^ (r >> 32)
    return _struct.pack('<QQ', merge(11, (L * P1) & _M64), merge(117, ~(L * P2) & _M64))

RED_OPTOUT_ROOT = -7137157649955446730           # GameObject 2005TripodRestored (UberPodSwitcher, TripodAIController host)
RED_OPTOUT_TEMPLATE_MB = -441284599515626931     # its Legacy2005Restoration component (type layout template)
# MUST equal mod.json "creatureId". The OG edition carries its own: ModCatalog.Validate requires creatureId to start with mod.id + ":"
# (0.9.4L decompiled C, ModCatalog.c 229-254) and that edition's mod id ends in -og (build_all.sh sets the manifest's; 6 Dec 2026
# the game had listed the edition as UNAVAILABLE, "creatureId must be mod.id:content-name").
RED_OPTOUT_CREATURE_ID = 'legacy05.module3-active-26369083' + ('-og' if EDITION == 'og' else '') + ':tripod'
def _red_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-no-red-lamps:' + tag).encode()).digest()[:8], 'little', signed=True)

def _mono_scripts():
    """MonoScript typetrees by path id. Scripts added earlier in this run (red-lamp opt-out, pilot mute) cannot be re-read by
    UnityPy before the bundle is saved; they are skipped (the asserts only look at the game's own scripts)."""
    out = {}
    for o in env.objects:
        if o.type == _CID.MonoScript:
            try: out[o.path_id] = o.read_typetree()
            except ValueError: pass
    return out

def fix_uber_red_optout():
    go = objs[RED_OPTOUT_ROOT]; sf = go.assets_file; tgo = tree(go)
    assert tgo['m_Name'] == '2005TripodRestored' and len(tgo['m_Component']) == 23, (tgo['m_Name'], len(tgo['m_Component']))
    comps = {c['component']['m_PathID'] for c in tgo['m_Component']}
    assert 3198064165557613963 in comps and RED_OPTOUT_TEMPLATE_MB in comps      # UberPodSwitcher, Legacy2005Restoration
    assert cls(objs[3198064165557613963]) == 'UberPodSwitcher' and cls(objs[RED_OPTOUT_TEMPLATE_MB]) == 'Legacy2005Restoration'
    scripts = _mono_scripts()
    assert not [s for s in scripts.values() if s['m_ClassName'] in ('TripodVisualAdapter', 'TripodVisualDefinition')]
    ids = {k: _red_pid(k) for k in ('tva-script', 'tvd-script', 'tvd-asset', 'tva-component')}
    assert not set(ids.values()) & set(objs), 'path id clash'
    tmb = objs[RED_OPTOUT_TEMPLATE_MB]; ttype = tmb.serialized_type
    tms = objs[tree(tmb)['m_Script']['m_PathID']]
    base = [n for n in ttype.node.to_dict_list()][:12]   # MonoBehaviour Base, m_GameObject(3), m_Enabled, m_Script(3), m_Name(4)
    assert [n['m_Name'] for n in base] == ['Base', 'm_GameObject', 'm_FileID', 'm_PathID', 'm_Enabled', 'm_Script', 'm_FileID',
                                           'm_PathID', 'm_Name', 'Array', 'size', 'data'], [n['m_Name'] for n in base]
    pptr = [dict(n) for n in ttype.node.to_dict_list()[12:15]]   # PPtr<$GameObject> legacyTentacleRig + m_FileID, m_PathID
    assert pptr[0]['m_Type'] == 'PPtr<$GameObject>' and pptr[0]['m_Name'] == 'legacyTentacleRig'
    strn = [dict(n) for n in base[8:12]]                          # string layout, re-flagged as a plain public string field
    def tnode(rows):
        rows = [dict(r) for r in rows]
        for i, r in enumerate(rows): r.pop('m_Children', None); r['m_Index'] = i
        return _TTN.from_list(rows)
    pp_def = [dict(pptr[0], m_Type='PPtr<$TripodVisualDefinition>', m_Name='definition')] + pptr[1:]
    s_cid = [dict(strn[0], m_Name='creatureId', m_MetaFlag=0x8000), dict(strn[1], m_MetaFlag=0x4001)] + strn[2:]
    f = dict(pptr[1], m_Type='float', m_ByteSize=4, m_MetaFlag=0)
    col = [dict(m_Level=1, m_Type='ColorRGBA', m_Name='searchlightColor', m_ByteSize=16, m_Version=1, m_TypeFlags=0,
                m_MetaFlag=0, m_RefTypeHash=pptr[0].get('m_RefTypeHash', 0))] + \
          [dict(f, m_Level=2, m_Name=c, m_MetaFlag=1) for c in 'rgba']
    nodes = {'tva': tnode(base + pp_def), 'tvd': tnode(base + s_cid + col)}
    script_def = {'tva': ('TripodVisualAdapter', 'WotW.Mods', 'Assembly-CSharp', 'tva-script'),
                  'tvd': ('TripodVisualDefinition', 'WotW.ModContracts', 'WotW.ModContracts', 'tvd-script')}
    new_types = {}
    for k, (cn, ns, asm, sid_key) in script_def.items():
        ms = _OR(sf, tms.reader, ids[sid_key], tms.type_id, tms.serialized_type, tms.class_id, tms.type, 0, 0, None, None)
        mt = tms.read_typetree(); mt.update(m_Name=cn, m_ClassName=cn, m_Namespace=ns, m_AssemblyName=asm, m_ExecutionOrder=0,
                                         m_PropertiesHash={f'bytes[{i}]': 0 for i in range(16)})
        ms.save_typetree(mt); sf.objects[ms.path_id] = ms
        st = _copy.copy(sf.script_types[ttype.script_type_index])
        st.local_serialized_file_index = 0; st.local_identifier_in_file = ms.path_id
        sf.script_types.append(st)
        typ = _copy.copy(ttype); typ.node = nodes[k]
        typ.script_type_index = len(sf.script_types) - 1
        typ.script_id = _md4((cn + ns + asm).encode())
        typ.old_type_hash = bytes(16)
        w = _EBW(endian=sf.header.endian); typ.node.dump_blob(w, sf.header.version); blob = w.bytes
        typ.type_tree_content_hash = _xxh3_128_long(blob); typ.type_tree_serialized_size = len(blob); typ.type_dependencies = ()
        sf.types.append(typ); new_types[k] = (len(sf.types) - 1, typ)
    def new_mb(pid, k, data):
        ti, typ = new_types[k]
        o = _OR(sf, tmb.reader, pid, ti, typ, 114, _CID.MonoBehaviour, 0, 0, None, None)
        o.save_typetree(data); sf.objects[pid] = o; return o
    pp = lambda pid: {'m_FileID': 0, 'm_PathID': pid}
    new_mb(ids['tvd-asset'], 'tvd', {'m_GameObject': pp(0), 'm_Enabled': 1, 'm_Script': pp(ids['tvd-script']),
                                     'm_Name': 'Project05NoRedLamps', 'creatureId': RED_OPTOUT_CREATURE_ID,
                                     'searchlightColor': {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}})
    new_mb(ids['tva-component'], 'tva', {'m_GameObject': pp(RED_OPTOUT_ROOT), 'm_Enabled': 0, 'm_Script': pp(ids['tva-script']),
                                         'm_Name': '', 'definition': pp(ids['tvd-asset'])})
    tgo['m_Component'].append({'component': pp(ids['tva-component'])}); go.save_typetree(tgo)
    ab = [o for o in env.objects if o.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab)
    cont = {k: v for k, v in tab['m_Container']}
    assert (cont['tripod-restored']['preloadIndex'], cont['tripod-restored']['preloadSize']) == (0, 53569), cont['tripod-restored']
    assert cont['tripod-restored']['asset']['m_PathID'] == RED_OPTOUT_ROOT and len(tab['m_PreloadTable']) == 69850
    end = 53569
    tab['m_PreloadTable'][end:end] = [pp(ids[k]) for k in ('tva-component', 'tva-script', 'tvd-asset', 'tvd-script')]
    for k, v in tab['m_Container']:
        if k == 'tripod-restored': v['preloadSize'] += 4
        elif v['preloadIndex'] >= end: v['preloadIndex'] += 4
    ab.save_typetree(tab)
    print(f'P3-R. red-lamp opt-out: TripodVisualAdapter {ids["tva-component"]} (disabled) on 2005TripodRestored -> '
          f'TripodVisualDefinition {ids["tvd-asset"]} searchlightColor (1,1,1,1); scripts {ids["tva-script"]}, {ids["tvd-script"]}; '
          f'types {new_types["tva"][0]}, {new_types["tvd"][0]}')

# ---- P5-C2  Rising music silent for a player who is piloting a pod (user, test-j: "try to disable it for tripods playing") ----
# Mechanism (game code, build 26957277): DisableifExterminator (Assembly-CSharp, no namespace, NO serialized fields) .Start = InvokeRepeating("Fix", 0, 10);
# .Fix = if (TripodSpawner.Instance && TripodSpawner.Instance.PlayerControlledPod) gameObject.SetActive(false).  PlayerControlledPod is a per-machine
# field written by TripodPlayerController.TakeControl (the local player took a pod) and cleared by LocalFinishReleaseToHuman / ServerReleaseTripodToAI.
# Put on the Music GameObject: on a machine whose local player pilots a pod, the Music GO is deactivated at the next 10 s tick, which stops the AudioSource;
# humans/exterminators (PlayerControlledPod null) keep the global music. New script type added like fix_uber_red_optout (needs its helpers above).
MUTE_MUSIC_GO = -7550899719202977543       # GameObject RisingTripod/SinkHole/Music
MUTE_RIG_ROOT = 2848720706597847536        # GameObject RisingTripod (AssetBundle container 'arrival-restored')
def _mute_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-pilot-mute:' + tag).encode()).digest()[:8], 'little', signed=True)
def fix_rising_music_pilot_mute():
    go = objs[MUTE_MUSIC_GO]; sf = go.assets_file; tgo = tree(go)
    assert tgo['m_Name'] == 'Music' and len(tgo['m_Component']) == 2 and tgo['m_IsActive'], 'run fix_rising_music first (GO active)'
    assert objs[tgo['m_Component'][1]['component']['m_PathID']].type.name == 'AudioSource' or objs[tgo['m_Component'][0]['component']['m_PathID']].type.name == 'AudioSource'
    scripts = _mono_scripts()
    assert not [s for s in scripts.values() if s['m_ClassName'] == 'DisableifExterminator']
    sk = [s for s in scripts.values() if s['m_ClassName'] == 'Sinkhole']; assert len(sk) == 1 and (sk[0]['m_Namespace'], sk[0]['m_AssemblyName']) == ('', 'Assembly-CSharp')
    ids = {k: _mute_pid(k) for k in ('script', 'component')}
    assert not set(ids.values()) & set(objs), 'path id clash'
    tmb = objs[RED_OPTOUT_TEMPLATE_MB]; ttype = tmb.serialized_type
    tms = objs[tree(tmb)['m_Script']['m_PathID']]
    base = ttype.node.to_dict_list()[:12]
    assert [n['m_Name'] for n in base] == ['Base', 'm_GameObject', 'm_FileID', 'm_PathID', 'm_Enabled', 'm_Script', 'm_FileID',
                                           'm_PathID', 'm_Name', 'Array', 'size', 'data'], [n['m_Name'] for n in base]
    rows = [dict(r) for r in base]
    for i, r in enumerate(rows): r.pop('m_Children', None); r['m_Index'] = i
    node = _TTN.from_list(rows)
    cn, ns, asm = 'DisableifExterminator', '', 'Assembly-CSharp'
    ms = _OR(sf, tms.reader, ids['script'], tms.type_id, tms.serialized_type, tms.class_id, tms.type, 0, 0, None, None)
    mt = tms.read_typetree(); mt.update(m_Name=cn, m_ClassName=cn, m_Namespace=ns, m_AssemblyName=asm, m_ExecutionOrder=0,
                                     m_PropertiesHash={f'bytes[{i}]': 0 for i in range(16)})
    ms.save_typetree(mt); sf.objects[ms.path_id] = ms
    st = _copy.copy(sf.script_types[ttype.script_type_index])
    st.local_serialized_file_index = 0; st.local_identifier_in_file = ms.path_id
    sf.script_types.append(st)
    typ = _copy.copy(ttype); typ.node = node
    typ.script_type_index = len(sf.script_types) - 1
    typ.script_id = _md4((cn + ns + asm).encode())
    typ.old_type_hash = bytes(16)
    w = _EBW(endian=sf.header.endian); typ.node.dump_blob(w, sf.header.version); blob = w.bytes
    typ.type_tree_content_hash = _xxh3_128_long(blob); typ.type_tree_serialized_size = len(blob); typ.type_dependencies = ()
    sf.types.append(typ)
    pp = lambda pid: {'m_FileID': 0, 'm_PathID': pid}
    o = _OR(sf, tmb.reader, ids['component'], len(sf.types) - 1, typ, 114, _CID.MonoBehaviour, 0, 0, None, None)
    o.save_typetree({'m_GameObject': pp(MUTE_MUSIC_GO), 'm_Enabled': 1, 'm_Script': pp(ids['script']), 'm_Name': ''})
    sf.objects[ids['component']] = o
    tgo['m_Component'].append({'component': pp(ids['component'])}); go.save_typetree(tgo)
    ab = [x for x in env.objects if x.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab)
    ent = [v for k, v in tab['m_Container'] if v['asset']['m_PathID'] == MUTE_RIG_ROOT]; assert len(ent) == 1
    ent = ent[0]; end = ent['preloadIndex'] + ent['preloadSize']
    tab['m_PreloadTable'][end:end] = [pp(ids['component']), pp(ids['script'])]
    for k, v in tab['m_Container']:
        if v is ent: v['preloadSize'] += 2
        elif v['preloadIndex'] >= end: v['preloadIndex'] += 2
    ab.save_typetree(tab)
    print(f'P5-C2. Music GO: DisableifExterminator {ids["component"]} (script {ids["script"]}) added; silent while the local player pilots a pod')

# ---- 17 Dec 2026 (game build 27459165): no rise shell for the 2005 tripod (the brown Earth Cap that never sheds) -------------------------------
# On this build EldePodRiseShed.BeginForRise (legacy path) builds the head surface from SkinnedMeshRenderer.BakeMesh (the posed head), so the old renderer-scale
# trick no longer shrinks the cap (same 46 m cap at scale 0.2 and 1.0); the shed's soil mass stays at 0.141 (layers are destroyed only below 0.05), so the brown
# Earth Cap stays for good (user: not an issue on the previous build). BeginForRise takes GetComponentInChildren<UberpodHeadForcer>(ai, true).headToReplace and
# returns with no shell when it is null. UberPodSwitcher keeps its OWN serialized reference to the original forcer ("fuc") and calls UberPodify only through it
# (ConvertToUber, Start: checked by scanning the call sites), so the Uberpod head swap does not depend on which forcer GetComponentInChildren finds.
# Fix: a second UberpodHeadForcer on the ROOT object (components of the root come before those of its children), a copy of the original with headToReplace = null.
# Everything else on the copy (mesh, materials, RagdollHead) stays as on the original. UNTESTED IN GAME: the rise must still finish and the tripod must move.
NOSHELL_ROOT = -7137157649955446730          # GameObject 2005TripodRestored (TripodAIController, UberPodSwitcher, ...)
def _noshell_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-no-shell:' + tag).encode()).digest()[:8], 'little', signed=True)
def fix_rise_shell_none():
    orig = objs[LAVA_FORCER]; sf = orig.assets_file
    assert orig.type.name == 'MonoBehaviour' and cls(orig) == 'UberpodHeadForcer'
    assert tree(orig)['headToReplace']['m_PathID'] == LAVA_HEAD_SMR, 'the original forcer must keep pointing at the head'
    go = objs[NOSHELL_ROOT]; tgo = tree(go); assert tgo['m_Name'] == '2005TripodRestored'
    pid = _noshell_pid('forcer'); assert pid not in objs, 'path id clash'
    pp = lambda p: {'m_FileID': 0, 'm_PathID': p}
    data = _copy.deepcopy(tree(orig)); data['m_GameObject'] = pp(NOSHELL_ROOT); data['headToReplace'] = pp(0)
    o = _OR(sf, orig.reader, pid, orig.type_id, orig.serialized_type, orig.class_id, orig.type, 0, 0, None, None)
    o.save_typetree(data); sf.objects[pid] = o
    tgo['m_Component'].append({'component': pp(pid)}); go.save_typetree(tgo)
    ab = [x for x in env.objects if x.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab)
    ent = [v for k, v in tab['m_Container'] if v['asset']['m_PathID'] == NOSHELL_ROOT]; assert len(ent) == 1
    ent = ent[0]; end = ent['preloadIndex'] + ent['preloadSize']
    tab['m_PreloadTable'][end:end] = [pp(pid)]
    for k, v in tab['m_Container']:
        if v is ent: v['preloadSize'] += 1
        elif v['preloadIndex'] >= end: v['preloadIndex'] += 1
    ab.save_typetree(tab)
    print(f'U7. rise shell off for the 2005 tripod: second UberpodHeadForcer {pid} on the root with headToReplace = null (original {LAVA_FORCER} untouched, UberPodSwitcher.fuc still uses it)')

# ---- AUDIT-1: lightning-bolt point light casts no shadows (frame spike at every sky strike) --------------------------------
# Light on RisingTripod/StormObjects (1)/Thunder_And_Lightning (1)/lightning_bolt sky1 (1)/lightning bolt light: Point, hard shadows,
# range 30000 m, intensity 48. Active with the bolt GO at each strike; lightning_bolt.refresh_light_obj never uses it (light_obj is
# runtime-only, light_intensity_ratio 0). HDRP decides shadow casting from Light.shadows (HDAdditionalLightData.ShadowsEnabled).
BOLT_LIGHT = -3794919846814203622
def fix_bolt_light_noshadow():
    o = objs[BOLT_LIGHT]; assert o.type.name == 'Light'
    t = tree(o)
    assert t['m_Type'] == 2 and t['m_Shadows']['m_Type'] == 1 and round(t['m_Range']) == 30000, (t['m_Type'], t['m_Shadows']['m_Type'], t['m_Range'])
    assert objs[t['m_GameObject']['m_PathID']].read_typetree()['m_Name'] == 'lightning bolt light'
    t['m_Shadows']['m_Type'] = 0; o.save_typetree(t)
    print(f'AUDIT-1. Light {BOLT_LIGHT} lightning bolt light: point-light shadows hard -> off')

# ---- shared helpers -------------------------------------------------------------------------------------------------------
def _lin_keys(pts):
    """AnimationCurve keys with linear tangents through (time, value) points."""
    keys = []
    for i, (t, v) in enumerate(pts):
        ins = 0.0 if i == 0 else (v - pts[i-1][1]) / (t - pts[i-1][0])
        outs = 0.0 if i == len(pts) - 1 else (pts[i+1][1] - v) / (pts[i+1][0] - t)
        keys.append({'time': float(t), 'value': float(v), 'inSlope': float(ins), 'outSlope': float(outs), 'weightedMode': 0,
                     'inWeight': 0.3333333432674408, 'outWeight': 0.3333333432674408})
    return keys
def _gradient(g, colour_pts, alpha_pts):
    """Fill a serialized Gradient in place: colour keys are grey levels (r=g=b), alpha keys separate; max 8 each."""
    assert len(colour_pts) <= 8 and len(alpha_pts) <= 8
    for i in range(8):
        cv = colour_pts[i][1] if i < len(colour_pts) else 0.0
        av = alpha_pts[i][1] if i < len(alpha_pts) else 0.0
        g[f'key{i}'] = {'r': float(cv), 'g': float(cv), 'b': float(cv), 'a': float(av)}
        g[f'ctime{i}'] = int(round(colour_pts[i][0] * 65535)) if i < len(colour_pts) else 0
        g[f'atime{i}'] = int(round(alpha_pts[i][0] * 65535)) if i < len(alpha_pts) else 0
    g['m_Mode'] = 0; g['m_NumColorKeys'] = len(colour_pts); g['m_NumAlphaKeys'] = len(alpha_pts)

# ---- P5-A (replaces P3-S1): storm fade, size and overcast ----------------
# Timeline (s after T = rig activation; hard-coded in LightningTimer.<StartStorm>d__32): overcast volume from T+0, sky strikes
# T+75..120 (first bolt 76.5..80), rise T+180..210, StormObjects (1) destroyed ~T+380.
# Storm Shader (M_Storm_1): alpha (and, via HDRP ApplyBlendMode, all its emission) x saturate(COLOR.r)  -> ColorModule = cloud opacity;
#   in-cloud lightning (the bright flickering centre, _Lightning_Intensity 15 x HDR _Lightning_Color) x Custom1.y (TEXCOORD0.w, PS line
#   'mad r5.xyz, v5.wwww, r7.xyzx, r5.xyzx') -> CustomDataModule vector0_1 = lightning-centre switch (authored constant 1.0).

STORM_LIFE = 250.0    # big-disc particle life (was 210): born T+10, die T+260, after the last fade-out (T+240)
# per disc: (fade-in start, fully in, fade-out start, fully out), absolute seconds after T. Outside first, centre last; all full by T+65.
STORM_DISCS = {6405851588536274732: ('Storm 1 Large', (10.0, 45.0, 165.0, 240.0)),
               1248774364672144610: ('Storm 1 Medium', (20.0, 55.0, 160.0, 235.0)),
               5364778223046975490: ('Storm 1 Small', (35.0, 65.0, 150.0, 225.0))}
STORM_RINGS = {-3418991619028338300: ('Smoke Ring', 1.0, False), -702929199751971267: ('Smoke Ring Extra', 0.0, True)}  # authored startDelay, looping
RING_FADE = (45.0, 65.0, 145.0, 190.0)    # emission 0 -> full -> 0 (particles live <= 23 s: rings gone by ~T+213)
CORE_FADE = (70.0, 77.0, 140.0, 150.0)    # in-cloud lightning centre: off until T+70, full with the first sky bolt, off before the fade-out

def _fade_pts(t0, t1, t2, t3, x):          # 0 -> 1 -> 0 with half-way keys, x() maps absolute time to 0..1
    pts = [(0.0, 0.0)] if x(t0) > 1e-4 else []
    pts += [(x(t0), 0.0), (x((t0 + t1) / 2), 0.45), (x(t1), 1.0), (x(t2), 1.0), (x((t2 + t3) / 2), 0.45), (x(t3), 0.0), (1.0, 0.0)]
    return pts

def fix_storm_fade():
    born = STORM_DELAY; a = lambda t: (t - born) / STORM_LIFE          # absolute storm time -> normalised particle age
    assert all(born <= f[0] < f[1] < f[2] < f[3] < born + STORM_LIFE - 5 for _, f in STORM_DISCS.values())
    assert CORE_FADE[1] <= 75.0 + 2.0 and CORE_FADE[3] <= min(f[2] for _, f in STORM_DISCS.values()), 'centre must come last / go first'
    for pid, (name, fade) in STORM_DISCS.items():
        o = objs[pid]; assert o.type.name == 'ParticleSystem'
        tt = tree(o); im = tt['InitialModule']; cm = tt['ColorModule']; cd = tt['CustomDataModule']
        assert tt['startDelay']['scalar'] == STORM_DELAY, (name, tt['startDelay']['scalar'], 'run fix_storm_delay first')
        assert not tt['looping'] and abs(tt['lengthInSec'] - 211.0) < 1e-3, name
        assert im['startLifetime']['minMaxState'] == 0 and im['startLifetime']['scalar'] == 210.0, name
        assert cm['enabled'] in (0, False), (name, cm['enabled'])
        assert im['startColor']['minMaxState'] == 0 and im['startColor']['maxColor'] == {'r': 1.0, 'g': 1.0, 'b': 1.0, 'a': 1.0}, name
        assert cd['enabled'] and cd['mode0'] == 1 and cd['vectorComponentCount0'] == 2, name
        v1 = cd['vector0_1']; assert v1['minMaxState'] == 0 and v1['scalar'] == 1.0, (name, v1['minMaxState'], v1['scalar'])
        # the erosion reveal (Custom1.x) is keyed on normalised age: its closing ramp must start after this disc is invisible
        ek = cd['vector0_0']['maxCurve']['m_Curve']; assert len(ek) == 4 and ek[2]['value'] == 1.0, name
        assert born + ek[2]['time'] * STORM_LIFE > fade[3] and born + ek[1]['time'] * STORM_LIFE < fade[0] + 5, (name, ek[1]['time'], ek[2]['time'])
        im['startLifetime']['scalar'] = STORM_LIFE
        pts = _fade_pts(*fade, a)
        cm['enabled'] = True; cm['gradient']['minMaxState'] = 1
        _gradient(cm['gradient']['maxGradient'], pts, pts)
        v1['minMaxState'] = 1; v1['scalar'] = 1.0
        v1['maxCurve']['m_Curve'] = _lin_keys(_fade_pts(*CORE_FADE, a))
        o.save_typetree(tt)
        print(f'P5-A1. ParticleSystem {pid} {name}: life 210 -> {STORM_LIFE:g} s, opacity 0 -> 1 T+{fade[0]:g}..{fade[1]:g}, '
              f'1 -> 0 T+{fade[2]:g}..{fade[3]:g}; in-cloud lightning (Custom1.y) on T+{CORE_FADE[0]:g}..{CORE_FADE[1]:g}, off T+{CORE_FADE[2]:g}..{CORE_FADE[3]:g}')
    for pid, (name, d0, loops) in STORM_RINGS.items():
        o = objs[pid]; assert o.type.name == 'ParticleSystem'
        tt = tree(o); em = tt['EmissionModule']; r = em['rateOverTime']
        start = d0 + STORM_DELAY; dur = 185.0
        assert tt['startDelay']['scalar'] == start, (name, tt['startDelay']['scalar'])
        assert abs(tt['lengthInSec'] - dur) < 1e-3 and bool(tt['looping']) == loops and r['minMaxState'] == 0, (name, tt['looping'], r['minMaxState'])
        assert r['scalar'] in (7.0, 2.0), (name, r['scalar'])
        assert start < RING_FADE[0] and RING_FADE[3] < start + dur, name
        s = lambda t: (t - start) / dur                    # absolute storm time -> normalised system time
        r['minMaxState'] = 1                               # curve x scalar (scalar stays the authored rate)
        r['maxCurve']['m_Curve'] = _lin_keys(_fade_pts(*RING_FADE, s))
        tt['looping'] = False                              # Smoke Ring Extra looped until the rig was destroyed (~T+380)
        o.save_typetree(tt)
        print(f'P5-A1. ParticleSystem {pid} {name}: emission ramps in T+{RING_FADE[0]:g}..{RING_FADE[1]:g}, out T+{RING_FADE[2]:g}..{RING_FADE[3]:g}'
              + (', looping off' if loops else ''))

# ---- P5-A2: storm about 2x higher and 2.5x wider, centre kept; sky bolts start inside the raised cloud ---------------------------
# NewStorm (all 5 storm systems: Local simulation space, scalingMode Hierarchy, mesh discs + billboard rings) scales with its Transform.
# StormObjects (1) (moved by MoveFlockTowards, fix 11) is NOT touched, so fix 11 / StormTarget stay valid. Horizontal centre unchanged.
STORM_HEIGHT_X = 2.0     # height above RisingPosition: 405 m -> 811 m (cloud plane)
STORM_SCALE = 2.5        # width/size factor (user: 2-3x). Large disc radius 537 m -> 1343 m
NEWSTORM_T, STORMOBJ_T, RISINGPOS_T = 6880061453160544053, 4443734966401175602, -2486992582806721788
BOLT_MB, HOST_T = 8910221434706028979, -7987672016452942984    # lightning_bolt on 'lightning_bolt sky1 (1)'; its StartPoint (Host)
HOST_OFFSET0 = 44.61     # Host (bolt start) is 44.6 m above the NewStorm pivot (between the Large/Medium discs and the Small disc)
def _qrot_inv(q, v):     # rotate v by the inverse of unit quaternion q
    x, y, z, w = -q['x'], -q['y'], -q['z'], q['w']
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return (v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx))
def fix_storm_size():
    so = tree(objs[STORMOBJ_T])['m_LocalPosition']; rp = tree(objs[RISINGPOS_T])['m_LocalPosition']
    assert round(so['y'], 3) == 1097.343 and round(rp['y'], 2) == 359.95, (so, rp)
    nt = tree(objs[NEWSTORM_T]); p, s = nt['m_LocalPosition'], nt['m_LocalScale']
    assert (round(p['x'], 2), round(p['y'], 2), round(p['z'], 2)) == (-670.5, -332.0, 328.0), p
    assert (round(s['x'], 4), round(s['y'], 4), round(s['z'], 4)) == (20.2152, 22.8055, 20.2152), s
    assert nt['m_LocalRotation'] == {'x': 0.0, 'y': 0.0, 'z': 0.0, 'w': 1.0} or abs(nt['m_LocalRotation']['w'] - 1.0) < 1e-6
    old_y = so['y'] + p['y']; h0 = old_y - rp['y']                       # 765.34 - 359.95 = 405.39 m above the rise point
    new_y = rp['y'] + STORM_HEIGHT_X * h0
    p['y'] = new_y - so['y']
    for k in 'xyz': s[k] = s[k] * STORM_SCALE
    objs[NEWSTORM_T].save_typetree(nt)
    # sky bolt start: lightning_bolt.OnEnable sets StartPoint.localPosition = Startpoint + (rand +-30, 0, rand +-30); the parent chain
    # maps local axes 1:1 onto world axes (checked: +1 local y = +0.9998 m world y), so add the height change to y.
    bo = objs[BOLT_MB]; assert cls(bo) == 'lightning_bolt'
    bt = tree(bo); sp = bt['Startpoint']; assert bt['StartPoint']['m_PathID'] == HOST_T
    assert (round(sp['x'], 1), round(sp['y'], 1), round(sp['z'], 1)) == (-1174.9, 273.3, 1368.9), sp
    ht = tree(objs[HOST_T]); hp = ht['m_LocalPosition']
    assert (round(hp['x'], 1), round(hp['y'], 1), round(hp['z'], 1)) == (-1174.9, 273.3, 1368.9), hp
    dy = ((new_y + HOST_OFFSET0 * STORM_SCALE) - (old_y + HOST_OFFSET0)) / 0.9998
    sp['y'] += dy; hp['y'] += dy
    bo.save_typetree(bt)
    # keep the strike flash light (Host/Spot Light (1), spot, range 1000 m) where it was, so the ground flash is unchanged
    kids = [c['m_PathID'] for c in ht['m_Children']]
    sl = [k for k in kids if objs[tree(objs[k])['m_GameObject']['m_PathID']].read_typetree()['m_Name'] == 'Spot Light (1)']
    assert len(sl) == 1, kids
    lt = tree(objs[sl[0]]); lp = lt['m_LocalPosition']; hs = ht['m_LocalScale']
    assert all(abs(hs[k] - 1.0) < 1e-4 for k in 'xyz'), hs
    d = _qrot_inv(ht['m_LocalRotation'], (0.0, -dy * 0.9998, 0.0))
    lp['x'] += d[0]; lp['y'] += d[1]; lp['z'] += d[2]
    objs[HOST_T].save_typetree(ht); objs[sl[0]].save_typetree(lt)
    print(f'P5-A2. NewStorm Transform {NEWSTORM_T}: y -332 -> {p["y"]:.2f} (cloud {h0:.0f} -> {STORM_HEIGHT_X * h0:.0f} m above RisingPosition), '
          f'scale x{STORM_SCALE:g}; bolt Startpoint/Host y 273.3 -> {sp["y"]:.2f}; Spot Light (1) kept at its old world position')

# ---- P5-A3: very cloudy sky from the start (rig's global Weather Blend Volume, active from rig activation) ------------------------
# HDRP CloudLayer: coverage = sum(cloudMap.rgba * opacity.rgba / max(sum(opacity), 1)) per layer (BakeCloudTexture.compute
# SampleCloudMap); DefaultCloudMap channel means R 0.16, G 0.40, B 0.07, A 0.70 -> A-weighted layers = overcast.
WEATHER_VOL, WEATHER_CLOUDS = -4487279253404721039, 8404938506515281123
OVERCAST_RGBA = (0.0, 0.3, 0.0, 1.0)     # both layers; was A (1, 0.241, 0.022, 1), B (1, 0.175, 0, 1)
OVERCAST_WEIGHT = 1.0                    # was 0.8
def fix_storm_overcast():
    vo = objs[WEATHER_VOL]; vt = tree(vo)
    assert vt['sharedProfile']['m_PathID'] == -6680596294254428090 and vt['m_IsGlobal'] == 1 and abs(vt['weight'] - 0.8) < 1e-6, vt['weight']
    vt['weight'] = OVERCAST_WEIGHT; vo.save_typetree(vt)
    co = objs[WEATHER_CLOUDS]; assert cls(co) == 'CloudLayer'
    ct = tree(co); assert ct['opacity']['m_Value'] == 1.0 and ct['layers']['m_Value'] == 1      # 1 = CloudMapMode.Double
    old = {'layerA': (1.0, 0.241, 0.022, 1.0), 'layerB': (1.0, 0.175, 0.0, 1.0)}
    for lay, ov in old.items():
        L = ct[lay]
        got = tuple(round(L['opacity' + c]['m_Value'], 3) for c in 'RGBA'); assert got == ov, (lay, got)
        for c, v in zip('RGBA', OVERCAST_RGBA): L['opacity' + c]['m_Value'] = float(v); L['opacity' + c]['m_OverrideState'] = 1
    co.save_typetree(ct)
    print(f'P5-A3. Weather Blend Volume {WEATHER_VOL}: weight 0.8 -> {OVERCAST_WEIGHT:g}; CloudLayer {WEATHER_CLOUDS} opacities RGBA -> {OVERCAST_RGBA} (both layers)')


# ---- P3-S2: storm can become fully opaque (sun disc no longer shows through every cloud pixel) ----------------------------
def fix_storm_opacity():
    o = objs[M_STORM_1]; assert o.type.name == 'Material'
    tt = tree(o); fl = tt['m_SavedProperties']['m_Floats']
    idx = [i for i, (k, v) in enumerate(fl) if k == '_Alpha']
    assert len(idx) == 1 and abs(fl[idx[0]][1] - 0.743) < 1e-3, [fl[i] for i in idx]
    fl[idx[0]] = ('_Alpha', 1.0); o.save_typetree(tt)
    print(f'P3-S2. Material {M_STORM_1} M_Storm_1: _Alpha 0.743 -> 1.0 (max cloud opacity 74% -> 100%)')

# ---- P3-S3 (optional, nice-to-have): lightning burn mark stays from the first strike until just before the rise -------------
# The mark is the 'Decal' particle system inside lightning_bolt sky1 (1); Lightning.StrikeRoutine deactivates that GameObject
# 0.25-1.25 s after every strike, which hides the mark. Move the Decal to the rig root (always active) and time it from the
# rig activation instead: appears with the first strike (T+76.5..80), darkens until T+120, fades out T+170..180 (the strike
# spot is 8 m from RisingPosition, i.e. on the sinkhole, which collapses from T+180).
DECAL_T, DECAL_PS, DECAL_OLD_PARENT_T, RIG_ROOT_T = 3847216336248731213, 6023590739771078878, 8105433209238836311, 8086738136762672994
def fix_strike_burn_mark():
    dt = tree(objs[DECAL_T]); pt = tree(objs[DECAL_OLD_PARENT_T]); rt = tree(objs[RIG_ROOT_T])
    assert objs[DECAL_T].type.name == 'Transform' and dt['m_Father']['m_PathID'] == DECAL_OLD_PARENT_T and rt['m_Father']['m_PathID'] == 0
    lp, lr = dt['m_LocalPosition'], dt['m_LocalRotation']
    assert (round(lp['x'], 3), round(lp['y'], 3), round(lp['z'], 3)) == (0.0, 0.15, 0.0), lp
    assert (round(lr['x'], 3), round(lr['y'], 3), round(lr['z'], 3), round(lr['w'], 3)) == (-0.707, 0.0, 0.0, 0.707), lr
    assert [c['m_PathID'] for c in pt['m_Children']].count(DECAL_T) == 1 and all(c['m_PathID'] != DECAL_T for c in rt['m_Children'])
    dt['m_Father'] = {'m_FileID': 0, 'm_PathID': RIG_ROOT_T}
    dt['m_LocalPosition'] = {'x': 204.38659, 'y': 360.36631, 'z': -406.09089}   # same rig-relative spot (computed through the old chain)
    pt['m_Children'] = [c for c in pt['m_Children'] if c['m_PathID'] != DECAL_T]
    rt['m_Children'] = rt['m_Children'] + [{'m_FileID': 0, 'm_PathID': DECAL_T}]
    for pid in (DECAL_T, DECAL_OLD_PARENT_T, RIG_ROOT_T): objs[pid].save_typetree(tree(objs[pid]))
    o = objs[DECAL_PS]; tt = tree(o); im = tt['InitialModule']; cm = tt['ColorModule']
    assert tt['scalingMode'] == 1 and tt['playOnAwake'] in (1, True) and tt['startDelay']['scalar'] == 0.0 and im['startLifetime']['scalar'] == 10.0
    assert cm['enabled'] and cm['gradient']['minMaxState'] == 1 and cm['gradient']['maxGradient']['m_NumAlphaKeys'] == 4
    tt['startDelay']['scalar'] = 76.0; im['startLifetime']['scalar'] = 104.0; im['startLifetime']['minScalar'] = 104.0   # dies at T+180
    _gradient(cm['gradient']['maxGradient'], [(0.0, 1.0), (1.0, 1.0)], [(0.0, 0.0), (2 / 104, 0.45), (44 / 104, 1.0), (94 / 104, 1.0), (1.0, 0.0)])
    o.save_typetree(tt)
    print(f'P3-S3. strike Decal: re-parented to the rig root (Transform {DECAL_T}), delay 76 s, life 104 s, darkens to T+120, fades T+170..180')

# P3-S4 (user chose option C, 29 Nov): sinkhole top material 'Floor_Grass' (the grass patch over the road before the collapse) -> asphalt-like
FLOOR_GRASS = -2812510402543123210   # Material used only by RisingTripod/.../Sinkhole/Middle/polySurface* (272 renderers)
def fix_sinkhole_top_asphalt():
    o = objs[FLOOR_GRASS]; assert o.type.name == 'Material'
    tt = tree(o); assert tt['m_Name'] == 'Floor_Grass'
    sp = tt['m_SavedProperties']; tex = {k: v for k, v in sp['m_TexEnvs']}
    assert tex['_BaseColorMap']['m_Texture']['m_PathID'] == -4021842753965408791 and tex['_NormalMap']['m_Texture']['m_PathID'] == 143928509353611325
    for k in ('_BaseColorMap', '_MainTex'):
        tex[k]['m_Texture']['m_PathID'] = 5530375433573220368; tex[k]['m_Scale'] = {'x': 2.0, 'y': 2.0}        # Concrete_A_c
    tex['_NormalMap']['m_Texture']['m_PathID'] = -6643972058383830491                                        # Concrete_A_n
    tone = {'r': 0.40, 'g': 0.39, 'b': 0.37, 'a': 1.0}
    sp['m_Colors'] = [(k, dict(tone) if k in ('_BaseColor', '_Color') else v) for k, v in sp['m_Colors']]
    fl = sp['m_Floats']; i = [j for j, (k, v) in enumerate(fl) if k == '_NormalScale']; assert len(i) == 1 and fl[i[0]][1] == 1.0
    fl[i[0]] = ('_NormalScale', 0.5)
    sp['m_TexEnvs'] = [(k, tex[k]) for k, _ in sp['m_TexEnvs']]
    o.save_typetree(tt); print('opt. Floor_Grass -> Concrete_A, tint 0.40, tiling 2, normal 0.5 (asphalt-like sinkhole top)')

# ===== P5-B2 (pass 5 final, 29 Nov 2026): rise hole portal v3 = v2 + time gate + textured top + low smoke ==================
# Paste into tools/build/build_201.py REPLACING the whole P5-B block (fix_rise_hole_portal, fix_rise_hole_nodecals,
# fix_sinkhole_top_ground, fix_rise_smoke and their RH_* constants). Uses env, objs, tree, cls, _OR, _CID, _copy, _hashlib, _TT.
# Main block (in this order, fix_uber_red_optout() earlier):
#     fix_sinkhole_top_asphalt()      # P3-S4 back (textured chunk tops); DELETE the fix_sinkhole_top_ground() call
#     ...
#     fix_rise_hole_portal(); fix_rise_hole_gate(); fix_rise_hole_nodecals(); fix_rise_smoke()
# FALLBACK (portal off = the test-h look): comment out fix_rise_hole_portal(), fix_rise_hole_gate() and fix_rise_hole_nodecals()
# (the chunk/wall drop lives inside fix_rise_hole_portal, so the asphalt top returns to test-h height). fix_rise_smoke() may stay.
# Mechanism (HDRP 6000.6.0f1 package source + bundle data:
#   v1 (P4-L5): 3 DrawRenderers custom passes at AfterOpaqueColor on Sinkhole: mark (Ground_Mask, layer 2, stencil bit 64),
#   deepen (layer 22, ZTest Greater + ZWrite), draw (layer 22, ZTest LessEqual + ZWrite). Confirmed working in test-i.
#   v2 changes:
#   (a) decals: HDRP opaque Forward shading reads the DBuffer by SCREEN position (DecalUtilities.hlsl GetDecalSurfaceData ->
#       GetDecalSurfaceDataFromDBuffer, LitData.hlsl `#if HAVE_DECALS`), and the DBuffer was filled from the road's depth, so the
#       redrawn shaft shows the road's parking lines. HAVE_DECALS is off with the material keyword _DISABLE_DECALS (Material.hlsl).
#       The bundle's own NPC materials use exactly {_DISABLE_DECALS,_DISABLE_SSR_TRANSPARENT,_NORMALMAP,_NORMALMAP_TANGENT_SPACE}
#       (e.g. child01_f, queue 2000, _SupportDecals 0), so that HDRP/Lit variant is compiled. -> Quake_Ground_Sides_mtl.
#   (b) tripod hidden below the surface: the tripod meshes (HeadMesh/BodyMesh/LegsMesh, Shader Graphs/Tripod *) are on layer 21
#       'Tripod'; deepen/draw now also draw layer 21, so the part of the tripod inside the shaft is z-buffered with the shaft.
#       Their Forward pass has compiled programs and their materials already carry _DISABLE_DECALS.
#   (c) chunks and shaft walls are lowered RH_SINK_DROP_M so nothing pokes above flat ground before the opening; the mask sits
#       RH_MASK_LIFT_M above the authored top. (v2's depth-only top was dropped in B2: the tops are textured again, see B2-2.)
#   (d) smoke: the 5 VFX 'smoke' instances' exposed 'spawn rate' 3 -> RH_SMOKE_RATE (asset default 20; system capacity 200,
#       lifetime 20..40 s, so ~6.5/s fills it), plus RH_RIM_SMOKE extra instances of the same VFX around the rim.
RH_SINK_GO = -6765051129927284104      # RisingTripod/.../Sinkhole (1)/Sinkhole (Animation 'Quake', DestroyAfterTime 550 s)
RH_SINK_T = -4928634838486288229       # its Transform
RH_MASK_GO = -2798785773610967068      # .../Sinkhole/Ground_Mask (material Masked_Mask, shader Earthquake/Ground Mask)
RH_MASK_T = -5648752287448648138       # its Transform (local y -0.139; world scale 2.2724 * 8.3213 = 18.909 m per unit)
RH_SIDES_GO = -2682641409080390059     # .../Sinkhole/Sinkhole_Mesh_Sides
RH_SIDES_T = -5338539720444585155      # its Transform (local y -0.13975520)
RH_MIDDLE_T = 849137144785255243       # .../Sinkhole/Middle (parent of the 272 polySurface chunks; local y -0.13975520)
RH_CPV_TEMPLATE = -659887506634899778  # 2005TripodRestored/.../OverlayCamera/EffectsCustomPass (CustomPassVolume, 1 DrawRenderers pass)
RH_ARRIVAL_ROOT = 2848720706597847536  # GameObject RisingTripod (container 'arrival-restored')
RH_UNIT_M = 2.27239990234375 * 8.321292877197266   # metres per Sinkhole-local unit (18.909)
RH_MASK_LIFT_M = 0.05                  # mask above the authored chunk-top plane (P4 used 0.5: the opening's side showed)
RH_SINK_DROP_M = 0.25                  # chunks + shaft walls lowered: flush with the ground (authored top is +0.28 m over RisingPosition); was 0.5 until test-v04
RH_LAYER_SHAFT, RH_LAYER_MASK, RH_LAYER_TRIPOD = 22, 2, 21
RH_DRAW_TRIPOD = True                  # (b) draw layer 21 'Tripod' inside the opening
RH_SIDES_MAT = -706839795053427367     # Quake_Ground_Sides_mtl (272 chunk sides + Sinkhole_Mesh_Sides)
RH_TOP_MAT = -2812510402543123210      # Floor_Grass (only the 272 chunk tops)
RH_MASK_MAT = -7532185562621353889     # Masked_Mask (shader Earthquake/Ground Mask; NOT edited, its shader PPtr is copied)
RH_SMOKE_VFX = [-5669306322392331023, 2695880055315116563, -2548187535248195153, 4427934309644017724, -8011952242386031275]
RH_SMOKE_RATE = 4.5                    # VFX 'spawn rate' per instance (was 3.0 on smoke, 2.0 on smoke (1)-(4)); above ~6.7 the 200-particle capacity is full
RH_RIM_FRAC = 0.85                     # rim emitters on an ellipse at 85% of the opening's half extents

def _rh_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-rise-hole:' + tag).encode()).digest()[:8], 'little', signed=True)

def _rh_preload(new_ids):
    ab = [x for x in env.objects if x.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab); cont = {k: v for k, v in tab['m_Container']}
    ar = cont['arrival-restored']; assert ar['asset']['m_PathID'] == RH_ARRIVAL_ROOT, ar
    end = ar['preloadIndex'] + ar['preloadSize']
    tab['m_PreloadTable'][end:end] = [{'m_FileID': 0, 'm_PathID': p} for p in new_ids]
    for k, v in tab['m_Container']:
        if k == 'arrival-restored': v['preloadSize'] += len(new_ids)
        elif v['preloadIndex'] >= end: v['preloadIndex'] += len(new_ids)
    ab.save_typetree(tab)

def _rh_new(tmpl, pid, data):
    assert pid not in objs, pid
    sf = tmpl.assets_file
    o = _OR(sf, tmpl.reader, pid, tmpl.type_id, tmpl.serialized_type, tmpl.class_id, tmpl.type, 0, 0, None, None)
    o.save_typetree(data); sf.objects[pid] = o; objs[pid] = o; _TT[pid] = data
    return o

def fix_rise_hole_portal():
    sink = objs[RH_SINK_GO]; ts = tree(sink)
    assert ts['m_Name'] == 'Sinkhole' and ts['m_Layer'] == 0 and len(ts['m_Component']) == 3, (ts['m_Name'], len(ts['m_Component']))
    mid = tree(objs[RH_MIDDLE_T])
    chunk_gos = [tree(objs[c['m_PathID']])['m_GameObject']['m_PathID'] for c in mid['m_Children']]
    assert len(chunk_gos) == 272, len(chunk_gos)
    for gid in chunk_gos + [RH_SIDES_GO]:
        g = objs[gid]; tg = tree(g)
        assert tg['m_Layer'] == 0 and (tg['m_Name'].startswith('polySurface') or tg['m_Name'] == 'Sinkhole_Mesh_Sides'), tg['m_Name']
        tg['m_Layer'] = RH_LAYER_SHAFT; g.save_typetree(tg)
    gm = objs[RH_MASK_GO]; tm = tree(gm); assert tm['m_Name'] == 'Ground_Mask' and tm['m_Layer'] == 0
    tm['m_Layer'] = RH_LAYER_MASK; gm.save_typetree(tm)
    mt = objs[RH_MASK_T]; tt = tree(mt); assert abs(tt['m_LocalPosition']['y'] + 0.139) < 1e-6, tt['m_LocalPosition']
    tt['m_LocalPosition']['y'] += RH_MASK_LIFT_M / RH_UNIT_M; mt.save_typetree(tt)
    for tid in (RH_MIDDLE_T, RH_SIDES_T):                       # v2: lower chunks + shaft walls
        o = objs[tid]; t = tree(o); assert abs(t['m_LocalPosition']['y'] + 0.13975520) < 1e-6, (tid, t['m_LocalPosition'])
        assert t['m_Father']['m_PathID'] == RH_SINK_T
        t['m_LocalPosition']['y'] -= RH_SINK_DROP_M / RH_UNIT_M; o.save_typetree(t)
    tmpl = objs[RH_CPV_TEMPLATE]; ct = tmpl.read_typetree()
    assert cls(tmpl) == 'CustomPassVolume' and len(ct['references']['RefIds']) == 1
    p0 = ct['references']['RefIds'][0]; assert p0['type']['class'] == 'DrawRenderersCustomPass', p0['type']
    pid = _rh_pid('volume')
    def mkpass(rid, name, queue, layers, zcmp, zwrite, scmp, swrite, spass):
        p = _copy.deepcopy(p0); p['rid'] = rid; d = p['data']
        d.update(m_Name=name, enabled=1, targetColorBuffer=0, targetDepthBuffer=0, clearFlags=0, renderQueueType=queue,
                 layerMask={'m_Bits': layers}, sortingCriteria=59, overrideMode=0, overrideMaterial={'m_FileID': 0, 'm_PathID': 0},
                 overrideMaterialPassIndex=0, overrideMaterialPassName='', overrideShader={'m_FileID': 0, 'm_PathID': 0},
                 overrideDepthState=1, depthCompareFunction=zcmp, depthWrite=zwrite, overrideStencil=1, stencilReferenceValue=64,
                 stencilWriteMask=swrite, stencilReadMask=64, stencilCompareFunction=scmp, stencilPassOperation=spass,
                 stencilFailOperation=0, stencilDepthFailOperation=0, shaderPass=0)
        return p
    # CompareFunction: Equal 3, LessEqual 4, Greater 5, Always 8; StencilOp: Keep 0, Replace 2; RenderQueueType AllOpaque 2
    # sortingCriteria 59 = CommonOpaque (SortingLayer|RenderQueue|QuantizedFrontToBack|OptimizeStateChanges|CanvasOrder): queue first.
    draw = (1 << RH_LAYER_SHAFT) | ((1 << RH_LAYER_TRIPOD) if RH_DRAW_TRIPOD else 0)
    passes = [mkpass(9101, 'P05 rise hole mark', 2, 1 << RH_LAYER_MASK, 4, 0, 8, 64, 2),
              mkpass(9102, 'P05 rise hole deepen', 2, draw, 5, 1, 3, 0, 0),
              mkpass(9103, 'P05 rise hole draw', 2, draw, 4, 1, 3, 0, 0)]
    data = _copy.deepcopy(ct)
    data.update(m_GameObject={'m_FileID': 0, 'm_PathID': RH_SINK_GO}, m_Enabled=1, m_Name='', m_IsGlobal=1, fadeRadius=0.0, priority=0.0,
                injectionPoint=7, m_TargetCamera={'m_FileID': 0, 'm_PathID': 0}, useTargetCamera=0,
                customPasses=[{'rid': p['rid']} for p in passes])
    data['references']['RefIds'] = passes
    _rh_new(tmpl, pid, data)
    ts['m_Component'].append({'component': {'m_FileID': 0, 'm_PathID': pid}}); sink.save_typetree(ts)
    _rh_preload([pid])
    print(f'P4-L5/P5-B. rise hole portal v2: CustomPassVolume {pid} on Sinkhole (mark/deepen/draw, draw layers {draw:#x}), 273 GOs -> layer 22, '
          f'Ground_Mask -> layer 2 and +{RH_MASK_LIFT_M} m, chunks + walls -{RH_SINK_DROP_M} m')


# ---- P5-B2 (final pass, after the user's test-j) -------------------------------------------------------------------------
# B2-1 see-through only once the floor falls: the CustomPassVolume's m_Enabled is driven by a stepped float curve added to the
#      Sinkhole's legacy 'Quake' clip (Animation on the Sinkhole GO; Sinkhole.<startSinkhole> plays it at speed 0.1; late joiners:
#      RisingSequenceSync sets AnimationState.time). Same binding kind as the bundle's own legacy clips (HideTextDistance etc.:
#      path '', classID 114 MonoBehaviour, attribute m_Enabled, keys with infinite slopes). OnDisable/OnEnable of a CustomPassVolume
#      unregisters/registers its passes. Data value stays m_Enabled 1, so if the curve were ignored the portal is simply always on
#      (the test-i behaviour with the asphalt top).
# B2-2 tops are textured again (fix_sinkhole_top_asphalt, the user's P3-S4 choice) and get _DISABLE_DECALS (same compiled
#      variant as the shaft); chunks stay lowered RH_SINK_DROP_M so before the opening the real ground shows.
# B2-3 smoke: the VFX 'Smoke' system spawns in a box = TransformMatrix(LocalToWorld, 20-unit box) (expression ops 77/56) with
#      near-zero velocity (TransformVec of the wind values), so the cloud is a static volume around each emitter whose size
#      follows the emitter Transform. Emitters are moved to RH_SMOKE_Y and squashed in Y to RH_SMOKE_H metres; fewer rim emitters.
#      Lag: the two looping legacy Sinkhole_FX systems with the largest fill (Dust Smoke (1) loop: 100-200 m billboards, ~315
#      alive; Sandstorm_Particles: ~3400 alive, 4-25 m) are cut.
RH_OPEN_CLIP_T = 0.45                  # Quake clip time (x10 = seconds after the sinkhole starts) when the opening turns on
                                       # (chunk drop >1 m: p25 0.365, median 0.50; >3 m: median 0.573; clip ends 3.79)
RH_SMOKE_Y = -0.27                     # emitter centre, Sinkhole-local (authored top is +0.15): -0.27 = 8 m below the top
RH_SMOKE_H = 20.0                      # height (m) of each emitter's spawn box (was 75.6 m = 20 units x 3.78 m world scale)
RH_RIM_SMOKE = 3                       # extra emitters inside the rim (test-j: 6)
RH_DUST_LOOP_RATE, RH_DUST_LOOP_MAX = 20.0, 100        # Sinkhole_FX 'Dust Smoke (1)' (looping): was 90/s, 1000
RH_SAND_RATE, RH_SAND_MAX = 150.0, 2000                # Sinkhole_FX 'Sandstorm_Particles': was 400/s, 20000
RH_QUAKE_CLIP = -3130467568247269541
RH_DUST_LOOP_PS = 1924146781811162486; RH_SAND_PS = 8264692304315705706

def fix_rise_hole_gate():
    pid = _rh_pid('volume'); vol = objs[pid]; vt = tree(vol); assert vt['injectionPoint'] == 7 and vt['m_Enabled'] == 1
    script = dict(vt['m_Script'])
    tc = None                                   # template: a MonoBehaviour m_Enabled curve from a legacy clip of the bundle
    for o in env.objects:
        if o.type.name != 'AnimationClip': continue
        x = o.read_typetree()
        if not x['m_Legacy']: continue
        tc = next((c for c in x['m_FloatCurves'] if c['attribute'] == 'm_Enabled' and c['classID'] == 114), None)
        if tc is not None: break
    assert tc is not None
    c = _copy.deepcopy(tc); k0 = c['curve']['m_Curve'][0]
    def key(t, v):
        k = _copy.deepcopy(k0); k.update(time=t, value=v, inSlope=float('inf'), outSlope=float('inf')); return k
    c.update(path='', classID=114, attribute='m_Enabled', script=script)
    c['curve']['m_Curve'] = [key(0.0, 0.0), key(RH_OPEN_CLIP_T, 1.0)]
    o = objs[RH_QUAKE_CLIP]; t = tree(o)
    assert t['m_Name'] == 'Quake' and t['m_Legacy'] and t['m_FloatCurves'] == [] and len(t['m_PositionCurves']) == 274
    t['m_FloatCurves'] = [c]; o.save_typetree(t)
    print(f'P5-B2(1). Quake clip: + m_Enabled curve on the hole volume (off until clip t {RH_OPEN_CLIP_T} = {RH_OPEN_CLIP_T * 10:g} s)')

def fix_rise_hole_nodecals():
    for mid, name in ((RH_SIDES_MAT, 'Quake_Ground_Sides_mtl'), (RH_TOP_MAT, 'Floor_Grass')):
        o = objs[mid]; t = tree(o)
        assert t['m_Name'] == name and t['m_CustomRenderQueue'] == 2225 and t['m_Shader']['m_PathID'] == -9131526356163373820, (name, t['m_CustomRenderQueue'])
        assert sorted(t['m_ValidKeywords']) == ['_DISABLE_SSR_TRANSPARENT', '_NORMALMAP', '_NORMALMAP_TANGENT_SPACE'], t['m_ValidKeywords']
        fl = t['m_SavedProperties']['m_Floats']; i = [j for j, (k, v) in enumerate(fl) if k == '_SupportDecals']
        assert len(i) == 1 and fl[i[0]][1] == 1.0, [fl[j] for j in i]
        fl[i[0]] = ('_SupportDecals', 0.0)
        t['m_ValidKeywords'] = sorted(t['m_ValidKeywords'] + ['_DISABLE_DECALS'])   # = child01_f's set (48 compiled Forward variants)
        t['m_CustomRenderQueue'] = 2000
        o.save_typetree(t)
    print('P5-B(a). Quake_Ground_Sides_mtl + Floor_Grass: _DISABLE_DECALS, _SupportDecals 0, queue 2000 (no road decals inside the opening)')

def _rh_smoke_transform(tid):
    o = objs[tid]; t = tree(o)
    assert t['m_Father']['m_PathID'] == RH_SINK_T and all(abs(t['m_LocalScale'][a] - 0.2) < 1e-6 for a in 'xyz'), t['m_LocalScale']
    t['m_LocalPosition']['y'] = RH_SMOKE_Y
    t['m_LocalScale']['y'] = 0.2 * RH_SMOKE_H / (20.0 * 0.2 * RH_UNIT_M)
    o.save_typetree(t)

def fix_rise_smoke():
    for vid in RH_SMOKE_VFX:
        o = objs[vid]; assert o.type.name == 'VisualEffect', o.type.name
        t = tree(o); a = t['m_PropertySheet']['m_Float']['m_Array']
        i = [j for j, x in enumerate(a) if x['m_Name'] == 'spawn rate']
        assert len(i) == 1 and a[i[0]]['m_Value'] == (3.0 if vid == RH_SMOKE_VFX[0] else 2.0) and a[i[0]]['m_Overridden'], a
        a[i[0]]['m_Value'] = RH_SMOKE_RATE; o.save_typetree(t)
        g = tree(objs[t['m_GameObject']['m_PathID']])
        _rh_smoke_transform([c['component']['m_PathID'] for c in g['m_Component'] if objs[c['component']['m_PathID']].type.name == 'Transform'][0])
    for pid, rate0, max0, rate, mx in ((RH_DUST_LOOP_PS, 90.0, 1000, RH_DUST_LOOP_RATE, RH_DUST_LOOP_MAX), (RH_SAND_PS, 400.0, 20000, RH_SAND_RATE, RH_SAND_MAX)):
        o = objs[pid]; t = tree(o); em = t['EmissionModule']; im = t['InitialModule']
        assert o.type.name == 'ParticleSystem' and t['looping'] and em['rateOverTime']['scalar'] == rate0 and im['maxNumParticles'] == max0, (pid, em['rateOverTime']['scalar'], im['maxNumParticles'])
        em['rateOverTime']['scalar'] = rate; im['maxNumParticles'] = mx; o.save_typetree(t)
    if RH_RIM_SMOKE:
        v0 = objs[RH_SMOKE_VFX[1]]; g0id = tree(v0)['m_GameObject']['m_PathID']; g0 = objs[g0id]; tg0 = tree(g0)
        comps = {objs[c['component']['m_PathID']].type.name: objs[c['component']['m_PathID']] for c in tg0['m_Component']}
        assert set(comps) == {'Transform', 'VisualEffect', 'VFXRenderer'}, set(comps)
        st = objs[RH_SINK_T]; tst = tree(st)
        gmask = tree(objs[RH_MASK_GO]); mf = [objs[c['component']['m_PathID']] for c in gmask['m_Component'] if objs[c['component']['m_PathID']].type.name == 'MeshFilter'][0]
        aabb = objs[tree(mf)['m_Mesh']['m_PathID']].read_typetree()['m_LocalAABB']
        cx, cz, ex, ez = aabb['m_Center']['x'], aabb['m_Center']['z'], aabb['m_Extent']['x'], aabb['m_Extent']['z']
        new_ids = []
        import math
        for n in range(RH_RIM_SMOKE):
            a = 2 * math.pi * (n + 0.5) / RH_RIM_SMOKE
            ids = {k: _rh_pid(f'rim-smoke-{n}-{k}') for k in ('go', 'Transform', 'VisualEffect', 'VFXRenderer')}
            gd = _copy.deepcopy(tg0); gd['m_Name'] = f'smoke rim {n}'
            gd['m_Component'] = [{'component': {'m_FileID': 0, 'm_PathID': ids[objs[c['component']['m_PathID']].type.name]}} for c in tg0['m_Component']]
            _rh_new(g0, ids['go'], gd)
            for k, co in comps.items():
                d = _copy.deepcopy(tree(co)); d['m_GameObject'] = {'m_FileID': 0, 'm_PathID': ids['go']}
                if k == 'Transform':
                    assert d['m_Children'] == []
                    d['m_LocalPosition'] = {'x': cx + RH_RIM_FRAC * ex * math.cos(a), 'y': RH_SMOKE_Y, 'z': cz + RH_RIM_FRAC * ez * math.sin(a)}
                _rh_new(co, ids[k], d)
            tst['m_Children'].append({'m_FileID': 0, 'm_PathID': ids['Transform']})
            new_ids += [ids['go'], ids['Transform'], ids['VisualEffect'], ids['VFXRenderer']]
        st.save_typetree(tst)
        _rh_preload(new_ids)
    print(f'P5-B2(2). smoke: {5 + RH_RIM_SMOKE} VFX emitters (rate {RH_SMOKE_RATE}) centred at y {RH_SMOKE_Y}, spawn box {RH_SMOKE_H:g} m tall; '
          f'Dust Smoke (1) loop {RH_DUST_LOOP_RATE:g}/s max {RH_DUST_LOOP_MAX}, Sandstorm {RH_SAND_RATE:g}/s max {RH_SAND_MAX}')
# ---- P11 (5 Dec 2026, test-n batch): the hole closes and its smoke clears a few minutes after the rise (user, 5 Dec) ----------
# The terrain is never removed (the see-through is our CustomPassVolume), so "closed" = the volume off / the rig gone. The
# Sinkhole GO (chunks, shaft, colliders, our volume) and Sinkhole_FX (legacy dust, sandstorm, fog meshes) each carry
# DestroyAfterTime 550 s: until test-m the hole and its smoke stayed about 9 minutes after the sinkhole starts (the base
# game's own 'RisingTripod' rig data is the same). The game only ever PLAYS the 'Quake' clip (Sinkhole.<startSinkhole> and the
# late-join settle in RisingSequenceSync: speed 0.1, time = min(elapsed x 0.1, length)) and never stops it, and a legacy clip's
# length is its last key time, so the same clip can carry the close:
#   RH_SMOKE_STOP_S  the VFX smoke emitters drop RH_SMOKE_DROP_M underground (position curves): spawning continues unseen,
#                     alive puffs (20-40 s) die out
#   RH_CLOSE_S       see-through off (volume m_Enabled 0); Sinkhole_FX destroyed (legacy dust, sandstorm, fog meshes)
#   RH_DESTROY_S     Sinkhole GO destroyed (chunks, shaft, colliders); was 550 s
# Rise timing for reference: quake about 52 s, the tripod is up about 60-80 s after the sinkhole starts.
# 6 Dec (user): the smoke must stay on until the hole is patched and only then fade out (no early thinning / flicker at 110 s):
# emission stops WHEN the hole closes; the alive puffs (20-40 s lifetime) then fade out by themselves after it.
# 25 Dec: the game's real hole closes when the Sinkhole object goes (200 s), so the smoke now runs until 175 s and is thinning out as the ground returns.
RH_SMOKE_STOP_S, RH_CLOSE_S, RH_DESTROY_S, RH_SMOKE_DROP_M = 175.0, 150.0, 200.0, 3000.0
RH_DAT_SINK, RH_DAT_FX = 4147863179953254414, -6540112717637794299      # DestroyAfterTime on Sinkhole / Sinkhole_FX

# 6 Dec (user): the whole rise hole 20% smaller in radius. The Sinkhole root has no Quake curves (the clip keys only the 'Middle/polySurface...' chunks),
# so scaling its x/z shrinks the chunk ring, shaft, mask, VFX smoke boxes and rim emitters together; y stays (all the plane heights above are exact).
# The opening's centre (mask AABB centre, Sinkhole-local) stays where it is, so the hole shrinks around its own middle.
RH_RADIUS_F = 0.68   # 25 Dec (test-v06): between the 0.85 of 2.2.1 and the 0.50 of test-u/v (about 56 x 67 m), the user's choice. Was: RH_RADIUS_F = 0.50   # CR1 (23 Dec, Phase 4): 50% crater size (~41.3 x 49.6 m, comfortably wider than ~24 m tripod footprint) while
                     # keeping the original cracked outline (NOT an oval) by scaling Ground_Mask, Middle (272 cracked chunks), and
                     # Sinkhole_Mesh_Sides TOGETHER in X/Z around the opening's centre, plus pulling the 8 smoke emitters inward.
RH_CRACK_START_DROP_M = 0.90   # CR2 (23 Dec, Phase 4): Middle starts 0.90 m lower (-1.4 m) at t=0 and rises smoothly to +0.15 m over 4.5 s
RH_CRACK_PEAK_LIFT_M = 0.15
def fix_rise_hole_radius():
    gm = tree(objs[RH_MASK_GO]); mf = [objs[c['component']['m_PathID']] for c in gm['m_Component'] if objs[c['component']['m_PathID']].type.name == 'MeshFilter'][0]
    ab = objs[tree(mf)['m_Mesh']['m_PathID']].read_typetree()['m_LocalAABB']; cx, cz = ab['m_Center']['x'], ab['m_Center']['z']
    assert ab['m_Extent']['y'] == 0.0, ab['m_Extent']                     # flat mask, identity rotation: local x/z is the opening's plane
    for tid in (RH_MASK_T, RH_MIDDLE_T, RH_SIDES_T):
        o = objs[tid]; t = tree(o)
        assert t['m_Father']['m_PathID'] == RH_SINK_T and t['m_LocalScale'] == {'x': 1.0, 'y': 1.0, 'z': 1.0} and t['m_LocalRotation']['w'] == 1.0, (tid, t['m_LocalScale'], t['m_LocalRotation'])
        t['m_LocalPosition']['x'] += (1.0 - RH_RADIUS_F) * cx             # keep the opening centred where it was
        t['m_LocalPosition']['z'] += (1.0 - RH_RADIUS_F) * cz
        t['m_LocalScale']['x'] = RH_RADIUS_F; t['m_LocalScale']['z'] = RH_RADIUS_F
        o.save_typetree(t)
    emitters = RH_SMOKE_VFX + [_rh_pid(f'rim-smoke-{n}-VisualEffect') for n in range(RH_RIM_SMOKE)]
    for vid in emitters:
        g = tree(objs[tree(objs[vid])['m_GameObject']['m_PathID']])
        tr = [c['component']['m_PathID'] for c in g['m_Component'] if objs[c['component']['m_PathID']].type.name == 'Transform'][0]
        tt = tree(objs[tr])
        tt['m_LocalPosition']['x'] = cx + (tt['m_LocalPosition']['x'] - cx) * RH_RADIUS_F
        tt['m_LocalPosition']['z'] = cz + (tt['m_LocalPosition']['z'] - cz) * RH_RADIUS_F
        tt['m_LocalScale']['x'] *= RH_RADIUS_F; tt['m_LocalScale']['z'] *= RH_RADIUS_F
        objs[tr].save_typetree(tt)
    print(f'CR1. rise hole x{RH_RADIUS_F}: Ground_Mask + Middle (272 chunks) + Sinkhole_Mesh_Sides + 8 smoke emitters scaled x/z -> {RH_RADIUS_F} (y 1), original crack outline preserved')

def fix_rise_cracks_fade_in():
    o = objs[RH_QUAKE_CLIP]; t = tree(o)
    pc = t['m_PositionCurves'][0]; assert 'path' in pc and 'curve' in pc and pc['path'].startswith('Middle/'), tuple(pc)
    ck = pc['curve']['m_Curve'] if isinstance(pc['curve'], dict) else pc['curve']
    k0 = ck[0]
    p0 = dict(tree(objs[RH_MIDDLE_T])['m_LocalPosition'])
    def pkey(t_, dy_m):
        k = _copy.deepcopy(k0)
        p = {'x': p0['x'], 'y': p0['y'] + dy_m / RH_UNIT_M, 'z': p0['z']}
        for a in 'xyz':
            k['value'][a] = p[a]
            for s in ('inSlope', 'outSlope'):
                if isinstance(k[s], dict): k[s][a] = 0.0
        k['time'] = t_; return k
    c = _copy.deepcopy(pc); c['path'] = 'Middle'
    keys = [pkey(0.0, -RH_CRACK_START_DROP_M), pkey(RH_OPEN_CLIP_T, RH_CRACK_PEAK_LIFT_M), pkey(RH_OPEN_CLIP_T + 0.10, 0.0), pkey(3.79, 0.0)]
    if isinstance(c['curve'], dict): c['curve']['m_Curve'] = keys
    else: c['curve'] = keys
    t['m_PositionCurves'].append(c); o.save_typetree(t)
    print(f'CR2. Quake clip: + Middle position curve (rises -{RH_CRACK_START_DROP_M} m -> +{RH_CRACK_PEAK_LIFT_M} m over 0..{RH_OPEN_CLIP_T * 10:g} s, settles to 0 at {(RH_OPEN_CLIP_T + 0.10) * 10:g} s)')

def _rh_step_key(k0, t, v):
    k = _copy.deepcopy(k0); k.update(time=t, value=v, inSlope=float('inf'), outSlope=float('inf')); return k

def fix_rise_hole_close():
    assert RH_OPEN_CLIP_T * 10 < RH_CLOSE_S <= RH_SMOKE_STOP_S < RH_DESTROY_S - 20
    o = objs[RH_QUAKE_CLIP]; t = tree(o)
    gate = [c for c in t['m_FloatCurves'] if c['path'] == '' and c['attribute'] == 'm_Enabled']
    assert len(gate) == 1 and [(k['time'], k['value']) for k in gate[0]['curve']['m_Curve']] == [(0.0, 0.0), (RH_OPEN_CLIP_T, 1.0)], gate
    gate[0]['curve']['m_Curve'].append(_rh_step_key(gate[0]['curve']['m_Curve'][0], RH_CLOSE_S / 10.0, 0.0))
    emitters = RH_SMOKE_VFX + [_rh_pid(f'rim-smoke-{n}-VisualEffect') for n in range(RH_RIM_SMOKE)]
    # The emitters are VisualEffect components (engine-module script: no MonoScript reference in this bundle, so an m_Enabled curve
    # cannot bind to them). Their spawn volume follows their Transform (P5-B2-3), so a position curve drops each one 3 km
    # underground at the stop time: spawning continues where nothing is visible and the alive puffs die out within 20-40 s.
    pc = t['m_PositionCurves'][0]; assert 'path' in pc and 'curve' in pc and pc['path'].startswith('Middle/'), tuple(pc)
    ck = pc['curve']['m_Curve'] if isinstance(pc['curve'], dict) else pc['curve']      # player data: the keyframe list itself
    k0 = ck[0]; assert isinstance(k0['value'], dict) and set(k0['value']) == {'x', 'y', 'z'}, k0
    down = _rh_local_down(RH_SINK_T, RH_SMOKE_DROP_M); tc = RH_SMOKE_STOP_S / 10.0
    def pkey(t_, p):
        k = _copy.deepcopy(k0)
        for a in 'xyz':
            k['value'][a] = p[a]
            for s in ('inSlope', 'outSlope'):
                if isinstance(k[s], dict): k[s][a] = 0.0
        k['time'] = t_; return k
    for vid in emitters:
        v = objs[vid]; assert v.type.name == 'VisualEffect', (vid, v.type.name)
        g = tree(objs[tree(v)['m_GameObject']['m_PathID']])
        tr = [c['component']['m_PathID'] for c in g['m_Component'] if objs[c['component']['m_PathID']].type.name == 'Transform'][0]
        tt = tree(objs[tr]); assert tt['m_Father']['m_PathID'] == RH_SINK_T and g['m_Name'].startswith('smoke'), g['m_Name']
        p0 = tt['m_LocalPosition']; p1 = {a: p0[a] + down[a] for a in 'xyz'}
        c = _copy.deepcopy(pc); c['path'] = g['m_Name']; keys = [pkey(0.0, p0), pkey(tc - 0.001, p0), pkey(tc, p1)]
        if isinstance(c['curve'], dict): c['curve']['m_Curve'] = keys
        else: c['curve'] = keys
        t['m_PositionCurves'].append(c)
    o.save_typetree(t)
    for pid, old, new in ((RH_DAT_SINK, 550.0, RH_DESTROY_S), (RH_DAT_FX, 550.0, RH_CLOSE_S)):
        d = objs[pid]; dt = tree(d); assert cls(d) == 'DestroyAfterTime' and dt['time'] == old, (pid, dt['time']); dt['time'] = new; d.save_typetree(dt)
    print(f'P11. Rise hole closes: the Quake clip (now {RH_CLOSE_S / 10:g} clip-time = {RH_CLOSE_S:g} s) drops the {len(emitters)} smoke emitters '
          f'{RH_SMOKE_DROP_M:g} m underground at {RH_SMOKE_STOP_S:g} s and switches the see-through off at {RH_CLOSE_S:g} s; '
          f'DestroyAfterTime Sinkhole 550 -> {RH_DESTROY_S:g} s, Sinkhole_FX 550 -> {RH_CLOSE_S:g} s')

def _qrot(q, v):
    """Rotate v by quaternion q {x,y,z,w}."""
    x, y, z, w = q['x'], q['y'], q['z'], q['w']
    tx, ty, tz = 2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])
    return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)]

def _rh_local_down(tid, metres):
    """World 'down' times `metres`, expressed in the local space of transform `tid` (walks the parents; rotation then scale)."""
    v = [0.0, -float(metres), 0.0]; chain = []
    while tid:
        tt = tree(objs[tid]); chain.append(tt); tid = tt['m_Father']['m_PathID']
    for tt in reversed(chain):                                   # parent first: v_child = S^-1 * R^-1 * v_parent
        q = tt['m_LocalRotation']; v = _qrot({'x': -q['x'], 'y': -q['y'], 'z': -q['z'], 'w': q['w']}, v)
        s = tt['m_LocalScale']; v = [v[i] / s[a] for i, a in enumerate('xyz')]
    return {a: v[i] for i, a in enumerate('xyz')}

# ===== end P5-B2 ==========================================================================================================

# ===== P4-lights (pass 4, 29 Nov 2026): paste into tools/build/build_201.py after tree()/cls() ==========================
# Needs the build's globals objs, tree, cls. Call both in the main block (any order, after fix_cage_figure/fix_freelook_key,
# which also edit TripodPlayerController -2084668369288665548; tree() keeps their edits):
#     fix_uber_beam_split()
#     fix_lamp_night_parity()
#
# P4-L1  Uberpod third-person cones far too bright.
#   TripodPlayerController.Update (every frame, piloted, lamps on, third person) sets each Uberpod beam's
#   VLB intensityMultiplier = UberBeamIntensityMul(i, 1e-6) = 1e-6/6 = 1.667e-7 because the mod's TripodAIController.EldePod = 0
#   (the game's EldePod gets authoredMul 5e-9 x 0.5 x (tan 9 / tan 12.5)^2 = 1.276e-9). VLB then sets
#   beam.intensity = Light.intensity x multiplier (AssignPropertiesFromAttachedSpotLight, SpotLightHelper.GetIntensity =
#   Light.get_intensity). So the mod's cone is 130.6x the game's. HDRP lights the world with Light.intensity x lightDimmer, the
#   cone uses Light.intensity only. Fix: Light.intensity and VolumetricLerp.baseIntensity / K, HD lightDimmer x K (K = 130.6):
#   cones = the game's own piloted Uberpod cone, world lighting unchanged (plus the P4-N1 parity step, see UBER_DIMMER_BASE).
UBER_BEAM_K = 130.6                     # (1e-6/6) / (5e-9 * 0.5 * (tan 9deg / tan 12.5deg)^2) = 130.615
UBER_DIMMER_BASE = 0.025                # game's EldePod lamp dimmer (P4-N1 parity, +25% light). 0.02 = beam fix only, light unchanged
UBER_LAMPS = [  # (Light, VolumetricLerp, HDAdditionalLightData) on the same 'Spot Light*' GameObject; all in UberLights/uberspotlights
    (7815622613621859278, 8534810819182842105, 6791648643601924141),       # Head_Spotlight.L (1)/AnimLightProps (1)/Spot Light
    (-9026529424399761848, -3386041108330933819, 5169925621574588565),     # Head_Spotlight.R (1)/AnimLightProps (3)/Spot Light (1)
    (4084725603133423549, 2289543280056306335, -1567414056922839998),      # Head_Spotlight.L (2)/AnimLightProps (1)/Spot Light
    (-8735209058695867225, 6033101797241317980, 7501772747951412645),      # Head_Spotlight.R (2)/AnimLightProps (3)/Spot Light (1)
    (2008527662173610607, -9088755674495672948, 3555624500610737366),      # AnimLightProps (3)/Spot Light (2)  (warm 5756 K centre)
]
def fix_uber_beam_split():
    for lid, vid, hid in UBER_LAMPS:
        lo, vo, ho = objs[lid], objs[vid], objs[hid]
        assert lo.type.name == 'Light' and cls(vo) == 'VolumetricLerp' and cls(ho) == 'HDAdditionalLightData', (lid, vid, hid)
        lt, vt, ht = tree(lo), tree(vo), tree(ho)
        go = lt['m_GameObject']['m_PathID']
        assert vt['m_GameObject']['m_PathID'] == go == ht['m_GameObject']['m_PathID'] and vt['light']['m_PathID'] == lid
        assert lt['m_Intensity'] == 225000000.0 and lt['m_Type'] == 0, (lid, lt['m_Intensity'], lt['m_Type'])
        assert vt['baseIntensity'] == 60000000.0 and vt['linkIntensityToExposure'] == 1, (vid, vt['baseIntensity'])
        assert (vt['bottomExposureMultiplier'], vt['topExposureMultiplier']) == (1.0, 50.0), vid
        assert abs(ht['m_LightDimmer'] - 0.02) < 1e-6, (hid, ht['m_LightDimmer'])
        lt['m_Intensity'] = 225000000.0 / UBER_BEAM_K; lo.save_typetree(lt)
        vt['baseIntensity'] = 60000000.0 / UBER_BEAM_K; vo.save_typetree(vt)
        ht['m_LightDimmer'] = UBER_DIMMER_BASE * UBER_BEAM_K; ho.save_typetree(ht)
    print(f'P4-L1. 5 Uberpod lamps: Light 225e6 -> {225e6/UBER_BEAM_K:.0f}, VolumetricLerp.baseIntensity 6e7 -> {6e7/UBER_BEAM_K:.0f}, '
          f'lightDimmer 0.02 -> {UBER_DIMMER_BASE*UBER_BEAM_K:.4f} (cone = game piloted Uberpod; world light x{UBER_DIMMER_BASE/0.02:g})')

# P4-N1/N2  Night visibility (community: lamps not bright enough at night in first person).
#   N1 parity: the game's own EldePod/Uberpod searchlights have HD lightDimmer 0.025, the mod's 0.02 (same Light.intensity path),
#      so the mod lights the world at 80% of the game. Regular tripod's 3 lamps 0.02 -> 0.025 (Uberpod lamps: in fix_uber_beam_split).
#   N2 pilot-only extra +20% (judgement, beyond the game's 1.0/2.0): TripodPilotSpotlightLighting.Apply sets the piloted lamp
#      dimmer = min(16, gain x dimmer); gains are TripodPlayerController.pilotSpotlightDirectGain29 / pilotUberSpotlightDirectGain29.
#   Neither touches Light.intensity, so the VLB cones (third person) do not change.
REG_LAMP_HD = [-7701516425423023808,   # Head_Spotlight.L/AnimLightProps (1)/Spot Light
               -6580456342852483037,   # AnimLightProps (2)/Spot Light (2)  (warm centre)
               -6425873405772852231]   # Head_Spotlight.R/AnimLightProps (3)/Spot Light (1)
TPC_ID = -2084668369288665548
PILOT_GAIN_X = 1.04                     # N2: total piloted ground light = N1 1.25 x 1.04 = x1.30 (user 29 Nov: +50% was too much; 1.0 = game gains = x1.25)
def fix_lamp_night_parity():
    tpc_spots = [r['m_PathID'] for r in tree(objs[TPC_ID])['spotlights']]
    for hid in REG_LAMP_HD:
        ho = objs[hid]; assert cls(ho) == 'HDAdditionalLightData' and hid in tpc_spots, hid
        ht = tree(ho); assert abs(ht['m_LightDimmer'] - 0.02) < 1e-6, (hid, ht['m_LightDimmer'])
        ht['m_LightDimmer'] = 0.025; ho.save_typetree(ht)
    to = objs[TPC_ID]; assert cls(to) == 'TripodPlayerController'
    tt = tree(to)
    assert (tt['pilotSpotlightDirectGain29'], tt['pilotUberSpotlightDirectGain29']) == (1.0, 2.0), (tt['pilotSpotlightDirectGain29'], tt['pilotUberSpotlightDirectGain29'])
    tt['pilotSpotlightDirectGain29'] = 1.0 * PILOT_GAIN_X; tt['pilotUberSpotlightDirectGain29'] = 2.0 * PILOT_GAIN_X; to.save_typetree(tt)
    print(f'P4-N1/N2. regular lamps lightDimmer 0.02 -> 0.025 (game value); pilot gains 1.0/2.0 -> {1.0*PILOT_GAIN_X:g}/{2.0*PILOT_GAIN_X:g}')
# ===== end P4-lights =====================================================================================================

# ===== Game update 27459165 (Unity 6000.7.0f1, 17 Dec 2026) ===========================================================
# The game's loader rejects VFX Graph assets older than its runtime version: Player.log "The VisualEffectAsset (smoke) was compiled with an
# outdated version of the Visual Effect Graph. It needs to be rebuilt." Every VisualEffectAsset in the bundle carries m_Infos.m_RuntimeVersion 41,
# the game's own assets (resources.assets, same names) carry 43. Diffing mod vs game copies of smoke, Dust, BloodSpray, OrangeFluid, DustBlow,
# Butterfly_Flock and Leaves_Falling showed the compiled data identical apart from the version number and the shader PPtrs, so the stamp is enough
# (user confirmed 17 Dec: smoke and the other effects are back). Rebuilding in the editor is the proper route and needs the new Mod SDK.
VFX_RUNTIME_VERSION_FROM, VFX_RUNTIME_VERSION_TO = 41, 43
def fix_vfx_runtime_version():
    n = 0
    for o in env.objects:
        if o.class_id != 2058629509: continue   # VisualEffectAsset
        tt = tree(o); inf = tt['m_Infos']
        assert inf['m_RuntimeVersion'] == VFX_RUNTIME_VERSION_FROM, (tt['m_Name'], inf['m_RuntimeVersion'])
        inf['m_RuntimeVersion'] = VFX_RUNTIME_VERSION_TO; o.save_typetree(tt); n += 1
    assert n == 10, n
    print(f'U7. {n} VisualEffectAssets m_RuntimeVersion {VFX_RUNTIME_VERSION_FROM} -> {VFX_RUNTIME_VERSION_TO}')
# The storm looked very low resolution on the new game build. Its big textures have mipmap streaming on (the 4096x4096 10x10 flipbook
# T_Storm_1_Render All_10x10_Edit, 13 mips); a streamed texture can sit at a low mip. Streaming off loads every mip (a few MB). HYPOTHESIS until tested.
STORM_STREAM_OFF = {-8916687446854641730: 'T_Storm_1_Render All_10x10_Edit', -8671402995783633000: 'T_Storm_1_Motion Vector_10x10',
                    -7710729333132861649: 'WispySmoke03b_8x8', -868931341642249983: 'cloud3', 2504696263614817220: 'T_SmokePortal'}
def fix_storm_texture_streaming():
    for pid, name in STORM_STREAM_OFF.items():
        o = objs[pid]; assert o.type.name == 'Texture2D' and o.peek_name() == name, (pid, name)
        tt = tree(o); assert tt['m_StreamingMipmaps'] is True or tt['m_StreamingMipmaps'] == 1, (name, tt['m_StreamingMipmaps'])
        tt['m_StreamingMipmaps'] = False; o.save_typetree(tt)
    print(f'U7. mipmap streaming off on {len(STORM_STREAM_OFF)} storm and cloud textures')
# Game build 27615308 (23 Dec 2026) added TripodModRegistry.BundleUnityVersion1222, which reads the first 96 bytes of
# the .bundle file (UnityFS container header: signature\0, uint32 format, version_player\0, version_engine\0) and throws
# InvalidDataException in ResolveEntry if version_engine != Application.unityVersion (6000.7.0f1). SerializedFile.unity_version
# inside the bundle stays at 6000.6.0f1 so Unity's native deserializer uses the true 6000.6.0f1 binary layout.
BUNDLE_UNITY_VERSION_FROM = '6000.6.0f1'
BUNDLE_UNITY_VERSION_TO   = '6000.7.0f1'
def fix_bundle_unity_version():
    assert env.file.version_engine == BUNDLE_UNITY_VERSION_FROM, env.file.version_engine
    env.file.version_engine = BUNDLE_UNITY_VERSION_TO
    print(f'U8. BundleFile version_engine {BUNDLE_UNITY_VERSION_FROM} -> {BUNDLE_UNITY_VERSION_TO}')
# ===== end game update 27459165 / 27615308 ===============================================================================

# ---- PR5 (22 Dec 2026): probe vanishes when camera gets close ------------------------------------------------------------
# The game turns off SkinnedMeshRenderer.updateWhenOffscreen when the anchor is >~14 m from the camera, so Unity falls back
# to the saved local bounds (m_AABB). On the 9 probe skinned meshes under 2005-Probe-Visual, those saved bounds are a thin
# straight stick (~0.0065-0.012 wide); when the tube bends out of the stick and the stick leaves the frustum, the whole tube
# is culled. Fix: enlarge saved bounds to Center (0,0,0) and uniform X/Y/Z Extent covering the full length (+10% margin),
# keeping m_UpdateWhenOffscreen = True.
PROBE_BOUNDS = {
    -7737457825553594360: ('Body', 1.049),
    -3941841055235269290: ('Body.003', 1.023),
    -8225606094165843898: ('Body.003', 1.023),
    2048793418778143299:  ('Body.003 Extension 1', 1.023),
    2399098081781199606:  ('Body.003 Extension 2', 1.023),
    8513227247240535290:  ('Body.003 Extension 3', 1.023),
    -6626084296349352676: ('Body.003 Extension 4', 1.023),
    463005930202559652:   ('ProbeHead (1)', 0.047),
    6110777673887875067:  ('ProbeHeadFix', 0.054),
}
def fix_probe_bounds():
    for pid, (go_name, ext) in PROBE_BOUNDS.items():
        o = objs[pid]; assert o.type.name == 'SkinnedMeshRenderer', (pid, o.type.name)
        tt = tree(o)
        assert objs[tt['m_GameObject']['m_PathID']].read_typetree()['m_Name'] == go_name, (pid, go_name)
        assert tt['m_UpdateWhenOffscreen'] is True or tt['m_UpdateWhenOffscreen'] == 1, (go_name, tt['m_UpdateWhenOffscreen'])
        tt['m_AABB']['m_Center'] = {'x': 0.0, 'y': 0.0, 'z': 0.0}
        tt['m_AABB']['m_Extent'] = {'x': ext, 'y': ext, 'z': ext}
        o.save_typetree(tt)
    print(f'PR5. Enlarged saved m_AABB bounds on all {len(PROBE_BOUNDS)} SkinnedMeshRenderers under 2005-Probe-Visual (UpdateWhenOffscreen kept on)')

# ---- GR2 (23 Dec 2026, Phase 2): tentacles grab from too far / root visible in 1st person -------------------------------
# Live trace on build 27615308 (P18): BuildLegacyWrapSlot caps _legacyOutdoorRopeLimit at 100.52 m (counting non-skinned
# bones), but the 4 visible skinned meshes (Tentacle x2 + Section3 + Section4) actually end at 83.504 m from the tip.
# Lowering outdoorMaxRopeLength 100.0 -> 75.0 m alone still let curved dive + 1.5 s fleeing grace push past 83.5 m.
# Option B (user 23 Dec): keep outdoorMaxRopeLength = 75.0 m and uniformly scale PhysicsBasedAITentacle root Transform
# (1167451728622326007) by 1.20x (0.42799 -> 0.51359), lengthening visible mesh 83.5 -> 100.2 m (25.2 m slack).
# Must run BEFORE fix_probe_lag_joint_star() so _p6_rig reads the scaled root transform.
GR2_OUTDOOR_MAX_ROPE_OLD = 100.0
GR2_OUTDOOR_MAX_ROPE_NEW = 75.0
GR2_TENTACLE_ROOT_TR     = 1167451728622326007
GR2_TENTACLE_SCALE_MUL   = 1.20
def fix_tentacle_grab_reach():
    o = objs[RED_OPTOUT_TEMPLATE_MB]  # -441284599515626931 Legacy2005Restoration on 2005TripodRestored
    assert cls(o) == 'Legacy2005Restoration', cls(o)
    tt = tree(o)
    assert abs(tt['outdoorMaxRopeLength'] - GR2_OUTDOOR_MAX_ROPE_OLD) < 1e-4, tt['outdoorMaxRopeLength']
    tt['outdoorMaxRopeLength'] = GR2_OUTDOOR_MAX_ROPE_NEW
    o.save_typetree(tt)
    tr = objs[GR2_TENTACLE_ROOT_TR]; assert tr.type.name == 'Transform', tr.type.name
    ttt = tree(tr)
    assert ttt['m_GameObject']['m_PathID'] == -2663158296478371981, ttt['m_GameObject']
    s0 = ttt['m_LocalScale']['x']
    assert all(abs(ttt['m_LocalScale'][a] - 0.42799) < 1e-4 for a in 'xyz'), ttt['m_LocalScale']
    s1 = s0 * GR2_TENTACLE_SCALE_MUL
    ttt['m_LocalScale'] = {'x': s1, 'y': s1, 'z': s1}
    tr.save_typetree(ttt)
    print(f'GR2. outdoorMaxRopeLength {GR2_OUTDOOR_MAX_ROPE_OLD} -> {GR2_OUTDOOR_MAX_ROPE_NEW} m; PhysicsBasedAITentacle scale {s0:.5f} -> {s1:.5f} (x{GR2_TENTACLE_SCALE_MUL})')

# ==== test-v05 (25 Dec 2026, game build 27655002): data fixes. Causes and code reading: ====
V5_PP = lambda p: {'m_FileID': 0, 'm_PathID': p}
def _v5_pid(tag):
    return int.from_bytes(_hashlib.md5(('p05-v05:' + tag).encode()).digest()[:8], 'little', signed=True)
def _v5_call(target, typename, method, mode, f=0.0, b=0, s=''):      # persistent UnityEvent call; mode 1 void, 4 float, 5 string, 6 bool
    return {'m_Target': V5_PP(target), 'm_TargetAssemblyTypeName': typename, 'm_MethodName': method, 'm_Mode': mode,
            'm_Arguments': {'m_ObjectArgument': V5_PP(0), 'm_ObjectArgumentAssemblyTypeName': 'UnityEngine.Object, UnityEngine',
                            'm_IntArgument': 0, 'm_FloatArgument': f, 'm_StringArgument': s, 'm_BoolArgument': b}, 'm_CallState': 2}
def _v5_add_component(go_id, tmpl_id, tag, data):                    # new component on a GameObject of the tripod prefab (preload table kept right)
    orig = objs[tmpl_id]; sf = orig.assets_file; pid = _v5_pid(tag); assert pid not in objs, 'path id clash'
    o = _OR(sf, orig.reader, pid, orig.type_id, orig.serialized_type, orig.class_id, orig.type, 0, 0, None, None)
    data['m_GameObject'] = V5_PP(go_id); o.save_typetree(data); sf.objects[pid] = o; objs[pid] = o; _TT[pid] = data
    go = objs[go_id]; tgo = tree(go); tgo['m_Component'].append({'component': V5_PP(pid)}); go.save_typetree(tgo)
    ab = [x for x in env.objects if x.type == _CID.AssetBundle]; assert len(ab) == 1
    ab = ab[0]; tab = tree(ab)
    ent = [v for k, v in tab['m_Container'] if v['asset']['m_PathID'] == NOSHELL_ROOT]; assert len(ent) == 1
    ent = ent[0]; end = ent['preloadIndex'] + ent['preloadSize']
    tab['m_PreloadTable'][end:end] = [V5_PP(pid)]
    for k, v in tab['m_Container']:
        if v is ent: v['preloadSize'] += 1
        elif v['preloadIndex'] >= end: v['preloadIndex'] += 1
    ab.save_typetree(tab); return pid

# HO2 (the Uberpod's horns) + HO3 (distant horns mixed into close ones).
# TripodAIController.SelectLegacy2005CloseHorn picks the bank: probe or aliens out -> recallHornsClose (05recall1/2, which sound far away);
# NormalHorn == 0 -> damagedhorns; else healthyhorns. It never looks at the Uberpod. The order horns (crowdSpotted / battle / answer) are played
# directly; empty arrays fall back to the bank choice.
# The 2005 build had no Uberpod horns of its own: its code (PlayRandomCloseHorn, isuber) plays UberHornClose, the same 27 recordings as the Elderpod's
# Uberpod (audio compared, 25 Dec), which is what the user hears as "the elde uberpod horns". So the Uberpod gets the 2005 horns, tuned lower: every
# horn, whatever bank the code picks, leaves through three AudioSources that only the horn code uses and whose pitch nothing in the game sets. An
# OnEnableEvent on the Uberpod-only head collider sets it (Repeater 0.5 s) on each computer by itself. UberHornClose / UberHornDistant hold the 2005 clips
# too, so the result is the same if the game reads those banks again. (test-v05/v06 switched NormalHorn to reach a second bank; Recall slipped past it.)
UBER_HORN_PITCH = 0.8                      # about 4 semitones lower and a quarter longer
HORN_SOURCES = {'hornclosest': 7102839170805325963, 'hornclose': -7966745034851916917, 'hornfar': -6487275203399463763}
V5_UBER_HEAD_GO = 3428292859290693967      # HeadCollider (1): off until ConvertToUber
V5_ONENABLE_TMPL = 6522251508169140550     # OnEnableEvent on AnimLightProps (1)
AI_TYPE = 'TripodAIController, Assembly-CSharp'
def fix_horn_banks():
    o = objs[AI_ID]; t = tree(o)
    assert t['NormalHorn'] == 0 and len(t['healthyhorns']) == 8 and len(t['healthydistanthorns']) == 8 and len(t['UberHornClose']) == 27 and len(t['UberHornDistant']) == 16
    assert len(t['recallHornsClose']) == 2 and t['recallHorns'] == t['recallHornsClose'] == t['recallOrderHorns']
    cp = lambda k: [dict(x) for x in t[k]]; far = cp('healthydistanthorns')      # 05far1..8
    # test-v06 (user: "recall and battle are still far away sounds"): 05recall1/2 are recordings of a distant horn, so the Recall order now has no clips
    # of its own and falls back to recallHornsClose (close recordings; on an Uberpod too). Other pods answer an order through PlayHornDelayed, which picks by distance:
    # < 250 m close bank, 250-600 m the *distanthorns banks (CmdPlayRandomHorn), >= 600 m distanthorns. The middle range gets the close recordings
    # (the source still fades with distance); only pods past 600 m keep the 05far ones.
    t['recallOrderHorns'] = []
    t['recallHornsClose'] = cp('healthyhorns')      # never empty: PlayRecallHornLocal28 (aliens or probe coming back) is silent then; the Recall order reads it too
    t['healthydistanthorns'] = cp('healthyhorns'); t['recallHorns'] = cp('healthyhorns')
    t['UberHornClose'] = cp('healthyhorns'); t['UberHornDistant'] = far
    for k in ('crowdSpottedHorns', 'battleHorns', 'answerHorns'):
        assert len(t[k]) == 8, k; t[k] = []
    t['NormalHorn'] = 1; o.save_typetree(t)
    g = tree(objs[V5_UBER_HEAD_GO]); assert g['m_Name'] == 'HeadCollider (1)' and not g['m_IsActive']
    assert cls(objs[V5_ONENABLE_TMPL]) == 'OnEnableEvent'
    d = _copy.deepcopy(tree(objs[V5_ONENABLE_TMPL]))
    for k, p in HORN_SOURCES.items(): assert t[k]['m_PathID'] == p and tree(objs[p])['m_Pitch'] == 1.0, k
    tune = lambda f: [_v5_call(p, 'UnityEngine.AudioSource, UnityEngine', 'set_pitch', 4, f=f) for p in HORN_SOURCES.values()]
    ev = lambda *c: {'m_PersistentCalls': {'m_Calls': list(c)}}
    d.update(m_Enabled=1, OnEnabled=ev(*tune(UBER_HORN_PITCH)), Repeater=ev(*tune(UBER_HORN_PITCH)), OnDisabled=ev(*tune(1.0)), delayed=1, delay=1.0,
             DelayedOnEnabled=ev(_v5_call(AI_ID, AI_TYPE, 'EnsureMovementAudioPlayingLocal', 1)))      # HO4: engine and walk back on after the conversion
    pid = _v5_add_component(V5_UBER_HEAD_GO, V5_ONENABLE_TMPL, 'uber-horn-event', d)
    print(f'HO2/HO3. horn banks: close and 250-600 m = 05close, Uberpod banks = 05close / 05far, all order horns incl. Recall -> bank choice; Uberpod event {pid}: horn sources at pitch {UBER_HORN_PITCH}')

# HO4: RiseFinished sets the walk and engine volumes to 0 and only the hot start brings them back (all to 1.0, so the engine hum loses its 0.6).
# Two seconds after the hot start, make sure both loops play and put the hum back to its level. The Ensure method keeps quiet when the tripod is
# sick, dead or still rising (its own check).
V5_ENGINE_TIMER_S = RISE_HOTSTART_DELAY + 2
def fix_engine_after_rise():
    d = _copy.deepcopy(tree(objs[RISE_TIMER_TEMPLATE]))       # same settings as fix_rise_hotstart_timer; the StartTimer event starts both
    d.update(m_Enabled=1, hours=0, minutes=0, startAtRuntime=0, countMethod=1, outputType=0, timerRunning=0)
    d['seconds'] = V5_ENGINE_TIMER_S; d['timeRemaining'] = float(V5_ENGINE_TIMER_S)
    d['onTimerEnd'] = {'m_PersistentCalls': {'m_Calls': [
        _v5_call(AI_ID, AI_TYPE, 'EnsureMovementAudioPlayingLocal', 1),
        _v5_call(ENGINE_SRC, 'UnityEngine.AudioSource, UnityEngine', 'set_volume', 4, f=ENGINE_VOLUME)]}}
    pid = _v5_add_component(RISE_ANIM_GO, RISE_TIMER_TEMPLATE, 'engine-after-rise', d)
    print(f'HO4. Timer {pid} ({V5_ENGINE_TIMER_S} s after RiseFinished): walk + engine loops on, engine volume {ENGINE_VOLUME}')

# HO4, second part (user, test-v05: the engine sometimes stays silent until the heat rays come out). Taking out the heat rays re-applies the camera, and
# that calls EnsureMovementAudioPlayingLocal, which restarts loops that stopped. Do the same every 0.5 s (OnEnableEvent.Repeater) while this computer's
# player pilots the pod: PlayerUI is only on then. The method itself stays quiet during the rise and leaves range-gated loops alone.
V6_PLAYER_UI_GO = -906925064658355380
def fix_engine_keep_alive():
    g = tree(objs[V6_PLAYER_UI_GO]); assert g['m_Name'] == 'PlayerUI' and not g['m_IsActive']
    d = _copy.deepcopy(tree(objs[V5_ONENABLE_TMPL])); ev = lambda *c: {'m_PersistentCalls': {'m_Calls': list(c)}}
    call = lambda: _v5_call(AI_ID, AI_TYPE, 'EnsureMovementAudioPlayingLocal', 1)
    d.update(m_Enabled=1, OnEnabled=ev(call()), Repeater=ev(call()), OnDisabled=ev(), DelayedOnEnabled=ev(), delayed=0, delay=0.0)
    pid = _v5_add_component(V6_PLAYER_UI_GO, V5_ONENABLE_TMPL, 'engine-keep-alive', d)
    print(f'HO4. PlayerUI event {pid}: walk + engine loops checked twice a second while piloting')

# Rising horn (user, 25 Dec: "a distant quiet one", wants the pack's hornyHorns in both editions). TripodRiseManager.Horn plays HornClose under 250 m and
# HornFar from there on (HornSuperFar on top past 600 m). HornClose's clip is used by nothing else, so it gets hornyHorns (the OG edition already does
# this through editions.json) and HornFar points at the same loud clip. The old HornFar clip stays as it is: four other sources use it.
V6_RISE_HORN_CLIP = 7425352382302704557
V6_RISE_MANAGER = -7331443826777326356
def fix_rise_horn():
    o = objs[V6_RISE_MANAGER]; t = tree(o); assert cls(o) == 'TripodRiseManager'
    assert t['HornClose']['m_PathID'] == V6_RISE_HORN_CLIP and t['HornFar']['m_PathID'] == 1840338292820522878
    t['HornFar'] = V5_PP(V6_RISE_HORN_CLIP); o.save_typetree(t)
    if EDITION != 'og':
        co = objs[V6_RISE_HORN_CLIP]; assert tree(co)['m_Name'] == 'horn_closeRng_healthy_1'
        data, info = make_fsb5(os.path.join(EDITIONS['pack_root'], 'horns/hornyHorns.ogg'), quality=70, gain_db=14.0, limit_db=-1.0)
        replace_clip_data(co, data, '05risehorn')
    print('Rise horn: hornyHorns (+14 dB, -1 dB ceiling; OG edition: its own entry) near and far')

# The pod stood beside the middle of the hole: TripodRiseManager.ServerTryCraterShift29 (new in the game) pushes a rising pod up to 30 m forward, 5 m
# sideways and turns it up to 15 degrees until its front toes clear the rim. Without front toe points it returns before moving anything.
def fix_rise_keep_centred():
    o = objs[V6_RISE_MANAGER]; t = tree(o); assert len(t['riseFrontToes29']) == 6 and t['riseMaxForwardShift29'] == 30.0
    t['riseFrontToes29'] = []; o.save_typetree(t)
    print('Rise: riseFrontToes29 emptied, the pod stays in the middle of its hole')

# WA3: Sinkhole.Awake / Update now own Sinkhole.musics: they force it to 2D and set its volume to 0 while the local player pilots any pod, and
# RisingSequenceSync stops every sinkholeAudio source when the tripod is up. Take the Music source out of both references and let it start by itself
# (PlayOnAwake) as a child of the Sinkhole animation object, which the game switches on at the start of the rise and which goes at 200 s.
V5_RSS = -9098826607847480909              # RisingSequenceSync of the arrival rig
V5_MUSIC_T = -1678607661219851672
def fix_rising_music_own_start():
    o = objs[SINKHOLE_MB]; t = tree(o); assert t['musics']['m_PathID'] == RISE_MUSIC_SRC and t['tpm']['m_PathID'] == 0
    t['musics'] = V5_PP(0); o.save_typetree(t)
    o = objs[V5_RSS]; t = tree(o); assert cls(o) == 'RisingSequenceSync'
    i = [j for j, x in enumerate(t['sinkholeAudio']) if x['m_PathID'] == RISE_MUSIC_SRC]; assert len(i) == 1
    t['sinkholeAudio'][i[0]] = V5_PP(0); o.save_typetree(t)
    o = objs[RISE_MUSIC_SRC]; t = tree(o); assert t['m_Enabled'] == 1 and not t['m_PlayOnAwake'] and t['MaxDistance'] > 500 and not t['Mute']
    t['m_PlayOnAwake'] = True; o.save_typetree(t)
    g = tree(objs[MUTE_MUSIC_GO]); assert g['m_IsActive'] and len(g['m_Component']) == 2, 'the pilot mute must not be there'
    m = objs[V5_MUSIC_T]; tm = tree(m); fa = objs[tm['m_Father']['m_PathID']]; tf = tree(fa)
    kids = [c for c in tf['m_Children'] if c['m_PathID'] != V5_MUSIC_T]; assert len(kids) == len(tf['m_Children']) - 1
    tf['m_Children'] = kids; fa.save_typetree(tf)
    s = objs[RH_SINK_T]; ts = tree(s); ts['m_Children'].append(V5_PP(V5_MUSIC_T)); s.save_typetree(ts)
    tm['m_Father'] = V5_PP(RH_SINK_T); tm['m_LocalPosition'] = {'x': 0.0, 'y': 0.0, 'z': 0.0}; m.save_typetree(tm)
    print('WA3. Rising music: out of Sinkhole.musics and sinkholeAudio, starts by itself on the Sinkhole object (heard by the pilot too, distance range kept)')

# TK1: Explode.SpareMilitaryPN1116 skips military vehicles when sparesFriendlyMilitary is set and Explode.ai is empty, which is the case for every
# heat-ray blast (the game's own tripod too), so only a ray that touches the tank's collider itself destroys it. Off: a ray landing within the blast
# radius (3 m, unchanged) destroys the vehicle, as it does for cars. The tripod's own death explosion (HDRPExplosion1) is left alone.
def fix_tank_resistance():
    n = 0
    for o in list(env.objects):
        if o.type.name != 'MonoBehaviour' or cls(o) != 'Explode': continue
        t = tree(o); name = tree(objs[t['m_GameObject']['m_PathID']])['m_Name']
        if not name.startswith(('HeatrayImpact', 'Explode')): assert name == 'HDRPExplosion1', name; continue
        assert t['sparesFriendlyMilitary'] == 1 and t['ai']['m_PathID'] == 0 and t['damage'] == 100.0, name
        t['sparesFriendlyMilitary'] = 0; o.save_typetree(t); n += 1
    assert n == 130, n
    print(f'TK1. {n} heat-ray blasts no longer spare military vehicles')

# PR1 (blue-white plate in the middle of the first-person probe view) + the first-person part of PR2 (seeing into the head): ProbeSnakePilot hides the
# probe's own head only for renderers UNDER the head bone (GatherOwnHead: head bone GetComponentsInChildren<Renderer>). The 2005 head is part of the
# skinned mesh 'Body', which sits on the rig root, so it was never hidden. Under the head bone it is; a skinned mesh follows its bones, not its parent.
# Body.003 keeps drawing the neck segments, and other players still see the head.
V5_PROBE_BODY_GO = 8242273702445054932
def fix_probe_head_first_person():
    g = tree(objs[V5_PROBE_BODY_GO]); assert g['m_Name'] == 'Body' and g['m_IsActive']
    tid = [c['component']['m_PathID'] for c in g['m_Component'] if objs[c['component']['m_PathID']].type.name == 'Transform'][0]
    b = objs[tid]; tb = tree(b); fa = objs[tb['m_Father']['m_PathID']]; tf = tree(fa); assert tb['m_Children'] == []
    assert tree(objs[tf['m_GameObject']['m_PathID']])['m_Name'] == '2005-Probe-Visual'
    r = tree(objs[-7737457825553594360]); assert r['m_GameObject']['m_PathID'] == V5_PROBE_BODY_GO and r['m_RootBone']['m_PathID'] != 0
    tf['m_Children'] = [c for c in tf['m_Children'] if c['m_PathID'] != tid]; fa.save_typetree(tf)
    h = objs[PROBE_HEAD_T]; th = tree(h); th['m_Children'].append(V5_PP(tid)); h.save_typetree(th)
    tb['m_Father'] = V5_PP(PROBE_HEAD_T); b.save_typetree(tb)
    # test-v06c: the object itself must sit ON the head. WotWSmartAnimationGovernor.TickSkinnedMeshes (game) tests the renderer's own Transform, not its
    # bones: more than 20 m from the camera and hidden behind something -> forceRenderingOff. The old rig-root offset (140 units) times the bone scale put
    # it 3 km away, so the head vanished in third person whenever terrain covered that spot (seen in a live recording).
    tb['m_LocalPosition'] = {'x': 0.0, 'y': 0.0, 'z': 0.0}; b.save_typetree(tb)
    print('PR1/PR2. probe mesh Body moved under the head bone, so the game hides it from the pilot\'s own first-person camera')

# PR3: a piloted probe breaks a door only with boost + forward held and the head moving forward at 0.75 m/s or more within the last 0.35 s
# (ProbeDoorInteraction.FixedUpdate / OnHeadBlockedRam, code defaults). At the 0.5 m/s2 both this mod and the game's own probe ship with, that takes
# 1.5 s and more than half a metre of free run, so a probe close to a door can never break it. 1.25 m/s2 needs 0.6 s and about 0.2 m.
# Top speeds stay as they are; the computer-driven probe uses the same number.
V5_PROBE_AGENT = -3633558116567147062
V5_PROBE_ACCEL = 1.25
def fix_probe_door_run_up():
    o = objs[V5_PROBE_AGENT]; t = tree(o); assert cls(o) == 'ProbeSnakeAgent' and t['acceleration'] == 0.5 and t['playerSpeed'] == 1.0
    t['acceleration'] = V5_PROBE_ACCEL; o.save_typetree(t)
    print(f'PR3. probe acceleration 0.5 -> {V5_PROBE_ACCEL} m/s2 (door-breaking speed reached in 0.6 s instead of 1.5 s)')

# CR1/CR2 for build 27655002: LegacyRiseOpening.Open (called the moment the Sinkhole object switches on) now cuts a REAL hole in terrain and roads, as wide
# as Ground_Mask, clears props, turns our three see-through passes off by name and hides Ground_Mask. So the whole opening is there at t = 0 and the
# ground pieces ARE the ground: they must start flush with it. The old CR2 curve (pieces 1.4 m down at t = 0) showed an open pit straight away.
# Now: pieces flush, their upward jump (up to 4.7 m) cut to 15 %, and each piece starts later the further it is from the middle, so the ground caves in
# from the centre outwards. Same delay on its position, rotation and scale curves.
V5_HEAVE_F = 0.15
V5_RIM_DELAY_CLIP = 0.35                    # clip time (x10 = seconds) at the rim
def fix_rise_collapse():
    import math
    gm = tree(objs[RH_MASK_GO]); mf = [objs[c['component']['m_PathID']] for c in gm['m_Component'] if objs[c['component']['m_PathID']].type.name == 'MeshFilter'][0]
    ab = objs[tree(mf)['m_Mesh']['m_PathID']].read_typetree()['m_LocalAABB']; c0, e0 = ab['m_Center'], ab['m_Extent']
    mid = tree(objs[RH_MIDDLE_T]); delay = {}
    for c in mid['m_Children']:
        t = tree(objs[c['m_PathID']]); g = tree(objs[t['m_GameObject']['m_PathID']])
        m = [objs[k['component']['m_PathID']] for k in g['m_Component'] if objs[k['component']['m_PathID']].type.name == 'MeshFilter'][0]
        a = objs[tree(m)['m_Mesh']['m_PathID']].read_typetree()['m_LocalAABB']['m_Center']; p = t['m_LocalPosition']
        r = math.hypot((p['x'] + a['x'] - c0['x']) / e0['x'], (p['z'] + a['z'] - c0['z']) / e0['z'])
        delay['Middle/' + g['m_Name']] = V5_RIM_DELAY_CLIP * min(r, 1.0)
    assert len(delay) == 272, len(delay)
    o = objs[RH_QUAKE_CLIP]; t = tree(o); done = 0
    for field in ('m_PositionCurves', 'm_RotationCurves', 'm_ScaleCurves'):
        for c in t[field]:
            if c['path'] not in delay: continue                     # 'polySurface562' and '562/polySurface514' have curves but no object: dead, left alone
            ks = c['curve']['m_Curve'] if isinstance(c['curve'], dict) else c['curve']
            assert ks[0]['time'] == 0.0, c['path']
            if field == 'm_PositionCurves':
                y0 = ks[0]['value']['y']
                for k in ks:
                    if k['value']['y'] > y0:
                        k['value']['y'] = y0 + (k['value']['y'] - y0) * V5_HEAVE_F
                        for s in ('inSlope', 'outSlope'): k[s]['y'] *= V5_HEAVE_F
            d = delay[c['path']]; first = _copy.deepcopy(ks[0])
            for k in ks: k['time'] += d
            for a in first['value']: first['inSlope'][a] = first['outSlope'][a] = 0.0; ks[0]['inSlope'][a] = 0.0
            if d > 1e-3: ks.insert(0, first)
            done += 1
    assert done == 3 * 272, done
    o.save_typetree(t)
    print(f'CR1/CR2. ground collapse: {done} curves, upward jump x{V5_HEAVE_F}, starts 0..{V5_RIM_DELAY_CLIP * 10:g} s later from the centre to the rim, pieces flush at t = 0')


fix_engine_sounds()   # N4 (3 Dec round 3): supersedes fix_uber_engine() (no longer called, hum restored by leaving it alone)
fix_rise_timing()   # Phase 1 (22 Dec): donor IdleRaf 0.9, earlier Horn/AIEnable/RiseFinished + StartTimer (paired with fix_rise_hotstart_timer below)
fix_engine_idle_hum()   # 6 Dec night (user): engine loop on the Hips 'Engine' source, which had no clip
fix_uber_death_build()   # N2 (3 Dec round 3): CONFIRMED by the user in game
fix_n1_renderer_scale()   # N1 (6 Dec): the rise shell was 100x the head; live-verified
# fix_rise_shell_off()    # EXPERIMENT (test-q, user request): headToReplace -> null (no shell); superseded by N1_HEAD_SHELL_SCALE = 0.001 (test-r)
fix_prewarm_park_position()   # N1 (3 Dec round 4, P7-A1): UNTESTED IN GAME, see docstring
fix_probe_start()
fix_storm_fog()
fix_thunder_range()
fix_arm_chains()
fix_arm_trackers()
# fix_uber_horns()   # fix 6 (28 Nov) swapped the Uberpod's own horn arrays for the 2005 tripod horns. USER 17 Dec: Uberpods must play the Uberpod sounds, not the tripod ones,
#                    # so the game's own UberHornClose (27) / UberHornDistant (16) stay as shipped in the bundle. The function is kept for reference.
fix_recall_horn_level()   # P11/HO1 (5 Dec, tuned 23 Dec): 05recall1/2 active blast matched to 05close1 (movie edition)
fix_close_horn_levels()   # HO3 (23 Dec): 05close2..8 active blast level-matched to 05close1 (movie edition)
fix_cage_figure()
fix_cage_order()
fix_harvest_target()
fix_freelook_key()
fix_storm_target()
fix_storm_blend()
fix_right_sucker_culling()
fix_alien_gait_shake()
fix_thunder_far()
fix_storm_delay()
fix_storm_fade()
fix_storm_opacity()
fix_strike_burn_mark()
fix_storm_size()
fix_storm_overcast()
fix_bolt_light_noshadow()
fix_sinkhole_top_asphalt()
fix_probe_head_roll()
fix_tentacle_grab_reach()   # GR2 (23 Dec, Phase 2): outdoorMaxRopeLength 100 -> 75 m + PhysicsBasedAITentacle x1.20 (before joint star)
fix_probe_lag_joint_star()   # P6-D3 (N5): after fix_probe_head_roll() and fix_tentacle_grab_reach(); reads final root/head transforms
fix_probe_hum_on_head()
fix_probe_hum_clip()
fix_probe_steel()
fix_probe_bounds()   # PR5 (22 Dec): enlarge saved m_AABB on all 9 2005-Probe-Visual SkinnedMeshRenderers so probe does not cull up close
fix_uber_beam_split()
fix_lamp_night_parity()
fix_rising_music()
fix_rising_music_3d()   # 6 Dec: stereo with volume by distance (was defined, not called)
fix_uber_red_optout()
# fix_rising_music_pilot_mute()   # P5-C2: dropped 25 Dec, the user wants a pilot to hear the music of their own rise (WA3)
fix_rise_shell_none()   # 17 Dec: after the red-lamp opt-out (root GameObject component count) and the pilot mute (preload table)
fix_rise_hotstart_timer()   # Phase 1 (22 Dec): after fix_rise_shell_none (preload table); unlocks walking 21 s after RiseFinished (when heatrays finish deploying)
fix_rise_hole_portal()
fix_rise_hole_gate()
fix_rise_hole_nodecals()
fix_rise_smoke()
fix_rise_hole_radius()  # CR1 (23 Dec): 50% aligned crater (Ground_Mask + Middle + Sinkhole_Mesh_Sides + 8 smoke emitters) BEFORE fix_rise_hole_close
fix_rise_hole_close()   # P11 (5 Dec): after smoke & radius fixes, so the 50%-aligned emitters are recorded accurately
# fix_rise_cracks_fade_in()   # CR2 of 23 Dec: superseded by fix_rise_collapse (the game now cuts a real hole at t = 0)
fix_rise_collapse()   # CR1/CR2 (25 Dec)
fix_rising_music_own_start()   # WA3 (25 Dec): after fix_rising_music_3d
fix_horn_banks()   # HO2/HO3 (25 Dec)
fix_engine_after_rise()   # HO4 (25 Dec): after fix_rise_hotstart_timer
fix_engine_keep_alive()   # HO4 (test-v06): after fix_horn_banks (same event template)
fix_rise_horn()   # test-v06
fix_rise_keep_centred()   # test-v06
fix_tank_resistance()   # TK1 (25 Dec)
fix_probe_head_first_person()   # PR1/PR2 (25 Dec): after every fix that reads the probe rig
fix_probe_door_run_up()   # PR3 (25 Dec)
fix_vfx_runtime_version()   # 17 Dec: game update 27459165 (VFX Graph runtime 43)
fix_storm_texture_streaming()   # 17 Dec: storm looked low resolution after the update (hypothesis)
fix_bundle_unity_version()   # 23 Dec: game update 27615308 (TripodModRegistry.BundleUnityVersion1222 checks UnityFS header)
if EDITION == 'og': apply_edition_og()
flush_clip_data()
with open(out, 'wb') as f: f.write(env.file.save(packer='lz4'))
print('done')
