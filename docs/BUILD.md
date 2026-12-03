# Building

Build unprivileged on the tested Ubuntu/Mint amd64 family. Install gcc-13,
build-essential, binutils, patch, python3, dpkg-dev, xz-utils, libgl-dev,
libx11-dev and the exact linux-headers-6.14.0-37-generic. Nothing in the source
build installs modules or changes the live graphics stack.

Download the official NVIDIA390.157 x86_64 `.run` named in `upstream.json` and
read its NVIDIA license. The pinned full archive SHA256 is checked before its
extractor runs. Obtain the pinned Ubuntu libgles2 i386 Debian package for offline
building, or let the builder download it from the official Ubuntu archive.

```sh
python3 scripts/build.py --nvidia-run /path/to/NVIDIA-Linux-x86_64-390.157.run \
  --glvnd-deb /path/to/libgles2_i386.deb --jobs 2
```

Outputs: `dist/gf117-nvidia390_390.157+gf117.1_amd64.deb`, its `.sha256`, and
`dist/module-equivalence.json`. The equivalent comparison proves that debug
stripping preserved the builder's input modules' allocated sections. A rebuild
may differ in build metadata from the hardware-tested reference; it is not itself
an additional hardware validation. Source hashes pin the64 changed upstream
files and the original RM hash. `--prepare-only` tests extraction/patch application
without compiling. The source patch includes the Debian compatibility base,
connector return-type/conftest corrections and the95/103/104 board-specific helper.

For packaging the already tested private installation on its original host:

```sh
python3 scripts/package.py --payload /opt/gf117-nvidia390
```

This path copies only allowlisted vendor files and the five specified modules,
never `validated.json`, logs, runtime state or boot images. Vendor hashes must
match the pinned official originals. Modules are stripped of debug sections,
then every allocated section is compared before packaging. The `.deb` has normalized
root:root archive ownership. The builder does not run installation scripts.

Checks:

```sh
python3 scripts/privacy_audit.py .
python3 -m unittest discover -s tests -v
python3 src/thermal-guard.py --self-test
mkdir -p .build/extracted
dpkg-deb -x dist/gf117-nvidia390_390.157+gf117.1_amd64.deb .build/extracted
python3 scripts/privacy_audit.py .build/extracted
python3 scripts/validate_package.py dist/gf117-nvidia390_390.157+gf117.1_amd64.deb
```

Never commit `.build/`, `dist/`, credentials, machine-generated initramfs or raw
logs. Publish only reviewed package assets and the allowlisted source tree.
