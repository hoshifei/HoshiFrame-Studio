/*
 * Decoders of Windows Media Foundation (H.264, HEVC, AAC)
 * Copyright (c) 2027 Hoshifei (Roberrydev) and contributors of HoshiFrame Studio
 *
 * This file is made for FFmpeg and has the same license.
 *
 * FFmpeg is free software; you can redistribute it and/or
 * modify it under the terms of the GNU Lesser General Public
 * License as published by the Free Software Foundation; either
 * version 2.1 of the License, or (at your option) any later version.
 *
 * FFmpeg is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
 * Lesser General Public License for more details.
 */

/* This file holds no codec. It hands packets to the decoder that Windows
 * provides and copies the finished pictures and samples. */

#define COBJMACROS
#if !defined(_WIN32_WINNT) || _WIN32_WINNT < 0x0602
#undef _WIN32_WINNT
#define _WIN32_WINNT 0x0602
#endif

#include "config_components.h"
#include "mf_utils.h"
#include <d3d11.h>
#include <d3d10.h>
#include "libavutil/imgutils.h"
#include "libavutil/mem.h"
#include "libavutil/opt.h"
#include "codec_internal.h"
#include "decode.h"
#include "internal.h"
#include "compat/w32dlfcn.h"

typedef struct MFDecContext {
    AVClass *av_class;
    HMODULE library, d3d_dll;
    MFFunctions functions;
    int started;
    IMFTransform *mft;
    DWORD in_id, out_id;
    MFT_OUTPUT_STREAM_INFO out_info;
    AVPacket *pkt;
    int pending, draining, fresh;
    ID3D11Device *device;
    IMFDXGIDeviceManager *manager;
    /* picture */
    int coded_w, coded_h, x, y, stride;
    enum AVPixelFormat format;
    /* sound */
    int rate, channels;
    struct { int64_t pts; int used; uint8_t data[10]; } skips[8];
    int next_skip;
    int64_t keys[64]; /* times of key frames that are inside the decoder */
    int next_key;
    /* option */
    int hw;
} MFDecContext;

#define MF_TB (AVRational){ 1, 10000000 }

static AVRational tb(AVCodecContext *avctx)
{
    return avctx->pkt_timebase.num > 0 && avctx->pkt_timebase.den > 0 ? avctx->pkt_timebase : MF_TB;
}

static int load(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    c->library = dlopen("mfplat.dll", 0);
    if (!c->library) {
        av_log(avctx, AV_LOG_ERROR, "This Windows has no Media Foundation. Install the Media Feature Pack.\n");
        return AVERROR(ENOSYS);
    }
#define GET(n) if (!(c->functions.n = (void *)dlsym(c->library, #n))) return AVERROR(ENOSYS)
    GET(MFStartup);
    GET(MFShutdown);
    GET(MFCreateAlignedMemoryBuffer);
    GET(MFCreateSample);
    GET(MFCreateMediaType);
    GET(MFCreateDXGIDeviceManager);
    GET(MFTEnumEx);
#undef GET
    return 0;
}

/* The decoder works on the graphics card. Its pictures are copied back by Lock2D. */
static int graphics_card(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    IMFAttributes *attrs = NULL;
    ID3D10Multithread *mt = NULL;
    PFN_D3D11_CREATE_DEVICE create;
    UINT32 aware = 0;
    UINT token;
    HRESULT hr;

    if (FAILED(IMFTransform_GetAttributes(c->mft, &attrs)) || !attrs)
        return AVERROR(ENOSYS);
    IMFAttributes_GetUINT32(attrs, &ff_MF_SA_D3D11_AWARE, &aware);
    IMFAttributes_Release(attrs);
    if (!aware || !(c->d3d_dll = dlopen("d3d11.dll", 0)))
        return AVERROR(ENOSYS);
    create = (void *)dlsym(c->d3d_dll, "D3D11CreateDevice");
    if (!create)
        return AVERROR(ENOSYS);
    hr = create(NULL, D3D_DRIVER_TYPE_HARDWARE, NULL, D3D11_CREATE_DEVICE_VIDEO_SUPPORT,
                NULL, 0, D3D11_SDK_VERSION, &c->device, NULL, NULL);
    if (FAILED(hr))
        return AVERROR(ENOSYS);
    if (SUCCEEDED(ID3D11Device_QueryInterface(c->device, &IID_ID3D10Multithread, (void **)&mt))) {
        ID3D10Multithread_SetMultithreadProtected(mt, TRUE);
        ID3D10Multithread_Release(mt);
    }
    if (FAILED(c->functions.MFCreateDXGIDeviceManager(&token, &c->manager)) ||
        FAILED(IMFDXGIDeviceManager_ResetDevice(c->manager, (IUnknown *)c->device, token)) ||
        FAILED(IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_SET_D3D_MANAGER, (ULONG_PTR)c->manager)))
        return AVERROR(ENOSYS);
    return 0;
}

