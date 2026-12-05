#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
WORK_DIR="$ROOT/build/appimage"
APPDIR="$WORK_DIR/PDFWatermarkRemover.AppDir"
DIST_DIR="$WORK_DIR/pyinstaller-dist"
APPIMAGE_TOOL="${APPIMAGETOOL:-$HOME/.cache/pdf-watermark-remover/appimagetool-x86_64.AppImage}"
OUTPUT="$ROOT/dist/PDFWatermarkRemover-x86_64.AppImage"

if ! "$PYTHON" -c 'import PyInstaller, tkinterdnd2, pikepdf'; then
    printf 'Missing build dependencies. Install them with:\n  %s -m pip install -e ".[appimage]"\n' "$PYTHON" >&2
    exit 1
fi

if [[ ! -x "$APPIMAGE_TOOL" ]]; then
    mkdir -p "$(dirname "$APPIMAGE_TOOL")"
    curl -fL \
        https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage \
        -o "$APPIMAGE_TOOL"
    chmod +x "$APPIMAGE_TOOL"
fi

rm -rf "$WORK_DIR"
mkdir -p "$WORK_DIR" "$APPDIR/usr/bin/PDFWatermarkRemover" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/doc/pdf-watermark-remover" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps"

"$PYTHON" -m PyInstaller \
    --noconfirm \
    --clean \
    --windowed \
    --name PDFWatermarkRemover \
    --distpath "$DIST_DIR" \
    --workpath "$WORK_DIR/pyinstaller-work" \
    --specpath "$WORK_DIR" \
    --paths "$ROOT/src" \
    --collect-all tkinterdnd2 \
    --collect-all pikepdf \
    "$ROOT/src/pdf_watermark_remover/gui.py"

cp -a "$DIST_DIR/PDFWatermarkRemover/." \
    "$APPDIR/usr/bin/PDFWatermarkRemover/"
cp "$ROOT/packaging/AppRun" "$APPDIR/AppRun"
cp "$ROOT/packaging/pdf-watermark-remover.desktop" "$APPDIR/"
cp "$ROOT/packaging/pdf-watermark-remover.svg" \
    "$APPDIR/usr/share/icons/hicolor/scalable/apps/pdf-watermark-remover.svg"
cp "$ROOT/packaging/pdf-watermark-remover.svg" "$APPDIR/pdf-watermark-remover.svg"
cp "$ROOT/LICENSE" "$APPDIR/usr/share/doc/pdf-watermark-remover/LICENSE"

"$PYTHON" - "$APPDIR" <<'PY'
import sys
from pathlib import Path

from PIL import Image, ImageDraw

appdir = Path(sys.argv[1])
image = Image.new("RGBA", (256, 256), (255, 255, 255, 0))
draw = ImageDraw.Draw(image)
draw.rounded_rectangle((34, 20, 222, 236), radius=18, fill="#f3f6fb")
for y, width in ((70, 124), (99, 124), (128, 80)):
    draw.line((66, y, 66 + width, y), fill="#284b73", width=12)
draw.line((81, 178, 112, 208, 177, 140), fill="#20966b", width=16, joint="curve")
image.save(appdir / "pdf-watermark-remover.png")
PY

cp "$APPDIR/pdf-watermark-remover.png" \
    "$APPDIR/usr/share/icons/hicolor/256x256/apps/pdf-watermark-remover.png"
ln -s pdf-watermark-remover.png "$APPDIR/.DirIcon"
chmod +x "$APPDIR/AppRun"

mkdir -p "$(dirname "$OUTPUT")"
rm -f "$OUTPUT"
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 \
    "$APPIMAGE_TOOL" "$APPDIR" "$OUTPUT"
printf 'Created %s\n' "$OUTPUT"
