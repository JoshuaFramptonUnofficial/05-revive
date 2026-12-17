// N1 inspector agent -- EXPERIMENT TOOL, not part of the mod. Runs inside the game's process through Frida.
// Everything that calls the engine / IL2CPP objects runs on the game's MAIN thread, inside a hook on
// UnityEngine.Time.get_deltaTime / get_time (script code calls them every frame). Work is chunked
// (a few ms per hook call) so the game keeps rendering. Class / method lookups use the exported il2cpp_* API.
//
// rpc (from the Python driver):  ping()                module + export check, no IL2CPP call
//                                run(opts)            arm one job list, returns at once; results come as messages
//                                enable(pattern, on)  live experiment: Renderer.enabled on cached renderers whose path matches
//                                stop() / status()
// messages (to the driver):      {t:'log'|'rec'|'done'}; records: {kind, r}

'use strict';

const MOD = 'GameAssembly.dll';
const CHUNK_MS = 6;
const TRIPOD_RE = /Tripod|EldePod|2005|Uber|Probe/i;
const S = { armed: false, inTick: false, booted: false, job: null, errors: [], stats: {}, recs: 0, frames: 0,
            handles: [], listeners: [], cache: [], pend: null, trace: null, phase: 'idle', opts: null };
let GA = null, A = null, C = null, M = null, BUF = null;

function ga() {
    if (GA === null) {
        GA = Process.findModuleByName(MOD);
        if (GA === null) throw new Error(MOD + ' not loaded in this process');
    }
    return GA;
}
function has(n) { try { return ga().findExportByName(n) !== null; } catch (e) { return false; } }
function native(p, ret, args) {
    try { return new NativeFunction(p, ret, args, 'default', { scheduling: 'exclusive', exceptions: 'steal' }); }
    catch (e) { return new NativeFunction(p, ret, args, 'default', { scheduling: 'exclusive' }); }
}
function exportFn(n, ret, args) {
    const p = ga().findExportByName(n);
    if (p === null) throw new Error('export missing: ' + n);
    return native(p, ret, args);
}
function astr(s) { return Memory.allocAnsiString(s); }
function log(m) { send({ t: 'log', m: String(m) }); }
function rec(kind, r) { S.recs++; send({ t: 'rec', kind, r }); }
function r2(x) { return Math.round(x * 100) / 100; }
function gcInfo() {                  // collector configuration + heap size, in MB
    const g = A.gc, out = {};
    try {
        if (g.incremental) out.incremental = g.incremental();
        if (g.disabled) out.disabled = g.disabled();
        if (g.used) out.usedMB = Math.round(Number(g.used()) / 1048576);
        if (g.heap) out.heapMB = Math.round(Number(g.heap()) / 1048576);
        if (g.maxSlice) out.maxSliceUs = Math.round(Number(g.maxSlice()) / 1000);
    } catch (e) { out.err = String(e); }
    return out;
}

