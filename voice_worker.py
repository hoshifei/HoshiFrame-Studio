"""Persistent offline speech worker, started with the optional .ai Python. One JSON request and answer per line."""
import sys,os,json,hashlib,wave,time
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1',TORCH_FORCE_WEIGHTS_ONLY_LOAD='1')

def checked(f):
    with open(f['path'],'rb') as s:
        if hashlib.file_digest(s,'sha256').hexdigest()!=f['sha256']:raise ValueError('Model checksum mismatch: '+os.path.basename(f['path']))
    return f['path']

class Kokoro:
    rate=24000
    def __init__(self,files,device):
        from kokoro import KModel
        self.device=device;self.net=KModel(config=checked(files['config.json']),model=checked(files['kokoro-v1_0.pth']),repo_id='hexgrad/Kokoro-82M').to(device).eval();self.pipes={};self.known={}
    def speak(self,text,voice,speed):
        import torch
        from kokoro import KPipeline
        path=self.known.get(voice['path']) or self.known.setdefault(voice['path'],checked(voice));lang=os.path.basename(path)[0]
        pipe=self.pipes.get(lang) or self.pipes.setdefault(lang,KPipeline(lang_code=lang,model=self.net,device=self.device,repo_id='hexgrad/Kokoro-82M'))
        # A fixed seed gives the same sentence the same sound each time.
        torch.manual_seed(0);parts=[a.cpu() for _,_,a in pipe(text,voice=path,speed=speed) if a is not None]
        if not parts:raise ValueError('No speech in this sentence')
        return torch.cat(parts).numpy()
# A new engine needs a class like Kokoro and an entry in engine/voices.json.
ADAPTERS=dict(kokoro=Kokoro)

def main():
    out=os.fdopen(os.dup(1),'w',encoding='utf8',buffering=1);os.dup2(2,1)   # Libraries that print cannot break the protocol.
    say=lambda **k:out.write(json.dumps(k)+'\n');sys.stdin.reconfigure(encoding='utf8')
    try:
        start=time.time();setup=json.loads(sys.stdin.readline());import numpy as np,torch
        torch.set_num_threads(max(1,min(int(setup['threads']),os.cpu_count() or 1)));device='cuda' if setup['gpu'] and torch.cuda.is_available() else 'cpu'
        try:model=ADAPTERS[setup['adapter']](setup['files'],device)
        except torch.OutOfMemoryError:device='cpu';torch.cuda.empty_cache();model=ADAPTERS[setup['adapter']](setup['files'],device)
        say(ready=True,device=device,load=round(time.time()-start,2))
    except Exception as exc:say(fatal=str(exc)[:300]);return
    for line in sys.stdin:
        job=json.loads(line);start=time.time()
        try:
            x=np.clip(model.speak(job['text'],job['voice'],job['speed']),-1,1);part=job['out']+f'.{os.getpid()}.part'
            with wave.open(part,'wb') as w:w.setparams((1,2,model.rate,0,'NONE',''));w.writeframes((x*32767).astype('<i2').tobytes())
            os.replace(part,job['out']);say(id=job['id'],seconds=len(x)/model.rate,took=round(time.time()-start,3))
        except Exception as exc:say(id=job['id'],error=str(exc)[:300])
if __name__=='__main__':main()
