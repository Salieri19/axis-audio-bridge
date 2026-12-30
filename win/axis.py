#!/usr/bin/python3
from ipaddress import IPv4Address
from urllib.parse import urlsplit
import base64, hashlib, http.client, os, ssl, subprocess as sp, threading
from pathlib import Path
from contextlib import ExitStack
from requests.auth import HTTPDigestAuth
from requests.utils import parse_dict_header

DEFAULT_HOST=''
HOST=DEFAULT_HOST

def address(value):
    value=value.strip()
    if value.lower().startswith('https://'):
        url=urlsplit(value)
        if url.port not in (443,None) or url.username is not None:
            raise ValueError
        value=url.hostname or ''
    return str(IPv4Address(value))

def pin_path(host):
    old=HOME/'certificate.sha256'
    if host==DEFAULT_HOST and old.exists():
        return old
    return HOME/(host+'.sha256')

def audio_mode(data):
    if b'axis-mulaw-128' in data.lower():
        return 'audio/axis-mulaw-128',16000
    return 'audio/basic',8000

PATH='/axis-cgi/audio/transmit.cgi'
TITLE='Spotify na AXIS'
HOME=Path.home()/'.local/share/axis-spotify'

LOG=HOME/'pripojenie.log'
stage='Spustenie'
def step(label):
    global stage
    stage=label
    with LOG.open('a') as f:
        print(label,file=f)

def dialog(*opts):
    p=sp.run(['zenity','--title',TITLE,*opts],capture_output=True,text=True)
    if p.returncode:
        raise SystemExit
    return p.stdout.removesuffix('\n')

def connect(pin=None):
    c=http.client.HTTPSConnection(HOST,timeout=6,context=ssl._create_unverified_context())
    c.connect()
    cert=c.sock.getpeercert(binary_form=True)
    fp=hashlib.sha256(cert).digest().hex(':').upper()
    if pin is not None and pin!=fp:
        c.close()
        raise ValueError('Certifikát AXIS sa zmenil. Skontrolujte zariadenie.')
    return c,fp

def authorize(challenges,status,user,password):
    digest=next((x for x in challenges if x.lower().startswith('digest ')),None)
    if status==200 and not challenges:
        def header(method,target): return None
    elif digest:
        auth=HTTPDigestAuth(user,password)
        auth.init_per_thread_state()
        auth._thread_local.chal=parse_dict_header(digest[7:])
        def header(method,target):
            return auth.build_digest_header(method,'https://'+HOST+target)
    elif any(x.lower().startswith('basic ') for x in challenges):
        def header(method,target):
            return 'Basic '+base64.b64encode((user+':'+password).encode()).decode()
    else:
        raise ValueError(f'AXIS neponúkol podporované prihlásenie (HTTP {status}).')
    return header

def control(user,password,fp):
    from contextlib import closing
    def request(path):
        with closing(connect(fp)[0]) as client:
            client.request('GET','/axis-cgi/param.cgi?action=list&group=Properties.Audio.Decoder')
            response=client.getresponse()
            header=authorize(response.headers.get_all('WWW-Authenticate',[]),response.status,user,password)
        with closing(connect(fp)[0]) as client:
            token=header('GET',path)
            client.request('GET',path,headers={'Authorization':token} if token else {})
            response=client.getresponse()
            if response.status!=200: raise ValueError(f'AXIS HTTP {response.status}.')
            return response.read().decode(errors='replace')
    return request

def login(user,password,local=False):
    step(f'HTTPS spojenie s {HOST}:443')
    c,fp=connect()
    c.close()
    step('Overenie certifikátu')
    pin=pin_path(HOST)
    if pin.exists() and pin.read_text()!=fp:
        raise ValueError(f'Certifikát sa zmenil. Overte nový odtlačok pred odstránením súboru {pin}.')
    if not pin.exists():
        dialog('--question','--width=550','--text',f'Overte odtlačok SHA-256 certifikátu AXIS {HOST} v prehliadači. Súhlasí?\n\n'+fp[:48]+'\n'+fp[48:])
    path='/axis-cgi/param.cgi?action=list&group=Properties.Audio.Decoder'
    step('VAPIX – požiadavka na prihlásenie')
    c,_=connect(fp)
    c.request('GET',path)
    r=c.getresponse()
    challenges=r.headers.get_all('WWW-Authenticate',[])
    c.close()
    step(f'VAPIX – HTTP {r.status}, výber prihlasovania')
    header=authorize(challenges,r.status,user,password)
    c,_=connect(fp)
    step('Prihlásenie do AXIS')
    token=header('GET',path)
    if challenges and not token:
        raise ValueError('Nepodporovaný spôsob overenia Digest.')
    c.request('GET',path,headers={'Authorization':token} if token else {})
    r=c.getresponse()
    if r.status!=200:
        raise ValueError(f'Prihlásenie AXIS zlyhalo (HTTP {r.status}). Skontrolujte meno, heslo a oprávnenia.')
    step('Čítanie podporovaných kodekov')
    data=r.read().lower()
    c.close()
    if local:
        pin.write_text(fp)
        return None,44100
    mime,rate=audio_mode(data)
    step(f'Zvuk {mime}, {rate} Hz')
    if rate==8000 and b'g711' not in data and b'g.711' not in data:
        dialog('--question','--text','AXIS nepotvrdil podporu G.711. Skúsiť prenos aj tak?')
    pin.write_text(fp)
    step('Otvorenie zvukového výstupu VAPIX')
    c,_=connect(fp)
    c._http_vsn=10
    c._http_vsn_str='HTTP/1.0'
    c.putrequest('POST',PATH)
    if token: c.putheader('Authorization',header('POST',PATH))
    c.putheader('Content-Type',mime)
    c.endheaders()
    return c,rate

