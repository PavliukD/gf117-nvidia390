#!/usr/bin/python3
"""Rebuild the pinned upstream interface and construct the offline driver package."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def verify(p,digest):
 if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:raise RuntimeError('Input checksum mismatch: '+p.name)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--nvidia-run',type=Path,required=True);p.add_argument('--glvnd-deb',type=Path);p.add_argument('--prepare-only',action='store_true');p.add_argument('--jobs',type=int,default=2);a=p.parse_args()
 if not 1<=a.jobs<=32:p.error('jobs must be1..32')
 upstream=json.loads((ROOT/'upstream.json').read_text());verify(a.nvidia_run,upstream['nvidia_run_sha256'])
 work=ROOT/'.build';work.mkdir(exist_ok=True);build=Path(tempfile.mkdtemp(prefix='source-',dir=work));vendor=build/'nvidia'
 subprocess.run(['sh',str(a.nvidia_run.resolve()),'--extract-only','--target',str(vendor)],check=True)
 subprocess.run(['patch','--batch','--forward','-p1','-i',str(ROOT/'patches/390.157-linux6.14-gf117.patch')],cwd=vendor/'kernel',check=True)
 for rel,digest in json.loads((ROOT/'patches/patched-files.sha256.json').read_text()).items():verify(vendor/'kernel'/rel,digest)
 verify(vendor/'kernel/nvidia/nv-kernel.o_binary',upstream['rm_sha256'])
 print('Patched source hashes and original RM verified.')
 if a.prepare_only:print('Prepared '+str(vendor));return
 kernel=upstream['kernel_release'];headers=Path('/lib/modules')/kernel/'build'
 if not headers.exists():raise RuntimeError('Install exact kernel headers first')
 if not shutil.which('gcc-13'):raise RuntimeError('gcc-13 required for the tested kernel build')
 env=dict(os.environ,KBUILD_BUILD_USER='builder',KBUILD_BUILD_HOST='buildhost',SOURCE_DATE_EPOCH='1796256000')
 flags='-ffile-prefix-map='+str(build)+'=/usr/src/gf117'
 subprocess.run(['make','-j'+str(a.jobs),'CC=gcc-13','KERNEL_UNAME='+kernel,'SYSSRC='+str(headers),'KCFLAGS='+flags,'modules'],cwd=vendor/'kernel',env=env,check=True)
 fan=build/'fan';shutil.copytree(ROOT/'src/fan',fan)
 subprocess.run(['make','-C',str(headers),'M='+str(fan),'CC=gcc-13','KCFLAGS='+flags,'modules'],env=env,check=True)
 glvnd=a.glvnd_deb or work/'libgles2_i386.deb'
 if not glvnd.exists():
  urllib.request.urlretrieve('https://archive.ubuntu.com/ubuntu/pool/main/libg/libglvnd/libgles2_1.7.0-1build1_i386.deb',glvnd)
 verify(glvnd,'58944ed428b31f2f03d18c6d3b32f30226aeed7a04df49b0f649f099a62f64eb')
 extra=build/'glvnd';subprocess.run(['dpkg-deb','-x',str(glvnd.resolve()),str(extra)],check=True)
 payload=build/'payload';spec=json.loads((ROOT/'packaging/vendor-files.json').read_text())
 for rel,item in spec['files'].items():
  name=item['upstream_path'];src=extra/name.removeprefix('GLVND_DEB/') if name.startswith('GLVND_DEB/') else vendor/name
  # libglvnd packages may name the dispatcher with its full version.
  if name.startswith('GLVND_DEB/') and not src.exists():
   candidates=[x for x in extra.rglob('libGLESv2.so*') if x.is_file() and not x.is_symlink()];src=next(x for x in candidates if hashlib.sha256(x.read_bytes()).hexdigest()==item['sha256'])
  verify(src,item['sha256']);dst=payload/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
 for rel,target in spec['symlinks'].items():(payload/rel).symlink_to(target)
 (payload/'modules').mkdir()
 for name in ['nvidia','nvidia-modeset','nvidia-uvm','nvidia-drm']:shutil.copyfile(vendor/'kernel'/(name+'.ko'),payload/'modules'/(name+'.ko'))
 shutil.copyfile(fan/'gf117_fan_telemetry.ko',payload/'modules/gf117_fan_telemetry.ko')
 subprocess.run(['python3',str(ROOT/'scripts/package.py'),'--payload',str(payload)],check=True)
if __name__=='__main__':main()
