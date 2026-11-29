"""Back up existing BMO data before opening the v0.4.0 stores."""
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil


def prepare_upgrade_backup(home: Path) -> Path | None:
    marker = home / 'config' / 'nanobot-v0.4.0-migration.json'
    if marker.exists():
        return None
    home.mkdir(parents=True, exist_ok=True)
    existing = [p for p in home.iterdir() if p.name != 'backups']
    backup = None
    if existing:
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup = home / 'backups' / ('before-nanobot-v0.4.0-' + stamp)
        backup.mkdir(parents=True)
        for source in existing:
            target = backup / source.name
            if source.is_dir():
                shutil.copytree(source, target, symlinks=True)
            else:
                shutil.copy2(source, target)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(json.dumps({'version': '0.4.0', 'backup': str(backup) if backup else None,
                                  'status': 'backup-complete'}, indent=2), encoding='utf-8')
    return backup
