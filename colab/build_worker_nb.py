"""Build colab/studio_worker.ipynb from plain sources (keeps the worker loop testable locally)."""
import json, sys
from pathlib import Path
repo = Path(__file__).resolve().parent.parent
md = """# studentaid Studio — Colab worker (T4 GPU)
Transcribes lectures for **studentaid Studio** running on your computer. Nothing is stored in Drive.
1. **Runtime → Change runtime type → T4 GPU → Save**, then **Connect**.
2. In the studio, copy the **pairing code** and paste it into `PAIRING_CODE` below.
3. **Runtime → Run all.** The notebook pulls recordings from the studio, transcribes them on the GPU and sends the transcripts back.
   It keeps waiting for new recordings and stops after 10 idle minutes (run cell 2 again to resume)."""
setup = """# 1. Install + CUDA 12 libs matched to this machine's GPU driver
# (Colab ships CUDA 13; ctranslate2 4.9 needs the CUDA 12 libcublas/cuDNN. Libs newer than the driver fail with
# "CUDA driver version is insufficient", so the versions are chosen from the driver that nvidia-smi reports.)
import shutil, subprocess
NO_GPU = ("This runtime has no GPU (a CPU runtime). Runtime -> Change runtime type -> choose T4 GPU (or L4) -> Save, "
          "then Connect and run again. If Colab will not give you a GPU right now, wait a while and try again.")
smi = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version", "--format=csv,noheader"], capture_output=True, text=True) \\
      if shutil.which("nvidia-smi") else None
if smi is None or smi.returncode != 0 or not smi.stdout.strip():
    raise SystemExit(NO_GPU)
gpu, driver = [x.strip() for x in smi.stdout.strip().splitlines()[0].split(",")]
print("GPU:", gpu, "| driver:", driver)
drv = float(".".join(driver.split(".")[:2]))
# (min driver, cuBLAS, CUDA runtime, cuDNN): the newest CUDA 12 set that this driver supports
SETS = [(575, "12.9.1.4", "12.9.79", "9.10.2.21"), (570, "12.8.4.1", "12.8.90", "9.10.2.21"),
        (560, "12.6.4.1", "12.6.77", "9.5.1.17"), (0, "12.4.5.8", "12.4.127", "9.1.0.70")]
_, cublas, cudart, cudnn = next(x for x in SETS if drv >= x[0])
print(f"installing CUDA libs: cuBLAS {cublas}, cuDNN {cudnn}")
!pip -q install faster-whisper nvidia-cublas-cu12=={cublas} nvidia-cuda-runtime-cu12=={cudart} nvidia-cudnn-cu12=={cudnn}
import ctypes, glob, nvidia
libs = [l for p in nvidia.__path__ for l in glob.glob(p+"/cublas/lib/libcublas*.so*")+glob.glob(p+"/cudnn/lib/libcudnn*.so*")]
for l in sorted(libs, key=lambda x: ("Lt" not in x, x)): ctypes.CDLL(l, mode=ctypes.RTLD_GLOBAL)
import ctranslate2
try:
    print("GPU check:", ctranslate2.get_supported_compute_types("cuda"))
except Exception as e:
    raise SystemExit(f"The GPU does not work with CUDA libs for driver {driver}: {e}\\n"
                     "Try Runtime -> Disconnect and delete runtime, then Connect and run again (a new machine often has a newer driver). "
                     "If it repeats, send this message to the studio's developer.")"""
worker = (repo / "colab" / "studio_worker.py").read_text(encoding="utf-8")
worker = worker.split("# ---- notebook cell ----\n", 1)[1].split("# ---- end notebook cell ----", 1)[0].rstrip() + "\n"
def cell(src, kind="code"):
    c = {"cell_type": kind, "metadata": {}, "source": src.splitlines(keepends=True)}
    if kind == "code": c.update(execution_count=None, outputs=[])
    return c
nb = {"nbformat": 4, "nbformat_minor": 0,
      "metadata": {"accelerator": "GPU", "colab": {"gpuType": "T4", "provenance": []},
                   "kernelspec": {"name": "python3", "display_name": "Python 3"}},
      "cells": [cell(md, "markdown"), cell(setup), cell(worker)]}
(repo / "colab" / "studio_worker.ipynb").write_text(json.dumps(nb, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print("ok")