static int set_input(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    IMFMediaType *t = NULL;
    HRESULT hr;

    if (FAILED(c->functions.MFCreateMediaType(&t)))
        return AVERROR(ENOMEM);
    if (avctx->codec_type == AVMEDIA_TYPE_VIDEO) {
        IMFAttributes_SetGUID(t, &MF_MT_MAJOR_TYPE, &MFMediaType_Video);
        IMFAttributes_SetGUID(t, &MF_MT_SUBTYPE, ff_codec_to_mf_subtype(avctx->codec_id));
        if (avctx->width > 0 && avctx->height > 0)
            ff_MFSetAttributeSize((IMFAttributes *)t, &MF_MT_FRAME_SIZE, avctx->width, avctx->height);
        IMFAttributes_SetUINT32(t, &MF_MT_INTERLACE_MODE, MFVideoInterlace_MixedInterlaceOrProgressive);
    } else {
        /* The part of HEAACWAVEINFO behind the wave header, then the AudioSpecificConfig. */
        int raw = avctx->extradata_size >= 2, size = 12 + (raw ? avctx->extradata_size : 0);
        uint8_t *info = av_mallocz(size);
        if (!info) {
            IMFMediaType_Release(t);
            return AVERROR(ENOMEM);
        }
        info[0] = raw ? 0 : 1; /* raw or ADTS */
        info[2] = 0xfe;        /* profile unknown */
        if (raw)
            memcpy(info + 12, avctx->extradata, avctx->extradata_size);
        IMFAttributes_SetGUID(t, &MF_MT_MAJOR_TYPE, &MFMediaType_Audio);
        IMFAttributes_SetGUID(t, &MF_MT_SUBTYPE, &MFAudioFormat_AAC);
        IMFAttributes_SetUINT32(t, &MF_MT_AAC_PAYLOAD_TYPE, info[0]);
        IMFAttributes_SetUINT32(t, &MF_MT_AUDIO_SAMPLES_PER_SECOND, avctx->sample_rate > 0 ? avctx->sample_rate : 48000);
        IMFAttributes_SetUINT32(t, &MF_MT_AUDIO_NUM_CHANNELS, avctx->ch_layout.nb_channels > 0 ? avctx->ch_layout.nb_channels : 2);
        IMFAttributes_SetBlob(t, &MF_MT_USER_DATA, info, size);
        av_free(info);
    }
    hr = IMFTransform_SetInputType(c->mft, c->in_id, t, 0);
    IMFMediaType_Release(t);
    if (FAILED(hr)) {
        av_log(avctx, AV_LOG_ERROR, "The decoder of Windows does not accept this format: %s\n", ff_hr_str(hr));
        return AVERROR_PATCHWELCOME;
    }
    return 0;
}

