"""Remera de Argentina: las piezas nuevas leen la trama propia uni_pat_arg.dds (mismo largo que uni_pattern.dds: el fmdl no cambia de tamano)."""
import sys
for p in sys.argv[1:]:
    d=bytearray(open(p,'rb').read()); a=b'uni_pattern.dds'; n=d.count(a)
    i=d.find(a)
    if i>=0: d[i:i+len(a)]=b'uni_pat_arg.dds'
    open(p,'wb').write(bytes(d)); print(p.split('/')[-1],'ocurrencias',n,'->',d.count(b'uni_pat_arg.dds'))
