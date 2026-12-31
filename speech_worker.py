"""Optional local-only worker. Reads a job file written by the desktop process."""
import sys,os,json,wave,hashlib
from pathlib import Path

if __name__=='__main__':os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',DO_NOT_TRACK='1',TORCH_FORCE_WEIGHTS_ONLY_LOAD='1')
hub=Path.home()/'.cache/huggingface/hub'
kokoro=hub/'models--hexgrad--Kokoro-82M/snapshots/f3ff3571791e39611d31c381e3a41a3af07b4987'
whisper=hub/'models--openai--whisper-base/snapshots/e37978b90ca9030d5170a5c07aadb050351a65bb'

def verify(path,digest):
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise ValueError('Model checksum mismatch')
    return str(path)

def voice(job,folder):
    import numpy as np
    from kokoro import KModel,KPipeline
    model=verify(kokoro/'kokoro-v1_0.pth','496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4')
    speaker=verify(kokoro/'voices/am_adam.pt','ced7e284aba12472891be1da3ab34db84cc05cc02b5889535796dbf2d8b0cb34')
    net=KModel(config=str(kokoro/'config.json'),model=model,repo_id='hexgrad/Kokoro-82M').eval()
    pipeline=KPipeline(lang_code='a',model=net,device='cpu',repo_id='hexgrad/Kokoro-82M')
    with wave.open(str(folder/'voice.wav'),'wb') as f:
        f.setparams((1,2,24000,0,'NONE',''))
        for i,(_,_,audio) in enumerate(pipeline(job['text'],voice=speaker,speed=job['speed'])):
            f.writeframes((np.clip(audio.cpu().numpy(),-1,1)*32767).astype('<i2').tobytes())
            print('Generated segment',i+1,flush=True)
        if not f.getnframes():raise ValueError('No speech generated')

def transcribe(job,folder):
    import numpy as np
    from transformers import WhisperProcessor,WhisperForConditionalGeneration
    verify(whisper/'model.safetensors','07cadb9f25677c8d50df603e66a98fbd842cce45047139baeb16e6219a1e807b')
    processor=WhisperProcessor.from_pretrained(str(whisper),local_files_only=True)
    model=WhisperForConditionalGeneration.from_pretrained(str(whisper),local_files_only=True,use_safetensors=True).eval()
    cues=[]
    with wave.open(str(folder/'input.wav'),'rb') as wav:
        assert wav.getframerate()==16000 and wav.getnchannels()==1
        while wav.tell()<wav.getnframes():
            offset=wav.tell()/16000
            x=np.frombuffer(wav.readframes(25*16000),dtype='<i2').astype('f')/32768
            if np.max(abs(x))<.001:continue
            features=processor(x,sampling_rate=16000,return_tensors='pt',return_attention_mask=True)
            ids=model.generate(**features,task='transcribe',language=job.get('language') or None,return_timestamps=True)
            decoded=processor.tokenizer.decode(ids[0],skip_special_tokens=True,output_offsets=True)
            for segment in decoded['offsets']:
                text=segment['text'].strip()
                start,stop=segment['timestamp']
                if start is None:continue
                stop=min(stop or len(x)/16000,len(x)/16000)
                if text and start<stop:cues.append([offset+start,offset+stop,text])
            print('Transcribed',round(wav.tell()*100/wav.getnframes()),'%',flush=True)
    if not cues:raise ValueError('No timestamped speech found')
    (folder/'cues.json').write_text(json.dumps(cues),encoding='utf8')

def words(job,folder):
    """Word times come from the attention of the model. Confidence is its probability for each word."""
    import numpy as np,torch
    from transformers import WhisperProcessor,WhisperForConditionalGeneration
    verify(whisper/'model.safetensors','07cadb9f25677c8d50df603e66a98fbd842cce45047139baeb16e6219a1e807b')
    processor=WhisperProcessor.from_pretrained(str(whisper),local_files_only=True);tok=processor.tokenizer
    model=WhisperForConditionalGeneration.from_pretrained(str(whisper),local_files_only=True,use_safetensors=True).eval();found=[];sure=[]
    with wave.open(str(folder/'input.wav'),'rb') as wav:
        total=wav.getnframes();x=np.frombuffer(wav.readframes(total),dtype='<i2').astype('f')/32768
    torch.manual_seed(1);pos=0
    while pos<total:
        # End each part in a quiet moment, so no word is cut.
        stop=min(total,pos+28*16000)
        if stop<total:
            tail=x[stop-8*16000:stop];level=np.convolve(np.abs(tail),np.ones(3200)/3200,'valid');stop=stop-8*16000+int(level.argmin())+1600
        part=x[pos:stop];offset=pos/16000;pos=stop
        if len(part)>1600 and np.max(abs(part))>=.001:
            f=processor(part,sampling_rate=16000,return_tensors='pt',return_attention_mask=True)
            with torch.no_grad():out=model.generate(**f,task='transcribe',language=job.get('language') or None,return_timestamps=True,return_token_timestamps=True,return_dict_in_generate=True,num_beams=1,max_new_tokens=220,temperature=(0.,.3,.6),compression_ratio_threshold=1.7,logprob_threshold=-1.,no_speech_threshold=.6)
            now=[];limit=len(part)/16000
            def close():
                if now:
                    text=tok.decode([i for i,_,_,_ in now]).strip()
                    if text:found.append([offset+min(limit,now[0][1]),offset+min(limit,max(now[-1][2],now[0][1]+.02)),text]);sure.append(float(np.exp(np.mean([p for *_,p in now]))))
                    now.clear()
            for g in out['segments'][0]:
                scores=g['result']['scores'];first=g['idxs'][0]-(len(g['result']['sequences'])-len(scores));before=float(g['start'])
                for i,(t,at) in enumerate(zip(g['tokens'].tolist(),g['token_timestamps'].tolist())):
                    if t<tok.all_special_ids[0]:
                        n=first+i;p=float(torch.log_softmax(scores[n].reshape(-1).float(),-1)[t]) if 0<=n<len(scores) else 0.
                        if tok.convert_ids_to_tokens(t).startswith('Ġ') or any(ord(c)>0x2e80 for c in tok.decode([t])):close()
                        now.append((t,before,at,p))
                    before=at
            close()
        print('Transcribed',round(pos*100/total),'%',flush=True)
    (folder/'words.json').write_text(json.dumps(dict(words=found,confidence=sure)),encoding='utf8')

if __name__=='__main__':
    path=Path(sys.argv[1])
    job=json.loads(path.read_text(encoding='utf8'))
    import torch
    torch.set_num_threads(min(4,os.cpu_count() or 1))
    dict(voice=voice,words=words).get(job['task'],transcribe)(job,path.parent)
