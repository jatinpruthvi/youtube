#!/usr/bin/env python3
"""Re-derive the open-source review: licences, substitutions and their arithmetic.

"Free" is a claim in two directions here - free of licence fees, and cheaper
than the paid option it replaces. The first is checked against a licence token
per row; the second against the provider's own price.

Sections:
  1. every layer is named with a real open licence
  2. the model line: the split, and what each substitution saves
  3. self-hosting the script model: does it fit, and what does it really save
  4. open-source storage loses to R2 on price
  5. licence obligations and operational rejections
"""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doccheck import ROOT, Checker, cells, read, tables  # noqa: E402

os.chdir(ROOT)
ck = Checker()

OSS = read("docs/OSS_REVIEW.md")
COST = read("docs/COST_REVIEW.md")
DESIGN = read("docs/SYSTEM_DESIGN.md")

LLM_30, LLM_75 = 9.00, 22.50
SPLIT = {"script": 0.65, "revenue_loc": 0.20, "reach_loc": 0.15}
GPU_RATE = 0.40
R2_RATE, VOLUME_RATE = 0.015, 0.048
MEDIA_GB = 393


def table(prefix):
    found = [t for t in tables(OSS.splitlines()) if t and t[0].lstrip("| ").startswith(prefix)]
    return [cells(r) for r in found[0][2:]] if found else []


# ---- 1. the layers and their licences ----------------------------------
layers = table("Layer")
ck.ck("the stack table names thirteen layers", len(layers) == 13, str(len(layers)))
LICENCES = ("MIT", "Apache", "BSD", "OFL", "LGPL", "GPL", "public domain", "PSF",
            "CC-BY", "platform terms")
for row in layers:
    ck.ck(f"layer {row[0][:24]} has a real licence",
          any(tok in row[2] for tok in LICENCES), row[2])
for needed in ("Voice", "forced alignment", "Rendering", "Thumbnails", "Warehouse", "Queue", "Data", "Backup", "Fonts"):
    ck.ck(f"stack covers {needed}", any(needed.lower() in r[0].lower() for r in layers), needed)
ck.ck("the backup tooling is new rather than already banked",
      any("restic" in r[1] for r in layers) and "new" in OSS.lower(), "restic not introduced")
ck.ck("open source already replaced the paid voice line",
      "Azure Neural TTS" in OSS and "$5.20" in OSS, "TTS saving unstated")

# ---- 2. the model line --------------------------------------------------
ck.ck("the model line is $9 at 30 episodes", LLM_30 == 30 * 0.30, f"{LLM_30}")
ck.ck("and $22.50 at 75", LLM_75 == 75 * 0.30, f"{LLM_75}")
ck.ck("the split sums to one", abs(sum(SPLIT.values()) - 1.0) < 1e-9, str(sum(SPLIT.values())))
model_tbl = table("Call class")
ck.ck("the model table has three call classes", len(model_tbl) == 3, str(len(model_tbl)))
for row, share, label in zip(model_tbl, (0.65, 0.20, 0.15), ("65%", "20%", "15%")):
    ck.ck(f"class {row[0][:22]} states its share", label in row[1], row[1])
    ck.ck(f"class {row[0][:22]} states the 30-episode cost",
          f"${LLM_30*share:.2f}/month of cost" in row[2], row[2])
    ck.ck(f"class {row[0][:22]} states the 75-episode cost",
          f"${LLM_75*share:.2f}/month of cost" in row[3], row[3])
reach30, reach75 = LLM_30 * SPLIT["reach_loc"], LLM_75 * SPLIT["reach_loc"]
ck.ck("reach-only saves $1.35 at 30 episodes", abs(reach30 - 1.35) < 0.01, f"{reach30:.2f}")
ck.ck("reach-only saves $3.38 at 75", abs(reach75 - 3.375) < 0.01, f"{reach75:.3f}")
ck.ck("all localization would save $3.15 / $7.87",
      abs(LLM_30 * 0.35 - 3.15) < 0.01 and abs(LLM_75 * 0.35 - 7.875) < 0.01, "range wrong")
ck.ck("the review states the reach-only saving", "$1.35/month of cost at 30 episodes" in OSS, "saving missing")
ck.ck("the split is labelled an assumption", "allocation assumption, not a measurement" in OSS, "assumption unlabelled")
ck.ck("the quality split keeps the revenue set on the frontier model",
      "de/fr/ja set stays on the frontier model" in OSS, "revenue set sacrificed")

