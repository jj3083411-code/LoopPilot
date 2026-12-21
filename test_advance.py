from advance import *
import sys
from pathlib import Path
def frame(i):return Image.open(Path(sys.argv[1])/('%03d.png'%i)).convert('RGB')
from layout import normalize
states={}
nav=Advance()
actions=[]
for i in range(1,243):
    im=normalize(frame(i))
    kind=detect(im)
    if kind!='other':states.setdefault(kind,[]).append(i)
    action=nav.watch(im,i*.25)
    if action:actions.append(action);nav.clicked(i*.25)
print(states,actions)
assert actions==[(152,638)]
assert not any(i<227 or i>=238 for group in states.values() for i in group)
for i in range(243,265):
    action=nav.watch(normalize(frame(237)),i*.25)
    if action:actions.append(action);nav.clicked(i*.25)
assert actions==[(152,638),(256,618)]
print('held home:',actions)
assert Advance().watch(frame(237),10)==None
