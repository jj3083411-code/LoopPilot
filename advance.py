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
    dark=a.max(2)<90
    # No lives (ライフ切れ, level34 2026-12-23 03:17): blue dialog,
    # red heart 0, green 補充900 (NEVER tap), blue 無料ライフ+1 button
    # below it. Misread as gameover/retry before; the blue free-life
    # button under the green one distinguishes it.
    if (green[420:500,100:410].mean()>.35
        and blue[500:600,100:410].mean()>.35
        and red[200:340,180:340].mean()>.22
        and white[210:390,60:450].mean()>.60
        and blue[110:190,60:450].mean()>.35):
        return 'nolife'
    # Retry (クリア失敗): same dialog/button, but a big red broken heart
    # in the centre. Tapping the green button here restarts for free.
    # Blue-dialog retry variant (level34, 2026-12-23 03:15): same
    # blue header/white card as gameover, red broken heart centre.
    # Dark-only check fell through to 'gameover', so the X was tapped
    # every second forever instead of the free retry button.
    if (green[420:500,100:410].mean()>.35
        and red[280:420,180:340].mean()>.22
        and (dark[100:180,50:450].mean()>.3
             or (blue[110:190,60:450].mean()>.35
                 and white[210:390,60:450].mean()>.30))):
        return 'retry'
    # Game over: red X top-right, big green continue (900 coins).
    # Never click continue; loop.py records a reflection and taps only the X.
    # Blue-dialog variant (level33, 2026-12-23 03:08): '本当にいいですか？'
    # blue header + white card + green 続行900 + 400JPY offer below.
    # Dark-header-only check missed it -> 'other' -> hold/re-register
    # loop for minutes on a static game-over dialog (no reflection).
    if (green[420:500,100:410].mean()>.35
        and red[90:150,430:500].mean()>.07
        and (dark[100:180,50:450].mean()>.3
             or (blue[110:190,60:450].mean()>.35
                 # Real frame crop measured white=.382 (0.91 still
                 # missed); .40 was calibrated on a window screenshot.
                 and white[210:390,60:450].mean()>.30))):
        return 'gameover'
    # Retire confirmation (gear -> quit -> '本当にいいですか？' dialog,
    # level 31, 2026-12-23): blue header, white card, big red 'やめる'
    # button. The board behind is dimmed, so validate() failed with
    # '歯車・追加枠が見つかりません' and auto-run held/re-registered
    # forever instead of confirming the retire it had just started.
    # Checkpoint variant (level33, 2026-12-23): header is red/pink,
    # not blue ('チェックポイントの進行状況 4/6がリセットされます').
    # Blue-only header missed it and hold/re-register looped forever
    # on a static dialog. No green button distinguishes it from
    # gameover/retry.
    if ((blue[110:190,60:450].mean()>.35 or red[100:190,60:450].mean()>.35)
        and white[210:390,60:450].mean()>.40
        and red[410:490,100:410].mean()>.35
        and green[410:500,100:410].mean()<.10):
        return 'retire'
    # Interstitial ad after restart/clear (2026-12-23): dark overlay,
    # green install button centre, small x at top-right (~870,60 in
    # 1009x1536). Only the x is ever tapped; never install/purchase.
    if dark.mean()>.75 and green[400:460,180:330].mean()>.2:
        return 'ad'
    # Ad endcard (2026-12-23 Testora): dark overlay, blue CTA centre,
    # x top-right. Only the x is tapped; never the CTA/install.
    if dark.mean()>.70 and blue[420:480,120:390].mean()>.15:
        return 'ad'
    # Light playable ad (2026-12-23 level32): beige full-screen, red
    # targets, no dark overlay / green install button, so it fell to
    # 'other' and hold/recovery looped forever. Board screens are
    # never 85%+ near-white beige.
    if white.mean()>.60 and dark.mean()<.15:
        return 'adlight'
    if (green[510:600,40:250].mean()>.3
        and blue[510:600,260:470].mean()>.25
        and gold[180:340,160:350].mean()>.15):
        return 'reward'
    # Home level button is green normally but dark navy on super-hard.
    pink=(r>140)&(b>70)&(g<110)&(r>g+70)
    if (blue[650:760,0:512].mean()>.25
        and (green[530:630,120:390].mean()>.25
             or dark[530:630,120:390].mean()>.15
             or pink[530:630,120:390].mean()>.25)):
        return 'home'
    return 'other'

def ad_close_ready(im):
    # The x glyph (bright pixels) must actually be shown; tapping the
    # corner during an ad countdown could open the store instead.
    a=pixels(im)
    return (a[20:40,430:455].min(2)>80).mean()>.015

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
            if scene=='home':
                if self.since is None:self.since=now
                if now-self.since>=1.0:return (256,580)
                return None
            if scene!='reward':
                self.since=None
                return None
            if self.since is None:self.since=now
            if now-self.since>=.36:return (152,555)
        elif self.phase=='home':
            if scene!='home':
                self.since=self.ref=None
                return None
            sig=signature(im)
            if (self.ref is None or (sig[0]!=self.ref[0]).mean()>.024
                or np.abs(sig[1]-self.ref[1]).mean()>12):
                self.since=now
                self.ref=sig
            # Home has animated timers; signature may never settle.
            if now-self.sent>=4:return (256,580)
            if now-self.since>=1.6 and now-self.sent>=3:return (256,580)
        return None
    def clicked(self,now):
        self.phase={'play':'home','home':'loading'}[self.phase]
        self.sent=now
        self.since=self.ref=None
