#!/bin/sh
# Kobo Aura - Installatiescript
#
# Draai dit script EENMAAL op de Kobo na de PC-setup.
# Vereist: SSH toegang tot de Kobo, of draai via Kobo terminal emulator.
#
# Gebruik:
#   sh /mnt/onboard/.adds/kobo-gdrive-sync/install.sh

SYNC_DIR="/mnt/onboard/.adds/kobo-gdrive-sync"
HOOK_DIR="/etc/udhcpc/bound.d"
HOOK_FILE="$HOOK_DIR/99-gdrive-sync"

echo "=== Kobo Google Drive Sync - Installatie ==="
echo

# Controleer of het sync script aanwezig is
if [ ! -f "$SYNC_DIR/sync.sh" ]; then
    echo "Fout: sync.sh niet gevonden in $SYNC_DIR"
    echo "Voer eerst setup.py uit op je PC."
    exit 1
fi

# Zet uitvoerrechten op de scripts en rclone binary
echo "[1/3] Uitvoerrechten instellen..."
chmod +x "$SYNC_DIR/rclone"
chmod +x "$SYNC_DIR/sync.sh"
chmod +x "$SYNC_DIR/wifi-hook.sh"
echo "  OK"

# Installeer de WiFi hook
echo "[2/3] WiFi hook installeren..."
if [ ! -d "$HOOK_DIR" ]; then
    echo "  Map $HOOK_DIR bestaat niet."
    echo "  Probeer alternatieve locatie: /etc/udhcpc.d/"
    HOOK_DIR="/etc/udhcpc.d"
    HOOK_FILE="$HOOK_DIR/99-gdrive-sync"
    if [ ! -d "$HOOK_DIR" ]; then
        echo "  Geen udhcpc hook directory gevonden."
        echo "  De WiFi-auto-sync werkt mogelijk niet."
        echo "  Je kunt sync.sh handmatig uitvoeren:"
        echo "    sh $SYNC_DIR/sync.sh"
        HOOK_DIR=""
    fi
fi

if [ -n "$HOOK_DIR" ]; then
    # Kobo heeft een read-only rootfs, zorg dat we kunnen schrijven
    mount -o remount,rw / 2>/dev/null || true

    mkdir -p "$HOOK_DIR"
    cp "$SYNC_DIR/wifi-hook.sh" "$HOOK_FILE"
    chmod +x "$HOOK_FILE"

    # Zet rootfs terug op read-only als dat zo was
    mount -o remount,ro / 2>/dev/null || true

    echo "  WiFi hook geinstalleerd op: $HOOK_FILE"
fi

# Test de rclone configuratie
echo "[3/3] Rclone configuratie testen..."
if "$SYNC_DIR/rclone" listremotes --config "$SYNC_DIR/rclone.conf" > /dev/null 2>&1; then
    echo "  rclone config OK"
    remotes=$("$SYNC_DIR/rclone" listremotes --config "$SYNC_DIR/rclone.conf")
    echo "  Geconfigureerde remotes: $remotes"
else
    echo "  Waarschuwing: rclone config test mislukt."
    echo "  Controleer of rclone.conf correct is."
fi

echo
echo "=== Installatie voltooid! ==="
echo
echo "De Kobo synct nu automatisch bij WiFi-verbinding."
echo
echo "Handmatig syncen:"
echo "  sh $SYNC_DIR/sync.sh"
echo
echo "Logbestand:"
echo "  /mnt/onboard/.adds/kobo-gdrive-sync/sync.log"
