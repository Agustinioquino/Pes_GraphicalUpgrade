# PES21 FX (04/12/2026) - CuerpoPropio 0.4: COLOR del modelo unico (torso + brazos) desde el juego, y brazo del juego oculto.
# Agustin (03/12 23:48): "el color del torso tiene que salir de los arms y del color de piel colocado en las opciones de jugador,
# en la apariencia, y con la opcion de cargar una textura de torso propia para cada jugador".
# Leido en el codigo del juego (c_1419ee310.c + exe.py):
#   - ArmUnit (unidad del brazo) carga la textura de brazo de cada cara (ArmUnit+0x60, de face/real/<id>/sourceimages/arm_bsm)
#     y en FUN_141a92420 la pone, con el tono de Apariencia (ArmUnit+0x8c), en sus materiales: Base 0x7be81b61 = cara o arm_N,
#     0x7bcbb6cb = skin_dtm (mgr+0x1b0), 0x6fd70c2c y 0xd1661df2 = vectores por tono, 0xd18a371c = 1 si ArmUnit+0xa2.
#   - UniformUnit (FUN_141a8c0a0) hace lo mismo con torso_mat (Base = torso_N del tono) en el torso de Konami.
#   - La pieza extra de CuerpoPropio (PartsUnit+0x40 -> +8 = modelo) NO recibe nada de eso (por eso el color no seguia a la cara).
#   - Las unidades de un humano cuelgan de M = unidad+0x10; M+0x18 = mapa (arbol) clave -> unidad: Arm 0x1a30980562ce,
#     Parts 0x5433829f075c. FUN_14169ac50(modelo, hash) = material de ese nombre o 0.
#   - Visibilidad del brazo: FUN_141a921f0(arm, oculto, forzar) llama a entrada->vtabla[0x28](entrada, visible) para cada entrada
#     (ArmUnit+0x40..+0x48); es el unico lugar (ademas de crearlas, que va antes) que la cambia.
# Que hace el codigo:
#   brazo  (en lugar de los 2 call FUN_141a92420 de ArmUnit::vf2, 0x141a929fb y 0x141a932de): llama al original y, si la pieza
#          extra del mismo humano tiene arm_mat (= modelo unico), le pone a arm_mat la MISMA piel que el juego le puso al brazo
#          (textura de la cara si la tiene, si no arm_N del tono; skin_dtm; vectores del tono) y a torso_mat torso_N del tono.
#   partes (en lugar del call FUN_141a9c150 de PartsUnit::vf2, 0x141a9ca61, cuando termina de cargar las piezas): lo mismo desde
#          el otro lado (si el brazo ya estaba armado, ArmUnit+0x88 != 0) y oculta el brazo del juego.
#   vis    (entrada de FUN_141a921f0, 8 bytes): corre el original y, si hay modelo unico, oculta todas las entradas del brazo.
#   Un modelo sin arm_mat (cuerpo_a / b / c, solo torso) no se toca: el brazo del juego queda como siempre.
#   Textura de torso propia: un modelo cuyo material del torso NO se llame torso_mat (ej. torso_propio) conserva su textura.
# Todo es independiente de la posicion (datos con rip relativo); las llamadas al juego van con direccion absoluta.
# Uso: python3 tools/sim/cuerpo_propio_color_asm.py      -> arma, prueba con unicorn y escribe el bloque Lua (COLOR_*)
import sys, struct, keystone, capstone

ORG = 0x400                    # el codigo va en bloque+0x400 (el codigo 0.3 ocupa bloque+0 .. 0x1c0)
ESTADO, VEC, UNOS = 0x800, 0xA00, 0xB00
ARM_MAT, TORSO_MAT = 0x57948546, 0xb5be0c46
K_ARM, K_PARTS = 0x1a30980562ce, 0x5433829f075c
F = dict(arm_skin=0x141a92420, parts_mat=0x141a9c150, vis_sigue=0x141a921f8, mgr=0x1419161a0, listo=0x141683e70,
         buscar_mat=0x14169ac50, poner_tex=0x14169db20, poner_vec=0x14169dae0)

