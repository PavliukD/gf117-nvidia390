# Third-party components

- NVIDIA390.157, official Linux x86_64 distribution: see
  `LICENSES/NVIDIA-390.157.txt` and the official package linked in `upstream.json`.
  The RM blob and vendor userspace files are unchanged, hash-pinned upstream
  files. Locally compiled kernel-interface modules incorporate compatibility
  and board thermal-policy changes. NVIDIA software remains proprietary.
- Kernel-interface compatibility work based on Debian
  `nvidia-graphics-drivers-legacy-390xx390.157-17`; upstream packaging:
  https://sources.debian.org/src/nvidia-graphics-drivers-legacy-390xx/
  Attribution and license details: `LICENSES/Debian-copyright.txt`.
- The32-bit libGLESv2 dispatcher is the unchanged Ubuntu libglvnd1.7.0-1build1
  file, included for modern GLVND behavior. See `LICENSES/libglvnd.txt`.
- The independent fan module is GPL-2.0, see `LICENSES/GPL-2.0.txt`.

Source archives, system kernel binaries, firmware/VBIOS, boot images and full
upstream trees are not committed. Source reproduction downloads/extracts the
pinned official inputs locally. The license of this repository is not a license
to relicense or modify proprietary NVIDIA blob code.
