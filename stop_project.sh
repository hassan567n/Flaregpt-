#!/data/data/com.termux/files/usr/bin/bash
pkill -f "public_run.sh" 2>/dev/null || true
pkill -f "python app.py" 2>/dev/null || true
pkill -f "bore local" 2>/dev/null || true
command -v termux-wake-unlock >/dev/null 2>&1 && termux-wake-unlock
echo "تم إيقاف السيرفر ونفق Bore بالكامل."
