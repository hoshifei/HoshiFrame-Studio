"""What an export can be: formats for people, and the encoders behind each of them.

H.264 and AAC belong to Windows. Names with _mf call Windows Media Foundation, and HoshiFrame Studio holds no codec
of its own for them. AV1, VP9, FFV1, Opus, FLAC and WAV come from open libraries that are part of the program.
Nothing is offered because it is in a list: available() asks what is there, and encoders.probe_encoders() really encodes.
"""
from functools import lru_cache

# Encoder → name for FFmpeg, pixel format, options, label, graphics card that does the work (or None)
ENCODERS={
    'h264_mf_gpu':('h264_mf','nv12',{'hw_encoding':'1','profile':'100'},'H.264 • Windows, graphics card','Graphics card through Windows'),
    'h264_mf':('h264_mf','nv12',{'profile':'100','rate_control':'u_vbr','compression_level':'60'},'H.264 • Windows, processor',None),
    'av1_nvenc':('av1_nvenc','nv12',{'preset':'p5','tune':'hq','rc':'vbr','spatial-aq':'1'},'AV1 • NVIDIA','NVIDIA NVENC'),
    'av1_amf':('av1_amf','nv12',{'quality':'quality','rc':'vbr_peak'},'AV1 • AMD','AMD AMF'),
    'libsvtav1':('libsvtav1','yuv420p',{'preset':'8'},'AV1 • SVT-AV1, processor',None),
    'libvpx-vp9':('libvpx-vp9','yuv420p',{'deadline':'realtime','cpu-used':'6','row-mt':'1','tile-columns':'2'},'VP9 • libvpx, processor',None),
    'ffv1':('ffv1','yuv420p',{'level':'3','slices':'16','slicecrc':'1'},'FFV1 • processor',None)}
HARDWARE={k:v[4] for k,v in ENCODERS.items() if v[4]}
# Format → title, endings (the first is the usual one), encoders in the order they are tried, sound encoder, rate compared with H.264, text
FORMATS={
    'mp4':('MP4 — Maximum Compatibility',('.mp4',),('h264_mf_gpu','h264_mf'),'aac_mf',1.,'H.264 and AAC. Plays almost everywhere and suits YouTube. Windows does the encoding.'),
    'av1':('AV1 — High Quality',('.mp4','.mkv','.webm'),('av1_nvenc','av1_amf','libsvtav1'),'libopus',.6,'AV1 and Opus. Smaller files at the same quality. Older players and televisions cannot play it.'),
    'webm':('WebM — Web Video',('.webm','.mkv'),('libvpx-vp9',),'libopus',.7,'VP9 and Opus. Made for browsers. The processor encodes, so it takes longer.'),
    'lossless':('Lossless — Professional Intermediate',('.mkv',),('ffv1',),'flac',1.,'FFV1 and FLAC in an MKV file. Nothing is lost after the picture is made, in 8 bit and 4:2:0. Very large files.'),
    'wav':('WAV — Uncompressed Audio',('.wav',),(),'pcm_s24le',1.,'Only the sound, 48 kHz, 24 bit, stereo.'),
    'flac':('FLAC — Lossless Audio',('.flac',),(),'flac',1.,'Only the sound, 48 kHz, 24 bit, stereo. Smaller than WAV and without loss.'),
    'copy':('Keep the original video',('.mp4',),(),'aac_mf',1.,'Copies one untouched H.264 clip without encoding it again. Only the sound is encoded.')}
SOUND_ONLY=('wav','flac')
RATES={'aac_mf':(128,160,192),'libopus':(128,192,256,320)} # kbit/s. The AAC encoder of Windows ends at 192.
# Names from versions before 0.2.0, in settings and in the calls of agents.
OLD={'libx264':'h264_mf','mpeg4':'h264_mf','h264_nvenc':'h264_mf_gpu','h264_qsv':'h264_mf_gpu','h264_amf':'h264_mf_gpu','auto':'mp4'}
LABELS={'auto':'MP4 • automatic'}|{k:v[0] for k,v in FORMATS.items()}|{k:v[3] for k,v in ENCODERS.items()}
AUDIO_LABELS={'aac_mf':'AAC','libopus':'Opus','flac':'FLAC','pcm_s24le':'PCM 24 bit'}
ENDINGS=sorted({e for f in FORMATS.values() for e in f[1]})

def split(codec):
    """(format, encoder or None) for a format, an encoder or an old name."""
    codec=OLD.get(codec,codec)
    if codec in FORMATS:return codec,None
    for k,f in FORMATS.items():
        if codec in f[2]:return k,codec
    raise ValueError('Codec is '+', '.join(['auto',*FORMATS,*ENCODERS])+'.')
@lru_cache(1)
def built():
    import av
    return frozenset(k for k,v in ENCODERS.items() if v[0] in av.codecs_available)|frozenset(a for a in ('aac_mf','libopus','flac','pcm_s24le') if a in av.codecs_available)
@lru_cache(1)
def windows_sound():
    """Whether this Windows can encode AAC. Editions without media features cannot."""
    return starts('aac_mf')
def starts(name):
    import av
    try:
        c=av.CodecContext.create(name,'w')
        if c.type=='audio':c.format='s16';c.sample_rate=48000;c.layout='stereo';c.bit_rate=192000
        else:
            from fractions import Fraction
            c.width,c.height,c.pix_fmt,c.time_base,c.framerate,c.bit_rate=640,360,'nv12',Fraction(1,30),Fraction(30),2000000
        c.open();return True
    except Exception:return False
