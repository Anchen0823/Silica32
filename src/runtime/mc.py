"""Local Minecraft 26.4.1 batch tests. All generated files are under runtime/."""
from pathlib import Path
import sys, os, json, zipfile, subprocess, shutil, time, gzip, struct, re, threading
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parent
if __package__:
    from . import local_java, nbt_read
else:
    import local_java, nbt_read
server=root/'server'
state=server/'started.json'
worlds=server
agent=root/'batch.jar'
heartbeat=server/'heartbeat'
serving=server/'serving'
local_server=False
def running():
    try:return time.time()-heartbeat.stat().st_mtime<15
    except FileNotFoundError:return False
def beat(proc):
    while proc.poll() is None:
        heartbeat.touch()
        time.sleep(.4)
    heartbeat.unlink(missing_ok=True)
def generate():
    cp=local_java.classpath()
    src=[root/'Hook.java',root/'Batch.java',root/'Fast.java']
    if not agent.exists() or max(p.stat().st_mtime for p in src)>agent.stat().st_mtime:
        classes=root/'classes'
        subprocess.run([local_java.tool('javac'),'-J-Duser.language=en','-encoding','UTF-8','-proc:none','-d',classes,'-cp',cp,*src],cwd=root,check=True)
        with zipfile.ZipFile(agent,'w') as z:
            z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\nPremain-Class: gallery.Hook\n\n')
            for f in classes.rglob('*.class'):z.write(f,f.relative_to(classes).as_posix())
    return cp
