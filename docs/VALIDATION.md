# Validation and limits

Hardware validation used the exact GF117/Acer tuple in README, VBIOS75.17.76.00.07,
2GiB DDR3, NVIDIA390.157 and Linux6.14.0-37-generic. PCI identity is public product
information, not the serial number or UUID of the test machine.

| Test | Result |
|---|---|
| NVIDIA-primary Xorg to Intel RandR sink, native panel1600×900, PRIME Sync1 | Passed |
| GLX/EGL64/32 and EGL compute | Passed |
| CUDA128MiB copy and262144 CPU-expected results | Passed |
| VRAM1,543,503,872 bytes, two full address-pattern passes | Passed |
| Live GL across S3, two preallocated32MiB buffers read back afterward | Passed |
| Fan factory-fastest request and original eight-target restoration across S3 | Passed |
| Native95/103/104 comparators before/after sleep and load | Passed |
| Finite600.001-second compute load |242277 dispatches, all checked results matched |
| Peak GPU / ACPI / CPU package in that finite run |84 /86 /85°C |
| Cold12-second synthetic95°C signal and real daemon response | Passed; physical56→55°C, original force fields and EC targets restored |
| Ordinary boot after promotion, GL32/64, CUDA and VRAM | Passed |

No NVIDIA Xid, kernel BUG or Oops appeared in accepted tests. These statements
are bounded by the listed tests. Original journals are excluded for privacy;
this document is an aggregate account, not a published raw-log dataset.

The fan's fastest measured factory target is about3600RPM; electrical100%PWM
was not established. Original target counter words are898,830,744,675,600,600,600,600.
Factory EC stage selection/hysteresis is retained. The daemon selects600 only for
the four slower targets and restores the measured originals at82°C or service stop;
the module restores them before S3 and on unload. Direct NBFC and WFOV approaches
were not adopted. No arbitrary EC write interface is provided.

Cold comparator tests established roughly4x work-rate limiting at the95°C
comparator and8x limiting at103°C, including live-context recovery and data
verification. The103°C action is not a full GPU pause. No real103/104/110°C heat
test was performed.110°C host poweroff logic was simulated with mock actions.
Hardware104°C and earlier OEM/CPU protections remain in place.

## Performance audit

The original RM blob and vendor userspace binaries are unchanged. The thermal
kernel helper runs after initialization and successful D0 resume, not per draw
or submission. PLLs, voltages, memory timings, IRQ masks and stock775MHz base /
937MHz boost /900MHz DDR clocks were not overclocked. PowerMizer remains Auto.

CUDA AUTO busy-waiting used4.35 CPU seconds over a4-second test versus0.58 for
BLOCKING_SYNC, with1575 versus1572 kernel dispatches and correct results.
This is a test-harness change, not a global setting for third-party applications.
The600-second blocking test used about29.49 CPU seconds in its last sampled
counter. During the long run the guardian had no restarts and used about3.85 CPU
seconds by the post-test review (including its prior active time).
At516seconds, observed clocks were937/900MHz; throughput stayed near the short
baseline. No general FPS increase is claimed. Different thermal conditions in
older runs were not controlled well enough to attribute all differences to one fix.

DDR3 bandwidth, PCIe transfers and NVIDIA-primary/Intel-sink image copies remain
architectural constraints. The old driver's global workqueue flush warning and
stack-unwinding/module taint warnings remain compatibility limitations. A GPL-only
export bypass or fake license was not used. No steady-state FPS loss was proved
from the global workqueue warning.

## Package-specific checks

The builder verifies every vendor file against a pinned hash, strips debug
sections from compiled modules, then verifies each allocated section against
the input module. Thus packaged module SHA256 differs, but loaded code/data
sections remain identical. Package tests extract the archive, inspect file modes,
check hashes and exercise installer validation/rollback with mocks; they do not
replace the working host installation. A clean-machine install has not yet been
hardware-tested. The hardware results above apply to the code packaged here,
not an assertion that every new environment has already been tested.

The exact factory continuous operating rating is unconfirmed.127°C from the
old NV-CONTROL API is not accepted as a safe limit. Finite600-second success does
not certify indefinite or all-application maximum load. See NVIDIA's general
[thermal guidance](https://nvidia.custhelp.com/app/answers/detail/a_id/2752).

The full published source rebuild was also exercised locally: all64 modified
upstream source/build fragments matched their pinned hashes, the original RM
hash matched, and all four NVIDIA modules plus the independent fan module
compiled. The release asset is then packaged from the hardware-tested installed
modules, not substituted with this newly compiled, untested-on-hardware build.
