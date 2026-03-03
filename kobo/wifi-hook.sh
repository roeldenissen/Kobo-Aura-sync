#!/bin/sh
# WiFi hook voor Kobo Aura
#
# Dit script wordt aangeroepen door udhcpc wanneer een IP-adres wordt toegewezen.
# Installatielocatie: /etc/udhcpc/bound.d/99-gdrive-sync
#
# udhcpc roept scripts in bound.d aan met de variabele $reason:
#   bound  - nieuw IP-adres ontvangen
#   renew  - IP-adres verlengd

SYNC_DIR="/mnt/onboard/.adds/kobo-gdrive-sync"
SYNC_SCRIPT="$SYNC_DIR/sync.sh"

# Alleen actie ondernemen bij een nieuwe of verlengde WiFi-verbinding
case "$reason" in
    bound|renew)
        if [ -x "$SYNC_SCRIPT" ]; then
            # Voer sync uit op de achtergrond zodat udhcpc niet geblokkeerd wordt
            sh "$SYNC_SCRIPT" &
        fi
        ;;
esac
