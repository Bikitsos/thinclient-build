# Development Status

Tracking progress through the Thin Client OS Buildroot blueprint (see [README.md](README.md)).

## Completed

- **Step 1 — Directory Blueprint & Filesystem Overlay**
  - Adapted to the current workspace folder (`/root/projects/thinclient-build`) instead of creating a separate `$WORKSPACE` directory.
  - Created `rootfs-overlay/` tree with:
    - `rootfs-overlay/etc/init.d/`
    - `rootfs-overlay/var/www/templates/`
    - `rootfs-overlay/usr/bin/`
  - Added `.gitkeep` placeholders so the empty directories are tracked in git.

## In Progress

_None._

## Pending

- Step 2 — Configuring Buildroot (`make menuconfig`)
- Step 3 — Injecting Pre-compiled NetBird
- Step 4 — Crafting the Web Management Dashboard
- Step 5 — System Initialization Scripts (`/etc/init.d/`)
- Step 6 — Build and Deploy