// ------------------------------------------------------------------ lookups (called from the driver's thread; no allocation)
function boot() {
    const P = 'pointer';
    S.stage = 'exports';
    A = {
        domain_get: exportFn('il2cpp_domain_get', P, []),
        domain_get_assemblies: exportFn('il2cpp_domain_get_assemblies', P, [P, P]),   // (domain, size_t* count)
        assembly_get_image: exportFn('il2cpp_assembly_get_image', P, [P]),
        image_get_name: exportFn('il2cpp_image_get_name', P, [P]),
        image_get_class_count: exportFn('il2cpp_image_get_class_count', 'uint', [P]),
        image_get_class: exportFn('il2cpp_image_get_class', P, [P, 'int']),
        class_from_name: exportFn('il2cpp_class_from_name', P, [P, P, P]),
        class_get_method_from_name: exportFn('il2cpp_class_get_method_from_name', P, [P, P, 'int']),
        class_get_type: exportFn('il2cpp_class_get_type', P, [P]),
        type_get_object: exportFn('il2cpp_type_get_object', P, [P]),
        class_get_name: exportFn('il2cpp_class_get_name', P, [P]),
        class_get_namespace: exportFn('il2cpp_class_get_namespace', P, [P]),
        class_get_parent: exportFn('il2cpp_class_get_parent', P, [P]),
        method_get_name: exportFn('il2cpp_method_get_name', P, [P]),
        object_get_class: exportFn('il2cpp_object_get_class', P, [P]),
        gchandle_new: exportFn('il2cpp_gchandle_new', 'uint32', [P, 'int']),
        gchandle_free: exportFn('il2cpp_gchandle_free', 'void', ['uint32']),
    };
    S.stage = 'assemblies';
    const nbuf = Memory.alloc(8);
    const arr = A.domain_get_assemblies(A.domain_get(), nbuf);
    const cnt = nbuf.readU32();
    const images = [];
    let core = null, cs = null, hdrp = null;
    for (let i = 0; i < cnt && i < 4000; i++) {
        const img = A.assembly_get_image(arr.add(8 * i).readPointer());
        const nm = A.image_get_name(img).readUtf8String();
        images.push(nm);
        if (nm.indexOf('UnityEngine.CoreModule') === 0) core = img;
        if (nm.indexOf('Assembly-CSharp') === 0 && cs === null) cs = img;
        if (nm.indexOf('HighDefinition.Runtime') >= 0 && hdrp === null) hdrp = img;
    }
    C = { core, cs, hdrp, images };
    if (core === null) throw new Error('UnityEngine.CoreModule image not found');
    S.stage = 'classes';
    const U = 'UnityEngine';
    const k = (img, ns, name) => {
        if (img === null) return null;
        const c = A.class_from_name(img, astr(ns), astr(name));
        if (c.isNull()) return null;
        const got = A.class_get_name(c).readUtf8String();
        if (got !== name) throw new Error('class name mismatch ' + name + ' vs ' + got);
        return c;
    };
    C.Object = k(core, U, 'Object'); C.Renderer = k(core, U, 'Renderer'); C.SMR = k(core, U, 'SkinnedMeshRenderer');
    C.MeshFilter = k(core, U, 'MeshFilter'); C.Mesh = k(core, U, 'Mesh'); C.Transform = k(core, U, 'Transform');
    C.GameObject = k(core, U, 'GameObject'); C.Component = k(core, U, 'Component'); C.Behaviour = k(core, U, 'Behaviour');
    C.Camera = k(core, U, 'Camera'); C.Time = k(core, U, 'Time');
    if (!C.Object || !C.Renderer || !C.Transform || !C.GameObject || !C.Component || !C.Time) throw new Error('a core class was not found');

    S.stage = 'methods';
    const INST = [P, P], SRET = [P, P, P], STAT = [P], STAT1 = [P, P];
    const mk = (klass, name, argc, ret, argt, optional) => {
        if (klass === null) { if (optional) return null; throw new Error('class missing for ' + name); }
        const mi = A.class_get_method_from_name(klass, astr(name), argc);
        if (mi.isNull()) { if (optional) return null; throw new Error('method not found: ' + name + '/' + argc); }
        const p = mi.readPointer();
        if (p.isNull()) { if (optional) return null; throw new Error('method has no pointer: ' + name); }
        const mn = A.method_get_name(mi).readUtf8String();
        if (mn !== name) throw new Error('method name mismatch ' + name + ' vs ' + mn);
        return { mi, p, fn: native(p, ret, argt) };
    };
    M = {
        obj_name: mk(C.Object, 'get_name', 0, P, INST),
        obj_alive: mk(C.Object, 'op_Implicit', 1, 'bool', STAT1, true),
        obj_id: mk(C.Object, 'GetInstanceID', 0, 'int', INST),
        find_all: mk(C.Object, 'FindObjectsOfTypeAll', 1, P, STAT1),
        comp_go: mk(C.Component, 'get_gameObject', 0, P, INST),
        comp_tr: mk(C.Component, 'get_transform', 0, P, INST),
        beh_enabled: mk(C.Behaviour, 'get_isActiveAndEnabled', 0, 'bool', INST),
        go_active: mk(C.GameObject, 'get_activeInHierarchy', 0, 'bool', INST),
        go_self: mk(C.GameObject, 'get_activeSelf', 0, 'bool', INST),
        go_layer: mk(C.GameObject, 'get_layer', 0, 'int', INST),
        go_children: mk(C.Transform, 'get_childCount', 0, 'int', INST),
        tr_parent: mk(C.Transform, 'get_parent', 0, P, INST),
        tr_root: mk(C.Transform, 'get_root', 0, P, INST),
        tr_lossy: mk(C.Transform, 'get_lossyScale', 0, P, SRET),
        tr_pos: mk(C.Transform, 'get_position', 0, P, SRET),
        tr_lscale: mk(C.Transform, 'get_localScale', 0, P, SRET),
        tr_fwd: mk(C.Transform, 'get_forward', 0, P, SRET),
        r_enabled: mk(C.Renderer, 'get_enabled', 0, 'bool', INST),
        r_set_enabled: mk(C.Renderer, 'set_enabled', 1, 'void', [P, 'bool', P], true),
        r_visible: mk(C.Renderer, 'get_isVisible', 0, 'bool', INST, true),
        r_bounds: mk(C.Renderer, 'get_bounds', 0, P, SRET),
        r_mat: mk(C.Renderer, 'get_sharedMaterial', 0, P, INST),
        s_mesh: mk(C.SMR, 'get_sharedMesh', 0, P, INST),
        s_bones: mk(C.SMR, 'get_bones', 0, P, INST),
        s_rootBone: mk(C.SMR, 'get_rootBone', 0, P, INST),
        s_lbounds: mk(C.SMR, 'get_localBounds', 0, P, SRET),
        s_offscreen: mk(C.SMR, 'get_updateWhenOffscreen', 0, 'bool', INST),
        mf_mesh: mk(C.MeshFilter, 'get_sharedMesh', 0, P, INST),
        mesh_name: mk(C.Mesh, 'get_name', 0, P, INST),
        mesh_verts: mk(C.Mesh, 'get_vertexCount', 0, 'int', INST),
        cam_all: mk(C.Camera, 'get_allCameras', 0, P, STAT, true),
        cam_fov: mk(C.Camera, 'get_fieldOfView', 0, 'float', INST),
        time_frame: mk(C.Time, 'get_frameCount', 0, 'int', STAT),
        time_dt: mk(C.Time, 'get_deltaTime', 0, 'float', STAT),
        time_time: mk(C.Time, 'get_time', 0, 'float', STAT),
    };
    S.stage = 'vfx';
    A.string_new = has('il2cpp_string_new') ? exportFn('il2cpp_string_new', P, [P]) : null;
    M.beh_set_enabled = mk(C.Behaviour, 'set_enabled', 1, 'void', [P, 'bool', P], true);
    M.r_force_off = mk(C.Renderer, 'set_forceRenderingOff', 1, 'void', [P, 'bool', P], true);
    C.VE = null;
    try {
        const nbuf2 = Memory.alloc(8);
        const arr2 = A.domain_get_assemblies(A.domain_get(), nbuf2), c2 = nbuf2.readU32();
        for (let i = 0; i < c2; i++) {
            const img = A.assembly_get_image(arr2.add(8 * i).readPointer());
            if (img.isNull()) continue;
            const nm = A.image_get_name(img).readUtf8String();
            // VisualEffect / VFXRenderer live in UnityEngine.VFXModule (checked in the metadata); fall back to any VFX image
            let hit = nm.indexOf('UnityEngine.VFXModule') === 0;
            if (!hit && C.VE === null && nm.indexOf('VFX') >= 0 && nm.indexOf('Unity.VisualEffectGraph') === 0) hit = true;
            if (hit) {
                const k = A.class_from_name(img, astr('UnityEngine.VFX'), astr('VisualEffect'));
                if (!k.isNull()) { C.VE = k; break; }
            }
        }
        if (C.VE !== null) {
            const o4 = [P, P, P, P];
            M.ve_asset = mk(C.VE, 'get_visualEffectAsset', 0, P, INST, true);
            M.ve_pause = mk(C.VE, 'get_pause', 0, 'bool', INST, true);
            M.ve_rate = mk(C.VE, 'get_playRate', 0, 'float', INST, true);
            M.ve_alive = mk(C.VE, 'get_aliveParticleCount', 0, 'int', INST, true);
            M.ve_init = mk(C.VE, 'get_initialEventName', 0, P, INST, true);
            M.ve_culled = mk(C.VE, 'get_culled', 0, 'bool', INST, true);
            M.ve_awake = mk(C.VE, 'HasAnySystemAwake', 0, 'bool', INST, true);
            M.ve_ongoing = mk(C.VE, 'HasAnySystemOngoing', 0, 'bool', INST, true);
            M.ve_hasfloat = mk(C.VE, 'HasFloat', 1, 'bool', STAT1, true);
            M.ve_getfloat = mk(C.VE, 'GetFloat', 1, 'float', STAT1, true);
            M.ve_hasvec3 = mk(C.VE, 'HasVector3', 1, 'bool', STAT1, true);
            M.ve_getvec3 = mk(C.VE, 'GetVector3', 1, P, o4, true);
            M.ve_play = mk(C.VE, 'Play', 0, 'void', INST, true);
            M.ve_stop = mk(C.VE, 'Stop', 0, 'void', INST, true);
        }
    } catch (e) { S.errors.push('vfx setup: ' + e); }
    S.stage = 'buffers+gc';
    BUF = { b24: Memory.alloc(32), b12: Memory.alloc(16) };
    // garbage-collector facts (pure API reads): a non-incremental collector on a large script heap explains long stalls
    A.gc = {};
    try {
        if (has('il2cpp_gc_is_incremental')) A.gc.incremental = exportFn('il2cpp_gc_is_incremental', 'int', []);
        if (has('il2cpp_gc_get_used_size')) A.gc.used = exportFn('il2cpp_gc_get_used_size', 'uint64', []);
        if (has('il2cpp_gc_get_heap_size')) A.gc.heap = exportFn('il2cpp_gc_get_heap_size', 'uint64', []);
        if (has('il2cpp_gc_is_disabled')) A.gc.disabled = exportFn('il2cpp_gc_is_disabled', 'int', []);
        if (has('il2cpp_gc_get_max_time_slice_ns')) A.gc.maxSlice = exportFn('il2cpp_gc_get_max_time_slice_ns', 'uint64', []);
    } catch (e) { A.gc.err = String(e); }
    S.booted = true;
    return {
        images: cnt,
        methodPtrs: { deltaTime: M.time_dt.p.toString(), time: M.time_time.p.toString(), frameCount: M.time_frame.p.toString(),
                      find_all: M.find_all.p.toString(), rva: { deltaTime: M.time_dt.p.sub(GA.base).toString(), find_all: M.find_all.p.sub(GA.base).toString() } },
        optional: { obj_alive: !!M.obj_alive, r_visible: !!M.r_visible, r_set_enabled: !!M.r_set_enabled, cam_all: !!M.cam_all },
    };
}
function findClass(item) {            // {img:'cs'|'hdrp'|'core', ns, name}
    const img = item.img === 'cs' ? C.cs : item.img === 'hdrp' ? C.hdrp : C.core;
    if (img === null) return null;
    let c = A.class_from_name(img, astr(item.ns || ''), astr(item.name));
    if (c.isNull() && !item.ns) {       // unknown namespace: scan the image
        const n = Number(A.image_get_class_count(img));
        for (let i = 0; i < n; i++) {
            const k = A.image_get_class(img, i);
            if (!k.isNull() && A.class_get_name(k).readUtf8String() === item.name) { c = k; break; }
        }
    }
    if (c.isNull()) return null;
    return { klass: c, ns: A.class_get_namespace(c).readUtf8String() };
}
function derivedFrom(klass, base) {       // class-parent walk (lookups only)
    let k = klass, g = 0;
    while (!k.isNull() && g++ < 64) { if (k.equals(base)) return true; k = A.class_get_parent(k); }
    return false;
}