ASM = f"""
brazo:                              ; reemplaza call FUN_141a92420 (rcx = ArmUnit)
  push rbx
  sub rsp, 0x20
  mov rbx, rcx
  mov rax, {F['arm_skin']:#x}
  call rax
  mov rcx, rbx
  call desde_brazo
  add rsp, 0x20
  pop rbx
  ret
  int3
partes:                             ; reemplaza call FUN_141a9c150 (rcx = PartsUnit)
  push rbx
  sub rsp, 0x20
  mov rbx, rcx
  mov rax, {F['parts_mat']:#x}
  call rax
  mov rcx, rbx
  call desde_partes
  add rsp, 0x20
  pop rbx
  ret
  int3
vis:                                ; entrada de FUN_141a921f0 (rcx = ArmUnit, dl = oculto, r8b = forzar)
  push rbx
  sub rsp, 0x20
  mov rbx, rcx
  call vis_original
  mov rcx, rbx
  call ocultar_si
  add rsp, 0x20
  pop rbx
  ret
vis_original:                       ; los 8 bytes pisados y sigue en 0x141a921f8
  push rbx
  push rsi
  push rdi
  sub rsp, 0x30
  mov rax, {F['vis_sigue']:#x}
  jmp rax

buscar:                             ; rcx = M, rdx = clave -> rax = unidad o 0   (usa r8-r10)
  xor eax, eax
  test rcx, rcx
  jz b_ret
  mov r8, qword ptr [rcx + 0x18]
  test r8, r8
  jz b_ret
  mov r9, qword ptr [r8 + 8]
  mov r10, r8
b_loop:
  cmp byte ptr [r9 + 0x19], 0
  jne b_fin
  cmp qword ptr [r9 + 0x20], rdx
  jae b_izq
  mov r9, qword ptr [r9 + 0x10]
  jmp b_loop
b_izq:
  mov r10, r9
  mov r9, qword ptr [r9]
  jmp b_loop
b_fin:
  cmp r10, r8
  je b_ret
  cmp rdx, qword ptr [r10 + 0x20]
  jb b_ret
  mov rax, qword ptr [r10 + 0x28]
b_ret:
  ret

unico:                              ; rcx = PartsUnit -> rax = modelo de la pieza extra si tiene arm_mat, si no 0
  push rbx
  sub rsp, 0x20
  xor ebx, ebx
  test rcx, rcx
  jz u_fin
  mov rax, qword ptr [rcx + 0x40]
  test rax, rax
  jz u_fin
  mov rbx, qword ptr [rax + 8]
  test rbx, rbx
  jz u_fin
  mov rcx, rbx
  mov edx, {ARM_MAT:#x}
  mov rax, {F['buscar_mat']:#x}
  call rax
  test rax, rax
  jnz u_fin
  xor ebx, ebx
u_fin:
  mov rax, rbx
  add rsp, 0x20
  pop rbx
  ret

desde_brazo:                        ; rcx = ArmUnit (ya con su piel)
  push rbx
  push rsi
  sub rsp, 0x28
  mov rbx, rcx
  cmp dword ptr [rip + estado], 0
  je db_fin
  mov rcx, qword ptr [rbx + 0x10]
  mov rdx, {K_PARTS:#x}
  call buscar
  mov rcx, rax
  call unico
  test rax, rax
  jz db_fin
  mov rcx, rbx
  mov rdx, rax
  call aplicar
db_fin:
  add rsp, 0x28
  pop rsi
  pop rbx
  ret

desde_partes:                       ; rcx = PartsUnit (piezas recien cargadas)
  push rbx
  push rsi
  sub rsp, 0x28
  mov rbx, rcx
  cmp dword ptr [rip + estado], 0
  je dp_fin
  call unico
  test rax, rax
  jz dp_fin
  mov rsi, rax
  mov rcx, qword ptr [rbx + 0x10]
  mov rdx, {K_ARM:#x}
  call buscar
  test rax, rax
  jz dp_fin
  mov rbx, rax
  cmp dword ptr [rbx + 0x88], 0     ; el brazo todavia no armo su piel: lo hace su propio gancho
  je dp_fin
  mov rcx, rbx
  mov rdx, rsi
  call aplicar
  mov rcx, rbx
  call ocultar
dp_fin:
  add rsp, 0x28
  pop rsi
  pop rbx
  ret

ocultar_si:                         ; rcx = ArmUnit
  push rbx
  sub rsp, 0x20
  mov rbx, rcx
  cmp dword ptr [rip + estado], 0
  je os_fin
  mov rcx, qword ptr [rbx + 0x10]
  mov rdx, {K_PARTS:#x}
  call buscar
  mov rcx, rax
  call unico
  test rax, rax
  jz os_fin
  mov rcx, rbx
  call ocultar
os_fin:
  add rsp, 0x20
  pop rbx
  ret

ocultar:                            ; rcx = ArmUnit: cada entrada -> vtabla[0x28](entrada, 0)
  push rsi
  push rdi
  sub rsp, 0x28
  inc qword ptr [rip + estado + 0x38]
  mov rsi, qword ptr [rcx + 0x40]
  mov rdi, qword ptr [rcx + 0x48]
o_loop:
  cmp rsi, rdi
  jae o_fin
  mov rcx, qword ptr [rsi]
  test rcx, rcx
  jz o_sig
  mov rax, qword ptr [rcx]
  xor edx, edx
  call qword ptr [rax + 0x28]
o_sig:
  add rsi, 8
  jmp o_loop
o_fin:
  add rsp, 0x28
  pop rdi
  pop rsi
  ret

aplicar:                            ; rcx = ArmUnit, rdx = modelo unico
  push rbx
  push rsi
  push rdi
  push r12
  push r13
  push r14
  sub rsp, 0x28
  mov rbx, rcx
  mov rsi, rdx
  inc qword ptr [rip + estado + 0x30]
  mov eax, dword ptr [rbx + 0x8c]
  mov dword ptr [rip + estado + 0x40], eax
  mov dword ptr [rip + estado + 0x44], 0
  and eax, 7
  shl eax, 5
  lea r12, [rip + vec]
  add r12, rax
  mov edi, dword ptr [rbx + 0x8c]
  dec edi
  cmp edi, 6
  jb a_idx
  xor edi, edi
a_idx:
  mov rax, {F['mgr']:#x}
  call rax
  mov r13, rax
  test r13, r13
  jz a_fin
  mov r14, qword ptr [r13 + rdi*8 + 0x28]
  mov rcx, qword ptr [rbx + 0x60]
  test rcx, rcx
  jz a_brazo
  mov rax, {F['listo']:#x}
  call rax
  test al, al
  jnz a_brazo
  mov r14, qword ptr [rbx + 0x60]
  mov dword ptr [rip + estado + 0x44], 1
a_brazo:
  test r14, r14
  jz a_b2
  mov rcx, rsi
  mov edx, {ARM_MAT:#x}
  mov r8d, 0x7be81b61
  mov r9, r14
  mov rax, {F['poner_tex']:#x}
  call rax
a_b2:
  mov r9, qword ptr [r13 + 0x1b0]
  test r9, r9
  jz a_b3
  mov rcx, rsi
  mov edx, {ARM_MAT:#x}
  mov r8d, 0x7bcbb6cb
  mov rax, {F['poner_tex']:#x}
  call rax
a_b3:
  mov rcx, rsi
  mov edx, {ARM_MAT:#x}
  mov r8d, 0x6fd70c2c
  mov r9, r12
  mov rax, {F['poner_vec']:#x}
  call rax
  mov rcx, rsi
  mov edx, {ARM_MAT:#x}
  mov r8d, 0xd1661df2
  lea r9, [r12 + 0x10]
  mov rax, {F['poner_vec']:#x}
  call rax
  cmp byte ptr [rbx + 0xa2], 0
  je a_torso
  mov rcx, rsi
  mov edx, {ARM_MAT:#x}
  mov r8d, 0xd18a371c
  lea r9, [rip + unos]
  mov rax, {F['poner_vec']:#x}
  call rax
a_torso:
  mov r9, qword ptr [r13 + rdi*8 + 0x88]
  test r9, r9
  jz a_t2
  mov rcx, rsi
  mov edx, {TORSO_MAT:#x}
  mov r8d, 0x7be81b61
  mov rax, {F['poner_tex']:#x}
  call rax
a_t2:
  mov r9, qword ptr [r13 + 0x1b0]
  test r9, r9
  jz a_t3
  mov rcx, rsi
  mov edx, {TORSO_MAT:#x}
  mov r8d, 0x7bcbb6cb
  mov rax, {F['poner_tex']:#x}
  call rax
a_t3:
  mov rcx, rsi
  mov edx, {TORSO_MAT:#x}
  mov r8d, 0x6fd70c2c
  mov r9, r12
  mov rax, {F['poner_vec']:#x}
  call rax
  mov rcx, rsi
  mov edx, {TORSO_MAT:#x}
  mov r8d, 0xd1661df2
  lea r9, [r12 + 0x10]
  mov rax, {F['poner_vec']:#x}
  call rax
a_fin:
  add rsp, 0x28
  pop r14
  pop r13
  pop r12
  pop rdi
  pop rsi
  pop rbx
  ret
"""

