"""Local, non-destructive Klipp project renderer. Times refer to the source."""
import errno, argparse, functools, json, math, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
STATE = BASE / '.runtime'
ROOT = Path('/Volumes/Storage/AI Projects')
PHOTOS = {'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff','.heic','.avif'}
MOVIES = {'.mov','.mp4','.mkv','.m4v','.webm','.avi','.wmv','.mts','.m2ts','.mpg','.mpeg'}
PROTOCOL = ['-protocol_whitelist','file','-format_whitelist',
            'mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,avi,asf,mpegts,mpeg,image2,png_pipe,jpeg_pipe,webp_pipe,bmp_pipe,tiff_pipe,heif']

def check(ok, why):
    if not ok:
        raise ValueError(why)

def call(*args):
    result = subprocess.run(list(map(str,args)), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    check(not result.returncode, result.stderr[-1800:] or f'{args[0]} exited {result.returncode}')
    return result.stdout.strip()

def ff(*args):
    return call('ffmpeg','-nostdin','-v','error','-xerror','-n',*args)

@functools.lru_cache(None)
def hardware():
    """Apple's VideoToolbox encoders, if this FFmpeg has them and they actually open."""
    if sys.platform!='darwin':
        return False
    try:
        for enc in ('hevc_videotoolbox','h264_videotoolbox'):
            ff('-f','lavfi','-i','color=black:s=256x256:r=30:d=0.2','-c:v',enc,'-q:v','65','-prio_speed','1','-f','null','-')
        return True
    except ValueError:
        return False

def encoder(codec):
    """Final MP4 video encoder: hardware on Apple silicon (many times faster at 4K), else x264/x265."""
    tag=['-tag:v','hvc1'] if codec=='hevc' else []
    if hardware():
        # prio_speed: about 1.8x faster at 4K for the same size and near-identical SSIM (M4, 2026-12-15)
        return [f'{"hevc" if codec=="hevc" else "h264"}_videotoolbox','-q:v','65','-prio_speed','1','-allow_sw','0',*tag]
    return ['libx265' if codec=='hevc' else 'libx264','-crf','18','-preset','fast',*tag]

LOUDNESS = -16  # LUFS, the usual level for online video

@functools.lru_cache(None)
def gain(file,start,length):
    """Decibels that bring this stretch of a clip to LOUDNESS (EBU R 128, whole stretch measured first)."""
    result=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-nostats',*PROTOCOL,'-ss',str(start),'-t',str(length),'-i',file,
                           '-map','0:a:0','-vn','-af','ebur128','-f','null','-'],stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
    found=re.findall(r'\bI:\s*(-?[\d.]+) LUFS',result.stderr)
    level=float(found[-1]) if found and not result.returncode else -99
    # silence or too short to measure stays as it is; quiet clips are raised by 24 dB at most
    return 0 if level<-60 else max(-30,min(24,LOUDNESS-level))

def seconds(t):
    value = 0
    for part in str(t).split(':'):
        value = value*60 + float(part)
    check(math.isfinite(value) and value>=0, 'Invalid time')
    return value

def probe(file):
    path = Path(file).expanduser().resolve(strict=True)
    check(path.is_file() and path.suffix.lower() in PHOTOS|MOVIES, f'Unsupported input {path}')
    data = json.loads(call('ffprobe','-v','error',*PROTOCOL,'-show_streams','-show_format','-of','json',path))
    video = next((s for s in data['streams'] if s['codec_type']=='video' and not s.get('disposition',{}).get('attached_pic')),None)
    check(video, f'No video or picture in {path}')
    photo = path.suffix.lower() in PHOTOS
    return dict(file=str(path),photo=photo,width=video['width'],height=video['height'],
                codec=video['codec_name'],audio=any(s['codec_type']=='audio' for s in data['streams']),
                duration=0 if photo else seconds(video.get('duration') or data['format']['duration']))

def keep(length,cuts):
    ranges = []
    cursor = 0
    for a,b in sorted((seconds(a),seconds(b)) for a,b in cuts):
        check(0<=a<b<=length,'Cut outside source or reversed')
        if cursor<a:
            ranges.append((cursor,a))
        cursor=max(cursor,b)
    if cursor<length:
        ranges.append((cursor,length))
    check(ranges,'Cuts remove entire source')
    return ranges

def grid(count):
    cols=math.ceil(math.sqrt(count))
    rows=math.ceil(count/cols)
    for i in range(count):
        row,col=divmod(i,cols)
        n=min(cols,count-row*cols)
        yield [col/n,row/rows,1/n,1/rows]

def geometry(rect,w,h):
    x,y,a,b=map(float,rect)
    check(0<=x<x+a<=1.000001 and 0<=y<y+b<=1.000001,'Panel outside canvas')
    left,top,right,bottom=[2*round(v/2) for v in (x*w,y*h,(x+a)*w,(y+b)*h)]
    check(right-left>=2 and bottom-top>=2,'Panel too small')
    return left,top,right-left,bottom-top

