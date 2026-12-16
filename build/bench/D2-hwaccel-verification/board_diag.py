from pathlib import Path as P
import socket,time,secrets,re,sys
root=P('/tmp/eos-stock014-board');n="BB"+secrets.token_hex(3);cmd=sys.argv[1]
with socket.socket(socket.AF_UNIX) as s:
 s.settimeout(2);s.connect(str(root/('console-'+sys.argv[2])));s.sendall(("\n"+cmd+"; echo "+n+"\n").encode());r=b"";deadline=time.monotonic()+6
 while time.monotonic()<deadline:
  try:r+=s.recv(65536)
  except socket.timeout:continue
  if n.encode() in r.splitlines():break
for l in r.decode(errors='replace').splitlines():
 if not re.search(r'passw|token|api.key|credent|sk-[a-zA-Z0-9]|authorization',l,re.I):print(l[:440])