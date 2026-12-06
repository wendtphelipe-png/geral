"""Tiara com chifres no estilo do Loki (desenho próprio, para fantasia de uso pessoal).

Peças (todas para impressora de filamento):
  tiara.stl            arco que passa por cima da cabeça, com 2 bases para os chifres (imprime deitada, sem suporte)
  chifre.stl           chifre inteiro (imprimir 2): em pé sobre a base, com suporte orgânico "só na mesa"
  chifre_metade_A/B    o chifre cortado ao meio (imprimir 2 de cada): deitado, SEM suporte, depois colar
  pino.stl             pino de encaixe (imprimir 2 + 1 reserva): cola na tiara e no chifre
Uso: python gerar_chifres.py pasta_saida [P|M|G]
"""
import os
import sys

import numpy as np
import trimesh
from manifold3d import Manifold, Mesh

TAM = {"P": (72, 90), "M": (77, 96), "G": (82, 101)}   # meia-largura e altura internas do arco (mm)
BANDA_L, BANDA_E = 14.0, 4.0        # largura (frente-trás) e espessura da tiara
PINO = (10.0, 6.0, 16.0)            # pino de encaixe
FOLGA = 0.2
PROF = 8.5                          # profundidade de cada encaixe
X_CHIFRE = 24.0                     # distância de cada chifre ao centro
INCLINA = 16.0                      # chifres abertos para fora (graus)


def M(t):
    return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))


def T(m):
    mm = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mm.vert_properties)[:, :3], np.asarray(mm.tri_verts), process=True)


def tubo(pontos, secao, n_ang=56):
    """Malha fechada de um tubo ao longo de `pontos` (N x 3); secao(t, ang) -> (u, v) no plano normal."""
    N = len(pontos)
    tang = np.gradient(pontos, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    ref = np.array([1.0, 0, 0])                      # o chifre fica no plano YZ: X é sempre normal
    nrm = np.cross(tang, ref)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    bi = np.cross(nrm, tang)
    ang = np.linspace(0, 2 * np.pi, n_ang, endpoint=False)
    V = []
    for i in range(N):
        t = i / (N - 1)
        u, v = secao(t, ang)
        V.append(pontos[i] + np.outer(u, bi[i]) + np.outer(v, nrm[i]))
    V = np.vstack(V)
    F = []
    for i in range(N - 1):
        a, b = i * n_ang, (i + 1) * n_ang
        for j in range(n_ang):
            j2 = (j + 1) % n_ang
            F += [[a + j, b + j, b + j2], [a + j, b + j2, a + j2]]
    c0 = len(V); V = np.vstack([V, pontos[0], pontos[-1]])
    for j in range(n_ang):
        j2 = (j + 1) % n_ang
        F.append([c0, j2, j])
        F.append([c0 + 1, (N - 1) * n_ang + j, (N - 1) * n_ang + j2])
    m = trimesh.Trimesh(V, np.array(F), process=True)
    trimesh.repair.fix_winding(m); trimesh.repair.fix_normals(m)
    return m


def bezier(P, n):
    P = np.asarray(P, float); t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3) * P[0] + 3 * ((1 - t) ** 2) * t * P[1] + 3 * (1 - t) * t ** 2 * P[2] + t ** 3 * P[3]


def chifre():
    # curva no plano YZ (Y = para trás): sobe, varre para trás e a ponta volta a subir
    a = bezier([(0, 0, 0), (0, -6, 42), (0, 30, 84), (0, 54, 104)], 90)
    b = bezier([(0, 54, 104), (0, 70, 115), (0, 79, 134), (0, 76, 152)], 70)
    pts = np.vstack([a, b[1:]])

    def secao(t, ang):
        f = (1 - t) ** 0.9
        w = 13.0 * f + 0.7                     # meia-largura (no plano da curva)
        h = 8.0 * f + 0.7                      # meia-espessura (para os lados)
        crista = 1 + 0.16 * np.exp(-((np.abs(np.sin(ang)) - 1) ** 2) / 0.004)   # crista no meio de cada face
        sulco = 1 - 0.07 * np.exp(-((np.abs(np.cos(ang)) - 0.55) ** 2) / 0.004)  # dois sulcos de cada lado
        return w * np.cos(ang), h * np.sin(ang) * crista * sulco
    c = tubo(pts, secao)
    # base reta: corta 1 mm de baixo para a base ficar plana e grossa
    corte = Manifold.cube((200, 400, 400)).translate((-100, -200, 1.0))
    m = (M(c) ^ corte).translate((0, 0, -1.0))
    furo = Manifold.cube((PINO[1] + 2 * FOLGA, PINO[0] + 2 * FOLGA, PROF)).translate(
        (-(PINO[1] + 2 * FOLGA) / 2, -(PINO[0] + 2 * FOLGA) / 2, -0.01))
    return m - furo


