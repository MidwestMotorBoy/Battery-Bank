"""4-node shells: the circuit board (layered, /PROP/SH_SANDW) and thin skins (/PROP/SHELL with one point).

Copied from OpenCourant's QEPH element (Ishell 24), so stiffness, wave speed, time step and strains match it:
  - mean strain rates on the current geometry (large strain, Ismstr 2) in a frame that turns with the element, the second-order
    correction for rotation inside a step, and the projection that keeps warped elements free of rigid-body strain;
  - layers in plane stress, J2 with yield A + B eps^n (LAW27 and LAW2: radial return with thickness fixed, as Iplas 0);
  - transverse shear with factor 5/6 for a sandwich and none for a one-point shell;
  - physical hourglass stiffness (12 stress terms) with its yield limiter, plus the small viscous part (dn 0.015);
  - membrane viscosity dm (0.05 sandwich, 0.015 single layer), lumped mass and rotary inertia, nodal stiffness for the time step;
  - /DAMP/FREQUENCY_RANGE as the viscous layer stress OpenCourant uses. Loads must not damp shell nodes a second time.
    For LAW2 it shrinks with the tangent factor Et = H/(H+E) while a layer yields; for LAW27 it does not. The energy it takes is
    counted as internal, as OpenCourant does;
Simplified or left out:
  - strain rate terms, failure and cracks (the deck switches them off with huge strains; anything reachable raises);
  - no drilling stiffness (the source has none either by default), thickness change is only reported (Ithick 0);
  - triangles (4th node = 3rd) run as collapsed quads with a third of the mass on each corner; exact for constant strain and curvature.
    Against OpenCourant a plate of them has the same peak deflection within 0.1 %, but 4 % rms over the motion and 14 % rms in strain. None of the present decks has one.
Strain is the sum of increments in the turning frame, as OpenCourant writes to /ANIM/SHELL/TENS/STRAIN.
"""
from types import SimpleNamespace as NS
import numpy as np, warp as wp
import core

_K = {}


