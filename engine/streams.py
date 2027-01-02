"""Which streams of a file are used, and where its time starts. Every reader asks here, so picture, sound and waveform agree."""
import av

OPTIONS={'protocol_whitelist':'file'}
def opened(path,**more):return av.open(str(path),options=OPTIONS,**more)
def is_cover(s):
    """A picture on the front of a sound file is not a video."""
    return bool(int(s.disposition or 0)&int(av.stream.Disposition.attached_pic))
def videos(src):return [s for s in src.streams.video if not is_cover(s)]
def video(src):return next(iter(videos(src)),None)
def sounds(src):return list(src.streams.audio)
def sound(src,index=0):
    found=sounds(src)
    if not found:raise ValueError('This file has no sound.')
    return found[min(index,len(found)-1)]
def zero(src,stream=None):
    """The second of the file that is time 0 in HoshiFrame: its first picture, or its first sample when it has no video.
    Recorders often start the sound a little before or after the picture. Both must count from the same moment."""
    s=video(src) or stream
    return float((s.start_time or 0)*s.time_base) if s is not None and s.time_base else 0.
def variable(v):
    """Recorders such as ShadowPlay write a picture only when something changed."""
    a,b=v.average_rate,v.guessed_rate
    return bool(a and b and b<=240 and a<b*.985)
def pace(v):
    """Pictures per second for a project. The average of a varying rate is an odd number, so its nominal rate is used."""
    a=v.average_rate or v.guessed_rate
    if variable(v):a=v.guessed_rate
    return float(a) if a and 0<a<=1000 else None
def noted(stream):
    """Matroska writes the length of each stream as text: 00:14:02.123000000"""
    try:h,m,s=stream.metadata.get('DURATION','').split(':');return int(h)*3600+int(m)*60+float(s)
    except ValueError:return 0.
def length(src,stream):
    """Seconds of a stream. A recording that was never finished has no length written down, so its packets are counted."""
    if stream.duration:return float(stream.duration*stream.time_base)
    if noted(stream):return max(0.,noted(stream)-max(0.,float((stream.start_time or 0)*stream.time_base)))
    if src.duration:return max(0.,src.duration/av.time_base-(max(0.,zero(src,stream)-(src.start_time or 0)/av.time_base)))
    last=0.;a=(stream.start_time or 0)*stream.time_base
    for p in src.demux(stream):
        if p.pts is not None:last=max(last,float((p.pts+(p.duration or 0))*p.time_base-a))
    return last