def armar():
    ks = keystone.Ks(keystone.KS_ARCH_X86, keystone.KS_MODE_64)
    limpio = "\n".join(l.split(";")[0].rstrip() for l in ASM.splitlines())
    n0 = len(bytes(ks.asm(limpio + "\nestado:\nvec:\nunos:\n", ORG)[0]))
    src = limpio + "\n.byte " + ",".join(["0xcc"] * (ESTADO - ORG - n0)) + "\nestado:\n.byte " + ",".join(["0"] * (VEC - ESTADO)) + \
          "\nvec:\n.byte " + ",".join(["0"] * (UNOS - VEC)) + "\nunos:\n"
    enc, _ = ks.asm(src, ORG)
    b = bytes(enc)
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    fin = b.index(b"\x41\x5e\x41\x5d\x41\x5c\x5f\x5e\x5b\xc3") + 10        # ultimo ret de aplicar
    cod = b[:fin]
    assert len(cod) < ESTADO - ORG, "el codigo no entra antes del estado"
    ins = list(md.disasm(cod, ORG)); assert sum(i.size for i in ins) == len(cod), "bytes sin desensamblar"
    ent = {}
    # offsets de las entradas: brazo al inicio; partes y vis despues de su int3
    ent["brazo"] = ORG
    ent["partes"] = ORG + cod.index(b"\xcc") + 1
    ent["vis"] = ORG + cod.index(b"\xcc", ent["partes"] - ORG) + 1
    return cod, ent, ins

