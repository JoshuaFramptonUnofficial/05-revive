"""List MonoBehaviour script class names in a bundle."""
import sys, UnityPy
from collections import Counter
env=UnityPy.load(sys.argv[1]); c=Counter()
for o in env.objects:
    if o.type.name=='MonoScript':
        s=o.read(); c[(s.m_AssemblyName,s.m_ClassName)]+=1
for (a,n),k in sorted(c.items()): print(a,n)
