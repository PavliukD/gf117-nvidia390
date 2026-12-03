# GF117 NVIDIA390: tested private driver package

[Русская документация](docs/README.ru.md) · [Installation](docs/INSTALL.md) · [Build](docs/BUILD.md) · [Validation](docs/VALIDATION.md) · [Privacy](docs/PRIVACY.md)

Board-specific Linux compatibility patches, a reversible Debian installer, and a
thermal policy for **NVIDIA GF117 PCI10de:1140 / subsystem1025:0821 on Acer
Aspire E1-772G**, tested with **Linux6.14.0-37-generic / Mint22.3 amd64**.
This is a public research and packaging project, not an official NVIDIA release.
The NVIDIA390.157 core and userspace remain proprietary; this repository does
not turn them into an open-source driver. Other GPUs, kernels and boards are
not supported by this installer. No overclocking or fake GPL export proxy.

## Install the release package

Download the `.deb` and its `.sha256` from GitHub Releases. In that directory:

```sh
sha256sum -c gf117-nvidia390_390.157+gf117.1_amd64.deb.sha256
sudo apt install ./gf117-nvidia390_390.157+gf117.1_amd64.deb
gf117-driver check
sudo gf117-driver configure
```

The exact supported kernel must already be installed. Configure builds an initramfs
**on the destination machine**, preserving existing boot entries and default boot.
Select **GF117 NVIDIA390 packaged desktop** manually in GRUB. No automatic
reboot, automatic login, remote access or development-resume service is installed.
An existing unmanaged research installation is refused rather than overwritten.
See [installation and rollback](docs/INSTALL.md) before activating the package.

## Thermal behavior

| Temperature | Implemented behavior |
|---|---|
|85°C | Request fastest measured factory fan target, about3600RPM; release at82°C. Not a measurement of100% electrical PWM. |
|95°C | Native GPU work-rate reduction, approximately4x in cold comparator tests; reported core clock may remain937MHz. |
|103°C | Stronger native work limiting, approximately8x. **Not a complete GPU pause.** |
|104°C | Retain earlier emergency comparator, reduced from original106°C; never raised to110°C. |
|110°C | Additional software host-poweroff request; this path is tested with simulation, not physical110°C heating. |

Factory EC/CPU protections remain in place. The factory continuous operating
rating of this exact board is unknown. These comparator settings do not establish
an allowable continuous temperature or indefinite maximum-load certification.

## What was tested

GLX/EGL32/64, CUDA128MiB copy plus262144 computed results, two full address-pattern
passes through1.44GiB VRAM, and a live GL context with two preallocated32MiB GPU
buffers across S3. Trial and ordinary boot passed. A finite600.001-second compute
run completed242277 kernel dispatches with matching results, peak GPU84°C.
A cold12-second synthetic95°C signal exercised automatic fan request/release;
sensor fields and the original EC curve were restored and diagnostic code unloaded.
No NVIDIA Xid, kernel BUG or Oops was found in the accepted tests.

The release strips debug sections from locally compiled modules for privacy;
all allocated section bytes are compared against the tested input. It contains
no machine initramfs, VBIOS dump, journals, boot IDs or developer runtime state.
The package installer itself is validated without overwriting the working machine;
installation on a clean machine is a distinct, not yet hardware-tested scenario.
See [validation and remaining limitations](docs/VALIDATION.md).

## Source and licenses

`patches/` contains the exact kernel-interface compatibility/thermal delta relative
to the original390.157 source, including Debian390.157-17 compatibility changes.
`src/fan/` is an independent GPL-2.0 platform ACPI module. It does not expose
GPL-only symbols to NVIDIA. Other original project tooling is MIT-licensed.
Upstream-derived patches and NVIDIA binaries retain their upstream terms;
read [third-party notices](THIRD_PARTY.md) and `LICENSES/`.
