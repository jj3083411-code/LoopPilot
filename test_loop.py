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
assert safe(1,1) and safe(4,4) and not safe(4,5) and not safe(2,3)
assert not safe(0,1) and safe(0,1,True)
assert safe(2,1,inflight=1)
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
assert rank([75,25,0,20],set(),3)==3
assert rank([75,25,0,20],set(),1)==3
assert rank([75,25,0,20],{3},2)==0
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
                assert safe(free,group,rack,rail)==(rail+group<=4 and rail+group<=free+group*rack)
print('capacity OK')

# --- LoopDetector: progress-gated, both firing paths feed it ---
def _feed(det,shots):
    out=None
    for s in shots:
        out=det.observe(*s) or out
    return out
V=(False,False,True,True,True);F=(10,20,30)
# Normal rack draining: same pick, board area falling -> no detection
d=LoopDetector();assert _feed(d,[(3,0.50-0.01*i,V,2,F,(20-i,0,0,0,0)) for i in range(8)]) is None
# No-op click: identical state 3x -> detected on the 3rd, pick blocked
d=LoopDetector();assert d.observe(1,0.5,V,0,F) is None and d.observe(1,0.5,V,0,F) is None
hit=d.observe(1,0.5,V,0,F);assert hit and hit[0]==1 and 1 in BLOCKED,hit
# Two-pick rack cycle, no progress -> detected within 6 shots
d=LoopDetector();hit=_feed(d,[(3+i%2,0.5,(False,False,True,True,True) if i%2 else (True,False,True,True,True),2,F,(9,9,0,0,0)) for i in range(6)])
assert hit,hit
# Five-pick rotation, no progress -> detected within 10 shots
d=LoopDetector();hit=_feed(d,[(i%5,0.5,V,2,F) for i in range(10)]);assert hit,hit
# Front row advancing (queue progression), board flat -> no detection
d=LoopDetector();assert _feed(d,[(0,0.5,(True,)*5,1,(i,20,30)) for i in range(8)]) is None
# Rack amounts draining even if area reads flat -> no detection
d=LoopDetector();assert _feed(d,[(3,0.5,V,2,F,(30-3*i,0,0,0,0)) for i in range(8)]) is None
# Blocked pick stays blocked on area noise; unblocks only after
# real peeling (>3%) and at least 20 shots
d=LoopDetector();_feed(d,[(1,0.5,V,0,F)]*3);assert 1 in BLOCKED
d.observe(2,0.48,V,0,F);assert 1 in BLOCKED
for i in range(20):d.observe(2,0.46-0.001*i,V,0,(10+i,20,30))
assert 1 not in BLOCKED
print('loop detector OK')

# --- Reflection gate (0.84): every restart must analyse + adapt ---
# Start.cmd runs this file before every launch: the reflection test
# must NOT overwrite the real adaptation state (it reset attempt5 to
# the test values on every restart until 0.86). Back up and restore.
import layout as _L, pathlib as _pl
_state_file=_pl.Path('reflection-state.json')
_state_backup=_state_file.read_bytes() if _state_file.exists() else None
_adapt_backup=dict(_L.ADAPT)
_L.ADAPT.update({'attempt':0,'peel_margin':15,'free_reserve':2,'penalties':{}})
hist=[('01:46:00','通常',5,28,2,2,210)]*6+[('01:46:10','通常',4,19,3,2,300)]*4
diag,action=_L.reflect('停滞エスカレーション: 同じ発射#5',hist)
assert '#5' in diag and 'ペナルティ' in action, (diag,action)
assert _L.ADAPT['penalties'].get('210',0)>=15 and _L.ADAPT['peel_margin']<15
diag2,action2=_L.reflect('ゲームオーバー（待機満タン帰還）',hist)
assert '満タン' in diag2 and _L.ADAPT['free_reserve']==3, (diag2,action2)
# Saturated knobs still change something
_L.ADAPT.update({'peel_margin':0,'free_reserve':3,'penalties':{'210':45}})
d3,a3=_L.reflect('停滞エスカレーション',hist)
assert _L.ADAPT['peel_margin']!=0 or 'サイクル' in a3, a3
print('reflection gate OK')

# --- Reflection gate token (0.86): no restart path bypasses it ---
assert _L.reflection_token_fresh(1000,1100)
assert not _L.reflection_token_fresh(0,1100)
assert not _L.reflection_token_fresh(1000,2000)  # stale token re-reflects
assert _L.adapt_changed({'peel_margin':15,'free_reserve':2,'penalties':{}},
                        {'peel_margin':10,'free_reserve':2,'penalties':{}})
assert not _L.adapt_changed({'peel_margin':15,'free_reserve':2,'penalties':{}},
                            {'peel_margin':15,'free_reserve':2,'penalties':{}})
