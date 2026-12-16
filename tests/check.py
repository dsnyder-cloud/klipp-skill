import os, sys, tempfile
from pathlib import Path
sys.path.insert(0,'klipp/scripts')
from engine import *
with tempfile.TemporaryDirectory(dir=STATE/'tmp') as d:
    red,blue,photo=[str(Path(d)/f) for f in ('red clip.mp4','blue.mp4','still.png')]
    ff('-f','lavfi','-i','color=red:s=128x96:r=30:d=3','-f','lavfi','-i','anullsrc=r=48000:cl=stereo','-t','3','-c:v','libx264','-c:a','aac',red)
    ff('-f','lavfi','-i','color=blue:s=96x128:r=30:d=1','-c:v','libx264',blue)
    ff('-f','lavfi','-i','color=green:s=96x128','-frames:v','1',photo)
    def test(name,panels,expected,**opts):
        project=dict(size=[288,216],panels=[{'clips':c} for c in panels],**opts)
        assert abs(plan(project)['duration']-expected)<.001
        path=Path(d)/(name+'.mp4')
        print(name,render(project,path),flush=True)
        try: render(project,path)
        except ValueError: pass
        else: raise AssertionError('overwrite')
        return path
    test('cuts',[[dict(file=red,remove=[[.5,1.2],[1,1.5]])]],2)
    f=test('pins',[[red],[blue],[blue,dict(file=red,end=1)]],3,audio=1,fit='cover')
    for t,channel in ((.5,2),(1.5,0),(2.5,2)):
        pixel=subprocess.check_output(['ffmpeg','-v','error','-ss',str(t),'-i',f,'-vf','crop=4:4:142:160,scale=1:1,format=rgb24','-frames:v','1','-f','rawvideo','-'])
        assert pixel[channel]>200,pixel
    test('nine',[[photo]]*9,.5,duration=.5)
    test('merge',[[blue,red,dict(file=photo,seconds=1)]],5,audio=1)
    assert plan(dict(panels=[{'clips':[blue]}]))['codec']=='hevc' and plan(dict(panels=[{'clips':[blue]}]))['size']==[1920,1080]
    test('h264',[[blue]],1,codec='h264')
    loud,quiet=[str(Path(d)/f) for f in ('loud.mp4','quiet.mp4')]
    for file,volume in ((loud,'4'),(quiet,'0.4')):
        ff('-f','lavfi','-i','color=red:s=96x96:r=30:d=4','-f','lavfi','-i',f'sine=frequency=440:sample_rate=48000,volume={volume}','-t','4','-c:v','libx264','-c:a','aac',file)
    def levels(path):
        return [-gain(str(path),start,4) for start in (0,4)]  # how far each half is from the target
    assert plan(dict(panels=[{'clips':[loud]}]))['normalize'] and not plan(dict(panels=[{'clips':[blue]}]))['normalize']
    even=levels(test('even',[[loud,quiet]],8)); raw=levels(test('raw',[[loud,quiet]],8,normalize=False))
    assert max(map(abs,even))<1.5 and abs(even[0]-even[1])<1 and abs(raw[0]-raw[1])>15,(even,raw)
    print('PASS')
