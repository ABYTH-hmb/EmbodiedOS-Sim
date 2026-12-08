import json,re
from pathlib import Path

root=Path.home()/'EmbodiedOS/d2-matched-20261206'
archive=Path('/mnt/e/EmbodiedOS/华东/备份/2026-12-06-D2同版本实测')
secrets=[]
linux=root/'linux/configs/secrets.json'
if linux.exists():
 secrets += [v for v in json.loads(linux.read_text()).values() if isinstance(v,str) and len(v)>5]
guest=root/'g-live/admin-password'
if guest.is_file():
 secrets.append(guest.read_text().strip())

def copy_logs(files, dest):
 dest.mkdir(parents=True, exist_ok=True)
 for f in files:
  if not f.is_file() or f.is_symlink():
   continue
  data=f.read_text(errors='replace')
  for secret in secrets:
   if secret:
    data=data.replace(secret,'[REDACTED]')
  data=re.sub(r'(?i)(\bbearer\s+)[A-Za-z0-9_.\-]+',r'\1[REDACTED]',data)
  (dest/f.name).write_text(data)

copy_logs((root/'linux/logs').glob('*.log'),archive/'linux/platform')
for console in (root/'linux/robots').glob('*/*/run/supervisor.log'):
 dest=archive/'linux/platform'/console.parent.parent.name
 copy_logs([console,*console.parent.parent.glob('ability-framework/log/process.log')],dest)
copy_logs([root/'g-live/run'/f for f in ('serial.log','loader.log')],archive/'starry/platform')