def launch(name):
    global local_server
    local_server=True
    if running(): raise RuntimeError('A server is running. Use stop first.')
    if not re.fullmatch('[A-Za-z0-9_-]+',name): raise ValueError('Use an ASCII world folder name.')
    # The operator must provide their own EULA file. Do not write or accept it.
    consent=server/'eula.txt'
    if not consent.is_file() or not any(line.strip()=='eula=true' for line in consent.read_text('utf-8-sig').splitlines()):
        raise RuntimeError("Read the Minecraft EULA first. If you agree, supply runtime/server/eula.txt yourself.")
    cp=generate()
    for f in ['ready','response','response.tmp','inbox','input.tmp','serving','active']:
        (server/f).unlink(missing_ok=True)
    layers=[{'block':'minecraft:'+b,'height':n} for b,n in [('bedrock',1),('dirt',18),('grass_block',1)]]
    settings=dict(layers=layers,biome='minecraft:plains',structure_overrides=[],features=False,lakes=False)
    props={'level-name':name,'level-seed':2641345,'level-type':'minecraft:flat','generator-settings':json.dumps(settings,separators=(',',':')),
        'generate-structures':'false','server-ip':'127.0.0.1','server-port':0,'online-mode':'false','enforce-secure-profile':'false',
        'enable-query':'false','enable-rcon':'false','gamemode':'creative','difficulty':'peaceful','hardcore':'false','pause-when-empty-seconds':-1,
        'spawn-protection':0,'max-tick-time':-1,'view-distance':3,'simulation-distance':3,'sync-chunk-writes':'false','allow-flight':'true'}
    (server/'server.properties').write_text(''.join(f'{k}={v}\n' for k,v in props.items()))
    (server/'hosts').write_text('127.0.0.1 localhost\n')
    heap=os.environ.get('RV4_HEAP','6G')
    if not re.fullmatch(r'[1-9][0-9]*[mMgG]',heap):raise ValueError('RV4_HEAP must be a JVM heap size, e.g. 6G')
    opts=['--enable-native-access=ALL-UNNAMED','-Xms512M','-Xmx'+heap,'-XX:ActiveProcessorCount=8','-Dfile.encoding=UTF-8','-Djava.awt.headless=true','-Duser.language=en','-Duser.country=US','-Djdk.net.hosts.file=hosts','-javaagent:'+str(agent),'-cp',str(agent)+os.pathsep+cp,'net.minecraft.server.Main','nogui']
    (server/'args.txt').write_text('\n'.join('"'+o.replace('\\','/')+'"' for o in opts),encoding='utf-8')
    fresh=not (server/name/'level.dat').exists()
    with (server/'console.log').open('wb') as log:
        proc=subprocess.Popen([local_java.tool('java'),'@args.txt'],cwd=server,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        state.write_text(json.dumps(dict(pid=proc.pid,name=name)))
    worker=threading.Thread(target=beat,args=(proc,),daemon=True)
    worker.start()
    print(f'Starting {name}, PID {proc.pid}',flush=True)
    until=time.monotonic()+600
    while not (server/'ready').is_file():
        if proc.poll() is not None or time.monotonic()>until:
            raise RuntimeError((server/'console.log').read_text('utf-8',errors='replace')[-4000:])
        time.sleep(.1)
    print('Ready:',server/name,flush=True)
    if fresh:
        print(run("""@load -16 -16 15 15
@wait 10
@expect 0 -45 0 grass_block
@expect 0 -44 0 air
gamerule minecraft:respawn_radius 0
gamerule minecraft:spawn_mobs false
gamerule minecraft:spawn_wandering_traders false
gamerule minecraft:advance_weather false
gamerule minecraft:advance_time false
weather clear
time set noon
setworldspawn 0 -44 0
@wait 4
save-all flush
"""),flush=True)
    serving.touch()
    print('Accepting batches. Stop using mc.py stop in a second shell.',flush=True)
    result=proc.wait()
    worker.join()
    if result!=0: raise RuntimeError((server/'console.log').read_text('utf-8',errors='replace')[-3200:])
def run(cmds,timeout=240):
    if not running():raise RuntimeError('Server is offline. Run mc.py start <name> first.')
    if not local_server:
        limit=time.monotonic()+600
        while not serving.exists():
            if time.monotonic()>limit or not running():raise RuntimeError('Server initialization failed')
            time.sleep(.1)
    if any((server/name).exists() for name in ('inbox','active','response.tmp')):raise RuntimeError('Batch already running')
    (server/'response').unlink(missing_ok=True)
    pending=server/'input.tmp'
    # Keep large builds streaming on both sides of the file barrier.
    with pending.open('w',encoding='utf-8',newline='\n',buffering=1048576) as stream:
        if isinstance(cmds,str):
            stream.write(cmds.lstrip('\ufeff'))
        else:
            for i,cmd in enumerate(cmds):
                if i:stream.write('\n')
                stream.write(cmd if i else cmd.lstrip('\ufeff'))
    pending.rename(server/'inbox')
    until=time.monotonic()+timeout
    while not (server/'response').exists():
        if not running() or time.monotonic()>until:
            raise RuntimeError((server/'console.log').read_text('utf-8',errors='replace')[-2500:])
        time.sleep(.025)
    return (server/'response').read_text(encoding='utf-8')
def patch(folder):
    path=folder/'level.dat'
    data=gzip.decompress(path.read_bytes())
    tag=b'\x01\x00\rallowCommands'
    assert data.count(tag)==1
    allow=data.index(tag)+len(tag)
    data=data[:allow]+b'\1'+data[allow+1:]
    tmp=folder/'level.gallery.tmp'
    tmp.write_bytes(gzip.compress(data))
    assert nbt_read.read(tmp)['Data']['allowCommands']==1
    tmp.replace(path)
    print(json.dumps(nbt_read.world(folder),ensure_ascii=False))
def stop():
    folder=server/json.loads(state.read_text())['name']
    print(run('@stop').strip())
    until=time.monotonic()+600
    while running():
        if time.monotonic()>until: raise RuntimeError('server not stopped')
        time.sleep(.1)
    patch(folder)
    print('Stopped:',folder)
if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    mode,*args=sys.argv[1:]
    if mode=='start':launch(args[0] if args else 'SilicaV5')
    elif mode=='run':
        data=Path(args[0]).read_text('utf-8-sig') if args and args[0]!='-' else sys.stdin.read()
        res=run(data)
        print(res,end='')
        if not res.strip().endswith('errors=0'):sys.exit(1)
    elif mode=='stop': stop()
    elif mode=='status':print('Running' if running() else 'Offline',state.read_text() if state.exists() else '')
    elif mode=='build':generate()
    else:raise ValueError(mode)