# vectores del juego por tono (FUN_141a92420): [tono] = (0x6fd70c2c x4, 0xd1661df2 x4)
def vectores():
    a = struct.unpack("<4f", struct.pack("<4I", 0x40d00000, 0x40d00000, 0x40d00000, 0x40d00000))
    a5 = struct.unpack("<4f", struct.pack("<4I", 0x409a6666, 0x409a6666, 0x409a6666, 0x409a6666))
    c0 = struct.unpack("<4f", struct.pack("<4I", 0x3f39999a, 0x3f1c28f6, 0x3f0e147b, 0x3f333333))
    c3 = struct.unpack("<4f", struct.pack("<4I", 0x3f28b439, 0x3f126e98, 0x3f0ac083, 0x3f333333))
    c5 = struct.unpack("<4f", struct.pack("<4I", 0x3f0624dd, 0x3ee147ae, 0x3ec7ae14, 0x3f333333))
    out = b""
    for t in range(8):
        if t < 3 or t >= 7: v = a + c0
        elif t <= 4: v = a + c3
        else: v = a5 + c5
        out += struct.pack("<8f", *v)
    return out

if __name__ == "__main__":
    cod, ent, ins = armar()
    for i in ins: print("%04x: %-24s %s %s" % (i.address, i.bytes.hex(), i.mnemonic, i.op_str))
    print("bytes", len(cod), "entradas", {k: hex(v) for k, v in ent.items()})