// ------------------------------------------------------------------ helpers (MAIN THREAD only)
function readStr(s) {
    if (s === null || s.isNull()) return null;
    const n = s.add(0x10).readS32();
    if (n <= 0 || n > 8192) return '';
    return s.add(0x14).readUtf16String(n);
}
function nameOf(o) {
    if (o === null || o.isNull()) return null;
    return readStr(M.obj_name.fn(o, M.obj_name.mi));
}
function v3(c, o) {                      // 12-byte struct return: (retbuf, this, method)
    c.fn(BUF.b12, o, c.mi);
    return [r2(BUF.b12.readFloat(0)), r2(BUF.b12.readFloat(4)), r2(BUF.b12.readFloat(8))];
}
function boundsOf(r) {
    M.r_bounds.fn(BUF.b24, r, M.r_bounds.mi);
    const b = BUF.b24;
    return { c: [Math.round(b.readFloat(0)), Math.round(b.readFloat(4)), Math.round(b.readFloat(8))],
             s: [r2(b.readFloat(12) * 2), r2(b.readFloat(16) * 2), r2(b.readFloat(20) * 2)] };
}
function pathOf(tr) {
    const parts = []; let t = tr, g = 0;
    while (t !== null && !t.isNull() && g++ < 80) { parts.push(nameOf(t)); t = M.tr_parent.fn(t, M.tr_parent.mi); }
    return parts.reverse().join('/');
}
function classNameOf(o) { return A.class_get_name(A.object_get_class(o)).readUtf8String(); }
function findAll(klass) {                // Il2CppArray* kept alive by a GC handle until finish()
    const t = A.type_get_object(A.class_get_type(klass));
    const arr = M.find_all.fn(t, M.find_all.mi);
    if (arr.isNull()) return null;
    S.handles.push(A.gchandle_new(arr, 0));
    return arr;
}
function arrLen(arr) { return Number(arr.add(0x18).readU64()); }
function meshInfo(mesh) {
    if (mesh.isNull()) return [null, 0];
    return [nameOf(mesh), M.mesh_verts.fn(mesh, M.mesh_verts.mi)];
}
function* smrInfo(r, o) {
    const mesh = M.s_mesh.fn(r, M.s_mesh.mi);
    const mi = meshInfo(mesh); o.mesh = mi[0]; o.verts = mi[1];
    const bones = M.s_bones.fn(r, M.s_bones.mi);
    if (bones.isNull()) { o.bones = -1; return; }
    const bn = arrLen(bones), bd = bones.add(0x20); let lo = Infinity, hi = 0, k = 0;
    o.bones = bn;
    for (let j = 0; j < bn; j++) {
        const bone = bd.add(8 * j).readPointer();
        if (bone.isNull()) continue;
        const s = v3(M.tr_lossy, bone);
        lo = Math.min(lo, s[0], s[1], s[2]); hi = Math.max(hi, s[0], s[1], s[2]); k++;
        if ((j & 63) === 63) yield;
    }
    o.boneScale = k === 0 ? null : [r2(lo), r2(hi)];
    const rb = M.s_rootBone.fn(r, M.s_rootBone.mi);
    if (rb.isNull()) { o.rootBone = null; return; }
    o.rootBone = nameOf(rb); o.rootBoneLs = v3(M.tr_lossy, rb); o.rootBonePos = v3(M.tr_pos, rb);
    const lb = M.s_lbounds.fn(BUF.b24, r, M.s_lbounds.mi);
    o.lbs = [r2(BUF.b24.readFloat(12) * 2), r2(BUF.b24.readFloat(16) * 2), r2(BUF.b24.readFloat(20) * 2)];
    o.offscreen = M.s_offscreen.fn(r, M.s_offscreen.mi) && true;
}

