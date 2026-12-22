"""Rack-only emergency path. Never adds bobbins from the queue."""
from pathlib import Path
import numpy as np
import layout as L

def glyph(im,i):
    x=L.POINTS[L.NCOL+i][0]
    p=np.asarray(im.crop((x-32,974,x+32,1008))).min(2)>200
    return p[1:33].reshape(16,2,32,2).mean((1,3)).astype('f')

def remaining(im,i):
    g=glyph(im,i)
    if not 26<g.sum()<230:return -1
    ref=AMOUNTS
    ds=np.abs(ref-g).mean((1,2))
    j=ds.argmin()
    if ds[j]>.072 or np.partition(ds,1)[1]-ds[j]<.022:return None
    return int(NUMS[j])

def inspect(im):
    L.validate(im)
    live=L.active(im)
    slots=L.slots13(im)[L.NCOL:]
    mask=tuple(not L.empty(p) for _,p in slots)
    return live,mask

def links(im,mask):
    out=[]
    for i in range(4):
        x=(L.POINTS[L.NCOL+i][0]+L.POINTS[L.NCOL+i+1][0])//2
        a=np.asarray(im.crop((x-8,1005,x+8,1018)),dtype=int)
        out.append(mask[i] and mask[i+1] and (np.max(abs(a-[65,57,62]),2)>21).mean()>.30)
    return out

def options(im,live,mask):
    if live>=4 or sum(mask)<4:return []
    rates=L.report(im)[L.NCOL:]
    counts=[remaining(im,i) if m else -1 for i,m in enumerate(mask)]
    rods=links(im,mask)
    candidates=[]
    if mask and all((not m) or L.NCOL+j in L.BLOCKED for j,m in enumerate(mask)):
        # Self-recovery: loop-blocking every rack slot left nothing
        # to fire and the board stagnated. Release the best rack slot.
        rates0=L.report(im)[L.NCOL:]
        occ=[j for j,m in enumerate(mask) if m]
        if occ:L.BLOCKED.discard(L.NCOL+max(occ,key=lambda j:rates0[j] or 0))
    for j,occupied in enumerate(mask):
        if not occupied:continue
        # Loop-blocked rack slots stay blocked on the emergency path
        # too; bypassing BLOCKED here was the level-30 loop.
        if L.NCOL+j in L.BLOCKED:continue
        l=r=j
        while l and rods[l-1]:l-=1
        while r<4 and rods[r]:r+=1
        if live+r-l+1>4:continue
        if any(c in (-1,0) for c in counts[l:r+1]):continue
        rate=rates[j] or 0
        # A dry launch is only useful to make immediate room for an inbound bobbin.
        if not rate and not (sum(mask)==5 and live>0):continue
        c=counts[j]
        score=(rate>0,rate/(c if c else 35),rate,-(r-l))
        candidates.append((score,j,c,rate,l,r))
    return candidates

class Monitor:
    def __init__(self):
        self.last=None
        self.pending=None
        self.next=0
        self.arrivals=0
        self.dry=0
    def sent(self,stamp,mask,live,rate):
        self.pending=(stamp,mask,live)
        self.next=stamp+.35
        self.dry=0 if rate else self.dry+1
        self.last=None
    def check(self,im,stamp):
        live,mask=inspect(im)
        old=self.last
        self.last=(stamp,mask,live,im)
        if old and sum(mask)>sum(old[1]):self.arrivals+=sum(mask)-sum(old[1])
        if self.pending:
            t,m,n=self.pending
            if sum(mask)<sum(m) or live>n:self.pending=None
            elif stamp-t>1.6:
                # Click may not have registered (or bobbin returned
                # instantly). The old code raised here but never
                # cleared pending, so every later check raised again
                # and the emergency path held forever (stagnation,
                # level 30, 2026-12-23). Clear and retry instead.
                self.pending=None;self.next=stamp+.2;return 'wait',None
            else:return 'wait',None
        if stamp<self.next:return 'wait',None
        if sum(mask)<4:return 'normal',None
        if not old or stamp-old[0]>2.5 or old[1:3]!=(mask,live):return 'wait',None
        if live>=4:return 'wait',None
        for _,j,c,rate,l,r in sorted(options(im,live,mask),reverse=True):
            if not rate and self.dry>=1:return 'wait',None
            x=L.POINTS[L.NCOL+l][0];y=L.POINTS[L.NCOL+r][0]
            box=(x-32,972,y+32,1070)
            if np.abs(np.asarray(im.crop(box),int)-np.asarray(old[3].crop(box),int)).mean()>12:continue
            return 'fire',(j,c,rate,mask,live,l,r)
        return 'wait',None

with np.load(Path(__file__).with_name('amounts.npz'),allow_pickle=False) as data:
    NUMS,AMOUNTS=data['nums'],data['amounts']
