"""Noninterlaced 8-bit RGB/RGBA screenshots, stdlib only."""
import struct,zlib,collections

def rgb_pixels(data):
    if data[:8]!=b'\x89PNG\r\n\x1a\n': raise ValueError('Not PNG')
    pos=8; raw=[]; w=h=channels=None
    while pos+12<=len(data):
        n=struct.unpack_from('>I',data,pos)[0]
        typ=data[pos+4:pos+8]; payload=data[pos+8:pos+8+n]
        if typ==b'IHDR':
            w,h,depth,color,comp,flt,inter=struct.unpack('>IIBBBBB',payload)
            if depth!=8 or color not in (2,6) or inter: raise ValueError('Unsupported PNG format')
            channels=3 if color==2 else 4
        if typ==b'IDAT':raw.append(payload)
        if typ==b'IEND':break
        pos+=12+n
    if not w or not h or not channels:raise ValueError('No image header')
    decoded=zlib.decompress(b''.join(raw)); stride=w*channels
    if len(decoded)!=(stride+1)*h:raise ValueError('Unexpected PNG row bytes')
    rows=[];prior=bytearray(stride);idx=0
    def paeth(a,b,c):
        p=a+b-c; da,db,dc=abs(p-a),abs(p-b),abs(p-c)
        return a if da<=db and da<=dc else b if db<=dc else c
    for _ in range(h):
        f=decoded[idx];idx+=1;row=bytearray(decoded[idx:idx+stride]);idx+=stride
        for i in range(stride):
            a=row[i-channels] if i>=channels else 0;b=prior[i];c=prior[i-channels] if i>=channels else 0
            pred=0 if f==0 else a if f==1 else b if f==2 else (a+b)//2 if f==3 else paeth(a,b,c) if f==4 else None
            if pred is None:raise ValueError('Invalid PNG filter')
            row[i]=(row[i]+pred)&255
        rows.append(row);prior=row
    return w,h,channels,rows

def icon_ink(png,bounds):
    w,h,c,rows=rgb_pixels(png)
    x1,y1,x2,y2=bounds
    # central half of declared touch area; exclude unrelated borders/adjacent controls
    pad_x=(x2-x1)//4;pad_y=(y2-y1)//4
    x1,x2=x1+pad_x,min(w,x2-pad_x)
    y1,y2=y1+pad_y,min(h,y2-pad_y)
    points=[tuple(rows[y][x*c:x*c+3]) for y in range(y1,y2) for x in range(x1,x2)]
    if not points:raise ValueError('Empty icon crop')
    bg=collections.Counter(points).most_common(1)[0][0]
    return sum(max(abs(p[i]-bg[i]) for i in range(3))>=55 for p in points),len(points)

def self_test():
    def png(ink):
        w=h=48
        def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
        data=b''.join(b'\0'+b''.join((b'\0\0\0' if ink and 19<=x<29 and 18<=y<30 else b'\xff\xff\xff') for x in range(w)) for y in range(h))
        return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data))+chunk(b'IEND',b'')
    assert icon_ink(png(False),(0,0,48,48))[0]==0
    assert icon_ink(png(True),(0,0,48,48))[0]==120
    print('PIXEL QC 2/2 PASS (synthetic blank/visible fixtures)')
if __name__=='__main__':self_test()
