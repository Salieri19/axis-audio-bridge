import io
class Wire(io.BytesIO):
    def sendall(self,data): self.write(data)
    def makefile(self,*args): return io.BytesIO(self.peer.getvalue())
import axis, socket, threading, tempfile, http.client
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
    axis.HOME=Path(d)
    axis.LOG=axis.HOME/"test.log"
    axis.dialog=lambda *args: None
    servers=[]
    def connect(pin=None):
        c=http.client.HTTPConnection('localhost')
        c.sock=Wire()
        peer=c.sock.peer=Wire()
        servers.append(peer)
        if len(servers)==2:
            peer.sendall(b'HTTP/1.0 401 Unauthorized\r\nWWW-Authenticate: Digest realm="axis", nonce="abc", qop="auth"\r\n\r\n')
        elif len(servers)==3:
            peer.sendall(b'HTTP/1.0 200 OK\r\nContent-Length: 4\r\n\r\ng711')
        return c,'test'
    axis.connect=connect
    c,rate=axis.login('test','dummy')
    assert rate==8000
    c.sock.sendall(b'\xff'*512)
    data=c.sock.getvalue()
    assert b'Authorization: Digest' in data and b'Content-Type: audio/basic' in data
    assert data.startswith(b'POST /axis-cgi/audio/transmit.cgi HTTP/1.0') and data.endswith(b'\xff'*512)
    c.close()
    for s in servers: s.close()
    print('OK')
from unittest.mock import patch
import importlib
importlib.reload(axis)
with patch('axis.http.client.HTTPSConnection') as client:
    client.return_value.sock.getpeercert.return_value=b'abc'
    _,fp=axis.connect()
    assert fp.startswith('BA:78:16:BF') and len(fp)==95
    axis.connect(fp)
    try: axis.connect('wrong')
    except ValueError: pass
    else: raise AssertionError
print('TLS OK')
assert axis.address(' https://192.0.2.10/audio/index.html ')=='192.0.2.10'
assert axis.address('10.0.0.2')=='10.0.0.2'
for bad in ['10.0.0.256','','https://root@10.0.0.1','http://10.0.0.1']:
    try: axis.address(bad)
    except ValueError: pass
    else: raise AssertionError
assert axis.pin_path('10.0.0.2')!=axis.pin_path(axis.DEFAULT_HOST)
assert axis.audio_mode(b'root.Properties.Audio.Decoder.Format=g711,axis-mulaw-128')==('audio/axis-mulaw-128',16000)
print('IP + audio OK')
from volume import volume_api, KEY
from urllib.parse import parse_qs,urlsplit
state=['-12.5']
def fake(path):
    q=parse_qs(urlsplit(path).query)
    if q['action']==['update']:
        state[0]=q[KEY][0]
        return 'OK\n'
    assert q['group']==[KEY]
    return 'root.'+KEY+'='+state[0]+'\n'
gain=volume_api(fake)
assert gain()==-12.5 and gain(-24)==-24 and gain('mute')=='mute'
print('Volume OK')
