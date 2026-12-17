@echo off
cd /d "%~dp0"
if defined GITHUB_ACTIONS (
  python -m venv .venv || goto failed
) else (
  py -3.12 -m venv .venv || goto failed
)
.venv\Scripts\python -m pip install -r requirements.txt pyinstaller || goto failed
.venv\Scripts\python -c "import provider,json,pathlib; c=provider.live_catalog(); assert len(c)>1000 and c['bungee'][0]=='Bungee'; pathlib.Path('catalog.json').write_text(json.dumps(c))" || goto failed
.venv\Scripts\python build_dafont.py || goto failed
.venv\Scripts\python -m unittest -v || goto failed
.venv\Scripts\python -m PyInstaller --noconfirm --windowed --onefile --icon icon.ico --add-data "icon.ico:." --add-data "catalog.json:." --add-data "dafont-index.json:." --name Find-a-Font --collect-all rapidfuzz --collect-all psd_tools --collect-all fontTools app.py || goto failed
dist\Find-a-Font.exe --smoke-test || goto failed
echo Open dist\Find-a-Font.exe
if not defined CI pause
exit /b 0
:failed
echo Build failed. Check Python 3.12 and the output above.
if not defined CI pause
exit /b 1
