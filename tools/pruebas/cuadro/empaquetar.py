#!/usr/bin/env python3
"""Achica y parte los dibujos grabados para pasarlos de la PC a la nube (tope de 400 MB por archivo), y los vuelve a armar.

  empaquetar.py achicar <carpeta con .pesdraw> [--mb 300]   -> <nombre>.pesdraw.gz.001, .002, ... (los .pesdraw quedan)
  empaquetar.py armar   <carpeta con las partes> [destino]  -> <nombre>.pesdraw

Los .pesdraw traen texturas del juego: no van al repositorio.
"""
import glob, gzip, os, shutil, sys


def achicar(carpeta, mb):
    tope = mb << 20
    for f in sorted(glob.glob(os.path.join(carpeta, "*.pesdraw"))):
        n, parte, sale, escritos = 1, None, 0, 0

        class Partes:
            def write(self, b):
                nonlocal n, parte, sale, escritos
                while b:
                    if parte is None or sale >= tope:
                        if parte:
                            parte.close()
                            n += 1
                        parte, sale = open("%s.gz.%03d" % (f, n), "wb"), 0
                    k = b[:tope - sale]
                    parte.write(k)
                    sale += len(k)
                    escritos += len(k)
                    b = b[len(k):]
                return 0

            def flush(self):
                pass

        with open(f, "rb") as e, gzip.GzipFile(fileobj=Partes(), mode="wb", compresslevel=4) as z:
            shutil.copyfileobj(e, z, 4 << 20)
        if parte:
            parte.close()
        print("%s: %.0f MB -> %.0f MB en %d partes" % (os.path.basename(f), os.path.getsize(f) / 2**20, escritos / 2**20, n))


def armar(carpeta, destino):
    os.makedirs(destino, exist_ok=True)
    for p1 in sorted(glob.glob(os.path.join(carpeta, "*.pesdraw.gz.001"))):
        base = p1[:-4]
        sale = os.path.join(destino, os.path.basename(base)[:-3])

        class Partes:
            def __init__(self):
                self.fs, self.i = sorted(glob.glob(base + ".[0-9][0-9][0-9]")), 0
                self.f = open(self.fs[0], "rb")

            def read(self, n=-1):
                b = self.f.read(n)
                while not b and self.i + 1 < len(self.fs):
                    self.f.close()
                    self.i += 1
                    self.f = open(self.fs[self.i], "rb")
                    b = self.f.read(n)
                return b

        with gzip.GzipFile(fileobj=Partes(), mode="rb") as z, open(sale, "wb") as o:
            shutil.copyfileobj(z, o, 4 << 20)
        print("%s: %.0f MB" % (os.path.basename(sale), os.path.getsize(sale) / 2**20))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 2 and a[0] == "achicar":
        achicar(a[1], int(a[a.index("--mb") + 1]) if "--mb" in a else 300)
    elif len(a) >= 2 and a[0] == "armar":
        armar(a[1], a[2] if len(a) > 2 else a[1])
    else:
        sys.exit(__doc__)
