#!/usr/bin/env python3
import subprocess
import time
import sys
import requests
import os

# --------------------------
# Configuration
# --------------------------
JUICE_CONTAINER = "juice_shop"
JUICE_PORT = 3000

ZAP_CONTAINER = "zap_daemon"
ZAP_PORT = 8080
API_URL = f"http://127.0.0.1:{ZAP_PORT}/JSON"

# --------------------------
# Utility: Run shell command
# --------------------------
def run(cmd):
    print(f"[+] Running: {' '.join(cmd)}")
    return subprocess.check_output(cmd, stderr=subprocess.STDOUT).decode()

# --------------------------
# Check if Juice Shop is up
# --------------------------
def juice_shop_running():
    try:
        r = requests.get(f"http://127.0.0.1:{JUICE_PORT}", timeout=2)
        return r.status_code == 200
    except:
        return False

# --------------------------
# Start Juice Shop container
# --------------------------
def start_juice_shop():
    print("[*] Starting Juice Shop...")

    # Kill any container already using port 3000
    try:
        container_id = subprocess.check_output(
            ["docker", "ps", "-q", "--filter", f"publish={JUICE_PORT}"]
        ).decode().strip()

        if container_id:
            print("[!] Port 3000 busy — killing process")
            subprocess.call(["docker", "rm", "-f", container_id])
            time.sleep(2)
    except:
        pass

    # Run Juice Shop
    run([
        "docker", "run", "-d",
        "--name", JUICE_CONTAINER,
        "-p", f"{JUICE_PORT}:3000",
        "bkimminich/juice-shop"
    ])

    # Wait for it to start
    for _ in range(60):
        if juice_shop_running():
            print("[✓] Juice Shop is running")
            return
        time.sleep(1)
    print("[!] Failed to start Juice Shop")
    sys.exit(1)

# --------------------------
# Wait for ZAP API
# --------------------------
def wait_for_zap():
    print("[*] Waiting for ZAP API...")
    for _ in range(90):
        try:
            r = requests.get(f"{API_URL}/core/view/version/", timeout=3)
            if r.status_code == 200:
                print("[✓] ZAP API is online")
                return True
        except:
            pass
        time.sleep(2)
    print("[!] ZAP API failed to start")
    sys.exit(1)

# --------------------------
# Start ZAP Daemon
# --------------------------
def start_zap():
    print("[*] Pulling ZAP image...")
    run(["docker", "pull", "zaproxy/zap-stable:latest"])

    # Stop old container if exists
    try:
        existing = subprocess.check_output(
            ["docker", "ps", "-a", "--filter", f"name={ZAP_CONTAINER}", "--format", "{{.ID}}"]
        ).decode().strip()
        if existing:
            print("[!] Removing container using port 8080")
            subprocess.call(["docker", "rm", "-f", existing])
            time.sleep(2)
    except:
        pass

    print("[*] Starting ZAP...")
    run([
        "docker", "run", "-d",
        "--name", ZAP_CONTAINER,
        "-p", f"{ZAP_PORT}:8080",
        "zaproxy/zap-stable",
        "zap.sh", "-daemon",
        "-host", "0.0.0.0",
        "-port", "8080",
        "-config", "api.disablekey=true",
        "-config", "api.addrs.addr.name=.*",
        "-config", "api.addrs.addr.regex=true"
    ])
    wait_for_zap()

# --------------------------
# AJAX Spider
# --------------------------
def ajax_spider(target):
    print("[*] Running AJAX Spider...")
    r = requests.get(f"{API_URL}/ajaxSpider/action/scan/?url={target}").json()
    if r.get("scan") == "false":
        print("[!] AJAX Spider could not start")
        return

    while True:
        status = requests.get(f"{API_URL}/ajaxSpider/view/status/").json()["status"]
        print(f"    AJAX Spider: {status}")
        if status.lower() == "stopped":
            break
        time.sleep(2)
    print("[✓] AJAX Spider finished")

# --------------------------
# Active Scan
# --------------------------
def active_scan():
    print("[*] Running Active Scan on discovered URLs...")

    # Get URLs discovered by AJAX Spider
    ajax_urls = requests.get(f"{API_URL}/ajaxSpider/view/results/").json().get("results", [])
    if not ajax_urls:
        print("[!] No URLs found for Active Scan")
        return

    for url in ajax_urls:
        print(f"[*] Scanning {url}")
        # Add to context / scan tree
        requests.get(f"{API_URL}/core/action/includeInContext/?contextName=Default+Context&url={url}")
        r = requests.get(f"{API_URL}/ascan/action/scan/?url={url}&recurse=true").json()
        if "scan" not in r:
            print(f"[!] Active Scan could not start for {url}. Response: {r}")
            continue
        scan_id = r["scan"]

        while True:
            status = requests.get(f"{API_URL}/ascan/view/status/?scanId={scan_id}").json()["status"]
            print(f"    Active Scan {status}%")
            if status == "100":
                break
            time.sleep(3)

    print("[✓] Active Scan completed")

# --------------------------
# Generate Report
# --------------------------
def generate_report():
    output = "zap_juice_shop_report.html"
    print("[*] Generating report...")
    html = requests.get(f"{API_URL}/core/other/htmlreport/").text
    with open(output, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"[✓] Report saved: {output}")
    os.system(f"firefox {output} &")

# --------------------------
# MAIN
# --------------------------
if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python3 zap_api_scanner.py <target-url>")
        sys.exit(1)

    TARGET = sys.argv[1]

    start_juice_shop()
    start_zap()
    ajax_spider(TARGET)
    active_scan()
    generate_report()

    print("\n[✓] JUICE SHOP SCAN COMPLETED SUCCESSFULLY")
