"""Architectural drawing commands and the cold image, shared with acceptance tests."""
from program import load,ri,rr,store,branch
# As in V4, rows 0..5 compute the numeric output N+10. Use its low 3 bits as X.
WORDS=[load(1,32),ri(2,1,1),ri(1,0,7),ri(3,1,2),rr(1,2,3),store(1,36),
       ri(2,1,7,7),rr(2,2,2),rr(2,2,2),rr(2,2,2),ri(2,2,14*128+3),store(2,40),
       branch(0,0,-12)]+[0x13]*3
# Bottom-up. bit 0 is the left edge when facing west.
ROWS=[0xffff,0xc39f,0x819e,0x8118,0x0010,0,0,0,0,0x1c00,0,0,0,0,
      0x000e,0,0,0,0x4000,0x1000,0x4002,0x0004,0x0002,0]
X,Y,P=6,10,0x27
KEYS=('left','right','up','down','turn','stamp','home')
class Screen:
    def __init__(self):
        self.x,self.y,self.p,self.en=X,Y,P,1
        self.bg=ROWS.copy()
    def layers(self):
        sprite=[0]*24
        for j in range(4):
            if self.en and self.y+j<24:sprite[self.y+j]=((self.p>>(j*4)&15)<<self.x)&65535
        return [a|b for a,b in zip(sprite,self.bg)],int(any(a&b for a,b in zip(sprite,self.bg)))
    def send(self,w):
        if w in KEYS:
            if w=='up' and self.y<20:self.y+=1
            if w=='down' and self.y:self.y-=1
            if w=='left' and self.x:self.x-=1
            if w=='right' and self.x<12:self.x+=1
            if w=='turn':self.p=sum((self.p>>(4*y+x)&1)<<(4*(3-x)+y) for x in range(4) for y in range(4))
            if w=='stamp':self.send(5)
            if w=='home':self.send(7)
            return
        op=w&7;r=(w>>3)&31;d=(w>>8)&65535
        if op==0:self.bg=[0]*24
        if op==1 and r<24:self.bg[r]=d
        if op==2 and r<24:
            i=d&15
            self.bg[r]=(self.bg[r]&~(1<<i))|((d>>4&1)<<i)
        if op==3:self.x,self.y,self.en=r&15,w>>7&31,1
        if op==4:self.p,self.en=w>>3&65535,1
        if op==5:self.bg=self.layers()[0]
        if op==6:self.en=0
        if op==7:self.x,self.y,self.p,self.en=X,Y,P,1

