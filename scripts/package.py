#!/usr/bin/python3
"""Build an offline Debian package from explicitly pinned private driver files."""
import argparse,hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VERSION='390.157+gf117.1'
KERNEL='6.14.0-37-generic'
MODULES=['nvidia','nvidia-modeset','nvidia-uvm','nvidia-drm','gf117_fan_telemetry']
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def alloc_sections(p):
 data=p.read_bytes();result={}
 for line in subprocess.check_output(['readelf','-SW',str(p)],text=True).splitlines():
  m=re.match(r'\s*\[\s*\d+\]\s+(\S+)\s+(\S+)\s+[0-9a-fA-F]+\s+([0-9a-fA-F]+)\s+([0-9a-fA-F]+)\s+[0-9a-fA-F]+\s+(\S+)',line)
  if m and 'A' in m[5]:
   offset,size=int(m[3],16),int(m[4],16);result[m[1]]={'size':size,'type':m[2],'sha256':hashlib.sha256(data[offset:offset+size]).hexdigest() if m[2]!='NOBITS' else None}
 if '.text' not in result:raise RuntimeError('No loadable code found')
 return result

def build(payload,output):
 os.umask(0o022)
 spec=json.loads((ROOT/'packaging/vendor-files.json').read_text());output.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='gf117-package-') as tmp:
  stage=Path(tmp)/'root';base=stage/'opt/gf117-nvidia390';base.mkdir(parents=True)
  for rel,item in spec['files'].items():
   src=payload/rel
   if sha(src)!=item['sha256']:raise RuntimeError('Unpinned vendor file: '+rel)
   dst=base/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst);dst.chmod(0o644)
  for rel,target in spec['symlinks'].items():
   if '/' in target or target in ['.','..']:raise RuntimeError('Unsafe symlink')
   (base/rel).symlink_to(target)
  comparison={}
  for name in MODULES:
   src=payload/'modules'/(name+'.ko');dst=base/'modules'/(name+'.ko');dst.parent.mkdir(exist_ok=True)
   if subprocess.check_output(['modinfo','-F','vermagic',str(src)],text=True).split()[0]!=KERNEL:raise RuntimeError('Wrong module vermagic')
   subprocess.run(['objcopy','--strip-debug',str(src),str(dst)],check=True)
   if alloc_sections(src)!=alloc_sections(dst):raise RuntimeError('Stripping changed loaded module contents')
   comparison[name]={'original_sha256':sha(src),'packaged_sha256':sha(dst),'allocated_sections_identical':True,'srcversion':subprocess.check_output(['modinfo','-F','srcversion',str(dst)],text=True).strip()}
  for name in ['Xorg-wrapper','lightdm-wrapper','display-setup','prepare-devices','prepare-fan','xorg.conf','lightdm.conf','10_nvidia.json']:
   dest=base/('bin/'+name if name in ['Xorg-wrapper','lightdm-wrapper','display-setup','prepare-devices','prepare-fan'] else name);dest.parent.mkdir(exist_ok=True);shutil.copyfile(ROOT/'config'/name,dest)
  shutil.copyfile(ROOT/'src/thermal-guard.py',base/'bin/thermal-guard.py')
  for src,name,libs in [('cuda-probe.c','stock-cuda-probe',['-ldl']),('glx-probe.c','stock-glx-probe',['-lGL','-lX11'])]:
   subprocess.run(['cc','-O2','-Wall','-ffile-prefix-map='+str(ROOT)+'=/usr/src/gf117',str(ROOT/'src/probes'/src),'-o',str(base/'bin'/name)]+libs,check=True)
  for p in (base/'bin').iterdir():p.chmod(0o755)
  shared=stage/'usr/share/gf117-nvidia390';shutil.copytree(ROOT/'config',shared/'config');shutil.copytree(ROOT/'LICENSES',shared/'LICENSES');shutil.copytree(ROOT/'docs',shared/'docs');shutil.copyfile(ROOT/'README.md',shared/'README.md')
  sources=shared/'source';sources.mkdir()
  for name in ['src','patches','scripts','packaging','tests']:
   shutil.copytree(ROOT/name,sources/name,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.o','*.ko'))
  for name in ['LICENSE','THIRD_PARTY.md','upstream.json']:
   shutil.copyfile(ROOT/name,sources/name)
  doc=stage/'usr/share/doc/gf117-nvidia390';doc.mkdir(parents=True)
  shutil.copyfile(ROOT/'LICENSES/NVIDIA-390.157.txt',doc/'copyright')
  units=stage/'usr/lib/systemd/system';units.mkdir(parents=True)
  for name in ['gf117-desktop-prepare.service','gf117-thermal.service']:shutil.copyfile(ROOT/'config'/name,units/name)
  cli=stage/'usr/sbin/gf117-driver';cli.parent.mkdir(parents=True);shutil.copyfile(ROOT/'scripts/driver.py',cli);cli.chmod(0o755)
  for name in ['nvidia-smi','nvidia-settings']:
   p=stage/'usr/bin'/('gf117-'+name);p.parent.mkdir(parents=True,exist_ok=True);p.write_text('#!/bin/sh\nexport LD_LIBRARY_PATH=/opt/gf117-nvidia390/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}\nexec /opt/gf117-nvidia390/bin/'+name+' "$@"\n');p.chmod(0o755)
  guard=base/'bin/thermal-guard.py';guard.write_text(guard.read_text().replace('/usr/local/bin/nvidia-smi','/usr/bin/gf117-nvidia-smi'))
  release={'version':VERSION,'kernel_release':KERNEL,'pci_id':'10de:1140','subsystem_id':'1025:0821','thermal_policy_C':{'fan_factory_max':85,'work_limit':95,'strong_work_limit':103,'hardware_emergency':104,'secondary_software_poweroff':110},'complete_gpu_pause':False,'modules':comparison,'privacy':'debug sections removed; loadable module sections unchanged; no machine initramfs or logs included'}
  (base/'packaged-release.json').write_text(json.dumps(release,indent=2)+'\n')
  control=stage/'DEBIAN';control.mkdir()
  size=sum(p.stat().st_size for p in stage.rglob('*') if p.is_file() and not p.is_symlink())//1024
  (control/'control').write_text(f'Package: gf117-nvidia390\nVersion: {VERSION}\nArchitecture: amd64\nMaintainer: GF117 Project <contributors@example.invalid>\nInstalled-Size: {size}\nSection: non-free/x11\nPriority: optional\nDepends: python3, kmod, initramfs-tools, grub-common, grub2-common, lightdm, xfce4-session, xserver-xorg-core, x11-xserver-utils, xauth, libgl1, libegl1, libx11-6, libxext6, libxnvctrl0, libgtk2.0-0t64 | libgtk2.0-0, mokutil, util-linux\nDescription: Exact-board GF117 NVIDIA390 private driver and thermal policy\n Kernel6.14.0-37-generic, Acer E1-772G only. Run gf117-driver configure\n explicitly; installing does not change default boot or enable autologin.\n')
  shutil.copyfile(ROOT/'packaging/preinst',control/'preinst');shutil.copyfile(ROOT/'packaging/prerm',control/'prerm');(control/'preinst').chmod(0o755);(control/'prerm').chmod(0o755)
  # Service environments may inherit0077: normalize the entire archive explicitly.
  for p in stage.rglob('*'):
   if p.is_symlink():continue
   p.chmod(0o755 if p.is_dir() or p.stat().st_mode&0o111 else 0o644)
  manifest=[]
  for p in sorted(stage.rglob('*')):
   if p.is_file() and not p.is_symlink() and 'DEBIAN' not in p.relative_to(stage).parts:manifest.append(sha(p)+'  /'+str(p.relative_to(stage)))
  (shared/'payload.sha256').write_text('\n'.join(manifest)+'\n')
  # Audit the entire expanded package, including binaries, before archive creation.
  subprocess.run(['python3',str(ROOT/'scripts/privacy_audit.py'),str(stage)],check=True)
  dest=output/f'gf117-nvidia390_{VERSION}_amd64.deb'
  subprocess.run(['dpkg-deb','--root-owner-group','--threads-max=2','-Zxz','-z3','--build',str(stage),str(dest)],check=True,env=dict(os.environ,SOURCE_DATE_EPOCH='1796256000',XZ_DEFAULTS='-T2'))
  (output/(dest.name+'.sha256')).write_text(sha(dest)+'  '+dest.name+'\n')
  (output/'module-equivalence.json').write_text(json.dumps(comparison,indent=2)+'\n')
  print('Built '+str(dest))
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--payload',type=Path,required=True);p.add_argument('--output',type=Path,default=ROOT/'dist');a=p.parse_args();build(a.payload.resolve(),a.output.resolve())
