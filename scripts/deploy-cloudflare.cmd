@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if /I not "%~1"=="--publish-main" (
  echo Manual production deployment only. Review and merge first; then run with --publish-main.
  exit /b 2
)
git rev-parse --verify HEAD >nul || exit /b 1
set "CURRENT_BRANCH="
for /f "delims=" %%B in ('git branch --show-current') do set "CURRENT_BRANCH=%%B"
if not "%CURRENT_BRANCH%"=="main" (
  echo Production deployment requires the main branch.
  exit /b 1
)
for /f "delims=" %%L in ('git status --porcelain --untracked-files^=normal') do (
  echo Production deployment requires a clean working tree.
  exit /b 1
)
call npm run build || exit /b 1
call node_modules\.bin\wrangler.cmd pages deploy dist --project-name=aisleflow-retail-planning --branch=main
