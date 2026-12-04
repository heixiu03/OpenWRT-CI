#!/usr/bin/env python3
"""Apply the RE-SS-01 NOWIFI image changes to the cloned ImmortalWrt tree."""

from __future__ import annotations

import os
import re
from pathlib import Path


source = Path(os.environ.get("WRT_SOURCE_DIR", "wrt"))
if os.environ.get("WRT_CONFIG") != "IPQ60XX-WIFI-NO":
    raise SystemExit("this source patch is only for the IPQ60XX-WIFI-NO profile")

image_file = source / "target/linux/qualcommax/image/ipq60xx.mk"
text = image_file.read_text(encoding="utf-8")
device_re = re.compile(
    r"(?ms)^define Device/jdcloud_re-ss-01[ \t]*\n(?P<body>.*?)^endef[ \t]*$"
)
match = device_re.search(text)
if match is None:
    raise SystemExit(f"RE-SS-01 device definition not found in {image_file}")

body = match.group("body")
if "KERNEL_SIZE := 6144k" in body:
    body = body.replace("KERNEL_SIZE := 6144k", "KERNEL_SIZE := 12288k", 1)
elif "KERNEL_SIZE := 12288k" not in body:
    raise SystemExit("RE-SS-01 kernel size is neither 6144k nor the expected 12288k")

wifi_package = "ipq-wifi-jdcloud_re-ss-01"
if wifi_package in body:
    body = body.replace(wifi_package, "", 1)
    body = re.sub(r"(?m)^([ \t]*DEVICE_PACKAGES[ \t]*:=)[ \t]*$", r"\1", body)
    if wifi_package in body:
        raise SystemExit("failed to remove the RE-SS-01 Wi-Fi package")

text = text[: match.start("body")] + body + text[match.end("body") :]
image_file.write_text(text, encoding="utf-8")

makefile = source / "target/linux/qualcommax/Makefile"
version_match = re.search(
    r"(?m)^KERNEL_PATCHVER:=(\d+\.\d+)\s*$",
    makefile.read_text(encoding="utf-8"),
)
if version_match is None:
    raise SystemExit(f"KERNEL_PATCHVER not found in {makefile}")

kernel_config = source / "target/linux/qualcommax" / f"config-{version_match.group(1)}"
if not kernel_config.is_file():
    raise SystemExit(f"Qualcomm kernel config not found: {kernel_config}")

required = {
    "CONFIG_BPF": "y",
    "CONFIG_BPF_SYSCALL": "y",
    "CONFIG_BPF_JIT": "y",
    "CONFIG_NET_SCHED": "y",
    "CONFIG_NET_CLS_ACT": "y",
    "CONFIG_NET_XGRESS": "y",
    "CONFIG_NET_NS": "y",
}
lines = kernel_config.read_text(encoding="utf-8").splitlines()
filtered: list[str] = []
for line in lines:
    symbol = None
    if line.startswith("CONFIG_") and "=" in line:
        symbol = line.split("=", 1)[0]
    elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
        symbol = line[2:].split(" ", 1)[0]
    if symbol not in required:
        filtered.append(line)
filtered.extend(f"{symbol}={value}" for symbol, value in required.items())
kernel_config.write_text("\n".join(filtered) + "\n", encoding="utf-8")

print(f"RE-SS-01: 12 MiB kernel area, no ipq-wifi package; eBPF enabled in {kernel_config}")
