import loop as M,tkinter as tk,ctypes as c,time
from PIL import ImageTk,Image
from unittest.mock import MagicMock
import sys
from pathlib import Path
from test_rescue import fill,frame
u=MagicMock()
c.windll=MagicMock(user32=u)
u.GetForegroundWindow.return_value=99
u.GetAncestor.side_effect=lambda x,y:x
u.WindowFromPoint.return_value=99
u.GetSystemMetrics.return_value=3000
pt=[0,0]
def get(p):p._obj.x,p._obj.y=pt
u.GetCursorPos.side_effect=get
def setp(x,y):pt[:]=[x,y]
u.SetCursorPos.side_effect=setp
def rect(h,p):
 p._obj.left=0;p._obj.top=0;p._obj.right=1009;p._obj.bottom=1536
 return 1
u.GetWindowRect.side_effect=rect
root=MagicMock()
tk.Tk=lambda:root
tk.Label=tk.Spinbox=tk.Checkbutton=tk.BooleanVar=MagicMock()
tk.Label.return_value.get.return_value='1.2'
ImageTk.PhotoImage=MagicMock()
M.ImageGrab.grab=lambda bbox=None:current
M.log=print
u.GetAsyncKeyState.return_value=0
M.main()
poll=root.after.call_args.args[1]
def press(k=0):
 u.GetAsyncKeyState.side_effect=lambda v:32768 if k and v==111+k else 0
 poll()
 print(tk.Label.return_value.config.call_args)
current=frame(1)
press(1)
pt[:]=[1008,1535]
press(3)
press(9)
time.sleep(.26);press()
print(u.mouse_event.call_count,pt)
assert u.mouse_event.call_count==2
current=fill()
press();press()
print(u.mouse_event.call_count,pt)
assert u.mouse_event.call_count==4 and pt[1]==1038
press();press();press(10)
assert u.mouse_event.call_count==4
