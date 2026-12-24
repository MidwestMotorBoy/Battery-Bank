"""Dead short at PACK_P with the Linkdata 70P: time-domain model of Q101/Q102, F102 and RS101.

Replaces the scaled estimate in research_notes/protection-fets/model.py for the BSC007N04LS6:
  - Zth is read off Infineon Diagram 4 (single pulse), not scaled from another part;
  - the gate plateau follows Diagram 7 (about 3.3 V at 550 A), not a fixed 4.5 V;
  - junction temperature is the superposition of the whole power history.
Cell voltage is held at 4.2 V, so the current is on the high side of what a real cell delivers.
Usage: python short_circuit.py
"""
import numpy as np

V_CELLS = 16.8
R_REST = 8e-3        # nickel, 18 AWG leads, F102 (1-3 mohm), RS101 (1 mohm), copper; same as the 65E study
L_LOOP = 150e-9      # assumed
RDS_HOT = 0.70e-3 * 1.3
R_GATE = 6e3         # 5.1k (R109/R111) plus the gauge pin
C_ON = 8.9e-9        # (Qg 94 nC at 10 V - 45 nC at 4.5 V) / 5.5 V
C_GS = 17e-9 / 2.6   # Qgs over the 50 A plateau
VGS0 = 12.0          # BQ40Z50 V(FETON) max at VBAT >= 4.92 V
T_START = 50.0       # a warm pack
SHUNT = 1e-3
R_GATE_SLOW = 26e3   # scaled to the datasheet's 300 us max DSG fall time (40 us typ) into 4.7 nF

T_Z = np.array([1e-7, 1e-6, 2e-6, 5e-6, 1e-5, 2e-5, 5e-5, 1e-4, 2e-4, 5e-4, 1e-3])
Z = np.array([.0013, .004, .0060, .0110, .0175, .0275, .0445, .062, .087, .145, .215])   # K/W, Diagram 4
VG = np.array([1.8, 2.4, 2.6, 2.8, 3.0, 3.2, 3.4, 3.6, 3.8, 4.0])
ID = np.array([0, 15, 70, 160, 280, 420, 600, 820, 1050, 1290])                          # Diagram 7, 25 C


def zth(t):
    return np.exp(np.interp(np.log(np.maximum(t, 1e-7)), np.log(T_Z), np.log(Z)))


def heat(t, p):
    """Peak junction rise: sum of power steps times Zth(time since step)."""
    dp = np.diff(p, prepend=0.0)
    return max(float(np.sum(dp[:i] * zth(t[i] - t[:i]))) for i in range(10, len(t), 10))


def short(r_cell, delay, detect=15e-6, r_rest=R_REST, qgd=11.2e-9, r_gate=R_GATE):
    r = 4 * r_cell + r_rest + RDS_HOT               # Q102's own resistance is added below
    c_gd = qgd / 17.0
    dt, i, vgs, vds, t = 5e-8, 0.0, VGS0, 0.0, 0.0
    out, off_at = [], None
    while t < 1.5e-3:
        if off_at is None and i * SHUNT > 0.1333:
            off_at = t + detect + delay
        isat = np.interp(vgs, VG, ID)
        linear = vds > 0.0 or isat < i
        if off_at is not None and t >= off_at:
            if not linear:
                vgs -= vgs / r_gate / C_ON * dt
            else:
                # the channel carries what the gate allows; the difference charges Cgd and the loop
                i_loop = max((V_CELLS - vds) / r, 0.0)
                gm = max(np.interp(vgs + .05, VG, ID) - np.interp(vgs - .05, VG, ID), 1.0) / 0.1
                # follow the load line: dVgs = -dVds / (r gm), gate current feeds Cgs and Cgd
                ig = vgs / r_gate
                dvds = ig * dt / (c_gd + C_GS / (r * gm))
                vds = min(vds + dvds, V_CELLS)
                vgs -= dvds / (r * gm)
                i = i_loop
        if not linear:
            i += (V_CELLS - i * (r + RDS_HOT)) / L_LOOP * dt
        out.append((t, i, i * (vds + (i * RDS_HOT if vds < i * RDS_HOT else 0.0)), vds))
        t += dt
        if vds >= 0.97 * V_CELLS:
            break
    t, i, p, vds = map(np.array, zip(*out))
    lin = vds > 0
    k = 10
    q101 = i ** 2 * RDS_HOT
    return dict(ipk=i.max(), t_on=(t[~lin][-1]) * 1e6, t_lin=lin.sum() * dt * 1e6, e_lin=p[lin].sum() * dt * 1e3,
                p_lin=p[lin].max(), dT102=heat(t[::k], p[::k]), dT101=heat(t[::k], q101[::k]),
                i2t=(i ** 2).sum() * dt, e_sh=(i ** 2).sum() * dt * SHUNT * 1e3, trace=(t, i, vds))


CASES = [("65E datasheet max 8 mohm (the 2026-10 study)", 8.0, 8), ("65E measured 5.2", 5.2, 8),
         ("70P datasheet max 5.5", 5.5, 8), ("70P measured 4.98", 4.98, 8), ("70P lowest seen 4.46, rest 6", 4.46, 6)]

if __name__ == "__main__":
    print(f"{'case':46s} {'SCD1':>5s} {'det':>4s} {'Ipk':>5s} {'on us':>6s} {'lin us':>6s} {'E mJ':>5s} {'Ppk':>6s}"
          f" {'Q102 K':>7s} {'Q101 K':>7s} {'I2t':>5s} {'shunt mJ':>8s}")
    for name, rc, rr in CASES:
        for delay, det, qgd, rg in ((61e-6, 15e-6, 11.2e-9, R_GATE), (0, 15e-6, 11.2e-9, R_GATE),
                                     (61e-6, 160e-6, 17e-9, R_GATE), (61e-6, 160e-6, 17e-9, R_GATE_SLOW), (0, 160e-6, 17e-9, R_GATE_SLOW)):
            s = short(rc * 1e-3, delay, det, rr * 1e-3, qgd, rg)
            print(f"{name:46s} {delay*1e6:5.0f} {det*1e6:4.0f}{'s' if rg > R_GATE else ' '} {s['ipk']:5.0f} {s['t_on']:6.0f} {s['t_lin']:6.1f}"
                  f" {s['e_lin']:5.1f} {s['p_lin']:6.0f} {s['dT102']:7.0f} {s['dT101']:7.0f} {s['i2t']:5.0f} {s['e_sh']:8.0f}")
