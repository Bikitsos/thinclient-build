# Development Status

Tracking progress through the Thin Client OS Buildroot blueprint (see [BLUEPRINT.md](BLUEPRINT.md); project overview in [README.md](README.md)).

## Completed

- **Step 1 — Directory Blueprint & Filesystem Overlay**
  - Adapted to the current workspace folder (`/root/projects/thinclient-build`) instead of creating a separate `$WORKSPACE` directory.
  - Created `rootfs-overlay/` tree with:
    - `rootfs-overlay/etc/init.d/`
    - `rootfs-overlay/var/www/templates/`
    - `rootfs-overlay/usr/bin/`
  - Added `.gitkeep` placeholders so the empty directories are tracked in git.

- **Step 2 — Configuring Buildroot**
  - Target hardware confirmed: x86_64 UEFI, Intel N150 (Alder Lake-N) iGPU, SD card boot.
  - Cloned upstream Buildroot (`buildroot/`, shallow), git-ignored from this repo.
  - Installed Fedora host build dependencies (make, gcc, perl, ncurses, openssl-devel, etc.).
  - Created a `BR2_EXTERNAL` tree at `br2-external/`:
    - [br2-external/external.desc](br2-external/external.desc), [external.mk](br2-external/external.mk), [Config.in](br2-external/Config.in)
    - [br2-external/configs/thinclient_defconfig](br2-external/configs/thinclient_defconfig) — base `pc_x86_64_efi_defconfig` + all README §2 packages and settings.
    - [br2-external/board/thinclient/linux.fragment](br2-external/board/thinclient/linux.fragment) — sets `CONFIG_TUN=y` (built-in) for NetBird.
  - Configured: glibc + C++ + wchar toolchain, `devtmpfs + eudev`, rootfs overlay path, GRUB2 EFI, ext4 image.
  - Packages enabled: `cups`, `cups-filters`, `dhcpcd`, `freerdp` (+ Wayland client `wlfreerdp`), `cage` (+ `wlroots`/`wayland`), `mesa3d` (iris gallium + Intel Vulkan + GBM + LLVM), `python3`, plus Intel iGPU firmware.
  - Validated by running `make BR2_EXTERNAL=$PWD/br2-external thinclient_defconfig` — no warnings; all required symbols resolved in `.config`.

  Usage:

  ```bash
  cd buildroot
  make BR2_EXTERNAL=$PWD/../br2-external thinclient_defconfig
  # Optional review: make menuconfig / make linux-menuconfig
  ```

- **Step 3 — Injecting Pre-compiled NetBird**
  - Downloaded official static Linux x86_64 release **NetBird v0.71.0** (`netbird_0.71.0_linux_amd64.tar.gz`).
  - Verified SHA-256: `76be9d368aac0dc9d9573b79feeaa5e62e777dd55fd3a8febb88ba2052923621` matches the upstream `netbird_0.71.0_checksums.txt`.
  - Confirmed binary type: `ELF 64-bit LSB executable, x86-64, statically linked, stripped` (~37 MB).
  - Installed to [rootfs-overlay/usr/bin/netbird](rootfs-overlay/usr/bin/netbird) with mode `0755`.
  - Removed the obsolete `.gitkeep` placeholder.
  - Sanity check: `netbird version` → `0.71.0`.

- **Step 4 — Crafting the Web Management Dashboard**
  - Added [rootfs-overlay/var/www/dashboard.py](rootfs-overlay/var/www/dashboard.py) (mode `0755`): Python stdlib `HTTPServer` on port 80.
    - `GET /` → renders [templates/index.html](rootfs-overlay/var/www/templates/index.html).
    - `GET /api/status` → JSON with `hostname`, `netbird status`, `lpstat -p -d`, and the currently configured RDP target read from `/etc/rdp_target.conf`.
    - `POST /api/configure` → updates `/etc/hostname` (and live hostname), writes `/etc/rdp_target.conf` and restarts `S95kiosk`, runs `netbird up --setup-key <key>` when a key is supplied, and runs `lpadmin -p <name> -E -v <uri> -m everywhere` when printer fields are set; redirects back to `/` with `303 See Other`.
  - Added [rootfs-overlay/var/www/templates/index.html](rootfs-overlay/var/www/templates/index.html): single-page configuration form posting to `/api/configure` with live `loadStatus()` poller hitting `/api/status` every 5 s.
  - Removed the obsolete `templates/.gitkeep` placeholder; ignored `__pycache__/` and `*.pyc` in `.gitignore`.
  - Validated `python3 -m py_compile dashboard.py` → syntax OK.

