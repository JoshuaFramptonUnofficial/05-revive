"""Export probe textures from the mod and donor into one comparison image, scratch/probe_textures.png. Run from the project root."""
import UnityPy
from PIL import Image, ImageDraw
def grab(files,name,minw=0):
    env=UnityPy.load(*files); best=None
    for o in env.objects:
        if o.type.name=='Texture2D':
            t=o.read()
            if t.m_Name==name and t.m_Width>=minw: best=t; break
    return best.image.convert('RGB')
D=__import__('os').environ.get('WOTW_DONOR_DATA', 'donor/War of the Worlds_Data')
mod=['release-2.0.0/source-bundle-1.3.1.bundle']
don=[D+f for f in ('globalgamemanagers','globalgamemanagers.assets','sharedassets0.assets','level0')]
items=[('MOD  Clock1_a (lens) 1024',grab(mod,'Clock1_a')),('2005  Clock1_a (lens) 2048',grab(don,'Clock1_a')),('MOD  CameraTexture (Body base map) 512',grab(mod,'CameraTexture'))]
S=512; W=S*3+40; img=Image.new('RGB',(W,S+50),(25,25,25)); d=ImageDraw.Draw(img)
for i,(lab,im) in enumerate(items):
    print(lab, im.size)
    img.paste(im.resize((S,S),Image.NEAREST),(10+i*(S+10),40)); d.text((14+i*(S+10),12),lab+f'  ({im.size[0]}px, shown at {S}px)',fill=(255,255,255))
img.save('scratch/probe_textures.png'); print('saved')
