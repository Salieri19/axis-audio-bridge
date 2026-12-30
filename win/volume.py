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

