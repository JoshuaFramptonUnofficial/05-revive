"""Runtime inspector driver -- EXPERIMENT TOOL for the running game (never part of the mod; see tools/runtime-inspector/README.md).

  insp.py selftest                 toolchain check on a throwaway Python process (no game involved)
  insp.py serve                    stay attached to the game and execute command files dropped in ./cmd/*.cmd
  insp.py oneshot <stage>          attach, run one job, write results, detach

Command-file syntax (one line per file, files run in name order):
  ping
  run stage=smoke
  run stage=full thr=50 scales=1 mesh=1 classes=default cameras=1 trace=0 every=6
  prof 30                        time every Update/LateUpdate in the game for 30 s (profiler.js), top 45 by total time
  enable <regex on "<class>|<path>"> <0|1> [r|f|v|s]   r Renderer.enabled, f forceRenderingOff (1 = hide), v VisualEffect component, s VisualEffect Play/Stop
  status
  stop
  quit

Commands and results live under scratch/runtime-inspector/ (git-ignored): cmd/*.cmd in, then out/<command-name>.jsonl (raw records),
out/<command-name>.summary.txt (short tables), out/<command-name>-tripods.txt (every renderer under a tripod-like root).
"""
import datetime, glob, json, os, re, subprocess, sys, time, traceback

HERE = os.path.dirname(os.path.abspath(__file__))
# overrides exist only so the command loop can be tested against a stand-in process
WORK = os.path.normpath(os.path.join(HERE, '..', '..', 'scratch', 'runtime-inspector'))
OUT, CMD = os.path.join(WORK, 'out'), os.path.join(WORK, 'cmd')
GAME_RE = re.compile(os.environ.get('INSP_GAME_RE', r'War of the Worlds'), re.I)
DEFAULT_CLASSES = [
    {'img': 'cs', 'ns': '', 'name': 'EldePodRiseShed'}, {'img': 'cs', 'ns': '', 'name': 'EldePodHeadSurface'},
    {'img': 'cs', 'ns': '', 'name': 'UberPodSwitcher'}, {'img': 'cs', 'ns': '', 'name': 'UberpodHeadForcer'},
    {'img': 'cs', 'ns': '', 'name': 'Legacy2005Restoration'}, {'img': 'cs', 'ns': '', 'name': 'Legacy2005ProbeAppearance'},
    {'img': 'cs', 'ns': '', 'name': 'TripodRiseManager'}, {'img': 'cs', 'ns': '', 'name': 'TripodRiseNetSync'},
    {'img': 'cs', 'ns': '', 'name': 'RisingSequenceSync'}, {'img': 'cs', 'ns': '', 'name': 'WotWClientSpare25'},
    {'img': 'cs', 'ns': '', 'name': 'ProbeSnakeAgent'}, {'img': 'cs', 'ns': '', 'name': 'ProbeLogic'},
    {'img': 'cs', 'ns': '', 'name': 'LevelProbeHead'}, {'img': 'cs', 'ns': '', 'name': 'ProbeSnakeRigBinder'},
    {'img': 'cs', 'ns': '', 'name': 'EldePodHitProxy'}, {'img': 'cs', 'ns': '', 'name': 'TripodAIController'},
    {'img': 'cs', 'ns': '', 'name': 'TripodPlayerController'}, {'img': 'cs', 'ns': '', 'name': 'TripodModRegistry'},
    {'img': 'hdrp', 'ns': '', 'name': 'DecalProjector'},
]


def find_game(dev):
    if os.environ.get('INSP_GAME_PID'):          # stand-in process for testing the command loop
        pid = int(os.environ['INSP_GAME_PID'])
        return (pid, 'pid-override') if any(p.pid == pid for p in dev.enumerate_processes()) else (None, None)
    for p in dev.enumerate_processes():
        if GAME_RE.search(p.name):
            return p.pid, p.name
    return None, None