def tiara(a, b):
    ang = np.linspace(-0.08 * np.pi, 1.08 * np.pi, 220)
    rm_a, rm_b = a + BANDA_E / 2, b + BANDA_E / 2
    pts = np.column_stack([rm_a * np.cos(ang), np.zeros_like(ang), rm_b * np.sin(ang)])
    pts[:, 2] -= 0                                                    # arco no plano XZ, Y = frente/trás

    def secao(t, angs):   # retângulo arredondado: largura BANDA_L (Y), espessura BANDA_E (radial)
        n = 4
        cu, su = np.cos(angs), np.sin(angs)
        u = (BANDA_E / 2) * np.sign(cu) * np.abs(cu) ** (2 / n)
        v = (BANDA_L / 2) * np.sign(su) * np.abs(su) ** (2 / n)
        return u, v
    # para o arco a "normal" de referência é Y: troca os eixos do tubo
    N = len(pts)
    tang = np.gradient(pts, axis=0); tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    yv = np.array([0, 1.0, 0]); rad = np.cross(yv, tang); rad /= np.linalg.norm(rad, axis=1, keepdims=True)
    na = 40; angs = np.linspace(0, 2 * np.pi, na, endpoint=False)
    u, v = secao(0, angs)
    V = np.vstack([pts[i] + np.outer(u, rad[i]) + np.outer(v, yv) for i in range(N)])
    F = []
    for i in range(N - 1):
        p, q = i * na, (i + 1) * na
        for j in range(na):
            j2 = (j + 1) % na
            F += [[p + j, q + j, q + j2], [p + j, q + j2, p + j2]]
    c0 = len(V); V = np.vstack([V, pts[0], pts[-1]])
    for j in range(na):
        j2 = (j + 1) % na
        F.append([c0, j2, j]); F.append([c0 + 1, (N - 1) * na + j, (N - 1) * na + j2])
    banda = trimesh.Trimesh(V, np.array(F), process=True)
    trimesh.repair.fix_winding(banda); trimesh.repair.fix_normals(banda)
    m = M(banda)
    # pontas arredondadas atrás das orelhas
    for s in (-1, 1):
        e = pts[0] if s < 0 else pts[-1]
        m = m + Manifold.sphere(BANDA_L / 2 * 0.62, 32).scale((BANDA_E / BANDA_L * 1.6, 1, BANDA_E / BANDA_L * 1.6)).translate(tuple(e))
    # bases dos chifres: blocos sobre o arco, topo plano inclinado para fora
    interno = Manifold.cylinder(60, 1.0, 1.0, 128).scale((a, b, 1)).rotate((90, 0, 0)).translate((0, 30, 0))
    for s in (-1, 1):
        x = s * X_CHIFRE
        z_ext = (b + BANDA_E) * np.sqrt(1 - (x / (a + BANDA_E)) ** 2)
        topo = z_ext + 7.0
        topo_el = Manifold.cylinder(0.6, 1.0, 1.0, 64).scale((7.6, 12.6, 1)).translate((0, 7, -0.6))   # casa com a base do chifre
        pe_el = Manifold.cylinder(0.6, 1.0, 1.0, 64).scale((6.0, 9.5, 1)).translate((0, 4, -14))
        bloco = Manifold.batch_hull([topo_el, pe_el])
        bloco = bloco.rotate((0, s * INCLINA, 0)).translate((x, 0, topo))
        furo = Manifold.cube((PINO[1] + 2 * FOLGA, PINO[0] + 2 * FOLGA, PROF + 0.01)).translate(
            (-(PINO[1] + 2 * FOLGA) / 2, -(PINO[0] + 2 * FOLGA) / 2 + 7, -PROF))
        furo = furo.rotate((0, s * INCLINA, 0)).translate((x, 0, topo))
        m = (m + (bloco - interno)) - furo
    # bloco central (enfeite + emenda): a tiara é impressa em 2 metades na resina
    zc = b + BANDA_E
    centro = Manifold.cube((22, BANDA_L, 10)).translate((-11, -BANDA_L / 2, zc - 5)) - interno
    m = m + centro
    return m, zc


