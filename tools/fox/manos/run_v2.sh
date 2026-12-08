#!/bin/bash
# normal de la mano (escaneo) + oclusion + costuras: entrada = v1 (texturas antes de igualar costuras), salida = out2k_sin y micro
set -e
T=/home/user/w/tex/out2k_sin; M=/home/user/w/micro; W=/tmp/sf_in; cd /home/user/w/scan
U=/home/user/w/unas/out; (cd /home/user/w/unas && python3 unas_pint.py $T/v1 $U)
mkdir -p $W; cp $U/arm_?_bsm_2k.npy $T/v1/arm_srm_2k.npy $T/v1/arm_trm_2k.npy $W/
python3 compose.py $T/arm_nrm_2k_split.npy $W/arm_nrm_2k.npy $M/pes_limb_micro_m.npy /tmp/_m.dds
mv $W/arm_nrm_2k_wv.npy /tmp/; cp /tmp/_m_ao2k.npy $W/ao2k.npy
python3 seam_fix.py $W /tmp/sf_out
cp /tmp/sf_out/arm_*.npy $T/; cp /tmp/sf_out/ao2k.npy $M/pes_limb_micro_m_ao2k.npy
python3 write_mask.py $M/pes_limb_micro_m.npy $M/pes_limb_micro_m_ao2k.npy $M/pes_limb_micro_m.dds
for s in l r; do python3 costuras.py /home/user/w/out7/hand_$s.fmdl $T/arm_nrm_2k.npy $T/arm_3_bsm_2k.npy $M/pes_limb_micro_m_ao2k.npy; done
