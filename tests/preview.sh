#!/bin/bash
# Shows one piece of the built system on a throwaway X display and saves a picture.
# usage: preview.sh OUT.png SECONDS command...      (needs Xvfb and imagemagick)
set -uo pipefail; cd "$(dirname "$0")/.."; . ./config.sh; R="$WORK/root"; out=$1 t=$2; shift 2
M=$(mktemp -d); mount --bind "$R" "$M"; mount -t proc proc "$M/proc"; mount --bind /dev "$M/dev"; mount -t tmpfs tmp "$M/tmp"; mount -t tmpfs run "$M/run"
N=$((40 + RANDOM % 900)); mkdir -p "$M/tmp/.X11-unix" "$M/tmp/h/.config/kdedefaults" /tmp/.X11-unix; mount --bind /tmp/.X11-unix "$M/tmp/.X11-unix"
cp "$R/usr/share/color-schemes/TesseraCyan.colors" "$M/tmp/h/.config/kdeglobals"; cat "$R/etc/xdg/kdeglobals" >> "$M/tmp/h/.config/kdeglobals"; printf '[Icons]\nTheme=breeze-dark\n' >> "$M/tmp/h/.config/kdeglobals"; printf '[Theme]\nname=tessera\n' > "$M/tmp/h/.config/plasmarc"
[ -n "${SEED:-}" ] && cp -r "$SEED"/. "$M/tmp/h/"
Xvfb ":$N" -screen 0 "${SIZE:-1440x900}x24" >/dev/null 2>&1 & X=$!; sleep 1
timeout $((t + 6)) chroot "$M" env -i HOME=/tmp/h PATH=/usr/bin:/usr/sbin LANG=en_US.UTF-8 DISPLAY=":$N" XDG_RUNTIME_DIR=/run XDG_CURRENT_DESKTOP=KDE QT_QPA_PLATFORM=xcb QT_QPA_PLATFORMTHEME=kde QT_FORCE_STDERR_LOGGING=1 dbus-run-session "$@" > "$out.log" 2>&1 & P=$!
sleep "$t"; import -display ":$N" -window root "$out"; wait $P; kill $X
for m in tmp/.X11-unix tmp run dev proc ""; do umount -l "$M/$m"; done; rmdir "$M"
