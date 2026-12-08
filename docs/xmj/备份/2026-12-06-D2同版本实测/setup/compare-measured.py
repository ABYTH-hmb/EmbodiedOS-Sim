import json,shutil,sys
from pathlib import Path
b=Path(sys.argv[1])
first=b/'starry/D2-main-5a306d97'
base=b/'linux/L0-014'
candidate=b/'comparison/measured-starry'
candidate.mkdir(parents=True,exist_ok=True)
manifest={}
for c in ('exp_a','exp_b','exp_c','exp_d','exp_e','exp_f'):
 choices=[first/c/'result.json',b/'starry'/f'D2-recovery-{c}'/c/'result.json']
 selected=next((x for x in choices if x.is_file()),None)
 manifest[c]={"linux":str((base/c/'result.json').relative_to(b)) if (base/c/'result.json').is_file() else None,"starry":str(selected.relative_to(b)) if selected else None}
 if selected:
  out=candidate/c/'result.json'
  out.parent.mkdir(exist_ok=True)
  shutil.copy2(selected,out)
(b/'comparison/input-files.json').write_text(json.dumps(manifest,indent=2))
