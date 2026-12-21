from PIL import ImageDraw
import sys
from loop import solve, Image
from layout import *
def block(c):return Image.new('RGB',(24,24),c)
def test():
    b=Image.new('RGB',(200,200),'#eee')
    d=ImageDraw.Draw(b)
    d.rectangle((12,12,180,180),fill='red')
    d.rectangle((47,47,158,158),fill='blue')
    s=[('new',block('blue')),('new',block('red')),('rack',block('red'))]
    assert solve(b,s)[1]==2
    assert solve(b,s,{2})[1]==1
    assert solve(b,s,{1,2}) is None
    assert solve(block('white'),s) is None
    assert solve(b,[('rack',block('gray'))]) is None
    d.rectangle((12,12,180,180),fill='white')
    d.rectangle((47,47,158,158),fill='blue')
    assert solve(b,s)[1]==0
    print("6 tests passed")
if __name__=='__main__':test()
if len(sys.argv)>1:
    im=Image.open(sys.argv[1]).convert('RGB')
    for w in (1009,720,540,400,330):
        frame=normalize(im.resize((w,round(w*H/W))))
        result=choose(frame)
        print(w,result,links(frame))
        assert result[1]==2 and links(frame)==[True,False]
    try:choose(Image.new('RGB',(W,H),'black'))
    except ValueError:pass
    else:raise AssertionError()
assert not safe(1,1) and not safe(2,2) and safe(3,2)
assert not safe(0,1) and not safe(0,1,True)
assert not safe(1,1,inflight=1) and not safe(0,1,True,1)
if len(sys.argv)>1:
    def reject(f):
        try:plan(f)
        except ValueError:return
        raise AssertionError('unsafe')
    for n in range(6):
        f=im.copy()
        for x,y in POINTS[3:3+n]:
            f.paste('yellow',(x-28,y-28,x+28,y+28))
        if n<4:
            pick,vac,_=plan(f)
            assert pick[1]==2 and sum(vac)==5-n
        else:
            reject(f)
            f.paste('deepskyblue',(206,1010,262,1066))
            if n==4:assert plan(f)[0][1]==3
            else:reject(f)
    f=im.copy();f.paste('black',(143,817,175,857));reject(f)
    f=im.copy();f.paste('red',(801,200,851,269));reject(f)
    print('Shelf and rail checks OK')
assert rank([75,25,0,20],set(),3)==0
assert rank([75,25,0,20],set(),1)==3
assert rank([75,25,0,20],{0},2)==1
assert rank([20,25,0,25],set(),3)==3
if len(sys.argv)>1:
    print('left, center, right',report(im)[:3])
    for ratio in (.2,.5,.8):
        f=im.copy()
        f.paste((0,160,255),BOARD)
        f.paste((255,40,125),(235,142,235+int(539*ratio),752))
        print(ratio,report(f)[:3],choose(f)[1])
        if ratio!=.5:assert choose(f)[1]==(0 if ratio>.5 else 2)

for free in range(6):
    for rail in range(6):
        for group in range(1,6):
            for rack in (False,True):
                if rack and group>5-free:continue
                assert safe(free,group,rack,rail)==(rail+group<5 and rail+group<free+group*rack)
print('capacity OK')
