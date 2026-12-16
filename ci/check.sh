#!/usr/bin/env bash
# Run from a disposable copy to avoid touching family profiles or the release manifests.
set -euo pipefail
cd "$(dirname "$0")/.."
sha256sum --quiet -c KIT-SHA256SUMS
bash -n preflight.sh
root=$(mktemp -d "$PWD/.check-XXXXXXXX")
trap 'rm -rf -- "$root"' EXIT
python3 - "$root" <<'PY'
from pathlib import Path
import sys, shutil
for row in Path('KIT-SHA256SUMS').read_text().splitlines():
    f=Path(row.split('  ',1)[1])
    if f.is_absolute() or '..' in f.parts or f.is_symlink(): raise SystemExit('unexpected path')
    dest=Path(sys.argv[1])/f
    dest.parent.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(f,dest)
PY
cd "$root/EduLoop"
unset EDU_ENV EDU_HOME PUBLIC_ORIGIN REVIEW_POLICY PARENT_PASSWORD STUDENT_PASSWORD COOKIE_SECURE
for role in REVIEW ENGLISH VOICE; do
  for field in MODEL URL KEY COST RETENTION; do unset "${role}_${field}"; done
done
python3 deploy.py verify
python3 verify_pack.py content/xuchang.json content/previous.json
node --check static/app.js
node --check static/tools.js
node tests/voice.js
python3 ../../ci/voice_check_test.py
node tests/reconnect.js
node ../../ci/login.js
python3 -m unittest discover -s tests
python3 ../../ci/text_only.py -v
python3 smoke.py
python3 resilience.py
