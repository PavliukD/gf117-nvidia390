#!/usr/bin/python3
"""Fail closed on private identifiers and credentials; never print matched values."""
import argparse,hashlib,json,os,pwd,re,socket,subprocess
from pathlib import Path
PATTERNS={
 'private-key':rb'-----BEGIN (?:OPENSSH |RSA |EC |DSA )?PRIVATE KEY-----',
 'github-token':rb'gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}',
 'cloud-key':rb'AKIA[0-9A-Z]{16}',
 'private-home-path':rb'/(?:home|media)/[A-Za-z0-9_.-]+/',
 'private-ipv4':rb'\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3})\b',
 'machine-uuid':rb'\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b',
}
def audit(root):
 findings=[];count=0
 identity=[str(Path.home()).encode(),socket.gethostname().encode()]
 for p in [Path('/etc/machine-id')]:
  if p.exists():identity.append(p.read_bytes().strip())
 try:
  email=subprocess.check_output(['git','config','--global','user.email'],stderr=subprocess.DEVNULL).strip()
  if email:identity.append(email)
 except subprocess.CalledProcessError:pass
 username=pwd.getpwuid(os.getuid()).pw_name
 if username not in ['root','runner','builder','build'] and len(username)>2:identity.append(('/'+username+'/').encode())
 for folder,dirs,files in os.walk(root):
  dirs[:]=sorted(d for d in dirs if d not in ['.git','.build','dist','__pycache__'])
  for name in sorted(files):
   p=Path(folder)/name;rel=str(p.relative_to(root))
   if p.is_symlink():
    target=os.readlink(p)
    if target.startswith('/') or '..' in Path(target).parts:findings.append({'path':rel,'category':'escaping-symlink'})
    continue
   b=p.read_bytes();count+=1
   if any(x and len(x)>5 and x in b for x in identity):findings.append({'path':rel,'category':'local-identity'})
   # Vendor binaries are pinned separately. Private local identifiers are still checked above.
   binary=b'\0' in b[:8192]
   for category,pattern in PATTERNS.items():
    if binary and category in ['machine-uuid','private-home-path','private-ipv4']:continue
    if re.search(pattern,b):findings.append({'path':rel,'category':category})
 print(json.dumps({'scanned_files':count,'passed':not findings,'findings':findings},indent=2))
 return not findings
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);a=p.parse_args();raise SystemExit(0 if audit(a.directory.resolve()) else 1)