def plan(project):
    check(project.get('version',1)==1,'Unsupported project version')
    check(not set(project)-set('version panels size duration audio normalize fps codec fit'.split()),'Unknown project option')
    width,height=map(int,project.get('size',[1920,1080]))
    fps=int(project.get('fps',30))
    check(1<=fps<=120 and min(width,height)>=2 and not (width%2 or height%2),'Use even dimensions and 1–120 fps')
    panels=project['panels']
    check(panels,'Add media first')
    audio=project.get('audio',1)
    check(type(audio)==int and 0<=audio<=len(panels),'Use 0 for silent or a panel number')
    tracks=[]
    inspect=functools.lru_cache(None)(probe)
    for panel,default in zip(panels,grid(len(panels))):
        check(not set(panel)-{'clips','rect','fit'},'Unknown panel option')
        fit=panel.get('fit',project.get('fit','contain'))
        check(fit in ('cover','contain'),'Use cover or contain')
        clips=[]
        for item in panel['clips']:
            c={'file':item} if isinstance(item,str) else item
            check(not set(c)-set('file start end remove seconds'.split()),'Unknown clip option')
            m=inspect(c['file'])
            if m['photo']:
                check(set(c)<={'file','seconds'},'Photos use seconds')
                ranges=[(0,seconds(c.get('seconds',5)))]
            elif 'remove' in c:
                check(set(c)=={'file','remove'},'Use remove alone')
                ranges=keep(m['duration'],c['remove'])
            else:
                check('seconds' not in c,'Use start and end for video')
                ranges=[(seconds(c.get('start',0)),seconds(c.get('end',m['duration'])))]
            for a,b in ranges:
                check(b-a>=1/fps-1e-8 and (m['photo'] or b<=m['duration']+.00001),'Invalid range or shorter than one frame')
                clips.append(dict(m,start=a,length=b-a))
        check(clips,'Empty panel')
        tracks.append(dict(clips=clips,rect=geometry(panel.get('rect',default),width,height),
                           fit=fit,length=sum(c['length'] for c in clips)))
    length=seconds(project.get('duration',max(t['length'] for t in tracks)))
    check(length>=1/fps,'Output shorter than a frame')
    if audio and not any(c['audio'] for c in tracks[audio-1]['clips']):
        check('audio' not in project,'Selected panel has no sound. Choose audio 0 for silence.')
        audio=0
    normalize=project.get('normalize',True)
    check(type(normalize)==bool,'Use true or false for normalize')
    codec=project.get('codec','hevc')
    check(codec in ('h264','hevc'),'Unknown codec')
    return dict(size=[width,height],duration=length,audio=audio,normalize=bool(audio) and normalize,tracks=tracks,fps=fps,codec=codec)

def pane(track,path,fps,sound,limit,threads=4,normalize=True):
    # Intermediate only: ultrafast is ~3x quicker than veryfast with panels in parallel, near-identical SSIM
    # (the final encode limits quality). Hardware H.264 does not scale across parallel panels.
    _,_,w,h=track['rect']
    args=[]
    graph=[]
    links=''
    remain=limit
    for i,c in enumerate(track['clips']):
        if remain<.000001:
            break
        length=min(remain,c['length'])
        remain-=length
        args+=PROTOCOL+['-threads','2']
        if c['photo']:
            args+=['-loop','1','-framerate',str(fps)]
        elif c['start']:
            args+=['-ss',str(c['start'])]
        args+=['-t',str(length),'-i',c['file']]
        scale=(f'increase:force_divisible_by=2:reset_sar=1,crop={w}:{h}' if track['fit']=='cover'
               else f'decrease:force_divisible_by=2:reset_sar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2')
        graph.append(f'[{i}:V:0]setpts=PTS-STARTPTS,fps={fps},scale={w}:{h}:force_original_aspect_ratio={scale},format=yuv420p,tpad=stop_mode=clone:stop_duration=1,trim=duration={length}[v{i}]')
        links+=f'[v{i}]'
        if sound:
            # one fixed gain per clip (no pumping), then a limiter so raised peaks cannot clip
            level=f',volume={gain(c["file"],c["start"],length):.2f}dB,alimiter=limit=0.89:level=disabled' if normalize and c['audio'] else ''
            source=f'[{i}:a:0]aresample=48000,aformat=channel_layouts=stereo{level},apad' if c['audio'] else 'anullsrc=r=48000:cl=stereo'
            graph.append(f'{source},atrim=duration={length},asetpts=PTS-STARTPTS[a{i}]')
            links+=f'[a{i}]'
    graph.append(links+f'concat=n={links.count("[v")}:v=1:a={int(sound)}[v]'+('[a]' if sound else ''))
    ff(*args,'-filter_complex',';'.join(graph),'-map','[v]',*(['-map','[a]','-c:a','pcm_s16le'] if sound else []),
       '-c:v','libx264','-preset','ultrafast','-crf','14','-threads',threads,'-t',min(limit,track['length']),path)