# ---- 3. self-hosting the script model ----------------------------------
ck.ck("70B weights do not fit 24 GB", "35–40 GB" in OSS and "**no**" in OSS, "fit claim missing")
ck.ck("the overflow card is priced", "$1.50–2.00/h" in OSS, "A100 rate missing")
in_tok, out_tok = 10_000, 3_500
t_70 = in_tok / 2000 + out_tok / 25          # seconds
t_32 = in_tok / 600 + out_tok / 20
ck.ck("70B takes 2.4 minutes an episode", abs(t_70 / 60 - 2.43) < 0.05, f"{t_70/60:.2f}")
ck.ck("32B takes 3.2 minutes an episode", abs(t_32 / 60 - 3.21) < 0.05, f"{t_32/60:.2f}")
h70, h32 = t_70 * 30 / 3600, t_32 * 30 / 3600
ck.ck("70B costs $1.82-$2.42 a month", abs(h70 * 1.50 - 1.82) < 0.02 and abs(h70 * 2.00 - 2.42) < 0.02,
      f"{h70*1.5:.2f}-{h70*2:.2f}")
ck.ck("32B costs $0.64 marginal", abs(h32 * GPU_RATE - 0.64) < 0.02, f"{h32*GPU_RATE:.2f}")
ck.ck("the review states both", "$1.82–$2.42/month of cost" in OSS and "$0.64/month of cost" in OSS, "costs missing")
ck.ck("cheaper is not the same as better", "still the wrong call" in OSS, "no judgement")
ck.ck("the fact gate protects correctness, not quality",
      "The fact gate protects correctness, not quality" in OSS, "distinction missing")
ck.ck("the experiment is specified", "ten paired episodes" in OSS and "R5" in OSS, "no measurement")
ck.ck("the frontier model stays until evidence exists",
      "the frontier model stays" in OSS, "decision reversed silently")

# ---- 4. storage arithmetic ---------------------------------------------
minio, r2 = MEDIA_GB * VOLUME_RATE, MEDIA_GB * R2_RATE
ck.ck("MinIO on a volume costs $18.86", abs(minio - 18.86) < 0.02, f"{minio:.2f}")
ck.ck("R2 costs $5.89 for the same tier", abs(r2 - 5.895) < 0.02, f"{r2:.3f}")
ck.ck("open storage is $12.97 more expensive", abs(minio - r2 - 12.97) < 0.03, f"{minio-r2:.2f}")
ck.ck("the review states the premium", "$12.97/month of storage cost" in OSS, "premium missing")
ck.ck("the NVMe does not fit the tier", "160 GB total" in OSS, "capacity claim missing")
ck.ck("restic and rclone are named with licences",
      "restic" in OSS and "BSD-2" in OSS and "rclone" in OSS and "MIT" in OSS, "tooling unlicensed")

# ---- 5. licence obligations and rejections -----------------------------
for obligation in ("do not redistribute the binary", "individual voice model", "forbids Content ID"):
    ck.ck(f"licence obligation stated: {obligation}", obligation in OSS, obligation)
ck.ck("the ledger owner is named", "CMP-06" in OSS, "no ledger")
ck.ck("a licence problem has no ceiling", "no ceiling" in OSS, "risk unstated")
rejected = table("Tempting")
ck.ck("six operational tools are rejected", len(rejected) == 6, str(len(rejected)))
for tool in ("Prometheus", "CI runner", "Vault", "broker", "vector database", "70B"):
    ck.ck(f"rejects self-hosting {tool}", any(tool.lower() in r[0].lower() for r in rejected), tool)
ck.ck("attention is named as the binding constraint",
      "attention is the binding constraint" in OSS, "constraint missing")

# ---- closing arithmetic and wiring -------------------------------------
after30 = (21.79 - reach30, 27.32 - reach30)
ck.ck("the post-OSS meter is $20.44-$25.97", abs(after30[0] - 20.44) < 0.02 and abs(after30[1] - 25.97) < 0.02,
      f"{after30[0]:.2f}-{after30[1]:.2f}")
ck.ck("the review states that meter", "$20.44–$25.97/month of cost" in OSS, "meter missing")
ck.ck("the review explains what open source already saved",
      "$2,500" in OSS, "no baseline comparison")
ck.ck("the review defers the remaining lever to quality",
      "whether the videos are worth watching" in OSS.lower(), "conclusion missing")
ck.ck("OSS review links to the cost review", "COST_REVIEW.md" in OSS, "no cross-link")
ck.ck("README links the OSS review", "OSS_REVIEW.md" in read("README.md"), "not in navigation")

sys.exit(ck.report())
