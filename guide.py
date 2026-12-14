"""Build or reuse the GPU engine and render a C++ motion guide."""
import argparse, hashlib, json, os, platform, re, shutil, subprocess as sp, sys, tempfile, time
from pathlib import Path
root=Path(__file__).resolve().parent
engine=root/'engine'
films=root/'films'
cache=root/'.build'
out=root/'renders'
layers={'guide':0,'clean':0,'wire':1,'depth':2,'ids':3}
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as src:
        for chunk in iter(lambda:src.read(1048576),b''):h.update(chunk)
    return h.hexdigest()
def key(files):
    h=hashlib.sha256()
    for path in sorted(files):
        h.update(path.relative_to(root).as_posix().encode()+b'\0')
        h.update(bytes.fromhex(digest(path)))
    return h.hexdigest()
def namecheck(name):
    if not re.fullmatch('[a-z0-9][a-z0-9_-]{0,49}',name):
        raise ValueError('Choose a short lowercase name, e.g. crossing-02')
    return films/name
def opengl_tools():
    cxx=[os.environ.get('CXX','c++'),'-std=c++17','-O2','-pthread','-I',engine]
    if sys.platform=='darwin':return cxx,['-framework','OpenGL']
    if sys.platform!='linux':raise RuntimeError('Use Windows x64, macOS or Linux.')
    headers=cache/'linux/usr/include'
    if headers.is_dir():
        return [*cxx,'-I',headers],['-l:libGL.so.1','-l:libEGL.so.1']
    return cxx,['-lGL','-lEGL']
def build(name):
    folder=namecheck(name)
    if not (folder/'film.cpp').is_file():raise ValueError('Unknown film. Try guide.py --list')
    windows=os.name=='nt'
    shader='preview.hlsl' if windows else 'preview.glsl'
    inputs=[engine/'compile.cmd'] if windows else [root/'guide.py',engine/'gl_context.hpp',engine/'opengl.hpp']
    libkey=key([engine/'api.hpp',engine/'renderer.cpp',engine/shader,*inputs])
    sources=[p for p in folder.rglob('*') if p.is_file() and p.suffix.lower() in ('.cpp','.h','.hpp','.inc','.inl')]
    filmkey=key([*sources,engine/'scene.hpp',engine/'film.hpp'])
    platform_cache=cache
    if not windows:
        cxx,libs=opengl_tools()
        compiler=shutil.which(cxx[0])
        if not compiler:raise RuntimeError(f'C++ compiler {cxx[0]} not found. Run python3 doctor.py.')
        cxx[0]=str(Path(compiler).absolute())
        toolkey=hashlib.sha256(os.fsencode(cxx[0])).hexdigest()[:12]
        platform_cache=cache/(sys.platform+'-'+platform.machine())/toolkey
    home=platform_cache/libkey[:16]
    home.mkdir(parents=True,exist_ok=True)
    target=home/(name+'-'+filmkey[:16]+('.exe' if windows else ''))
    if windows:
        lib=home/'Guide.dll'
        products=[lib,home/'Guide.lib']
        compile_engine=[engine/'compile.cmd','engine']
        compile_film=[engine/'compile.cmd','film',folder/'film.cpp',target.stem]
    else:
        mac=sys.platform=='darwin'
        lib=home/('libGuide.dylib' if mac else 'libGuide.so')
        products=[lib]
        shared=['-dynamiclib','-install_name','@loader_path/'+lib.name] if mac else ['-shared','-fPIC']
        search=[] if mac else ['-Wl,-rpath,$ORIGIN']
        compile_engine=[*cxx,*shared,engine/'renderer.cpp',*libs,'-o',lib.name]
        compile_film=[*cxx,folder/'film.cpp','-L',home,'-lGuide',*search,'-o',target.name]
    record={'engine_source':libkey,'film_source':filmkey,'engine_rebuilt':False,'film_rebuilt':False}
    for kind,paths,args in [('engine',[*products,home/shader],compile_engine),('film',[target],compile_film)]:
        if not all(p.is_file() and p.stat().st_size for p in paths):
            print('Building',kind,flush=True)
            start=time.perf_counter()
            if windows:
                sp.run(args,cwd=home,check=True)
                if kind=='engine':shutil.copyfile(engine/shader,home/shader)
            else:
                with tempfile.TemporaryDirectory(dir=home) as tmp:
                    sp.run(args,cwd=tmp,check=True)
                    if kind=='engine':shutil.copyfile(engine/shader,Path(tmp)/shader)
                    for path in paths:(Path(tmp)/path.name).replace(path)
            record[kind+'_seconds']=round(time.perf_counter()-start,4)
            record[kind+'_rebuilt']=True
        else:print('Reusing',kind,flush=True)
    record['renderer_sha256']=digest(lib)
    record['film_exe_sha256']=digest(target)
    lines=sp.check_output([target],cwd=home).decode('utf-8').splitlines()
    fps=int(lines.pop(0))
    start=0;shots=[]
    for i,line in enumerate(lines,1):
        length,slug=line.split('\t',1)
        shots.append(dict(shot=i,name=slug,first=start,frames=int(length),seconds=round(start/fps,5)))
        start+=int(length)
    return target,dict(film=name,fps=fps,film_frames=start,shots=shots,**record)
