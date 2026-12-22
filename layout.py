from PIL import Image
import numpy as np

W,H=1009,1536
BOARD=(235,142,774,752)
FRONT={3:(374,504,635),4:(305,432,559,686)}
RACK=(234,342,450,558,667)
NCOL=3
BLOCKED=set()
LAST_RATES=[]
# --- Reflection adaptation (0.84) -------------------------------------
# User rule (2026-12-23): restarting is fine, but restarting WITHOUT
# analysing the failure and updating the next attempt is not. Every
# restart / game-over must call reflect() first; it diagnoses from the
# actual firing history, changes at least one strategy knob, persists
# it to reflection-state.json, and plan() below actually uses the
# knobs, so the next attempt plays differently -- not the same loop.
import json as _json
ADAPT={'attempt':0,'peel_margin':15,'free_reserve':2,'penalties':{}}
try:
    _saved=_json.loads((__import__('pathlib').Path(__file__).with_name('reflection-state.json')).read_text(encoding='utf-8'))
    if isinstance(_saved,dict):ADAPT.update({k:_saved[k] for k in ADAPT if k in _saved})
except Exception:pass
def _save_adapt():
    # Must raise on failure: a reflection that was not persisted must
    # block the restart, not silently pass the gate (0.86).
    (__import__('pathlib').Path(__file__).with_name('reflection-state.json')).write_text(_json.dumps(ADAPT,ensure_ascii=False),encoding='utf-8')
def reflection_token_fresh(token_at,now,ttl=600):
    return bool(token_at) and 0<=now-token_at<=ttl
def _vt(v):
    try:return tuple(int(x) for x in str(v).split('.'))
    except Exception:return ()
def update_gate_allows(pending_version,current_version):
    # Hard update gate (0.90, user rule 2026-12-23: 絶対やめさせろ).
    # A reflection alone NEVER authorises a restart: the pending
    # reflection must be followed by an actual version update.
    # Same version -> restart is absolutely blocked.
    if not pending_version:return True
    return _vt(current_version)>_vt(pending_version)
def adapt_changed(before,after):
    keys=('peel_margin','free_reserve','penalties')
    return any(before.get(k)!=after.get(k) for k in keys)
def reflect(reason,hist):
    """Analyse the failed attempt and adapt strategy. hist entries:
    (time,kind,pick1based,rate,free,live[,colour]). Returns
    (diagnosis, countermeasure). Always changes >=1 knob."""
    from collections import Counter
    ADAPT['attempt']=int(ADAPT.get('attempt',0))+1
    recent=list(hist)[-20:]
    picks=Counter(x[2] for x in recent)
    dom,domn=picks.most_common(1)[0] if picks else (None,0)
    rack_n=sum(1 for x in recent if x[2]>NCOL)
    rates=[x[3] for x in recent if isinstance(x[3],(int,float))]
    avg=sum(rates)/len(rates) if rates else 0
    minfree=min((x[4] for x in recent),default=5)
    colours=[x[6] for x in recent if len(x)>6 and x[6] is not None and x[2]==dom]
    dom_colour=Counter(colours).most_common(1)[0][0] if colours else None
    changes=[]
    if 'ゲームオーバー' in reason or '満タン' in reason or minfree<=0:
        diag=f'待機満タン帰還。直近{len(recent)}手で空き最小{minfree}、最頻発射#{dom}が{domn}回、平均一致{avg:.0f}%。空きが少ないのに消費できない発射を続けた。'
        if ADAPT['free_reserve']<3:
            ADAPT['free_reserve']+=1;changes.append(f"空き確保しきい値 free_reserve->{ADAPT['free_reserve']}（空き{ADAPT['free_reserve']}以下で消費できる待機がなければ帰還待ち）")
    elif dom is not None and dom>NCOL and domn>=3:
        diag=f'待機#{dom}を{domn}回繰り返し発射しても盤面が進まなかった（平均一致{avg:.0f}%）。一致率が高く読めても外周の輪郭に阻まれ実際は回収できていない色を撃ち続けた。'
        if dom_colour is not None:
            key=str(dom_colour);old=int(ADAPT['penalties'].get(key,0))
            ADAPT['penalties'][key]=min(45,old+20)
            if ADAPT['penalties'][key]!=old:changes.append(f'色{key}の優先度ペナルティ {old}->{ADAPT["penalties"][key]}点（次回は同色の待機を後回し）')
        if ADAPT['peel_margin']>0:
            ADAPT['peel_margin']=max(0,ADAPT['peel_margin']-5);changes.append(f"外周剥がし優先 peel_margin->{ADAPT['peel_margin']}（先頭で輪郭を剥がす発射を早める）")
    elif '候補なし' in reason:
        diag=f'安全に出せる候補なしで詰み。直近{len(recent)}手、最頻#{dom}が{domn}回。後列連結・空き不足で打てる手が尽きた。'
        if ADAPT['peel_margin']>0:
            ADAPT['peel_margin']=max(0,ADAPT['peel_margin']-5);changes.append(f"peel_margin->{ADAPT['peel_margin']}（序盤から外周を剥がして詰みを避ける）")
        if ADAPT['free_reserve']<3:
            ADAPT['free_reserve']+=1;changes.append(f"free_reserve->{ADAPT['free_reserve']}")
    else:
        diag=f'停滞。直近{len(recent)}手（待機発射{rack_n}手）、最頻#{dom}が{domn}回、平均一致{avg:.0f}%、空き最小{minfree}。同じ手の繰り返しで盤面変化がなかった。'
        if dom_colour is not None:
            key=str(dom_colour);old=int(ADAPT['penalties'].get(key,0))
            ADAPT['penalties'][key]=min(45,old+15)
            if ADAPT['penalties'][key]!=old:changes.append(f'色{key}のペナルティ {old}->{ADAPT["penalties"][key]}点')
        if ADAPT['peel_margin']>0:
            ADAPT['peel_margin']=max(0,ADAPT['peel_margin']-5);changes.append(f"peel_margin->{ADAPT['peel_margin']}")
    if not changes:
        # Knobs saturated: cycle peel margin back up so the next
        # attempt still differs from the failed one.
        ADAPT['peel_margin']=15 if ADAPT['peel_margin']==0 else 0
        changes.append(f"戦略サイクル peel_margin->{ADAPT['peel_margin']}（飽和したため方針を切り替え）")
    _save_adapt()
    return diag,'；'.join(changes)+f"（試行{ADAPT['attempt']}回目の適応、reflection-state.jsonに保存済み）"

