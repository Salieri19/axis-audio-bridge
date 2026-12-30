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
    def request(path,payload=None):
        with closing(connect(fp)[0]) as client:
            client.request('GET','/axis-cgi/param.cgi?action=list&group=Properties.Audio.Decoder')
            response=client.getresponse()
            header=authorize(response.headers.get_all('WWW-Authenticate',[]),response.status,user,password)
        with closing(connect(fp)[0]) as client:
            import json
            method='GET' if payload is None else 'POST'
            token=header(method,path)
            headers={'Authorization':token} if token else {}
            body=None
            if payload is not None:
                headers['Content-Type']='application/json'
                body=json.dumps(payload).encode()
            client.request(method,path,body=body,headers=headers)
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

def stop(p):
    if p.poll() is None:
        p.terminate()
        try: p.wait(3)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()

def main():
    HOME.mkdir(parents=True,exist_ok=True,mode=0o700)
    global HOST
    LOG.write_text('Spotify na AXIS\n')
    last=HOME/'last-ip'
    value=last.read_text().strip() if last.exists() else DEFAULT_HOST
    while True:
        value=dialog('--entry','--text','IPv4 adresa reproduktora AXIS alebo jeho HTTPS odkaz','--entry-text='+value)
        try:
            HOST=address(value)
            break
        except ValueError:
            dialog('--error','--text','Zadajte platnú IPv4 adresu, napríklad 192.0.2.10.')

    user=dialog('--entry','--text',f'Meno pre AXIS {HOST}','--entry-text=root')
    password=dialog('--entry','--hide-text','--text','Heslo reproduktora AXIS')
    local=dialog('--list','--radiolist','--print-column=2','--width=460','--height=270','--text','Vyberte spôsob prehrávania','--column=Výber','--column=Prenos','TRUE','MP3 cez AXIS Audio Player','FALSE','Priamy prenos VAPIX').startswith('MP3')
    sink='axis_spotify_'+str(os.getpid())
    profile=HOME/'chrome'
    profile.mkdir(exist_ok=True)
    with ExitStack() as stack:
        c,rate=login(user,password,local)
        if c: stack.callback(c.close)
        finished=threading.Event()
        radio=None
        if local:
            from radio import Radio,ENCODER
            step('Lokálny MP3 stream na porte 8095')
            radio=Radio(HOST,finished,stack,step)
            step(radio.url)
        last.write_text(HOST)
        step('Vytvorenie zvukového výstupu PulseAudio / PipeWire')
        module=sp.check_output(['pactl','load-module','module-null-sink','sink_name='+sink,'sink_properties=device.description=AXIS-Spotify'],text=True).strip()
        stack.callback(sp.run,['pactl','unload-module',module])
        def launch(args,**kw):
            p=sp.Popen(args,**kw)
            stack.callback(stop,p)
            return p
        rec=launch(['parec','--raw','--device='+sink+'.monitor','--format=s16le' if local else '--format=ulaw','--channels=1',f'--rate={rate}','--latency-msec=80'],stdout=sp.PIPE)
        if local:
            encoder=launch(ENCODER,stdin=sp.PIPE,stdout=sp.PIPE)
            threading.Thread(target=radio.drain,args=(encoder,),daemon=True).start()
        step('Spustenie Google Chrome')
        browser=launch(['/usr/bin/google-chrome-stable','--user-data-dir='+str(profile),'--no-first-run','--no-default-browser-check','--disable-background-mode','--app=https://open.spotify.com/collection/playlists'],env=dict(os.environ,PULSE_SINK=sink))
        from volume import panel
        request=control(user,password,pin_path(HOST).read_text())
        step('Prenos zvuku na AXIS')
        messages=[]
        def listen():
            try:
                messages.append(str(c.getresponse().status))
            except OSError as err:
                messages.append(str(err))
        if c:
            c.sock.settimeout(None)
            threading.Thread(target=listen,daemon=True).start()
        errors=[]
        def stream():
            try:
                while not finished.is_set() and browser.poll() is None:
                    block=rec.stdout.read(4096 if local else 512)
                    if not block: raise ValueError('Nepodarilo sa načítať zvuk z PulseAudio.')
                    if local:
                        encoder.stdin.write(radio.audio(block))
                    else:
                        c.sock.sendall(block)
                    if messages:
                        raise ValueError(f'AXIS odpovedal počas prenosu ({messages[0]}). Skontrolujte zvukový výstup reproduktora.')
            except Exception as exc:
                if not finished.is_set(): errors.append(exc)
            finally:
                finished.set()
        threading.Thread(target=stream,daemon=True).start()
        if radio: threading.Thread(target=radio.probe,daemon=True).start()
        panel(HOST,rate,request,finished,step,radio)
        if errors: raise errors[0]

if __name__=='__main__':
    try: main()
    except Exception as e:
        msg=f'{stage}\n{type(e).__name__}: {e}'
        if HOME.exists(): step(msg)
        dialog('--error','--no-markup','--text',msg+f'\n\nZáznam: {LOG}')
