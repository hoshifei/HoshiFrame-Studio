"""Streams of test files. H.264 and AAC come from Windows, like in the program."""
import av
def h264(out,rate=30,bits=12_000_000):
    """A video stream in good quality. The caller sets the size."""
    v=out.add_stream('h264_mf',rate=rate);v.codec_context.pix_fmt='yuv420p';v.codec_context.bit_rate=bits;v.codec_context.options={'profile':'100','rate_control':'u_vbr'};return v
def aac(out,rate=48000,layout='stereo'):
    a=out.add_stream('aac_mf',rate=rate);a.codec_context.format='s16';a.codec_context.layout=layout;a.codec_context.bit_rate=192000;return a
def missing(name):
    """Register an encoder that cannot start, to test what happens then."""
    from engine import formats as F
    F.ENCODERS[name]=(name,'yuv420p',{},'Missing',None);f=list(F.FORMATS['mp4']);f[2]=(name,)+tuple(f[2]);F.FORMATS['mp4']=tuple(f);return name
