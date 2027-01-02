#!/usr/bin/env python3
"""Tabla de una carpeta de acompanar.py: ms de placa y cuadros por segundo de cada prueba, y cuanto cambia la foto contra la base.

  python tabla_costo.py <carpeta de la serie>"""
import glob
import os
import re
import sys

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:
    Image = None
base = None
for t in sorted(glob.glob(os.path.join(sys.argv[1], "*.txt"))):
    s = open(t, encoding="utf-8").read()
    ms, fps = re.search(r"placa: ([\d.]+)", s), re.search(r"segundo: ([\d.]+)", s)
    cambio = "-"
    if Image:
        im = Image.open(t[:-4] + ".jpg").convert("RGB")
        base = base or im
        cambio = "%.2f" % (sum(ImageStat.Stat(ImageChops.difference(base, im)).mean) / 3)
    print("%-34s placa %6s ms  %5s cuadros/s  cambio %s" % (os.path.basename(t)[:-4], ms and ms.group(1), fps and fps.group(1), cambio))
