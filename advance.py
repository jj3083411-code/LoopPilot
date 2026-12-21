"""Read-only visual checks and one-shot transitions, no desktop I/O."""
from PIL import Image
import numpy as np

def pixels(im):
    return np.asarray(im.resize((512,778),Image.Resampling.BILINEAR).convert('RGB'),dtype=np.int16)

def detect(im):
    a=pixels(im)
    r,g,b=a.transpose(2,0,1)
    white=a.min(2)>180
    green=(g>115)&(g>r+45)&(g>b+45)
    blue=(b>150)&(b>r+80)
    gold=(r>165)&(g>75)&(g<225)&(b<86)
    red=(r>92)&(r>g+54)&(r>b+22)
    if ((a[314:495,110:398].max(2)<60).mean()>.93
        and white[68:149,108:402].mean()>.067
        and red[68:149,108:402].mean()>.04
        and gold[191:314,180:334].mean()>.37
        and green[609:667,65:235].mean()>.64
        and white[619:654,116:185].mean()>.14
        and blue[606:673,277:449].mean()>.5
        and red[622:659,295:326].mean()>.12):
        return 'reward'
    if (green[591:647,179:335].mean()>.63
        and white[602:633,199:280].mean()>.12
        and white[28:59,421:451].mean()>.2
        and blue[699:772,0:512].mean()>.49
        and red[679:735,225:285].mean()>.18
        and (b[77:125,197:249]>170).mean()>.65
        and (r[234:492,164:346]>90).mean()>.45):
        return 'home'
    return 'other'

def signature(im):
    a=pixels(im)
    return ((a[600:636,195:335].min(2)>175),a[240:485:4,170:341:4])

class Advance:
    def __init__(self):
        self.reset()
    def reset(self):
        self.phase='play'
        self.since=None
        self.ref=None
        self.sent=0
    def watch(self,im,now):
        scene=detect(im)
        if self.phase=='play':
            if scene!='reward':
                self.since=None
                return None
            if self.since is None:self.since=now
            if now-self.since>=.36:return (152,638)
        elif self.phase=='home':
            if scene!='home':
                self.since=self.ref=None
                return None
            sig=signature(im)
            if (self.ref is None or (sig[0]!=self.ref[0]).mean()>.024
                or np.abs(sig[1]-self.ref[1]).mean()>12):
                self.since=now
                self.ref=sig
            if now-self.since>=1.6 and now-self.sent>=3:return (256,618)
        return None
    def clicked(self,now):
        self.phase={'play':'home','home':'loading'}[self.phase]
        self.sent=now
        self.since=self.ref=None
