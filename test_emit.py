#!/usr/bin/env python3
"""
Dependency-free OTLP/HTTP test emitter.

Posts a single valid OTLP log record to the collector's HTTP receiver (:4318).
Use this to confirm the pipeline end-to-end without Docker or extra packages:

    python3 test_emit.py
    python3 test_emit.py --count 50 --message "hello from the spike"

Then look for the log in OpenObserve (http://localhost:5080) AND
VictoriaLogs (http://localhost:9428/select/vmui). Seeing it in BOTH confirms
the collector fan-out is working.

Uses only the Python standard library.
"""
import argparse
import json
import time
import urllib.request
import urllib.error

OTLP_HTTP_LOGS = "http://localhost:4318/v1/logs"


def make_payload(message: str, severity: str = "INFO") -> dict:
    now_ns = str(time.time_ns())
    # Minimal-but-valid OTLP logs JSON structure.
    return {
        "resourceLogs": [
            {
                "resource": {
                    "attributes": [
                        {"key": "service.name",
                         "value": {"stringValue": "spike-test-emitter"}}
                    ]
                },
                "scopeLogs": [
                    {
                        "scope": {"name": "test_emit.py"},
                        "logRecords": [
                            {
                                "timeUnixNano": now_ns,
                                "observedTimeUnixNano": now_ns,
                                "severityText": severity,
                                "body": {"stringValue": message},
                                "attributes": [
                                    {"key": "source",
                                     "value": {"stringValue": "manual-test"}}
                                ],
                            }
                        ],
                    }
                ],
            }
        ]
    }


def send(payload: dict) -> int:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OTLP_HTTP_LOGS,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status


def main():
    p = argparse.ArgumentParser(description="OTLP/HTTP log test emitter")
    p.add_argument("--count", type=int, default=1, help="number of logs to send")
    p.add_argument("--message", default="spike pipeline test log",
                   help="log body text")
    p.add_argument("--severity", default="INFO")
    args = p.parse_args()

    ok = 0
    for i in range(args.count):
        msg = args.message if args.count == 1 else f"{args.message} #{i + 1}"
        try:
            status = send(make_payload(msg, args.severity))
            if 200 <= status < 300:
                ok += 1
                print(f"[{i + 1}/{args.count}] sent OK (HTTP {status})")
            else:
                print(f"[{i + 1}/{args.count}] unexpected HTTP {status}")
        except urllib.error.URLError as e:
            print(f"[{i + 1}/{args.count}] FAILED: {e} "
                  f"(is the collector up on :4318?)")
        time.sleep(0.05)

    print(f"\nDone: {ok}/{args.count} accepted by the collector.")
    print("Now check OpenObserve AND VictoriaLogs — the log should be in both.")


if __name__ == "__main__":
    main()