// ------------------------------------------------------------------ job 0: smoke test (smallest possible set of engine calls)
function* smoke() {
    const arr = findAll(C.Renderer);
    if (arr === null) { S.errors.push('FindObjectsOfTypeAll(Renderer) returned null'); return; }
    const n = arrLen(arr);
    S.stats.renderers = n;
    const steps = [];
    const step = (name, f) => { try { const v = f(); steps.push([name, v === undefined ? 'ok' : String(v)]); } catch (e) { steps.push([name, 'ERR ' + e]); throw e; } };
    for (let i = 0; i < n; i++) {
        const r = arr.add(0x20 + 8 * i).readPointer();
        if (r.isNull()) continue;
        let go, tr;
        step('comp_go', () => { go = M.comp_go.fn(r, M.comp_go.mi); return go.isNull() ? 'null' : 'ok'; });
        if (go === null || go.isNull()) continue;
        step('name', () => { const s = nameOf(go); return s === null ? 'null' : JSON.stringify(s).slice(0, 60); });
        step('comp_tr', () => { tr = M.comp_tr.fn(r, M.comp_tr.mi); return tr.isNull() ? 'null' : 'ok'; });
        if (tr === null || tr.isNull()) continue;
        step('lossyScale', () => JSON.stringify(v3(M.tr_lossy, tr)));
        step('position', () => JSON.stringify(v3(M.tr_pos, tr)));
        step('localScale', () => JSON.stringify(v3(M.tr_lscale, tr)));
        step('enabled', () => M.r_enabled.fn(r, M.r_enabled.mi) ? 1 : 0);
        step('active', () => M.go_active.fn(go, M.go_active.mi) ? 1 : 0);
        step('bounds', () => JSON.stringify(boundsOf(r)));
        step('class', () => classNameOf(r));
        step('id', () => M.obj_id.fn(r, M.obj_id.mi));
        step('layer', () => M.go_layer.fn(go, M.go_layer.mi));
        step('frame', () => M.time_frame.fn(M.time_frame.mi));
        break;
    }
    S.stats.steps = steps;
}

// ------------------------------------------------------------------ job 1: renderers (big + everything under a tripod-like root)
function* invRenderers(thr) {
    const arr = findAll(C.Renderer);
    if (arr === null) { S.errors.push('FindObjectsOfTypeAll(Renderer) returned null'); return; }
    const n = arrLen(arr), data = arr.add(0x20);
    S.stats.renderers = n; S.stats.roots = {};
    const want = new Set(), rootNames = new Map();
    const thrSMR = S.opts.smrThr | 0;          // skinned meshes are kept from a lower size: characters are small, so a 10 m+ skin is rare
    let kept = 0;
    for (let i = 0; i < n; i++) {
        const r = data.add(8 * i).readPointer();
        try {
            if (r.isNull()) continue;
            const go = M.comp_go.fn(r, M.comp_go.mi);
            if (go.isNull()) continue;
            const tr = M.comp_tr.fn(r, M.comp_tr.mi);
            if (tr.isNull()) continue;
            const root = M.tr_root.fn(tr, M.tr_root.mi);
            const rk = root.isNull() ? '0' : root.toString();
            let rootName = rootNames.get(rk);
            if (rootName === undefined) { rootName = root.isNull() ? '' : (nameOf(root) || ''); rootNames.set(rk, rootName); }
            const tripod = TRIPOD_RE.test(rootName);
            if (!tripod) {
                if (!M.go_active.fn(go, M.go_active.mi)) continue;
                if (!M.r_enabled.fn(r, M.r_enabled.mi)) continue;
            }
            const b = boundsOf(r);
            const mx = Math.max(b.s[0], b.s[1], b.s[2]);
            if (!tripod && mx < thr) {
                if (mx < thrSMR || classNameOf(r) !== 'SkinnedMeshRenderer') continue;
            }
            const cls = classNameOf(r);
            const active = M.go_active.fn(go, M.go_active.mi) ? 1 : 0;
            const en = M.r_enabled.fn(r, M.r_enabled.mi) ? 1 : 0;
            const o = { id: M.obj_id.fn(r, M.obj_id.mi), cls, name: nameOf(go), path: pathOf(tr), root: rootName,
                        active, self: M.go_self.fn(go, M.go_self.mi) ? 1 : 0, en, tripod,
                        layer: M.go_layer.fn(go, M.go_layer.mi), pos: v3(M.tr_pos, tr), ls: v3(M.tr_lossy, tr),
                        lsc: v3(M.tr_lscale, tr), bc: b.c, bs: b.s };
            if (M.r_visible !== null) o.vis = M.r_visible.fn(r, M.r_visible.mi) ? 1 : 0;
            const mat = M.r_mat.fn(r, M.r_mat.mi);
            o.mat = mat.isNull() ? null : nameOf(mat);
            o.rp = r; o.gop = go;
            if (cls === 'SkinnedMeshRenderer') { yield* smrInfo(r, o); }
            else if (!tripod) { want.add(go.toString()); }
            if (tripod) { S.stats.roots[rootName] = (S.stats.roots[rootName] || 0) + 1; o.children = M.go_children.fn(tr, M.go_children.mi); }
            S.cache.push(o);
            kept++;
        } catch (e) {
            S.stats.err = (S.stats.err || 0) + 1;
            if (S.errors.length < 12) S.errors.push('renderer #' + i + ': ' + e);
        }
        if ((i & 255) === 255) yield;
    }
    S.stats.kept = kept;
    for (const o of S.cache) { rec('renderer', strip(o)); }
    yield;
    if (want.size > 0 && C.MeshFilter !== null) yield* meshFilters(null, want);
}

