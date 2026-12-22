# Restore binary data files (kept as base64 so GitHub auto-update can carry them)
try:
    import base64 as _b64
    from pathlib import Path as _P
    import data_blob as _db
    for _name,_blob in [('digits.npy',_db.DIGITS),('amounts.npz',_db.AMOUNTS)]:
        _f=_P(__file__).with_name(_name)
        _data=_b64.b64decode(_blob)
        if not _f.exists() or _f.read_bytes()!=_data:_f.write_bytes(_data)
except Exception:
    pass
import rescue as R
from pathlib import Path
def log(msg):
    try:
        with Path(__file__).with_name('trial.log').open('a',encoding='utf8') as fp:
            fp.write(time.strftime('%Y-%m-%d %H:%M:%S ')+str(msg)+'\n')
    except OSError:pass
from advance import Advance,detect,ad_close_ready
import layout as L
import numpy as np
from PIL import Image, ImageGrab
import time, ctypes, os, json

def hsv(im):
    return np.asarray(im.convert("HSV"),dtype=np.int16)

def mask(a):
    return (a[...,1]>85)&(a[...,2]>76)

def diff(a,b):
    d=abs(a-b)
    return np.minimum(d,256-d)

def shade(im):
    a=hsv(im)
    h=a[...,0][mask(a)]
    if len(h)<a.shape[0]*a.shape[1]*.19: return None
    counts=np.bincount(h,minlength=256)
    smooth=sum(np.roll(counts,i) for i in range(-6,7))
    k=int(smooth.argmax())
    if smooth[k]<len(h)*.43:return None
    offset=(h-k+128)%256-128
    return int(k+np.median(offset[abs(offset)<=7]))%256

def solve(board,slots,excluded=()):
    a=hsv(board.resize((160,160),Image.Resampling.BILINEAR))
    valid=mask(a)
    if valid.sum()<36:return None
    hues=[]
    for i in range(4):
        m=np.rot90(valid,i)
        h=np.rot90(a[...,0],i)
        ok=m[:-2]&m[1:-1]&m[2:]
        x=np.where(ok.any(axis=0))[0]
        y=ok.argmax(axis=0)[x]
        hues.extend(h[y+1,x])
    hues=np.array(hues)
    choices=[]
    for j,(kind,im) in enumerate(slots):
        k=shade(im)
        if k is None or j in excluded:continue
        hits=np.sum(diff(hues,k)<=10)
        if hits>=5:choices.append((int(hits)+(650 if kind=='rack' else 0),j,k,int(hits)))
    return max(choices) if choices else None

def patch(im,p,r):
    x,y=p
    return im.crop((x-r,y-r,x+r+1,y+r+1))

def delta(a,b):
    return np.abs(np.array(a,dtype=float)-np.array(b,dtype=float)).mean()


VERSION="0.95"
UPDATE_REPO="jj3083411-code/LoopPilot"
def self_update():
    # Check GitHub main; if version.txt is newer, replace files and restart.
    import urllib.request,zipfile,io,shutil,sys
    try:
        base=f"https://raw.githubusercontent.com/{UPDATE_REPO}/main"
        with urllib.request.urlopen(base+"/version.txt?t="+str(int(time.time())),timeout=10) as r:
            latest=r.read().decode().strip()
        def vt(v):return tuple(int(x) for x in v.split('.'))
        if vt(latest)<=vt(VERSION):return
        log(f"update {VERSION} -> {latest}")
        with urllib.request.urlopen(f"https://github.com/{UPDATE_REPO}/archive/refs/heads/main.zip?t="+str(int(time.time())),timeout=30) as r:
            data=r.read()
        here=Path(__file__).parent
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for name in z.namelist():
                parts=name.split('/',1)
                if len(parts)<2 or not parts[1] or name.endswith('/'):continue
                rel=parts[1]
                if rel.startswith(('trial.log','diag/','.venv/','reflection-','attempt-state.json','loop-report.txt','gameover-')):continue
                dest=(here/rel).resolve()
                if here.resolve() not in dest.parents:continue
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(z.read(name))
        import subprocess
        subprocess.Popen([sys.executable,str(here/'loop.py')],cwd=str(here))
        sys.exit(0)
    except Exception as e:
        log('update check failed '+repr(e))

