"""disfull + string-literal annotation. usage: dis_s.py Class.Method ... (OWN env as disfull)"""
import sys,os,re,struct; sys.path.insert(0,'tools'); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import disfull as D, dis108 as d
from il2cpp108 import pe,q,off
from strlit import lit
def ann(lines):
    out=[]
    for s in lines:
        m=re.match(r'([0-9a-f]+): (\w+) (.*?)(   ;.*)?$',s)
        mm=re.search(r'\[rip \+ 0x([0-9a-f]+)\]',s)
        if m and mm:
            # need instruction size: find next line address
            pass
        out.append(s)
    # second pass with sizes
    res=[]
    for i,s in enumerate(out):
        mm=re.search(r'\[rip \+ 0x([0-9a-f]+)\]',s)
        if mm and i+1<len(out):
            a=int(s.split(':')[0],16); nxt=int(out[i+1].split(':')[0],16)
            t=nxt+int(mm.group(1),16)
            try:
                v=q(pe,off(t))
                if v&1 and (v>>29)&7==4 and v<(1<<32):
                    s+='   ; "%s"'%lit((v>>1)&0x0fffffff)[:120].replace('\n','\n')
            except Exception: pass
        res.append(s)
    return res
if __name__=='__main__':
    own=os.environ.get('OWN','').split(',') if os.environ.get('OWN') else None
    for spec in sys.argv[1:]:
        for a,n in d.find(spec):
            print('====',spec,hex(a)); print('\n'.join(ann(D.full(a,own))))
