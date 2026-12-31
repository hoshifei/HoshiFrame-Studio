#!/bin/bash
# Build the FFmpeg of HoshiFrame Studio in the UCRT64 shell of MSYS2: build.sh <ffmpeg-9.1.tar.xz> <work folder> <output folder>
#   pacman -S make diffutils patch mingw-w64-ucrt-x86_64-{gcc,nasm,pkgconf,svt-av1,dav1d,libvpx,opus,zlib,ffnvcodec-headers,amf-headers}
# Everything is off first. Only what is named here gets in. H.264, HEVC and AAC have no codec of their own in this build:
# the names with _mf call Windows Media Foundation. The parsers only find the borders of packets and read headers.
set -e; here=$(cd "$(dirname "$0")" && pwd); tarball=$(realpath "$1"); work=$2; out=$3
mkdir -p "$work" "$out"; work=$(realpath "$work"); out=$(realpath "$out"); src=$work/ffmpeg-9.1
[ -d "$src" ] || tar xf "$tarball" -C "$work"; "$here/prepare.sh" "$src"; cd "$src"
VDEC=libdav1d,av1,vp8,vp9,ffv1,huffyuv,ffvhuff,utvideo,mjpeg,png,apng,gif,bmp,webp,tiff,targa,qtrle,rawvideo,v210,theora,mpeg1video,mpeg2video,mpeg4,h263,flv,cinepak,wrapped_avframe
ADEC=opus,vorbis,flac,alac,wavpack,tta,mp1float,mp2float,mp3float,ac3,pcm_*,adpcm_ms,adpcm_ima_wav,adpcm_ima_qt
TEXT=ass,ssa,srt,subrip,mov_text,webvtt,text
VENC=libsvtav1,av1_nvenc,av1_amf,libvpx_vp9,ffv1,mjpeg,png,rawvideo,wrapped_avframe
AENC=libopus,flac,alac,pcm_s16le,pcm_s24le,pcm_s32le,pcm_f32le
WINDOWS_DEC=h264_mf,hevc_mf,aac_mf; WINDOWS_ENC=h264_mf,aac_mf
DEMUX=mov,matroska,avi,mpegts,mpegps,mpegvideo,flv,ogg,wav,w64,aiff,au,caf,flac,mp3,aac,ac3,h264,hevc,m4v,ivf,obu,image2,gif,apng,wv,tta,mxf,yuv4mpegpipe,rawvideo,pcm_s16le,ass,srt,webvtt
MUX=mp4,mov,ipod,matroska,webm,wav,w64,flac,ogg,opus,mp3,avi,mpegts,ivf,image2,gif,null,rawvideo
PARSE=av1,vp8,vp9,opus,vorbis,flac,mpegaudio,mpegvideo,mpeg4video,h263,ac3,mjpeg,png,gif,bmp,webp,h264,hevc,aac,aac_latm
BSF=h264_mp4toannexb,hevc_mp4toannexb,aac_adtstoasc,extract_extradata,av1_frame_merge,av1_frame_split,vp9_superframe,vp9_superframe_split,null,setts
./configure --prefix="$out" --arch=x86_64 --target-os=mingw32 --enable-shared --disable-static --disable-doc --disable-programs --disable-debug --disable-autodetect --disable-network \
  --pkg-config-flags=--static --extra-ldflags="-static -static-libgcc" --extra-version=hoshiframe \
  --disable-everything --enable-avdevice --enable-filters --enable-protocol=file,pipe,fd \
  --enable-mediafoundation --enable-d3d11va --enable-dxva2 --enable-ffnvcodec --enable-nvenc --enable-nvdec --enable-amf \
  --enable-libsvtav1 --enable-libdav1d --enable-libvpx --enable-libopus --enable-zlib \
  --enable-decoder="$VDEC,$ADEC,$TEXT,$WINDOWS_DEC" --enable-encoder="$VENC,$AENC,$WINDOWS_ENC" --enable-demuxer="$DEMUX" --enable-muxer="$MUX" --enable-parser="$PARSE" --enable-bsf="$BSF" \
  --enable-hwaccel=av1_d3d11va,av1_d3d11va2,av1_nvdec,vp9_d3d11va,vp9_d3d11va2,vp9_nvdec > "$work/configure.txt" || { tail -20 ffbuild/config.log; exit 1; }
make -j"${JOBS:-6}" > "$work/make.txt" 2>&1 || { grep -nE "error|undefined" "$work/make.txt" | head -30; exit 1; }
make install > /dev/null; strip "$out"/bin/*.dll; grep FFMPEG_CONFIGURATION config.h > "$out/configuration.txt"
pacman -Q | grep -E 'ucrt-x86_64-(gcc|svt-av1|dav1d|libvpx|opus|zlib|winpthreads|crt|ffnvcodec-headers|amf-headers|nasm) ' > "$out/toolchain.txt"; ls -la "$out/bin"
