#!/usr/bin/env python3
"""
Kobo Aura - Google Drive Sync Setup Wizard
Draai dit script op je PC terwijl de Kobo via USB is aangesloten.
"""

import os
import sys
import subprocess
import shutil
import platform
import urllib.request
import tarfile
import zipfile
import json
import tempfile
from pathlib import Path

RCLONE_VERSION = "v1.68.2"
RCLONE_ARM_URL = f"https://github.com/rclone/rclone/releases/download/{RCLONE_VERSION}/rclone-{RCLONE_VERSION}-linux-arm-v7.zip"
RCLONE_ARM_BINARY = "rclone"

KOBO_SYNC_DIR = ".adds/kobo-gdrive-sync"
KOBO_BOOKS_DIR = "Books"


def print_header():
    print("=" * 60)
    print("  Kobo Aura <-> Google Drive Sync - Setup Wizard")
    print("=" * 60)
    print()


def find_kobo_mountpoint():
    """Zoek de gemounte Kobo op."""
    # Linux: kijk in /media of /run/media
    search_roots = ["/media", "/run/media", "/mnt"]
    for root in search_roots:
        root_path = Path(root)
        if not root_path.exists():
            continue
        for path in root_path.rglob("KOBOeReader"):
            if path.is_dir():
                return path
        # Soms heet de mount anders, check op .kobo directory
        for path in root_path.rglob(".kobo"):
            if path.is_dir():
                return path.parent

    # macOS
    if platform.system() == "Darwin":
        volumes = Path("/Volumes")
        for path in volumes.iterdir():
            if "kobo" in path.name.lower() or (path / ".kobo").exists():
                return path

    return None


