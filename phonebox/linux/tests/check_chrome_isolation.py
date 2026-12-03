import json,math,os,signal,struct,subprocess,tempfile,time,wave,base64,io
from pathlib import Path
from gi.repository import Gio,GLib
bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
root=Path(__file__).resolve().parents[1]
processes=[]
with tempfile.TemporaryDirectory(prefix='phonebox-chrome-isolation-') as td:
 try:
  for i in range(2):
   p=Path(td)/str(i);p.mkdir()
   data=io.BytesIO()
   with wave.open(data,'wb') as w:
    w.setparams((1,2,8000,0,'NONE','not compressed'))
    w.writeframes(b''.join(struct.pack('<h',int(1000*math.sin(2*math.pi*220*x/8000))) for x in range(8000*30)))
   html=p/'test.html'; html.write_text('<audio id="audio" loop src="data:audio/wav;base64,'+base64.b64encode(data.getvalue()).decode()+'"></audio><script>const a=document.querySelector("audio");a.onpause=()=>navigator.mediaSession.playbackState="paused";a.onplay=()=>navigator.mediaSession.playbackState="playing";navigator.mediaSession.metadata=new MediaMetadata({title:"PhoneBox isolation '+str(i)+'",artist:"Local test"});navigator.mediaSession.setActionHandler("play",()=>a.play());navigator.mediaSession.setActionHandler("pause",()=>a.pause());a.play().then(()=>navigator.mediaSession.playbackState="playing");</script>')
   log=(p/'chrome.log').open('w')
   proc=subprocess.Popen(['/usr/bin/google-chrome','--headless=new','--mute-audio','--no-first-run','--no-default-browser-check','--autoplay-policy=no-user-gesture-required','--user-data-dir='+str(p/'profile'),html.as_uri()],stdout=log,stderr=log,start_new_session=True)
   processes.append(proc)
  found={}
  deadline=time.monotonic()+15
  while time.monotonic()<deadline:
   names=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','ListNames',None,None,0,500,None).unpack()[0]
   for name in names:
    if not name.startswith('org.mpris.MediaPlayer2.chromium.instance'):continue
    pid=bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','GetConnectionUnixProcessID',GLib.Variant('(s)',(name,)),None,0,500,None).unpack()[0]
    if pid not in [p.pid for p in processes]:continue
    props=bus.call_sync(name,'/org/mpris/MediaPlayer2','org.freedesktop.DBus.Properties','GetAll',GLib.Variant('(s)',('org.mpris.MediaPlayer2.Player',)),None,0,500,None).unpack()[0]
    if props.get('Metadata',{}).get('xesam:title','').startswith('PhoneBox isolation '):found[pid]={'name':name,'title':props['Metadata']['xesam:title'],'status':props.get('PlaybackStatus')}
   if len(found)==2: break
   time.sleep(.25)
  controls_ok=False
  if len(found)==2:
   import sys
   sys.path.insert(0,str(root/'bin'))
   import media_bridge as m
   config=Path(td)/'media.json';config.write_text(json.dumps({'youtube_data_dir':str(Path(td)/'0/profile')}))
   m.LOCAL=config
   m.youtube_window_matches=lambda *_: True
   yt=found[processes[0].pid]['name'];other=found[processes[1].pid]['name']
   def action(name,method):
    bus.call_sync(name,m.PATH,m.IFACE,method,None,None,0,1000,None)
    time.sleep(.15)
   action(other,'Pause')
   assert m.youtube(bus)['_bus']==yt
   m.control(bus,'youtube','playpause');time.sleep(.15)
   assert m.properties(bus,yt)['PlaybackStatus']=='Paused'
   assert m.properties(bus,other)['PlaybackStatus']=='Paused'
   action(other,'Play')
   assert m.youtube(bus)['_bus']==yt and not m.youtube(bus)['playing']
   m.control(bus,'youtube','playpause');time.sleep(.15)
   assert m.properties(bus,yt)['PlaybackStatus']=='Playing'
   assert m.properties(bus,other)['PlaybackStatus']=='Playing'
   action(other,'Pause')
   assert m.youtube(bus)['_bus']==yt and m.youtube(bus)['playing']
   controls_ok=True
  result={'separate_media_sessions':len(found)==2,'independent_controls_and_stable_selection':controls_ok,'players':list(found.values()),'test_processes_alive':[p.poll() is None for p in processes]}
  print(json.dumps(result))
  assert len(found)==2 and controls_ok
  if len(found)!=2:
   for file in Path(td).glob('*/chrome.log'): print(file.parent.name,file.read_text()[-1800:])
 finally:
  for p in processes:
   if p.poll() is None: os.killpg(p.pid,signal.SIGTERM)
  for p in processes:
   try:p.wait(timeout=5)
   except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
