@echo off
setlocal
cd /d "%~dp0"
echo Enter the full path to your ComfyUI folder.
set /p COMFY_PATH=ComfyUI folder path: 
if not exist "%COMFY_PATH%\custom_nodes" (
  echo Could not find custom_nodes under: %COMFY_PATH%
  pause
  exit /b 1
)
if not exist "%COMFY_PATH%\custom_nodes\ComfyUI-H3-Film-Studio" mkdir "%COMFY_PATH%\custom_nodes\ComfyUI-H3-Film-Studio"
xcopy /E /I /Y "comfyui_custom_nodes\ComfyUI-H3-Film-Studio\*" "%COMFY_PATH%\custom_nodes\ComfyUI-H3-Film-Studio\"
echo Installed. Restart ComfyUI to load the H3 Film Studio nodes.
pause
