#!/data/data/com.termux/files/usr/bin/bash
if [ ! -d /sdcard/FlareGPT_Backup ]; then
  echo "لا توجد نسخة محفوظة في /sdcard/FlareGPT_Backup"
  exit 1
fi
mkdir -p ~/my_ai
cp -rf /sdcard/FlareGPT_Backup/* ~/my_ai/
cd ~/my_ai
if [ -f engine.cpp ]; then
  clang++ -O3 engine.cpp -o engine
fi
echo "تم استعادة المشروع بنجاح."
