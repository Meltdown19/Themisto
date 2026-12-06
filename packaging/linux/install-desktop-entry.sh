#!/usr/bin/env bash
# Richtet Themisto unter Linux im Anwendungsmenü und Dock mit Icon ein.
# Nur für den aktuellen Benutzer, ohne root-Rechte.
#
# Aufruf (aus dem Repo-Ordner, nach dem Build):
#   bash packaging/linux/install-desktop-entry.sh [Pfad/zur/Themisto-Binary]
#
# Standardpfad der Binary: dist/Themisto
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BINARY="$(realpath "${1:-$REPO_DIR/dist/Themisto}")"
ICONS_SRC="$REPO_DIR/src/themisto/resources/icons"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"

if [[ ! -x "$BINARY" ]]; then
    echo "Binary nicht gefunden oder nicht ausführbar: $BINARY" >&2
    echo "Zuerst bauen: python -m PyInstaller build.spec --clean --noconfirm" >&2
    exit 1
fi

for size in 16 24 32 48 64 128 256; do
    dir="$DATA_HOME/icons/hicolor/${size}x${size}/apps"
    mkdir -p "$dir"
    cp "$ICONS_SRC/icon-$size.png" "$dir/themisto.png"
done

mkdir -p "$DATA_HOME/applications"
cat > "$DATA_HOME/applications/themisto.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Themisto
Comment=Dateien und Ordner nach Markdown konvertieren
Exec="$BINARY" %F
Icon=themisto
Terminal=false
Categories=Office;Utility;
StartupWMClass=Themisto
EOF

update-desktop-database "$DATA_HOME/applications" >/dev/null 2>&1 || true
gtk-update-icon-cache -f -t "$DATA_HOME/icons/hicolor" >/dev/null 2>&1 || true

echo "Eingerichtet: $DATA_HOME/applications/themisto.desktop"
echo "Themisto erscheint jetzt mit Icon im Anwendungsmenü und im Dock."
