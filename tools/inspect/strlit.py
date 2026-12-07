import sys,struct,re; sys.path.insert(0,'tools')
from il2cpp108 import meta,pe,u,q,off,hdr
o0,s0,c0=hdr[0][1:]; o1,s1,c1=hdr[1][1:]
N=s0//4
offs=struct.unpack_from('<%dI'%N,meta,o0)
def lit(i):
    a=offs[i]; b=offs[i+1] if i+1<N else s1
    return meta[o1+a:o1+b].decode('utf8','replace')
if __name__=='__main__':
    for i in (0,1,2,3,1000): print(i,repr(lit(i)[:80]))
    t=sys.argv[1] if len(sys.argv)>1 else 'No available entrance'
    for i in range(N):
        if t in lit(i): print('index',i,repr(lit(i)[:200]))
