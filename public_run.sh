#!/data/data/com.termux/files/usr/bin/bash
PROJECT_DIR="$HOME/my_ai"
cd "$PROJECT_DIR" || exit 1

command -v termux-wake-lock >/dev/null 2>&1 && termux-wake-lock

if [ ! -f ./engine ] && [ -f ./engine.cpp ]; then
  clang++ -O3 engine.cpp -o engine
fi

export GEMINI_API_KEY="${GEMINI_API_KEY:-}"

cleanup() {
  pkill -f "python app.py" 2>/dev/null || true
  pkill -f "bore local" 2>/dev/null || true
  command -v termux-wake-unlock >/dev/null 2>&1 && termux-wake-unlock
  exit 0
}
trap cleanup INT TERM

while true; do
  if ! pgrep -f "python app.py" >/dev/null 2>&1; then
    cd "$PROJECT_DIR" && python app.py >> ~/my_ai/server.log 2>&1 &
    sleep 2
  fi

  if ! pgrep -f "bore local" >/dev/null 2>&1; then
    : > ~/my_ai/tunnel.log
    bore local 5000 --to bore.pub >> ~/my_ai/tunnel.log 2>&1 &
    sleep 3
    BORE_PORT=$(grep -oE 'remote_port=[0-9]+|bore\.pub:[0-9]+' ~/my_ai/tunnel.log | grep -oE '[0-9]+' | head -n 1)
    [ -n "$BORE_PORT" ] && echo "http://bore.pub:$BORE_PORT" > ~/my_ai/current_url.txt
  fi

  sleep 5
done
