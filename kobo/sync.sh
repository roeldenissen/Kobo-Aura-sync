#!/bin/sh
# Kobo Aura - Google Drive Sync Script
# Draait op de Kobo zelf, triggered bij WiFi verbinding

SYNC_DIR="/mnt/onboard/.adds/kobo-gdrive-sync"
CONFIG_FILE="$SYNC_DIR/config.json"
RCLONE="$SYNC_DIR/rclone"
RCLONE_CONF="$SYNC_DIR/rclone.conf"
LOCK_FILE="/tmp/kobo-gdrive-sync.lock"

# --- Hulpfuncties ---

log() {
    local log_file
    log_file=$(json_get "log_file")
    local timestamp
    timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] $1" >> "$log_file"
    echo "[$timestamp] $1"
}

json_get() {
    # Eenvoudige JSON-waarde ophaalf unctie (geen jq nodig op Kobo)
    local key="$1"
    grep "\"$key\"" "$CONFIG_FILE" | sed 's/.*: *"\(.*\)".*/\1/'
}

check_wifi() {
    # Controleer of er een actieve WiFi-verbinding is
    if ip route | grep -q "^default"; then
        return 0
    fi
    return 1
}

check_internet() {
    # Ping Google om te controleren of internet bereikbaar is
    ping -c 1 -W 5 8.8.8.8 > /dev/null 2>&1
    return $?
}

rotate_log() {
    local log_file
    log_file=$(json_get "log_file")
    local max_size_kb
    max_size_kb=$(grep '"max_log_size_kb"' "$CONFIG_FILE" | sed 's/[^0-9]//g')
    max_size_kb=${max_size_kb:-512}

    if [ -f "$log_file" ]; then
        local size_kb
        size_kb=$(du -k "$log_file" | cut -f1)
        if [ "$size_kb" -gt "$max_size_kb" ]; then
            mv "$log_file" "${log_file}.old"
        fi
    fi
}

# --- Hoofdlogica ---

main() {
    # Voorkom meerdere instanties tegelijk
    if [ -f "$LOCK_FILE" ]; then
        local pid
        pid=$(cat "$LOCK_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            echo "Sync al actief (PID $pid), stop."
            exit 0
        fi
        rm -f "$LOCK_FILE"
    fi
    echo $$ > "$LOCK_FILE"
    trap 'rm -f "$LOCK_FILE"' EXIT

    # Controleer of configuratie aanwezig is
    if [ ! -f "$CONFIG_FILE" ]; then
        echo "Fout: config.json niet gevonden in $SYNC_DIR"
        exit 1
    fi

    if [ ! -x "$RCLONE" ]; then
        echo "Fout: rclone binary niet gevonden of niet uitvoerbaar"
        exit 1
    fi

    rotate_log

    log "=== Sync gestart ==="

    # Wacht tot WiFi beschikbaar is (max 60 seconden)
    local attempts=0
    while ! check_wifi; do
        attempts=$((attempts + 1))
        if [ $attempts -ge 12 ]; then
            log "Geen WiFi na 60 seconden, stop."
            exit 1
        fi
        log "Wachten op WiFi... ($attempts/12)"
        sleep 5
    done

    # Wacht tot internet bereikbaar is
    attempts=0
    while ! check_internet; do
        attempts=$((attempts + 1))
        if [ $attempts -ge 6 ]; then
            log "Internet niet bereikbaar na 30 seconden, stop."
            exit 1
        fi
        log "Wachten op internet... ($attempts/6)"
        sleep 5
    done

    local remote_path
    remote_path=$(json_get "remote_path")
    local local_path
    local_path=$(json_get "local_path")
    local log_file
    log_file=$(json_get "log_file")

    log "Remote: $remote_path"
    log "Lokaal: $local_path"

    # Maak de doelmap aan als die nog niet bestaat
    mkdir -p "$local_path"

    # Voer rclone sync uit
    # --drive-acknowledge-abuse: download bestanden ook als Google ze als misbruik markeert
    # --transfers 2: max 2 gelijktijdige overdrachten (Kobo is traag)
    # --low-level-retries 3: herstel bij tijdelijke fouten
    log "Starten rclone sync..."
    "$RCLONE" sync \
        "$remote_path" \
        "$local_path" \
        --config "$RCLONE_CONF" \
        --transfers 2 \
        --low-level-retries 3 \
        --retries 3 \
        --drive-acknowledge-abuse \
        --include "*.epub" \
        --include "*.pdf" \
        --include "*.mobi" \
        --include "*.cbz" \
        --include "*.cbr" \
        --log-file "$log_file" \
        --log-level INFO \
        2>&1

    local exit_code=$?

    if [ $exit_code -eq 0 ]; then
        log "Sync succesvol afgerond."
        # Trigger Kobo library refresh via nickel D-Bus (als beschikbaar)
        dbus-send --system /application com.github.shermp.nickeldbus.pfmDoneProcessing 2>/dev/null || true
    else
        log "Sync mislukt met exitcode $exit_code. Controleer het logbestand."
    fi

    log "=== Sync beeindigd ==="
    exit $exit_code
}

main "$@"
