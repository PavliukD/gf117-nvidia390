# Installation and rollback

Supported target: Acer Aspire E1-772G, PCI10de:1140 subsystem1025:0821,
Linux6.14.0-37-generic, amd64, ext4 root, LightDM/XFCE, Intel modesetting
output sink. Root must be a simple physical ext4 partition (no LVM, RAID,
encryption or btrfs), and LightDM must be the selected system display manager. Secure Boot signing is not implemented. Existing distro NVIDIA
installations, Wayland sessions, other kernels and arbitrary boards have not
been tested. Keep a working standard kernel and access to its GRUB entry.

1. Install the exact kernel and the normal desktop dependencies using your
   distribution. Confirm `/boot/vmlinuz-6.14.0-37-generic` exists.
2. Verify the release SHA256 and install the `.deb` as shown in the README.
   Installing copies private files; it does not restart the display server or
   change boot configuration. An unmanaged installation in the same private
   directory is refused. This package does not migrate the original lab setup.
3. Run `gf117-driver check`, then `sudo gf117-driver configure`.
   Configuration builds a separate local initramfs from the destination system,
   backs up the files it manages under `/var/lib/gf117-package`, and adds one GRUB
   entry. Root/boot filesystem UUIDs are detected locally, never bundled.
4. Reboot when convenient and choose `GF117 NVIDIA390 packaged desktop`.
   The previous boot default and all standard kernel entries remain available.
5. Check `gf117-driver status`, `systemctl status gf117-thermal.service`,
   `gf117-nvidia-smi`, and an application with known output. Test your own sleep
   and application workloads before relying on the machine.

The driver, libraries and Xorg modules live under `/opt/gf117-nvidia390`;
standard system GLVND/Mesa libraries and `/lib/modules` are not overwritten.
The session hook selects private64/32-bit NVIDIA libraries only in the dedicated
boot. The Xorg process uses Mesa internally for the Intel glamor output sink;
forcing NVIDIA globally for every Xorg client caused an EGL cleanup regression.
No per-application modern PRIME offload is claimed for390.

## Optional32-bit applications

The package includes the vendor32-bit libraries and a modern32-bit GLES2
dispatcher. The host still needs32-bit runtime dependencies. On the tested
Debian/Ubuntu family, enable i386 and install the appropriate libc6:i386,
libgcc-s1:i386, libx11-6:i386, libxext6:i386, libgl1:i386, libglx0:i386 and
libegl1:i386 packages using your distribution. The release does not install an
entire multiarch system automatically.64-bit checks do not prove32-bit readiness.

## Rollback

Boot a standard/fallback kernel first. Then run:

```sh
sudo gf117-driver remove-config
sudo apt remove gf117-nvidia390
```

Removal restores installer-managed backups, disables only units enabled by this
installer, and removes its generated initramfs. If a managed file was edited
outside the installer, removal stops for inspection rather than overwriting
that edit. No removal or upgrade is allowed while the dedicated GPU desktop
boot is active. Failed configuration retains its journal/backups; inspect the
message and run `remove-config` from a fallback boot before retrying.
