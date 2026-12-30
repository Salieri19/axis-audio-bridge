from urllib.parse import urlencode

from math import isfinite

KEY='AudioSource.A0.OutputGain'
BASE='/axis-cgi/param.cgi?'

def volume_api(request):
    def gain(value=None):
        if value is not None:
            if value!='mute' and not -100<=float(value)<=100:
                raise ValueError('Neplatná úroveň.')
            result=request(BASE+urlencode({'action':'update',KEY:value}))
            if result.strip()!='OK':
                raise ValueError('AXIS odmietol zmenu hlasitosti.')
        result=request(BASE+urlencode({'action':'list','group':KEY}))
        for line in result.splitlines():
            name,_,raw=line.partition('=')
            if name.removeprefix('root.')==KEY:
                if raw.strip()=='mute': return 'mute'
                db=float(raw)
                if isfinite(db) and -100<=db<=100: return db
        raise ValueError('Výstup OutputGain nie je dostupný.')
    return gain

def panel(host,rate,request,finished,log,radio=None):
    import gi
    gi.require_version('Gtk','3.0')
    from gi.repository import Gtk,GLib
    import threading
    gain=volume_api(request)
    window=Gtk.Window(title='Spotify na AXIS')
    window.set_border_width(18)
    window.set_default_size(420,-1)
    box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=10)
    window.add(box)
    box.add(Gtk.Label(label=f'{host}   •   mono {rate/1000:g} kHz'))
    if radio:
        from gi.repository import Gdk
        box.add(Gtk.Label(label='MP3 • 192 kb/s   |   Pri prvom použití uložte adresu ako rádio v AXIS.'))
        entry=Gtk.Entry()
        entry.set_text(radio.url)
        entry.set_editable(False)
        box.add(entry)
        copy=Gtk.Button(label='Kopírovať adresu streamu')
        copy.connect('clicked',lambda *_:Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(radio.url,-1))
        box.add(copy)
        box.add(Gtk.LinkButton.new_with_label(f'https://{host}/local/player/dist/index.html#/','Otvoriť AXIS Audio Player'))
        state=Gtk.Label()
        state.set_line_wrap(True)
        state.set_max_width_chars(55)
        previous=[None]
        box.add(state)
        fw=Gtk.Button(label=f'Povoliť TCP 8095 pre {host} do zatvorenia okna a spustiť rádio')
        box.add(fw)
        info=Gtk.Label()
        info.set_line_wrap(True)
        info.set_max_width_chars(55)
        box.add(info)
        from autoplay import AutoPlay,start_radio
        playback=Gtk.Label()
        playback.set_line_wrap(True)
        playback.set_max_width_chars(55)
        box.add(playback)
        def notify(text):
            log(text)
            if not finished.is_set():
                GLib.idle_add(playback.set_text,text)
        def controller():
            return AutoPlay(radio,lambda url:start_radio(request,url,finished),notify)
        auto=controller()
        retry=Gtk.Button(label='Spustiť rádio v AXIS bez zmeny firewallu')
        retry.connect('clicked',lambda *_:controller().ready())
        box.add(retry)
        def allow(button):
            button.set_sensitive(False)
            info.set_text('Čakám na oprávnenie správcu…')
            def worker():
                def report(text):
                    if not auto.started: log('Firewall: '+text)
                    auto.ready()
                    if not finished.is_set():
                        GLib.idle_add(info.set_text,text)
                try:
                    radio.firewall(report)
                    return
                except Exception as exc: msg=str(exc)
                log('Firewall: '+msg)
                GLib.idle_add(info.set_text,msg)
                GLib.idle_add(button.set_sensitive,True)
            threading.Thread(target=worker,daemon=True).start()
        fw.connect('clicked',allow)
        box.add(Gtk.Label(label='Hlasitosť streamu (%)'))
        level=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,0,100,1)
        level.set_digits(0)
        level.set_value(radio.level)
        level.connect('value-changed',lambda w:setattr(radio,'level',int(w.get_value())))
        box.add(level)
        box.add(Gtk.Separator())
    box.add(Gtk.Label(label='Hlasitosť reproduktora AXIS (dB)'))
    scale=Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL,-60,0,1)
    scale.set_digits(1)
    box.add(scale)
    status=Gtk.Label(label='Načítavam hlasitosť…')
    status.set_line_wrap(True)
    status.set_max_width_chars(48)
    box.add(status)
    row=Gtk.Box(spacing=8,homogeneous=True)
    box.add(row)
    mute=Gtk.Button(label='Stíšiť')
    reload_btn=Gtk.Button(label='Načítať z AXIS')
    row.add(mute)
    row.add(reload_btn)
    box.add(Gtk.Label(label='Zmena zostane v reproduktore aj po zastavení.'))
    box.add(Gtk.LinkButton.new_with_label(f'https://{host}/audio/index.html','Otvoriť nastavenia zvuku AXIS'))
    stop=Gtk.Button(label='Zastaviť a zavrieť Spotify')
    box.add(stop)
    pending=None
    updating=False
    def display(value,error):
        nonlocal updating
        updating=True
        reload_btn.set_sensitive(True)
        scale.set_sensitive(error is None)
        mute.set_sensitive(error is None)
        if error:
            status.set_text(error)
        elif value=='mute':
            status.set_text('Stíšené. Posunutím nastavíte hlasitosť.')
            scale.set_value(-60)
        else:
            scale.set_range(min(-60,value),max(0,value))
            scale.set_value(value)
            status.set_text(f'AXIS potvrdil {value:g} dB')
        updating=False
        return False
    def send(value=None):
        nonlocal pending
        if pending:
            GLib.source_remove(pending)
            pending=None
        for widget in (mute,scale,reload_btn): widget.set_sensitive(False)
        status.set_text('Čakám na AXIS…')
        def work():
            try:
                current=gain(value)
                log(f'Výstup AXIS: {current}')
                if not finished.is_set(): GLib.idle_add(display,current,None)
            except Exception as exc:
                log(f'Hlasitosť: {exc}')
                if not finished.is_set(): GLib.idle_add(display,None,str(exc)+' Skúste nastavenia zvuku AXIS.')
        threading.Thread(target=work,daemon=True).start()
        return False
    def change(widget):
        nonlocal pending
        if updating: return
        if pending: GLib.source_remove(pending)
        def apply():
            nonlocal pending
            pending=None
            return send(round(widget.get_value()))
        pending=GLib.timeout_add(450,apply)
    scale.connect('value-changed',change)
    mute.connect('clicked',lambda *_:send('mute'))
    reload_btn.connect('clicked',lambda *_:send())
    stop.connect('clicked',lambda *_:window.destroy())
    window.connect('destroy',lambda *_:(finished.set(),Gtk.main_quit()))
    def check():
        if radio:
            summary=radio.summary()
            if summary!=previous[0]:
                previous[0]=summary
                log(summary.replace('\n',' • '))
            state.set_text(radio.status+'\n'+summary)
        if finished.is_set():
            window.destroy()
            return False
        return True
    GLib.timeout_add(200,check)
    window.show_all()
    send()
    Gtk.main()
