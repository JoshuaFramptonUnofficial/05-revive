"""Decode AudioClips by name and print length, size and a sample hash. Usage: clipinfo.py BUNDLE_OR_ASSETS "name1|name2". Run from the project root."""
import sys, hashlib, UnityPy
def info(path, names):
    env=UnityPy.load(path)
    for o in env.objects:
        if o.type.name=='AudioClip' and o.peek_name() in names:
            c=o.read()
            try:
                samples=c.samples; data=b''.join(samples.values()); h=hashlib.sha1(data).hexdigest()[:12]; n=len(data)
            except Exception as e: h='?'+str(e)[:40]; n=0
            print(path.split('/')[-1], o.path_id, c.m_Name, 'len=%.3f'%c.m_Length, 'freq',c.m_Frequency,'ch',c.m_Channels,'size',c.m_Resource.m_Size,'wav',n,h)
info(sys.argv[1], set(sys.argv[2].split('|')))
