import rescue as R
import layout as L
from PIL import Image
from pathlib import Path
import sys
def frame(i):return L.normalize(Image.open(Path(sys.argv[1])/('%03d.png'%i)))
def fill(n=5,base=6):
    im=frame(base)
    for i in range(n):
        x=L.POINTS[3+i][0]
        im.paste(frame(37).crop((191,962,277,1086)),(x-43,962))
    return im
m=R.Monitor()
im=fill()
print(R.inspect(im),R.options(im,*R.inspect(im)))
assert m.check(fill(3),0)[0]=='normal'
assert m.check(im,.1)[0]=='wait'
act,info=m.check(im,.2)
assert act=='fire' and m.arrivals==2
m.sent(.2,info[3],info[4],info[2])
assert m.check(im,.8)[0]=='wait'
try:m.check(im,2)
except RuntimeError:pass
else:raise AssertionError()
for i in (38,113):
    a=fill(5,i)
    assert not R.options(a,*R.inspect(a))
a=fill(4)
assert R.options(a,*R.inspect(a))
assert R.remaining(frame(85),0)==11
assert R.remaining(frame(86),1)==35
assert R.remaining(frame(110),0)==0
assert R.links(frame(86),[True]*5)[0]
assert R.options(frame(86),1,[1,1,1,1,0])
for i in (229,237):
    try:R.inspect(frame(i))
    except ValueError:continue
    raise AssertionError()
print('OK')
