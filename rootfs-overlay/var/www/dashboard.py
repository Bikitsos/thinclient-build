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

            version = "unknown"
            if os.path.exists("/etc/thinclient-version"):
                with open("/etc/thinclient-version", "r") as f: version = f.read().strip()

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "hostname": hostname, "netbird": netbird,
                "printers": printers, "rdp_target": rdp_target,
                "version": version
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