class Session:
    def __init__(self, dev):
        self.dev, self.session, self.script, self.pid, self.prof = dev, None, None, None, None
        self.coll = {'recs': [], 'logs': [], 'done': None}

    def alive(self):
        if self.pid is None:
            return False
        return any(p.pid == self.pid for p in self.dev.enumerate_processes())

    def ensure(self):
        if self.script is not None and not self.alive():
            self.detach()
        if self.script is not None:
            return True
        pid, name = find_game(self.dev)
        if pid is None:
            return False
        self.session = self.dev.attach(pid)
        self.session.on('detached', lambda *a: print('session detached', a, flush=True))
        self.script = self.session.create_script(open(AGENT, encoding='utf-8').read())
        self.script.on('message', self.on_message)
        self.script.load()
        self.pid = pid
        print(f'attached to {name} pid {pid}', flush=True)
        return True

    def detach(self):
        try:
            self.prof.exports_sync.stop()
        except Exception:
            pass        # not running / not loaded: nothing to detach
        for obj in (self.prof, self.script, self.session):
            try:
                if obj is not None:
                    obj.unload() if obj is not self.session else obj.detach()
            except Exception:
                pass
        self.prof = self.script = self.session = self.pid = None

    def on_message(self, message, data):
        if message.get('type') == 'send':
            p = message.get('payload', {})
            t = p.get('t')
            if t == 'rec':
                self.coll['recs'].append(p)
            elif t == 'done':
                self.coll['done'] = p.get('stats', {})
            else:
                self.coll['logs'].append(p.get('m'))
        else:
            self.coll['logs'].append('FRIDA: ' + json.dumps(message)[:400])

    def wait_done(self, timeout):
        t0 = time.time()
        while self.coll['done'] is None and time.time() - t0 < timeout:
            time.sleep(0.05)
        return self.coll['done']


AGENT = os.environ.get('INSP_AGENT', os.path.join(HERE, 'agent.js'))


def parse_run(tokens):
    o = {'stage': 'full', 'thr': 50, 'scales': 0, 'mesh': 1, 'classes': [], 'cameras': 1, 'trace': 0, 'every': 6}
    for t in tokens:
        if '=' not in t:
            continue
        k, v = t.split('=', 1)
        if k == 'stage':
            o[k] = v
        elif k == 'vfx':
            o[k] = v
        elif k == 'classes':
            o[k] = DEFAULT_CLASSES if v == 'default' else (json.loads(v) if v else [])
        elif k in ('thr', 'trace', 'every'):
            o[k] = float(v) if k == 'thr' else int(v)
        elif k in ('scales', 'mesh', 'cameras', 'renderers'):
            o[k] = int(v)
    return {'stage': o['stage'], 'thr': o['thr'], 'smrThr': 10, 'renderers': 1, 'meshFilters': o['mesh'], 'classes': o['classes'],
            'cameras': o['cameras'], 'scales': o['scales'], 'minScale': 450, 'traceFrames': o['trace'], 'traceEvery': o['every'], 'vfx': o.get('vfx', '')}


def mx(r):
    b = r.get('bs') or []
    return max([x or 0 for x in b] or [0])


def fmtv(v):
    if v is None:
        return '-'
    if isinstance(v, (int, float)):
        return str(v)
    return 'x'.join(str(x) for x in v)


