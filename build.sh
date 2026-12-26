#!/bin/bash
# Builds the whole ISO. Usage: sudo ./build.sh
set -euo pipefail
cd "$(dirname "$0")"
./stage-base.sh; ./stage-system.sh; ./stage-iso.sh
