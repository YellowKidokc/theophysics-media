@echo off
echo.
echo   THEOPHYSICS MEDIA — DEPLOY
echo   ============================
echo.

cd /d "O:\_Theophysics_Media"

:: Stage everything (new images, updated sidecars, etc.)
git add -A

:: Commit with timestamp
for /f "tokens=1-3 delims=/ " %%a in ('date /t') do set D=%%c-%%a-%%b
for /f "tokens=1-2 delims=: " %%a in ('time /t') do set T=%%a:%%b
git commit -m "Media update %D% %T%"

if errorlevel 1 (
    echo.
    echo   Nothing to deploy (no changes).
    pause
    exit /b 0
)

:: Push to GitHub — Cloudflare auto-deploys
git push origin main

if errorlevel 1 (
    echo.
    echo   PUSH FAILED. Check your git remote.
    pause
    exit /b 1
)

echo.
echo   PUSHED TO GITHUB
echo   Cloudflare will auto-deploy in ~60 seconds.
echo   ============================
echo.
pause
