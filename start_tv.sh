#!/usr/bin/env bash
export DISPLAY=:0
setxkbmap -layout us 2>/dev/null || true
pkill -f cast_server.py 2>/dev/null || true
pkill -f native_tv.py 2>/dev/null || true
pkill -x unclutter 2>/dev/null || true
pkill -9 -x mpv 2>/dev/null || true
nohup python3 "$HOME/tv-dashboard/cast_server.py" </dev/null > /tmp/cast_server.log 2>&1 &
unclutter -idle 3 -root </dev/null >/dev/null 2>&1 &
exec python3 "$HOME/tv-dashboard/native_tv.py" </dev/null
