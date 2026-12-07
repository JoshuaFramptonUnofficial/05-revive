"""Encode an audio file (OGG/WAV/MP3/FLAC...) into the FSB5 (Vorbis) blob that Unity stores in a bundle's .resource stream
for an AudioClip, so build_201.py can append it and repoint a clip (same method as fix 2, but for our own audio).

How (29 Nov 2026, pass 3): Unity encodes audio with its own command-line tool FSBTool64.exe (shipped with the editor in
Editor/Data/Tools/FSBTool/x64, together with libvorbis/libogg). We call that tool directly, so no Unity project, AssetBundle
build or editor launch is needed and the output is the exact format Unity writes (FSB5 v1, one subsound, mode 15 = Vorbis,
vorbis-setup CRC chunk + seek table; checked against the mod's own clips and decoded with fmod_toolkit, corr 0.9986 vs source).
The tool is only read (run from the install folder; cache and output go to a temp dir). ffmpeg (imageio-ffmpeg in tools/venv)
pre-processes the input to 16-bit PCM WAV: optional lead silence, gain, peak normalisation, channel count, sample rate.

Library use (from build_201.py):
    from make_fsb5 import make_fsb5, fsb5_info
    data, info = make_fsb5('extra-assets/04_Rising_Old.ogg', quality=70, lead_silence=0.0)
    # info = {'channels': 2, 'frequency': 48000, 'samples': 6875125, 'length': 143.2317..., 'size': len(data)}
CLI:
    tools/venv/Scripts/python.exe -I tools/build/make_fsb5.py IN OUT.fsb [--quality 50] [--lead-silence S] [--gain-db G]
                                                             [--peak-db P] [--channels 1|2] [--rate HZ] [--check]
Quality: FSBTool -q 0..100 (Unity's import slider). 50 ~ 69 kbps per channel (= the mod's median clip), 70 ~ 87, 100 ~ 185.
Override the tool location with env FSBTOOL=path/to/FSBTool64.exe. Requires Windows (the tool is a Windows exe)."""
import os, sys, glob, json, struct, shutil, tempfile, subprocess, re

UNITY_HUB = os.environ.get('WOTW_UNITY_HUB', 'C:/Program Files/Unity/Hub/Editor')
FSB5_FREQ = {1: 8000, 2: 11000, 3: 11025, 4: 16000, 5: 22050, 6: 24000, 7: 32000, 8: 44100, 9: 48000, 10: 96000}

def find_fsbtool():
    p = os.environ.get('FSBTOOL')
    if p and os.path.isfile(p): return p
    cands = sorted(glob.glob(f'{UNITY_HUB}/*/Editor/Data/Tools/FSBTool/x64/FSBTool64.exe'))
    pref = [c for c in cands if '/6000.6.0f1/' in c.replace('\\', '/')]   # the mod's Unity version first
    if pref or cands: return (pref or cands)[0]
    raise FileNotFoundError('FSBTool64.exe not found; install Unity 6000.6.0f1 or set FSBTOOL')

def find_ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def fsb5_info(data):
    """Parse an FSB5 (single subsound) header: channels, frequency, sample count, length in seconds, codec mode."""
    assert data[:4] == b'FSB5', data[:4]
    ver, nsub, shsize, nmsize, dsize, mode = struct.unpack_from('<IIIIII', data, 4)
    hdr = 60 if ver == 1 else 64
    assert nsub == 1 and nmsize == 0, (nsub, nmsize)
    assert hdr + shsize + dsize == len(data), (hdr, shsize, dsize, len(data))
    v = struct.unpack_from('<Q', data, hdr)[0]
    freq = FSB5_FREQ[(v >> 1) & 0xF]; ch = 2 if (v >> 5) & 1 else 1
    ns = v >> 34
    pos = hdr + 8
    more = v & 1
    while more:   # extra chunks: type 1 = channel count, 2 = frequency override (11 = vorbis CRC, 3 = loop, ...)
        c = struct.unpack_from('<I', data, pos)[0]; more = c & 1; size = (c >> 1) & 0xFFFFFF; typ = c >> 25
        body = data[pos + 4:pos + 4 + size]
        if typ == 1: ch = body[0]
        elif typ == 2: freq = struct.unpack_from('<I', body)[0]
        pos += 4 + size
    return {'channels': ch, 'frequency': freq, 'samples': ns, 'length': ns / freq, 'mode': mode, 'size': len(data)}

