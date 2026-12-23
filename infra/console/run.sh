#!/bin/sh
# The Lambda Web Adapter starts this. One worker: Lambda sends one request at a time.
exec python -m uvicorn bench_service.app:app --host 127.0.0.1 --port 8080 --no-server-header