def render(name,layer='guide',shot=None,start=None,count=None,nv=False,destination=None,info=False):
    target,r=build(name)
    fps=r['fps']
    if info:
        print(name,fps,'fps')
        for s in r['shots']: print('{shot:02d}  {first:5d}  {frames:4d} frames   {name}'.format(**s))
        return r
    if shot is not None:
        if start is not None or count is not None:raise ValueError('Choose --shot or a frame range')
        if not 1<=shot<=len(r['shots']):raise ValueError('Shot index outside film')
        s=r['shots'][shot-1];start=s['first'];count=s['frames']
        suffix='-shot%02d'%shot
    else:
        start=0 if start is None else start
        count=r['film_frames']-start if count is None else count
        suffix='' if start==0 and count==r['film_frames'] else f'-f{start}-{start+count-1}'
    if count<1 or start<0 or start+count>r['film_frames']:raise ValueError('Frame range outside film')
    encoder='h264_nvenc' if nv else 'libx264'
    dst=Path(destination).resolve() if destination else out/name/(name+'-'+layer+suffix+('-nv' if nv else '')+'.mp4')
    if dst.suffix.lower()!='.mp4':raise ValueError('Output must be an MP4')
    if destination and (dst.exists() or dst.with_suffix('.json').exists()):raise ValueError('Choose a new filename for --out')
    dst.parent.mkdir(exist_ok=True,parents=True)
    args=[target,str(start),str(count),str(layers[layer]),'1' if layer=='clean' else '0']
    options=['-preset','p4','-tune','hq','-rc','constqp','-qp','14'] if nv else ['-preset','fast','-threads','8','-crf','14']
    cmd=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-framerate',str(fps),
         '-pixel_format','rgb24','-video_size','1920x1080','-i','pipe:0',
         '-vf','scale=out_color_matrix=bt709:flags=lanczos,format=yuv420p','-an','-c:v',encoder,*options,
         '-color_primaries','bt709','-colorspace','bt709','-color_trc','bt709',
         '-movie_timescale',str(fps),'-movflags','+faststart']
    with tempfile.TemporaryDirectory(prefix='render-',dir=dst.parent) as tmp:
        path=Path(tmp)/'output.mp4'
        begin=time.perf_counter()
        with tempfile.TemporaryFile() as log,sp.Popen(args,cwd=target.parent,stdout=sp.PIPE,stderr=log) as src:
            try:
                encode=sp.run([*cmd,path],stdin=src.stdout)
            finally:
                src.stdout.close()
            src.wait()
            elapsed=time.perf_counter()-begin
            log.seek(0)
            msg=log.read().decode('utf-8',errors='replace')
            if src.returncode or encode.returncode:raise RuntimeError(f'Renderer {src.returncode:#x}, encoder {encode.returncode}. '+msg)
        meta=json.loads(sp.check_output(['ffprobe','-v','error','-count_frames','-of','json','-show_entries','stream=codec_name,width,height,r_frame_rate,nb_read_frames,duration,color_space',path]))['streams']
        if len(meta)!=1:raise RuntimeError('Expected one stream')
        stream=meta[0]
        if [stream['codec_name'],stream['width'],stream['height'],stream['r_frame_rate'],int(stream['nb_read_frames']),stream['color_space']]!=['h264',1920,1080,f'{fps}/1',count,'bt709'] or abs(float(stream['duration'])-count/fps)>.00001:
            raise RuntimeError('Decoded file does not match request')
        r.update(file=dst.name,layer=layer,first=start,frames=count,encoder=encoder,export_seconds=round(elapsed,4),
                 adapter=msg.split('Hardware adapter: ')[-1].splitlines()[0],video=stream,mp4_sha256=digest(path))
        os.replace(path,dst)
    dst.with_suffix('.json').write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
    print(f"{r['adapter']} | {count} frames | {elapsed:.3f} s from launch to MP4 | {dst}",flush=True)
    return r
def new(name):
    dest=namecheck(name)
    dest.mkdir(exist_ok=False)
    shutil.copyfile(films/'starter'/'film.cpp',dest/'film.cpp')
    print('Created',dest/'film.cpp')
def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('film',nargs='?')
    cli.add_argument('--new',metavar='NAME',help='Create a fresh film from the starter')
    cli.add_argument('--list',action='store_true')
    cli.add_argument('--info',action='store_true',help='Show the shot list and stop')
    cli.add_argument('--pass',choices=layers,default='guide',dest='layer')
    cli.add_argument('--shot',type=int,help='One shot, starting at 1')
    cli.add_argument('--start',type=int,help='First frame, starting at 0')
    cli.add_argument('--frames',type=int,dest='count')
    cli.add_argument('--nv',action='store_true',help='Encode H.264 with NVIDIA NVENC instead of libx264')
    cli.add_argument('--out',type=Path,dest='destination')
    a=cli.parse_args()
    if a.list:
        print('\n'.join(sorted(f.parent.name for f in films.glob('*/film.cpp'))));return
    if a.new:new(a.new);return
    if not a.film:cli.print_help();return
    render(a.film,a.layer,a.shot,a.start,a.count,a.nv,a.destination,a.info)
if __name__=='__main__':
    try:main()
    except (OSError,RuntimeError,ValueError,sp.CalledProcessError) as e:sys.exit(str(e))
