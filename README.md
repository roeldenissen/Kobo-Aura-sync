# Kobo Aura ↔ Google Drive Sync

Automatische boekenynchronisatie tussen een Kobo Aura e-reader en Google Drive.
De Kobo synct automatisch zodra hij verbinding maakt met WiFi.

## Hoe het werkt

```
Google Drive (map naar keuze)
        ↕  rclone sync (via WiFi)
Kobo Aura /mnt/onboard/Books/
```

1. **Eenmalige setup op je PC** — configureert Google Drive OAuth en zet alles op de Kobo
2. **WiFi hook op de Kobo** — triggert automatisch `sync.sh` zodra een IP-adres wordt toegewezen
3. **rclone** — doet het zware werk: efficiënte delta-sync met Google Drive

## Vereisten

### Op je PC (voor setup)
- Python 3.8+
- `rclone` geïnstalleerd (`sudo apt install rclone` of [rclone.org](https://rclone.org/install/))

### Op de Kobo
- WiFi (ingebouwd in de Kobo Aura)
- SSH toegang (voor installatie van de WiFi hook)
  - Activeer via: [NiLuJe's kobo-stuff](https://www.mobileread.com/forums/showthread.php?t=254214)

## Installatie

### Stap 1 — PC Setup

Sluit de Kobo aan via USB en kies "Connect" op het scherm.

```bash
cd setup/
python3 setup.py
```

De wizard:
1. Zoekt de gemounte Kobo automatisch
2. Download de rclone ARM-binary voor de Kobo
3. Opent je browser voor Google Drive authenticatie
4. Vraagt welke Google Drive map gesynchroniseerd moet worden
5. Kopieert alles naar de Kobo

### Stap 2 — Kobo Installatie

Verbind via SSH met de Kobo en draai:

```bash
sh /mnt/onboard/.adds/kobo-gdrive-sync/install.sh
```

Dit installeert de WiFi hook zodat sync automatisch start bij elke WiFi-verbinding.

### Klaar!

Ontkoppel de Kobo van USB, verbind met WiFi, en de boeken worden automatisch gesynchroniseerd.

## Handmatig syncen

Via SSH:
```bash
sh /mnt/onboard/.adds/kobo-gdrive-sync/sync.sh
```

## Bestandsstructuur op de Kobo

```
/mnt/onboard/
├── Books/                          ← gesynchroniseerde boeken
└── .adds/
    └── kobo-gdrive-sync/
        ├── rclone                  ← rclone ARM binary
        ├── rclone.conf             ← rclone config met OAuth token
        ├── config.json             ← sync instellingen
        ├── sync.sh                 ← sync script
        ├── wifi-hook.sh            ← WiFi trigger
        ├── install.sh              ← installatiescript
        └── sync.log                ← logbestand
```

## Gesynchroniseerde bestandstypen

- `.epub`
- `.pdf`
- `.mobi`
- `.cbz` / `.cbr`

## Beveiliging

- `rclone.conf` bevat je Google OAuth token — staat in `.gitignore` en wordt nooit gecommit
- De token geeft alleen toegang tot Google Drive (niet tot andere Google-diensten)
- Je kunt toegang intrekken via [Google Account Beveiligingsinstellingen](https://myaccount.google.com/permissions)

## Problemen oplossen

**Sync start niet automatisch**
- Controleer of de hook geïnstalleerd is: `ls /etc/udhcpc/bound.d/`
- Draai handmatig: `sh /mnt/onboard/.adds/kobo-gdrive-sync/sync.sh`

**rclone geeft een authenticatiefout**
- Het OAuth token kan verlopen zijn. Draai `setup.py` opnieuw.

**Boeken verschijnen niet in de Kobo bibliotheek**
- De Kobo herindexeert de bibliotheek na elke sync automatisch via NickelDBus.
- Als dat niet werkt: herstart de Kobo.

**Logbestand bekijken**
```bash
cat /mnt/onboard/.adds/kobo-gdrive-sync/sync.log
```