@lru_cache(1)
def windows_video():return starts('h264_mf')
def missing(kind):
    """Why a format cannot be made here, or an empty text."""
    f=FORMATS[kind];have=built()
    if kind in ('mp4','copy') and (kind=='mp4' and not windows_video() or not windows_sound()):
        return 'This Windows has no H.264 and AAC encoder. Windows N needs the free Media Feature Pack: Settings → System → Optional features. AV1 and WebM work without it.'
    if f[2] and not have&set(f[2]) or f[3] not in have:return 'This build has no encoder for it.'
    return ''
def available():return [k for k in FORMATS if not missing(k)]
def describe():
    """For agents and the self-check."""
    return {k:dict(title=f[0],files=list(f[1]),encoders=[e for e in f[2] if e in built()],sound=AUDIO_LABELS[f[3]],about=f[5],**({'unavailable':m} if (m:=missing(k)) else {})) for k,f in FORMATS.items()}
def container(path):return {'.mkv':'matroska','.webm':'webm','.mp4':'mp4','.wav':'wav','.flac':'flac'}[path.suffix.lower()]

# Reading ----------------------------------------------------------------------
NAMES={'hevc':'HEVC (H.265)','prores':'Apple ProRes','dnxhd':'DNxHD or DNxHR','eac3':'Dolby Digital Plus','dts':'DTS','vc1':'VC-1','wmv3':'Windows Media Video','h264':'H.264','aac':'AAC','truehd':'Dolby TrueHD','cfhd':'CineForm','vvc':'H.266','ac4':'Dolby AC-4'}
def codec_of(stream):
    """The plain name of a stream's codec, whichever decoder reads it."""
    c=stream.codec_context
    if c is None:return None
    return getattr(c.codec,'canonical_name',None) or c.name
def unreadable(stream,path):
    """A text for a person when a stream has no decoder here."""
    name=codec_of(stream) or tag_of(path,stream.index) or 'unknown';nice=NAMES.get(name,name)
    if name=='hevc':return 'This video is HEVC (H.265). HoshiFrame Studio reads it with the decoder of Windows, which is missing on this computer. Install “HEVC Video Extensions” from the Microsoft Store, or convert a copy to H.264 or AV1. Recorders such as OBS and the NVIDIA app can also record H.264 or AV1 directly.'
    if name in ('h264','aac'):return f'This file is {nice}. HoshiFrame Studio reads it with the decoder of Windows, which is missing on this computer. Windows N needs the free Media Feature Pack: Settings → System → Optional features.'
    return f'This file is {nice}, which HoshiFrame Studio does not include. Convert it to H.264, AV1, VP9 or FFV1 first.' if stream.type=='video' else f'The sound is {nice}, which HoshiFrame Studio does not include. Convert it to AAC, FLAC, Opus or WAV first.'
def tag_of(path,index):
    """The codec name of a stream without decoder, from the identifier in the file."""
    from pathlib import Path
    with Path(path).open('rb') as f:head=f.read(1<<20);f.seek(max(0,Path(path).stat().st_size-(1<<20)));head+=f.read()
    for name,marks in dict(prores=(b'apch',b'apcn',b'apcs',b'apco',b'ap4h',b'ap4x',b'V_PRORES'),dnxhd=(b'AVdn',b'AVdh'),eac3=(b'ec-3',b'A_EAC3'),dts=(b'dtsc',b'dtsh',b'A_DTS'),truehd=(b'A_TRUEHD',b'mlpa'),cfhd=(b'CFHD',),vc1=(b'WVC1',b'vc-1'),wmv3=(b'WMV3',)).items():
        if any(m in head for m in marks):return name
    return None
def sampling(stream):
    """What a video stream asks of its decoder, for a person: 'H.264, High 10'."""
    c=stream.codec_context;name=codec_of(stream);nice=NAMES.get(name,(name or 'unknown').upper());profile=str(getattr(c,'profile',None) or '') if c else ''
    return nice+(', '+profile if profile else '')
REASONS={'10':'It stores 10 bit per color.','4:2:2':'It stores colors in 4:2:2.','4:4:4':'It stores colors in 4:4:4 (in OBS: color format I444 or RGB).'}
def undecodable(stream,path,exc=None):
    """A text for a person when a decoder exists but cannot read this stream."""
    name=codec_of(stream);what=sampling(stream)
    if stream.type!='video':return f'The sound is {what}, and its data cannot be read. The file may be damaged.'
    why=next((text for mark,text in REASONS.items() if mark in str(getattr(stream.codec_context,'profile','') or '')),'') if name=='h264' else ''
    if why:return f'The picture is {what}. {why} The decoder of Windows reads H.264 only in 8 bit and 4:2:0, so the picture is not available although the sound is. The file itself is fine. Convert a copy, or record in H.264 with the color format NV12, or in AV1.'
    return f'The picture is {what}, but it could not be decoded. The file may be damaged or use a rare variant. The sound alone may still be readable with “Import audio only…”.'
def unfinished(path):
    """An MP4 or MOV without its index comes from a recorder that stopped unexpectedly."""
    from pathlib import Path
    path=Path(path)
    if path.suffix.lower() not in ('.mp4','.mov','.m4v','.m4a','.3gp'):return ''
    try:
        size=path.stat().st_size;at=0;seen=[]
        with path.open('rb') as f:
            while at+8<=size and len(seen)<64:
                f.seek(at);h=f.read(16);n=int.from_bytes(h[:4],'big');kind=h[4:8]
                if n==1:n=int.from_bytes(h[8:16],'big')
                seen.append(kind)
                if n==0:break
                if n<8:break
                at+=n
    except OSError:return ''
    return 'This recording was not finished: its index is missing, for example because the recorder or the computer stopped. The data may still be there. Repair a copy with the recorder (OBS: File → Remux Recordings) and import the result. Recording to MKV avoids this.' if b'ftyp' in seen and b'moov' not in seen else ''