static void read_colors(AVCodecContext *avctx, IMFMediaType *t)
{
    UINT32 v;
    if (SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_VIDEO_NOMINAL_RANGE, &v)) && v)
        avctx->color_range = v == MFNominalRange_0_255 ? AVCOL_RANGE_JPEG : AVCOL_RANGE_MPEG;
    if (avctx->colorspace == AVCOL_SPC_UNSPECIFIED && SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_YUV_MATRIX, &v)))
        avctx->colorspace = v == 1 ? AVCOL_SPC_BT709 : v == 2 ? AVCOL_SPC_SMPTE170M : v == 3 ? AVCOL_SPC_SMPTE240M :
                            v == 4 ? AVCOL_SPC_BT2020_NCL : avctx->colorspace;
    if (avctx->color_primaries == AVCOL_PRI_UNSPECIFIED && SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_VIDEO_PRIMARIES, &v)))
        avctx->color_primaries = v == 2 ? AVCOL_PRI_BT709 : v == 3 ? AVCOL_PRI_BT470M : v == 4 ? AVCOL_PRI_BT470BG :
                                 v == 5 ? AVCOL_PRI_SMPTE170M : v == 9 ? AVCOL_PRI_BT2020 : avctx->color_primaries;
    if (avctx->color_trc == AVCOL_TRC_UNSPECIFIED && SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_TRANSFER_FUNCTION, &v)))
        avctx->color_trc = v == 5 ? AVCOL_TRC_BT709 : v == 7 ? AVCOL_TRC_IEC61966_2_1 : v == 15 ? AVCOL_TRC_SMPTE2084 :
                           v == 16 ? AVCOL_TRC_ARIB_STD_B67 : avctx->color_trc;
}

/* Choose what the decoder gives: NV12 or P010 pictures, float or 16 bit sound. */
static int set_output(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    IMFMediaType *best = NULL, *t = NULL;
    int score = 0, video = avctx->codec_type == AVMEDIA_TYPE_VIDEO;
    UINT32 w, h, v;
    HRESULT hr;

    for (int i = 0; SUCCEEDED(IMFTransform_GetOutputAvailableType(c->mft, c->out_id, i, &t)); i++) {
        GUID sub;
        int s = 0;
        if (SUCCEEDED(IMFAttributes_GetGUID(t, &MF_MT_SUBTYPE, &sub))) {
            if (video)
                s = IsEqualGUID(&sub, &MFVideoFormat_P010) ? 3 : IsEqualGUID(&sub, &MFVideoFormat_NV12) ? 2 : 0;
            else {
                s = IsEqualGUID(&sub, &MFAudioFormat_Float) ? 20 : IsEqualGUID(&sub, &MFAudioFormat_PCM) ? 10 : 0;
                /* A decoder may also offer a stereo mix. Keep the channels of the file. */
                if (s && SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_AUDIO_NUM_CHANNELS, &v)) && v == avctx->ch_layout.nb_channels)
                    s += 5;
            }
        }
        if (s > score) {
            if (best)
                IMFMediaType_Release(best);
            best = t;
            score = s;
        } else
            IMFMediaType_Release(t);
        t = NULL;
    }
    if (!best)
        return AVERROR_PATCHWELCOME;
    hr = IMFTransform_SetOutputType(c->mft, c->out_id, best, 0);
    IMFMediaType_Release(best);
    if (FAILED(hr) || FAILED(IMFTransform_GetOutputCurrentType(c->mft, c->out_id, &t)))
        return AVERROR_EXTERNAL;
    ff_media_type_dump(avctx, t);
    if (video) {
        MFVideoArea area;
        int width, height;
        if (FAILED(ff_MFGetAttributeSize((IMFAttributes *)t, &MF_MT_FRAME_SIZE, &w, &h))) {
            IMFMediaType_Release(t);
            return AVERROR_EXTERNAL;
        }
        c->coded_w = width = w;
        c->coded_h = height = h;
        c->x = c->y = 0;
        c->format = avctx->pix_fmt = score == 3 ? AV_PIX_FMT_P010 : AV_PIX_FMT_NV12;
        c->stride = SUCCEEDED(IMFAttributes_GetUINT32(t, &MF_MT_DEFAULT_STRIDE, &v)) && (INT32)v > 0 ? v : w << (score == 3);
        if (SUCCEEDED(IMFAttributes_GetBlob(t, &MF_MT_MINIMUM_DISPLAY_APERTURE, (UINT8 *)&area, sizeof(area), NULL)) &&
            area.Area.cx > 0 && area.Area.cy > 0 && area.OffsetX.value >= 0 && area.OffsetY.value >= 0 &&
            area.OffsetX.value + area.Area.cx <= w && area.OffsetY.value + area.Area.cy <= h) {
            c->x = area.OffsetX.value & ~1;
            c->y = area.OffsetY.value & ~1;
            width = area.Area.cx;
            height = area.Area.cy;
        } else if (avctx->width > 0 && avctx->height > 0 && w - avctx->width < 16U && h - avctx->height < 16U) {
            width = avctx->width;
            height = avctx->height;
        }
        if (ff_set_dimensions(avctx, width, height) < 0) {
            IMFMediaType_Release(t);
            return AVERROR_INVALIDDATA;
        }
        if (SUCCEEDED(ff_MFGetAttributeRatio((IMFAttributes *)t, &MF_MT_PIXEL_ASPECT_RATIO, &w, &h)) && w && h)
            ff_set_sar(avctx, (AVRational){ w, h });
        read_colors(avctx, t);
    } else {
        UINT32 channels = 0, rate = 0, mask = 0;
        IMFAttributes_GetUINT32(t, &MF_MT_AUDIO_NUM_CHANNELS, &channels);
        IMFAttributes_GetUINT32(t, &MF_MT_AUDIO_SAMPLES_PER_SECOND, &rate);
        IMFAttributes_GetUINT32(t, &MF_MT_AUDIO_CHANNEL_MASK, &mask);
        if (!channels || channels > 8 || !rate) {
            IMFMediaType_Release(t);
            return AVERROR_INVALIDDATA;
        }
        c->channels = channels;
        c->rate = avctx->sample_rate = rate;
        avctx->sample_fmt = score >= 20 ? AV_SAMPLE_FMT_FLTP : AV_SAMPLE_FMT_S16P;
        av_channel_layout_uninit(&avctx->ch_layout);
        if (!mask || av_channel_layout_from_mask(&avctx->ch_layout, mask) < 0 || avctx->ch_layout.nb_channels != channels) {
            av_channel_layout_uninit(&avctx->ch_layout);
            av_channel_layout_default(&avctx->ch_layout, channels);
        }
    }
    IMFMediaType_Release(t);
    if (FAILED(IMFTransform_GetOutputStreamInfo(c->mft, c->out_id, &c->out_info)))
        return AVERROR_EXTERNAL;
    return 0;
}

