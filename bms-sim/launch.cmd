@echo off
setlocal
set "HERE=%~dp0"
if exist "%HERE%BMS-Sim.exe" (
  start "" "%HERE%BMS-Sim.exe"
  exit /b 0
)
where cargo >nul 2>nul
if %errorlevel%==0 (
  cd /d "%HERE%"
  cargo run --release
  exit /b %errorlevel%
)
if exist "%USERPROFILE%\.cargo\bin\cargo.exe" (
  cd /d "%HERE%"
  "%USERPROFILE%\.cargo\bin\cargo.exe" run --release
  exit /b %errorlevel%
)
echo 未找到 cargo，也未找到已构建的 BMS-Sim.exe。
echo 请先安装 Rust 工具链，或在 bms-sim 目录运行 cargo build --release。
pause
exit /b 1