def _peak_db(ff, path):
    r = subprocess.run([ff, '-hide_banner', '-nostats', '-i', path, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True)
    m = re.search(r'max_volume:\s*(-?[\d.]+) dB', r.stderr)
    return float(m.group(1)) if m else 0.0

def make_fsb5(src, quality=50, lead_silence=0.0, gain_db=0.0, peak_db=None, channels=None, rate=None, check=False, keep_wav=None, limit_db=None):
    """Return (fsb5_bytes, info). lead_silence: seconds of silence prepended; gain_db: fixed gain; peak_db: normalise the
    peak to this level (after gain is ignored if peak_db is set); channels/rate: resample/downmix (None = keep the source's)."""
    ff = find_ffmpeg(); tool = find_fsbtool()
    tmp = tempfile.mkdtemp(prefix='fsb5_')
    try:
        wav = os.path.join(tmp, 'in.wav'); out = os.path.join(tmp, 'out.fsb'); cache = os.path.join(tmp, 'cache'); os.mkdir(cache)
        af = []
        if peak_db is not None: gain_db = peak_db - _peak_db(ff, src)
        if gain_db: af.append(f'volume={gain_db:.3f}dB')
        if limit_db is not None: af.append(f'alimiter=limit={10**(limit_db/20):.4f}:attack=5:release=50:level=0')   # peak ceiling after the gain
        if lead_silence: af.append(f'adelay={int(round(lead_silence * 1000))}:all=1')
        cmd = [ff, '-v', 'error', '-y', '-i', src]
        if af: cmd += ['-af', ','.join(af)]
        if channels: cmd += ['-ac', str(channels)]
        if rate: cmd += ['-ar', str(rate)]
        cmd += ['-c:a', 'pcm_s16le', wav]
        subprocess.run(cmd, check=True)
        if keep_wav: shutil.copy(wav, keep_wav)
        r = subprocess.run([tool, '-i', wav, '-o', out, '-l', os.path.dirname(tool), '-h', cache, '-c', 'vorbis', '-q', str(int(quality))],
                           capture_output=True, text=True, cwd=tmp)
        if r.returncode or not os.path.isfile(out): raise RuntimeError(f'FSBTool failed: {r.stdout} {r.stderr}')
        data = open(out, 'rb').read()
        info = fsb5_info(data)
        assert info['mode'] == 15, info   # 15 = FMOD_SOUND_FORMAT_VORBIS, as every Vorbis clip in the mod
        if check:
            import fmod_toolkit
            pcm = list(fmod_toolkit.raw_to_wav(data, 'x', info['channels'], info['frequency']).values())[0]
            n = (len(pcm) - 44) // (2 * info['channels'])
            assert abs(n - info['samples']) <= 1, (n, info['samples'])
            info['decoded_samples'] = n
        return data, info
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--quality', type=int, default=50); ap.add_argument('--lead-silence', type=float, default=0.0)
    ap.add_argument('--gain-db', type=float, default=0.0); ap.add_argument('--peak-db', type=float, default=None)
    ap.add_argument('--channels', type=int, default=None); ap.add_argument('--rate', type=int, default=None)
    ap.add_argument('--check', action='store_true', help='decode the result with fmod_toolkit and compare the sample count')
    a = ap.parse_args()
    data, info = make_fsb5(a.src, a.quality, a.lead_silence, a.gain_db, a.peak_db, a.channels, a.rate, a.check)
    open(a.out, 'wb').write(data)
    print(json.dumps(info))