# ---------------------------------------------------------------- prueba con unicorn (sin el juego)
def probar():
    import unicorn as U
    from unicorn import x86_const as X
    cod, ent, _ = armar()
    BASE = 0x13FDC0000
    mu = U.Uc(U.UC_ARCH_X86, U.UC_MODE_64)
    mu.mem_map(BASE, 0x2000); mu.mem_write(BASE + ORG, cod); mu.mem_write(BASE + VEC, vectores()); mu.mem_write(BASE + UNOS, struct.pack("<4f", 1, 1, 1, 1))
    mu.mem_map(0x141600000, 0x600000)                     # funciones del juego: un ret en cada una
    VT = 0x141900000                                      # entrada->vtabla[0x28]
    for a in list(F.values()) + [VT]: mu.mem_write(a, b"\xc3")
    mu.mem_write(F['vis_sigue'], b"\x48\x83\xc4\x30\x5f\x5e\x5b\xc3")    # epilogo de FUN_141a921f0
    H = 0x10000000; mu.mem_map(H, 0x100000)                # montón de objetos falsos
    STK = 0x20000000; mu.mem_map(STK, 0x10000)
    q = lambda a, v: mu.mem_write(a, struct.pack("<Q", v)); d = lambda a, v: mu.mem_write(a, struct.pack("<I", v))
    M, HDR, N1, N2, ARM, PARTS, X40, MODEL, MGR, FACE, LIST, E1, E2, VTAB = [H + 0x1000 * i for i in range(14)]
    # arbol: header con root N1 (clave Arm) cuya derecha es N2 (clave Parts); hojas = header (nil)
    q(M + 0x18, HDR); q(HDR + 8, N1); mu.mem_write(HDR + 0x19, b"\x01")
    for n, k, v, l, r in ((N1, K_ARM, ARM, HDR, N2), (N2, K_PARTS, PARTS, HDR, HDR)):
        q(n, l); q(n + 0x10, r); mu.mem_write(n + 0x19, b"\x00"); q(n + 0x20, k); q(n + 0x28, v)
    assert K_ARM < K_PARTS
    q(ARM + 0x10, M); q(PARTS + 0x10, M); q(PARTS + 0x40, X40); q(X40 + 8, MODEL)
    d(ARM + 0x8c, 5); d(ARM + 0x88, 1); q(ARM + 0x60, FACE); mu.mem_write(ARM + 0xa2, b"\x00")
    q(ARM + 0x40, LIST); q(ARM + 0x48, LIST + 16); q(LIST, E1); q(LIST + 8, E2); q(E1, VTAB); q(E2, VTAB); q(VTAB + 0x28, VT)
    for i in range(6): q(MGR + 0x28 + 8 * i, 0x5000 + i); q(MGR + 0x88 + 8 * i, 0x6000 + i)
    q(MGR + 0x1b0, 0x7000)
    est = {"tiene_arm_mat": True, "cara_lista": True}
    llamadas = []
    nombre = {v: k for k, v in F.items()}; nombre[VT] = "visible"
    def gancho(mu, a, size, _):
        if a in nombre:
            r = lambda reg: mu.reg_read(reg)
            n = nombre[a]
            llamadas.append((n, r(X.UC_X86_REG_RCX), r(X.UC_X86_REG_RDX) & 0xffffffff, r(X.UC_X86_REG_R8) & 0xffffffff, r(X.UC_X86_REG_R9)))
            assert n == "vis_sigue" or r(X.UC_X86_REG_RSP) % 16 == 8, "pila desalineada al llamar a " + n
            if n == "buscar_mat": mu.reg_write(X.UC_X86_REG_RAX, 0xABC if (est["tiene_arm_mat"] and llamadas[-1][2] == ARM_MAT) else 0)
            if n == "mgr": mu.reg_write(X.UC_X86_REG_RAX, MGR)
            if n == "listo": mu.reg_write(X.UC_X86_REG_RAX, 0 if est["cara_lista"] else 1)
    mu.hook_add(U.UC_HOOK_CODE, gancho, begin=0x141600000, end=0x141c00000)
    FIN = H + 0xF0000; mu.mem_write(FIN, b"\xf4")
    def correr(entrada, rcx, rdx=0, r8=0):
        llamadas.clear()
        for reg in (X.UC_X86_REG_RBX, X.UC_X86_REG_RSI, X.UC_X86_REG_RDI, X.UC_X86_REG_R12, X.UC_X86_REG_R13, X.UC_X86_REG_R14, X.UC_X86_REG_R15, X.UC_X86_REG_RBP):
            mu.reg_write(reg, 0x1111 * (reg % 7 + 1))
        antes = [mu.reg_read(r) for r in (X.UC_X86_REG_RBX, X.UC_X86_REG_RSI, X.UC_X86_REG_RDI, X.UC_X86_REG_R12, X.UC_X86_REG_R13, X.UC_X86_REG_R14, X.UC_X86_REG_R15, X.UC_X86_REG_RBP)]
        sp = STK + 0x8000 - 8; q(sp, FIN); mu.reg_write(X.UC_X86_REG_RSP, sp)
        mu.reg_write(X.UC_X86_REG_RCX, rcx); mu.reg_write(X.UC_X86_REG_RDX, rdx); mu.reg_write(X.UC_X86_REG_R8, r8)
        mu.emu_start(BASE + entrada, FIN)
        despues = [mu.reg_read(r) for r in (X.UC_X86_REG_RBX, X.UC_X86_REG_RSI, X.UC_X86_REG_RDI, X.UC_X86_REG_R12, X.UC_X86_REG_R13, X.UC_X86_REG_R14, X.UC_X86_REG_R15, X.UC_X86_REG_RBP)]
        assert antes == despues, "registros no volatiles cambiados"
        assert mu.reg_read(X.UC_X86_REG_RSP) == sp + 8
        return [c for c in llamadas]
    ctr = lambda off: struct.unpack("<Q", mu.mem_read(BASE + ESTADO + off, 8))[0]
    d(BASE + ESTADO, 1)
    # 1) gancho del brazo, modelo unico, cara lista, tono 5
    c = correr(ent["brazo"], ARM)
    tex = [(x[2], x[3], x[4]) for x in c if x[0] == "poner_tex"]; vec = [(x[2], x[3], x[4]) for x in c if x[0] == "poner_vec"]
    assert c[0][0] == "arm_skin" and c[0][1] == ARM
    assert all(x[1] == MODEL for x in c if x[0] in ("poner_tex", "poner_vec"))
    assert tex == [(ARM_MAT, 0x7be81b61, FACE), (ARM_MAT, 0x7bcbb6cb, 0x7000), (TORSO_MAT, 0x7be81b61, 0x6004), (TORSO_MAT, 0x7bcbb6cb, 0x7000)], tex
    v5 = BASE + VEC + 5 * 32
    assert vec == [(ARM_MAT, 0x6fd70c2c, v5), (ARM_MAT, 0xd1661df2, v5 + 16), (TORSO_MAT, 0x6fd70c2c, v5), (TORSO_MAT, 0xd1661df2, v5 + 16)], vec
    assert struct.unpack("<8f", mu.mem_read(v5, 32))[0] > 4.8 and struct.unpack("<8f", mu.mem_read(v5, 32))[4] < 0.53
    assert not any(x[0] == "visible" for x in c) and ctr(0x30) == 1
    print("1 brazo: OK (cara, skin_dtm, torso_5, vectores del tono 5; no oculta)")
    # 2) cara sin cargar -> arm_5 del manager; tono 7 -> indice 0; bandera 0xa2 -> vector de unos
    est["cara_lista"] = False; d(ARM + 0x8c, 7); mu.mem_write(ARM + 0xa2, b"\x01")
    c = correr(ent["brazo"], ARM); tex = [(x[2], x[3], x[4]) for x in c if x[0] == "poner_tex"]; vec = [(x[2], x[3], x[4]) for x in c if x[0] == "poner_vec"]
    assert tex[0] == (ARM_MAT, 0x7be81b61, 0x5000) and tex[2] == (TORSO_MAT, 0x7be81b61, 0x6000), tex
    assert (ARM_MAT, 0xd18a371c, BASE + UNOS) in vec and len(vec) == 5
    print("2 brazo: OK (sin cara -> arm_1 por tono 7, unos con 0xa2)")
    est["cara_lista"] = True; d(ARM + 0x8c, 3); mu.mem_write(ARM + 0xa2, b"\x00")
    # 3) gancho de partes: aplica y oculta las 2 entradas
    c = correr(ent["partes"], PARTS)
    assert c[0][0] == "parts_mat" and [x[1] for x in c if x[0] == "visible"] == [E1, E2] and all(x[2] == 0 for x in c if x[0] == "visible")
    assert sum(1 for x in c if x[0] == "poner_tex") == 4 and ctr(0x38) == 1
    print("3 partes: OK (aplica y oculta 2 entradas)")
    # 4) brazo sin armar (+0x88 = 0): partes no aplica ni oculta
    d(ARM + 0x88, 0); c = correr(ent["partes"], PARTS); assert [x[0] for x in c] == ["parts_mat", "buscar_mat"], c; d(ARM + 0x88, 1)
    print("4 partes con brazo sin armar: OK (no hace nada)")
    # 5) visibilidad: corre el original (epilogo) y oculta
    c = correr(ent["vis"], ARM, 0, 1); assert [x[1] for x in c if x[0] == "visible"] == [E1, E2], c
    print("5 vis: OK")
    # 6) modelo sin arm_mat (solo torso): nada en ningun gancho
    est["tiene_arm_mat"] = False
    for e, a in ((ent["brazo"], ARM), (ent["partes"], PARTS), (ent["vis"], ARM)):
        c = correr(e, a); assert not any(x[0] in ("poner_tex", "poner_vec", "visible") for x in c), c
    est["tiene_arm_mat"] = True
    print("6 sin arm_mat: OK (no toca nada)")
    # 7) apagado: solo el original
    d(BASE + ESTADO, 0)
    for e, a in ((ent["brazo"], ARM), (ent["partes"], PARTS), (ent["vis"], ARM)):
        c = correr(e, a); assert not any(x[0] in ("poner_tex", "poner_vec", "visible", "buscar_mat") for x in c), c
    d(BASE + ESTADO, 1)
    print("7 apagado: OK")
    # 8) sin pieza extra (PartsUnit+0x40 = 0) y humano sin Parts en el mapa
    q(PARTS + 0x40, 0); c = correr(ent["brazo"], ARM); assert [x[0] for x in c] == ["arm_skin"], c; q(PARTS + 0x40, X40)
    q(N2 + 0x20, K_PARTS + 1); c = correr(ent["vis"], ARM); assert not any(x[0] == "visible" for x in c); q(N2 + 0x20, K_PARTS)
    print("8 sin pieza / sin Parts: OK")
    return cod, ent

if __name__ == "__main__" and "--probar" in sys.argv:
    probar()
