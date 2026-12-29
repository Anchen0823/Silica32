def ri(d,a,v,fun=0):return ((v&4095)<<20)|(a<<15)|(fun<<12)|(d<<7)|0x13
def rr(d,a,b,fun=0):return (b<<20)|(a<<15)|(fun<<12)|(d<<7)|0x33
def load(d,addr):return addr<<20|0x2003|d<<7
def store(r,addr):return ((addr>>5)<<25)|(r<<20)|0x2023|((addr&31)<<7)
def branch(a,b,rel,ne=0):
    v=(rel*4)&8191
    return (v>>12)<<31|((v>>5)&63)<<25|b<<20|a<<15|ne<<12|((v>>1)&15)<<8|((v>>11)&1)<<7|0x63
demo=[
load(1,32),      # sample input
store(1,36),     # copy to screen
ri(2,1,1),       # increment
store(2,0),      # RAM[0]
load(3,0),
store(3,16),     # drive[0]
load(2,16),
store(2,36),     # display input + 1
branch(0,0,-8)   # repeat
]+[ri(0,0,0)]*7
stress=[
ri(1,0,-1),ri(2,1,1),branch(2,0,2),ri(2,0,13),ri(2,0,7),rr(3,1,2,4),
rr(3,3,2,6),ri(1,3,15,7),store(1,12),load(2,12),store(2,28),load(3,28),
rr(2,3,1),store(2,36),branch(2,1,2,1),branch(0,0,1)]


