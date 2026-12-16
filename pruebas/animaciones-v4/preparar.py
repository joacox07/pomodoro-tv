from pathlib import Path
from PIL import Image, ImageDraw
from os import environ
import numpy as np

root=Path(__file__).resolve().parent
images=Path(environ.get('POMODORO_IMAGENES', '/home/hermes/.codex/generated_images/01a251d9-528c-7b33-9645-4241308b909e'))
sources={'mate':('ec557f9d-14b3-48e9-9478-81c1c1036f24',3),
         'gestos':('c1fb473d-79b3-4096-87ce-c75f3c785cb5',3),
         'estirar':('2a90a13b-7c27-40d8-b820-42c79135ed16',3)}
for kind,(key,cols) in sources.items():
    img=Image.open(images/f'exec-{key}.png').convert('RGBA')
    solid=np.asarray(img.getchannel('A'))>200
    def gap(projection,target):
        return min(range(target-38,target+39),key=lambda n:(projection[n],abs(n-target)))
    xs=[0]+[gap(solid.sum(axis=0),img.width*i//cols) for i in range(1,cols)]+[img.width]
    ys=[0,gap(solid.sum(axis=1),img.height//2),img.height]
    sprite_sheet=Image.new('RGBA',(120*6,120))
    poses=[]
    for y0,y1 in zip(ys,ys[1:]):
        for i,(x0,x1) in enumerate(zip(xs,xs[1:])):
            sprite=img.crop((x0,y0,x1,y1))
            alpha=sprite.getchannel('A').point(lambda a:255 if a>200 else 0)
            box=alpha.getbbox()
            sprite=sprite.crop(box)
            sprite.putalpha(alpha.crop(box))
            poses.append((sprite,x0+box[0],i))
    ratio=76/max(p.height for p,_,_ in poses[:3])
    for frame,(sprite,left,col) in enumerate(poses):
        width,height=round(sprite.width*ratio),round(sprite.height*ratio)
        if kind=='mate':
            center=round(img.width*[.165,.498,.832][col])
            offset=round(60-(center-left)*ratio)
        else:
            offset=(120-width)//2
        sprite=sprite.resize((width,height),Image.Resampling.BOX)
        alpha=sprite.getchannel('A').point(lambda a:255 if a>160 else 0)
        sprite=sprite.convert('RGB').quantize(colors=44,dither=Image.Dither.NONE).convert('RGBA')
        sprite.putalpha(alpha)
        sprite_sheet.paste(sprite,(frame*120+max(0,offset),119-height))
    sprite_sheet.save(root/f'{kind}.png',optimize=True)

source=Image.open(root/'../../samsung-tv/assets/sprites/presentes.png').convert('RGBA')
laptop=source.crop((384,0,480,96))
mask=Image.new('1',(96,96))
ImageDraw.Draw(mask).polygon([(38,69),(76,69),(77,72),(73,90),(73,92),(36,94),(19,94),(19,90),(34,90)],fill=1)
obj=Image.new('RGBA',(96,96))
obj.paste(laptop,mask=mask)
obj.save(root/'notebook.png')
