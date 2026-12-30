import os, threading, webbrowser, audioop, queue
from contextlib import ExitStack, closing
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import pyaudiowpatch as pa
import lameenc
import axis
from radio import Radio, adjust
from volume import volume_api

def capture(device,radio,errors):
    try:
        channels=int(device['maxInputChannels'])
        rate=int(device['defaultSampleRate'])
        if channels not in (1,2):
            raise ValueError('Nastavte vo Windows stereo výstup.')
        encoder=lameenc.Encoder()
        encoder.set_channels(1)
        encoder.set_in_sample_rate(44100)
        encoder.set_bit_rate(192)
        encoder.set_quality(2)
        state=None
        with pa.PyAudio() as api:
            with closing(api.open(format=pa.paInt16,channels=channels,rate=rate,input=True,
                          input_device_index=device['index'],frames_per_buffer=2048)) as stream:
                while not radio.finished.is_set():
                    data=stream.read(2048,exception_on_overflow=False)
                    if channels==2: data=audioop.tomono(data,2,0.5,0.5)
                    data,state=audioop.ratecv(data,2,1,rate,44100,state)
                    block=encoder.encode(adjust(data,radio.level))
                    if block: radio.send(bytes(block))
    except Exception as exc: errors.put(str(exc))

def run(root,stack):
    axis.HOME=Path(os.environ['LOCALAPPDATA'])/'AxisSpotify'
    axis.HOME.mkdir(exist_ok=True)
    axis.LOG=axis.HOME/'pripojenie.log'
    axis.LOG.write_text('')
    axis.step=lambda text: print(text)
    def confirm(*args):
        if not messagebox.askyesno(axis.TITLE,args[-1]): raise SystemExit
    axis.dialog=confirm
    def ask(text,**kw):
        answer=simpledialog.askstring(axis.TITLE,text,parent=root,**kw)
        if answer is None: raise SystemExit
        return answer
    axis.HOST=axis.address(ask('IPv4 alebo HTTPS odkaz AXIS',initialvalue=axis.DEFAULT_HOST))
    user=ask('Používateľ AXIS',initialvalue='root')
    password=ask('Heslo AXIS',show='*')
    axis.login(user,password,True)
    gain=volume_api(axis.control(user,password,axis.pin_path(axis.HOST).read_text()))
    with pa.PyAudio() as api: devices=list(api.get_loopback_device_info_generator())
    if not devices: raise ValueError('Windows nenašiel zariadenie WASAPI loopback.')
    root.deiconify()
    root.title('Spotify na AXIS • Windows 11')
    frame=ttk.Frame(root,padding=18)
    frame.pack()
    def label(text):
        w=ttk.Label(frame,text=text,wraplength=510)
        w.pack(pady=5)
        return w
    label('Vyberte zvukový výstup. AXIS bude počuť všetky aplikácie a upozornenia na tomto výstupe. Pre súkromie použite samostatný výstup pre Chrome.')
    options=ttk.Combobox(frame,state='readonly',width=68,values=[d['name'] for d in devices])
    options.current(0)
    options.pack()
    status=label('Prenos je vypnutý.')
    errors=queue.Queue()
    finished=threading.Event()
    def start():
        try: radio=Radio(axis.HOST,finished,stack,axis.step)
        except Exception as exc:
            messagebox.showerror(axis.TITLE,str(exc))
            return
        start_button.destroy()
        options.configure(state='disabled')
        def button(text,action):
            ttk.Button(frame,text=text,command=action).pack(pady=3)
        label(radio.url)
        def copy():
            root.clipboard_clear()
            root.clipboard_append(radio.url)
        button('Kopírovať adresu rádia',copy)
        button('AXIS Audio Player',lambda:webbrowser.open(f'https://{axis.HOST}/local/player/dist/index.html#/'))
        button('Spotify vo webovom prehliadači',lambda:webbrowser.open('https://open.spotify.com/collection/playlists'))
        tk.Scale(frame,label='Hlasitosť streamu (%)',variable=level,from_=0,to=100,orient='horizontal',length=350,command=lambda v:setattr(radio,'level',int(v))).pack()
        def apply():
            try: messagebox.showinfo(axis.TITLE,f'AXIS potvrdil {gain(db.get())} dB')
            except Exception as exc: messagebox.showerror(axis.TITLE,str(exc))
        db=tk.Scale(frame,label='Výstup AXIS (dB)',from_=-60,to=0,orient='horizontal',length=350)
        db.set(-30)
        db.pack()
        button('Použiť úroveň na reproduktore',apply)
        button('Zastaviť a zavrieť',root.destroy)
        threading.Thread(target=capture,args=(devices[options.current()],radio,errors),daemon=True).start()
        def check():
            if not errors.empty():
                messagebox.showerror(axis.TITLE,errors.get())
                root.destroy()
                return
            status.configure(text='AXIS odoberá stream' if radio.connected() else 'Čakám na AXIS • MP3 44,1 kHz / 192 kb/s')
            root.after(500,check)
        check()
    level=tk.IntVar(value=65)
    start_button=ttk.Button(frame,text='Spustiť prenos vybraného výstupu',command=start)
    start_button.pack()
    root.mainloop()

if __name__=='__main__':
    root=tk.Tk()
    root.withdraw()
    try:
        with ExitStack() as stack: run(root,stack)
    except Exception as exc: messagebox.showerror(axis.TITLE,str(exc))
