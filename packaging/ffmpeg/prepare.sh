#!/bin/bash
# Add the Media Foundation decoders and the choice of a graphics card to an unpacked FFmpeg 9.1: prepare.sh <source folder>
# The H.264 parser, which only reads headers, no longer brings parts of a decoder with it.
# COM is started once for the process, because a program with a window has its own rules for its first thread.
set -e; here=$(cd "$(dirname "$0")" && pwd); cd "$1"
cp "$here/mfdec.c" libavcodec/mfdec.c
[ -e .windows-codecs ] || { patch -p1 --no-backup-if-mismatch < "$here/windows-codecs.patch"; touch .windows-codecs; }
