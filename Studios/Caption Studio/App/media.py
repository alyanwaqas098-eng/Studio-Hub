import os,json,subprocess as sp,numpy as np
from pathlib import Path
from sound import R,db,rms,mix
os.environ['HF_HUB_OFFLINE']='1'
def probe(f):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(f)]))
def ff(*args):
    return ['ffmpeg','-nostdin','-v','error',*map(str,args)]
def meter(f):
    msg=sp.run(['ffmpeg','-nostdin','-hide_banner','-nostats','-i',str(f),'-vn','-af','loudnorm=print_format=json','-f','null','-'],stderr=sp.PIPE,check=True).stderr.decode(errors='replace')
    data=json.loads(msg[msg.rindex('{'):msg.rindex('}')+1])
    return {k:max(-140,float(data[k])) for k in ['input_i','input_tp']}
def extract(src,folder,offset):
    path=folder/'source.wav'
    if not path.exists():
        tmp=folder/'audio.tmp.wav'
        sp.run(ff('-y','-i',src,'-vn','-af',f'asetpts=PTS-STARTPTS+({offset})/TB,aresample=48000:async=1:first_pts=0','-ac',2,'-c:a','pcm_f32le',tmp),check=True)
        tmp.replace(path)
    return path
def words(path,c,folder):
    if not path or not c['enabled']:return []
    cache=folder/('words-'+Path(c['model']).name+'-'+str(c['language'])+'.json')
    if cache.exists():return json.loads(cache.read_text(encoding='utf-8'))
    from faster_whisper import WhisperModel
    def run(device):
        model=WhisperModel(c['model'],device=device,compute_type='int8' if device=='cpu' else 'float16',local_files_only=True,cpu_threads=6)
        segments,_=model.transcribe(str(path),language=c['language'],word_timestamps=True,beam_size=5,condition_on_previous_text=False,vad_filter=True,vad_parameters={'min_silence_duration_ms':420,'speech_pad_ms':200})
        return [dict(text=w.word.strip(),startMs=round(w.start*1000),endMs=round(w.end*1000),confidence=round(w.probability,3)) for seg in segments for w in seg.words if w.word.strip()]
    try:result=run(c['device'])
    except RuntimeError:
        if c['device']=='cpu':raise
        print('GPU unavailable, using CPU');result=run('cpu')
    cache.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result
def soundtrack(path,duration,c,lib,offset,ws,make):
    track=np.zeros((round(duration*R),2),'f')
    report={}; cues=[]
    if path:
        a=np.frombuffer(sp.check_output(ff('-i',path,'-f','f32le','-')),'<f4').reshape(-1,2)
        n=min(len(track),len(a));track[:n]=a[:n]
        src=meter(path);report['source']=src
        if c['audio']['enabled']:
            gain=min(c['audio']['maxGainDb'],c['audio']['targetLUFS']-src['input_i'],-2-src['input_tp'])
            track*=10**(gain/20);report['gainDb']=gain
        levels=[db(rms(track[int(w['startMs']*48):int(w['endMs']*48)])) for w in ws]
        for w,l in zip(ws,levels):w['energy']=float(np.clip((l-np.median(levels))/4,-1,2))
    groups,moves=make()
    if c['sfx']['enabled'] and lib:cues=mix(track,lib,groups,moves,c['sfx'],offset)
    if cues or c['audio']['enabled']:track*=min(1,.79/max(1e-7,float(abs(track).max())))
    return track,groups,moves,cues,report