// Update / LateUpdate method profiler -- EXPERIMENT TOOL, not part of the mod. Second Frida script in the same session.
// Hooks the method pointers the driver lists (from the game's IL2CPP metadata) and times every call on the calling thread
// with a C callback (about 0.1 us per call), so the game's own timing is barely disturbed.
// rpc: start(list)  list = [{n: 'image|Ns.Class.Method', p: 'rva hex', dup: n}]   -> {ok, hooked, failed, failures}
//      stop()       detaches and returns the inclusive time per method address since start.

'use strict';

const NMAX = 6000;
const S = { cm: null, listeners: [], names: [], running: false, qpf: 0, buf: null };

function build() {
    const k32 = Process.getModuleByName('kernel32.dll');
    const qpc = k32.findExportByName('QueryPerformanceCounter'), qpf = k32.findExportByName('QueryPerformanceFrequency');
    const freqBuf = Memory.alloc(8);
    new NativeFunction(qpf, 'int', ['pointer'])(freqBuf);          // BOOL QueryPerformanceFrequency(out ticks per second)
    S.qpf = Number(freqBuf.readU64());
    // tables live in JS-allocated memory (kept alive by S.buf) and are linked into the module as extern symbols
    S.buf = { tot: Memory.alloc(8 * NMAX), cnt: Memory.alloc(8 * NMAX), mx: Memory.alloc(8 * NMAX), st: Memory.alloc(8 * NMAX) };
    S.cm = new CModule(`
#include <gum/guminterceptor.h>
extern unsigned long long tot[], cnt[], mx[], st[];
extern void QueryPerformanceCounter (long long * v);
void on_enter (GumInvocationContext * ic) {
  unsigned long long i = (unsigned long long) gum_invocation_context_get_listener_function_data (ic);
  long long t; QueryPerformanceCounter (&t); st[i] = (unsigned long long) t;
}
void on_leave (GumInvocationContext * ic) {
  unsigned long long i = (unsigned long long) gum_invocation_context_get_listener_function_data (ic);
  long long t; unsigned long long d; QueryPerformanceCounter (&t);
  d = (unsigned long long) t - st[i]; tot[i] += d; cnt[i]++; if (d > mx[i]) mx[i] = d;
}
`, { QueryPerformanceCounter: qpc, tot: S.buf.tot, cnt: S.buf.cnt, mx: S.buf.mx, st: S.buf.st });
}
function reset() {
    const zeros = new Uint8Array(8 * NMAX);
    for (const sym of ['tot', 'cnt', 'mx', 'st']) S.buf[sym].writeByteArray(zeros);
}

rpc.exports = {
    start(list) {
        if (S.running) return { ok: false, why: 'already running' };
        try { if (S.cm === null) build(); }
        catch (e) { return { ok: false, why: 'cmodule: ' + e }; }
        reset(); S.names = list; const failed = []; let ok = 0;
        const base = Process.getModuleByName('GameAssembly.dll').base;
        for (let i = 0; i < list.length && i < NMAX; i++) {
            try {
                S.listeners.push(Interceptor.attach(base.add(ptr(list[i].p)), { onEnter: S.cm.on_enter, onLeave: S.cm.on_leave }, ptr(i)));
                ok++;
            } catch (e) { failed.push(list[i].n + ': ' + String(e).slice(0, 90)); }
        }
        S.running = true;
        return { ok: true, hooked: ok, failed: failed.length, failures: failed.slice(0, 8), qpf: S.qpf };
    },
    stop() {
        if (!S.running) return { ok: false, why: 'not running' };
        for (const l of S.listeners) { try { l.detach(); } catch (e) {} }
        S.listeners = []; S.running = false;
        const rows = []; let calls = 0, total = 0;
        for (let i = 0; i < S.names.length && i < NMAX; i++) {
            const c = Number(S.buf.cnt.add(8 * i).readU64());
            if (c === 0) continue;
            const t = Number(S.buf.tot.add(8 * i).readU64()), m = Number(S.buf.mx.add(8 * i).readU64());
            calls += c; total += t;
            rows.push({ n: S.names[i].n, dup: S.names[i].dup || 1, calls: c, ms: t * 1000 / S.qpf, maxMs: m * 1000 / S.qpf });
        }
        rows.sort((a, b) => b.ms - a.ms);
        return { ok: true, hookedCalls: calls, totalMs: total * 1000 / S.qpf, rows };
    },
};