def main(sai, tam="M"):
    os.makedirs(sai, exist_ok=True)
    a, b = TAM[tam]
    t, _ = tiara(a, b)
    c = chifre()
    pino = Manifold.cube(PINO).translate((-PINO[0] / 2, -PINO[1] / 2, 0))
    # ---- arquivos na posição de impressão ----
    tp = T(t)
    tp.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [1, 0, 0]))   # deitada: largura vira altura
    tp.apply_translation(-tp.bounds[0]); tp.export(os.path.join(sai, "tiara.stl"))
    ct = T(c); ct.apply_translation([0, 0, -ct.bounds[0, 2]]); ct.export(os.path.join(sai, "chifre.stl"))
    lado = Manifold.cube((50, 300, 300)).translate((0, -150, -10))
    for nome, metade, giro in (("A", c ^ lado, -90), ("B", c - lado, 90)):
        h = T(metade); h.apply_transform(trimesh.transformations.rotation_matrix(np.radians(giro), [0, 1, 0]))
        h.apply_translation(-h.bounds[0]); h.export(os.path.join(sai, f"chifre_metade_{nome}.stl"))
    pt = T(pino); pt.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0]))
    pt.apply_translation(-pt.bounds[0]); pt.export(os.path.join(sai, "pino.stl"))
    # ---- montagem para visualizar ----
    junt = [T(t)]
    for s in (-1, 1):
        x = s * X_CHIFRE
        z_ext = (b + BANDA_E) * np.sqrt(1 - (x / (a + BANDA_E)) ** 2)
        cc = T(c).copy(); cc.apply_translation([0, 7, 0])
        cc.apply_transform(trimesh.transformations.rotation_matrix(np.radians(s * INCLINA), [0, 1, 0]))
        cc.apply_translation([x, 0, z_ext + 7.0]); junt.append(cc)
    mont = trimesh.util.concatenate(junt); mont.export(os.path.join(sai, "montagem_previa.stl"))
    for f in ("tiara", "chifre", "chifre_metade_A", "chifre_metade_B", "pino"):
        m = trimesh.load(os.path.join(sai, f + ".stl"))
        print(f"{f}: {m.extents[0]:.0f} x {m.extents[1]:.0f} x {m.extents[2]:.0f} mm, fechada={m.is_watertight}, corpos={len(m.split(only_watertight=False))}")
    e = mont.extents
    print(f"montada (tamanho {tam}): {e[0]:.0f} de largura x {e[1]:.0f} de profundidade x {e[2]:.0f} mm de altura")




# ================= mesas para a Elegoo Mars 5 (resina) =================
MARS = (143.4, 89.6, 150.0)   # mesa útil x, y e altura máxima
MARGEM = 4.0


def maior(t):
    p = t.split(only_watertight=False)
    return max(p, key=lambda q: abs(q.volume)) if len(p) > 1 else t