def main():
    self_update()
    try:
        _k=ctypes.windll.kernel32
        _m=_k.CreateMutexW(None,False,'LoopPilotSingleInstance')
        if _k.GetLastError()==183:
            log('another instance running; exit');return
    except Exception:pass
    import tkinter as tk
    from ctypes import wintypes as w
    u=ctypes.windll.user32
    try:
        u.SetProcessDpiAwarenessContext.argtypes=[ctypes.c_void_p]
        u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:u.SetProcessDPIAware()
        except Exception:pass
    u.WindowFromPoint.argtypes=[w.POINT]
    u.WindowFromPoint.restype=w.HWND
    u.GetAncestor.argtypes=[w.HWND,w.UINT]
    u.GetAncestor.restype=w.HWND
    u.GetForegroundWindow.restype=w.HWND
    u.GetWindowRect.argtypes=[w.HWND,ctypes.POINTER(w.RECT)]
    u.ShowWindow.argtypes=[w.HWND,ctypes.c_int]
    u.SetForegroundWindow.argtypes=[w.HWND]
    u.GetSystemMetrics.argtypes=[ctypes.c_int]
    u.SetWindowPos.argtypes=[w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint]
    u.IsChild.argtypes=[w.HWND,w.HWND]
    def win_title(h):
        buf=ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(h,buf,256);return buf.value
    def find_bluestacks():
        found=[]
        CB=ctypes.WINFUNCTYPE(ctypes.c_bool,w.HWND,w.LPARAM)
        def cb(h,_):
            t=win_title(h).lower()
            if t=='bluestacks app player':found.insert(0,h)
            elif 'yarn loop' in t:found.append(h)
            return True
        try:u.EnumWindows(CB(cb),0)
        except Exception:pass
        return found[0] if found else None
    def bring_bluestacks():
        h=find_bluestacks()
        if not h:return None
        u.ShowWindow(h,9)  # SW_RESTORE (keep portrait; maximized landscape stretches game)
        u.SetForegroundWindow(h)
        return h
    def window(p):return u.GetAncestor(u.WindowFromPoint(w.POINT(*p)),2)
    def covers(p,h):
        # BlueStacks renders in a child window; accept any descendant of the
        # emulator window, not only an exact top-level match. Our own
        # overlay covering the point does not count.
        raw=u.WindowFromPoint(w.POINT(*p))
        if not raw:return False
        return bool(u.IsChild(h,raw)) or u.GetAncestor(raw,2)==h
    cfg={}
    def logical(pt):
        sc=cfg.get('scale',1.0)
        return (round(pt[0]/sc),round(pt[1]/sc))
    def rect(h):
        b=w.RECT()
        if not u.GetWindowRect(h,ctypes.byref(b)):raise ValueError("ウィンドウを確認できません")
        return b.left,b.top,b.right,b.bottom
    def cursor():
        p=w.POINT()
        u.GetCursorPos(ctypes.byref(p))
        return p.x,p.y
    root=tk.Tk()
    root.title(f"Loop Pilot  |  {VERSION}")
    root.configure(bg='#102037')
    root.attributes('-topmost',True)
    root.attributes('-alpha',0.96)
    _top_at=[0.0]
    def keep_on_top(force=False):
        now=time.monotonic()
        if not force and now-_top_at[0]<0.25:return
        _top_at[0]=now
        # Tk's -topmost alone loses to a maximised emulator: re-assert
        # HWND_TOPMOST without activating, so the overlay stays visible
        # while BlueStacks keeps the foreground (and the clicks).
        try:
            hwnd=u.GetAncestor(root.winfo_id(),2)
            u.GetWindowLongW.argtypes=[w.HWND,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
            u.SetWindowLongW.argtypes=[w.HWND,ctypes.c_int,ctypes.c_long];u.SetWindowLongW.restype=ctypes.c_long
            u.SetWindowPos.argtypes=[w.HWND,w.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_uint]
            u.SetWindowPos.restype=w.BOOL
            GWL_EXSTYLE=-20
            style=u.GetWindowLongW(hwnd,GWL_EXSTYLE)
            # WS_EX_TOPMOST | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            u.SetWindowLongW(hwnd,GWL_EXSTYLE,style|0x00000008|0x08000000|0x00000080)
            # HWND_TOPMOST, SWP_NOMOVE|SWP_NOSIZE|SWP_NOACTIVATE|SWP_FRAMECHANGED|SWP_SHOWWINDOW
            ok=u.SetWindowPos(hwnd,-1,0,0,0,0,0x0002|0x0001|0x0010|0x0020|0x0040)
            if not ok:log('keep_on_top SetWindowPos failed')
            # An owned window always stays above its owner (BlueStacks).
            owner=cfg.get('win')
            if owner:
                u.SetWindowLongPtrW.argtypes=[w.HWND,ctypes.c_int,w.HWND]
                u.SetWindowLongPtrW.restype=w.HWND
                u.SetWindowLongPtrW(hwnd,-8,owner)  # GWLP_HWNDPARENT
                u.SetWindowPos(hwnd,-1,0,0,0,0,0x0002|0x0001|0x0010|0x0020|0x0040)
        except Exception as e:
            log('keep_on_top error '+repr(e))
            root.attributes('-topmost',True);root.lift()
    root.geometry('+12+40')
    def label(s,size=10,color='white'):
        t=tk.Label(root,text=s,font=('Yu Gothic UI',size),bg='#102037',fg=color,justify='left',anchor='w',wraplength=335)
        t.pack(fill='x',padx=14,pady=5)
        return t
    label("Loop Pilot    /    Yarn Loop",16,'#6ee7cf')
    instructions=label("① BlueStacks を最大化し、ゲームを前面にする\n② F7  自動登録と候補確認（クリックなし）\n③ F8  １手だけ試す　 F9  自動開始\nF10 長押し / Esc  停止　F11  登録解除　F6  小さく表示/戻す\n登録すると左の黒帯へ小さく表示されます。")
    follow=tk.BooleanVar(value=True)
    follow_cb=tk.Checkbutton(root,text='F9 クリア後に通常報酬を受け取り次へ',variable=follow);follow_cb.pack()
    nav=Advance()
    monitor=R.Monitor()
    urgent=tk.BooleanVar(value=True)
    urgent_cb=tk.Checkbutton(root,text='F9 棚4〜5個で緊急再発射',variable=urgent);urgent_cb.pack()
    telemetry=label('棚監視 待機中',10,'#6ee7cf')
    stage=None
    info=label('')
    state=label("設定待ち",12,'#ffd37a')
    delay_label=label("発射後の最低待機秒数（初期値 1.2 秒）")
    delay=tk.Spinbox(root,from_=1,to=10,increment=0.2,width=6)
    delay.delete(0,'end');delay.insert(0,'0.15');delay.pack()
    preview=tk.Label(root,bg='#102037')
    preview.pack(pady=6)
    compact=[False]
    def toggle_compact(force=None):
        want=(not compact[0]) if force is None else force
        if want==compact[0]:return
        compact[0]=want
        if want:
            for wd in (instructions,follow_cb,urgent_cb,delay_label,delay,preview):
                wd.pack_forget()
        else:
            instructions.pack(fill='x',padx=14,pady=5,before=telemetry)
            follow_cb.pack(before=telemetry);urgent_cb.pack(before=telemetry)
            delay_label.pack(fill='x',padx=14,pady=5);delay.pack();preview.pack(pady=6)
        root.update_idletasks();keep_on_top(True)
    slots=[];held=set();blocked=set();update_check_at=0.0
    run=False;prev=None;due=0;count=0;fail=0;hold_since=None;hold_msg=None;hold_shot=False;adlight_step=0;adlight_at=0;ad_at=0;scene_at=0;restarts=0;auto_next=time.monotonic()+2;manual_stop=False
    detector=L.LoopDetector();loop_reported=0;fire_hist=[]
    # Reflection gate token (0.86): EVERY restart-type tap (game-over X,
    # retry button, gear-quit, home level re-entry after a failure)
    # requires a fresh reflection token. The token is issued only by
    # reflect_and_adapt() after a verified strategy change, survives
    # the restart sequence, and is consumed by the first shot of the
    # next attempt -- so a second failure always reflects again.
    # Persisted so a process restart cannot bypass it either.
    gate={'token_at':0.0,'token_reason':'','total_restarts':0,'in_attempt':False,'from_reward':False,'pending_version':'','pending_reason':'','pending_at':0.0}
    try:
        _saved=json.loads(Path(__file__).with_name('attempt-state.json').read_text(encoding='utf-8'))
        if isinstance(_saved,dict):
            gate.update({k:_saved[k] for k in gate if k in _saved})
            fire_hist=[tuple(x) for x in _saved.get('fire_hist',[])][-30:]
    except Exception:pass
    def save_attempt():
        try:
            Path(__file__).with_name('attempt-state.json').write_text(json.dumps({**gate,'fire_hist':fire_hist[-30:]},ensure_ascii=False,default=lambda o:int(o)),encoding='utf-8')
        except Exception as e:log(f'attempt-state save failed: {e}')
    def adapt_title():
        root.title(f"Loop Pilot  |  {VERSION}  |  反省適応{L.ADAPT.get('attempt',0)}回目")
    adapt_title()
    def stop(msg):
        nonlocal run,prev,monitor,stage
        if run:log(msg)
        monitor=R.Monitor();stage=None
        telemetry.config(text='棚監視 待機中')
        nav.reset();run=False;prev=None;blocked.clear();state.config(text=msg)
    def setup(k):
        stop("停止")
        cfg.clear();slots.clear();info.config(text='');preview.config(image='')
        if k==11:return
        h=u.GetForegroundWindow()
        title=win_title(h) if h else ''
        if not h or h==u.GetAncestor(root.winfo_id(),2) or ('bluestacks' not in title.lower() and 'yarn' not in title.lower()):
            h=bring_bluestacks();time.sleep(0.8)
            if not h:raise ValueError("BlueStacksが見つかりません")
            title=win_title(h)
        # Shrink/move our overlay so it cannot cover game points during checks.
        toggle_compact(True);root.geometry("+4+40");root.update_idletasks();time.sleep(0.15)
        area=rect(h)
        sw,sh=u.GetSystemMetrics(0),u.GetSystemMetrics(1)
        log(f"F7 area={area} screen={sw}x{sh}")
        # Maximize only; do not change the emulator aspect ratio.
        frame=None;last=None;im=None
        state.config(text='登録中…');root.update()
        # Portrait window: maximized landscape stretches the game and breaks detection.
        a0=rect(h)
        if a0[2]-a0[0]>a0[3]-a0[1]:
            hh=sh-90;ww=int(hh*0.56)
            u.ShowWindow(h,9)
            u.SetWindowPos(h,0,(sw-ww)//2,40,ww,hh,0x0040)
            time.sleep(0.8)
        u.SetForegroundWindow(h)
        u.SetForegroundWindow(h);time.sleep(0.3)
        area=rect(h)
        log(f"F7 area={area} screen={sw}x{sh}")
        for attempt in range(3):
            im=ImageGrab.grab()
            scale=im.width/sw if sw else 1.0
            cfg['scale']=scale
            log(f"grab={im.size} screen={sw}x{sh} scale={scale:.3f}")
            area_px=tuple(round(v*scale) for v in area)
            try:
                frame=L.detect(im,area_px);break
            except ValueError as e:
                last=e;log(f"detect attempt {attempt+1} failed: {e}")
                try:
                    frame=L.detect(im,(0,0,im.width,im.height));log('detect full-screen ok');break
                except ValueError as e2:
                    last=e2;log(f"detect full-screen failed: {e2}")
                # Close a coin-item dialog (red X) if present, then retry.
                try:
                    px=im.convert('RGB').getpixel((int(area_px[0]+(area_px[2]-area_px[0])*.83),int(area_px[1]+(area_px[3]-area_px[1])*.20)))
                    if px[0]>180 and px[1]<90 and px[2]<90:
                        cx=area[0]+int((area[2]-area[0])*.83);cy=area[1]+int((area[3]-area[1])*.20)
                        u.SetForegroundWindow(h);u.SetCursorPos(cx,cy);u.mouse_event(2,0,0,0,0);time.sleep(.05);u.mouse_event(4,0,0,0,0);log('dialog closed')
                except Exception:pass
                time.sleep(0.8)
        if frame is None:raise last
        log(f"F7 frame={frame}")
        def pt(a,b):return L.screen(frame,a,b)
        points=[('new' if i<L.NCOL else 'rack',pt(*q)) for i,q in enumerate(L.POINTS)]
        gear=pt(731,1410)
        for _try in range(3):
            bad=[q for q in [gear,pt(504,460)]+[v for _,v in points] if not covers(logical(q),h)]
            if h==u.GetForegroundWindow() and not bad:break
            log(f"setup covers retry fg={win_title(u.GetForegroundWindow())!r} bad={bad}")
            u.SetForegroundWindow(h);time.sleep(0.6)
        else:
            raise ValueError("ゲームに重なるウィンドウを移動してF7")
        cfg.update(win=h,area=area,frame=frame,scale=cfg.get('scale',1.0))
        cfg[2]=pt(*L.BOARD[:2]);cfg[3]=pt(*L.BOARD[2:])
        cfg[6]=gear;cfg['guard']=patch(im,gear,15)
        slots[:]=points
        info.config(text=f'登録 OK ｜ 先頭{L.NCOL}列・待機5枠')
        toggle_compact(True)
        root.geometry(f"+{max(4,frame[0]-372)}+40")
        keep_on_top(True)
        log(f"登録 {frame}")
    def move(mode):
        nonlocal run,due,prev,count,fail,stage,monitor,hold_since,hold_msg,restarts,loop_reported,adlight_step,adlight_at,ad_at,scene_at
        from PIL import ImageTk,ImageDraw
        if mode!=7 and 'frame' not in cfg:raise ValueError('F7で登録してください')
        if not run and mode!=7 and time.monotonic()<due:raise ValueError('前の手の帰還待ち。しばらく待って再開')
        if not all(k in cfg for k in (2,3,6)) or not slots:raise ValueError('盤面・発射位置・目印を登録')
        h=cfg['win'];box=(*cfg[2],*cfg[3])
        if mode==8:
            u.SetForegroundWindow(h);time.sleep(0.35)
        width=box[2]-box[0]
        if min(width,box[3]-box[1])<70:raise ValueError('盤面の角を再登録')
        wait=max(0.1,min(10,float(delay.get() or 0.3))) if str(delay.get()).replace('.','',1).isdigit() else 0.3
        def valid():
            return h==u.GetForegroundWindow() and all(abs(a-b)<=2 for a,b in zip(rect(h),cfg['area'])) and all(covers(logical(p),h) for p in [cfg[2],cfg[3],cfg[6]]+[p for t,p in slots])
        if not valid():
            u.SetForegroundWindow(h);time.sleep(0.4)
            if not valid():raise ValueError('画面の位置・前面表示を確認')
        if mode==9 and 'frame' in cfg:
            class Shot:
                def __init__(self):
                    self.buf=ImageGrab.grab(bbox=cfg['frame'])
                def crop(self,rect):
                    x,y=cfg['frame'][:2]
                    return self.buf.crop((rect[0]-x,rect[1]-y,rect[2]-x,rect[3]-y))
            im=Shot()
        else:im=ImageGrab.grab()
        if run and mode==9 and 'frame' in cfg:
            # Screen-no-change watchdog (0.89, user rule 2026-12-23:
            # notice a static screen yourself). A dialog we do not
            # recognise used to hold/re-register forever with nobody
            # noticing the screen never changed. 15s static while
            # running = stuck: log, full-screen shot, and either let
            # the known-scene handlers below act or force re-register.
            try:
                import numpy as _np
                _sig=_np.asarray(ImageGrab.grab(bbox=cfg['frame']).convert('L').resize((64,96)),dtype=_np.int16)
                _now=time.monotonic()
                if cfg.get('_sig') is None or _np.abs(_sig-cfg['_sig']).mean()>1.0:
                    cfg['_sig']=_sig;cfg['_sig_since']=_now
                elif _now-cfg.get('_sig_since',_now)>=15:
                    cfg['_sig_since']=_now
                    _scene=detect(L.normalize(ImageGrab.grab().crop(cfg['frame'])))
                    capture('nochange')
                    log(f'SCREEN NO CHANGE 15s scene={_scene} hold={hold_msg}')
                    state.config(text=f'画面変化なし検知（{_scene}）｜ 対処中')
                    if _scene=='other':
                        raise ValueError('画面変化なし15秒（未知画面）で再登録へ')
            except ValueError:
                raise
            except Exception:
                pass
        def hold(message):
            nonlocal hold_since,hold_msg,hold_shot
            now=time.monotonic()
            if hold_msg!=message:hold_msg,hold_since,hold_shot=message,now,False
            if run:
                # Waiting is not stopping: raising here stopped auto-run and
                # the auto-restart re-registered every 5s in a loop.
                # Keep waiting (F10/Esc stops); if the same hold lasts
                # 20s, save a full-screen diag shot once for analysis.
                state.config(text=message)
                if now-hold_since>=20 and not hold_shot:
                    hold_shot=True;capture('stuck');log('hold 20s: '+message)
                if now-hold_since>=25:
                    # Self-recovery (0.85): a transient overlay (e.g. a
                    # Windows notification over the gear landmark) made
                    # guard mismatch hold forever on a fresh board.
                    # If the board itself validates, refresh the guard
                    # and resume instead of waiting for a human.
                    try:
                        fresh=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                        L.validate(fresh)
                        if detect(fresh) in ('ad','retry','gameover','retire','reward','home','nolife'):raise ValueError(detect(fresh))
                        cfg['guard']=patch(ImageGrab.grab(),cfg[6],15)
                        nav.reset();hold_msg=None;hold_since=None
                        log('hold recovery: guard refreshed, resume play')
                        state.config(text='停滞から自己回復 ｜ 再開')
                        return
                    except Exception as e:
                        if now-hold_since>=60:
                            hold_msg=None;hold_since=None
                            raise ValueError(f'停滞60秒で再登録へ: {message} ({e})')
                return
            raise ValueError(message)
        b=im.crop(box)
        small=b.resize((80,80))
        if 'frame' in cfg:
            norm=L.normalize(im.crop(cfg['frame']))
            if run and detect(norm)=='ad':
                # Close interstitial ad: tap only the top-right x, and
                # only once the x glyph is actually shown. Never tap
                # install/purchase buttons.
                if not ad_close_ready(norm):
                    state.config(text='広告 ｜ ×表示待ち');return
                # Cooldown (0.91): due=now+1 was ignored by scene
                # handlers, so the x was tapped 19x in 8s (03:06 log).
                if time.monotonic()-ad_at<4:
                    state.config(text='広告 ｜ ×タップ済み、遷移待ち');return
                ad_at=time.monotonic()
                x,y,r,d=cfg['frame'];point=(x+round(.862*(r-x)),y+round(.039*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='ad' and ad_close_ready(latest) and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log('ad closed via X (install not tapped)')
                    nav.sent=time.monotonic();due=time.monotonic()+1
                    state.config(text='広告を閉じた ｜ 画面を確認中')
                return
            if run and detect(norm)=='adlight':
                # Light playable ad: tap only close candidates in the
                # corners (top-left >> / Close, top-right x), spaced
                # out; never the centre/install area.
                now=time.monotonic()
                if now-adlight_at<6:
                    state.config(text='広告（明）｜ Close表示待ち');return
                spots=[(.045,.035),(.07,.035),(.955,.035),(.045,.07)]
                fx,fy=spots[adlight_step%len(spots)];adlight_step+=1;adlight_at=now
                x,y,r,d=cfg['frame'];point=(x+round(fx*(r-x)),y+round(fy*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='adlight' and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log(f'adlight close tap step={adlight_step} at {fx},{fy} (install not tapped)')
                    due=now+1;state.config(text='広告（明）を閉じ試行 ｜ 確認中')
                return
            if run and detect(norm)=='retire':
                # Gear-quit confirmation dialog: tap the red 'やめる'
                # button only, and only with a fresh reflection token
                # (confirming a retire IS the restart). The X cancels.
                if not require_reflection('リタイア確認画面に到達（反省を経由していない）'):
                    return
                x,y,r,d=cfg['frame'];point=(x+round(.493*(r-x)),y+round(.588*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='retire' and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log(f"retire confirmed via やめる 反省トークン:{gate['token_reason']}")
                    nav.phase='home';nav.since=nav.ref=None;nav.sent=time.monotonic()-3
                    monitor=R.Monitor();prev=None;stage=None;count=0;detector.reset();due=time.monotonic()+1
                    state.config(text='リタイア確定 ｜ ホームを確認中')
                return
            if run and detect(norm)=='nolife':
                # Out of lives: tap ONLY the blue 無料ライフ+1 (reward
                # ad) button, never the green 補充900 coin button.
                # Long cooldown so the ad can play; ad handlers close it.
                if time.monotonic()-scene_at<30:
                    state.config(text='ライフ切れ ｜ 無料ライフ広告待ち');return
                scene_at=time.monotonic()
                x,y,r,d=cfg['frame'];point=(x+round(.496*(r-x)),y+round(.73*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='nolife' and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log('nolife: tapped free-life ad button (refill 900 not tapped)')
                    state.config(text='ライフ切れ ｜ 無料ライフ広告を確認中')
                return
            if run and detect(norm)=='retry':
                # Retry tap IS a restart: no reflection token, no tap.
                # (Before 0.86 this path tapped directly, bypassing the
                # gate whenever the game-over dialog was missed.)
                if not require_reflection('再挑戦画面に到達（ゲームオーバー反省を経由していない）'):
                    return
                if time.monotonic()-scene_at<4:return
                scene_at=time.monotonic()
                x,y,r,d=cfg['frame'];point=(x+round(.48*(r-x)),y+round(.581*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='retry' and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log(f"retry tapped (もう一度挑戦) 反省トークン:{gate['token_reason']}")
                    nav.phase='loading';nav.since=nav.ref=None;nav.sent=time.monotonic()
                    monitor=R.Monitor();prev=None;stage=None;count=0;detector.reset();due=time.monotonic()+1
                    state.config(text='再挑戦 ｜ 次の盤面を確認中')
                return
            if run and detect(norm)=='gameover':
                # Game over -> reflection -> adaptation -> X -> retry.
                # NEVER tap the 900-coin continue; only the red X, and
                # only after reflection succeeded (0.84).
                # No time-based skip (the old 30s window let a second
                # game-over close without reflecting). The token makes
                # re-taps of the SAME dialog not reflect twice, and it
                # is consumed by the next attempt's first shot.
                if not require_reflection('ゲームオーバー（待機満タン帰還）','gameover'):
                    return
                # Cooldown (0.94): X was tapped every second when the
                # following retry dialog was misread as gameover.
                if time.monotonic()-scene_at<4:return
                scene_at=time.monotonic()
                state.config(text=f"ゲームオーバー ｜ 反省・改善反映済み（適応{L.ADAPT.get('attempt',0)}回目）、×で閉じます")
                x,y,r,d=cfg['frame'];point=(x+round(.898*(r-x)),y+round(.149*(d-y)))
                latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                if detect(latest)=='gameover' and valid() and covers(logical(point),h):
                    u.SetCursorPos(*logical(point));time.sleep(.15)
                    u.mouse_event(2,0,0,0,0)
                    try:time.sleep(.055)
                    finally:u.mouse_event(4,0,0,0,0)
                    log(f"gameover closed via X (continue not tapped) 反省トークン:{gate['token_reason']}")
                    nav.phase='home';nav.since=nav.ref=None;nav.sent=time.monotonic()-3
                    monitor=R.Monitor();prev=None;stage=None;due=time.monotonic()+1
                    state.config(text='ゲームオーバーを閉じた ｜ 再挑戦を確認中')
                return
            if run and follow.get() and (nav.phase!='play' or delta(patch(im,cfg[6],15),cfg['guard'])>14 or nav.since is not None or detect(norm) in ('reward','home')):
                stage=None
                now=time.monotonic()
                if nav.phase!='play' and now-nav.sent>22:raise ValueError('画面遷移タイムアウト')
                guard=delta(patch(im,cfg[6],15),cfg['guard'])<=14
                if nav.phase=='loading':
                    if now-nav.sent<2:return
                    try:
                        L.validate(norm)
                        if not guard or L.active(norm)!=0 or not all(L.empty(img) for t,img in L.slots13(norm)[L.NCOL:]) or any(L.color(norm,i) is None for i in range(L.NCOL)):
                            raise ValueError()
                    except ValueError:
                        nav.since=None
                        state.config(text='次の盤面を確認中')
                        return
                    if nav.since is None:nav.since=now
                    if now-nav.since<.8:return
                    nav.reset();monitor=R.Monitor();prev=None;due=now;count=0;detector.reset();state.config(text='次のステージを確認')
                    return
                if not guard or nav.phase=='home' or nav.since is not None or detect(norm) in ('reward','home'):
                    target=nav.watch(norm,now)
                    if target and detect(norm)=='home' and not gate['from_reward']:
                        # Re-entering a level from home after a failure
                        # is a restart. Only a reflected restart, a
                        # clear-reward flow, or a genuine first start
                        # (no attempt in progress) may tap the level.
                        if not gate['in_attempt'] and not fire_hist and not L.reflection_token_fresh(gate['token_at'],time.time()):
                            log('ホームから初回開始（進行中の試行なし、リスタートではない）')
                        elif not require_reflection('ホームからレベル再入場（反省なしリスタート防止）'):
                            return
                    if target:
                        x,y,x1,y1=cfg['frame']
                        point=L.screen(cfg['frame'],target[0]*L.W/512,target[1]*L.H/778)
                        latest=L.normalize(ImageGrab.grab().crop(cfg['frame']))
                        if nav.watch(latest,time.monotonic())!=target:return
                        if not valid() or not covers(logical(point),h) or u.GetAsyncKeyState(1)&32768 or any(u.GetAsyncKeyState(k)&0x8001 for k in (27,121)):
                            raise ValueError('画面または入力が変化')
                        u.SetCursorPos(*logical(point))
                        if cursor()!=logical(point) or not covers(logical(point),h) or not valid():raise ValueError('対象外の位置')
                        u.mouse_event(2,0,0,0,0)
                        try:time.sleep(.055)
                        finally:u.mouse_event(4,0,0,0,0)
                        log("画面遷移 "+nav.phase+f" 反省トークン:{gate['token_reason'] or 'なし'}")
                        if nav.phase=='play':gate['from_reward']=True;gate['in_attempt']=False;restarts=0;save_attempt()
                        elif nav.phase=='home':gate['from_reward']=False;save_attempt()
                        nav.clicked(time.monotonic())
                        due=time.monotonic()+.5
                        state.config(text='通常報酬を選択' if nav.phase=='home' else 'レベルを選択')
                        return
                    if nav.phase=='home':
                        state.config(text='ホームのレベル更新待ち')
                        return
                    if not guard:return hold('クリア演出・通常報酬を確認中')
        if mode!=8 and delta(patch(im,cfg[6],15),cfg['guard'])>14:raise ValueError('目印が変化。広告・結果画面等を確認')
        if 'frame' in cfg and urgent.get() and mode in (7,9):
            stamp=time.monotonic()
            try:
                action,details=monitor.check(norm,stamp)
                _,filled,active,_=monitor.last
            except ValueError as err:
                monitor.last=None;stage=None
                return hold(str(err))
            telemetry.config(text=f'棚 {sum(filled)}/5　走行 {active}　入棚検知 {monitor.arrivals}')
            if mode==7 and sum(filled)>=4:
                picks=R.options(norm,active,filled)
                if not picks:return state.config(text='棚から発射できる候補なし')
                _,j,c,rate,l,r=max(picks)
                return state.config(text=f'緊急候補 棚{j+1} 残量{c if c is not None else "?"} 一致{rate}%')
            if mode==9 and action!='normal':
                stage=None
                if action=='wait':return hold('帰還・棚の整列を監視中')
                j,c,rate,mask,active,l,rr=details
                slots[:]=[('new' if i<L.NCOL else 'rack',L.screen(cfg['frame'],*q)) for i,q in enumerate(L.POINTS)];point=slots[L.NCOL+j][1]
                if count>=300:raise ValueError('300手で停止')
                check=ImageGrab.grab(bbox=cfg['frame'])
                fresh=L.normalize(check)
                try:
                    if R.inspect(fresh)!=(active,mask) or not any((i,m,left,right)==(j,c,l,rr) for _,i,m,_,left,right in R.options(fresh,active,mask)):
                        return hold('棚が変化・再確認')
                except ValueError:return hold('棚の再確認')
                if not valid() or not covers(logical(point),h) or u.GetAsyncKeyState(1)&32768 or any(u.GetAsyncKeyState(k)&0x8001 for k in (27,121)):raise ValueError('緊急操作中断')
                # Emergency shots go through loop detection too: this
                # path bypassed it entirely and refired the same rack
                # bobbin forever (level 30, 2026-12-23).
                hit=detector.observe(L.NCOL+j,L.stitch_fraction(fresh),tuple(not m for m in mask),active,
                    tuple(L.color(fresh,i) for i in range(L.NCOL)),rack_amounts(fresh,tuple(not m for m in mask)))
                if hit:
                    report_loop(*hit);return hold(f'ループ検出 ｜ #{hit[0]+1}を除外して別候補へ')
                u.SetCursorPos(*logical(point))
                if cursor()!=logical(point) or not covers(logical(point),h) or not valid():raise ValueError('対象外の位置')
                u.mouse_event(2,0,0,0,0)
                try:time.sleep(.042)
                finally:u.mouse_event(4,0,0,0,0)
                monitor.sent(time.monotonic(),mask,active,rate)
                count+=1;prev=None;due=time.monotonic()+wait;hold_msg=None
                msg=f'緊急 棚{j+1} 残量{c if c is not None else "?"} 一致{rate}% 棚{sum(mask)} 走行{active} 手数{count}'
                log(msg);fire_hist.append((time.strftime('%H:%M:%S'),'緊急',j+1,rate,sum(mask),active,L.color(fresh,L.NCOL+j)));del fire_hist[:-30];note_first_shot();state.config(text=msg)
                return
        if mode==9 and time.monotonic()<due:return
        r=max(5,width//29)
        if 'frame' in cfg:
            try:
                live=L.active(norm)
                pick,vac,needs=L.plan(norm)
            except ValueError as e:
                # No safe candidate at all (e.g. every front bobbin is
                # rear-tethered and the rack is empty) is a genuine
                # stuck board: let it reach the restart handler instead
                # of holding forever.
                if mode==9 and '安全に出せる候補なし' in str(e):raise
                if mode!=8:return hold(str(e))
                log(f'F8 fallback fire slot1: {e}')
                live=0;pick=(0,0,0,0);vac=[True]*5;needs=[0]*8
            if prev and live>=3:
                old,oldlive,oldvac,oldidx=prev
                if live==oldlive and oldvac==vac and oldidx==pick[1] and not L.changed(old,small):
                    return hold('発射反映待ち')
            idx=pick[1]
            slots[:]=[('new' if i<L.NCOL else 'rack',L.screen(cfg['frame'],*q)) for i,q in enumerate(L.POINTS)];note='棚から再発射' if idx>=L.NCOL else f'新規 最大{needs[idx]}個帰還'
            rates=L.LAST_RATES or [None]*3  # plan() already computed these; recomputing halved fire rate
            row=' / '.join('—' if v is None else f'{v}%' for v in rates[:L.NCOL])
            info.config(text=f'走行{live} ｜ 空き{sum(vac)} ｜ {note}\n先頭 左・中央・右の外周一致率  {row}\n反省適応{L.ADAPT.get("attempt",0)}回目 peel{L.ADAPT.get("peel_margin")} 空き確保{L.ADAPT.get("free_reserve")} ペナルティ{L.ADAPT.get("penalties")} 累計リスタート{gate["total_restarts"]}回')
        else:pick=solve(b,[(t,patch(im,p,r)) for t,p in slots],blocked)
        if not pick:
            if mode!=8:raise ValueError('候補なし。クリア・特殊色・配置を確認')
            pick=(0,0,0,0)
        _,j,k,hits=pick
        p=slots[j][1]
        tile=patch(im,p,2*r).resize((78,78))
        ImageDraw.Draw(tile).ellipse((34,34,44,44),outline='white',width=2)
        preview.image=ImageTk.PhotoImage(tile);preview.config(image=preview.image)
        state.config(text=f"候補 #{j+1} {p}  一致 {hits}{'%' if 'frame' in cfg else ''}  実行 {count}")
        if mode==7:return
        if count>=300:raise ValueError('300手で停止')
        if not valid() or u.GetAsyncKeyState(1)&32768 or u.GetAsyncKeyState(27)&32768:raise ValueError('入力中断')
        if mode==9:
            sig=(j,k)  # live/vac change every shot; including them forced a re-confirm hold each time
            if stage is None:
                pass  # first move / after fire: fire immediately
            elif count>0 and (stage[0]!=sig or time.monotonic()-stage[1]>2.5):
                stage=(sig,time.monotonic())
                return hold('発射候補を確認中')
            elif time.monotonic()-stage[1]<.08:return
            stage=None
        for i in range(6 if mode==8 else 0):
            time.sleep(.06)
            if any(u.GetAsyncKeyState(k)&0x8001 for k in (27,121)) or u.GetForegroundWindow()!=h:raise ValueError('中断')
        if mode!=8 and live>=3:
            # Only re-verify when the rail already has 3+ bobbins. Below
            # that, settled/active rechecks waited for every bobbin to
            # return before firing the next, keeping the rail at 1.
            now=ImageGrab.grab()
            after=L.normalize(now.crop(cfg['frame']))
            try:
                if L.active(after)!=live or not L.settled(norm,after):return hold('走行数・棚の再確認中')
                nxt=L.plan(after)
            except ValueError as e:return hold(str(e))
            if nxt[0][1:3]!=pick[1:3] or nxt[1:]!=(vac,needs):return hold('候補の再評価中')
            if delta(patch(now,p,r),patch(im,p,r))>18 or delta(patch(now,cfg[6],15),cfg['guard'])>14 or not valid() or any(u.GetAsyncKeyState(k)&32768 for k in (27,121)):
                return hold('画面変化・再確認中')
        if not covers(logical(p),h):
            toggle_compact(True);root.geometry("+4+40");root.update_idletasks();time.sleep(0.15)
            u.SetForegroundWindow(h);time.sleep(0.2)
        if mode==9 and 'frame' in cfg:
            hit=detector.observe(j,L.stitch_fraction(norm),tuple(vac),live,
                tuple(L.color(norm,i) for i in range(L.NCOL)),rack_amounts(norm,tuple(vac)))
            if hit:
                report_loop(*hit);return hold(f'ループ検出 ｜ #{hit[0]+1}を除外して別候補へ')
        u.SetCursorPos(*logical(p))
        if cursor()!=logical(p) or not covers(logical(p),h):raise ValueError('クリック先を確認できません')
        u.mouse_event(2,0,0,0,0)
        try:time.sleep(.055)
        finally:u.mouse_event(4,0,0,0,0)
        log(f"通常 #{j+1} 空き{sum(vac)} 走行{live}");count+=1;due=time.monotonic()+wait;hold_msg=None
        try:fire_hist.append((time.strftime('%H:%M:%S'),'通常',j+1,rates[j] if j<len(rates) else None,sum(vac),live,L.color(norm,j) if 'frame' in cfg else None))
        except Exception:fire_hist.append((time.strftime('%H:%M:%S'),'通常',j+1,None,sum(vac),live))
        del fire_hist[:-30];note_first_shot()
        if mode==9:
            prev=(small,live,vac,j);due=time.monotonic()+wait;run=True
            state.config(text=f'自動実行中 {count}/300　候補 #{j+1}')

    def capture(tag):
        try:
            folder=Path(__file__).with_name('diag');folder.mkdir(exist_ok=True)
            name=time.strftime('%Y%m%d-%H%M%S-')+tag+'.png'
            ImageGrab.grab().save(folder/name);log('diag '+name)
            return name
        except Exception:
            return None
    def rack_amounts(im,vac):
        out=[]
        for i in range(5):
            if vac[i]:out.append(0)
            else:
                v=R.remaining(im,i);out.append(v if isinstance(v,int) and v>=0 else -1)
        return tuple(out)
    def report_loop(blocked_pick,reason):
        nonlocal loop_reported
        log(f'LOOP DETECTED blocked=#{blocked_pick+1} '+reason)
        if '停滞エスカレーション' in reason:
            capture('stagnation')
            try:
                Path(__file__).with_name('loop-report.txt').write_text(
                    time.strftime('%Y-%m-%d %H:%M:%S ')+reason+'\n',encoding='utf-8')
            except Exception:pass
            restart_level(reason)
        if time.monotonic()-loop_reported<=45:
            state.config(text=f'ループ検出 ｜ #{blocked_pick+1}を除外（報告は間引き中）');return
        loop_reported=time.monotonic()
        shot=capture('loop')
        log('LOOP DETECTED '+reason+f' shot={shot}')
        try:
            Path(__file__).with_name('loop-report.txt').write_text(
                time.strftime('%Y-%m-%d %H:%M:%S ')+reason+f'\nblocked=#{blocked_pick+1}\nshot=diag/{shot}\n',encoding='utf-8')
        except Exception:pass
        state.config(text='ループ検出 ｜ 全画面スクショ保存済み、別候補へ')
    def note_first_shot():
        gate['in_attempt']=True
        if gate['token_at']:
            log(f"反省済みリスタート後の初手（反省理由:{gate['token_reason']}、適応{L.ADAPT.get('attempt',0)}回目を反映して再開）")
            gate['token_at']=0.0;gate['token_reason']=''
        save_attempt()
    def require_reflection(reason,shot_tag='before-restart'):
        # Hard update gate (0.90): reflection at version X blocks
        # EVERY restart tap until the program is actually updated
        # past X. No update, no restart -- absolutely.
        if gate.get('pending_version'):
            if L.update_gate_allows(gate['pending_version'],VERSION):
                log(f"アプデ確認 {gate['pending_version']}->{VERSION} ｜ 反省を反映してリスタート許可 理由:{gate['pending_reason']}")
                gate['token_at']=time.time();gate['token_reason']=gate['pending_reason']
                gate['pending_version']='';gate['pending_reason']='';gate['pending_at']=0.0
                save_attempt();return True
            state.config(text=f"反省済み・アプデ待ち（{gate['pending_version']}のままではリスタートしません）｜ {gate['pending_reason'][:50]}")
            return False
        if L.reflection_token_fresh(gate['token_at'],time.time()):
            return True
        shot=capture(shot_tag)
        return reflect_and_adapt(reason,shot)
    def reflect_and_adapt(reason,shot=None):
        """Mandatory reflection gate (0.84, user rule 2026-12-23):
        analyse the failed attempt, apply a strategy change for the
        next attempt, and record both BEFORE any restart/retry tap.
        Returns True only when reflection+adaptation succeeded."""
        try:
            import copy as _copy
            before=_copy.deepcopy(L.ADAPT)
            diag,action=L.reflect(reason,fire_hist)
            if not L.adapt_changed(before,L.ADAPT):
                raise RuntimeError('反省しても戦略が変わっていない')
            saved=json.loads(Path(__file__).with_name('reflection-state.json').read_text(encoding='utf-8'))
            if saved.get('attempt')!=L.ADAPT.get('attempt'):
                raise RuntimeError('反省適応が保存されていない')
            txt=(time.strftime('%Y-%m-%d %H:%M:%S ')+f'REFLECTION version={VERSION} reason={reason} shot=diag/{shot}\n'
                 f'反省: {diag}\n改善(次回に反映済み): {action}\n'
                 f'直近発射: '+', '.join(f'{x[0]} {x[1]}#{x[2]} 一致{x[3]}% 空き{x[4]} 走行{x[5]}' for x in fire_hist[-20:])+'\n')
            Path(__file__).with_name('reflection-report.txt').write_text(txt,encoding='utf-8')
            with Path(__file__).with_name('reflection-history.txt').open('a',encoding='utf-8') as fp:fp.write(txt+'---\n')
            log('REFLECTION '+diag+' / '+action)
            # Do NOT issue a restart token yet: pending until update.
            gate['token_at']=0.0;gate['token_reason']=''
            gate['pending_version']=VERSION;gate['pending_reason']=reason;gate['pending_at']=time.time()
            save_attempt();adapt_title()
            log(f'UPDATE GATE: 反省済み。{VERSION}のままではリスタートしない。次のバージョンへのアプデ待ち')
            state.config(text=f"反省済み・アプデ待ち（適応{L.ADAPT.get('attempt',0)}回目）｜ {VERSION}のままではリスタートしません")
            return False
        except Exception as e:
            log(f'REFLECTION FAILED, restart blocked: {e}')
            state.config(text='反省の記録に失敗 ｜ リスタートしません')
            return False
    def restart_level(reason):
        """Stuck -> reflect+adapt -> gear -> quit to home; nav then
        re-enters the level. No reflection, no restart (0.84).
        Never clicks coin buttons (+bobbin/shuffle are coin dialogs)."""
        nonlocal count,prev,due,restarts,monitor,stage,hold_msg
        if 'frame' not in cfg or restarts>=30:return False
        if not require_reflection(reason):return False
        h=cfg['win']
        if h!=u.GetForegroundWindow():return False
        x,y,r,d=cfg['frame'];w,hh=r-x,d-y
        def tap(fx,fy):
            point=(x+round(fx*w),y+round(fy*hh))
            if not covers(logical(point),h):return False
            u.SetCursorPos(*logical(point));time.sleep(.15)
            u.mouse_event(2,0,0,0,0)
            try:time.sleep(.055)
            finally:u.mouse_event(4,0,0,0,0)
            return True
        tap(.95,.17);time.sleep(.4)          # close any coin dialog
        if not tap(.80,.92):return False     # gear
        time.sleep(.8)
        if not tap(.50,.79):return False     # quit
        # Dialog animation can take >0.8s; poll up to 3s instead of
        # one check (missing it left a static dialog nobody handled).
        for _ in range(10):
            time.sleep(.3)
            try:
                if detect(L.normalize(ImageGrab.grab().crop(cfg['frame'])))=='retire':
                    if not tap(.493,.588):return False  # やめる (confirm)
                    log('retire confirmed in restart_level')
                    break
            except Exception as e:
                log(f'retire confirm check failed: {e}');break
        restarts+=1;gate['total_restarts']=int(gate.get('total_restarts',0))+1;gate['in_attempt']=False;save_attempt()
        count=0;prev=None;stage=None;hold_msg=None
        monitor=R.Monitor();nav.phase='home';nav.since=nav.ref=None;nav.sent=time.monotonic()-3
        due=time.monotonic()+1
        log(f"リスタート 累計{gate['total_restarts']}回目（連続{restarts}回目）反省済み 理由:{reason}")
        state.config(text=f"反省・改善反映済みでリスタート（累計{gate['total_restarts']}回目・適応{L.ADAPT.get('attempt',0)}回目）")
        return True
    def poll():
        nonlocal held,count,fail,run,due,restarts,auto_next,manual_stop,update_check_at
        started=time.monotonic()
        try:
            if gate.get('pending_version') and not L.update_gate_allows(gate['pending_version'],VERSION):
                # Absolute block: no shots, no restart taps, no auto
                # re-register loop while waiting for the update.
                # Only F10/Esc stop and the periodic update check run.
                if 10 in {i for i in range(1,12) if u.GetAsyncKeyState(111+i)&32768} or u.GetAsyncKeyState(27)&32768:
                    manual_stop=True;stop('停止しました')
                state.config(text=f"反省済み・アプデ待ち（{gate['pending_version']}のままではリスタートしません）｜ {gate['pending_reason'][:50]}")
                if time.monotonic()>=update_check_at:
                    update_check_at=time.monotonic()+30
                    log('UPDATE GATE: アプデ確認中（新版があれば自動更新して再開）')
                    self_update()
                root.after(200,poll);return
            down={i for i in range(1,12) if u.GetAsyncKeyState(111+i)&32768}
            new=down-held;held=down
            keep_on_top()
            if 10 in down or u.GetAsyncKeyState(27)&32768:
                manual_stop=True;stop('停止しました')
            elif 6 in new:toggle_compact()
            elif new:
                k=min(new)
                if k in (7,) or (k in (8,9) and 'frame' not in cfg):
                    setup(7)
                    if k==8:
                        move(8)
                    elif k==9:
                        run=True;fail=0;due=time.monotonic();log('F9 start after setup（再開、リスタートではない）');move(9)
                    else:
                        for attempt in range(15):
                            try:move(7);break
                            except L.Wait:
                                if attempt==14:raise
                                time.sleep(.2)
                elif k in (8,9):
                    stop('確認中');count=fail=0
                    if k==9:
                        run=True;due=max(due,time.monotonic());log('F9 start（再開、リスタートではない）')
                        move(k)
                    else:
                        for attempt in range(15):
                            try:move(k);break
                            except L.Wait:
                                if attempt==14:raise
                                time.sleep(.2)
                elif k==11:setup(k)
            elif run:
                if u.GetForegroundWindow()!=cfg['win']:stop('前面が変わったため停止');auto_next=time.monotonic()+3
                elif urgent.get() or time.monotonic()>=due:move(9)
            elif not manual_stop and time.monotonic()>=auto_next:
                # Auto register + start: synthetic F7/F9 may not reach us.
                auto_next=time.monotonic()+5
                try:
                    setup(7);run=True;fail=0;due=time.monotonic();log('auto start（再開、リスタートではない）');move(9)
                except Exception as e:
                    if '安全に出せる候補なし' in str(e) and restart_level(str(e)):
                        run=True;due=time.monotonic()
                    else:
                        run=False;state.config(text='設定待ち ｜ BlueStacksを前面にして盤面を表示');log(f'auto wait: {e}')
        except Exception as e:
            msg=str(e);log('確認 '+msg)
            if not isinstance(e,ValueError):
                import traceback;log(traceback.format_exc())
            stuck='安全に出せる候補なし' in msg
            if run and stuck and restart_level(msg):
                run=True
            else:
                if run:capture('stopped')
                stop('停止 ｜ '+msg)
        root.after(max(5,30-int((time.monotonic()-started)*1000)) if run else 50,poll)
    poll();root.mainloop()
if __name__=='__main__':main()
