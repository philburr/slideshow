#!/bin/bash
cd /home/pi/slideshow
# git clean -fd
# git pull
python3 google_drive_sync.py

pgrep -f "python3 slideshow.py" | xargs kill
DISPLAY=:0.0 python3 slideshow.py /home/pi/slideshow/photos 12 &

