#!/data/data/com.termux/files/usr/bin/bash
cd ~/my_ai
if [ ! -f ./engine ] && [ -f ./engine.cpp ]; then
  clang++ -O3 engine.cpp -o engine
fi
export GEMINI_API_KEY="${GEMINI_API_KEY:-}"
python app.py
