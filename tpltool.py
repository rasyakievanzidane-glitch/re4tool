import sys, struct, os
import numpy as np
from PIL import Image

FMT = {"I8":1,"IA8":3,"RGB565":4,"RGB5A3":5,"RGBA32":6,"CMPR":14}
NAME = {v:k for k,v in FMT.items()}

def tile16(a):
    h,w = a.shape
    return a.reshape(h//4,4,w//4,4).transpose(0,2,1,3)

def untile16(t,h,w):
    return t.transpose(0,2,1,3).reshape(h,w)

def pad4(img):
    w,h = img.size
    W,H = (w+3)//4*4,(h+3)//4*4
    if (W,H)==(w,h): return img
    n = Image.new("RGBA",(W,H),(0,0,0,0)); n.paste(img,(0,0)); return n

def encode(img, fmt):
    img = pad4(img.convert("RGBA"))
    a = np.array(img).astype(np.uint16)
    h,w = a.shape[:2]
    R,G,B,A = a[...,0],a[...,1],a[...,2],a[...,3]
    if fmt == "RGB5A3":
        opaque = 0x8000 | ((R>>3)<<10) | ((G>>3)<<5) | (B>>3)
        trans = ((A>>5)<<12) | ((R>>4)<<8) | ((G>>4)<<4) | (B>>4)
        px = np.where(A==255, opaque, trans).astype(">u2")
        return tile16(px).tobytes()
    if fmt == "RGB565":
        px = (((R>>3)<<11)|((G>>2)<<5)|(B>>3)).astype(">u2")
        return tile16(px).tobytes()
    if fmt == "RGBA32":
        out = bytearray()
        for ty in range(h//4):
            for tx in range(w//4):
                t = a[ty*4:ty*4+4, tx*4:tx*4+4].reshape(16,4)
                ar = np.stack([t[:,3],t[:,0]],1).astype(np.uint8)
                gb = np.stack([t[:,1],t[:,2]],1).astype(np.uint8)
                out += ar.tobytes() + gb.tobytes()
        return bytes(out)
    raise ValueError("Encode %s belum didukung" % fmt)

def c565(v):
    r,g,b = (v>>11)&31,(v>>5)&63,v&31
    return ((r<<3)|(r>>2),(g<<2)|(g>>4),(b<<3)|(b>>2))

def decode(data, fmt, w, h):
    W,H = (w+3)//4*4,(h+3)//4*4
    if fmt in ("RGB5A3","RGB565"):
        px = np.frombuffer(data[:W*H*2],">u2").astype(np.uint32)
        px = untile16(px.reshape(H//4,W//4,4,4),H,W)
        out = np.zeros((H,W,4),np.uint8)
        if fmt == "RGB565":
            for i,(s,m) in enumerate(((11,31),(5,63),(0,31))):
                c = (px>>s)&m
                bits = 5 if m==31 else 6
                out[...,i] = ((c<<(8-bits))|(c>>(2*bits-8))).astype(np.uint8)
            out[...,3] = 255
        else:
            op = (px&0x8000)!=0
            r5,g5,b5 = (px>>10)&31,(px>>5)&31,px&31
            r4,g4,b4,a3 = (px>>8)&15,(px>>4)&15,px&15,(px>>12)&7
            out[...,0] = np.where(op,(r5<<3)|(r5>>2),r4*17).astype(np.uint8)
            out[...,1] = np.where(op,(g5<<3)|(g5>>2),g4*17).astype(np.uint8)
            out[...,2] = np.where(op,(b5<<3)|(b5>>2),b4*17).astype(np.uint8)
            out[...,3] = np.where(op,255,(a3<<5)|(a3<<2)|(a3>>1)).astype(np.uint8)
        return Image.fromarray(out,"RGBA").crop((0,0,w,h))
    if fmt == "RGBA32":
        out = np.zeros((H,W,4),np.uint8); p = 0
        for ty in range(H//4):
            for tx in range(W//4):
                ar = np.frombuffer(data[p:p+32],np.uint8).reshape(16,2)
                gb = np.frombuffer(data[p+32:p+64],np.uint8).reshape(16,2); p += 64
                t = np.stack([ar[:,1],gb[:,0],gb[:,1],ar[:,0]],1).reshape(4,4,4)
                out[ty*4:ty*4+4, tx*4:tx*4+4] = t
        return Image.fromarray(out,"RGBA").crop((0,0,w,h))
    if fmt == "CMPR":
        W,H = (w+7)//8*8,(h+7)//8*8
        out = np.zeros((H,W,4),np.uint8); p = 0
        for by in range(0,H,8):
            for bx in range(0,W,8):
                for sy,sx in ((0,0),(0,4),(4,0),(4,4)):
                    c0,c1 = struct.unpack(">HH",data[p:p+4])
                    idx = data[p+4:p+8]; p += 8
                    a,b = c565(c0),c565(c1)
                    if c0 > c1:
                        pal = [a+(255,),b+(255,),
                               tuple((2*x+y)//3 for x,y in zip(a,b))+(255,),
                               tuple((x+2*y)//3 for x,y in zip(a,b))+(255,)]
                    else:
                        pal = [a+(255,),b+(255,),
                               tuple((x+y)//2 for x,y in zip(a,b))+(255,),(0,0,0,0)]
                    for r in range(4):
                        for c in range(4):
                            i = (idx[r]>>(6-2*c))&3
                            out[by+sy+r, bx+sx+c] = pal[i]
        return Image.fromarray(out,"RGBA").crop((0,0,w,h))
    raise ValueError("Format %s belum didukung" % fmt)

def read_tpl(path):
    d = open(path,"rb").read()
    magic,n,tbl = struct.unpack(">III",d[:12])
    if magic != 0x0020AF30: raise ValueError("Bukan file TPL")
    res = []
    for i in range(n):
        ih,ph = struct.unpack(">II",d[tbl+i*8:tbl+i*8+8])
        h,w,f,off = struct.unpack(">HHII",d[ih:ih+12])
        res.append((w,h,f,off,d))
    return res

def write_tpl(path, img, fmt):
    data = encode(img, fmt)
    w0,h0 = img.size
    hdr = struct.pack(">III",0x0020AF30,1,0x0C)
    hdr += struct.pack(">II",0x14,0)
    hdr += struct.pack(">HHIIIIIIfBBBB",h0,w0,FMT[fmt],0x40,0,0,1,1,0.0,0,0,0,0)
    hdr = hdr.ljust(0x40,b"\0")
    open(path,"wb").write(hdr+data)

def tpl_info(path):
    return ["%d: %dx%d %s" % (i,w,h,NAME.get(f,"fmt%d"%f))
            for i,(w,h,f,off,d) in enumerate(read_tpl(path))]

def tpl_to_png(path, outdir):
    base = os.path.join(outdir, os.path.splitext(os.path.basename(path))[0])
    res = []
    for i,(w,h,f,off,d) in enumerate(read_tpl(path)):
        out = "%s_%d.png" % (base,i)
        decode(d[off:],NAME[f],w,h).save(out)
        res.append("%s (%s)" % (os.path.basename(out), NAME[f]))
    return res

def png_to_tpl(path, outdir, fmt):
    out = os.path.join(outdir, os.path.splitext(os.path.basename(path))[0]+".tpl")
    write_tpl(out, Image.open(path), fmt)
    return out

if __name__ == "__main__":
    a = sys.argv
    if len(a)<3: print("info/decode/encode")
    elif a[1]=="info": print("\n".join(tpl_info(a[2])))
    elif a[1]=="decode": print("\n".join(tpl_to_png(a[2],".")))
    elif a[1]=="encode": print(png_to_tpl(a[2],".",a[3].upper() if len(a)>3 else "RGB5A3"))
