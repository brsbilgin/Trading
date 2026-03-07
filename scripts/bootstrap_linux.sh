#!/usr/bin/env bash
set -euo pipefail

# One-command Linux bring-up and validation for this repo.
# Steps:
# 1) create venv if missing
# 2) install requirements (optional)
# 3) create .env from .env.example if missing
# 4) run backtest (sample/binance)
# 5) optionally run Binance account snapshot

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_DIR="${ROOT_DIR}/.venv"
ENV_FILE="${ROOT_DIR}/.env"
ENV_EXAMPLE_FILE="${ROOT_DIR}/.env.example"

PYTHON_BIN="python3"
INSTALL_REQS=1
RUN_BACKTEST=1
RUN_SNAPSHOT=0
BACKTEST_SOURCE="sample"

usage() {
  cat <<'EOF'
Usage:
  scripts/bootstrap_linux.sh [options]

Options:
  --python <bin>         Python binary to use (default: python3)
  --source <sample|binance>
                         Backtest data source (default: sample)
  --skip-install         Skip `pip install -r requirements.txt`
  --skip-backtest        Skip running backtest
  --with-snapshot        Run Binance account snapshot after backtest
  --help                 Show this help

Examples:
  scripts/bootstrap_linux.sh
  scripts/bootstrap_linux.sh --source binance --with-snapshot
  scripts/bootstrap_linux.sh --skip-install --source sample
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --python)
      PYTHON_BIN="$2"
      shift 2
      ;;
    --source)
      BACKTEST_SOURCE="$2"
      shift 2
      ;;
    --skip-install)
      INSTALL_REQS=0
      shift
      ;;
    --skip-backtest)
      RUN_BACKTEST=0
      shift
      ;;
    --with-snapshot)
      RUN_SNAPSHOT=1
      shift
      ;;
    --help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1"
      echo
      usage
      exit 1
      ;;
  esac
done

if [[ "${BACKTEST_SOURCE}" != "sample" && "${BACKTEST_SOURCE}" != "binance" ]]; then
  echo "Invalid --source value: ${BACKTEST_SOURCE} (expected sample or binance)"
  exit 1
fi

if ! command -v "${PYTHON_BIN}" >/dev/null 2>&1; then
  echo "Python binary not found: ${PYTHON_BIN}"
  exit 1
fi

echo "[1/5] Preparing virtual environment"
if [[ ! -d "${VENV_DIR}" ]]; then
  "${PYTHON_BIN}" -m venv "${VENV_DIR}"
  echo "Created venv at ${VENV_DIR}"
else
  echo "Using existing venv at ${VENV_DIR}"
fi

# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

if [[ ${INSTALL_REQS} -eq 1 ]]; then
  echo "[2/5] Installing dependencies"
  python -m pip install --upgrade pip
  python -m pip install -r "${ROOT_DIR}/requirements.txt"
else
  echo "[2/5] Skipping dependency installation"
fi

echo "[3/5] Ensuring .env file"
if [[ ! -f "${ENV_FILE}" ]]; then
  cp "${ENV_EXAMPLE_FILE}" "${ENV_FILE}"
  echo "Created ${ENV_FILE} from .env.example"
  echo "Please review API credentials in .env before live/private endpoint calls."
else
  echo "Using existing ${ENV_FILE}"
fi

if [[ ${RUN_BACKTEST} -eq 1 ]]; then
  echo "[4/5] Running backtest (${BACKTEST_SOURCE})"
  BACKTEST_DATA_SOURCE="${BACKTEST_SOURCE}" python "${ROOT_DIR}/scripts/run_backtest.py"
else
  echo "[4/5] Skipping backtest"
fi

if [[ ${RUN_SNAPSHOT} -eq 1 ]]; then
  echo "[5/5] Running Binance TR account snapshot"
  echo "      Note: on auth errors, self-check diagnostics will be printed."
  if ! python "${ROOT_DIR}/scripts/check_binance_account.py"; then
    echo "Snapshot command exited non-zero; continuing so bootstrap summary is still shown."
  fi
else
  echo "[5/5] Snapshot skipped (use --with-snapshot to enable)"
fi

echo

echo "Bootstrap complete."
