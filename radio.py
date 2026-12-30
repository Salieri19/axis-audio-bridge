import time, socket, threading, queue, subprocess as sp
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from array import array

ENCODER=['ffmpeg','-nostdin','-loglevel','error','-f','s16le','-ar','44100','-ac','1','-i','pipe:0','-c:a','libmp3lame','-b:a','192k','-reservoir','0','-write_xing','0','-flush_packets','1','-f','mp3','pipe:1']

def adjust(data,level):
    if level==100: return data
    if not level: return bytes(len(data))
    return array('h',(int(v*level/100) for v in array('h',data))).tobytes()

class Server(ThreadingHTTPServer):
    def verify_request(self,request,address):
        allowed=address[0] in (self.host,self.server_address[0])
        self.radio.log(f'TCP 8095: {address[0]} ' + ('prijaté' if allowed else 'odmietnuté'))
        return allowed

class Player(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_HEAD(self):
        self.server.radio.log(f'HTTP {self.command} {self.client_address[0]}')
        if self.path.split('?')[0]!='/spotify.mp3':
            self.send_error(404)
            return False
        self.send_response(200)
        self.send_header('Content-Type','audio/mpeg')
        self.send_header('Cache-Control','no-store')
        self.send_header('Connection','close')
        self.end_headers()
        return True
    def do_GET(self):
        if not self.do_HEAD(): return
        radio=self.server.radio
        self.connection.settimeout(8)
        q=queue.Queue(64)
        with radio.lock: radio.clients[q]=self.client_address[0]
        try:
            while not radio.finished.is_set():
                self.wfile.write(q.get(timeout=10))
        except (OSError,queue.Empty): pass
        finally:
            with radio.lock: radio.clients.pop(q,None)

class Radio:
    def __init__(self,host,finished,stack,log=print):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as route:
            route.connect((host,443))
            ip=route.getsockname()[0]
        self.url=f'http://{ip}:8095/spotify.mp3'
        self.finished=finished
        self.ready=threading.Event()
        self.level=65
        self.last_signal=0
        self.last_check=0
        self.clients={}
        self.host=host
        self.ip=ip
        from lease import Lease
        self.lease=Lease()
        stack.callback(self.lease.close)
        self.log=log
        self.status='Testujem miestny MP3 server…'
        self.lock=threading.Lock()
        server=Server((ip,8095),Player)
        server.host=host
        server.radio=self
        stack.callback(server.server_close)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        stack.callback(server.shutdown)
        stack.callback(finished.set)

    def send(self,data):
        with self.lock:
            for q in self.clients:
                if not q.full(): q.put_nowait(data)

    def drain(self,encoder):
        while not self.finished.is_set():
            data=encoder.stdout.read1(4096)
            if not data: break
            self.send(data)

    def audio(self,data):
        now=time.monotonic()
        if now-self.last_check>=0.15:
            self.last_check=now
            if max(map(abs,array('h',data)),default=0)>32:
                self.last_signal=now
        return adjust(data,self.level)

    def summary(self):
        sound='Chrome vysiela zvuk' if time.monotonic()-self.last_signal<2 else 'Z Chrome neprichádza zvuk'
        if self.level==0: sound+=' • stream je stíšený'
        link='AXIS odoberá stream' if self.connected() else 'Čakám na pripojenie AXIS.'
        return sound+'\n'+link

    def connected(self):
        with self.lock:
            return self.host in self.clients.values()

    def probe(self):
        from http.client import HTTPConnection
        from contextlib import closing
        try:
            with closing(HTTPConnection(self.ip,8095,timeout=12)) as client:
                client.request('GET','/spotify.mp3')
                with client.getresponse() as response:
                    if response.status!=200 or len(response.read(1024))!=1024:
                        raise ValueError('Chýbajú MP3 dáta')
            self.status='Miestny test MP3 prešiel.'
            self.ready.set()
        except Exception as exc:
            self.status=f'Miestny test zlyhal: {exc}'
        self.log(self.status)

    def firewall(self,report):
        import json,re
        def run(*cmd):
            return sp.run(cmd,capture_output=True,text=True,timeout=90,env={**__import__('os').environ,'LC_ALL':'C'})
        cmd='/usr/bin/firewall-cmd'
        route=run('/usr/bin/ip','-j','route','get',self.host)
        dev=json.loads(route.stdout)[0]['dev']
        result=run(cmd,'--get-zone-of-interface='+dev)
        zone=result.stdout.strip()
        if zone=='no zone' or not zone:
            zone=run(cmd,'--get-default-zone').stdout.strip()
        if not re.fullmatch('[a-zA-Z0-9_-]+',zone):
            raise ValueError('Nedá sa zistiť zóna firewalld. '+result.stderr[:180])
        self.lease.run(zone,self.host,self.ip,report)
