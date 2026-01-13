# ZAP API Scanner

This project starts an OWASP ZAP daemon container, spiders a target, optionally runs an active scan,
retrieves alerts via the ZAP API and writes simple JSON + HTML reports.

Requirements:
- Docker (to run ZAP)
- Python 3
- requests (pip install requests)

Usage:
- python3 zap_api_scanner.py http://127.0.0.1:3000
- When prompted, type 'I UNDERSTAND ACTIVE' to perform active scanning (lab-only).
