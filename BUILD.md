# Building on Windows

Install Python 3.12 x64 with the Windows launcher. From a clean checkout, run `Build-Windows.cmd`. The script creates a virtual environment, installs dependencies, retrieves the Google Fonts index, runs tests, and packages `dist/Find-a-Font.exe` with PyInstaller. The final step launches the executable in smoke-test mode.

For development, install requirements.txt in a virtual environment and run `python app.py`. Run `python -m unittest -v` for tests. Without catalog.json the source version retrieves the Google index on the first scan. The Windows installation test runs on disposable Windows GitHub Actions runners only.

Source code is GPL-3.0-only. Dependencies retain their own licenses. See [Python](https://docs.python.org/3/license.html), [PyQt5](https://pypi.org/project/PyQt5/), [Qt](https://www.qt.io/licensing/), [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), [fontTools](https://github.com/fonttools/fonttools), [pypdf](https://github.com/py-pdf/pypdf), [psd-tools](https://github.com/psd-tools/psd-tools), [defusedxml](https://github.com/tiran/defusedxml), and [PyInstaller](https://pyinstaller.org/).