def summarize(recs, stats):
    L = []
    mesh = {}
    for p in recs:
        if p['kind'] == 'mesh':
            mesh[p['r']['path']] = (p['r']['mesh'], p['r']['verts'])
    rs = [dict(p['r']) for p in recs if p['kind'] in ('renderer', 'meshfilter')]
    for r in rs:
        if 'mesh' not in r and r['path'] in mesh:
            r['mesh'], r['verts'] = mesh[r['path']]
    big = sorted([r for r in rs if not r.get('tripod')], key=lambda r: -mx(r))
    trip = sorted([r for r in rs if r.get('tripod')], key=lambda r: (r['root'], r['path']))
    L.append(f"reason={stats.get('reason')} hookCalls={stats.get('hookCalls')} renderers={stats.get('renderers')} kept={stats.get('kept')} "
             f"transforms={stats.get('transforms')} meshFilters={stats.get('meshFilters')} cameras={stats.get('cameras')}")
    if 'scaleHist' in stats:
        L.append('scale histogram: ' + json.dumps(stats['scaleHist']))
    if stats.get('gcStart') is not None:
        L.append('gc (collector): ' + json.dumps(stats['gcStart']) + '  -> at end: ' + json.dumps(stats.get('gcEnd')))
    L.append('')
    L.append(f'A. renderers outside tripod roots with bounds >= threshold ({len(big)}), largest first:')
    for r in big[:45]:
        L.append(f"  size={fmtv(r['bs']):>22} c={fmtv(r['bc']):>22} vis={r.get('vis', '-')} {r['cls'][:22]:<22} mesh={str(r.get('mesh'))[:34]:<34} v={r.get('verts', '-')} ls={fmtv(r.get('ls'))} {r['path'][:110]}")
    L.append('')
    L.append(f'B. renderers under tripod-like roots ({len(trip)}); roots={json.dumps(stats.get("roots"))}')
    for r in trip:
        flag = ('A' if r.get('active') else 'a') + ('S' if r.get('self') else 's') + ('E' if r.get('en') else 'e') + ('V' if r.get('vis') else 'v')
        L.append(f"  {flag} size={fmtv(r['bs']):>22} ls={fmtv(r.get('ls')):>18} {r['cls'][:18]:<18} mesh={str(r.get('mesh'))[:30]:<30} bones={r.get('bones', '-')} "
                 f"boneScale={fmtv(r.get('boneScale'))} rootBone={r.get('rootBone', '-')}@{fmtv(r.get('rootBoneLs'))} {r['path'][:120]}")
    sc = [p['r'] for p in recs if p['kind'] == 'scale']
    if sc or 'scaleHist' in stats:
        L.append('')
        L.append(f'C. transform scale outliers ({stats.get("scaleHits")} hits, top {min(len(sc), 30)} shown; cut = max>=450 or min<0.001):')
        for r in sc[:30]:
            L.append(f"  lossy={fmtv(r['ls']):>22} local={fmtv(r['lsc']):>22} pos={fmtv(r['pos']):>22} {r['path'][:120]}")
    cl = [p['r'] for p in recs if p['kind'] == 'class']
    if cl:
        L.append('')
        L.append('D. instances of suspect classes:')
        for r in cl:
            if r.get('missing'):
                L.append(f"  {r['cls']}: CLASS NOT FOUND")
                continue
            L.append(f"  {r['cls']}: {r['n']} instance(s)")
            for it in r['items'][:10]:
                L.append('      ' + json.dumps(it)[:230])
    cams = [p['r'] for p in recs if p['kind'] == 'camera']
    if cams:
        L.append('')
        L.append('E. cameras (Camera.allCameras):')
        for r in cams:
            L.append(f"  active={r['active']} en={r['en']} pos={fmtv(r['pos'])} fwd={fmtv(r.get('fwd'))} fov={r['fov']} {r['path'][:120]}")
    import math
    for ci, cam in enumerate([c for c in cams if c['active'] and c['en'] and c.get('fwd')]):
        cx, cy, cz = cam['pos']
        fx, fy, fz = cam['fwd']
        fl = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        fx, fy, fz = fx / fl, fy / fl, fz / fl
        rows = []
        for r in rs:
            if not r['active'] or not r['en'] or not r.get('bc'):
                continue
            dx, dy, dz = (r['bc'][0] - cx, r['bc'][1] - cy, r['bc'][2] - cz)
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            radius = mx(r) / 2.0
            ang = math.degrees(2 * math.atan2(radius, max(d, 0.01)))            # angular size of the bounds
            if d > radius * 1.05:
                dot = (dx * fx + dy * fy + dz * fz) / d
                inside = math.degrees(math.acos(max(-1.0, min(1.0, dot)))) < cam['fov'] / 2.0 + ang / 2.0
            else:
                inside = True                                                   # camera is inside the bounds
            rows.append((d, ang, inside, r))
        rows.sort(key=lambda t: (not t[2], -t[1]))
        L.append('')
        L.append(f"F{ci}. what active camera '{cam['path'][:70]}' can see (kept renderers, by angular size of bounds; 'out' = outside the view cone):")
        for d, ang, inflag, r in rows[:18]:
            L.append(f"  {'IN ' if inflag else 'out'} dist={d:8.0f} m  ang={ang:6.1f} deg  size={fmtv(r['bs']):>22} vis={r.get('vis', '-')} {r['cls'][:18]:<18} {r['path'][:100]}")
    tr = [p['r'] for p in recs if p['kind'] == 'trace']
    if tr:
        L.append('')
        L.append(f'F. trace: {len(tr)} samples with changes (frame, index into the tripod list, enabled, bounds size, center):')
        for r in tr[-25:]:
            L.append(f"  f={r['f']} n={r['n']} big={r['big']} dead={r['dead']} ch={json.dumps(r['ch'])[:300]}")
    ex = [p['r'] for p in recs if p['kind'] == 'experiment']
    vf = [p['r'] for p in recs if p['kind'] == 'vfx']
    if vf or 'vfx' in stats:
        L.append('')
        L.append(f"G. VFX Graph effects ({stats.get('vfx')} matched):")
        for r in vf[:40]:
            rd = r.get('renderers') or []
            L.append(f"  A{r['active']} E{r['en']} pause={r.get('pause')} rate={r.get('rate')} alive={r.get('alive')} awake={r.get('awake')} ongoing={r.get('ongoing')} culled={r.get('culled')} "
                     f"asset={r.get('asset')} init={r.get('init')} ls={fmtv(r.get('ls'))} pos={fmtv(r.get('pos'))} {r['path'][:60]}")
            L.append(f"       floats: " + ' '.join(f"{k[2:]}={v}" for k, v in r.items() if k.startswith('f_')) + f" | TargetPoint={r.get('v_TargetPoint')}")
            for x in rd[:3]:
                L.append(f"       renderer en={x['en']} vis={x['vis']} size={fmtv(x['bs'])} mat={x['mat']}")
    for r in ex:
        L.append('')
        L.append(f"EXPERIMENT mode={r.get('mode')} set on={r['on']} on {len(r['hits'])} object(s) matching /{r['pattern']}/")
        for h in r['hits'][:40]:
            L.append('   ' + h[:150])
    if 'steps' in stats:
        L.append('')
        L.append('SMOKE steps: ' + json.dumps(stats['steps'])[:1500])
    if stats.get('errors'):
        L.append('')
        L.append('ERRORS:')
        for e in stats['errors'][:12]:
            L.append('  ' + str(e)[:600])
    return '\n'.join(L), trip