// ------------------------------------------------------------------ job 2: MeshFilters (tripod-like roots, and/or given gameObjects)
function* meshFilters(want) {
    const arr = findAll(C.MeshFilter);
    if (arr === null) return;
    const n = arrLen(arr), d = arr.add(0x20);
    S.stats.meshFilters = n;
    const byGo = {};
    for (const o of S.cache) byGo[o.gop.toString()] = o;
    let found = 0;
    for (let i = 0; i < n; i++) {
        const mf = d.add(8 * i).readPointer();
        try {
            if (mf.isNull()) continue;
            const go = M.comp_go.fn(mf, M.comp_go.mi);
            const key = go.toString();
            let o = byGo[key];
            if (o === undefined) {
                if (want !== null && !want.has(key)) continue;
                const tr = M.comp_tr.fn(mf, M.comp_tr.mi);
                if (tr.isNull()) continue;
                const root = M.tr_root.fn(tr, M.tr_root.mi);
                const rootName = root.isNull() ? '' : (nameOf(root) || '');
                if (!TRIPOD_RE.test(rootName)) continue;
                o = { id: 0, cls: 'MeshFilter', name: nameOf(go), path: pathOf(tr), root: rootName, tripod: true,
                      active: M.go_active.fn(go, M.go_active.mi) ? 1 : 0, self: M.go_self.fn(go, M.go_self.mi) ? 1 : 0,
                      en: 1, layer: M.go_layer.fn(go, M.go_layer.mi), pos: v3(M.tr_pos, tr), ls: v3(M.tr_lossy, tr),
                      lsc: v3(M.tr_lscale, tr), bc: null, bs: null, rp: null, gop: go };
                S.cache.push(o);
            }
            const mi = meshInfo(M.mf_mesh.fn(mf, M.mf_mesh.mi));
            o.mesh = mi[0]; o.verts = mi[1];
            found++;
            if (o.cls === 'MeshFilter') rec('meshfilter', strip(o));
        } catch (e) { S.stats.errMF = (S.stats.errMF || 0) + 1; if (S.errors.length < 12) S.errors.push('meshfilter #' + i + ': ' + e); }
        if ((i & 255) === 255) yield;
    }
    S.stats.meshNames = found;
    for (const o of S.cache) { if (o.mesh !== undefined) rec('mesh', { path: o.path, mesh: o.mesh, verts: o.verts }); }
}
function strip(o) {             // records go over the wire as plain data
    const out = {};
    for (const k of Object.keys(o)) { if (k !== 'rp' && k !== 'gop') out[k] = o[k]; }
    return out;
}

// ------------------------------------------------------------------ job 3: transform scale outliers
function* invScales(minScale) {
    const arr = findAll(C.Transform);
    if (arr === null) { S.errors.push('FindObjectsOfTypeAll(Transform) returned null'); return; }
    const n = arrLen(arr), data = arr.add(0x20);
    S.stats.transforms = n;
    const hist = { lt01: 0, b01_1: 0, b1_10: 0, b10_100: 0, b100_300: 0, b300_1000: 0, ge1000: 0 };
    const hits = [];
    for (let i = 0; i < n; i++) {
        const tr = data.add(8 * i).readPointer();
        try {
            if (tr.isNull()) continue;
            const s = v3(M.tr_lossy, tr);
            const mx = Math.max(s[0], s[1], s[2]), mn = Math.min(s[0], s[1], s[2]);
            if (mn < 0.01) hist.lt01++; else if (mx < 1) hist.b01_1++; else if (mx < 10) hist.b1_10++; else if (mx < 100) hist.b10_100++;
            else if (mx < 300) hist.b100_300++; else if (mx < 1000) hist.b300_1000++; else hist.ge1000++;
            if (mx >= minScale || mn < 0.001) hits.push({ mx, mn, tr, s });
        } catch (e) { S.stats.errT = (S.stats.errT || 0) + 1; }
        if ((i & 511) === 511) yield;
    }
    S.stats.scaleHist = hist; S.stats.scaleHits = hits.length;
    hits.sort((a, b) => b.mx - a.mx);
    for (let i = 0; i < hits.length && i < 250; i++) {
        const h = hits[i];
        try { rec('scale', { mx: r2(h.mx), mn: r2(h.mn), path: pathOf(h.tr), ls: h.s, lsc: v3(M.tr_lscale, h.tr), pos: v3(M.tr_pos, h.tr) }); }
        catch (e) { if (S.errors.length < 12) S.errors.push('scale hit: ' + e); }
        if ((i & 15) === 15) yield;
    }
}

