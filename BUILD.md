# Building on Windows

Install Python 3.12 x64 with the Windows launcher. From a clean checkout, run `Build-Windows.cmd`. The script creates a virtual environment, installs dependencies, builds the Google Fonts and DaFont indexes, runs tests, and packages `dist/Find-a-Font.exe` with PyInstaller. The final step launches the executable in smoke-test mode.

For development, install requirements.txt in a virtual environment and run `python build_dafont.py` followed by `python app.py`. Run `python -m unittest -v` for tests. Without catalog.json the source version retrieves the Google index on the first scan. The Windows installation test runs on disposable Windows GitHub Actions runners only.

Source code is GPL-3.0-only. Dependencies retain their own licenses. See [Python](https://docs.python.org/3/license.html), [PyQt5](https://pypi.org/project/PyQt5/), [Qt](https://www.qt.io/licensing/), [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), [fontTools](https://github.com/fonttools/fonttools), [pypdf](https://github.com/py-pdf/pypdf), [psd-tools](https://github.com/psd-tools/psd-tools), [defusedxml](https://github.com/tiran/defusedxml), and [PyInstaller](https://pyinstaller.org/).

The DaFont name and download ID index uses [NikiTricky’s metadata snapshot](https://www.kaggle.com/datasets/nikitricky/dafont). The builder verifies the CSV SHA-256 before processing. You can also run `python build_dafont.py fonts.csv` with the matching snapshot. No DaFont font files are bundled.
