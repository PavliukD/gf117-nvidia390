import contextlib,hashlib,importlib.util,io,json,subprocess,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def load(name):
 spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
driver=load('driver');package=load('package');privacy=load('privacy_audit');validator=load('validate_package')
class Safety(unittest.TestCase):
 def test_archive_relative_symlink_permissions(self):
  member=tarfile.TarInfo('./opt/driver/link');member.type=tarfile.SYMTYPE;member.linkname='file';member.mode=0o777;member.uid=member.gid=0;member.uname=member.gname='root'
  validator.check_member(member)
 def test_archive_regular_file_permissions(self):
  member=tarfile.TarInfo('./opt/driver/file');member.mode=0o666;member.uid=member.gid=0;member.uname=member.gname='root'
  with self.assertRaises(RuntimeError):validator.check_member(member)
 def test_grub_rejects_injection(self):
  for value in ['invalid whitespace','bad;reboot','bad\nline']:
   with self.assertRaises(RuntimeError):driver.grub_entry(value,'abcdef12','/boot/kernel','/boot/image')
 def test_grub_rejects_unsafe_paths(self):
  with self.assertRaises(RuntimeError):driver.grub_entry('abcdef12','abcdef34','/boot/x;reboot','/boot/image')
 def test_grub_keeps_expected_flags(self):
  text=driver.grub_entry('abcdef12','abcdef34','/boot/kernel','/boot/image')
  self.assertIn('gf117.phase6=1',text);self.assertNotIn('set default',text);self.assertNotIn('autologin',text)
 def test_hardware_exact_tuple(self):
  with tempfile.TemporaryDirectory() as d:
   root=Path(d);ids=root/'class/dmi/id';ids.mkdir(parents=True);(ids/'sys_vendor').write_text('Acer');(ids/'product_name').write_text('Aspire E1-772G')
   pci=root/'bus/pci/devices/test';pci.mkdir(parents=True)
   for k,v in {'vendor':'0x10de','device':'0x1140','subsystem_vendor':'0x1025','subsystem_device':'0x0821'}.items():(pci/k).write_text(v)
   self.assertTrue(driver.hardware_ok(root));(pci/'subsystem_device').write_text('0x0000');self.assertFalse(driver.hardware_ok(root))
 def test_missing_hardware_refused(self):
  with tempfile.TemporaryDirectory() as d:self.assertFalse(driver.hardware_ok(Path(d)))
 def test_strip_debug_preserves_allocated_contents(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'input.c').write_text('int data[4096]; int function(void){ return data[0]; }')
   subprocess.run(['cc','-g','-c',str(p/'input.c'),'-o',str(p/'input.o')],check=True)
   subprocess.run(['objcopy','--strip-debug',str(p/'input.o'),str(p/'stripped.o')],check=True)
   self.assertEqual(package.alloc_sections(p/'input.o'),package.alloc_sections(p/'stripped.o'))
   self.assertGreater((p/'input.o').stat().st_size,(p/'stripped.o').stat().st_size)
 def test_privacy_detects_credential_without_printing_value(self):
  with tempfile.TemporaryDirectory() as d:
   token='ghp_'+'a'*36;Path(d,'file').write_text(token);out=io.StringIO()
   with contextlib.redirect_stdout(out):self.assertFalse(privacy.audit(Path(d)))
   self.assertNotIn(token,out.getvalue());self.assertIn('github-token',out.getvalue())
 def test_privacy_rejects_escaping_symlink(self):
  with tempfile.TemporaryDirectory() as d:
   Path(d,'link').symlink_to('/etc/shadow')
   with contextlib.redirect_stdout(io.StringIO()):self.assertFalse(privacy.audit(Path(d)))
 def rollback_fixture(self,d,mutated=False):
  root=Path(d);state=root/'state';state.mkdir();target=root/'managed';target.write_text('external edit' if mutated else 'installed');(state/'before').write_text('original');cmd=root/'cmdline';cmd.write_text('standard-fallback')
  record={'files':[{'path':str(target),'backup':'before','mode':0o644,'installed_sha256':hashlib.sha256(b'installed').hexdigest()}],'image_created':False,'units_enabled':[]}
  (state/'configured.json').write_text(json.dumps(record));return state,target,cmd
 def test_rollback_restores_original(self):
  with tempfile.TemporaryDirectory() as d:
   state,target,cmd=self.rollback_fixture(d)
   with patch.object(driver,'STATE',state),patch.object(driver,'Path',side_effect=lambda x:cmd if str(x)=='/proc/cmdline' else Path(x)),patch.object(driver.subprocess,'run'):
    with contextlib.redirect_stdout(io.StringIO()):driver.remove_config()
   self.assertEqual(target.read_text(),'original');self.assertFalse(state.exists())
 def test_rollback_preserves_external_edit(self):
  with tempfile.TemporaryDirectory() as d:
   state,target,cmd=self.rollback_fixture(d,True)
   with patch.object(driver,'STATE',state),patch.object(driver,'Path',side_effect=lambda x:cmd if str(x)=='/proc/cmdline' else Path(x)),patch.object(driver.subprocess,'run'):
    with self.assertRaises(RuntimeError):driver.remove_config()
   self.assertEqual(target.read_text(),'external edit');self.assertTrue(state.exists())
 def test_rollback_rejects_live_gpu_boot(self):
  with tempfile.TemporaryDirectory() as d:
   state,target,cmd=self.rollback_fixture(d);cmd.write_text('ro gf117.desktop=1')
   with patch.object(driver,'STATE',state),patch.object(driver,'Path',side_effect=lambda x:cmd if str(x)=='/proc/cmdline' else Path(x)):
    with self.assertRaises(RuntimeError):driver.remove_config()
   self.assertEqual(target.read_text(),'installed')
if __name__=='__main__':unittest.main()
