"""Local image analyzer. Only Python's standard library is needed."""
import csv, io, json, math, secrets, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parent
FIELDS = ['image_name','polygon_point_count','hue_min_deg','hue_max_deg',
          'saturation_min_pct','saturation_max_pct','value_min_pct','value_max_pct',
          'strict_s_min','require_r_gt_g_gt_b','proportion_brown','percent_brown',
          'brown_pixels','non_brown_pixels','total_pixels','width','height','vertices_xy']
def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def validate(p,w,h):
    check(len(p)>=3 and len(set(p))==len(p),'Use at least three distinct points. Remove duplicates.')
    check(all(type(x)==type(y)==int and 0<=x<=w and 0<=y<=h for x,y in p),'Point outside image.')
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    edges=list(zip(p,p[1:]+p[:1]))
    for i,(a,b) in enumerate(edges):
        c=p[(i+2)%len(p)]
        if cross(a,b,c)==0 and (a[0]-b[0])*(c[0]-b[0])+(a[1]-b[1])*(c[1]-b[1])>0:
            raise ValueError('Outline doubles back. Adjust a point.')
        for j in range(i+2,len(edges)):
            if i==0 and j==len(edges)-1: continue
            c,d=edges[j]
            if max(a[0],b[0])<min(c[0],d[0]) or max(c[0],d[0])<min(a[0],b[0]): continue
            if max(a[1],b[1])<min(c[1],d[1]) or max(c[1],d[1])<min(a[1],b[1]): continue
            check(cross(a,b,c)*cross(a,b,d)>0 or cross(c,d,a)*cross(c,d,b)>0,
                  'Outline crosses or touches itself. Drag a point or undo.')
    return edges

def classify(r,g,b,s):
    # Compare fractions by multiplying both sides. No rounding of HSV channels.
    lo,hi,sl,sh,vl,vh,strict,ordered=s
    if ordered and not r>g>b: return False
    m=max(r,g,b)
    if not vl*255<=100*m<=vh*255: return False
    d=m-min(r,g,b)
    if not d: return False  # Hue is undefined for gray, black and white.
    if 100*d>sh*m or 100*d<sl*m or (strict and 100*d==sl*m): return False
    if m==r: hue=(g-b)%(6*d)
    elif m==g: hue=2*d+b-r
    else: hue=4*d+r-g
    return lo*d<=60*hue<=hi*d

def measure(w,h,p,data,s):
    check(len(data)==4*w*h and w>0 and h>0,'Incomplete image data.')
    edges=validate(p,w,h)
    mask=bytearray(w*h)
    hits=total=0
    # Pixel centers are (x+0.5,y+0.5). Left/top included, right/bottom excluded.
    # Compute ceil(intersection - 0.5) using integers even on sloped edges.
    active=[]
    for a,b in edges:
        if a[1]>b[1]: a,b=b,a
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        if dy: active.append((x,y,dx,dy))
    for row in range(min(y for x,y in p),max(y for x,y in p)):
        xs=[]
        for x,y,dx,dy in active:
            if y<=row<y+dy:
                xs.append(x+((2*(row-y)+1)*dx+dy-1)//(2*dy))
        xs.sort()
        for left,right in zip(xs[::2],xs[1::2]):
            for i in range(row*w+left,row*w+right):
                k=4*i
                if not data[k+3]: continue
                total+=1
                if classify(data[k],data[k+1],data[k+2],s):
                    hits+=1
                    mask[i]=255
    check(total,'No visible pixel centers inside the outline.')
    return hits,total,mask

def csv_bytes(rows):
    f=io.StringIO(newline='')
    writer=csv.writer(f)
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return f.getvalue().encode('utf-8-sig')

class Session:
    def __init__(self):
        self.settings=None
        self.rows=[]
        self.pending=None
        self.id=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(3)
    def lock(self,s):
        check(self.settings is None,'Session already locked. Reload the page.')
        check(len(s)==8 and all(type(v)==int for v in s[:6]) and all(type(v)==bool for v in s[6:]),'Use whole numbers.')
        for i,limit in [(0,360),(2,100),(4,100)]:
            check(0<=s[i]<=s[i+1]<=limit,'Check the minimum and maximum values.')
        check(not s[6] or s[2]<s[3],'Strict saturation minimum must be below maximum.')
        self.settings=s
    def analyze(self,m,data):
        self.pending=None
        check(self.settings is not None,'Lock the ranges first.')
        w,h=m['w'],m['h']
        p=list(map(tuple,m['points']))
        n,t,mask=measure(w,h,p,data,self.settings)
        name=m['name']
        if name.lstrip().startswith(('=','+','-','@')): name="'"+name
        row=[name,len(p),*self.settings,n/t,100*n/t,n,t-n,t,w,h,json.dumps(p,separators=(',',':'))]
        self.pending=(secrets.token_hex(12),row)
        return mask
    def save(self,key):
        check(self.pending and key==self.pending[0],'Measurement changed. Finish the outline again.')
        new=self.rows+[self.pending[1]]
        folder=ROOT/'sessions'
        folder.mkdir(exist_ok=True)
        dest=folder/(self.id+'.csv')
        tmp=dest.with_suffix('.tmp')
        tmp.write_bytes(csv_bytes(new))
        tmp.replace(dest)
        self.rows=new
        self.pending=None

request_lock=threading.Lock()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,data,kind='application/json',status=200):
        self.send_response(status)
        self.send_header('Content-Type',kind)
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src blob: data:; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path!=base: return self.send_error(404)
        self.reply((ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
    def do_POST(self):
        with request_lock: self.process_post()
    def process_post(self):
        global session
        if self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host or not self.path.startswith(base):
            return self.send_error(403)
        try:
            op=self.path[len(base):]
            length=int(self.headers['Content-Length'])
            check(0<=length<=400_000_000,'Image too large. Use a smaller image.')
            raw=self.rfile.read(length)
            if op=='measure':
                line,sep,data=raw.partition(b'\n')
                mask=session.analyze(json.loads(line),data)
                key,row=session.pending
                head=json.dumps([key,row[12],row[14]]).encode()
                return self.reply(head+b'\n'+mask,'application/octet-stream')
            arg=json.loads(raw)
            if op=='lock': session.lock(arg)
            elif op=='save': session.save(arg)
            elif op=='new': session=Session()
            elif op=='csv': return self.reply(csv_bytes(session.rows),'text/csv; charset=utf-8')
            elif op!='state': raise ValueError('Unknown request')
            self.reply(json.dumps(dict(settings=session.settings,rows=[r[:2]+[r[10]] for r in session.rows],id=session.id)).encode())
        except Exception as exc:
            self.reply(str(exc).encode(),'text/plain',400)

if __name__=='__main__':
    session=Session()
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    base='/'+secrets.token_hex(20)+'/'
    url='http://'+host+base
    print('Brown Lab | Keep this window open. Ctrl+C to quit.\n'+url,flush=True)
    threading.Timer(.35,webbrowser.open,args=(url,)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
