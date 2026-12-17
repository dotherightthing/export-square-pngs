# Export Square PNGs

Export a square SVG as opaque RGB PNGs at the sizes you choose. Inkscape renders each size directly from the vector artwork to preserve sharp edges and fine detail.

The default output sizes are **16, 32, 64, 128, 256, 512, 1024 and 2048 pixels** per side. For example, exporting `icon.svg` produces `icon-16x16.png` through `icon-2048x2048.png`.

## Use in Inkscape

1. In **Inkscape → Preferences → System**, open the **User Extensions** folder.
2. Copy all three files into that folder, keeping them together, then restart Inkscape.

   - [export-square-pngs.inx](export-square-pngs.inx) registers the menu entry and defines the dialog.
   - [export-square-pngs.sh](export-square-pngs.sh) launches the exporter.
   - [export-square-pngs.py](export-square-pngs.py) renders the PNGs.
3. Open a document and choose **Extensions → Export → Export Square PNGs**.
4. Use the **…** button to create a destination folder in the file browser, or type the path to an existing folder. Enter a six-digit background colour such as `FFFFFF`, without the leading `#`, set **Sizes in pixels** if needed, then click **Apply**. Enter sizes separated by commas, such as `32, 128, 512`.

The extension exports the open document, including unsaved edits. An unnamed document uses the filename prefix `drawing`.

## Use from the command line

Install Python 3 and Inkscape, then run the following from the directory containing the script.

```sh
python3 export-square-pngs.py \
  --source "/path/to/icon.svg" \
  --dest "/path/to/output" \
  --background FFFFFF \
  --sizes "32,128,512"
```

Omit `--sizes` to export all eight default sizes.

The script finds Inkscape on `PATH` or in the standard macOS Applications folder. Set `INKSCAPE_COMMAND` to the executable path if Inkscape is installed elsewhere.

The exporter requires a square SVG page and rejects invalid background colours. It creates the destination folder when needed and stops if any of the target filenames already exist. Use a fresh output folder when exporting another version.

## Run the unit tests

Run `python3 -m unittest discover -s tests -v` from the repository root. The tests use the Python standard library and mock the Inkscape process.
