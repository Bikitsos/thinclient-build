# Thin Client OS — Buildroot Blueprint

This guide provides a comprehensive blueprint to build a secure, lightweight, and immutable Thin Client OS from scratch using Buildroot.

When finished, the device will boot instantly into a full-screen RDP session via Cage (Wayland), manage local/network printers via CUPS, route securely over NetBird, and provide a responsive local Web Management Dashboard to control everything.

---

## 1. Directory Blueprint & Filesystem Overlay

Before touching Buildroot, set up a workspace folder and a Root Filesystem Overlay. The overlay mimics the final root directory of your custom Linux OS, allowing you to easily inject configuration files, custom scripts, and web pages.

Run the following on your host machine (e.g., Ubuntu, Fedora, or AlmaLinux):

```bash
export WORKSPACE=$HOME/thinclient-build
mkdir -p $WORKSPACE/rootfs-overlay/{etc/init.d,var/www/templates,usr/bin}
cd $WORKSPACE
```

---

## 2. Configuring Buildroot (`make menuconfig`)

Download the latest stable Buildroot release, enter its directory, and launch the configuration menu:

```bash
# Example using a stable release
git clone https://github.com/buildroot/buildroot.git --depth=1
cd buildroot
make menuconfig
```

Configure the following settings to build a solid, modern, and compatible foundation:

### Target Options
- **Target Architecture:** `x86_64` (or your specific hardware target like ARM/Raspberry Pi)

### Toolchain Settings
- **Toolchain type:** Buildroot toolchain
- **C library:** `glibc` (Crucial: required for Go binaries like NetBird, Wayland graphics, and CUPS).
- **Enable C++ support:** `[X]` (Required by Mesa and Cage).

### System Configuration
- **/dev management:** Dynamic using `devtmpfs + eudev` (Handles hotplugging USB devices like mice, keyboards, and printers seamlessly).
- **Root filesystem overlay directories:** `/home/yourusername/thinclient-build/rootfs-overlay` (Change to your exact path).

### Target Packages Selection

Navigate to **Target packages** and enable these specific items:

**System tools:**
- `[*] cups` → Check `[*] cups-filters` (Provides printing capabilities).
- `[*] hplip` (Optional: enable if you need native HP printer driver support).

**Networking applications:**
- `[*] dhcpcd` or `[*] NetworkManager` (For dynamic IP allocation).
- `[*] freerdp` → Check `[*] build client` and `[*] wayland client` (Compiles `wlfreerdp`).

**Graphic libraries and applications:**
- `[*] cage` (Auto-selects `wlroots` and `wayland`).
- `[*] mesa3d` → Choose the OpenGL/Vulkan drivers for your hardware (e.g., Intel, AMD, or `virgl` for QEMU virtual testing).

**Interpreter languages and scripting:**
- `[*] python3`

Save and exit.

### Enable the Kernel TUN Device

NetBird relies on a virtual network tunnel interface. Run the kernel configuration tool:

```bash
make linux-menuconfig
```

Navigate to **Device Drivers → Network device support** and ensure **Universal TUN/TAP device driver support** is built-in (`[*]`, not `<M>`). Save and exit.

---

## 3. Injecting Pre-compiled NetBird

Since NetBird is a Go application, the simplest way to inject it without maintaining a custom Buildroot package framework is placing a static binary directly into your overlay.

Download the official static Linux release matching your target architecture and copy it over:

```bash
cp /path/to/downloaded/netbird $WORKSPACE/rootfs-overlay/usr/bin/netbird
chmod +x $WORKSPACE/rootfs-overlay/usr/bin/netbird
```

---

## 4. Crafting the Web Management Dashboard

We will use Python's built-in, lightweight standard library server to avoid heavy dependencies like Flask or Node.js.

Create the backend handling system tasks at `$WORKSPACE/rootfs-overlay/var/www/dashboard.py`:

