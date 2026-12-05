#!/data/data/com.termux/files/usr/bin/bash
mkdir -p /sdcard/FlareGPT_Backup
cp -r ~/my_ai/* /sdcard/FlareGPT_Backup/ 2>/dev/null || true
echo "تم حفظ نسخة كاملة في /sdcard/FlareGPT_Backup"