static av_cold int mf_close(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    if (c->mft && c->manager)
        IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_SET_D3D_MANAGER, 0);
    if (c->started)
        ff_free_mf(&c->functions, &c->mft);
    c->started = 0;
    if (c->manager)
        IMFDXGIDeviceManager_Release(c->manager);
    c->manager = NULL;
    if (c->device)
        ID3D11Device_Release(c->device);
    c->device = NULL;
    av_packet_free(&c->pkt);
    if (c->d3d_dll)
        dlclose(c->d3d_dll);
    if (c->library)
        dlclose(c->library);
    c->d3d_dll = c->library = NULL;
    return 0;
}

static int start(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    int video = avctx->codec_type == AVMEDIA_TYPE_VIDEO, ret;
    MFT_REGISTER_TYPE_INFO in = { video ? MFMediaType_Video : MFMediaType_Audio, *ff_codec_to_mf_subtype(avctx->codec_id) };
    HRESULT hr;

    ret = ff_instantiate_mf(avctx, &c->functions, video ? MFT_CATEGORY_VIDEO_DECODER : MFT_CATEGORY_AUDIO_DECODER, &in, NULL, 0, &c->mft);
    if (ret < 0) {
        av_log(avctx, AV_LOG_ERROR, "This Windows has no decoder for %s.\n", avcodec_get_name(avctx->codec_id));
        return AVERROR_DECODER_NOT_FOUND;
    }
    c->started = 1;
    hr = IMFTransform_GetStreamIDs(c->mft, 1, &c->in_id, 1, &c->out_id);
    if (hr == E_NOTIMPL)
        c->in_id = c->out_id = 0;
    else if (FAILED(hr))
        return AVERROR_EXTERNAL;
    if (video && c->hw && (ret = graphics_card(avctx)) < 0) {
        av_log(avctx, AV_LOG_ERROR, "The graphics card cannot be used for this video.\n");
        return ret;
    }
    if ((ret = set_input(avctx)) < 0 || (ret = set_output(avctx)) < 0)
        return ret;
    IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_NOTIFY_BEGIN_STREAMING, 0);
    IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_NOTIFY_START_OF_STREAM, 0);
    c->fresh = 1;
    return 0;
}