POINTS=[(x,1145) for x in FRONT[3]]+[(x,1038) for x in RACK]
def set_columns(n):
    global NCOL,POINTS
    NCOL=n;POINTS=[(x,1145) for x in FRONT[n]]+[(x,1038) for x in RACK]
def phone(w,h):
    return w>=300 and h>0 and abs(w/h-9/16)<.016

def project(w,h,a,b):
    if not phone(w,h):return a*w/W,b*h/H
    return (323+(a-504.5)*.777)*w/647, (.775*min(b,1145)-8+.81*max(0,min(b,1260)-1145)+.63*max(0,b-1260))*h/1150

def screen(frame,a,b):
    x,y,r,d=frame
    u,v=project(r-x,d-y,a,b)
    return x+round(u),y+round(v)

def normalize(im):
    if phone(*im.size):
        mesh=[]
        for t,b in [(0,1145),(1145,1260),(1260,H)]:
            l,u=project(*im.size,0,t)
            r,v=project(*im.size,W,b)
            mesh.append(((0,t,W,b),(l,u,l,v,r,v,r,u)))
        return im.convert('RGB').transform((W,H),Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)
    if abs(im.width/im.height-W/H)>.023 or im.width<300:
        raise ValueError('画像と同じ縦横比でゲーム部分を指定してください')
    return im.resize((W,H),Image.Resampling.BILINEAR).convert('RGB')
def bright(im,box):
    return (np.asarray(im.crop(box)).min(axis=2)>185).mean()
def validate(im):
    if bright(im,(708,1385,755,1436))<.10:
        raise ValueError('歯車・追加枠が見つかりません。配置を確認')
    if np.asarray(im.crop((270,31,720,42)))[:,:,0].mean()<55:raise ValueError('上レールが見つかりません')
def slots13(im):
    from loop import patch,mask,hsv
    detect_columns(im)
    return [('new' if i<NCOL else 'rack',patch(im,p,31)) for i,p in enumerate(POINTS)]
