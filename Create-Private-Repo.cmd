@echo off
setlocal
cd /d "%~dp0"
where git >nul 2>&1 || goto missing
where gh >nul 2>&1 || goto missing
gh auth status --hostname github.com || gh auth login --hostname github.com --web --git-protocol https || goto failed
gh auth refresh --hostname github.com --scopes workflow || goto failed
if exist .git goto failed
git rev-parse --is-inside-work-tree >nul 2>&1 && goto failed
git init -b main || goto failed
git add .github/workflows/windows.yml .gitignore LICENSE README.md Build-Windows.cmd Create-Private-Repo.cmd app.py scan.py provider.py test_app.py requirements.txt example.svg || goto failed
git -c user.name=CRAN -c user.email=build@find-a-font.invalid commit -m "Add Find-a-Font Installer Windows preview" || goto failed
gh repo create find-a-font --private --source=. --remote=origin || goto failed
git -c credential.helper= -c "credential.helper=!gh auth git-credential" push -u origin main || goto failed
gh repo view --web
echo Open Actions and select Windows preview to download the artifact once the build succeeds.
pause
exit /b 0
:missing
echo Install Git for Windows and GitHub CLI first.
pause
exit /b 1
:failed
echo Stopped. Check output above. Use a fresh extracted folder outside any existing repository.
pause
exit /b 1
