from autoplay import AutoPlay
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock,patch
radio=SimpleNamespace(finished=Event(),ready=Event(),connected=Mock(return_value=False),url='http://192.0.2.20:8095/spotify.mp3')
radio.ready.set()
def play(url):
    assert url==radio.url
    radio.connected.return_value=True
invoke=Mock(side_effect=play)
with patch('autoplay.threading.Thread',side_effect=lambda target,daemon:SimpleNamespace(start=target)):
    auto=AutoPlay(radio,invoke,print)
    auto.ready()
    auto.ready()
    AutoPlay(radio,invoke,print).ready()
    radio.finished.set()
    AutoPlay(radio,invoke,print).ready()
    invoke.assert_called_once_with(radio.url)
from autoplay import start_radio
import json
calls=[]
def request(path,payload):
    assert path=='/local/player/api'
    calls.append(payload)
    return json.dumps({'GetPlaylists':{'Playlists':[{'Id':1,'TrackIds':['other']},{'Id':2,'TrackIds':['target']}]},'GetTracks':{'Tracks':[{'Id':'other','URI':'http://example.org/'},{'Id':'target','URI':radio.url}]},'Play':{}}[next(iter(payload))])
start_radio(request,radio.url,Event())
assert calls[-1]=={'Play':{'PlaylistId':2,'TrackIndex':0}}
try: start_radio(request,radio.url+'x',Event())
except ValueError: pass
else: raise AssertionError
start_radio(request,radio.url,radio.finished)
assert sum('Play' in c for c in calls)==1
print('Player OK')
