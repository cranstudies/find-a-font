# Find-a-Font Installer

Find the fonts a design uses, see which ones are missing on your PC, and choose which to install.

## [Download Find-a-Font.exe for Windows](https://github.com/cranstudies/find-a-font/releases/latest/download/Find-a-Font.exe)

**Windows 64-bit · Version 0.11 · Free and open source**  
Double-click the downloaded file to start. Python is included. Keep the file on your desktop or pin the running app to your taskbar.

The app is unsigned, so Windows may show an unknown publisher warning. The [release page](https://github.com/cranstudies/find-a-font/releases/latest) includes a ZIP alternative and the file checksum. The green **Code** button downloads the developer files.

![Find-a-Font showing installed and missing fonts across three sample designs](preview.png)

## How to use it

1. **Drop a file or folder** into the window, or **type a font name** in the search box. Choose a suggestion with a click or the arrow keys and Enter. Try “Monsterrat” to find Montserrat. No document is required.
2. **Check the results.** Missing fonts appear first in amber. Installed fonts follow in green. “Not installed” means the app didn't find that font in your Windows font folders. Select a row and click **Preview** to see an available match.
3. **Check the fonts you want** or click **Select all available**. Click **Install selected** and confirm. Reopen Illustrator or your design app if the fonts don't appear right away.

**Clear** starts a new scan. **Installed fonts** shows what you installed through Find-a-Font. Click **Remove** beside a font and confirm to uninstall it.

## Where do the fonts come from?

Google Fonts comes first, followed by Adobe Source, Mozilla Fira, DaFont, and a folder you can add under **Font source settings**. Double-click a **Source** cell to switch between available matches.

DaFont works with the same search, preview, and **Install selected** controls. The bundled catalog is a snapshot and may miss newer fonts. The app checks the downloaded font name and skips mismatches or ambiguous faces.

**For client work**, check the designer’s commercial terms. The approval window shows available DaFont text notes and a page address. Other license formats may require separate review. A free download alone doesn’t establish permission.

**Manual review** means there's no match in the enabled sources. Ask the designer for the font name or a licensed copy. A PDF can display an embedded font even when you need a separate copy for editing.

## Supported files

- PDF, PDF-compatible Illustrator (.ai), SVG, Photoshop (.psd) text layers, and InDesign Markup (.idml)
- Word (.docx), PowerPoint (.pptx), Excel (.xlsx), and font files (.ttf, .otf, .ttc)
- Folders and ZIP archives containing supported files

If an Illustrator file won't scan, save a copy with **Create PDF Compatible File** enabled. Outlined lettering and pictures of text usually have no font names to read. Results can include unused styles or miss some variations.

**Privacy** — Documents stay on your PC. The Windows app checks a bundled catalog locally. Online previews and installs request font files from GitHub or DaFont, which can see your IP address and the requested family.

---

Built by [CRAN](https://cranstudies.com/) for [Design-a-Sign Connection](https://designasignpsl.com/).

[Build from source](BUILD.md) · [GPL-3.0 license](LICENSE)