_src=open('loop.py',encoding='utf-8').read()
# retry tap, game-over X, home re-entry, gear-quit restart: all gated
assert _src.count('require_reflection(')>=5, _src.count('require_reflection(')
assert 'gameover_at' not in _src  # 30s reflection skip removed
assert 'restarts=0' not in _src.replace('restarts=0;save_attempt','') or 'gate' in _src
print('reflection token gate OK')

# Restore real adaptation state overwritten by the reflection test
_L.ADAPT.clear();_L.ADAPT.update(_adapt_backup)
if _state_backup is None:
    _state_file.unlink(missing_ok=True)
else:
    _state_file.write_bytes(_state_backup)
print('reflection state preserved OK')

# --- Retire confirmation dialog (0.87): gear-quit must be confirmable ---
from advance import detect as _detect
from PIL import ImageDraw as _Draw
_dlg=Image.new('RGB',(1009,1536),(20,20,30));_dr=_Draw.Draw(_dlg)
_dr.rectangle((80,200,930,380),fill=(0,80,255))      # blue header
_dr.rectangle((80,400,930,780),fill=(255,250,240))   # white card
_dr.rectangle((180,800,830,980),fill=(230,30,30))    # red やめる button
assert _detect(_dlg)=='retire', _detect(_dlg)
assert _detect(Image.new('RGB',(1009,1536),(20,20,30)))!='retire'
print('retire dialog OK')
# --- Light playable ad (0.88) ---
_ad=Image.new('RGB',(1009,1536),(238,224,204));_dr=_Draw.Draw(_ad)
for _x in (200,400,600,800):
    for _y in (700,900,1100):_dr.ellipse((_x-60,_y-60,_x+60,_y+60),fill=(230,60,40))
assert _detect(_ad)=='adlight', _detect(_ad)
print('adlight OK')

# --- Hard update gate (0.90): reflection without update NEVER restarts ---
assert _L.update_gate_allows('','0.90')
assert not _L.update_gate_allows('0.90','0.90')   # same version: absolutely blocked
assert not _L.update_gate_allows('0.90','0.89')   # downgrade: blocked
assert _L.update_gate_allows('0.89','0.90')       # updated past reflection: allowed
assert _L.update_gate_allows('0.90','0.91')
_src2=open('loop.py',encoding='utf-8').read()
assert "gate['pending_version']=VERSION" in _src2
assert 'UPDATE GATE' in _src2
# reflect_and_adapt must not issue a token directly anymore
assert "gate['token_at']=time.time();gate['token_reason']=reason" not in _src2
print('hard update gate OK')

# --- Game-over blue-dialog variant (0.91): level33 03:08 missed ---
_go=Image.new('RGB',(1009,1536),(20,20,30));_dr=_Draw.Draw(_go)
_dr.rectangle((80,200,930,380),fill=(0,80,255))      # blue header
_dr.rectangle((80,400,930,780),fill=(255,250,240))   # white card
_dr.rectangle((180,800,830,980),fill=(40,200,60))    # green continue 900
_dr.ellipse((860,210,960,310),fill=(230,30,30))      # red X top-right
assert _detect(_go)=='gameover', _detect(_go)
print('gameover blue variant OK')

# --- Low-match rack wait (0.93): level33 game-over reflection ---
assert _L.low_match_wait([11,2,19-8],[0,7],3,2,3)
assert not _L.low_match_wait([20],[0],3,2,3)
assert not _L.low_match_wait([11],[20],3,2,3)
assert not _L.low_match_wait([11],[0],5,2,3)
assert not _L.low_match_wait([11],[0],3,0,3)
print('low-match wait OK')

# --- Retry blue-dialog variant (0.94): level34 misread as gameover ---
_rt=Image.new('RGB',(1009,1536),(20,20,30));_dr=_Draw.Draw(_rt)
_dr.rectangle((80,200,930,380),fill=(0,80,255))
_dr.rectangle((80,400,930,780),fill=(255,250,240))
_dr.ellipse((350,500,660,760),fill=(230,30,30))      # broken heart
_dr.rectangle((180,800,830,980),fill=(40,200,60))
_dr.ellipse((860,210,960,310),fill=(230,30,30))
assert _detect(_rt)=='retry', _detect(_rt)
print('retry blue variant OK')

# --- No-lives dialog (0.95): never tap refill 900 ---
_nl=Image.new('RGB',(1009,1536),(20,20,30));_dr=_Draw.Draw(_nl)
_dr.rectangle((80,200,930,380),fill=(0,80,255))
_dr.rectangle((80,400,930,780),fill=(255,250,240))
_dr.ellipse((380,460,630,700),fill=(230,30,30))
_dr.rectangle((180,800,830,950),fill=(40,200,60))    # refill 900
_dr.rectangle((180,980,830,1130),fill=(0,140,255))   # free life +1
assert _detect(_nl)=='nolife', _detect(_nl)
print('nolife dialog OK')
