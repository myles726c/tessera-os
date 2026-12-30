# Tessera OS

A desktop operating system for coding and local AI. It uses the Linux kernel and
Ubuntu 26.04 LTS packages underneath, with its own desktop, sign-in screen,
installer setup and AI tools on top.

## Install it

1. **Back up first.** "Erase disk" deletes everything on the drive you pick,
   including Windows and your files. Copy what you want to keep to another drive,
   and check that the copy opens.
2. Write the `.iso` file to a USB stick of 8 GB or more with
   [balenaEtcher](https://etcher.balena.io) or [Rufus](https://rufus.ie). This erases the stick.
   In Rufus, choose "DD image" if it asks.
3. Restart the PC and open its boot menu (often F12, F11, F9 or Esc), then pick the USB stick.
4. Choose **Try or install Tessera OS**. If the screen stays black, restart and pick **basic graphics**.
5. Try Wi-Fi, sound, Bluetooth and sleep before you install. Nothing on the PC changes until you do.
6. Press **Install Tessera OS** and follow the steps. Pick **Encrypt system** on a laptop, and keep
   the passphrase safe: nobody can recover it for you.

If the install fails at the very end with "Bootloader installation error", stay in the USB session, connect to
Wi-Fi and run this. It finishes the install without starting over:

```bash
curl -fsSL https://raw.githubusercontent.com/myles726c/tessera-os/main/updates/repair-boot.sh | sudo sh
```

Keep a USB stick with a Windows installer if you might want to go back.

You need a 64-bit Intel or AMD PC with at least 4 GB of memory (16 GB is better for AI) and 25 GB of
disk space. Secure Boot can stay on.

## Use it

| To do this | Do this |
| --- | --- |
| Ask Vortex to do something | Meta+Space (Meta is the Windows key). Press it again to stop |
| Talk to Vortex | Hold Meta+Z, or press and hold the vortex, speak, then let go |
| Take back control while it works | Move the mouse |
| Connect a phone or Mac | Link |
| Back up your files, or get them back | Backup, or `tessera-backup now` |
| Ask from a terminal | `ai how do I undo a git commit` |
| Explain an error | `make 2>&1 \| ai what went wrong` |
| Get a command, then decide | `ai do find the ten largest files here` |
| Change the background | Tessera Setup, or `tessera-background glass`, `horizon` or `solid` |
| Start the screensaver | Meta+L, or wait five minutes. It locks the PC too |
| Change the glow colour | Tessera Setup, or `tessera-glow violet` |
| Add VS Code, Claude Code, Docker, Rust, Go, NVIDIA driver | Tessera Setup |

The AI needs one download (2 to 19 GB, your choice). After that it works offline, and what you type
stays on the PC.

## Vortex, the built-in agent

Plain requests ("open Firefox", "volume 30%", "move this window left", "where is the save button") run at once
with no AI model. Harder ones use the model on this PC, or Claude if you switch it on in Vortex's card; Claude then
gets the text of the window you are using. Every action goes through one gate, `agent/policy.py`: it never touches
password or permission windows, and asks before commands, sending, buying, deleting, installing or typing in a terminal.
To remove it from your desktop: `touch ~/.config/tessera/agent-off`, then sign out and in.

## Updates

Run this once to get Tessera's own updates, and the right NVIDIA driver if you need one. After that Ubuntu, the
browser and Tessera all update by themselves every day, and Discover shows anything still waiting:

```bash
curl -fsSL https://raw.githubusercontent.com/myles726c/tessera-os/apt/setup.sh | sudo sh
```

Every change to `overlay/`, `assets/` or `updates/` on `main` is built, tested, signed and published to the
`apt` branch by `.github/workflows/publish.yml`. The signing key is the repository secret
`TESSERA_SIGNING_KEY`; `updates/make-key.sh` creates it. If it is lost, make a new one and run the
command above again on each PC.

## Build it

On Ubuntu 24.04 or newer, with about 25 GB free:

```bash
sudo apt install mmdebstrap squashfs-tools xorriso mtools dosfstools imagemagick librsvg2-bin
```

```bash
sudo ./build.sh
```

The ISO lands in `out/`. The name, version and base are in `config.sh`, the package list is
`packages.list`, and everything Tessera adds is in `overlay/`. After editing a scene in `assets/shader/`,
run `assets/shader/build.sh`. `tests/test_*.py` cover the AI tools, the agent's rules and Link, and `tests/vm.py` drives a test VM.

## Sharing it

It is fine to use this yourself. If you give the ISO to other people, choose your own name and logo,
keep the licences of the included packages, and don't call it Ubuntu.
