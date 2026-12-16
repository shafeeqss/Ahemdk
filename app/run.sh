#!/usr/bin/env bash
# Launch the OTP Flooder desktop app from any terminal.
#   ./app/run.sh                 # GUI, empty phone field
#   ./app/run.sh --phone 15551234567
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 app/otp_app.py "$@"
