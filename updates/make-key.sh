#!/bin/sh
# Run once on your own computer (needs gh, signed in, and Node.js). Creates the key that signs Tessera
# updates and stores it as a GitHub secret. The key is never written to disk or shown.
set -eu
REPO=myles726c/tessera-os
if [ "${1:-}" != --print ]; then   # --print is for tests only
  have=$(gh secret list -R "$REPO") || { echo "Could not reach the GitHub repository. Nothing changed."; exit 1; }
  case "$have" in *TESSERA_SIGNING_KEY*)
    echo "A signing key already exists. Replacing it would stop updates on PCs that use it. Nothing changed."; exit 0 ;; esac
fi
d=$(mktemp -d); trap 'rm -rf "$d"' EXIT; cd "$d"
npm install --silent --no-audit --no-fund --ignore-scripts openpgp@6
cat > key.mjs <<'J'
import { generateKey } from 'openpgp'
const { privateKey } = await generateKey({ type: 'rsa', rsaBits: 4096, userIDs: [{ name: 'Tessera OS updates' }], format: 'armored' })
process.stdout.write(privateKey)
J
if [ "${1:-}" = --print ]; then node key.mjs; exit; fi
k=$(node key.mjs); case "$k" in *"BEGIN PGP PRIVATE KEY"*) ;; *) echo "Could not make a key."; exit 1 ;; esac
printf '%s\n' "$k" | gh secret set TESSERA_SIGNING_KEY -R "$REPO"
gh workflow run publish.yml -R "$REPO"
echo "KEY READY. The first update is being published."
