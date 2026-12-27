#!/bin/bash
# Draws the artwork and puts it into a tree. usage: install.sh ART_DIR ROOT
set -euo pipefail
cd "$(dirname "$0")/.."; ART=$1 R=$2
python3 assets/make.py "$ART" "$R"
W="$R/usr/share/wallpapers/Tessera/contents"; mkdir -p "$W/images"; ln -sfn ../glass/cyan.jpg "$W/images/3840x2160.jpg"
convert "$W/glass/cyan.jpg" -resize 500x "$W/screenshot.jpg"
mkdir -p "$R/usr/share/icons/hicolor/scalable/apps"; cp "$ART"/tessera*.svg "$R/usr/share/icons/hicolor/scalable/apps/"
V="$R/usr/share/plasma/look-and-feel/org.tessera/contents/previews"; mkdir -p "$V"; convert "$W/glass/cyan.jpg" -resize 600x "$V/preview.png"
mkdir -p "$R/usr/share/kglobalaccel"; cp overlay/usr/share/applications/tessera-ai.desktop "$R/usr/share/kglobalaccel/"
