"""Local-only SMTP AUTH capture for Rosary integration tests.

It binds to loopback only, accepts one synthetic AUTH login, and writes
received messages to a local JSONL capture file. It never relays mail.
"""
import argparse
import hmac
import json
import signal
import threading
from datetime import datetime, timezone
from pathlib import Path

from aiosmtpd.controller import Controller


class CaptureHandler:
    def __init__(self, output: Path):
        self.output = output

    async def handle_DATA(self, server, session, envelope):
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mail_from": envelope.mail_from,
            "recipients": envelope.rcpt_tos,
            "data": envelope.content.decode("utf-8", errors="replace"),
        }
        with self.output.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record) + "\n")
        return "250 Message accepted for local capture"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=1025)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    def authenticate(_mechanism, login, password):
        return hmac.compare_digest(login, args.username.encode()) and hmac.compare_digest(
            password, args.password.encode()
        )

    controller = Controller(
        CaptureHandler(output),
        hostname="127.0.0.1",
        port=args.port,
        auth_required=True,
        auth_require_tls=False,
        auth_callback=authenticate,
    )
    controller.start()
    stopped = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stopped.set())
    signal.signal(signal.SIGTERM, lambda *_: stopped.set())
    print(f"Local SMTP capture listening on 127.0.0.1:{args.port}", flush=True)
    stopped.wait()
    controller.stop()


if __name__ == "__main__":
    main()
