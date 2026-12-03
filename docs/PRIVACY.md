# Publication privacy boundary

The public repository is a newly created allowlisted export, with a new Git
history and a neutral project commit identity. The original workspace is not
pushed. Repository ownership on GitHub remains the publishing account's public
identity; project files do not include its private contact details.

Included: selected original code, upstream-relative patches without local paths,
portable configuration, aggregate validation results, build scripts and required
third-party license/attribution notices. Names in upstream copyright notices are
retained to preserve attribution; they are not exported machine-user metadata.

Excluded: raw evidence/journals, runtime/autoresume state, conversation history,
passwords/tokens/SSH keys, user homes, hostname, private addresses, GPU UUIDs,
filesystem/boot IDs, VBIOS/ACPI dumps, machine initramfs, GRUB state and backups.
The release is constructed from selected files, not a tar of the working machine.
Debian archive ownership is normalized to root:root; modules have debug sections
removed and their allocated sections compared to their tested inputs. Vendor
binaries are hash-pinned unchanged upstream files. Symlinks must stay relative.

Run `python3 scripts/privacy_audit.py .` before committing and repeat the audit
on the extracted `.deb`. The scanner suppresses matched values and reports only
file names/categories. It checks common credentials, local identity strings,
private paths/IPs and UUID-shaped text. Automated scans complement the explicit
allowlist and manual review; they are not a universal proof against every form
of sensitive information. Never attach raw system logs to public issues.