def make(real):
    if real in _K: return _K[real]
    T = core.types(real); R = real; vec3 = T.vec3; vec4 = T.vec4
    vec5 = wp.types.vector(5, real); vec7 = wp.types.vector(7, real); vec8 = wp.types.vector(8, real); vec12 = wp.types.vector(12, real)
    m34 = wp.types.matrix((3, 4), real); D = wp.float64

    @wp.struct
    class Sec:                      # one section (property + materials)
        nl: wp.int32; tt: real; rho: real; a11: real; a12: real; a11r: real; g: real; shf: real; ssp: real; dm: real; dn: real
        thin: wp.int32              # one integration point: no bending
        law2: wp.int32

    @wp.func
    def sl(n: vec3): return n / wp.length(n)

    @wp.func
    def solve(d: vec3, o: vec3, b: vec3):
        """x = D^-1 b for the symmetric matrix with diagonal d and off-diagonals o = (12, 13, 23)"""
        c0 = d[1] * d[2] - o[2] * o[2]; c1 = o[1] * o[2] - o[0] * d[2]; c2 = o[0] * o[2] - o[1] * d[1]
        c3 = d[0] * d[2] - o[1] * o[1]; c4 = o[0] * o[1] - d[0] * o[2]; c5 = d[0] * d[1] - o[0] * o[0]
        i = R(1.0) / (d[0] * c0 + o[0] * c1 + o[1] * c2)
        return vec3(c0 * b[0] + c1 * b[1] + c2 * b[2], c1 * b[0] + c3 * b[1] + c4 * b[2], c2 * b[0] + c4 * b[1] + c5 * b[2]) * i

    @wp.kernel(module="unique", enable_backward=False)
    def shell(con: wp.array2d(dtype=wp.int32), sec: wp.array(dtype=wp.int32), S: wp.array(dtype=Sec), lt: wp.array2d(dtype=real), lz: wp.array2d(dtype=real),
              lE: wp.array2d(dtype=real), lnu: wp.array2d(dtype=real), lp: wp.array2d(dtype=vec4),
              x0: wp.array(dtype=vec3), u: wp.array(dtype=vec3), v: wp.array(dtype=vec3), w: wp.array(dtype=vec3),
              fo: wp.array(dtype=vec5), mm: wp.array(dtype=vec3), es: wp.array(dtype=vec8), hg: wp.array(dtype=vec12), dth: wp.array(dtype=real),
              sig: wp.array2d(dtype=vec5), pla: wp.array2d(dtype=real), en: wp.array2d(dtype=wp.float64),
              dref: wp.array(dtype=wp.int32), dpar: wp.array2d(dtype=vec3), dtim: wp.array2d(dtype=wp.float64), hv: wp.array3d(dtype=vec7),
              t: wp.float64, dt: real, want_k: wp.int32,
              f: wp.array(dtype=vec3), mo: wp.array(dtype=vec3), k: wp.array(dtype=real), kr: wp.array(dtype=real)):
        e = wp.tid(); s = S[sec[e]]; h = s.tt
        n1 = con[e, 0]; n2 = con[e, 1]; n3 = con[e, 2]; n4 = con[e, 3]
        O = R(0.0); I = R(1.0); H = R(0.5); Q = R(0.25)
        # ---- frame and geometry, from differences only
        d2 = (x0[n2] - x0[n1]) + (u[n2] - u[n1]); d3 = (x0[n3] - x0[n1]) + (u[n3] - u[n1]); d4 = (x0[n4] - x0[n1]) + (u[n4] - u[n1])
        rr = d2 + d3 - d4; ss = d3 + d4 - d2
        e3 = wp.cross(rr, ss); A = wp.length(e3) * Q; e3 = e3 / (R(4.0) * A); aa = I / A
        e1 = sl(rr * wp.sqrt(wp.dot(ss, ss) / wp.dot(rr, rr)) + wp.cross(ss, e3)); e2 = wp.cross(e3, e1)
        X2 = wp.dot(e1, d2); X3 = wp.dot(e1, d3); X4 = wp.dot(e1, d4); Y2 = wp.dot(e2, d2); Y3 = wp.dot(e2, d3); Y4 = wp.dot(e2, d4)
        gx = Q * (X2 + X3 + X4); gy = Q * (Y2 + Y3 + Y4); z1 = -Q * wp.dot(e3, d2 + d3 + d4)
        cx = vec4(-gx, X2 - gx, X3 - gx, X4 - gx); cy = vec4(-gy, Y2 - gy, Y3 - gy, Y4 - gy)
        x13 = H * (cx[0] - cx[2]); x24 = H * (cx[1] - cx[3]); y13 = H * (cy[0] - cy[2]); y24 = H * (cy[1] - cy[3])
        mx13 = H * (cx[0] + cx[2]); mx23 = H * (cx[1] + cx[2]); mx34 = H * (cx[2] + cx[3])
        my13 = H * (cy[0] + cy[2]); my23 = H * (cy[1] + cy[2]); my34 = H * (cy[2] + cy[3])
        L13 = x13 * x13 + y13 * y13; L24 = x24 * x24 + y24 * y24; Lm = wp.max(L13, L24)
        # ---- velocities in the frame, with the second-order correction for the rotation during the step
        va = v[n1] - v[n3]; vb = v[n2] - v[n4]; vc = (v[n1] - v[n2]) + (v[n3] - v[n4])
        a1 = wp.dot(e1, va); a2 = wp.dot(e2, va); a3 = wp.dot(e3, va)
        b1 = wp.dot(e1, vb); b2 = wp.dot(e2, vb); b3 = wp.dot(e3, vb)
        h1 = wp.dot(e1, vc); h2 = wp.dot(e2, vc); h3 = wp.dot(e3, vc)
        q1 = w[n1]; q2 = w[n2]; q3 = w[n3]; q4 = w[n4]
        r1 = vec4(wp.dot(e1, q1), wp.dot(e1, q2), wp.dot(e1, q3), wp.dot(e1, q4))
        r2 = vec4(wp.dot(e2, q1), wp.dot(e2, q2), wp.dot(e2, q3), wp.dot(e2, q4))
        ry = H * dt * (y24 * a3 - y13 * b3) * aa; rx = H * dt * (x13 * b3 - x24 * a3) * aa
        z_1 = O; z_2 = O
        if wp.abs(x13 - x24) > R(1.0e-10): z_1 = Q * dt * (a2 - b2) / (x13 - x24)
        if wp.abs(y13 + y24) > R(1.0e-10): z_2 = Q * dt * (a1 + b1) / (y13 + y24)
        a1o = a1; b1o = b1; h1o = h1
        a1 = a1 - ry * a3 - z_1 * a2; b1 = b1 - ry * b3 - z_1 * b2; h1 = h1 - ry * h3 - z_1 * h2
        a2 = a2 - rx * a3 - z_2 * a1o; b2 = b2 - rx * b3 - z_2 * b1o; h2 = h2 - rx * h3 - z_2 * h1o
        # ---- warped element: take the rigid-body part out (and put the forces back in balance at the end)
        warp = z1 * z1 >= H * (L13 + L24) * R(1.0e-8) and s.thin == 0
        nv = m34(); db = m34(); di = vec3(I, I, I); do = vec3(O, O, O)
        if not warp: z1 = O
        else:
            A4 = Q * A
            s1 = mx13 * y24 - my13 * x24; s2 = mx13 * y13 - my13 * x13
            v1 = sl(vec3(-z1 * y24, z1 * x24, A4 + s1)); v2 = sl(vec3(-z1 * y13, z1 * x13, A4 + s2))
            v3 = sl(vec3(z1 * y24, -z1 * x24, A4 - s1)); v4 = sl(vec3(z1 * y13, -z1 * x13, A4 - s2))
            nv = wp.matrix_from_cols(v1, v2, v3, v4)
            xx = wp.dot(cx, cx); yy = wp.dot(cy, cy); zz = R(4.0) * z1 * z1; xy = wp.dot(cx, cy)
            xz = (cx[0] - cx[1] + cx[2] - cx[3]) * z1; yz = (cy[0] - cy[1] + cy[2] - cy[3]) * z1
            nn = nv @ wp.transpose(nv)
            di = vec3(yy + zz + R(4.0) - nn[0, 0], xx + zz + R(4.0) - nn[1, 1], xx + yy + R(4.0) - nn[2, 2])
            do = vec3(-xy - nn[0, 1], -xz - nn[0, 2], -yz - nn[1, 2])
            db = wp.matrix_from_cols(solve(di, do, v1), solve(di, do, v2), solve(di, do, v3), solve(di, do, v4))
            r3 = vec4(wp.dot(e3, q1), wp.dot(e3, q2), wp.dot(e3, q3), wp.dot(e3, q4)); one = vec4(I, I, I, I)
            ar = vec3(-z1 * h2 + y13 * a3 + y24 * b3 + my13 * h3 + wp.dot(r1, one), z1 * h1 - x13 * a3 - x24 * b3 - mx13 * h3 + wp.dot(r2, one),
                      x13 * a2 + x24 * b2 + mx13 * h2 - y13 * a1 - y24 * b1 - my13 * h1 + wp.dot(r3, one))
            ad = vec4(); dbad = vec3()
            for j in range(4):
                ad[j] = nv[0, j] * r1[j] + nv[1, j] * r2[j] + nv[2, j] * r3[j]
                dbad += vec3(db[0, j], db[1, j], db[2, j]) * ad[j]
            al = solve(di, do, ar) - dbad; c = R(2.0) * al[2]; F = R(4.0)
            for j in range(4):
                ld = ad[j] + nv[0, j] * dbad[0] + nv[1, j] * dbad[1] + nv[2, j] * dbad[2] - (db[0, j] * ar[0] + db[1, j] * ar[1] + db[2, j] * ar[2])
                r1[j] = r1[j] - al[0] - nv[0, j] * ld; r2[j] = r2[j] - al[1] - nv[1, j] * ld
            a1 += c * y13; b1 += c * y24; h1 += F * (al[2] * my13 - z1 * al[1])
            a2 -= c * x13; b2 -= c * x24; h2 -= F * (al[2] * mx13 - z1 * al[0])
            a3 -= R(2.0) * (y13 * al[0] - x13 * al[1]); b3 -= R(2.0) * (y24 * al[0] - x24 * al[1]); h3 += F * (mx13 * al[1] - my13 * al[0])
        a1 *= aa; a2 *= aa; a3 *= aa; b1 *= aa; b2 *= aa; b3 *= aa; h1 *= Q; h2 *= Q; h3 *= Q
        # ---- strain and curvature rates, hourglass rates
        p1 = (r1[0] - r1[2]) * aa; p2 = (r2[0] - r2[2]) * aa; g1 = (r1[1] - r1[3]) * aa; g2 = (r2[1] - r2[3]) * aa
        s1_ = (r1[0] + r1[1] + r1[2] + r1[3]) * aa; s2_ = (r2[0] + r2[1] + r2[2] + r2[3]) * aa
        k1 = Q * (r1[0] - r1[1] + r1[2] - r1[3]); k2 = Q * (r2[0] - r2[1] + r2[2] - r2[3])
        d_1 = y24 * a1 - y13 * b1; d_2 = x13 * b2 - x24 * a2; bx = y24 * a2 - y13 * b2; by = x13 * b1 - x24 * a1; d_3 = bx + by
        d_6 = y24 * p2 - y13 * g2; d_7 = x24 * p1 - x13 * g1; bxr = y13 * g1 - y24 * p1; byr = x13 * g2 - x24 * p2; d_8 = bxr + byr
        bc = a3 - my13 * p1 + mx13 * p2; bd = b3 + my13 * g1 - mx13 * g2
        d_4 = y24 * bc - y13 * bd + Q * A * s2_; d_5 = x13 * bd - x24 * bc - Q * A * s1_
        G1 = h1 - mx13 * d_1 - my13 * by + (y24 * a3 - y13 * b3) * z1; G2 = h2 - mx13 * bx - my13 * d_2 + (x13 * b3 - x24 * a3) * z1
        G3 = k2 - mx13 * d_6 - my13 * byr; G4 = -k1 - mx13 * bxr - my13 * d_7
        G5 = R(4.0) * (R(4.0) * h3 - (my13 * s1_ - my23 * (p1 + g1) + mx23 * (p2 + g2) - mx13 * s2_) * A)
        G6 = R(4.0) * (R(4.0) * h3 - (my13 * s1_ - my34 * (p1 - g1) + mx34 * (p2 - g2) - mx13 * s2_) * A)
        c = R(4.0) * z1 * aa
        d_6 += (x13 * a1 - x24 * b1) * c; d_7 += (y13 * a2 - y24 * b2) * c; d_8 += (x13 * a2 - x24 * b2 + y13 * a1 - y24 * b1) * c
        ex = d_1 * dt; ey = d_2 * dt; gxy = d_3 * dt; gyz = d_5 * dt; gxz = d_4 * dt; kx = d_6 * dt; ky = d_7 * dt; kxy = d_8 * dt
        es[e] = es[e] + vec8(ex, ey, gxy, gyz, gxz, kx, ky, kxy)
        # ---- layers
        F0 = fo[e]; M0 = mm[e]; F1 = vec5(); M1 = vec3(); fac1 = O; fac2 = I; sy = R(1.0e30); dz = O
        if s.law2 == 1: sy = O
        dr = dref[e]; active = False
        if dr >= 0: active = t >= dtim[dr, 0] and t <= dtim[dr, 1] and dt > O
        for i in range(s.nl):
            z = lz[sec[e], i]; E = lE[sec[e], i]; nu = lnu[sec[e], i]; p = lp[sec[e], i]; g = E / (R(2.0) * (I + nu)); c11 = E / (I - nu * nu)
            dx = ex + z * kx; dy = ey + z * ky; dxy = gxy + z * kxy
            q = sig[e, i]; gs = g * s.shf
            q = q + vec5(c11 * (dx + nu * dy), c11 * (dy + nu * dx), g * dxy, gs * gyz, gs * gxz)
            pl = pla[e, i]; vm = wp.sqrt(q[0] * q[0] + q[1] * q[1] - q[0] * q[1] + R(3.0) * q[2] * q[2])
            yld = p[0]
            if p[1] != O:
                if p[2] == I: yld = p[0] + p[1] * pl
                elif pl > O: yld = p[0] + p[1] * wp.pow(pl, p[2])
            yld = wp.min(yld, p[3]); ez = O; et = I; dp = O
            if vm > yld:
                r = yld / vm; q[0] *= r; q[1] *= r; q[2] *= r; dp = (vm - yld) / E; ez = dp * H * (q[0] + q[1]) / yld; pla[e, i] = pl + dp
            if s.law2 == 0 or dp > O:                # LAW27 lowers the tangent factor in elastic steps too; kept, the hourglass terms use it
                if s.law2 == 1: pl = pl + dp
                hh = O
                if yld < p[3] and p[1] != O:
                    hh = p[2] * p[1]
                    if p[2] != I: hh = hh * wp.pow(pl + R(1.0e-7), p[2] - I)
                et = hh / (hh + E)
            sig[e, i] = q
            fac1 += et / R(float(s.nl)); fac2 = wp.min(fac2, et)
            if s.law2 == 1: sy += yld / R(float(s.nl))
            else: sy = wp.min(sy, yld)
            dz += lt[sec[e], i] * (-(dx + dy) * nu - (I - R(2.0) * nu) * ez) / (I - nu)
            if active:                               # frequency-range damping: three Maxwell branches per layer
                dd = I
                if s.law2 == 1: dd = et
                q3_ = O; q4_ = O; q5_ = O; s1 = O; s2 = O; sh3 = O; shp = O; b_ = O; bk = O
                for j in range(3):
                    hj = hv[dr, i, j]; pj = dpar[dr, j]; ea = wp.exp(-pj[1] * dt); eh = wp.exp(-H * pj[1] * dt) * dd * pj[0]
                    b_ += R(2.0) * eh * g; bk += eh * E; sh3 += ea * (hj[2] - hj[6])
                wz = O
                if R(2.0) * b_ + R(3.0) * bk > O: wz = (-sh3 + (b_ / R(3.0) - bk) * (dx + dy)) / (R(2.0) * b_ / R(3.0) + bk)
                av = (dx + dy + wz) / R(3.0)
                for j in range(3):
                    hj = hv[dr, i, j]; pj = dpar[dr, j]; ea = wp.exp(-pj[1] * dt); eh = wp.exp(-H * pj[1] * dt) * dd * pj[0]; bg = R(2.0) * eh * g
                    hj = hj * ea + vec7(bg * (dx - av), bg * (dy - av), bg * (wz - av), H * bg * dxy, H * bg * gyz, H * bg * gxz, -R(3.0) * eh * E * av)
                    hv[dr, i, j] = hj
                    s1 += hj[0] - hj[6]; s2 += hj[1] - hj[6]; q3_ += hj[3]; q4_ += hj[4]; q5_ += hj[5]
                q = q + vec5(s1, s2, q3_, q4_, q5_)
            wt = lt[sec[e], i] / h; F1 += q * wt; M1 += vec3(q[0], q[1], q[2]) * (wt * z / h)
        if s.thin == 1: M1 = vec3()
        dth[e] = dth[e] + dz
        if dt > O:
            c = R(1.414) * s.dm * s.ssp * wp.sqrt(A) * s.rho / dt
            F1 = F1 + vec5(c * (ex + H * ey), c * (ey + H * ex), c * gxy / R(3.0), O, O)
        fo[e] = F1; mm[e] = M1
        F0 = F0 + F1; M0 = M0 + M1
        E1 = H * A * h * (F0[0] * ex + F0[1] * ey + F0[2] * gxy + F0[3] * gyz + F0[4] * gxz)
        E1 += H * A * h * h * (M0[0] * kx + M0[1] * ky + M0[2] * kxy)
        # ---- nodal stiffness for the time step
        if want_k == 1:
            c1 = wp.length(rr); c2 = wp.length(ss)
            hs = wp.max(wp.abs(cx[1] * cy[3] - cy[1] * cx[3]), wp.abs(cx[0] * cy[2] - cy[0] * cx[2])) * aa
            f1 = wp.min(H, Q * (wp.max(c1, c2) / wp.min(c1, c2) - I)) + I
            f2 = R(3.413) * wp.max(O, R(4.0) * A / (c1 * c2) - R(0.7071)); f2 = R(0.78) + R(0.22) * f2 * f2 * f2
            vx = wp.max(s.dm, s.dn); LL = A / wp.sqrt(R(2.0) * f1 * f2 * (R(1.25) + hs) * Lm) * (wp.sqrt(I + vx * vx) - vx)
            c = H * A * h / (LL * LL); kt = c * s.a11; kq = kt * (h * h + A) / R(12.0)
            if s.thin == 0: kq = c * (s.a11r * h * h + s.a11 * A) / R(12.0)
            c1 = wp.sqrt(L24 / Lm); c2 = wp.sqrt(L13 / Lm)
            k[n1] += kt * c1; k[n2] += kt * c2; k[n3] += kt * c1; k[n4] += kt * c2
            kr[n1] += kq * c1; kr[n2] += kq * c2; kr[n3] += kq * c1; kr[n4] += kq * c2
        # ---- constant part of the nodal forces. Columns: 1, 2 = difference over each diagonal, 3, 4 = hourglass and common part
        h2_ = h * h
        VF = m34(); VM = m34()
        VF[0, 0] = h * (y24 * F1[0] - x24 * F1[2]); VF[1, 0] = h * (y24 * F1[2] - x24 * F1[1]); VF[2, 0] = h * (y24 * F1[4] - x24 * F1[3])
        VF[0, 1] = h * (x13 * F1[2] - y13 * F1[0]); VF[1, 1] = h * (x13 * F1[1] - y13 * F1[2]); VF[2, 1] = h * (x13 * F1[3] - y13 * F1[4])
        VM[0, 0] = h2_ * (x24 * M1[1] - y24 * M1[2]) - my13 * VF[2, 0]; VM[1, 0] = h2_ * (y24 * M1[0] - x24 * M1[2]) + mx13 * VF[2, 0]
        VM[0, 1] = h2_ * (y13 * M1[2] - x13 * M1[1]) + my13 * VF[2, 1]; VM[1, 1] = h2_ * (x13 * M1[2] - y13 * M1[0]) - mx13 * VF[2, 1]
        c = (my34 * mx23 - my23 * mx34) * h
        VM[0, 2] = -c * F1[3]; VM[1, 2] = c * F1[4]; VM[0, 3] = VM[0, 2]; VM[1, 3] = VM[1, 2]
        c = h2_ * z1 * R(4.0) * aa
        VF[0, 0] += c * (x13 * M1[0] + y13 * M1[2]); VF[1, 0] += c * (y13 * M1[1] + x13 * M1[2])
        VF[0, 1] -= c * (x24 * M1[0] + y24 * M1[2]); VF[1, 1] -= c * (y24 * M1[1] + x24 * M1[2])
        # ---- hourglass
        D1 = G1 * dt; D2 = G2 * dt; D3 = G3 * dt; D4 = G4 * dt; D5 = G5 * dt; D6 = G6 * dt
        c = R(4.0) * aa; hx = c * my34; hy = c * mx34; hxk = c * my23; hyk = c * mx23; gs = s.g * s.shf / R(64.0); A1 = s.a11; A2 = s.a12
        dg = vec12(A1 * hx * D1 - A2 * hy * D2, A1 * hy * D2 - A2 * hx * D1, A1 * hx * D3 - A2 * hy * D4, A1 * hy * D4 - A2 * hx * D3,
                   gs * hx * D5, gs * hy * D5, A1 * hxk * D1 - A2 * hyk * D2, A1 * hyk * D2 - A2 * hxk * D1,
                   A1 * hxk * D3 - A2 * hyk * D4, A1 * hyk * D4 - A2 * hxk * D3, gs * hxk * D6, gs * hyk * D6)
        q_ = hg[e]; C6 = h2_ / R(12.0); fv = R(3.464)
        if s.thin == 1: C6 = O; fv = O
        esx = (my34 * q_[0] + my23 * q_[6]) * D1 + (mx23 * q_[7] + mx34 * q_[1]) * D2
        emx = ((my34 * q_[2] + my23 * q_[8]) * D3 + (mx23 * q_[9] + mx34 * q_[3]) * D4) * C6
        E1 += H * h * R(4.0 / 3.0) * (esx + Q * ((my34 * q_[4] + mx34 * q_[5]) * D5 + (my23 * q_[10] + mx23 * q_[11]) * D6) + emx)
        q_ = q_ + dg
        if sy < R(0.9e30):
            uf = wp.abs(wp.min(fac1, fac2) - I); sy2 = sy * sy; n0 = O; sv = O; tiny = R(1.0e-18)
            if uf < tiny:
                c = R(0.85); n0 = F1[0] * F1[0] + F1[1] * F1[1] - F1[0] * F1[1] + R(3.0) * F1[2] * F1[2]
                m0 = M1[0] * M1[0] + M1[1] * M1[1] - M1[0] * M1[1] + R(3.0) * M1[2] * M1[2]
                xa = c * q_[0]; ya = c * q_[1]; xk = c * q_[6]; yk = c * q_[7]
                n0 += xa * xa + ya * ya - xa * ya + xk * xk + yk * yk - xk * yk + wp.abs(xa * (R(2.0) * xk - yk) + ya * (R(2.0) * yk - xk))
                c = R(0.85) * h / R(16.0); xa = c * q_[2]; ya = c * q_[3]; xk = c * q_[8]; yk = c * q_[9]
                m0 += xa * xa + ya * ya - xa * ya + xk * xk + yk * yk - xk * yk + wp.abs(xa * (R(2.0) * xk - yk) + ya * (R(2.0) * yk - xk))
                sv = n0 + R(25.0) * m0
            if uf >= tiny or sv > sy2:
                H1 = wp.max(R(0.999) * wp.min(n0 / wp.max(sy2, tiny), I), I - fac1); H2 = wp.max(R(0.999), I - fac2)
                if esx < O: H1 = O
                if emx < O: H2 = O
                q_[0] -= H1 * dg[0]; q_[1] -= H1 * dg[1]; q_[6] -= H1 * dg[6]; q_[7] -= H1 * dg[7]
                q_[2] -= H2 * dg[2]; q_[3] -= H2 * dg[3]; q_[8] -= H2 * dg[8]; q_[9] -= H2 * dg[9]
        hg[e] = q_
        c = R(4.0 / 3.0)
        S1 = (my34 * q_[0] + my23 * q_[6]) * c; S2 = (mx23 * q_[7] + mx34 * q_[1]) * c
        B1 = (my34 * q_[2] + my23 * q_[8]) * c; B2 = -(mx23 * q_[9] + mx34 * q_[3]) * c
        T5 = (my34 * q_[4] + mx34 * q_[5]) * c * h; T6 = (my23 * q_[10] + mx23 * q_[11]) * c * h
        E1 += H * ((S1 * D1 + S2 * D2) * h + Q * (T5 * D5 + T6 * D6) + C6 * h * (B1 * D3 - B2 * D4))
        # viscous hourglass part
        hvl = s.dn * wp.sqrt(s.rho * A); y0 = my23 * my23; y1 = my34 * my34; y2 = mx23 * mx23; y3 = mx34 * mx34; c = R(5.333) * aa * hvl
        c1 = wp.sqrt(A1); c2 = wp.sqrt(A2)
        cxx = c1 * c * (y1 + y0); cyy = c1 * c * (y2 + y3); cxy = -c2 * c * (my34 * mx34 + my23 * mx23)
        S1v = cxx * G1 + cxy * G2; S2v = cyy * G2 + cxy * G1; B1v = (cxx * G3 + cxy * G4) * fv; B2v = -(cyy * G4 + cxy * G3) * fv
        c = hvl * wp.sqrt(s.g * s.shf / R(12.0)) * h * aa
        T5v = (y1 + y3) * c * G5; T6v = (y2 + y0) * c * G6
        Ev = (S1v * D1 + S2v * D2) * h + (B1v * D3 - B2v * D4) * h * C6 + Q * (T5v * D5 + T6v * D6)
        S1 += S1v; S2 += S2v; B1 += B1v; B2 += B2v; T5 += T5v; T6 += T6v; T3 = T5 + T6
        hsa = h * aa; B13 = (my13 * x24 - mx13 * y24) * hsa; B24 = (mx13 * y13 - my13 * x13) * hsa; c = Q * h
        VF[0, 0] += B13 * S1; VF[0, 2] = c * S1; VF[1, 0] += B13 * S2; VF[1, 2] = c * S2; VF[2, 2] = T3
        VF[0, 1] += B24 * S1; VF[0, 3] = -c * S1; VF[1, 1] += B24 * S2; VF[1, 3] = -c * S2; VF[2, 3] = -T3
        c1 = C6 * B13; c2 = C6 * c; c3 = C6 * B24
        VM[0, 0] += c1 * B2 + my23 * T5 + my34 * T6; VM[0, 2] += c2 * B2 - my13 * T3
        VM[1, 0] += c1 * B1 - mx23 * T5 - mx34 * T6; VM[1, 2] += c2 * B1 + mx13 * T3
        VM[0, 1] += c3 * B2 + my23 * T5 - my34 * T6; VM[0, 3] += -c2 * B2 - my13 * T3
        VM[1, 1] += c3 * B1 - mx23 * T5 + mx34 * T6; VM[1, 3] += -c2 * B1 + mx13 * T3
        c = z1 * hsa; VF[2, 0] += c * (S1 * y24 - S2 * x24); VF[2, 1] += c * (S2 * x13 - S1 * y13)
        if s.thin == 1:                              # one point: only a viscous force holds the out-of-plane hourglass mode
            c = R(25.0) * s.dn * wp.sqrt(s.g * s.rho * A / R(12.0)) * hsa
            xa = H * (x13 - x24); ya = H * (y13 - y24); xk = H * (x13 + x24); yk = H * (y13 + y24)
            c1 = (yk * yk + xk * xk) * c * G5; c2 = (ya * ya + xa * xa) * c * G6
            VF[2, 2] += c1 + c2; VF[2, 3] -= c1 + c2; Ev += (c1 * G5 + c2 * G6) * dt
        en[e, 0] = en[e, 0] + D(E1); en[e, 1] = en[e, 1] + D(Ev)
        # ---- to the four nodes
        P = m34(); N = m34()
        for j in range(3):
            P[j, 0] = VF[j, 0] + VF[j, 2]; P[j, 1] = VF[j, 1] + VF[j, 3]; P[j, 2] = VF[j, 2] - VF[j, 0]; P[j, 3] = VF[j, 3] - VF[j, 1]
            N[j, 0] = VM[j, 0] + VM[j, 2]; N[j, 1] = VM[j, 1] + VM[j, 3]; N[j, 2] = VM[j, 2] - VM[j, 0]; N[j, 3] = VM[j, 3] - VM[j, 1]
        if warp:
            ar = vec3(-z1 * (P[1, 0] - P[1, 1] + P[1, 2] - P[1, 3]), z1 * (P[0, 0] - P[0, 1] + P[0, 2] - P[0, 3]), O)
            ad = vec4(); dbad = vec3()
            for j in range(4):
                ar += vec3(cy[j] * P[2, j] + N[0, j], N[1, j] - cx[j] * P[2, j], cx[j] * P[1, j] - cy[j] * P[0, j])
                ad[j] = nv[0, j] * N[0, j] + nv[1, j] * N[1, j]
                dbad += vec3(db[0, j], db[1, j], db[2, j]) * ad[j]
            al = solve(di, do, ar) - dbad; sg = -I
            for j in range(4):
                ld = ad[j] + nv[0, j] * dbad[0] + nv[1, j] * dbad[1] + nv[2, j] * dbad[2] - (db[0, j] * ar[0] + db[1, j] * ar[1] + db[2, j] * ar[2])
                P[0, j] += sg * z1 * al[1] + cy[j] * al[2]; P[1, j] += -sg * z1 * al[0] - cx[j] * al[2]; P[2, j] += cx[j] * al[1] - cy[j] * al[0]
                N[0, j] -= al[0] + nv[0, j] * ld; N[1, j] -= al[1] + nv[1, j] * ld; N[2, j] = -al[2] - nv[2, j] * ld
                sg = -sg
        for j in range(4):
            i = con[e, j]
            f[i] -= e1 * P[0, j] + e2 * P[1, j] + e3 * P[2, j]
            mo[i] -= e1 * N[0, j] + e2 * N[1, j] + e3 * N[2, j]

    _K[real] = NS(shell=shell, Sec=Sec, vec5=vec5, vec7=vec7, vec8=vec8, vec12=vec12)
    return _K[real]