// ------------------------------------------------------------------ job 4: instances of suspect classes
function* invClasses(list) {
    for (const item of list) {
        let fc = null;
        try { fc = findClass(item); } catch (e) {}
        if (fc === null) { rec('class', { cls: item.name, missing: true }); yield; continue; }
        const isComp = derivedFrom(fc.klass, C.Component), isBeh = derivedFrom(fc.klass, C.Behaviour);
        let dpSize = null;
        if (item.name === 'DecalProjector') { try { dpSize = mk(fc.klass, 'get_size', 0, 'pointer', ['pointer', 'pointer', 'pointer'], true); } catch (e) { dpSize = null; } }
        let arr = null, n = 0;
        try { arr = findAll(fc.klass); } catch (e) { S.errors.push('findAll ' + item.name + ': ' + e); }
        if (arr !== null) n = arrLen(arr);
        const out = [];
        if (arr !== null) {
            const d = arr.add(0x20);
            for (let i = 0; i < n && out.length < 300; i++) {
                const o = d.add(8 * i).readPointer();
                try {
                    const e = { id: M.obj_id.fn(o, M.obj_id.mi), name: nameOf(o) };
                    if (isComp && !o.isNull()) {
                        const go = M.comp_go.fn(o, M.comp_go.mi), tr = M.comp_tr.fn(o, M.comp_tr.mi);
                        e.active = M.go_active.fn(go, M.go_active.mi) ? 1 : 0;
                        e.path = pathOf(tr);
                        e.ls = v3(M.tr_lossy, tr); e.pos = v3(M.tr_pos, tr);
                        if (dpSize !== null) e.size = v3(dpSize, o);
                        if (isBeh) e.en = M.beh_enabled.fn(o, M.beh_enabled.mi) ? 1 : 0;
                        if (item.name === 'EldePodRiseShed') {   // 17 Dec 2026: raw state of the rise shed (offsets from build 27459165), read-only
                            const rf = x => { try { return Math.round(o.add(x).readFloat() * 1000) / 1000; } catch (er) { return null; } };
                            const rb = x => { try { return o.add(x).readU8(); } catch (er) { return null; } };
                            e.raw = { f3c4: rf(0x3c4), f3cc: rf(0x3cc), f488: rf(0x488), f48c: rf(0x48c), f640: rf(0x640), b3b0: rb(0x3b0), b3e0: rb(0x3e0), b3e1: rb(0x3e1), b64c: rb(0x64c),
                                      gx: o.add(0x1b8).readS32(), gz: o.add(0x1bc).readS32(), cap: o.add(0x3f8).readPointer().toString(), lava: o.add(0x400).readPointer().toString() };
                        }
                    }
                    out.push(e);
                } catch (err) { out.push({ err: String(err) }); if (out.length > 5 && out.filter(x => x.err).length > 5) break; }
                if ((i & 63) === 63) yield;
            }
        }
        rec('class', { cls: (fc.ns ? fc.ns + '.' : '') + item.name, n, isComp, items: out });
        yield;
    }
}

// ------------------------------------------------------------------ job 5: cameras
function* invCameras() {
    if (M.cam_all === null) return;
    const arr = M.cam_all.fn(M.cam_all.mi);
    if (arr.isNull()) return;
    S.handles.push(A.gchandle_new(arr, 0));
    const n = arrLen(arr), d = arr.add(0x20);
    S.stats.cameras = n;
    for (let i = 0; i < n; i++) {
        const cam = d.add(8 * i).readPointer();
        try {
            const go = M.comp_go.fn(cam, M.comp_go.mi), tr = M.comp_tr.fn(cam, M.comp_tr.mi);
            rec('camera', { path: pathOf(tr), active: M.go_active.fn(go, M.go_active.mi) ? 1 : 0,
                en: M.r_enabled.fn(cam, M.r_enabled.mi) ? 1 : 0, pos: v3(M.tr_pos, tr), ls: v3(M.tr_lossy, tr), fwd: v3(M.tr_fwd, tr),
                fov: Math.round(M.cam_fov.fn(cam, M.cam_fov.mi) * 10) / 10 });
        } catch (e) { if (S.errors.length < 12) S.errors.push('camera #' + i + ': ' + e); }
        yield;
    }
}

// ------------------------------------------------------------------ job 6: VFX Graph effects whose path matches
function* invVFX(regex) {
    if (C.VE === null) { S.errors.push('VisualEffect class not found'); return; }
    const arr = findAll(C.VE);
    if (arr === null) { S.errors.push('FindObjectsOfTypeAll(VisualEffect) returned null'); return; }
    const n = arrLen(arr), d = arr.add(0x20), re = new RegExp(regex, 'i');
    let total = 0;
    for (let i = 0; i < n; i++) {
        const ve = d.add(8 * i).readPointer();
        if (ve.isNull()) continue;
        try {
            const tr = M.comp_tr.fn(ve, M.comp_tr.mi);
            const path = pathOf(tr);
            if (!re.test(path)) continue;
            total++;
            const go = M.comp_go.fn(ve, M.comp_go.mi);
            const e = { id: M.obj_id.fn(ve, M.obj_id.mi), path, active: M.go_active.fn(go, M.go_active.mi) ? 1 : 0,
                        en: M.beh_enabled.fn(ve, M.beh_enabled.mi) ? 1 : 0, pos: v3(M.tr_pos, tr), ls: v3(M.tr_lossy, tr) };
            const asset = M.ve_asset === null ? NULL : M.ve_asset.fn(ve, M.ve_asset.mi);
            if (!asset.isNull()) e.asset = nameOf(asset);
            if (M.ve_pause) e.pause = M.ve_pause.fn(ve, M.ve_pause.mi) ? 1 : 0;
            if (M.ve_rate) e.rate = Math.round(M.ve_rate.fn(ve, M.ve_rate.mi) * 1000) / 1000;
            if (M.ve_alive) e.alive = M.ve_alive.fn(ve, M.ve_alive.mi);
            if (M.ve_awake) e.awake = M.ve_awake.fn(ve, M.ve_awake.mi) ? 1 : 0;
            if (M.ve_ongoing) e.ongoing = M.ve_ongoing.fn(ve, M.ve_ongoing.mi) ? 1 : 0;
            if (M.ve_culled) e.culled = M.ve_culled.fn(ve, M.ve_culled.mi) ? 1 : 0;
            if (M.ve_init) e.init = readStr(M.ve_init.fn(ve, M.ve_init.mi));
            if (A.string_new !== null) {
                for (const pn of ['MainBeamSizeMultiplier', 'MainBeamNoiseRange', 'BeamSize', 'BeamLength', 'BeamWidth', 'ImpactSize', 'ConeLength', 'Length', 'Size']) {
                    if (!M.ve_hasfloat || !M.ve_getfloat) break;
                    const ps = A.string_new(astr(pn));
                    if (M.ve_hasfloat.fn(ps, M.ve_hasfloat.mi)) e['f_' + pn] = Math.round(M.ve_getfloat.fn(ps, M.ve_getfloat.mi) * 1000) / 1000;
                }
                if (M.ve_hasvec3 && M.ve_getvec3) {
                    const ps = A.string_new(astr('TargetPoint'));
                    if (M.ve_hasvec3.fn(ps, M.ve_hasvec3.mi)) { e.v_TargetPoint = v3c(M.ve_getvec3, ve, ps); } else e.v_TargetPoint = 'n/a';
                }
            }
            e.renderers = [];
            for (const o of S.cache) if (o.gop.equals(go) && o.cls === 'VFXRenderer') e.renderers.push({ en: o.en, vis: o.vis, bs: o.bs, mat: (o.mat || '').slice(14, 62) });
            rec('vfx', e);
        } catch (err) {
            S.stats.errVFX = (S.stats.errVFX || 0) + 1;
            if (S.errors.length < 12) S.errors.push('vfx #' + i + ': ' + err);
        }
        if ((i & 15) === 15) yield;
    }
    S.stats.vfx = total;
}
function v3c(c, o, s) {              // struct return with one extra (string) argument: (retbuf, this, arg, method)
    c.fn(BUF.b12, o, s, c.mi);
    return [r2(BUF.b12.readFloat(0)), r2(BUF.b12.readFloat(4)), r2(BUF.b12.readFloat(8))];
}

