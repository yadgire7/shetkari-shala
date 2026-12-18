#!/usr/bin/env bash
# Turns the masters in media-src/ (not in git) into the small files the page
# serves from public/media/. Needs ffmpeg with x264 and SVT-AV1.
#
#   scrub  desktop, a key frame every 4 frames so scrolling can seek quickly
#   m      phones, cropped to portrait around the subject, AV1 with MP4 fallback
set -euo pipefail
cd "$(dirname "$0")/.."
S=media-src
O=public/media
mkdir -p "$O"
ff() { ffmpeg -v error -y "$@"; }

scrub() { # name crf [seconds to skip] [filter]
  ff -ss "${3:-0}" -i "$S/$1.mp4" -an -vf "${4:-null}" -c:v libx264 -preset slow -crf "$2" -g 4 -bf 0 \
    -pix_fmt yuv420p -movflags +faststart "$O/$(echo "$1" | tr A-Z a-z)-scrub.mp4"
}

phone() { # master output filter
  ff -i "$S/$1.mp4" -an -filter_complex "$3" -c:v libx264 -preset slow -crf 28 \
    -pix_fmt yuv420p -movflags +faststart "$O/$2-m.mp4"
  ff -i "$S/$1.mp4" -an -filter_complex "$3" -c:v libsvtav1 -crf 40 -preset 5 \
    -pix_fmt yuv420p "$O/$2-m.webm" 2>/dev/null
}

# Act 0, hero. On phones it plays forwards then backwards, so the loop has no jump.
scrub A1 28 0 scale=1600:-2
phone A1m a1 "[0:v]scale=540:-2,split[f][b];[b]reverse[r];[f][r]concat=n=2:v=1"

# Act 1, seed. Cropped around the seed on phones.
scrub A2 25
phone A2 a2 "[0:v]crop=440:720:590:0"

# Act 2, sprout. Nothing grows in the first second, so it is skipped.
# A wider crop: the seedling fills the top of a phone screen.
scrub A3 25 1
phone A3 a3 "[0:v]trim=start=1,setpts=PTS-STARTPTS,crop=560:720:520:0"

# Act 3, field school. The busiest clip, so it is squeezed harder.
scrub A4 29
phone A4 a4 "[0:v]crop=640:720:350:0"

# Act 4, the pest. Leaf and face fill a phone screen.
scrub A5 26
phone A5 a5 "[0:v]crop=700:720:430:0,scale=630:-2"

# Act 5, the phone in his hand. Played backwards, so it ends on the smile.
scrub A6 27 0 reverse
phone A6 a6 "[0:v]reverse,crop=620:720:530:0"

# Act 6, harvest. Phones get the farmer from turban to full hands.
scrub A7 28 0 scale=1600:-2
phone A7 a7 "[0:v]crop=1000:1080:757:0,scale=720:-2"