static av_cold int mf_init(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    int ret = load(avctx);
    if (ret < 0)
        return ret;
    if (!(c->pkt = av_packet_alloc()))
        return AVERROR(ENOMEM);
    /* A bare AAC stream tells its format only in the first packet. */
    if (avctx->codec_id == AV_CODEC_ID_AAC && avctx->extradata_size < 2 &&
        (avctx->sample_rate <= 0 || avctx->ch_layout.nb_channels <= 0))
        return 0;
    return start(avctx);
}

/* Read rate and channels from an ADTS header. */
static int adts(AVCodecContext *avctx, const AVPacket *pkt)
{
    static const int rates[13] = { 96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350 };
    int rate, channels;
    if (pkt->size < 7 || pkt->data[0] != 0xff || (pkt->data[1] & 0xf6) != 0xf0)
        return AVERROR_INVALIDDATA;
    rate = pkt->data[2] >> 2 & 15;
    channels = (pkt->data[2] & 1) << 2 | pkt->data[3] >> 6;
    if (rate > 12 || !channels)
        return AVERROR_INVALIDDATA;
    avctx->sample_rate = rates[rate];
    av_channel_layout_uninit(&avctx->ch_layout);
    av_channel_layout_default(&avctx->ch_layout, channels == 7 ? 8 : channels);
    return 0;
}

/* Samples that do not belong to the sound are marked on a packet. The decoder answers later, so the mark waits for its time. */
static void keep_skip(MFDecContext *c, const AVPacket *pkt, int64_t time)
{
    size_t size;
    const uint8_t *d = av_packet_get_side_data(pkt, AV_PKT_DATA_SKIP_SAMPLES, &size);
    if (!d || size < 10)
        return;
    c->skips[c->next_skip].pts = time;
    c->skips[c->next_skip].used = 1;
    memcpy(c->skips[c->next_skip].data, d, 10);
    c->next_skip = (c->next_skip + 1) % 8;
}

static void apply_skip(MFDecContext *c, AVFrame *frame, int64_t time)
{
    av_frame_remove_side_data(frame, AV_FRAME_DATA_SKIP_SAMPLES);
    for (int i = 0; i < 8; i++)
        if (c->skips[i].used && FFABS(c->skips[i].pts - time) < 1000) {
            AVFrameSideData *side = av_frame_new_side_data(frame, AV_FRAME_DATA_SKIP_SAMPLES, 10);
            if (side)
                memcpy(side->data, c->skips[i].data, 10);
            c->skips[i].used = 0;
            return;
        }
}

static void mf_flush(AVCodecContext *avctx)
{
    MFDecContext *c = avctx->priv_data;
    av_packet_unref(c->pkt);
    c->pending = 0;
    if (c->mft) {
        IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_COMMAND_FLUSH, 0);
        if (c->draining)
            IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_NOTIFY_START_OF_STREAM, 0);
    }
    c->draining = 0;
    c->fresh = 1;
    memset(c->skips, 0, sizeof(c->skips));
    memset(c->keys, 0, sizeof(c->keys));
}

