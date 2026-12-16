#!/bin/sh
DIR="$(cd "$(dirname "$0")" && pwd)"
cd "/run/media/justin/73296a0c-de83-4ea3-8fa3-e7387b2bb03d/demul07_280418"
python3 "$DIR/podracer-lever.py" &
LEVER=$!
sleep 1
gamescope -f -W 2560 -H 1440 -w 1280 -h 960 -S fit -- wine demul.exe -run=hikaru -rom=swracer
kill $LEVER
