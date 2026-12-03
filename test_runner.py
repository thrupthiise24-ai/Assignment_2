#!/usr/bin/env python3
"""
Test Runner CLI for n8n Webhook / Integration Testing
Sends structured JSON test payloads to the n8n webhook endpoint.
"""

import argparse
import json
import os
import sys
import time

try:
    import requests
except ImportError:
    print("Warning: 'requests' module not installed. Install via: pip install requests")
    sys.exit(1)

def run_integration_tests(webhook_url: str):
    print(f"\n========================================================")
    print(f"  Testing Live n8n Webhook: {webhook_url}")
    print(f"========================================================\n")

    test_file = os.path.join(os.path.dirname(__file__), "test_cases.json")
    with open(test_file, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    for tc in test_cases:
        t_id = tc["test_id"]
        t_name = tc["name"]
        t_payload = tc["payload"]

        print(f"Sending [{t_id}] {t_name}...")
        try:
            start_t = time.time()
            resp = requests.post(webhook_url, json=t_payload, timeout=30)
            latency = round((time.time() - start_t) * 1000, 1)

            print(f"Status: {resp.status_code} ({latency}ms)")
            try:
                body = resp.json()
                print("Response JSON:")
                print(json.dumps(body, indent=2))
            except Exception:
                print(f"Raw Response: {resp.text}")
        except Exception as e:
            print(f"Request failed: {str(e)}")

        print("-" * 55)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="n8n Webhook Test Runner")
    parser.add_argument(
        "--url",
        default="http://localhost:5678/webhook-test/student-ticket",
        help="n8n webhook URL (default: http://localhost:5678/webhook-test/student-ticket)"
    )
    args = parser.parse_args()
    run_integration_tests(args.url)
