"""python replay.py folder  (video sampled at 4fps, 001.png to 242.png)"""
from layout import *
from pathlib import Path
import sys
def frame(i):return normalize(Image.open(Path(sys.argv[1])/('%03d.png'%i)))
a=frame(1)
assert groups(a)[0]==(0,1,False)
assert [color(a,i) for i in range(3)]==[BEIGE,BLACK,BROWN]
assert plan(a)[0][1]==1
assert groups(frame(6))[1][2] and not groups(frame(6))[2][2]
assert groups(frame(37))[0][2]
assert groups(frame(66))[1][2] and not groups(frame(66))[2][2]
assert groups(frame(81))[2]==(0,2,False)
assert color(frame(37),3)==BROWN and color(frame(86),3)==BEIGE
assert settled(a,frame(4)) and not settled(a,frame(6))
accepted=[]
for i in range(1,243):
    im=frame(i)
    try:validate(im)
    except ValueError:continue
    if idle_hint(im) and rail_clear(im):
        accepted.append(i)
print('idle frames',accepted)
assert accepted==[1,2,3,4]
from loop import patch,delta
last=frame(4)
assert plan(last)[0][1:3]==plan(a)[0][1:3]
assert plan(last)[1:]==plan(a)[1:]
assert delta(patch(a,POINTS[1],18),patch(last,POINTS[1],18))<18
for i,n in [(1,0),(59,1),(6,2),(14,3),(38,4),(113,5)]:
    assert active(frame(i))==n
for i in (6,14):
    j=plan(frame(i))[0][1]
    assert j==0 and plan(frame(i))[2][j]==1
for i in (38,113):
    try:plan(frame(i))
    except Wait:pass
    else:raise AssertionError()
assert plan(frame(86))[0][1]>=3
print('concurrent OK')