def save(name, sess):
    recs, stats = sess.coll['recs'], sess.coll['done'] or {}
    with open(os.path.join(OUT, name + '.jsonl'), 'w', encoding='utf-8') as f:
        for p in recs:
            f.write(json.dumps(p, ensure_ascii=False) + '\n')
        f.write(json.dumps({'t': 'done', 'stats': stats}) + '\n')
    try:
        text, trip = summarize(recs, stats) if stats else ('NO DONE MESSAGE. logs:\n' + '\n'.join(sess.coll['logs'][:20]), [])
    except Exception:                 # a summary bug must not cost the attached session (and its renderer cache)
        text, trip = 'SUMMARY FAILED (raw records are in the .jsonl):\n' + traceback.format_exc(), []
    with open(os.path.join(OUT, name + '.summary.txt'), 'w', encoding='utf-8') as f:
        f.write(text + '\n')
        f.write('\nLOGS:\n' + '\n'.join(sess.coll['logs'][:40]) + '\n')
    if trip:
        with open(os.path.join(OUT, name + '-tripods.txt'), 'w', encoding='utf-8') as f:
            for r in trip:
                f.write(json.dumps(r, ensure_ascii=False) + '\n')
    return text


def handle(spec, name, sess):
    toks = spec.split()
    if not toks:
        return
    cmd = toks[0]
    if cmd == 'quit':
        sess.detach()
        raise SystemExit(0)
    if not sess.ensure():
        with open(os.path.join(OUT, name + '.summary.txt'), 'w', encoding='utf-8') as f:
            f.write('game process not found\n')
        return
    ex = sess.script.exports_sync
    sess.coll = {'recs': [], 'logs': [], 'done': None}
    if cmd == 'ping':
        info = ex.ping()
        with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8') as f:
            json.dump(info, f, indent=1)
        print(name, 'ping:', json.dumps(info)[:600], flush=True)
    elif cmd == 'run':
        opts = parse_run(toks[1:])
        r = ex.run(opts)
        if not r.get('ok'):
            with open(os.path.join(OUT, name + '.summary.txt'), 'w', encoding='utf-8') as f:
                f.write('run refused: ' + json.dumps(r) + '\n')
            return
        timeout = 60 + (opts['traceFrames'] * 0.05) + (300 if opts['scales'] else 0)
        if sess.wait_done(timeout) is None:
            ex.stop()
            sess.wait_done(10)
        save(name, sess)
    elif cmd == 'enable':
        mode = toks[3] if len(toks) > 3 else 'r'
        r = ex.enable(toks[1], float(toks[2]) if mode == 'x' else int(toks[2]), mode)
        if not r.get('ok'):
            with open(os.path.join(OUT, name + '.summary.txt'), 'w', encoding='utf-8') as f:
                f.write('enable refused: ' + json.dumps(r) + '\n')
            return
        sess.wait_done(20)
        save(name, sess)
    elif cmd == 'prof':
        secs = float(toks[1]) if len(toks) > 1 else 30.0
        if sess.prof is None:
            sess.prof = sess.session.create_script(open(os.path.join(HERE, 'profiler.js'), encoding='utf-8').read())
            sess.prof.on('message', lambda m, d: sess.coll['logs'].append('PROFILER: ' + json.dumps(m)[:400]))
            sess.prof.load()
        lst = json.load(open(os.path.join(HERE, 'update-methods.json')))
        r = sess.prof.exports_sync.start(lst)
        lines = [f'prof {secs:g} s: start={json.dumps(r)}']
        if r.get('ok'):
            time.sleep(secs)
            res = sess.prof.exports_sync.stop()
            with open(os.path.join(OUT, name + '-prof.json'), 'w', encoding='utf-8') as f:
                json.dump({'start': r, 'result': res}, f, indent=1)
            lines.append(f"hooked methods {r.get('hooked')}, failed {r.get('failed')}; calls {res.get('hookedCalls')}, hooked time {res.get('totalMs', 0) / 1000:.1f} s in {secs:g} s wall")
            lines.append(f"{'total_ms':>10} {'calls':>7} {'avg_us':>9} {'max_ms':>8}  method")
            for row in (res.get('rows') or [])[:45]:
                lines.append(f"{row['ms']:10.1f} {row['calls']:7d} {row['ms'] * 1000 / row['calls']:9.1f} {row['maxMs']:8.1f}  {row['n']}" + (f"  (+{row['dup'] - 1} folded names)" if row.get('dup', 1) > 1 else ''))
        with open(os.path.join(OUT, name + '-prof.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
    elif cmd == 'status':
        st = ex.status()
        with open(os.path.join(OUT, name + '.json'), 'w', encoding='utf-8') as f:
            json.dump(st, f, indent=1)
    elif cmd == 'stop':
        ex.stop()


def serve():
    global OUT, CMD
    OUT, CMD = os.environ.get('INSP_OUT', OUT), os.environ.get('INSP_CMD', CMD)
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CMD, exist_ok=True)
    dev = frida.get_local_device()
    sess = Session(dev)
    print('serve: watching', CMD, flush=True)
    while True:
        try:
            if sess.script is not None and not sess.alive():
                print('game process gone', flush=True)
                sess.detach()
        except Exception as e:
            print('alive check:', e, flush=True)
        files = sorted(glob.glob(os.path.join(CMD, '*.cmd')))
        if not files:
            time.sleep(0.2)
            continue
        f = files[0]
        spec = open(f, encoding='utf-8').read().strip()
        os.remove(f)
        name = os.path.basename(f)[:-4]
        print(datetime.datetime.now().strftime('%H:%M:%S'), 'cmd', name, spec[:120], flush=True)
        try:
            handle(spec, name, sess)
        except SystemExit:
            break
        except Exception:
            with open(os.path.join(OUT, name + '.summary.txt'), 'a', encoding='utf-8') as fo:
                fo.write('\nDRIVER EXCEPTION:\n' + traceback.format_exc())
            try:
                sess.detach()
            except Exception:
                pass
            sess = Session(dev)
        print(datetime.datetime.now().strftime('%H:%M:%S'), 'done', name, flush=True)


def selftest():
    # the venv's python.exe is only a launcher (its child is the real interpreter): start the dummy with the real one
    dummy_exe = getattr(sys, '_base_executable', None) or sys.executable
    p = subprocess.Popen([dummy_exe, os.path.join(HERE, 'dummy.py')])
    try:
        time.sleep(1.0)
        dev = frida.get_local_device()
        session = dev.attach(p.pid)
        msgs = []
        script = session.create_script(r"""
            const k32 = Process.getModuleByName('kernel32.dll');
            const p = k32.findExportByName('GetTickCount64');
            let f, opt;
            try { f = new NativeFunction(p, 'uint64', [], 'default', { scheduling: 'exclusive', exceptions: 'steal' }); opt = 'steal'; }
            catch (e) { f = new NativeFunction(p, 'uint64', []); opt = 'fallback'; }
            globalThis.hits = 0;
            const l = Interceptor.attach(k32.findExportByName('Sleep'), { onEnter() { globalThis.hits++; } });
            rpc.exports = { ping() { return { mod: k32.name, base: k32.base.toString(), arch: Process.arch, frida: Frida.version, tick: f().toString(), opt, hits: globalThis.hits }; },
                            unhook() { l.detach(); return globalThis.hits; } };
        """)
        script.on('message', lambda m, d: msgs.append(m))
        script.load()
        ex = script.exports_sync
        a = ex.ping()
        time.sleep(0.5)
        b = ex.ping()
        c = ex.unhook()
        print('selftest:', json.dumps(a)[:400])
        print('hook hits grew while attached:', b['hits'] > a['hits'], b['hits'], '| after detach:', c, '| messages:', msgs[:2])
        session.detach()
        print('SELFTEST OK')
    finally:
        p.terminate()


if __name__ == '__main__':
    import frida
    if sys.argv[1:] == ['selftest']:
        selftest()
    elif sys.argv[1:] == ['serve']:
        serve()
    elif len(sys.argv) == 3 and sys.argv[1] == 'oneshot':
        os.makedirs(OUT, exist_ok=True)
        sess = Session(frida.get_local_device())
        name = datetime.datetime.now().strftime('%H%M%S-') + sys.argv[2]
        handle('run stage=' + sys.argv[2], name, sess)
        print(open(os.path.join(OUT, name + '.summary.txt'), encoding='utf-8').read()[:6000])
        sess.detach()
    else:
        print(__doc__)