static int give(AVCodecContext *avctx, AVPacket *pkt)
{
    MFDecContext *c = avctx->priv_data;
    IMFSample *s = ff_create_memory_sample(&c->functions, pkt->data, pkt->size, 1);
    HRESULT hr;
    if (!s)
        return AVERROR(ENOMEM);
    if (pkt->pts != AV_NOPTS_VALUE)
        IMFSample_SetSampleTime(s, av_rescale_q(pkt->pts, tb(avctx), MF_TB));
    if (pkt->duration > 0)
        IMFSample_SetSampleDuration(s, av_rescale_q(pkt->duration, tb(avctx), MF_TB));
    if (pkt->flags & AV_PKT_FLAG_KEY)
        IMFAttributes_SetUINT32(s, &MFSampleExtension_CleanPoint, TRUE);
    if (c->fresh)
        IMFAttributes_SetUINT32(s, &MFSampleExtension_Discontinuity, TRUE);
    hr = IMFTransform_ProcessInput(c->mft, c->in_id, s, 0);
    IMFSample_Release(s);
    if (hr == MF_E_NOTACCEPTING)
        return AVERROR(EAGAIN);
    c->fresh = 0;
    if (avctx->codec_type == AVMEDIA_TYPE_VIDEO && pkt->pts != AV_NOPTS_VALUE && (pkt->flags & AV_PKT_FLAG_KEY)) {
        c->keys[c->next_key] = av_rescale_q(pkt->pts, tb(avctx), MF_TB) + 1;
        c->next_key = (c->next_key + 1) % 64;
    }
    if (avctx->codec_type == AVMEDIA_TYPE_AUDIO && pkt->pts != AV_NOPTS_VALUE)
        keep_skip(c, pkt, av_rescale_q(pkt->pts, tb(avctx), MF_TB));
    if (FAILED(hr)) {
        av_log(avctx, AV_LOG_ERROR, "The decoder of Windows refused data: %s\n", ff_hr_str(hr));
        return AVERROR_INVALIDDATA;
    }
    return 0;
}

static int picture(AVCodecContext *avctx, AVFrame *frame, IMFSample *s)
{
    MFDecContext *c = avctx->priv_data;
    IMFMediaBuffer *b = NULL;
    IMF2DBuffer *d = NULL;
    BYTE *data = NULL;
    LONG pitch = c->stride;
    DWORD count = 0, len = 0;
    int ret, size = c->format == AV_PIX_FMT_P010 ? 2 : 1, flat = 0;
    UINT32 v;
    HRESULT hr;

    if ((ret = ff_get_buffer(avctx, frame, 0)) < 0)
        return ret;
    IMFSample_GetBufferCount(s, &count);
    hr = count == 1 ? IMFSample_GetBufferByIndex(s, 0, &b) : IMFSample_ConvertToContiguousBuffer(s, &b);
    if (FAILED(hr))
        return AVERROR_EXTERNAL;
    if (SUCCEEDED(IMFMediaBuffer_QueryInterface(b, &IID_IMF2DBuffer, (void **)&d)))
        hr = IMF2DBuffer_Lock2D(d, &data, &pitch);
    else {
        flat = 1;
        hr = IMFMediaBuffer_Lock(b, &data, NULL, &len);
    }
    if (SUCCEEDED(hr) && pitch > 0 && (!flat || len >= (DWORD)pitch * c->coded_h * 3 / 2)) {
        const uint8_t *y = data + (ptrdiff_t)c->y * pitch + c->x * size;
        const uint8_t *uv = data + (ptrdiff_t)(c->coded_h + c->y / 2) * pitch + c->x * size;
        av_image_copy_plane(frame->data[0], frame->linesize[0], y, pitch, avctx->width * size, avctx->height);
        av_image_copy_plane(frame->data[1], frame->linesize[1], uv, pitch, ((avctx->width + 1) & ~1) * size, (avctx->height + 1) / 2);
        ret = 0;
    } else
        ret = AVERROR_EXTERNAL;
    if (SUCCEEDED(hr)) {
        if (flat)
            IMFMediaBuffer_Unlock(b);
        else
            IMF2DBuffer_Unlock2D(d);
    }
    if (d)
        IMF2DBuffer_Release(d);
    IMFMediaBuffer_Release(b);
    if (SUCCEEDED(IMFAttributes_GetUINT32(s, &MFSampleExtension_Interlaced, &v)) && v) {
        frame->flags |= AV_FRAME_FLAG_INTERLACED;
        if (SUCCEEDED(IMFAttributes_GetUINT32(s, &MFSampleExtension_BottomFieldFirst, &v)) && !v)
            frame->flags |= AV_FRAME_FLAG_TOP_FIELD_FIRST;
    }
    return ret;
}