```python
#!/usr/bin/env python3
from http.server import HTTPServer, BaseHTTPRequestHandler
import subprocess
import json
import urllib.parse
import os

class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            with open("/var/www/templates/index.html", "r") as f:
                self.wfile.write(f.read().encode())

        elif self.path == "/api/status":
            hostname = subprocess.getoutput("hostname")
            netbird = subprocess.getoutput("netbird status 2>&1")
            printers = subprocess.getoutput("lpstat -p -d 2>&1")

            rdp_target = ""
            if os.path.exists("/etc/rdp_target.conf"):
                with open("/etc/rdp_target.conf", "r") as f: rdp_target = f.read().strip()

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "hostname": hostname, "netbird": netbird,
                "printers": printers, "rdp_target": rdp_target
            }).encode())

    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = urllib.parse.parse_qs(self.rfile.read(content_length).decode())

        if self.path == "/api/configure":
            # 1. Update Hostname
            if "hostname" in post_data:
                new_host = post_data["hostname"][0].strip()
                with open("/etc/hostname", "w") as f: f.write(new_host + "\n")
                subprocess.run(["hostname", new_host])

            # 2. Update RDP connection configuration
            if "rdp_target" in post_data:
                with open("/etc/rdp_target.conf", "w") as f:
                    f.write(post_data["rdp_target"][0].strip() + "\n")
                # Cycle the kiosk safely to launch the new target
                subprocess.run(["/etc/init.d/S95kiosk", "restart"])

            # 3. NetBird Setup (Token Connect)
            if "netbird_key" in post_data and post_data["netbird_key"][0].strip():
                key = post_data["netbird_key"][0].strip()
                subprocess.Popen(["netbird", "up", "--setup-key", key])

            # 4. Add Printer Command
            if "printer_name" in post_data and "printer_uri" in post_data:
                p_name = post_data["printer_name"][0].strip()
                p_uri = post_data["printer_uri"][0].strip()
                if p_name and p_uri:
                    subprocess.run(["lpadmin", "-p", p_name, "-E", "-v", p_uri, "-m", "everywhere"])

            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

if __name__ == "__main__":
    server = HTTPServer(("0.0.0.0", 80), DashboardHandler)
    server.serve_forever()
```

Make sure to give it executable permissions:

```bash
chmod +x $WORKSPACE/rootfs-overlay/var/www/dashboard.py
```

Next, create a simple HTML form template at `$WORKSPACE/rootfs-overlay/var/www/templates/index.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Thin Client Management Console</title>
    <style>
        body { font-family: sans-serif; background: #f4f6f9; color: #333; margin: 40px; }
        .card { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); margin-bottom: 20px; }
        label { display: block; font-weight: bold; margin-top: 10px; }
        input[type="text"] { width: 100%; padding: 8px; margin-top: 5px; box-sizing: border-box; }
        input[type="submit"] { background: #0052cc; color: white; border: none; padding: 10px 15px; border-radius: 4px; cursor: pointer; margin-top: 15px; }
        pre { background: #222; color: #7f7; padding: 15px; border-radius: 4px; overflow-x: auto; }
    </style>
</head>
<body>
    <h1>Thin Client Settings</h1>

    <div class="card">
        <h2>Live System Information</h2>
        <h3>System Status:</h3>
        <pre id="sysstatus">Loading live metrics...</pre>
    </div>

    <form action="/api/configure" method="POST" class="card">
        <h2>Configuration Console</h2>

        <label>Device Hostname</label>
        <input type="text" name="hostname" placeholder="e.g., thinclient-01">

        <label>Target RDP IP/DNS Address</label>
        <input type="text" name="rdp_target" placeholder="e.g., 192.168.1.50 or NetBird IP">

        <label>NetBird Setup Key</label>
        <input type="text" name="netbird_key" placeholder="Enter NetBird enrollment token">

        <h3>Add Network Printer via CUPS (IPP Everywhere)</h3>
        <label>Printer Identifier Name</label>
        <input type="text" name="printer_name" placeholder="e.g., Office-LaserJet">
        <label>Printer Connection URI</label>
        <input type="text" name="printer_uri" placeholder="e.g., ipp://192.168.1.100/ipp/print">

        <input type="submit" value="Apply and Deploy Settings">
    </form>

    <script>
        function loadStatus() {
            fetch('/api/status').then(r => r.json()).then(data => {
                document.getElementById('sysstatus').textContent =
                    `Hostname: ${data.hostname}\n\n--- RDP Route ---\nTarget Host: ${data.rdp_target}\n\n--- NetBird Output ---\n${data.netbird}\n\n--- Printers (CUPS) ---\n${data.printers}`;
            });
        }
        loadStatus(); setInterval(loadStatus, 5000);
    </script>
</body>
</html>
```

