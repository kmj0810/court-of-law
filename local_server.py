"""Loopback development launcher with query-free request logs."""

import argparse

from werkzeug.serving import WSGIRequestHandler

from app import app


class LocalRequestHandler(WSGIRequestHandler):
    def log_request(self, code="-", size="-"):
        if not hasattr(self, "path"):
            return
        original = self.path
        try:
            self.path = original.split("?", 1)[0]
            super().log_request(code, size)
        finally:
            self.path = original


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False,
            request_handler=LocalRequestHandler)
