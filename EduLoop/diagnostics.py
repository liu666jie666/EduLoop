"""Parent-only diagnostics. Never expose host directories, prompts or secrets."""
import os,sqlite3,subprocess,shutil
from storage import HOME
from functools import lru_cache

@lru_cache(maxsize=1)
def languages():
    try:
        r=subprocess.run(['tesseract','--list-langs'],capture_output=True,timeout=4,check=True)
        return r.stdout.decode().strip().splitlines()[1:]
    except (OSError,subprocess.SubprocessError):return []

def health(db):
    loaded=languages()
    required=os.getenv('OCR_LANG','chi_sim+eng').split('+')
    backups=sorted(HOME.glob('*.snapshot'))
    return dict(release='1.0.0-rc.1',sqlite=sqlite3.sqlite_version,languages=loaded,requested=required,
                missing=[x for x in required if x not in loaded],freeMB=shutil.disk_usage(HOME).free//1048576,
                snapshots=len(backups),last=backups[-1].stem if backups else None,
                secure=os.getenv('COOKIE_SECURE','1')=='1',
                records=dict(db.execute("SELECT kind,count(*) FROM objects WHERE kind IN ('event','paper','audit','inbox','variant') GROUP BY kind")))
