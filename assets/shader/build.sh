#!/bin/bash
# Rebuilds the compiled shader and the still pictures after editing scene.glsl or glass.glsl.
set -euo pipefail; cd "$(dirname "$0")"
T=$(mktemp -d); W=../../overlay/usr/share/plasma/wallpapers/org.tessera.flow/contents/ui; G=../../overlay/usr/share/wallpapers/Tessera/contents/glow; mkdir -p "$G"
X=../../overlay/usr/share/wallpapers/Tessera/contents/glass; mkdir -p "$X"
QSB=$(command -v qsb || echo /usr/lib/qt6/bin/qsb)
for n in scene glass; do
{ cat scene.frag.head $n.glsl; echo 'void main(){ vec2 q=vec2(qt_TexCoord0.x,1.-qt_TexCoord0.y); fragColor=vec4(scene(vec2((q.x-.5)*iRes.x/iRes.y,q.y)),1.)*qt_Opacity; }'; } > "$T/$n.frag"
"$QSB" --glsl "100es,120,150" --hlsl 50 --msl 12 -o "$W/$n.frag.qsb" "$T/$n.frag"; done
one() { node render.js "$T/$1.png" "$2" "$3" "$4" 40; convert "$T/$1.png" -quality 93 "$G/$1.jpg"
        node render.js "$T/$1.png" "$2" "$3" "$4" 40 3840 2160 glass.glsl; convert "$T/$1.png" -quality 95 "$X/$1.jpg"; }
one cyan 40,225,255 140,84,255 255,170,80; one violet 170,100,255 255,70,190 80,230,255; one ember 255,140,60 235,50,90 80,220,255
rm -r "$T"
