#!/usr/bin/python3
"""Explicit, reversible activation of the private, exact-board driver package."""
import argparse,hashlib,json,os,re,shutil,subprocess,tempfile
from pathlib import Path
BASE=Path('/opt/gf117-nvidia390')
DATA=Path('/usr/share/gf117-nvidia390')
STATE=Path('/var/lib/gf117-package')
KERNEL='6.14.0-37-generic'
BEGIN='# BEGIN GF117 PACKAGE\n'
END='# END GF117 PACKAGE\n'
def command(args):return subprocess.check_output(args,text=True).strip()
def hardware_ok(sys=Path('/sys')):
 try:
  if (sys/'class/dmi/id/sys_vendor').read_text().strip()!='Acer' or (sys/'class/dmi/id/product_name').read_text().strip()!='Aspire E1-772G':return False
  for d in (sys/'bus/pci/devices').iterdir():
   if all((d/k).read_text().strip()==v for k,v in {'vendor':'0x10de','device':'0x1140','subsystem_vendor':'0x1025','subsystem_device':'0x0821'}.items()):return True
 except OSError:return False
 return False

def preflight():
 if not hardware_ok():raise RuntimeError('Unsupported board: requires Acer Aspire E1-772G, PCI10de:1140 subsystem1025:0821')
 if not Path('/boot/vmlinuz-'+KERNEL).is_file() or not Path('/lib/modules/'+KERNEL).is_dir():raise RuntimeError('Install the exact supported kernel '+KERNEL+' first')
 if Path('/sys/firmware/efi').exists():
  if shutil.which('mokutil') is None or 'SecureBoot disabled' not in command(['mokutil','--sb-state']):raise RuntimeError('Secure Boot must be disabled; module signing is not implemented')
 for name in ['nvidia','nvidia-modeset','nvidia-uvm','nvidia-drm','gf117_fan_telemetry']:
  if command(['modinfo','-F','vermagic',str(BASE/'modules'/(name+'.ko'))]).split()[0]!=KERNEL:raise RuntimeError('Module kernel mismatch: '+name)
 if Path('/etc/systemd/system/display-manager.service').resolve().name!='lightdm.service':raise RuntimeError('LightDM must be the selected system display manager')
 source=command(['findmnt','-n','-o','SOURCE','/'])
 if not re.fullmatch(r'/dev/(?:sd[a-z]+[0-9]+|nvme[0-9]+n[0-9]+p[0-9]+|mmcblk[0-9]+p[0-9]+)',source):raise RuntimeError('Only a simple physical root partition is supported; LVM, RAID and encrypted roots are not supported')
 if not (BASE/'packaged-release.json').is_file():raise RuntimeError('Packaged payload missing; existing research installs are not migrated automatically')
 if command(['findmnt','-n','-o','FSTYPE','/'])!='ext4':raise RuntimeError('Only the tested ext4 root configuration is supported')

def validate_uuid(value):
 if not re.fullmatch(r'[0-9a-fA-F-]{8,64}',value):raise RuntimeError('Unsupported filesystem UUID')
 return value

def grub_entry(root_uuid,boot_uuid,kernel_path,initrd_path):
 validate_uuid(root_uuid);validate_uuid(boot_uuid)
 for p in [kernel_path,initrd_path]:
  if not re.fullmatch(r'/[A-Za-z0-9/_.-]+',p):raise RuntimeError('Unsafe GRUB path')
 return BEGIN+"menuentry 'GF117 NVIDIA390 packaged desktop' --id gf117-packaged {\n"+f'    search --no-floppy --fs-uuid --set=gfboot {boot_uuid}\n    linux ($gfboot){kernel_path} root=UUID={root_uuid} ro gf117.desktop=1 gf117.phase6=1 modprobe.blacklist=nouveau nouveau.modeset=0\n    initrd ($gfboot){initrd_path}\n'+ '}\n'+END

def status():
 print(json.dumps({'configured':(STATE/'configured.json').exists(),'running_packaged_mode':'gf117.phase6=1' in Path('/proc/cmdline').read_text(),'supported_hardware':hardware_ok(),'kernel_required':KERNEL},indent=2))

