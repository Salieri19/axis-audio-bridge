import threading

class AutoPlay:
    def __init__(self,radio,play,report):
        self.radio=radio
        self.play=play
        self.report=report
        self.lock=threading.Lock()
        self.started=False

    def ready(self):
        with self.lock:
            if self.started or self.radio.finished.is_set():
                return
            self.started=True
        threading.Thread(target=self.run,daemon=True).start()

    def run(self):
        try:
            if not self.radio.ready.wait(15):
                raise ValueError('Miestny MP3 server nie je pripravený.')
            if self.radio.finished.is_set() or self.radio.connected():
                return
            self.report('Spúšťam rádio v AXIS…')
            self.play(self.radio.url)
            for _ in range(40):
                if self.radio.finished.wait(.25): return
                if self.radio.connected():
                    self.report('AXIS sa pripojil k rádiu.')
                    return
            raise ValueError('AXIS sa do 10 sekúnd nepripojil.')
        except Exception as exc:
            self.report(f'Automatické spustenie: {exc}')

def start_radio(request,url,finished):
    import json
    def call(command,**params):
        body=request('/local/player/api',{command:params})
        result=json.loads(body) if body.strip() else {}
        if isinstance(result,dict) and result.get('Error'):
            raise ValueError(f'AXIS odmietol {command}.')
        return result
    playlists=call('GetPlaylists')['Playlists']
    candidates=[p for p in playlists if len(p.get('TrackIds') or [])==1]
    ids=list(dict.fromkeys(p['TrackIds'][0] for p in candidates))
    if ids:
        tracks=call('GetTracks',Ids=ids)['Tracks']
        matches={t['Id'] for t in tracks if t.get('URI','').strip()==url}
        for playlist in candidates:
            if playlist['TrackIds'][0] in matches:
                if not finished.is_set():
                    call('Play',PlaylistId=playlist['Id'],TrackIndex=0)
                return
    raise ValueError('V AXIS Audio Playeri chýba samostatné rádio s adresou '+url)