// ------------------------------------------------------------------ master job
function* master() {
    const o = S.opts;
    S.stats.gcStart = gcInfo();
    if (o.stage === 'smoke') { yield* smoke(); S.stats.gcEnd = gcInfo(); return; }
    if (o.renderers) yield* invRenderers(o.thr);
    if (o.vfx) yield* invVFX(o.vfx);
    if (o.meshFilters) yield* meshFilters(null);
    if (o.classes) for (const c of o.classes) yield* invClasses([c]);
    if (o.cameras) yield* invCameras();
    if (o.scales) yield* invScales(o.minScale);
    yield;
    S.stats.gcEnd = gcInfo();
}

// ------------------------------------------------------------------ trace: sample the cached tripod renderers every N frames
function traceInit() {
    const list = [];
    for (const o of S.cache) if (o.tripod && o.rp !== null && !o.rp.isNull()) list.push({ r: o.rp, last: '', path: o.path, cls: o.cls });
    S.trace = { list, lastFrame: -1, every: Math.max(1, S.opts.traceEvery | 0), framesLeft: S.opts.traceFrames | 0, samples: 0, changes: 0 };
    S.stats.traceList = list.length;
}
function traceTick() {
    const t = S.trace;
    const frame = M.time_frame.fn(M.time_frame.mi);
    if (frame === t.lastFrame) return;                 // the hook fires several times per frame: sample once
    t.lastFrame = frame;
    if (frame % t.every !== 0) return;
    if (t.framesLeft-- <= 0) { finish('trace-done'); return; }
    const seen = []; let big = 0, dead = 0;
    for (let i = 0; i < t.list.length && i < 800; i++) {
        const it = t.list[i];
        try {
            if (M.obj_alive !== null && !M.obj_alive.fn(it.r, M.obj_alive.mi)) { if (it.last !== 'dead') { it.last = 'dead'; dead++; } continue; }
            const en = M.r_enabled.fn(it.r, M.r_enabled.mi) ? 1 : 0;
            const b = boundsOf(it.r);
            const mx = Math.max(b.s[0], b.s[1], b.s[2]);
            const key = en + '|' + b.s[0].toFixed(1) + ',' + b.s[1].toFixed(1) + ',' + b.s[2].toFixed(1);
            if (mx > 60) big++;
            if (key !== it.last) { it.last = key; seen.push([i, en, b.s, b.c]); }
        } catch (e) { it.last = 'err'; }
    }
    t.samples++; t.changes += seen.length;
    if (seen.length) rec('trace', { f: frame, n: t.list.length, big, dead, ch: seen });
}

