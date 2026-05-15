# Thin Client OS

A tiny, single-purpose Linux operating system built with **Buildroot** that turns any
x86_64 UEFI machine (developed and targeted for an **Intel N150** mini-PC) into a
locked-down RDP **thin client** — kiosk-boots straight into a remote Windows / RDP
session, prints over the network via CUPS, joins a private mesh through **NetBird**,
and is configured entirely from a built-in web dashboard.

> **Current version:** `0.1 Alpha` &nbsp;·&nbsp; **Target:** x86_64 UEFI, SD-card boot

---

## What it does

- **Kiosk RDP session.** Boots to a Wayland kiosk compositor (`cage`) running
  `wlfreerdp` full-screen against a configurable target host. No desktop, no shell
  access — only the remote session.
- **Zero-touch enrollment via NetBird.** Static, pre-built NetBird binary
  (v0.71.0) joins the device to your mesh using a setup key entered once from the
  web UI. The Linux kernel ships with `CONFIG_TUN=y` built-in so it works without
  modules.
- **Network printing.** CUPS + cups-filters with IPP-Everywhere driverless
  printing. Add a printer from the web UI; the device handles the rest.
- **Web management dashboard.** A Python stdlib HTTP server on port 80 exposes
  a single-page configuration form (hostname, RDP target, NetBird setup key,
  printer name + URI) and a live status panel polled every 5 seconds.
- **Reproducible image.** All custom configuration lives in `br2-external/` and
  `rootfs-overlay/`. The upstream Buildroot tree is kept vanilla and
  git-ignored.

## Hardware target

- **CPU/Platform:** Intel N150 (Alder Lake-N), x86_64, UEFI firmware.
- **Boot media:** SD card (single GPT image with EFI System Partition + ext4
  root, produced via GRUB2 EFI + `genimage`).
- **GPU:** Intel iGPU — Mesa3D iris Gallium + Intel Vulkan, `i915` built-in,
  Intel iGPU firmware bundled.
- **Network:** wired (`e1000e` / `r8169` modules from the upstream PC defconfig)
  plus the `wireguard`-style TUN device for NetBird.

## Repository layout

```
.
├── README.md                ← you are here
├── BLUEPRINT.md             ← full 6-step design blueprint (verbatim guide)
├── DEVELOPMENT_STATUS.md    ← per-step progress tracker
├── .gitignore               ← ignores buildroot/, output/, *.img, *.iso, __pycache__/
├── br2-external/            ← BR2_EXTERNAL tree (keeps upstream Buildroot pristine)
│   ├── external.desc        ← name: THINCLIENT
│   ├── external.mk
│   ├── Config.in
│   ├── board/thinclient/
│   │   └── linux.fragment   ← CONFIG_TUN=y (for NetBird)
│   ├── configs/
│   │   └── thinclient_defconfig
│   └── package/
│       └── Config.in
├── rootfs-overlay/          ← merged on top of the target root filesystem
│   ├── etc/
│   │   ├── init.d/
│   │   │   ├── S55cups      ← starts cupsd
│   │   │   ├── S60netbird   ← starts `netbird service run`
│   │   │   └── S95kiosk     ← starts dashboard + cage/wlfreerdp
│   │   ├── os-release       ← freedesktop metadata, PRETTY_NAME=…
│   │   └── thinclient-version  ← single-source version string
│   ├── usr/bin/
│   │   └── netbird          ← pre-built static binary (v0.71.0)
│   └── var/www/
│       ├── dashboard.py     ← stdlib HTTPServer on port 80
│       └── templates/
│           └── index.html   ← configuration form + status panel
└── buildroot/               ← upstream clone (git-ignored, not committed)
```

## Versioning

The OS version is tracked in three places — keep them in sync when bumping:

| File / Setting | Purpose |
| --- | --- |
| [rootfs-overlay/etc/thinclient-version](rootfs-overlay/etc/thinclient-version) | Authoritative single-line string. Read by the dashboard. |
| [rootfs-overlay/etc/os-release](rootfs-overlay/etc/os-release) | `PRETTY_NAME`, `VERSION`, `VERSION_ID`, `BUILD_ID`. |
| [br2-external/configs/thinclient_defconfig](br2-external/configs/thinclient_defconfig) — `BR2_TARGET_GENERIC_ISSUE` | tty login banner (`/etc/issue`). |

The web dashboard surfaces the version via `GET /api/status` (`version` field)
and in the page header.

**Current version:** `0.1 Alpha`.

## Building

Prerequisites (Fedora 43 / RHEL-family example — install the standard
[Buildroot host requirements](https://buildroot.org/downloads/manual/manual.html#requirement)
for your distro):

```bash
sudo dnf install -y --setopt=install_weak_deps=False \
    which make gcc gcc-c++ patch perl perl-Data-Dumper perl-Thread-Queue \
    bc bzip2 cpio diffutils file findutils gzip ncurses-devel python3 \
    rsync sed tar unzip wget xz git binutils glibc-devel openssl-devel \
    elfutils-libelf-devel dosfstools mtools
```

Clone Buildroot once (kept out of git):

```bash
git clone --depth=1 https://github.com/buildroot/buildroot.git
```

Configure and build:

```bash
cd buildroot
make BR2_EXTERNAL=$PWD/../br2-external thinclient_defconfig
make
```

When the build completes, the flashable artefacts are under
`buildroot/output/images/`:

- `disk.img` — full SD-card image (EFI + ext4 rootfs), produced from
  `board/pc/genimage-efi.cfg`. **This is the file to flash.**
- `bzImage`, `rootfs.ext2` — individual components (useful for debugging).

## Flashing & booting

Identify your SD card (`lsblk`) — make sure you have the right device, then:

```bash
sudo dd if=buildroot/output/images/disk.img of=/dev/sdX bs=4M status=progress conv=fsync
sync
```

Insert the card into the N150, ensure UEFI boot is enabled, and power on. The
device boots into the kiosk. If no RDP target has been configured yet, a
holding screen is shown and the management dashboard is reachable at
`http://<device-ip>/`.

## First-time configuration

From any browser on the same network, open `http://<device-ip>/` and fill in:

1. **Device Hostname** — e.g. `thinclient-lobby-01`.
2. **Target RDP IP/DNS Address** — e.g. `10.0.0.50` or a NetBird-assigned IP.
3. **NetBird Setup Key** — paste the enrollment token from your NetBird
   dashboard (optional; needed only if you want mesh access).
4. **Printer Name** + **Printer URI** — e.g. `Office-LaserJet` /
   `ipp://192.168.1.100/ipp/print`.

Click **Apply and Deploy Settings**. The kiosk service restarts against the new
RDP target; NetBird connects in the background; the printer is registered via
`lpadmin`.

## Detailed design

See **[BLUEPRINT.md](BLUEPRINT.md)** for the full 6-step engineering blueprint
that this repository implements verbatim, and **[DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md)**
for the per-step progress log.

## License

The OS is composed of upstream Buildroot packages, each retaining its original
license (see the per-package license report under
`buildroot/output/legal-info/` after a build). The thin-client glue in this
repository (overlays, init scripts, dashboard, defconfig) is provided as-is
without warranty.
