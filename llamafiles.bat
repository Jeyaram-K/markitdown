@echo off
cd /d "%~dp0"

llamafile ^
  -m models/MiniCPM-V-4_5-Q4_K_M.gguf ^
  --mmproj models/mmproj-model-f16.gguf

pause