---

## 5. System Initialization Scripts (`/etc/init.d/`)

Services in Buildroot execute sequentially at boot time based on alphabetical order. We will write three initialization automation elements.

### A. CUPS Daemon (`$WORKSPACE/rootfs-overlay/etc/init.d/S55cups`)

```bash
#!/bin/sh
case "$1" in
  start)
    printf "Starting CUPS Core: "
    /usr/sbin/cupsd
    echo "OK"
    ;;
  stop)
    killall cupsd
    ;;
  *)
    echo "Usage: $0 {start|stop}"
    exit 1
esac
```

### B. NetBird Daemon (`$WORKSPACE/rootfs-overlay/etc/init.d/S60netbird`)

```bash
#!/bin/sh
case "$1" in
  start)
    printf "Starting NetBird Daemon Service: "
    netbird service install 2>/dev/null
    netbird service start
    echo "OK"
    ;;
  stop)
    netbird service stop
    ;;
  *)
    echo "Usage: $0 {start|stop}"
    exit 1
esac
```

### C. Web Server & Cage RDP Engine (`$WORKSPACE/rootfs-overlay/etc/init.d/S95kiosk`)

```bash
#!/bin/sh
case "$1" in
  start)
    printf "Spawning Control Dashboard Web Service: "
    python3 /var/www/dashboard.py > /var/log/dashboard.log 2>&1 &
    echo "OK"

    printf "Initializing Cage Engine & FreeRDP: "
    export XDG_RUNTIME_DIR=/run/user/0
    mkdir -p $XDG_RUNTIME_DIR && chmod 0700 $XDG_RUNTIME_DIR

    # Read the configured RDP destination target
    if [ -f /etc/rdp_target.conf ] && [ -s /etc/rdp_target.conf ]; then
        RDP_TARGET=$(cat /etc/rdp_target.conf | tr -d '\n\r')
        # Fire up Cage displaying native fullscreen wayland FreeRDP
        # /f (Fullscreen), /cert:ignore (Bypasses self-signed TLS roadblocks)
        cage -d -- wlfreerdp /f /cert:ignore /v:"$RDP_TARGET" &
    else
        # If no target IP is set yet, show a blank terminal or visual prompt
        cage -d -- /bin/sh -c "echo 'Please use the web interface to configure an RDP target.' && sleep 9999" &
    fi
    echo "OK"
    ;;
  stop)
    killall cage wlfreerdp python3
    ;;
  restart)
    $0 stop
    sleep 2
    $0 start
    ;;
  *)
    echo "Usage: $0 {start|stop|restart}"
    exit 1
esac
```

Make sure all three scripts have executable permissions:

```bash
chmod +x $WORKSPACE/rootfs-overlay/etc/init.d/S55cups
chmod +x $WORKSPACE/rootfs-overlay/etc/init.d/S60netbird
chmod +x $WORKSPACE/rootfs-overlay/etc/init.d/S95kiosk
```

---

## 6. Build and Deploy

Everything is now configured. Step back into your root Buildroot package path directory and initiate compilation:

```bash
cd $WORKSPACE/buildroot
make
```

Buildroot will download, cross-compile, and bundle every layer from scratch. This may take anywhere from 30 minutes to a few hours depending on your host CPU.

### Output Files

Once the build completes successfully, go to `output/images/`:

- **`bzImage`** — Your custom optimized, graphics-enabled Linux kernel.
- **`rootfs.tar`** — The entire target root filesystem containing your web control app, configurations, and compiled binaries.
- **`sdcard.img` / `rootfs.ext2`** — Directly flashable storage files depending on your output environment configurations.

### First Boot Experience

1. Connect the target thin client machine to your local network.
2. The appliance will boot up and wait for your settings.
3. Open a browser on any other device on the same local network and navigate to the thin client's local IP address (port 80).
4. Enter your preferred system hostname, input your NetBird Setup Key, specify your target RDP Remote Host address, add local network CUPS printers, and click apply.
5. The device will automatically establish your secure mesh network tunnel and instantly reload into a full-screen, high-performance RDP desktop.
