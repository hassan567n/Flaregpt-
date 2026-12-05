#!/data/data/com.termux/files/usr/bin/bash
echo "=========================================="
echo "        FlareGPT System Status            "
echo "=========================================="
cd ~/my_ai 2>/dev/null || { echo "[ERROR] مجلد ~/my_ai غير موجود"; exit 1; }

[ -x ./engine ] && echo "[OK] محرك C++ جاهز" || echo "[WARN] محرك C++ غير مترجم"

if pgrep -f "python app.py" >/dev/null 2>&1; then
  LOCAL_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:5000 || echo "000")
  echo "[OK] سيرفر Flask يعمل (http://127.0.0.1:5000 | HTTP: $LOCAL_CODE)"
else
  echo "[STOPPED] سيرفر Flask متوقف"
fi

if pgrep -f "bore local" >/dev/null 2>&1; then
  CUR_URL=$(cat ~/my_ai/current_url.txt 2>/dev/null)
  echo "[OK] نفق Bore يعمل: ${CUR_URL:-جاري استخراج الرابط...}"
else
  echo "[STOPPED] نفق Bore متوقف"
fi
echo "=========================================="