def links(im):
    a=np.asarray(im,dtype=np.int16)
    xs=[(FRONT[NCOL][i]+FRONT[NCOL][i+1])//2 for i in range(NCOL-1)]
    return [bool((abs(a[1162:1174,x-13:x+13]-[67,59,64]).max(2)>25).mean()>.36) for x in xs]

def groups(im):
    a=np.asarray(im,dtype=np.int16)
    rods=links(im)
    # Rear tether: a thick rod in the front bobbin's colour runs from
    # its base down to the rear row. Sample the gap band just below
    # the front bases (above the rear tops): an untethered column
    # shows only base-edge leak (saturated fraction <=0.16 on the
    # level 27/28/30 screens), a tethered one >=0.32. The old
    # midpoint test sampled the rear bobbins themselves and marked
    # every front bobbin back-linked.
    back=[]
    # Diagonal-rod test (level 30, 2026-12-23): the old gap-band test
    # read dark~0.30 for ALL THREE front bobbins (base shadow plus the
    # two rods converging under the white centre), so every front
    # bobbin was marked back-linked and the fallback kept firing the
    # rear-tethered right black bobbin (#3) in a loop. A rear rod
    # leaves the front disc diagonally: sample both diagonal points
    # beside the base and count pixels matching the front colour.
    # On that screen: left black right-point 0.83 / left 0.17, white
    # centre 0.30/0.35, right black left-point 1.00 / right 0.00.
    # Band test (level 30, 2026-12-23): rear rods pass through the
    # gap band y1214-1232 under the front base. The old diagonal
    # points (cx+-55,y1195) hit the neighbouring column's rods and
    # base shadows: centre black (rear-tethered) read False while
    # right black (free) read True, so the unusable centre bobbin
    # was selected repeatedly. In the band, tethered centre dark
    # fraction is 0.63 vs 0.22 for free neighbours.
    for i,cx in enumerate(FRONT[NCOL]):
        k=color(im,i)
        p=a[1214:1232,cx-34:cx+34]
        if k==BLACK:score=(p.max(2)<55).mean()
        elif k==WHITE:score=(p.min(2)>165).mean()
        elif k is not None and k>255:score=((p.max(2)-p.min(2))>55).mean()
        elif k is not None:
            from loop import hsv
            h=hsv(Image.fromarray(p.astype(np.uint8)))[...,0].astype(np.int16)
            d=np.abs(h-k);score=(((d<=16)|(d>=240))&(p.max(2)-p.min(2)>55)).mean()
        else:score=0
        back.append(bool(score>.40))
    out=[]
    for j in range(NCOL):
        l=r=j
        while l and rods[l-1]:l-=1
        while r<NCOL-1 and rods[r]:r+=1
        out.append((l,r,any(back[l:r+1])))
    return out

def meter(im,dx=0,dy=0):
    a=np.asarray(im.crop((143+dx,817+dy,211+dx,857+dy))).min(2)
    return (a>170).reshape(10,4,17,4).mean((1,3))
REF=np.array([[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], [0.0, 0.0625, 0.5, 0.5, 0.5, 0.3125, 0.0, 0.0, 0.0, 0.0625, 0.9375, 0.3125, 0.1875, 0.5, 0.5, 0.5, 0.3125], [0.0, 0.5, 1.0, 1.0, 1.0, 0.6875, 0.0, 0.0, 0.0, 0.5, 0.875, 0.0, 0.5, 1.0, 1.0, 1.0, 0.5625], [0.0, 0.5, 1.0, 0.0625, 0.0, 0.0, 0.0, 0.0, 0.0625, 0.9375, 0.4375, 0.0, 0.625, 1.0, 0.0, 0.0, 0.0], [0.0, 0.5, 1.0, 1.0, 0.9375, 0.375, 0.0, 0.0, 0.5, 0.9375, 0.0625, 0.0, 0.75, 1.0, 1.0, 0.875, 0.1875], [0.0, 0.125, 0.25, 0.4375, 1.0, 0.9375, 0.0, 0.0, 0.875, 0.5, 0.0, 0.0, 0.1875, 0.25, 0.5625, 1.0, 0.75], [0.0, 0.125, 0.0, 0.0625, 1.0, 1.0, 0.0, 0.375, 0.9375, 0.0625, 0.0, 0.0, 0.125, 0.0, 0.25, 1.0, 0.75], [0.0, 0.75, 1.0, 1.0, 1.0, 0.5625, 0.0, 0.875, 0.625, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0, 0.3125], [0.0, 0.1875, 0.375, 0.4375, 0.1875, 0.0, 0.125, 0.9375, 0.125, 0.0, 0.0, 0.0, 0.25, 0.4375, 0.4375, 0.1875, 0.0], [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]])
def idle_hint(im):
    # Only accept a close match to the submitted idle display, never infer spare shelf capacity from it.
    d=abs(meter(im)-REF)
    return d[:,:8].mean()<.10 and d[:,8:].mean()<.11

def empty(img):
    # An empty rack slot is a uniform grey box (mean~64, std~8.5).
    # Black/blue bobbins are darker but far less uniform (std>=16);
    # the old mean<82 test read them as empty, so only the rightmost
    # (orange) rack slot was ever used.
    a=np.asarray(img.convert('L'))
    return a.std()<12 and 40<a.mean()<95

def safe(free,group,from_rack=False,inflight=0):
    # Reserve every possible return. A relaunched rack bobbin vacates its own slot.
    # Use up to 4 shelf slots (keep 1 spare); rack relaunch vacates its slot.
    return 0<=inflight<5 and 0<group and inflight+group<=4 and inflight+group<=free+(group if from_rack else 0)

BLACK,BEIGE,BROWN=300,350,400
WHITE=450
def pigments(rgb):
    from loop import hsv
    h,s,v=hsv(rgb).transpose(2,0,1)
    # Board background is desaturated grey; the old v<46 black test
    # counted it (and dark tiles) as black outer stitches, giving
    # 75% black on a blue/brown board (level 30, 2026-12-23).
    z=np.where((s>70)&(v>60),h,-1)
    z[(v<38)&(s<120)]=BLACK
    z[(v>=95)&(s<=112)&(h<38)]=BEIGE
    z[(v>=49)&(v<182)&(s>90)&(h<=26)]=BROWN
    z[(v>=166)&(s<31)]=WHITE
    return z

def outer(board):
    # Ignore thin outlines, sample just inside each visible stitch.
    z=pigments(board.resize((268,305),Image.Resampling.BILINEAR))
    marks=np.zeros(z.shape,bool)
    for i in range(4):
        m=np.rot90(z,i)>=0
        ok=m[:-3]&m[1:-2]&m[2:-1]&m[3:]
        x=np.flatnonzero(ok.any(0))
        # Sample the outermost stitch itself (+3px): a bobbin only
        # collects the first layer. Sampling +12px inside read the
        # light-blue body behind the penguin's black outline as 43%
        # match, so rack blue was refired forever collecting nothing
        # (board change 0.00%, level 30, 2026-12-23).
        y=np.minimum(ok.argmax(0)[x]+3,z.shape[0]-1 if i%2==0 else z.shape[1]-1)
        view=np.rot90(marks,i)
        view[y,x]=True
    hues=z[marks]
    return hues[hues>=0]

def color(im,i):
    x,y=POINTS[i]
    return color_at(im,x,y+65 if i<NCOL else y+2)
def detect_columns(im):
    # Level 28+ uses 4 front columns; the old 3-column sample points
    # land in the gaps, every colour reads None, and plan() reported
    # '空き5/5 安全に出せる候補なし' on a full board (2026-12-23).
    scores={n:sum(color_at(im,x,1210) is not None for x in xs) for n,xs in FRONT.items()}
    best=max(scores,key=lambda n:(scores[n],n==NCOL))
    if scores[best]>=2 and scores[best]>scores[3 if best==4 else 4]:set_columns(best)
    return NCOL
def color_at(im,x,y):
    from loop import patch,shade
    img=patch(im,(x,y),17)
    a=np.asarray(img)
    if np.median(a.max(2))<39:return BLACK
    red,green,blue=np.median(a,axis=(0,1))
    if min(red,green,blue)>155 and max(red,green,blue)-min(red,green,blue)<30:return WHITE
    if red>94 and green>69 and blue>=55 and red>blue+12 and red-blue<94 and green>red*.64:return BEIGE
    if 49<red<165 and red>green*1.65 and green>blue+10:return BROWN
    return shade(img)

def report(im):
    hues=outer(im.crop(BOARD))
    if len(hues)<6:raise ValueError('外周を確認できません')
    detect_columns(im)
    ans=[]
    for j in range(NCOL+5):
        k=color(im,j)
        if k is None:ans.append(None);continue
        d=np.abs(hues-k)
        match=hues==k if k>255 else (hues<256)&((d<=11)|(d>=245))
        ans.append(int(round(100*match.mean())))
    LAST_RATES[:]=ans
    return ans

def rank(rates,skip,free):
    pool=[j for j,v in enumerate(rates) if v and j not in skip]
    if not pool:raise ValueError(f'空き{free}/5 ｜ 安全に出せる候補なし')
    return max(pool,key=lambda j:(j>=NCOL,rates[j],-j))

def low_match_wait(rack_eff,front_eff,free,live,reserve):
    # Game-over reflection (level33, 2026-12-23 03:14): rack #4 was
    # refired at 19/11/2% while free=3-4, shelf filled 5/5 and a
    # returning bobbin ended the run. When space is tight and every
    # rack colour matches poorly (<15%) with bobbins still on the
    # rail, wait for returns/peeling instead of adding more returns.
    return bool(rack_eff) and live>0 and free<=reserve \
        and max(rack_eff)<15 and not any(v>=15 for v in front_eff)
def plan(im):
    from loop import shade
    validate(im)
    # Trust the rail meter. rail_clear()'s fixed strips include the cream
    # rail itself in portrait layout, so it reads "not clear" on an idle
    # board; inventing live=2 then made every back-linked candidate unsafe
    # and plan() waited forever (level 27 start, 2026-12-22).
    live=active(im)
    slots=slots13(im)
    vacancies=tuple(empty(img) for t,img in slots[NCOL:])
    free=sum(vacancies)
    if live>free or live>=5:raise Wait(f"走行 {live} ｜ 空き {free} ｜ 帰還待ち")
    chains=groups(im)
    needs=[r-l+1 for l,r,back in chains]
    # A front bobbin tethered to the rear row cannot be fired at all,
    # even though it sits in the front row (user rule, 2026-12-23).
    # Clicking it does nothing and loops with no progress, so exclude
    # every back-linked chain from the candidates entirely.
    skip={i for i,(l,r,back) in enumerate(chains) if back or not safe(free,r-l+1,inflight=live)}
    skip|=BLOCKED
    for i,v in enumerate(vacancies):
        if v or not safe(free,1,True,live):skip.add(i+NCOL)
    rates=report(im)
    colours=[color(im,j) for j in range(NCOL+5)]
    # Reflection penalties: colours that repeatedly failed to consume
    # are deprioritised on the next attempt (0.84).
    eff=[None if r is None else r-int(ADAPT['penalties'].get(str(colours[j]),0)) for j,r in enumerate(rates)]
    # If every rack slot is loop-blocked, fall through to front
    # peel candidates instead of unblocking the rack: unblocking
    # refired the same non-consuming rack bobbin (2026-12-23).
    # Score a horizontal chain as one action; a rear tether can mean a blocked group.
    scores=eff.copy()
    for i,(l,r,back) in enumerate(chains):
        if r>l and rates[i]:
            scores[i]=sum(eff[l:r+1][k] or 0 for k in range(r-l+1))/(r-l+1)**.5
    # Rack bobbins first, absolutely: any occupied rack slot beats every
    # front bobbin, even at 0% outer match, so waiting slots drain
    # before new ones are added (user rule, 2026-12-22, strengthened).
    rack=[i for i in range(NCOL,NCOL+5) if i not in skip and rates[i] is not None]
    # Game-over reflection (level 30, 2026-12-23): rack filled to 5/5
    # (7/13/11/8/20) after repeatedly firing a 0%-match rack bobbin and
    # adding new front bobbins while returns were still coming. When the
    # rack is nearly full and nothing on it can be consumed, wait for
    # returns instead of firing more into a full rack.
    if rack and live>0 and free<=int(ADAPT['free_reserve']) and not any((eff[i] or 0)>0 for i in rack):
        raise Wait('待機が埋まりかけ・消費できる待機なし、帰還待ち')
    if low_match_wait([eff[i] or 0 for i in rack],
                      [eff[i] or 0 for i in range(NCOL) if i not in skip],
                      free,live,int(ADAPT['free_reserve'])):
        raise Wait('空き少・待機の一致率が低い、帰還待ち（満タン帰還防止）')
    if rack:
        pool=[i for i in rack if (eff[i] or 0)>0] or rack
        j=max(pool,key=lambda i:(eff[i] or 0,-i))
        # Peel override: if a safe front bobbin matches the true outer
        # layer far better than any rack bobbin, fire it first to peel
        # the outline; rack-absolute priority otherwise loops on a
        # colour that cannot collect yet.
        front=[i for i in range(NCOL) if i not in skip and rates[i] is not None]
        peel=max(front,key=lambda i:eff[i] or 0,default=None)
        if (eff[j] or 0)<=0 and peel is not None and (eff[peel] or 0)>(eff[j] or 0):
            # 0.90: a rack colour already penalised to <=0 by past
            # reflections must not be refired just because rack
            # priority is absolute; peel the front instead. This
            # refiring was the stagnation loop behind the repeated
            # restarts on level 33 (2026-12-23).
            skip|={i for i in rack if (eff[i] or 0)<=0}
        elif peel is None or (eff[j] or 0)>=15 or (eff[peel] or 0)<(eff[j] or 0)+int(ADAPT['peel_margin']):
            pick=(rates[j],j,color(im,j),rates[j])
            return pick,vacancies,tuple(needs)
    try:j=rank(scores,skip,free-live)
    except ValueError:
        # Progress first: do not idle just to keep 3 on the rail.
        # Fire the best safe candidate even at 0% outer match;
        # waiting for a change looped with no progress (2026-12-23).
        pool=[i for i in range(NCOL+5) if i not in skip and rates[i] is not None]
        if not pool and all(r is None for r in rates[:NCOL]):
            # No colour readable at all = layout/detection problem, not a
            # stuck board. Wait instead of triggering a restart loop.
            raise Wait('先頭ボビンの色判定待ち')
        if not pool:
            if live:raise Wait("候補・空き枠の変化待ち")
            raise
        j=max(pool,key=lambda i:(i>=NCOL,rates[i] or 0,-i))
    if j<NCOL:
        l,r,_=chains[j]
        j=max(range(l,r+1),key=lambda i:eff[i] or 0)
    pick=(rates[j],j,color(im,j),rates[j])
    return pick,vacancies,tuple(needs)

def choose(im):return plan(im)[0]

def rail_clear(im):
    a=np.asarray(im)
    strips=[a[55:77,310:790],a[816:848,322:777],a[146:689,170:197],a[129:755,813:842]]
    for s in strips:
        if ((s.max(2)>116).mean()>.022):return False
    return True

def settled(a,b):
    # Include landing animation, rack reflow and the front row.
    for box in [(182,955,711,1092),(301,1100,695,1246)]:
        d=abs(np.asarray(a.crop(box),dtype=np.int16)-np.asarray(b.crop(box),dtype=np.int16))
        if (d.max(2)>32).mean()>(.06 if box[0]==301 else .03):return False
    return True

def changed(a,b):
    d=np.abs(np.asarray(a,dtype=np.int16)-np.asarray(b,dtype=np.int16))
    return (d.max(2)>24).sum()>=4

def stitch_fraction(im):
    # Fraction of the board crop covered by stitches. BOARD sits inside
    # the rail track, so rail bobbins do not pollute this; a falling
    # fraction is direct evidence that shots are consuming the board.
    z=pigments(im.crop(BOARD).resize((270,305),Image.Resampling.BILINEAR))
    return float((z>=0).mean())

class LoopDetector:
    """Progress-gated loop detection, fed by BOTH firing paths.

    The old detector only watched the normal path, so the emergency
    rack-relaunch path (rack >=4) could refire the same rack bobbin
    forever without ever being counted (level 30, 2026-12-23). It also
    counted repeated picks alone, which false-positives on a rack
    bobbin legitimately draining, and its exact board hash changed
    with animation, so real loops escaped. A loop here means: shots
    are being fired and nothing progresses -- board stitch area does
    not fall, the front row does not advance, rack occupancy does not
    drain, and rack amounts do not decrease.
    """
    AREA_EPS=0.002   # ~2 stitches over the whole window = no progress
    def __init__(self):
        self.hist=[];self.blocked_at={};self.cooldown=0;self.shots=0;self.detections=[]
    def reset(self):
        self.hist.clear();self.blocked_at.clear();self.cooldown=0;self.shots=0;self.detections=[];BLOCKED.clear()
    def _amounts_ok(self,w):
        return all(x['amounts'] and all(isinstance(a,int) and a>=0 for a in x['amounts']) for x in (w[0],w[-1]))
    def _progress(self,w):
        if w[0]['area']-w[-1]['area']>self.AREA_EPS:return True
        if len({x['front'] for x in w})>1:return True
        free=[sum(x['vac']) for x in w]
        if max(free)-min(free)>1:return True
        if self._amounts_ok(w) and sum(w[0]['amounts'])-sum(w[-1]['amounts'])>=3:return True
        return False
    def observe(self,pick,area,vac,live,front,amounts=()):
        """Record one intended shot. Return (blocked_pick, reason) when
        this shot completes a no-progress loop, else None. The caller
        must not fire a shot for which this returns a result."""
        self.shots+=1
        for j,(a0,n0) in list(self.blocked_at.items()):
            # Area noise released blocks after 1-2 shots and the same
            # pick fired again (2026-12-23). Require real peeling
            # (>3% absolute) and at least 20 shots before retrying.
            if a0-area>0.03 and self.shots-n0>=20:
                BLOCKED.discard(j);del self.blocked_at[j]
        self.hist.append({'pick':pick,'area':area,'vac':tuple(vac),'live':live,
                          'front':tuple(front),'amounts':tuple(amounts)})
        del self.hist[:-14]
        if self.cooldown:
            self.cooldown-=1;return None
        h=self.hist;reason=None;block=pick
        # A) No-op click: same pick, identical state three times.
        #    A rear-tethered / unclickable bobbin looks exactly like
        #    this; a draining rack bobbin changes amount or area.
        if len(h)>=3:
            w=h[-3:]
            keys={(x['vac'],x['live'],x['front']) for x in w}
            amt_same=not self._amounts_ok(w) or len({x['amounts'] for x in w})==1
            if len({x['pick'] for x in w})==1 and len(keys)==1 and amt_same \
               and max(x['area'] for x in w)-min(x['area'] for x in w)<=self.AREA_EPS:
                reason=f'同じ発射#{pick+1}を3回、盤面・棚・走行が不変（クリック無効の疑い）'
        # B) No-progress window: catches 2-4 pick cycles at 6 shots and
        #    wider rotations at 10, but only when nothing progressed.
        if reason is None:
            for n in (6,10):
                if len(h)<n:continue
                w=h[-n:]
                if self._progress(w):continue
                from collections import Counter
                picks=Counter(x['pick'] for x in w)
                if n==6 and len(picks)>4:continue
                block=picks.most_common(1)[0][0]
                reason=(f'直近{n}手で進捗なし（盤面変化{(w[0]["area"]-w[-1]["area"])*100:.2f}%、'
                        f'発射先{sorted(p+1 for p in picks)}、最頻#{block+1}）')
                break
        if reason is None:return None
        BLOCKED.add(block);self.blocked_at[block]=(area,self.shots);self.cooldown=4
        self.detections.append((self.shots,area));self.detections=self.detections[-4:]
        if len(self.detections)>=3 and self.shots-self.detections[0][0]<=45:
            reason='停滞エスカレーション: '+reason+'（検知3回でも進捗なし、リスタートへ）'
            self.detections=[]
        return block,reason

from pathlib import Path
DIGITS=np.load(Path(__file__).with_name('digits.npy'),allow_pickle=False)
class Wait(ValueError):pass

def active(im):
    # Frame registration can be off by more than a few pixels on the live
    # screen (window nudged, fallback detection), so align the meter
    # template over a wide offset range. Precompute the bright mask once
    # and slice it, instead of re-cropping for every offset.
    R=26
    region=np.asarray(im.crop((143-R,817-R,211+R,857+R))).min(2)>170
    best=None;best_xy=(0,0)
    def scan(offsets):
        nonlocal best,best_xy
        for dx,dy in offsets:
            cell=region[R+dy:R+dy+40,R+dx:R+dx+68]
            if cell.shape!=(40,68):continue
            m=cell.reshape(10,4,17,4).mean((1,3))
            d=np.abs(m-DIGITS)
            scores=d[:,:,:8].mean((1,2))
            j=int(scores.argmin())
            cand=(float(scores[j]),j,float(np.sort(scores)[1]-scores[j]),float(d[j,:,8:].mean()))
            if best is None or cand[0]<best[0]:best,best_xy=cand,(dx,dy)
    scan([(dx,dy) for dx in range(-24,25,3) for dy in range(-24,25,3)])
    bx,by=best_xy
    scan([(bx+dx,by+dy) for dx in range(-2,3) for dy in range(-2,3)])
    score,j,margin,right=best
    if score>.16 or margin<.02 or right>.20:
        raise Wait(f'レール表示を確認中 score={score:.2f} margin={margin:.2f}')
    # rail_clear uses fixed coordinates; when the meter only matched at a
    # large offset those coordinates are unreliable, so trust the meter.
    if j==0 and max(abs(best_xy[0]),abs(best_xy[1]))<=8 and not rail_clear(im):
        raise Wait('レールと表示の不一致')
    return j

def verified(im,f):
    # A shifted frame can pass validate() landmarks yet make active()
    # unreadable forever. Only accept frames whose rail meter reads.
    norm=normalize(im.crop(f));validate(norm);active(norm);return f

def detect(im,area):
    # Locate the portrait viewport between the two black side bars.
    x,y,r,d=area
    if x<-4 or r>im.width+4:
        raise ValueError("ゲームが画面からはみ出しています。BlueStacksを最大化してF7")
    x,y,r,d=max(x,0),max(y,0),min(r,im.width),min(d,im.height)
    if r-x<320 or d-y<500:raise ValueError("BlueStacksを最大化してください")
    # Portrait window: game viewport is window minus title bar / side toolbar.
    if r-x<d-y:
        for top in (0.04,0.05,0.06,0.03,0.07):
            for side in (0.06,0.07,0.05,0.08,0.0):
                f=(x,y+int((d-y)*top),r-int((r-x)*side),d)
                if top==0.05 and side==0.06:return f
                try:
                    norm=normalize(im.crop(f));validate(norm);return f
                except Exception:continue
    a=np.asarray(im.crop((x,y,r,d)).convert('L'))
    h,w=a.shape
    dark=(a[h*3//10:h*7//10]<14).mean(0)>.88
    mid=w//2
    left=np.flatnonzero(dark[:mid])
    right=np.flatnonzero(dark[mid:])
    # Each visible margin independently determines the vertical span.
    for side,cols in [('right',right),('left',left)]:
        if not cols.size:continue
        edge=int(cols[0])+mid if side=='right' else int(cols[-1])+1
        if edge<12 or edge+12>w:continue
        strip=a[:,edge+3:edge+12] if side=='right' else a[:,edge-12:edge-3]
        gaps=np.flatnonzero(strip.mean(1)>=14)
        u=max([int(i)+1 for i in gaps if i<h//2],default=0)
        v=min([int(i) for i in gaps if i>=h//2],default=h)
        if v-u<450:continue
        for ratio in (9/16,W/H):
            span=int(np.ceil((v-u)*ratio))
            l,b=(edge-span,edge) if side=='right' else (edge,edge+span)
            if l<0 or b>w or span<300:continue
            try:
                f=(x+l,y+u,x+b,y+v)
                verified(im,f)
                if phone(b-l,v-u):
                    # Calibrate only against an idle meter, never force a moving count.
                    best=.120
                    for dx in (0,-1,1,-2,2):
                        for dy in (0,-1,1,-2,2):
                            box=(x+l+dx,y+u+dy,x+b+dx,y+v+dy)
                            if best<.042:break
                            a0,b0=project(span,v-u,143,817)
                            a1,b1=project(span,v-u,211,857)
                            patch=im.transform((68,40),Image.Transform.EXTENT,(box[0]+a0,box[1]+b0,box[0]+a1,box[1]+b1),Image.Resampling.BILINEAR)
                            data=(np.asarray(patch.convert("RGB")).min(2)>170).reshape(10,4,17,4).mean((1,3))
                            dist=np.abs(data-DIGITS[0]).mean()
                            if dist>=best:continue
                            test=normalize(im.crop(box))
                            try:
                                validate(test)
                                if active(test)==0:best,f=dist,box
                            except ValueError:pass
                return verified(im,f)
            except ValueError:continue
    if (r-x)>(d-y):
        found=_fallback(im,(x,y,r,d))
        if found:return found
    try:
        dbg=im.copy();dbg.thumbnail((1600,1600));dbg.save(Path(__file__).with_name('debug_detect.png'))
    except Exception:pass
    raise ValueError("ゲーム範囲を検出できません。debug_detect.pngを送ってください")


def _integral(a):
    return np.pad(a.astype(np.float64),((1,0),(1,0))).cumsum(0).cumsum(1)
def _box(ii,x0,y0,x1,y1):
    h,w=ii.shape[0]-1,ii.shape[1]-1
    x0=np.clip(x0,0,w);x1=np.clip(x1,0,w);y0=np.clip(y0,0,h);y1=np.clip(y1,0,h)
    return (ii[y1,x1]-ii[y0,x1]-ii[y1,x0]+ii[y0,x0])/np.maximum(1,(x1-x0)*(y1-y0))
def _fallback(im,area):
    # Black bars may be grey, cropped, or absent: search portrait frames by
    # the gear / extra-slot / top-rail landmarks validate() already trusts.
    x,y,r,d=area;crop=im.crop(area).convert('RGB')
    scale=1.0
    if crop.width>1000:
        scale=1000/crop.width
        crop=crop.resize((1000,int(crop.height*scale)),Image.Resampling.BILINEAR)
    a=np.asarray(crop)
    h,w=a.shape[:2]
    if w<320 or h<500:return None
    bright=_integral(a.min(2)>185);red=_integral(a[:,:,0])
    boxes=[(708,1385,755,1436),(743,1006,811,1057),(270,31,720,42)]
    best=[]
    def scan(heights,xstep,ystep,xrange_=None,yrange_=None):
        for height in heights:
            if height<500 or height>h:continue
            for ratio in (9/16,W/H):
                span=int(round(height*ratio))
                if span<300 or span>w:continue
                xs=np.arange(0,w-span+1,xstep) if xrange_ is None else np.array([v for v in xrange_ if 0<=v<=w-span])
                ys=np.unique(np.concatenate([np.arange(0,min(97,h-height+1),ystep),[h-height,(h-height)//2]])) if yrange_ is None else np.array([v for v in yrange_ if 0<=v<=h-height])
                if not len(xs) or not len(ys):continue
                X,Y=np.meshgrid(xs,ys);vals=[]
                for bx0,by0,bx1,by1 in boxes:
                    ox0,oy0=project(span,height,bx0,by0);ox1,oy1=project(span,height,bx1,by1)
                    ii=red if by0<100 else bright
                    vals.append(_box(ii,(X+ox0).astype(int),(Y+oy0).astype(int),(X+ox1).astype(int),(Y+oy1).astype(int)))
                score=.05*height/h+np.minimum(np.minimum(vals[0]/.19,vals[1]/.055),vals[2]/185)+.05*(np.minimum(vals[0]/.19,2)+np.minimum(vals[1]/.055,2)+np.minimum(vals[2]/185,2))
                idx=np.unravel_index(np.argmax(score),score.shape)
                best.append((float(score[idx]),int(xs[idx[1]]),int(ys[idx[0]]),span,int(height)))
    scan(range(500,h+1,64),16,16);scan([h],16,16)
    if not best:return None
    best.sort(reverse=True)
    refined=[]
    for _,bx,by,span,height in best[:6]:
        before=len(best)
        scan(range(height-16,height+17,2),1,1,range(bx-6,bx+7),range(by-6,by+7))
        refined+=best[before:]
    for _,bx,by,span,height in sorted(refined+best,reverse=True)[:40]:
        for dx in (0,-2,2,-4,4):
            for dy in (0,-2,2,-4,4):
                f=(x+round((bx+dx)/scale),y+round((by+dy)/scale),x+round((bx+dx+span)/scale),y+round((by+dy+height)/scale))
                if f[0]<x or f[1]<y or f[2]>r or f[3]>d:continue
                try:
                    return verified(im,f)
                except ValueError:continue
    return None