def destination(file):
    out=Path(file).expanduser().absolute()
    if BASE==ROOT/'projects/klipp-skill':
        check(ROOT in out.parent.resolve(strict=True).parents or out.parent.resolve()==ROOT,'Save under the external AI Projects folder')
    check(not os.path.lexists(out),'Destination exists. Choose a new name.')
    return out

def render(project,file,preview=False):
    out=destination(file)
    check(out.suffix.lower()=='.mp4','Choose an MP4 output')
    if preview:
        w,h=project.get('size',[1920,1080])
        project=dict(project,size=[max(2,round(v*min(1,720/max(w,h))/2)*2) for v in (w,h)],codec='h264')
    p=plan(project)
    length=min(10,p['duration']) if preview else p['duration']
    w,h=p['size']
    fps=p['fps']
    sound=p['audio']
    check(shutil.disk_usage(STATE).free> (34*1024**3 if BASE==ROOT/'projects/klipp-skill' else 1024**3),'Low scratch space')
    with tempfile.TemporaryDirectory(dir=STATE/'tmp') as tmp:
        args=[]
        filters=[f'color=black:s={w}x{h}:r={fps}:d={length}[base0]']
        tracks=p['tracks']
        paths=[Path(tmp)/f'{i}.mkv' for i in range(len(tracks))]
        jobs=min(len(tracks),max(1,(os.cpu_count() or 4)//3))
        threads=max(2,(os.cpu_count() or 4)//jobs)
        with ThreadPoolExecutor(jobs) as pool:
            # panels are independent: normalize them side by side, not one after another
            list(pool.map(lambda i:pane(tracks[i],paths[i],fps,i+1==sound,length,threads,p['normalize']),range(len(tracks))))
        for i,(t,path) in enumerate(zip(tracks,paths)):
            args+=['-stream_loop','-1','-threads','2','-i',path]
            x,y=t['rect'][:2]
            filters.append(f'[base{i}][{i}:v]overlay={x}:{y}:shortest=1[base{i+1}]')
        final=Path(tmp)/'finished.mp4'
        ff(*args,'-filter_complex',';'.join(filters),'-map',f'[base{len(p["tracks"])}]',
           *(['-map',f'{sound-1}:a:0','-c:a','aac','-b:a','192k'] if sound else []),
           '-t',length,'-c:v',*encoder(p['codec']),'-pix_fmt','yuv420p','-movflags','+faststart',final)
        result=probe(final)
        check((result['width'],result['height'],result['audio'],result['codec'])==(w,h,bool(sound),p['codec'])
              and abs(result['duration']-length)<=1/fps+.002,'Output verification failed')
        ff('-i',final,'-f','null','-')  # software decode is ~3x faster than VideoToolbox here
        try:
            os.link(final,out)
        except OSError as err:
            if err.errno!=errno.EXDEV:
                raise
            with tempfile.TemporaryDirectory(dir=out.parent) as stage:
                copy=Path(stage)/'verified.mp4'
                shutil.copyfile(final,copy)
                check(copy.stat().st_size==final.stat().st_size,'Incomplete output copy')
                os.link(copy,out)
        return dict(result,file=str(out))

def main():
    parser=argparse.ArgumentParser()
    subs=parser.add_subparsers(dest='cmd')
    subs.add_parser('doctor')
    subs.add_parser('inspect').add_argument('files',nargs='+')
    for mode in ('plan','preview','render'):
        sub=subs.add_parser(mode)
        sub.add_argument('project')
        if mode!='plan':
            sub.add_argument('output')
        sub.add_argument('--files',nargs='+',help='Replace template slots in order')
    ui=subs.add_parser('studio')
    ui.add_argument('files',nargs='*')
    ui.add_argument('--no-open',action='store_true')
    a=parser.parse_args()
    if a.cmd=='doctor':
        return {b:call(b,'-version').splitlines()[0] for b in ('ffmpeg','ffprobe')}
    if a.cmd=='inspect':
        return list(map(probe,a.files))
    if a.cmd in (None,'studio'):
        import studio
        return studio.start(getattr(a,'files',[]),getattr(a,'no_open',False))
    project=json.loads(Path(a.project).read_text())
    project=project.get("project",project)
    if a.files:
        used=set()
        def bind(clip):
            item={'file':clip} if isinstance(clip,str) else dict(clip)
            key=item['file']
            check(key.startswith('$') and key[1:].isdigit(),'Templates use $1, $2, ... in place of each filename')
            slot=int(key[1:])
            check(1<=slot<=len(a.files),f'Missing slot {key}')
            used.add(slot)
            item['file']=a.files[slot-1]
            return item
        for panel in project['panels']:
            panel['clips']=[bind(c) for c in panel['clips']]
        check(len(used)==len(a.files),'Unused template inputs')
    return plan(project) if a.cmd=='plan' else render(project,a.output,a.cmd=='preview')

if __name__=='__main__':
    try:
        print(json.dumps(main(),indent=2))
    except (OSError,ValueError,KeyError,TypeError,IndexError) as error:
        sys.exit(f'Klipp: {error}')