def _props(m):
    """(E, nu, rho, A, B, n, sigmax) of one material, or an error for something this file does not do."""
    if m.law not in ("LAW2", "LAW27"): raise ValueError(f"shells: {m.law} is not supported")
    if m.C: raise ValueError(f"shells: strain rate hardening (C = {m.C}) is not supported")
    reach = 1.0                                   # strains up to 100 % must be free of failure
    if 0 < (m.epsmax or 0) < reach: raise ValueError(f"shells: failure at plastic strain {m.epsmax} is not supported")
    for r in getattr(m, "tens", None) or []:
        if 0 < r[0] < reach: raise ValueError(f"shells: tensile failure at strain {r[0]} is not supported")
    return m.E, m.nu, m.rho, m.A or 1e20, m.B, m.n or 1.0, m.sigmax or 1e20


def _section(p, mats, mat):
    """Global numbers of one property as the starter makes them."""
    if p.ishell != 24: raise ValueError(f"shells: only Ishell 24 is supported, not {p.ishell}")
    if (p.ismstr or 0) not in (0, 2, 4): raise ValueError(f"shells: Ismstr {p.ismstr} is not supported")
    if getattr(p, "ithick", 0) not in (0, 2, None) or getattr(p, "iplas", 0) not in (0, 2, None): raise ValueError("shells: only Ithick 0 and Iplas 0")
    if p.kind == "SH_SANDW":
        l = p.layers; tt = sum(a.t for a in l); t = np.array([a.t for a in l]); z = np.array([a.z for a in l]); ms = [mats[a.mat] for a in l]
        if abs(tt - p.thick) > 1e-3 * tt: raise ValueError(f"shells: layers add up to {tt}, the property says {p.thick}")
    elif p.kind == "SHELL":
        if p.nip != 1: raise ValueError(f"shells: /PROP/SHELL with {p.nip} points is not supported, only 1")
        tt = p.thick; t = np.array([tt]); z = np.zeros(1); ms = [mats[mat]]
    else: raise ValueError(f"shells: property {p.kind} is not supported")
    laws = {m.law for m in ms}
    if len(laws) > 1: raise ValueError("shells: LAW2 and LAW27 in one section")
    E, nu, rho, A, B, n, sm = np.array([_props(m) for m in ms], float).T; th = t / tt; thin = p.kind == "SHELL"; av = lambda a: float((a * th).sum())
    a11 = av(E / (1 - nu ** 2)); nug = av(nu); rh = av(rho)
    a11r = float((E / (1 - nu ** 2) * t * (t ** 2 / 12 + z ** 2)).sum() / (tt ** 3 / 12))
    s = dict(nl=len(t), tt=tt, rho=rh, a11=a11, a12=nug * a11, a11r=a11r, g=av(E / 2 / (1 + nu)), shf=0.0 if thin else (p.ashear or 5 / 6),
             ssp=np.sqrt((E[0] if thin else a11) / rh), dm=p.dm or (0.015 if thin else 0.05), dn=p.dn or 0.015, thin=int(thin), law2=int(laws == {"LAW2"}))
    return s, dict(t=t, z=z, E=E, nu=nu, law=np.stack([A, B, n, sm], 1), rho=rho)


