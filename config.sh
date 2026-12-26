# Tessera OS build settings.
OS_NAME="Tessera OS"          # shown to people
OS_ID="tessera"               # lowercase, no spaces: used in file names and os-release
OS_VERSION="1.0"
OS_CODENAME="mosaic"
OS_HOME_URL="https://example.invalid/"   # set to your own page if you make one
BASE_SUITE="resolute"         # Ubuntu 26.04 LTS packages underneath
MIRROR="${MIRROR:-http://archive.ubuntu.com/ubuntu}"
SECURITY_MIRROR="${SECURITY_MIRROR:-http://security.ubuntu.com/ubuntu}"
WORK="${WORK:-/var/tmp/tessera-build}"
OUT="${OUT:-$PWD/out}"
