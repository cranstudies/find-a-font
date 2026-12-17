# Find-a-Font Installer

Built by [CRAN](https://cranstudies.com/) for [Design-a-Sign Connection](https://designasignpsl.com/). Windows preview 0.5, Python 3.12 and PyQt5. Source licensed under GPL-3.0-only. See LICENSE. Bundled dependencies and fonts retain their own licenses.

## Standalone Windows app

The Windows build produces one unsigned Find-a-Font.exe with its own Python runtime. Extract the GitHub Actions artifact before launching. Only that executable is needed on the target PC. It unpacks temporary runtime files at launch. Allow a few seconds. Online lookup remains optional.

## Create a private GitHub repository and build without local Python

Extract into a clean folder outside any repository. With Git for Windows and GitHub CLI installed, double-click Create-Private-Repo.cmd. Review the account and workflow authorization prompt. This creates a private find-a-font repository on the authenticated personal account and pushes the listed source files. The main branch push starts the build. Open Actions, then Windows preview, then download Find-a-Font-Windows under Artifacts on the successful run. No public release is created. For an existing repository use the Actions tab instead of rerunning the creation script.

## Optional local build on Windows

1. Extract the entire ZIP. Install Python 3.12 x64 with the Windows Python launcher from python.org on the build computer.
2. Double-click Build-Windows.cmd. Internet access is needed for build dependencies. Run as a normal user.
3. Open dist/Find-a-Font.exe. To move to a second PC, copy this single file. Python is only required to build.
4. Drop example.svg into the window. CRAN Sample is deliberately fictional. Double-click any result for file paths and embedded status. CSV exports include full local paths.
5. Google Fonts matches appear automatically using a bundled index. Select a candidate and choose Preview to load a family temporarily. Check desired rows, choose Install selected and review the confirmation. Close and reopen design apps. History removes unchanged installations made here. Close applications using the font first.
6. Before relying on this preview, test on a disposable Windows account with a known missing font. Compare with Illustrator's Find Font, verify the font appears after reopening, then remove it and check again.

## Development and distribution

Install requirements.txt into a virtual environment, run python -m unittest -v and python app.py. The optional GitHub workflow runs from Actions > Windows preview > Run workflow after committing this folder's contents including .github to the default branch. Download the Windows artifact from the completed run. Only use a disposable hosted runner for the install test. Keep customer artwork and font files out of Git. Before public distribution verify Windows operation, include corresponding source and dependency license notices and consider signing the executable.

## Scope

- Scans locally. The Windows build fetches Google's font metadata once and bundles it. Source runs without catalog.json fetch metadata at first scan. Preview and install request family-specific paths from GitHub's google/fonts repository, exposing those requests and IP address. No artwork is uploaded. Google downloads require OFL.txt and matching TrueType faces. Adobe Source and Mozilla Fira use official repositories with pinned file hashes. The app checks repository blob IDs and internal names. Catalog hits are candidates. Some naming conventions, variable faces, API limits or catalog changes can prevent downloads. A matching name does not guarantee the same version or layout. No substitutions.
- Inventory reads standard system and user font folders. App-private fonts, externally registered fonts and some Adobe activations may be missed. History uses Windows user registration plus the file hash. No elevation intended.
- PDF and PDF-compatible AI scan font resources including nested forms. Outlines, raster images and private Illustrator content may hide fonts. Embedded resources are not extracted for installation. SVG, DOCX, PPTX, XLSX and IDML inspect declarations, which can include unused styles or omit inherited weights. PSD support is experimental and reads text-layer font sets. TTF, OTF and TTC are inspection inputs only. ZIP scanning skips nested ZIPs. Individual inputs limited to 150 MB, archive expansion to 250 MB and 5,000 entries. Use trusted inputs only. Parsers run locally without sandbox isolation.
- This preview is unsigned. Windows installation and removal require validation before release. No telemetry or automatic updates.


## Sources

New installs enable every provider. Priority is Google Fonts, selected Adobe Source families (Source Sans 3, Source Code Pro and Source Serif 4), Mozilla Fira, then a trusted local TTF/OTF folder if configured. These open font collections are independent of Adobe Creative Cloud. The Google catalog includes some of the same faces. Use Sources to disable providers or select a licensed folder. Double-click the Source column to choose a different candidate if the first fails. This resets row checks. No automatic substitution or silent switching after approval. Review license terms before using local fonts.

Clear results resets the scan and selections while preserving your sources, installed fonts and history.
