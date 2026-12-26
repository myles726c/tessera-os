#!/bin/bash
# Stage 3: pack the system into an ISO that boots on UEFI (Secure Boot too) and BIOS.
set -euo pipefail
cd "$(dirname "$0")"; . ./config.sh
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
R="$WORK/root"; I="$WORK/iso"; COMP="${COMP:-xz -Xbcj x86}"
mountpoint -q "$R" || { echo "Run stage-system.sh first"; exit 1; }
rm -rf "$I"; mkdir -p "$I"/{casper,boot/grub/{fonts,x86_64-efi,i386-pc},EFI/BOOT,.disk} "$OUT"
cp "$(ls "$R"/boot/vmlinuz-* | sort -V | tail -1)" "$I/casper/vmlinuz"
cp "$(ls "$R"/boot/initrd.img-* | sort -V | tail -1)" "$I/casper/initrd"
# shellcheck disable=SC2086
mksquashfs "$R" "$I/casper/filesystem.squashfs" -noappend -no-progress -quiet -b 1M -comp $COMP \
  -wildcards -e 'boot/vmlinuz*' 'boot/initrd*' 'proc/*' 'sys/*' 'dev/*' 'run/*' 'tmp/*'
du -sx --block-size=1 "$R" | cut -f1 > "$I/casper/filesystem.size"
echo "$OS_NAME $OS_VERSION" > "$I/.disk/info"
cat > "$I/boot/grub/grub.cfg" <<E2
set timeout=8
set default=0
if loadfont /boot/grub/fonts/unicode.pf2; then set gfxmode=auto; insmod all_video; insmod gfxterm; terminal_output gfxterm; fi
set menu_color_normal=light-gray/black
set menu_color_highlight=black/light-cyan
menuentry "Try or install $OS_NAME" {
  set gfxpayload=keep
  linux /casper/vmlinuz boot=casper quiet splash ${TEST_ARGS:-} ---
  initrd /casper/initrd
}
menuentry "$OS_NAME with basic graphics (use this if the screen stays black)" {
  linux /casper/vmlinuz boot=casper nomodeset quiet splash ---
  initrd /casper/initrd
}
if [ "\$grub_platform" = efi ]; then
menuentry "Firmware settings" { fwsetup }
fi
E2
G="$R/usr/lib/grub"
cp "$R/usr/share/grub/unicode.pf2" "$I/boot/grub/fonts/"
cp "$G"/x86_64-efi/*.{mod,lst} "$I/boot/grub/x86_64-efi/"; cp "$G"/i386-pc/*.{mod,lst} "$I/boot/grub/i386-pc/"
cp "$R$(chroot "$R" readlink -f /usr/lib/shim/shimx64.efi.signed)" "$I/EFI/BOOT/BOOTX64.EFI"
cp "$R/usr/lib/shim/mmx64.efi" "$I/EFI/BOOT/"
cp "$G/x86_64-efi-signed/gcdx64.efi.signed" "$I/EFI/BOOT/grubx64.efi"
E="$WORK/efi.img"; rm -f "$E"; mkfs.vfat -C "$E" 10240 >/dev/null
mmd -i "$E" ::EFI ::EFI/BOOT; mcopy -i "$E" "$I"/EFI/BOOT/* ::EFI/BOOT/
printf 'search --set=root --file /.disk/info\nset prefix=($root)/boot/grub\nconfigfile $prefix/grub.cfg\n' > "$WORK/early.cfg"
chroot "$R" grub-mkimage -O i386-pc -p /boot/grub -o /tmp/core.img biosdisk iso9660 part_gpt part_msdos search search_fs_file normal
cat "$G/i386-pc/cdboot.img" "$R/tmp/core.img" > "$I/boot/grub/i386-pc/eltorito.img"; rm "$R/tmp/core.img"
(cd "$I" && find . -type f ! -name eltorito.img ! -name md5sum.txt -print0 | xargs -0 md5sum > md5sum.txt)
ISO="$OUT/$OS_ID-$OS_VERSION-amd64.iso"
xorriso -as mkisofs -quiet -r -J -joliet-long -iso-level 3 -V "TESSERA_1" -o "$ISO" \
  --grub2-mbr "$G/i386-pc/boot_hybrid.img" -partition_offset 16 --mbr-force-bootable \
  -append_partition 2 28732ac11ff8d211ba4b00a0c93ec93b "$E" -appended_part_as_gpt \
  -iso_mbr_part_type a2a0d0ebe5b9334487c068b6b72699c7 \
  -c /boot.catalog -b /boot/grub/i386-pc/eltorito.img -no-emul-boot -boot-load-size 4 -boot-info-table --grub2-boot-info \
  -eltorito-alt-boot -e '--interval:appended_partition_2:::' -no-emul-boot "$I"
(cd "$OUT" && sha256sum "$(basename "$ISO")" > "$(basename "$ISO").sha256")
ls -lh "$ISO"