def damping_branches(ratio, flo, fhi):
    """Stiffness factors and rates of the three Maxwell branches that give this critical damping ratio from flo to fhi (Hz)."""
    f = np.array([flo, np.sqrt(flo * fhi), fhi]); q = f[:, None] / f[None]; M = 4 * ratio * q / (2 + 2 * q ** 2)
    e = ratio ** 2 * np.linalg.solve(M, [0.965, 1.0, 0.965])
    a = 8 * e ** 2 + 4 * e * np.sqrt(4 * e ** 2 + 1)
    return a, np.sqrt(a + 1) * 2 * np.pi * f


class Shells(core.Part):
    name = "shells"

    def __init__(s, deck, st, failure=True):
        s.d, s.st = deck, st; s.con = np.asarray(deck.sh4, np.int32).reshape(-1, 4); s.n = len(s.con)
        if not s.n: return
        for p in np.unique(deck.sh4_part):
            l = getattr(deck.props[deck.parts[p].prop], "layers", None)
            if failure and ({a.mat for a in l or ()} | {deck.parts[p].mat}) & set(getattr(deck, "fails", {})): raise ValueError(f"part {p}: /FAIL on shells is not supported (failure=False leaves it out)")
        s.part = np.asarray(deck.sh4_part); s.ids = np.unique(s.part); s.sec = np.searchsorted(s.ids, s.part).astype(np.int32)
        s.S, s.L = zip(*[_section(deck.props[deck.parts[p].prop], deck.mats, deck.parts[p].mat) for p in s.ids])
        s.tt = np.array([a["tt"] for a in s.S])[s.sec]
        x = deck.X[s.con]; r = x[:, 1] + x[:, 2] - x[:, 0] - x[:, 3]; q = x[:, 2] + x[:, 3] - x[:, 0] - x[:, 1]
        s.area = np.linalg.norm(np.cross(r, q), axis=1) / 4
        if (s.area <= 0).any(): raise ValueError(f"shells: element {deck.sh4_id[np.argmin(s.area)]} has no area")
        tri = s.con[:, 2] == s.con[:, 3]; s.share = np.where(tri[:, None], [1 / 3, 1 / 3, 1 / 6, 1 / 6], 0.25)
        s.em = np.array([(l["rho"] * l["t"]).sum() for l in s.L])[s.sec] * s.area                  # element mass
        s.ndamp = 0

    def mass(s, st):
        if not s.n: return
        ej = np.zeros(s.n)
        for i, (g, l) in enumerate(zip(s.S, s.L)):
            k = s.sec == i; ej[k] = (l["rho"] * l["t"] * (s.area[k, None] / 12 + l["t"] ** 2 / 12 + l["z"] ** 2)).sum(1) * s.area[k]
        np.add.at(st.m_np, s.con, s.em[:, None] * s.share); np.add.at(st.j_np, s.con, ej[:, None] * s.share)

    def start(s, st):
        if not s.n: return
        T = st.T; s.K = K = make(st.real); n, nl = s.n, max(a["nl"] for a in s.S); f = T.np; z = st.zeros
        pad = lambda key: st.arr(np.array([np.pad(l[key], (0, nl - len(l[key]))) for l in s.L], f), st.real)
        S = []
        for a in s.S:
            q = K.Sec()
            for k, v in a.items(): setattr(q, k, v)
            S.append(q)
        law = np.array([np.pad(l["law"], ((0, nl - len(l["law"])), (0, 0))) for l in s.L], f)
        s.a = [st.arr(s.con, wp.int32), st.arr(s.sec, wp.int32), wp.array(S, dtype=K.Sec, device=st.device), pad("t"), pad("z"), pad("E"), pad("nu"),
               wp.array(law, dtype=T.vec4, device=st.device)]
        s.fo, s.mm, s.es, s.hg, s.dth = z(n, K.vec5), z(n, T.vec3), z(n, K.vec8), z(n, K.vec12), z(n, st.real)
        s.sig, s.pla, s.en = z((n, nl), K.vec5), z((n, nl), st.real), z((n, 2), wp.float64)
        ref = np.full(n, -1, np.int32); par, tim = [], []
        for d in getattr(s.d, "damp", None) or []:                                                # damped elements get the numbers 0, 1, 2 ...
            k = np.flatnonzero(np.isin(s.part, s.d.grpart[d.grpart]) & (ref < 0))
            if not len(k): continue
            al, be = damping_branches(d.cdamp, d.flo, d.fhi); ref[k] = np.arange(len(k)) + s.ndamp; s.ndamp += len(k)
            par.append(np.broadcast_to(np.stack([al, be, 0 * al], 1), (len(k), 3, 3))); tim.append(np.broadcast_to([d.tstart, d.tstop or 1e30], (len(k), 2)))
        m = s.ndamp
        s.damp = [st.arr(ref, wp.int32), wp.array(np.concatenate(par).astype(f) if m else np.zeros((1, 3, 3), f), dtype=T.vec3, device=st.device),
                  wp.array(np.concatenate(tim).astype(float) if m else np.zeros((1, 2)), dtype=wp.float64, device=st.device), z((max(m, 1), nl, 3), K.vec7)]

    def forces(s, st, t, dt):
        if not s.n: return
        wp.launch(s.K.shell, s.n, [*s.a, st.x0, st.u, st.v, st.w, s.fo, s.mm, s.es, s.hg, s.dth, s.sig, s.pla, s.en, *s.damp,
                                   wp.float64(t), st.real(dt), int(st.want_k), st.f, st.mo, st.k, st.kr], device=st.device)

    # ---- output, numpy
    def energy(s, st):
        if not s.n: return {}
        e = s.en.numpy().sum(0); return {"internal": float(e[0]), "hourglass": float(e[1])}

    def surface_strain(s):
        """Per element, in the element's own turning axes: upper and lower face strain [xx, yy, xy] (xy as tensor component, half the angle)
        and per face the two principal strains. micro is the largest principal strain of the two faces in microstrain, micro_abs the largest
        in size. These are the numbers OpenCourant writes for /ANIM/SHELL/TENS/STRAIN/UPPER and LOWER (current thickness)."""
        e = s.es.numpy().astype(float); h = 0.5 * (s.tt + s.dth.numpy())[:, None]; m, k = e[:, [0, 1, 2]] * [1, 1, 0.5], e[:, [5, 6, 7]] * [1, 1, 0.5]
        o = NS(id=s.d.sh4_id, part=s.part, upper=m + h * k, lower=m - h * k)
        def pr(a):
            c, r = (a[:, 0] + a[:, 1]) / 2, np.hypot((a[:, 0] - a[:, 1]) / 2, a[:, 2]); return np.stack([c + r, c - r], 1)
        o.prin_upper, o.prin_lower = pr(o.upper), pr(o.lower); q = np.concatenate([o.prin_upper, o.prin_lower], 1) * 1e6
        o.micro, o.micro_abs = q.max(1), np.abs(q).max(1)
        return o

    def axes(s, st=None):
        """Element axes now, (n, 3, 3): rows e1, e2, e3."""
        st = st or s.st; x = (st.X + st.u.numpy())[s.con]; r = x[:, 1] + x[:, 2] - x[:, 0] - x[:, 3]; q = x[:, 2] + x[:, 3] - x[:, 0] - x[:, 1]
        u = lambda a: a / np.linalg.norm(a, axis=1, keepdims=True)
        e3 = u(np.cross(r, q)); e1 = u(r * (np.linalg.norm(q, axis=1) / np.linalg.norm(r, axis=1))[:, None] + np.cross(q, e3))
        return np.stack([e1, np.cross(e3, e1), e3], 1)

    def record(s, st, t):
        if not s.n: return {}
        v = st.v.numpy().astype(float); q = s.surface_strain(); o = {}
        ve = (v[s.con] * s.share[..., None]).sum(1); pl = s.pla.numpy().max(1)
        for i, p in enumerate(s.ids):
            k = s.sec == i; P = (s.em[k, None] * ve[k]).sum(0); m = s.em[k].sum()
            o[f"shell{p}_momentum"] = P; o[f"shell{p}_v"] = P / m
            o[f"shell{p}_strain_p99"] = float(np.percentile(q.micro[k], 99)); o[f"shell{p}_strain_max"] = float(q.micro[k].max())
            o[f"shell{p}_plastic_max"] = float(pl[k].max())
        return o