- **Step 5 — System Initialization Scripts (`/etc/init.d/`) + OS Version Tracking**
  - Added [rootfs-overlay/etc/init.d/S55cups](rootfs-overlay/etc/init.d/S55cups) (mode `0755`) — start/stop/restart wrapper around `cupsd` with proper spool/log/pid setup.
  - Added [rootfs-overlay/etc/init.d/S60netbird](rootfs-overlay/etc/init.d/S60netbird) (mode `0755`) — runs `netbird service run` in background, logging to `/var/log/netbird/netbird.log`.
  - Added [rootfs-overlay/etc/init.d/S95kiosk](rootfs-overlay/etc/init.d/S95kiosk) (mode `0755`) — launches the Python dashboard, reads `/etc/rdp_target.conf`, and starts Cage + `wlfreerdp` against the configured target (falls back to a holding screen if no target is set).
  - Removed obsolete `init.d/.gitkeep`. All scripts pass `sh -n` syntax check.
  - **OS version tracking introduced:**
    - [rootfs-overlay/etc/thinclient-version](rootfs-overlay/etc/thinclient-version) — single-line authoritative version string. **Current: `0.1 Alpha`.**
    - [rootfs-overlay/etc/os-release](rootfs-overlay/etc/os-release) — freedesktop-style metadata (`NAME`, `PRETTY_NAME="Thin Client OS 0.1 Alpha"`, `VERSION="0.1 Alpha"`, `VERSION_ID=0.1`, `BUILD_ID=alpha`, `ID=thinclient`).
    - [br2-external/configs/thinclient_defconfig](br2-external/configs/thinclient_defconfig) — `BR2_TARGET_GENERIC_ISSUE="Thin Client OS 0.1 Alpha"` so tty login banner matches.
    - Dashboard updated to read `/etc/thinclient-version` and expose it via `GET /api/status` (`version` field) and in the header + status pane of [index.html](rootfs-overlay/var/www/templates/index.html).
  - Defconfig re-validated cleanly with `make thinclient_defconfig`.

- **Repo hygiene — gitignore build logs**
  - Added `build-logs/` and `*.log` to [.gitignore](.gitignore) so captured build output (e.g. `build-logs/build-0.1-alpha.log`) stays out of version control.
  - Verified with `git check-ignore -v build-logs/build-0.1-alpha.log`.

- **Step 6 — Build and Deploy (first successful build)**
  - Full Buildroot run completed end-to-end against `thinclient_defconfig` (Buildroot `2026.05-rc1`, Linux `6.12.47`, x86_64).
  - Rootfs overlay merged, post-build (`board/pc/post-build.sh`) and post-image (`board/pc/post-image-efi.sh`) scripts ran cleanly.
  - Artefacts produced under `buildroot/output/images/`:
    - `disk.img` — 457 MB GPT image (EFI System Partition + ext4 rootfs); flashable to SD card.
    - `bzImage` — 7.7 MB kernel.
    - `rootfs.ext2` — 449 MB rootfs (with `rootfs.ext4` symlink).
    - `efi-part.vfat` — EFI System Partition contents (GRUB2 EFI + bzImage).
  - Target branding confirmed in build log: hostname `thinclient`, `/etc/issue` = `Thin Client OS 0.1 Alpha`.
  - Full build log captured at `build-logs/build-0.1-alpha.log` (git-ignored).

## In Progress

_None._

## Pending

- Flash `disk.img` to an SD card and boot-test on the Intel N150 target hardware.
- End-to-end validation of the kiosk path (cage + `wlfreerdp`), NetBird enrolment, CUPS printing, and the web dashboard on real hardware.
