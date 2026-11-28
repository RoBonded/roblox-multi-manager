@echo off
rem Builds dist\RobloxMultiManager\RobloxMultiManager.exe and RobloxMultiManager-windows.zip
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller || exit /b 1
python -m PyInstaller --noconfirm --clean --windowed ^
  --name RobloxMultiManager ^
  --icon "%~dp0app.ico" ^
  --add-data "%~dp0app.ico;." ^
  --exclude-module PySide6.Qt3DCore --exclude-module PySide6.QtQuick3D --exclude-module PySide6.QtCharts ^
  --exclude-module PySide6.QtDataVisualization --exclude-module PySide6.QtGraphs --exclude-module PySide6.QtMultimedia ^
  --exclude-module PySide6.QtPdf --exclude-module PySide6.QtSql --exclude-module PySide6.QtTest ^
  roblox_manager.py || exit /b 1

rem Strip parts the app never uses (debug data, 3D, PDF, extra Quick styles, other languages)
set I=dist\RobloxMultiManager\_internal\PySide6
del /q "%I%\resources\*.debug.pak" 2>nul
del /q "%I%\Qt6Quick3D*.dll" "%I%\Qt6QuickControls2*.dll" "%I%\Qt6QuickTemplates2.dll" "%I%\Qt6Pdf*.dll" ^
       "%I%\Qt6ShaderTools.dll" "%I%\Qt6Charts*.dll" "%I%\Qt6DataVisualization*.dll" "%I%\Qt6Graphs*.dll" ^
       "%I%\Qt6Multimedia*.dll" "%I%\Qt63D*.dll" 2>nul
if exist "%I%\qml" rmdir /s /q "%I%\qml"
if exist "%I%\translations" (
  for %%f in ("%I%\translations\qtwebengine_locales\*.pak") do if /i not "%%~nf"=="en-US" del /q "%%f"
)

rem Self-test: the login browser must still load roblox.com
start "" /wait dist\RobloxMultiManager\RobloxMultiManager.exe --selftest
if errorlevel 1 (
  echo SELF-TEST FAILED - the login page did not load in the built app.
  exit /b 1
)
del /q dist\RobloxMultiManager\selftest.txt dist\RobloxMultiManager\accounts.json dist\RobloxMultiManager\app.ico 2>nul

copy /y README.md dist\RobloxMultiManager\ >nul
copy /y LICENSE dist\RobloxMultiManager\ >nul
copy /y app.ico dist\RobloxMultiManager\ >nul
powershell -NoProfile -Command "Compress-Archive -Force -Path dist\RobloxMultiManager -DestinationPath RobloxMultiManager-windows.zip"
echo.
echo Done: dist\RobloxMultiManager\RobloxMultiManager.exe
echo Zip:  RobloxMultiManager-windows.zip
