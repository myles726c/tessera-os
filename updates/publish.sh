#!/bin/bash
# Turns a folder of .deb files into a signed package source. usage: publish.sh DIR   (key already in gpg)
set -euo pipefail
S=$(realpath "$(dirname "$0")"); cd "$1"
apt-ftparchive packages . > Packages; gzip -9nkf Packages
apt-ftparchive -o APT::FTPArchive::Release::Origin=Tessera -o APT::FTPArchive::Release::Label=Tessera -o APT::FTPArchive::Release::Suite=stable release . > /tmp/Release.$$; mv /tmp/Release.$$ Release
gpg --batch --yes --clearsign -o InRelease Release; rm Release
gpg --batch --yes --export > tessera.gpg
cp "$S/setup.sh" .