def configure():
 preflight()
 if (STATE/'configured.json').exists():raise RuntimeError('Already configured; use status or remove-config first')
 if STATE.exists():raise RuntimeError('Previous incomplete configuration exists; use remove-config before retry')
 image=Path('/boot/initrd.img-gf117-package-'+KERNEL)
 if image.exists():raise RuntimeError('Refusing to overwrite an existing initramfs')
 targets={Path('/etc/systemd/system/lightdm.service.d/90-gf117.conf'):'[Unit]\nWants=gf117-desktop-prepare.service\nAfter=gf117-desktop-prepare.service\n[Service]\nExecStart=\nExecStart=/opt/gf117-nvidia390/bin/lightdm-wrapper\n',Path('/etc/X11/Xsession.d/90gf117-nvidia'):(DATA/'config/90gf117-nvidia').read_text()}
 custom=Path('/boot/grub/custom.cfg');before=custom.read_text() if custom.exists() else ''
 if BEGIN in before:raise RuntimeError('Existing managed GRUB entry; refusing duplicate')
 root_uuid=validate_uuid(command(['findmnt','-n','-o','UUID','/']))
 boot_uuid=validate_uuid(command(['grub-probe','--target=fs_uuid','/boot']))
 kernel_path=command(['grub-mkrelpath','/boot/vmlinuz-'+KERNEL])
 initrd_path=str(Path(kernel_path).parent/image.name)
 targets[custom]=before.rstrip()+'\n\n'+grub_entry(root_uuid,boot_uuid,kernel_path,initrd_path)
 for p in targets:
  if p.is_symlink():raise RuntimeError('Refusing managed symlink: '+str(p))
 STATE.mkdir(mode=0o700,parents=True)
 changes=[]
 for i,(p,text) in enumerate(targets.items()):
  if p.is_symlink():raise RuntimeError('Refusing managed symlink: '+str(p))
  backup=STATE/('file-'+str(i))
  if p.exists():shutil.copy2(p,backup)
  changes.append({'path':str(p),'backup':backup.name if p.exists() else None,'mode':p.stat().st_mode&0o777 if p.exists() else None,'installed_sha256':hashlib.sha256(text.encode()).hexdigest()})
 record={'files':changes,'image':str(image),'image_created':False,'units_enabled':[]}
 journal=STATE/'configured.json';journal.write_text(json.dumps(record,indent=2)+'\n')
 try:
  record['image_created']=True;journal.write_text(json.dumps(record,indent=2)+'\n')
  with tempfile.TemporaryDirectory(prefix='gf117-initramfs-') as tmp:
   conf=Path(tmp)/'conf';shutil.copytree('/etc/initramfs-tools',conf)
   for sub,name in [('hooks','initramfs-hook'),('scripts/init-top','initramfs-start')]:
    d=conf/sub;d.mkdir(parents=True,exist_ok=True);shutil.copyfile(DATA/'config'/name,d/'gf117-package');(d/'gf117-package').chmod(0o755)
   subprocess.run(['mkinitramfs','-d',str(conf),'-o',str(image),KERNEL],check=True)
  record['image_created']=True;journal.write_text(json.dumps(record,indent=2)+'\n')
  for p,text in targets.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);p.chmod(0o644)
  subprocess.run(['grub-script-check',str(custom)],check=True)
  subprocess.run(['systemctl','daemon-reload'],check=True)
  for unit in ['gf117-desktop-prepare.service','gf117-thermal.service']:
   previously=subprocess.run(['systemctl','is-enabled','--quiet',unit]).returncode==0
   if not previously:
    record['units_enabled'].append(unit);journal.write_text(json.dumps(record,indent=2)+'\n');subprocess.run(['systemctl','enable',unit],check=True)
  subprocess.run(['update-grub'],check=True)
 except BaseException:
  print('Configuration incomplete; backups retained. Use gf117-driver remove-config from a fallback boot.');raise
 print('Configured. Default boot is unchanged. Select GF117 NVIDIA390 packaged desktop in GRUB. No automatic reboot or login enabled.')

def remove_config():
 if 'gf117.desktop=1' in Path('/proc/cmdline').read_text().split():raise RuntimeError('Boot the standard/fallback kernel before removing graphics configuration')
 journal=STATE/'configured.json'
 if not journal.exists():
  if STATE.exists():raise RuntimeError('Incomplete state without journal; inspect '+str(STATE))
  print('No package configuration to remove.');return
 record=json.loads(journal.read_text())
 for item in record['files']:
  p=Path(item['path'])
  if p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()!=item['installed_sha256']:
   backup=STATE/item['backup'] if item['backup'] else None
   if backup and backup.exists() and p.read_bytes()==backup.read_bytes():continue
   raise RuntimeError('File changed outside this installer; inspect before removal: '+str(p))
 for unit in record['units_enabled']:subprocess.run(['systemctl','disable','--now',unit],check=True)
 for item in record['files']:
  p=Path(item['path'])
  if item['backup']:shutil.copyfile(STATE/item['backup'],p);p.chmod(item['mode'])
  else:p.unlink(missing_ok=True)
 if record['image_created']:Path(record['image']).unlink(missing_ok=True)
 subprocess.run(['systemctl','daemon-reload'],check=True);subprocess.run(['update-grub'],check=True)
 shutil.rmtree(STATE);print('Package configuration removed; previous files restored.')

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['check','status','configure','remove-config']);args=p.parse_args()
 if args.action in ['configure','remove-config'] and os.geteuid()!=0:p.error('root required')
 try:
  if args.action=='check':preflight();print('Preflight passed; no changes made.')
  elif args.action=='status':status()
  elif args.action=='configure':configure()
  else:remove_config()
 except (RuntimeError,OSError,subprocess.SubprocessError) as error:raise SystemExit(str(error))
if __name__=='__main__':main()