// ------------------------------------------------------------------ experiment: switch things off/on live, by path pattern
//   mode r = Renderer.enabled on cached renderers | f = Renderer.forceRenderingOff | v = VisualEffect component enabled | s = VisualEffect Play/Stop | x = uniform localScale (value = the scale) on the renderer transform
function doExperiment(p) {
    const re = new RegExp(p.pattern, 'i'); const hits = [];
    if (p.mode === 'v' || p.mode === 's') {
        if (C.VE === null) S.errors.push('VisualEffect class missing');
        else {
            const arr = findAll(C.VE);
            const n = arr === null ? 0 : arrLen(arr), d = arr === null ? null : arr.add(0x20);
            for (let i = 0; i < n; i++) {
                const ve = d.add(8 * i).readPointer();
                if (ve.isNull()) continue;
                try {
                    const path = pathOf(M.comp_tr.fn(ve, M.comp_tr.mi));
                    if (!re.test(path)) continue;
                    if (p.mode === 'v') M.beh_set_enabled.fn(ve, p.on ? 1 : 0, M.beh_set_enabled.mi);
                    else if (p.on) M.ve_play.fn(ve, M.ve_play.mi); else M.ve_stop.fn(ve, M.ve_stop.mi);
                    hits.push(path);
                } catch (e) { S.errors.push('vfx experiment #' + i + ': ' + e); }
            }
        }
    } else {
        for (const o of S.cache) {
            if (o.rp === null || o.rp.isNull()) continue;
            // the pattern is matched against "class|path", so a test can select whole renderer classes
            if (!re.test(o.cls + '|' + o.path)) continue;
            try {
                if (p.mode === 'x') {
                    // uniform localScale = p.on on the renderer's own transform; a Vector3 argument goes by pointer in the x64 IL2CPP ABI
                    if (!M.tr_set_lscale) {
                        const mi = A.class_get_method_from_name(C.Transform, astr('set_localScale'), 1);
                        if (mi.isNull() || mi.readPointer().isNull()) throw new Error('Transform.set_localScale not found');
                        M.tr_set_lscale = { mi, fn: native(mi.readPointer(), 'void', ['pointer', 'pointer', 'pointer']) };
                    }
                    const tr = M.comp_tr.fn(o.rp, M.comp_tr.mi), was = v3(M.tr_lscale, tr);
                    const v = Memory.alloc(16); v.writeFloat(p.on); v.add(4).writeFloat(p.on); v.add(8).writeFloat(p.on);
                    M.tr_set_lscale.fn(tr, v, M.tr_set_lscale.mi);
                    hits.push(o.cls + ' ' + o.path + ' localScale ' + JSON.stringify(was) + ' -> ' + p.on);
                    continue;
                }
                if (p.mode === 'f') { if (M.r_force_off) M.r_force_off.fn(o.rp, p.on ? 1 : 0, M.r_force_off.mi); }
                else M.r_set_enabled.fn(o.rp, p.on ? 1 : 0, M.r_set_enabled.mi);
                hits.push(o.cls + ' ' + o.path);
            } catch (e) { S.errors.push('enable ' + o.path + ': ' + e); }
        }
    }
    rec('experiment', { pattern: p.pattern, mode: p.mode, on: !!p.on, hits });
}

// ------------------------------------------------------------------ scheduler + hooks
function onHook() {
    if (!S.armed || S.inTick) return;
    S.inTick = true;
    const t0 = Date.now();
    try {
        S.frames++;
        if (S.pend !== null) { const p = S.pend; S.pend = null; doExperiment(p); finish('experiment'); }
        else if (S.phase === 'trace') traceTick();
        else if (S.job !== null) {
            for (;;) {
                const r = S.job.next();
                if (r.done) { S.job = null; jobsDone(); break; }
                if (Date.now() - t0 > CHUNK_MS) break;
            }
        } else finish('done');
    } catch (e) {
        S.errors.push('tick: ' + (e && e.stack ? String(e.stack).slice(0, 700) : e));
        finish('error');
    }
    S.inTick = false;
}
function jobsDone() {
    if (S.opts !== null && (S.opts.traceFrames | 0) > 0) { S.phase = 'trace'; traceInit(); log('trace started: ' + S.trace.list.length + ' renderers'); }
    else finish('done');
}
function finish(reason) {
    S.armed = false;
    for (const l of S.listeners) { try { l.detach(); } catch (e) {} }
    S.listeners = [];
    for (const h of S.handles) { try { A.gchandle_free(h); } catch (e) {} }
    S.handles = [];
    S.phase = 'idle'; S.job = null; S.trace = null;
    S.stats.reason = reason; S.stats.recs = S.recs; S.stats.hookCalls = S.frames; S.stats.errors = S.errors;
    send({ t: 'done', stats: S.stats });
}
function attachHooks() {
    if (S.listeners.length) return;
    S.listeners.push(Interceptor.attach(M.time_dt.p, { onEnter: onHook }));
    S.listeners.push(Interceptor.attach(M.time_time.p, { onEnter: onHook }));
}

// ------------------------------------------------------------------ rpc
rpc.exports = {
    ping() {
        const out = { mod: null, base: null, size: null, exports: {}, arch: Process.arch, frida: Frida.version };
        try { const m = ga(); out.mod = m.name; out.base = m.base.toString(); out.size = m.size; } catch (e) { out.err = String(e); return out; }
        for (const n of ['il2cpp_domain_get', 'il2cpp_domain_get_assemblies', 'il2cpp_class_from_name', 'il2cpp_class_get_method_from_name',
                         'il2cpp_class_get_type', 'il2cpp_type_get_object', 'il2cpp_gchandle_new', 'il2cpp_gchandle_free', 'il2cpp_method_get_name',
                         'il2cpp_object_get_class', 'il2cpp_class_get_parent', 'il2cpp_image_get_class'])
            out.exports[n] = has(n);
        return out;
    },
    bootinfo() { if (!S.booted) return null; return { methodPtrs: S.stats.boot || null }; },
    run(opts) {
        if (S.armed || S.phase !== 'idle') return { ok: false, why: 'busy: ' + S.phase };
        let b = null;
        try { if (!S.booted) b = boot(); }
        catch (e) { S.errors.push('boot: ' + e); return { ok: false, why: 'stage=' + S.stage + ' | ' + (e && e.stack ? String(e.stack).slice(0, 900) : String(e)) }; }
        S.opts = opts; S.errors = []; S.stats = {}; S.recs = 0; S.frames = 0; S.cache = [];
        if (b !== null) { S.stats.boot = b; log('boot: ' + JSON.stringify(b)); }
        S.job = master();
        S.armed = true; S.phase = 'run';
        try { attachHooks(); } catch (e) { finish('error'); return { ok: false, why: 'attach: ' + e }; }
        return { ok: true };
    },
    enable(pattern, on, mode) {
        if (S.booted !== true) return { ok: false, why: 'not booted' };
        if (S.armed || S.phase !== 'idle' || !S.cache.length) return { ok: false, why: 'no inventory yet (run the renderers job first)' };
        S.pend = { pattern, on, mode: (mode || 'r') }; S.armed = true; S.phase = 'experiment'; S.errors = []; S.stats = {}; S.recs = 0;
        try { attachHooks(); } catch (e) { finish('error'); return { ok: false, why: 'attach: ' + e }; }
        return { ok: true };
    },
    stop() { if (S.armed || S.phase !== 'idle') finish('stopped'); return { ok: true }; },
    status() { return { phase: S.phase, armed: S.armed, booted: S.booted, recs: S.recs, errors: S.errors.slice(0, 5) }; },
};
