#!/bin/sh
# Finishes an install whose last step, the boot loader, failed. Run it from the USB session with sudo.
# It never formats or deletes anything of yours: it only looks for an installed Tessera OS and makes it startable.
set -u
[ "$(id -u)" = 0 ] || { echo "Run this with sudo."; exit 1; }
[ -d /sys/firmware/efi ] || [ -n "${TESSERA_TEST:-}" ] || { echo "The USB stick was started in old BIOS mode. Start it again and pick the UEFI entry."; exit 1; }
M=$(mktemp -d); log=$M.log; : > "$log"
done_() { for p in sys/firmware/efi/efivars sys proc dev run boot/efi boot ""; do mountpoint -q "$M/$p" && umount -l "$M/$p"; done; rmdir "$M" 2>/dev/null; }
trap done_ EXIT
found=
for d in ${TESSERA_TEST:-$(lsblk -rpno NAME,FSTYPE | awk '$2=="ext4"{print $1}')}; do
  mount "$d" "$M" 2>/dev/null || continue
  if grep -qs '^ID=tessera$' "$M/usr/lib/os-release" && [ -s "$M/etc/fstab" ]; then found=$d; break; fi
  umount "$M"
done
[ -n "$found" ] || { echo "I couldn't find Tessera OS on this PC's drives. Nothing was changed."; exit 1; }
echo "Found Tessera OS on $found"
part() { awk -v m="$1" '$1 !~ /^#/ && $2==m {print $1; exit}' "$M/etc/fstab"; }
b=$(part /boot); [ -z "$b" ] || mount "$b" "$M/boot" || exit 1
e=$(part /boot/efi); [ -n "$e" ] || { echo "The start-up partition isn't set up. Nothing was changed."; exit 1; }
mkdir -p "$M/boot/efi"; mount "$e" "$M/boot/efi" || { echo "Couldn't open the start-up partition ($e)."; exit 1; }
for p in dev proc sys run; do mount --rbind "/$p" "$M/$p" && mount --make-rslave "$M/$p"; done
in_() { chroot "$M" env PATH=/usr/sbin:/usr/bin:/sbin:/bin LANG=C.UTF-8 "$@"; }
[ -n "$(ls "$M"/boot/vmlinuz-* 2>/dev/null)" ] || { echo "The kernel is missing, so this needs a fresh install."; exit 1; }
[ -n "$(ls "$M"/boot/initrd.img-* 2>/dev/null | grep -v '\.new$')" ] || { echo "Building the start-up image..."; in_ update-initramfs -c -k all >> "$log" 2>&1; }

echo "Installing the boot loader..."
G="grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu --uefi-secure-boot"
entry=yes
if ! in_ $G >> "$log" 2>&1; then
  echo "The PC refused to save a start-up entry. This is what it said:"; grep -iE 'error|efi|space|fail|invalid' "$log" | tail -4 | sed 's/^/    /'
  entry=no
  in_ $G --no-nvram >> "$log" 2>&1 || { echo "The boot loader didn't install. Send a photo of this:"; tail -8 "$log"; exit 1; }
fi
# Also put it where every UEFI PC looks when it has no saved entry. The files are the signed ones, so Secure Boot can stay on.
B="$M/boot/efi/EFI/BOOT"; U="$M/boot/efi/EFI/ubuntu"; mkdir -p "$B"
[ -s "$U/shimx64.efi" ] && [ -s "$U/grubx64.efi" ] && [ -s "$U/grub.cfg" ] || { echo "Some boot files are missing. Send a photo of this:"; ls -l "$U"; exit 1; }
cp "$U/shimx64.efi" "$B/BOOTX64.EFI"; cp "$U/grubx64.efi" "$B/grubx64.efi"; [ -f "$U/mmx64.efi" ] && cp "$U/mmx64.efi" "$B/mmx64.efi"; rm -f "$B/fbx64.efi"
in_ grub-mkconfig -o /boot/grub/grub.cfg >> "$log" 2>&1 && grep -q '^menuentry' "$M/boot/grub/grub.cfg" || { echo "The start menu couldn't be made. Send a photo of this:"; tail -8 "$log"; exit 1; }
if [ $entry = no ] && command -v efibootmgr >/dev/null; then     # one more try, now that the files are in place
  disk=/dev/$(lsblk -no PKNAME "$(readlink -f "$(findmnt -no SOURCE "$M/boot/efi")")" 2>/dev/null); n=$(cat "/sys/class/block/$(basename "$(findmnt -no SOURCE "$M/boot/efi")")/partition" 2>/dev/null)
  [ -b "$disk" ] && [ -n "$n" ] && efibootmgr -q -c -d "$disk" -p "$n" -L "Tessera OS" -l '\EFI\ubuntu\shimx64.efi' >> "$log" 2>&1 && entry=yes
fi
sync
echo; echo "BOOT REPAIRED. Restart and take out the USB stick."
[ $entry = yes ] || echo "If the PC doesn't start by itself, press F12 as it turns on and pick the Samsung drive."