static int sound(AVCodecContext *avctx, AVFrame *frame, IMFSample *s)
{
    MFDecContext *c = avctx->priv_data;
    IMFMediaBuffer *b = NULL;
    BYTE *data = NULL;
    DWORD len = 0;
    int ret, wide = avctx->sample_fmt == AV_SAMPLE_FMT_FLTP ? 4 : 2;

    if (FAILED(IMFSample_ConvertToContiguousBuffer(s, &b)))
        return AVERROR_EXTERNAL;
    if (FAILED(IMFMediaBuffer_Lock(b, &data, NULL, &len))) {
        IMFMediaBuffer_Release(b);
        return AVERROR_EXTERNAL;
    }
    frame->nb_samples = len / (wide * c->channels);
    ret = frame->nb_samples ? ff_get_buffer(avctx, frame, 0) : AVERROR(EAGAIN);
    if (ret >= 0)
        for (int ch = 0; ch < c->channels; ch++) {
            if (wide == 4) {
                const float *in = (const float *)data + ch;
                float *out = (float *)frame->extended_data[ch];
                for (int i = 0; i < frame->nb_samples; i++, in += c->channels)
                    out[i] = *in;
            } else {
                const int16_t *in = (const int16_t *)data + ch;
                int16_t *out = (int16_t *)frame->extended_data[ch];
                for (int i = 0; i < frame->nb_samples; i++, in += c->channels)
                    out[i] = *in;
            }
        }
    IMFMediaBuffer_Unlock(b);
    IMFMediaBuffer_Release(b);
    return ret;
}

/* 0: a frame. EAGAIN: the decoder wants more. */
static int take(AVCodecContext *avctx, AVFrame *frame)
{
    MFDecContext *c = avctx->priv_data;
    for (int tries = 0; tries < 16; tries++) {
        MFT_OUTPUT_DATA_BUFFER out = { c->out_id };
        int own = !(c->out_info.dwFlags & (MFT_OUTPUT_STREAM_PROVIDES_SAMPLES | MFT_OUTPUT_STREAM_CAN_PROVIDE_SAMPLES)), ret;
        DWORD status = 0;
        LONGLONG time;
        HRESULT hr;
        if (own && !(out.pSample = ff_create_memory_sample(&c->functions, NULL, FFMAX(c->out_info.cbSize, 65536), FFMAX(c->out_info.cbAlignment, 16))))
            return AVERROR(ENOMEM);
        hr = IMFTransform_ProcessOutput(c->mft, 0, 1, &out, &status);
        if (out.pEvents)
            IMFCollection_Release(out.pEvents);
        if (hr == MF_E_TRANSFORM_STREAM_CHANGE || hr == MF_E_TRANSFORM_TYPE_NOT_SET) {
            if (out.pSample)
                IMFSample_Release(out.pSample);
            if ((ret = set_output(avctx)) < 0)
                return ret;
            continue;
        }
        if (FAILED(hr) || !out.pSample) {
            if (out.pSample)
                IMFSample_Release(out.pSample);
            if (hr == MF_E_TRANSFORM_NEED_MORE_INPUT || SUCCEEDED(hr))
                return AVERROR(EAGAIN);
            av_log(avctx, AV_LOG_ERROR, "The decoder of Windows failed: %s\n", ff_hr_str(hr));
            return AVERROR_EXTERNAL;
        }
        ret = avctx->codec_type == AVMEDIA_TYPE_VIDEO ? picture(avctx, frame, out.pSample) : sound(avctx, frame, out.pSample);
        if (ret >= 0) {
            int known = SUCCEEDED(IMFSample_GetSampleTime(out.pSample, &time));
            frame->pts = known ? av_rescale_q(time, MF_TB, tb(avctx)) : AV_NOPTS_VALUE;
            if (avctx->codec_type == AVMEDIA_TYPE_AUDIO)
                apply_skip(c, frame, known ? time : INT64_MIN / 2);
            else if (known)
                for (int i = 0; i < 64; i++)
                    if (c->keys[i] == time + 1) {
                        frame->flags |= AV_FRAME_FLAG_KEY;
                        c->keys[i] = 0;
                    }
            frame->pkt_dts = AV_NOPTS_VALUE;
            if (avctx->codec_type == AVMEDIA_TYPE_VIDEO && SUCCEEDED(IMFSample_GetSampleDuration(out.pSample, &time)) && time > 0)
                frame->duration = av_rescale_q(time, MF_TB, tb(avctx));
        } else
            av_frame_unref(frame);
        IMFSample_Release(out.pSample);
        if (ret == AVERROR(EAGAIN)) /* an empty piece of sound */
            continue;
        return ret;
    }
    return AVERROR(EAGAIN);
}

