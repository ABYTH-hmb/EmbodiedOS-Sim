"""Validate the Markdown's local evidence pointers and shell examples without running the examples."""
import hashlib,json,re,subprocess
from pathlib import Path
doc=next(Path("experiments/d2-history/实验记录").glob("D2_StarryOS*.md"))
body=doc.read_text();assert not re.search(r"sk-[A-Za-z0-9]{16,}",body)
links=re.findall(r"\]\((<[^>]+>|[^)\s]+)\)",body)
missing=[]
for dest in links:
    dest=dest.strip("<>").split("#",1)[0]
    if not dest or dest.startswith(("http:","https:")):continue
    if not (doc.parent/dest).exists():missing.append(dest)
if missing:raise SystemExit("Missing evidence: "+repr(missing))
blocks=re.findall(r"```bash\n(.*?)\n```",body,re.S)
for cmd in blocks:subprocess.run(["bash","-n"],input=cmd,text=True,check=True)
print(len(links),"valid links,",len(blocks),"valid bash blocks, SHA256",hashlib.sha256(doc.read_bytes()).hexdigest())