def mars(sai, tam="M"):
    os.makedirs(sai, exist_ok=True)
    a, b = TAM[tam]
    m, zc = tiara(a, b)
    furo_c = Manifold.cube((11.0, 6.4, 6.4)).translate((-5.5, -3.2, zc - 3.2))      # emenda no centro
    m = m - furo_c
    meio = Manifold.cube((300, 300, 400)).translate((0, -150, -200))
    esq, dir_ = T(m - meio), T(m ^ meio)
    esq, dir_ = maior(esq), maior(dir_)
    ch = T(chifre())
    pino = T(Manifold.cube(PINO).translate((-PINO[0] / 2, -PINO[1] / 2, 0)))
    pino_c = T(Manifold.cube((10.6, 6.0, 6.0)).translate((-5.3, -3.0, -3.0)))
    # chifre: gira no próprio plano até caber na altura com folga
    melhor = None   # gira no próprio plano (X) e em volta de Z até caber em pé; os 2 chifres lado a lado em Y
    for gx in range(-30, 31, 2):
        for gz in range(60, 101, 5):
            c = ch.copy()
            c.apply_transform(trimesh.transformations.rotation_matrix(np.radians(gx), [1, 0, 0]))
            c.apply_transform(trimesh.transformations.rotation_matrix(np.radians(gz), [0, 0, 1]))
            e = c.extents
            if e[0] <= MARS[0] - 2 * MARGEM and 2 * e[1] + 8 <= MARS[1] - 2 * MARGEM and e[2] <= MARS[2] - 6:
                if melhor is None or e[2] < melhor[2]:
                    melhor = ((gx, gz), c, e[2])
    g, chg, _ = melhor
    # mesa 1: as 2 metades da tiara em pé + 3 pinos
    def no_canto(t, x, y):
        t = t.copy(); t.apply_translation([x - t.bounds[0, 0], y - t.bounds[0, 1], -t.bounds[0, 2]]); return t
    x0, y0 = -MARS[0] / 2 + MARGEM, -MARS[1] / 2 + MARGEM
    e1 = no_canto(esq, x0, y0)
    d1 = no_canto(dir_, x0, e1.bounds[1, 1] + 6)
    xs = max(e1.bounds[1, 0], d1.bounds[1, 0]) + 8
    pinos = [no_canto(pino, xs, y0), no_canto(pino, xs, y0 + 14), no_canto(pino_c, xs, y0 + 28)]
    mesa1 = trimesh.util.concatenate([e1, d1] + pinos)
    # mesa 2: os 2 chifres lado a lado
    c1 = no_canto(chg, x0, y0)
    c2 = no_canto(chg, x0, c1.bounds[1, 1] + 8)
    mesa2 = trimesh.util.concatenate([c1, c2])
    for nome, me in (("mesa_1_tiara_e_pinos", mesa1), ("mesa_2_chifres", mesa2)):
        me.export(os.path.join(sai, nome + ".stl"))
        e = me.extents
        cabe = e[0] <= MARS[0] and e[1] <= MARS[1] and e[2] <= MARS[2]
        print(f"{nome}: {e[0]:.0f} x {e[1]:.0f} x {e[2]:.0f} mm  cabe na Mars 5: {cabe}  (resina ~{me.volume / 1000:.0f} ml)")
    for nome, t in (("tiara_metade_esquerda", esq), ("tiara_metade_direita", dir_), ("chifre", ch), ("pino_chifre", pino), ("pino_centro", pino_c)):
        t.export(os.path.join(sai, nome + ".stl"))
        print(f"  {nome}: fechada={t.is_watertight}, {t.extents[0]:.0f} x {t.extents[1]:.0f} x {t.extents[2]:.0f} mm")
    print(f"chifre: girado {g[0]}° no próprio plano e {g[1]}° em volta do eixo vertical, para caber em pé na Mars 5")
    # montagem para prévia
    junt = [T(m)]
    for s in (-1, 1):
        x = s * X_CHIFRE
        z_ext = (b + BANDA_E) * np.sqrt(1 - (x / (a + BANDA_E)) ** 2)
        cc = ch.copy(); cc.apply_translation([0, 7, 0])
        cc.apply_transform(trimesh.transformations.rotation_matrix(np.radians(s * INCLINA), [0, 1, 0]))
        cc.apply_translation([x, 0, z_ext + 7.0]); junt.append(cc)
    mont = trimesh.util.concatenate(junt); mont.export(os.path.join(sai, "montagem_previa.stl"))
    e = mont.extents
    print(f"montada (tamanho {tam}): {e[0]:.0f} de largura x {e[1]:.0f} de profundidade x {e[2]:.0f} mm de altura")


if __name__ == "__main__":
    mars(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "M")
