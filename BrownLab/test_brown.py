"""Run with python test_brown.py. No dependencies or internet required."""
import csv, json, io, tempfile, unittest, threading, urllib.request, random, colorsys
from pathlib import Path
import brown as b

s=[15,60,18,100,0,100,True,True]
class Tests(unittest.TestCase):
    def test_bounds(self):
        for rgb,expected in [((200,125,100),True),((200,124,100),False),
              ((100,90,82),False),((100,90,81),True),((200,200,10),False)]:
            self.assertEqual(b.classify(*rgb,s),expected)
        custom=[30,30,50,50,80,80,False,False]
        self.assertTrue(b.classify(204,153,102,custom))
        self.assertFalse(b.classify(200,150,100,custom))
        self.assertFalse(b.classify(100,100,100,[0,360,0,100,0,100,False,False]))
    def test_reference(self):
        rng=random.Random(14)
        for _ in range(20000):
            r,g,blue=[rng.randrange(256) for i in range(3)]
            h,sat,v=colorsys.rgb_to_hsv(r/255,g/255,blue/255)
            for a in (s,[47,293,12,77,19,95,False,False]):
                lo,hi,sl,sh,vl,vh,strict,order=a
                expected=(sat>0 and (not order or r>g>blue) and lo<=round(h*360,10)<=hi
                   and sl<=round(sat*100,10)<=sh and (not strict or round(sat*100,10)>sl)
                   and vl<=round(v*100,10)<=vh)
                self.assertEqual(b.classify(r,g,blue,a),expected)
    def test_polygon(self):
        data=bytes([120,80,40,255])*100
        p=[(0,0),(10,0),(10,4),(4,4),(4,10),(0,10)]
        for shape,count in [(p,64),(p[::-1],64),([(0,0),(10,0),(0,10)],45)]:
            self.assertEqual(b.measure(10,10,shape,data,s)[:2],(count,count))
        self.assertRaises(ValueError,b.measure,10,10,[(0,0),(10,10),(0,10),(10,0)],data,s)
        self.assertEqual(b.measure(10,10,p,bytes(4)+data[4:],s)[:2],(63,63))
    def test_session(self):
        server=b.ThreadingHTTPServer(('127.0.0.1',0),b.Handler)
        b.host='127.0.0.1:'+str(server.server_port)
        b.base='/test/'
        b.session=b.Session()
        origin='http://'+b.host
        url=origin+b.base
        threading.Thread(target=server.serve_forever,daemon=True).start()
        def post(op,arg):
            req=urllib.request.Request(url+op,arg if isinstance(arg,bytes) else json.dumps(arg).encode(),{'Origin':origin})
            with urllib.request.urlopen(req,timeout=5) as f: return f.read()
        old=b.ROOT
        try:
            self.assertIn(b'Brown Lab',urllib.request.urlopen(url).read())
            with tempfile.TemporaryDirectory() as tmp:
                b.ROOT=Path(tmp)
                post('lock',s)
                self.assertRaises(urllib.error.HTTPError,post,'lock',s)
                p=[(0,0),(25,0),(50,0),(75,0),(100,0),(100,50),(100,100),(75,100),(50,100),(25,100),(0,100),(0,50)]
                for n in (35,70):
                    data=(bytes([140,90,40,255])*n+bytes([255]*4)*(100-n))*100
                    m=dict(name=f'specimen,{n}.png',points=p,w=100,h=100)
                    raw=post('measure',json.dumps(m).encode()+b'\n'+data)
                    head,mask=raw.split(b'\n',1)
                    key,count,total=json.loads(head)
                    self.assertEqual((count,total,mask.count(255)),(n*100,10000,n*100))
                    post('save',key)
                    self.assertRaises(urllib.error.HTTPError,post,'save',key)
                    p=[(0,0),(100,0),(100,100),(0,100)]
                blob=post('csv',None)
                self.assertEqual(blob,next(b.ROOT.glob('sessions/*.csv')).read_bytes())
                rows=list(csv.DictReader(io.StringIO(blob.decode('utf-8-sig'))))
                self.assertEqual([(x['image_name'],x['polygon_point_count'],x['proportion_brown']) for x in rows],
                    [('specimen,35.png','12','0.35'),('specimen,70.png','4','0.7')])
                self.assertEqual(json.loads(post('new',None))['rows'],[])
        finally:
            b.ROOT=old
            server.shutdown()
            server.server_close()
if __name__=='__main__': unittest.main()