static int mf_receive_frame(AVCodecContext *avctx, AVFrame *frame)
{
    MFDecContext *c = avctx->priv_data;
    for (;;) {
        int ret = c->mft ? take(avctx, frame) : AVERROR(EAGAIN);
        if (ret != AVERROR(EAGAIN))
            return ret;
        if (c->draining)
            return AVERROR_EOF;
        if (!c->pending) {
            ret = ff_decode_get_packet(avctx, c->pkt);
            if (ret == AVERROR_EOF && !c->mft)
                return ret;
            if (ret == AVERROR_EOF) {
                IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_NOTIFY_END_OF_STREAM, 0);
                IMFTransform_ProcessMessage(c->mft, MFT_MESSAGE_COMMAND_DRAIN, 0);
                c->draining = 1;
                continue;
            }
            if (ret < 0)
                return ret;
        }
        if (!c->mft && ((ret = adts(avctx, c->pkt)) < 0 || (ret = start(avctx)) < 0)) {
            av_packet_unref(c->pkt);
            return ret;
        }
        ret = give(avctx, c->pkt);
        c->pending = ret == AVERROR(EAGAIN);
        if (c->pending)
            continue;
        av_packet_unref(c->pkt);
        if (ret < 0)
            return ret;
    }
}

#define OFFSET(x) offsetof(MFDecContext, x)
static const AVOption options[] = {
    { "hw", "Decode on the graphics card", OFFSET(hw), AV_OPT_TYPE_BOOL, { .i64 = 0 }, 0, 1, AV_OPT_FLAG_DECODING_PARAM | AV_OPT_FLAG_VIDEO_PARAM },
    { NULL }
};

static const AVClass mf_decoder_class = {
    .class_name = "mf_decoder",
    .item_name  = av_default_item_name,
    .option     = options,
    .version    = LIBAVUTIL_VERSION_INT,
};

#define DECODER(NAME, TYPE, ID, BSF)                                              \
    const FFCodec ff_ ## NAME ## _mf_decoder = {                                  \
        .p.name         = #NAME "_mf",                                            \
        CODEC_LONG_NAME(#ID " of Windows Media Foundation"),                      \
        .p.type         = TYPE,                                                   \
        .p.id           = AV_CODEC_ID_ ## ID,                                     \
        .p.priv_class   = &mf_decoder_class,                                      \
        .p.capabilities = AV_CODEC_CAP_DELAY | AV_CODEC_CAP_DR1 |                     \
                          (TYPE == AVMEDIA_TYPE_AUDIO ? AV_CODEC_CAP_CHANNEL_CONF : 0),                   \
        .p.wrapper_name = "mf",                                                   \
        .priv_data_size = sizeof(MFDecContext),                                   \
        .init           = mf_init,                                                \
        .close          = mf_close,                                               \
        .flush          = mf_flush,                                               \
        .bsfs           = BSF,                                                    \
        FF_CODEC_RECEIVE_FRAME_CB(mf_receive_frame),                              \
        .caps_internal  = FF_CODEC_CAP_INIT_CLEANUP,                              \
    };

#if CONFIG_H264_MF_DECODER
DECODER(h264, AVMEDIA_TYPE_VIDEO, H264, "h264_mp4toannexb")
#endif
#if CONFIG_HEVC_MF_DECODER
DECODER(hevc, AVMEDIA_TYPE_VIDEO, HEVC, "hevc_mp4toannexb")
#endif
#if CONFIG_AAC_MF_DECODER
DECODER(aac, AVMEDIA_TYPE_AUDIO, AAC, NULL)
#endif
