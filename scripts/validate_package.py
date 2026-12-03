#!/usr/bin/python3
"""Validate archive ownership, permissions, contents and privacy without installing."""
import argparse,hashlib,json,subprocess,tarfile,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check_member(member):
 path=Path(member.name)
 if path.is_absolute() or '..' in path.parts:raise RuntimeError('Unsafe archive path')
 if member.uid!=0 or member.gid!=0 or member.uname!='root' or member.gname!='root':raise RuntimeError('Non-normalized archive ownership')
 if not member.issym() and member.mode&0o7022:raise RuntimeError('Unsafe archive permissions')
 if member.isdir() and member.mode&0o555!=0o555:raise RuntimeError('Unreadable archive directory')
 if member.isfile() and member.mode&0o444!=0o444:raise RuntimeError('Unreadable archive file')
 if member.issym() and (Path(member.linkname).is_absolute() or '..' in Path(member.linkname).parts):raise RuntimeError('Escaping archive symlink')
 if not (member.isdir() or member.isfile() or member.issym()):raise RuntimeError('Unexpected archive member type')
def validate(package):
 tar=subprocess.Popen(['dpkg-deb','--fsys-tarfile',str(package)],stdout=subprocess.PIPE)
 count=0
 try:
  with tarfile.open(fileobj=tar.stdout,mode='r|') as archive:
   for member in archive:
    check_member(member)
    count+=1
  if tar.wait(timeout=120):raise RuntimeError('Could not inspect archive')
 finally:
  tar.stdout.close()
  if tar.poll() is None:tar.terminate();tar.wait(timeout=10)
 with tempfile.TemporaryDirectory(prefix='gf117-validate-') as tmp:
  dest=Path(tmp);subprocess.run(['dpkg-deb','-x',str(package),str(dest)],check=True)
  manifest=dest/'usr/share/gf117-nvidia390/payload.sha256';checked=set()
  for line in manifest.read_text().splitlines():
   digest,name=line.split('  ',1);relative=Path(name.lstrip('/'))
   if '..' in relative.parts:raise RuntimeError('Unsafe manifest entry')
   if sha(dest/relative)!=digest:raise RuntimeError('Payload checksum mismatch')
   checked.add(str(relative))
  actual={str(p.relative_to(dest)) for p in dest.rglob('*') if p.is_file() and not p.is_symlink()}
  if actual!=checked|{str(manifest.relative_to(dest))}:raise RuntimeError('Unlisted payload file')
  result=subprocess.run(['python3',str(ROOT/'scripts/privacy_audit.py'),str(dest)],capture_output=True,text=True,check=True)
  privacy=json.loads(result.stdout)
  subprocess.run(['python3',str(dest/'opt/gf117-nvidia390/bin/thermal-guard.py'),'--self-test'],capture_output=True,check=True)
  release=json.loads((dest/'opt/gf117-nvidia390/packaged-release.json').read_text())
  for name,info in release['modules'].items():
   p=dest/'opt/gf117-nvidia390/modules'/(name+'.ko')
   if sha(p)!=info['packaged_sha256'] or not info['allocated_sections_identical']:raise RuntimeError('Module checksum/equivalence mismatch')
  return {'passed':True,'package':package.name,'sha256':sha(package),'archive_members':count,'payload_files_verified':len(checked),'ownership_root_root':True,'publicly_readable_payload':True,'privacy_scan':privacy,'module_allocated_sections_preserved':True,'guardian_selftest':True,'host_installation_modified':False,'clean_machine_hardware_install_tested':False}
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('package',type=Path);p.add_argument('--report',type=Path);a=p.parse_args();r=validate(a.package.resolve());text=json.dumps(r,indent=2)+'\n'
 if a.report:a.report.write_text(text)
 print(text)