def download_rclone(dest_dir: Path):
    """Download rclone ARM binary voor de Kobo."""
    print(f"  Downloaden rclone {RCLONE_VERSION} voor ARM...")
    zip_path = dest_dir / "rclone-arm.zip"

    def report_progress(count, block_size, total_size):
        percent = int(count * block_size * 100 / total_size)
        print(f"\r  Voortgang: {min(percent, 100)}%", end="", flush=True)

    urllib.request.urlretrieve(RCLONE_ARM_URL, zip_path, reporthook=report_progress)
    print()

    print("  Uitpakken...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.namelist():
            if member.endswith("/rclone") and "__MACOSX" not in member:
                # Extraheer alleen de binary
                source = zf.open(member)
                target_path = dest_dir / RCLONE_ARM_BINARY
                with open(target_path, "wb") as f:
                    f.write(source.read())
                break

    zip_path.unlink()
    return dest_dir / RCLONE_ARM_BINARY


def configure_google_drive(rclone_local: str, config_path: Path):
    """
    Laat de gebruiker Google Drive configureren via rclone op de PC.
    De gegenereerde config (met OAuth token) kopiëren we daarna naar de Kobo.
    """
    print()
    print("  We configureren nu Google Drive via rclone op je PC.")
    print("  Je browser opent straks automatisch voor de Google login.")
    print()
    print("  Volg deze stappen in de rclone configuratie:")
    print("    1. Kies 'n' (New remote)")
    print("    2. Naam: 'gdrive' (of een andere naam, maar onthoud hem)")
    print("    3. Storage type: zoek naar 'Google Drive' en voer het nummer in")
    print("    4. client_id en client_secret: laat leeg (druk Enter)")
    print("    5. scope: kies 1 (Full access)")
    print("    6. root_folder_id: laat leeg (druk Enter)")
    print("    7. service_account_file: laat leeg (druk Enter)")
    print("    8. Edit advanced config: n")
    print("    9. Use auto config: y  <- browser opent!")
    print("   10. Configure as Shared Drive: n")
    print("   11. Keep this remote: y")
    print("   12. Quit config: q")
    print()
    input("  Druk Enter als je klaar bent om de configuratie te starten...")

    env = os.environ.copy()
    env["RCLONE_CONFIG"] = str(config_path)

    result = subprocess.run(
        [rclone_local, "config", "--config", str(config_path)],
        env=env,
    )

    if result.returncode != 0:
        print("  Fout bij configuratie. Probeer opnieuw.")
        sys.exit(1)

    # Lees de remote naam uit de config
    if not config_path.exists():
        print("  Geen config bestand gevonden na configuratie.")
        sys.exit(1)

    with open(config_path) as f:
        content = f.read()

    # Haal remote namen op (regels tussen [])
    remotes = []
    for line in content.splitlines():
        if line.startswith("[") and line.endswith("]"):
            remotes.append(line[1:-1])

    if not remotes:
        print("  Geen remotes gevonden in config. Setup mislukt.")
        sys.exit(1)

    print(f"\n  Geconfigureerde remotes: {', '.join(remotes)}")
    return remotes[0]


def get_drive_folder(rclone_local: str, config_path: Path, remote_name: str) -> str:
    """Vraag de gebruiker welke Google Drive map gesynchroniseerd moet worden."""
    print()
    print("  Welke Google Drive map wil je synchroniseren naar je Kobo?")
    print("  (Laat leeg voor de root van je Google Drive)")
    print()

    # Toon de beschikbare mappen in de root
    print("  Mappen in je Google Drive:")
    try:
        result = subprocess.run(
            [rclone_local, "lsd", f"{remote_name}:", "--config", str(config_path)],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            for line in result.stdout.splitlines():
                parts = line.split()
                if parts:
                    print(f"    - {parts[-1]}")
        else:
            print("    (kon mappen niet ophalen)")
    except Exception:
        print("    (kon mappen niet ophalen)")

    print()
    folder = input("  Mapnaam (leeg = root): ").strip()
    return folder


def deploy_to_kobo(kobo_path: Path, rclone_binary: Path, rclone_config: Path,
                   remote_name: str, drive_folder: str):
    """Zet alle bestanden op de Kobo."""
    sync_dir = kobo_path / KOBO_SYNC_DIR
    sync_dir.mkdir(parents=True, exist_ok=True)

    books_dir = kobo_path / KOBO_BOOKS_DIR
    books_dir.mkdir(exist_ok=True)

    print(f"  Kopieer rclone binary naar {sync_dir}...")
    dest_binary = sync_dir / "rclone"
    shutil.copy2(rclone_binary, dest_binary)

    print("  Kopieer rclone config...")
    shutil.copy2(rclone_config, sync_dir / "rclone.conf")

    # Sla sync-instellingen op
    drive_path = f"{remote_name}:{drive_folder}" if drive_folder else f"{remote_name}:"
    config = {
        "remote_path": drive_path,
        "local_path": f"/mnt/onboard/{KOBO_BOOKS_DIR}",
        "log_file": f"/mnt/onboard/{KOBO_SYNC_DIR}/sync.log",
        "max_log_size_kb": 512,
    }
    with open(sync_dir / "config.json", "w") as f:
        json.dump(config, f, indent=2)

    print("  Kopieer sync scripts...")
    scripts_src = Path(__file__).parent.parent / "kobo"
    for script in ["sync.sh", "wifi-hook.sh", "install.sh"]:
        src = scripts_src / script
        if src.exists():
            shutil.copy2(src, sync_dir / script)
        else:
            print(f"  Waarschuwing: {script} niet gevonden in kobo/ map")

    print()
    print("  Bestanden op Kobo:")
    for f in sorted(sync_dir.rglob("*")):
        if f.is_file():
            size = f.stat().st_size
            print(f"    {f.relative_to(kobo_path)} ({size:,} bytes)")


def main():
    print_header()

    # 1. Vind de Kobo
    print("[1/5] Kobo zoeken...")
    kobo_path = find_kobo_mountpoint()
    if not kobo_path:
        print()
        print("  Kobo niet gevonden! Zorg dat:")
        print("  - De Kobo via USB is aangesloten")
        print("  - Je 'Connect' kiest op het Kobo scherm")
        kobo_manual = input("\n  Of voer het pad handmatig in: ").strip()
        if kobo_manual:
            kobo_path = Path(kobo_manual)
        else:
            sys.exit(1)
    else:
        print(f"  Kobo gevonden op: {kobo_path}")

    # 2. Download rclone voor ARM
    print()
    print("[2/5] rclone voor ARM downloaden...")
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        rclone_binary = download_rclone(tmp_path)
        print(f"  rclone gedownload: {rclone_binary}")

        # We hebben ook een lokale rclone nodig voor de configuratie
        rclone_local = shutil.which("rclone")
        if not rclone_local:
            print()
            print("  'rclone' is niet geïnstalleerd op je PC.")
            print("  Installeer het via: https://rclone.org/install/")
            print("  Of via je package manager: sudo apt install rclone")
            sys.exit(1)
        print(f"  Lokale rclone gevonden: {rclone_local}")

        # 3. Configureer Google Drive
        print()
        print("[3/5] Google Drive configureren...")
        config_path = tmp_path / "rclone.conf"
        remote_name = configure_google_drive(rclone_local, config_path)

        # 4. Kies de te synchroniseren map
        print()
        print("[4/5] Synchronisatiemap kiezen...")
        drive_folder = get_drive_folder(rclone_local, config_path, remote_name)

        # 5. Deploy naar Kobo
        print()
        print("[5/5] Bestanden naar Kobo kopiëren...")
        deploy_to_kobo(kobo_path, rclone_binary, config_path, remote_name, drive_folder)

    print()
    print("=" * 60)
    print("  Setup voltooid!")
    print()
    print("  Volgende stap: voer het install script uit op de Kobo.")
    print("  Verbind via SSH (als je dat hebt) en draai:")
    print(f"    sh /mnt/onboard/{KOBO_SYNC_DIR}/install.sh")
    print()
    print("  Na installatie synct de Kobo automatisch bij WiFi verbinding.")
    print("=" * 60)


if __name__ == "__main__":
    main()
