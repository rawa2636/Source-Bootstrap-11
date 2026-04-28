#!/bin/bash
set -e
cd /home/runner/workspace/bootstrap
exec python -m uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
