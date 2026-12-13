"""Offline parametric problem generators (Physics 1, General Chemistry 1, Calculus 1).

Every generator returns a problem dict in the same shape as the sample/AI problems:
title, question (inline $math$), given, answer, angle_mode, steps[{text, latex, casio_expr, unit}].
Numbers are random but "nice", and every numeric step carries a casio_expr so the app shows
Casio fx-82MS key presses and the expected display value.
"""
from __future__ import annotations

import math
import random
from typing import Callable

from .casio import convert, enrich_steps

G = 9.81


def f(x: float, nd: int = 3) -> str:
    """Pretty number for question text (drops trailing zeros)."""
    s = f"{x:.{nd}f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def val(expr: str, angle: str = "Deg") -> float:
    return convert(expr, angle)["value"]


def sig(x: float, n: int = 3) -> str:
    if x == 0 or not math.isfinite(x):
        return str(x)
    if abs(x) >= 1e5 or abs(x) < 1e-3:
        m, e = f"{x:.{n - 1}e}".split("e")
        return f"{m} × 10^{int(e)}"
    d = n - int(math.floor(math.log10(abs(x)))) - 1
    return f"{round(x, max(d, 0)):.{max(d, 0)}f}"


# =============================================================== PHYSICS 1
def phys_kinematics(r: random.Random) -> dict:
    v0, a, d = r.choice([0, 5, 8, 10, 12, 15]), r.choice([1.5, 2, 2.5, 3, 3.5, 4]), r.choice([50, 80, 100, 120, 150, 200])
    v_expr = f"sqrt({v0}^2+2*{a}*{d})"
    v = val(v_expr)
    return dict(
        title="Constant acceleration: final speed and time",
        question=f"A car moving at {v0} m/s accelerates uniformly at {a} m/s² over {d} m. Find its final speed and the time taken.",
        given=[f"v₀ = {v0} m/s", f"a = {a} m/s²", f"Δx = {d} m"],
        answer=f"v ≈ {sig(v)} m/s, t ≈ {sig((v - v0) / a)} s",
        steps=[
            dict(text="Time is not given, so use the timeless equation.", latex=r"v = \sqrt{v_0^2 + 2a\Delta x}", casio_expr=v_expr, unit="m/s"),
            dict(text="Time from v = v₀ + at (bracket the numerator).", latex=r"t = \dfrac{v - v_0}{a}", casio_expr=f"({v_expr}-{v0})/{a}", unit="s"),
        ])


def phys_projectile(r: random.Random) -> dict:
    v0, th = r.choice([15, 18, 20, 22, 25, 28, 30]), r.choice([25, 30, 35, 40, 50, 55, 60])
    return dict(
        title="Projectile on level ground",
        question=f"A ball is launched from level ground at {v0} m/s at {th}° above the horizontal. Find the time of flight, the maximum height and the range. ($g = 9.81\\ \\mathrm{{m/s^2}}$)",
        given=[f"v₀ = {v0} m/s", f"θ = {th}°", "g = 9.81 m/s²"],
        answer=f"T ≈ {sig(val(f'2*{v0}*sin({th})/9.81'))} s, H ≈ {sig(val(f'({v0}*sin({th}))^2/(2*9.81)'))} m, R ≈ {sig(val(f'{v0}^2*sin(2*{th})/9.81'))} m",
        steps=[
            dict(text="Time of flight.", latex=r"T = \dfrac{2v_0\sin\theta}{g}", casio_expr=f"2*{v0}*sin({th})/9.81", unit="s"),
            dict(text="Maximum height: square the whole vertical velocity, bracket 2g.", latex=r"H = \dfrac{(v_0\sin\theta)^2}{2g}", casio_expr=f"({v0}*sin({th}))^2/(2*9.81)", unit="m"),
            dict(text="Range (final answer).", latex=r"R = \dfrac{v_0^2\sin 2\theta}{g}", casio_expr=f"{v0}^2*sin(2*{th})/9.81", unit="m"),
        ])


def phys_vectors(r: random.Random) -> dict:
    A, B = r.choice([10, 12, 15, 20, 25]), r.choice([8, 10, 14, 18])
    ta, tb = r.choice([20, 30, 37, 45, 53]), r.choice([100, 110, 120, 135, 150])
    rx, ry = f"{A}*cos({ta})+{B}*cos({tb})", f"{A}*sin({ta})+{B}*sin({tb})"
    Rx, Ry = val(rx), val(ry)
    ang = math.degrees(math.atan2(Ry, Rx))
    return dict(
        title="Resultant of two vectors",
        question=f"$\\vec{{A}}$ has magnitude {A} m at {ta}° and $\\vec{{B}}$ has magnitude {B} m at {tb}° (from +x). Find the magnitude and direction of $\\vec{{R}} = \\vec{{A}} + \\vec{{B}}$.",
        given=[f"A = {A} m, θ_A = {ta}°", f"B = {B} m, θ_B = {tb}°"],
        answer=f"R ≈ {sig(math.hypot(Rx, Ry))} m at {sig(ang)}°",
        steps=[
            dict(text="x-component of R.", latex=r"R_x = A\cos\theta_A + B\cos\theta_B", casio_expr=rx, unit="m"),
            dict(text="y-component of R.", latex=r"R_y = A\sin\theta_A + B\sin\theta_B", casio_expr=ry, unit="m"),
            dict(text="Direction" + (" (R_x < 0: add 180°)." if Rx < 0 else "."), latex=r"\theta = \tan^{-1}\!\left(\dfrac{R_y}{R_x}\right)" + (r" + 180^\circ" if Rx < 0 else ""),
                 casio_expr=f"atan(({ry})/({rx}))" + ("+180" if Rx < 0 else ""), unit="°"),
            dict(text="Magnitude in one line (final answer).", latex=r"R = \sqrt{R_x^2 + R_y^2}", casio_expr=f"sqrt(({rx})^2+({ry})^2)", unit="m"),
        ])


def phys_freefall(r: random.Random) -> dict:
    h = r.choice([12, 20, 30, 45, 60, 80, 100])
    return dict(
        title="Free fall from rest",
        question=f"A stone is dropped from rest from a height of {h} m. Find its speed just before impact and the time of fall. ($g = 9.81\\ \\mathrm{{m/s^2}}$)",
        given=["v₀ = 0", f"h = {h} m", "g = 9.81 m/s²"],
        answer=f"v ≈ {sig(val(f'sqrt(2*9.81*{h})'))} m/s, t ≈ {sig(val(f'sqrt(2*{h}/9.81)'))} s",
        steps=[
            dict(text="Impact speed from v² = 2gh.", latex=r"v = \sqrt{2gh}", casio_expr=f"sqrt(2*9.81*{h})", unit="m/s"),
            dict(text="Time from h = ½gt² (final answer).", latex=r"t = \sqrt{\dfrac{2h}{g}}", casio_expr=f"sqrt(2*{h}/9.81)", unit="s"),
        ])


def phys_incline(r: random.Random) -> dict:
    m, th, mu = r.choice([2, 4, 5, 8, 10]), r.choice([25, 30, 35, 40]), r.choice([0.1, 0.15, 0.2, 0.25])
    return dict(
        title="Block sliding down a rough incline",
        question=f"A {m} kg block slides down a {th}° incline with kinetic friction coefficient $\\mu_k = {mu}$. Find the normal force, the friction force and the acceleration.",
        given=[f"m = {m} kg", f"θ = {th}°", f"μ_k = {mu}", "g = 9.81 m/s²"],
        answer=f"a ≈ {sig(val(f'9.81*(sin({th})-{mu}*cos({th}))'))} m/s²",
        steps=[
            dict(text="Normal force balances the perpendicular weight component.", latex=r"N = mg\cos\theta", casio_expr=f"{m}*9.81*cos({th})", unit="N"),
            dict(text="Kinetic friction.", latex=r"f_k = \mu_k N", casio_expr=f"{mu}*{m}*9.81*cos({th})", unit="N"),
            dict(text="Newton's 2nd law along the incline; mass cancels (final answer).", latex=r"a = g(\sin\theta - \mu_k\cos\theta)", casio_expr=f"9.81*(sin({th})-{mu}*cos({th}))", unit="m/s²"),
        ])


def phys_spring(r: random.Random) -> dict:
    k, x, m = r.choice([200, 300, 400, 500, 800]), r.choice([0.05, 0.08, 0.1, 0.12, 0.15]), r.choice([0.2, 0.25, 0.5, 1])
    return dict(
        title="Spring energy to kinetic energy",
        question=f"A spring ($k = {k}\\ \\mathrm{{N/m}}$) is compressed by {x} m and launches a {m} kg block on a frictionless surface. Find the stored energy and the launch speed.",
        given=[f"k = {k} N/m", f"x = {x} m", f"m = {m} kg"],
        answer=f"v ≈ {sig(val(f'sqrt({k}/{m})*{x}'))} m/s",
        steps=[
            dict(text="Elastic potential energy.", latex=r"U = \tfrac{1}{2}kx^2", casio_expr=f"0.5*{k}*{x}^2", unit="J"),
            dict(text="All of it becomes kinetic energy: ½mv² = ½kx² (final answer).", latex=r"v = x\sqrt{\dfrac{k}{m}}", casio_expr=f"sqrt({k}/{m})*{x}", unit="m/s"),
        ])


# =============================================================== GENERAL CHEMISTRY 1
COMPOUNDS = [("H2O", "H₂O", 18.015), ("CO2", "CO₂", 44.01), ("NaCl", "NaCl", 58.44), ("C6H12O6", "C₆H₁₂O₆", 180.16),
             ("CH4", "CH₄", 16.04), ("NH3", "NH₃", 17.03), ("H2SO4", "H₂SO₄", 98.08), ("CaCO3", "CaCO₃", 100.09)]


def chem_particles(r: random.Random) -> dict:
    ce, pretty, M = r.choice(COMPOUNDS)
    m = r.choice([5, 10, 12.5, 20, 25, 36, 50])
    return dict(
        title="Grams → moles → molecules",
        question=f"How many molecules are in {m} g of $\\ce{{{ce}}}$? ($M = {M}\\ \\mathrm{{g/mol}}$)",
        given=[f"m = {m} g", f"M({pretty}) = {M} g/mol", "N_A = 6.022 × 10²³ mol⁻¹"],
        answer=f"N ≈ {sig(m / M * 6.022e23)} molecules",
        steps=[
            dict(text="Moles from mass.", latex=r"n = \dfrac{m}{M}", casio_expr=f"{m}/{M}", unit="mol"),
            dict(text="Multiply by Avogadro's number using [EXP] (final answer).", latex=r"N = n\,N_A", casio_expr=f"{m}/{M}*6.022e23", unit="molecules"),
        ])


def chem_molarity(r: random.Random) -> dict:
    m, V = r.choice([2.5, 4, 5.85, 8, 10, 11.7]), r.choice([100, 200, 250, 500])
    return dict(
        title="Molarity of a NaCl solution",
        question=f"{m} g of NaCl is dissolved in water to make {V} mL of solution. Find the molarity. ($M_{{\\ce{{NaCl}}}} = 58.44\\ \\mathrm{{g/mol}}$)",
        given=[f"m = {m} g", f"V = {V} mL = {V / 1000} L", "M(NaCl) = 58.44 g/mol"],
        answer=f"≈ {sig(m / 58.44 / (V / 1000))} M",
        steps=[
            dict(text="Moles of solute.", latex=r"n = \dfrac{m}{M}", casio_expr=f"{m}/58.44", unit="mol"),
            dict(text="Divide by volume in litres; bracket the denominator (final answer).", latex=r"c = \dfrac{n}{V}", casio_expr=f"({m}/58.44)/({V}/1000)", unit="mol/L"),
        ])


def chem_dilution(r: random.Random) -> dict:
    M1, M2, V2 = r.choice([1.0, 2.0, 3.0, 6.0, 12.0]), r.choice([0.1, 0.2, 0.25, 0.5]), r.choice([100, 250, 500, 1000])
    return dict(
        title="Dilution",
        question=f"What volume of {M1} M HCl stock solution is needed to prepare {V2} mL of {M2} M HCl?",
        given=[f"M₁ = {M1} M", f"M₂ = {M2} M", f"V₂ = {V2} mL"],
        answer=f"V₁ ≈ {sig(M2 * V2 / M1)} mL",
        steps=[dict(text="Moles of solute stay the same: M₁V₁ = M₂V₂ (final answer).", latex=r"V_1 = \dfrac{M_2V_2}{M_1}", casio_expr=f"{M2}*{V2}/{M1}", unit="mL")])


def chem_yield(r: random.Random) -> dict:
    m = r.choice([25, 40, 50, 75, 100])
    pct = r.uniform(0.72, 0.96)
    theo = m / 100.09 * 56.08
    actual = round(theo * pct, 1)
    return dict(
        title="Percent yield (CaCO₃ decomposition)",
        question=f"Heating {m} g of $\\ce{{CaCO3}}$ produces {actual} g of $\\ce{{CaO}}$: $\\ce{{CaCO3 -> CaO + CO2}}$. Find the theoretical yield and the percent yield.",
        given=[f"m(CaCO₃) = {m} g, M = 100.09 g/mol", "M(CaO) = 56.08 g/mol", f"actual = {actual} g"],
        answer=f"≈ {sig(actual / theo * 100)} %",
        steps=[
            dict(text="Theoretical yield (1 : 1 mole ratio).", latex=r"m_{\text{theo}} = \dfrac{m}{M_{\ce{CaCO3}}}\,M_{\ce{CaO}}", casio_expr=f"{m}/100.09*56.08", unit="g"),
            dict(text="Percent yield; the theoretical yield goes in brackets (final answer).", latex=r"\%\,\text{yield} = \dfrac{\text{actual}}{\text{theoretical}}\times100", casio_expr=f"{actual}/({m}/100.09*56.08)*100", unit="%"),
        ])


def chem_limiting(r: random.Random) -> dict:
    mN2, mH2 = r.choice([14, 28, 35, 42, 56]), r.choice([3, 4, 6, 8, 10])
    nN2, nH2 = mN2 / 28.02, mH2 / 2.016
    lim_N2 = nN2 * 3 <= nH2
    nh3_expr = f"2*{mN2}/28.02*17.03" if lim_N2 else f"2/3*{mH2}/2.016*17.03"
    return dict(
        title="Limiting reactant: ammonia synthesis",
        question=f"{mN2} g of $\\ce{{N2}}$ reacts with {mH2} g of $\\ce{{H2}}$: $\\ce{{N2 + 3H2 -> 2NH3}}$. Which reactant is limiting and what mass of $\\ce{{NH3}}$ forms?",
        given=[f"m(N₂) = {mN2} g, M = 28.02 g/mol", f"m(H₂) = {mH2} g, M = 2.016 g/mol", "M(NH₃) = 17.03 g/mol"],
        answer=f"{'N₂' if lim_N2 else 'H₂'} is limiting; m(NH₃) ≈ {sig(val(nh3_expr))} g",
        steps=[
            dict(text="Moles of N₂.", latex=r"n_{\ce{N2}} = \dfrac{m}{M}", casio_expr=f"{mN2}/28.02", unit="mol"),
            dict(text="Moles of H₂.", latex=r"n_{\ce{H2}} = \dfrac{m}{M}", casio_expr=f"{mH2}/2.016", unit="mol"),
            dict(text=f"H₂ needed for all the N₂ (1 : 3). Compare with what is available → {'N₂' if lim_N2 else 'H₂'} is limiting.",
                 latex=r"n_{\ce{H2},\text{needed}} = 3\,n_{\ce{N2}}", casio_expr=f"3*{mN2}/28.02", unit="mol"),
            dict(text="Mass of NH₃ from the limiting reactant (final answer).",
                 latex=(r"m_{\ce{NH3}} = 2\,n_{\ce{N2}}\,M_{\ce{NH3}}" if lim_N2 else r"m_{\ce{NH3}} = \tfrac{2}{3}\,n_{\ce{H2}}\,M_{\ce{NH3}}"),
                 casio_expr=nh3_expr, unit="g"),
        ])


def chem_ideal_gas(r: random.Random) -> dict:
    n, T, V = r.choice([0.5, 1.0, 1.5, 2.0, 2.5]), r.choice([273, 298, 310, 350, 400]), r.choice([5, 10, 12, 20, 25])
    return dict(
        title="Ideal gas pressure",
        question=f"{n} mol of an ideal gas is held at {T} K in a {V} L container. Find the pressure in kPa and atm. ($R = 8.314\\ \\mathrm{{J/(mol\\cdot K)}}$)",
        given=[f"n = {n} mol", f"T = {T} K", f"V = {V} L = {V / 1000} m³"],
        answer=f"P ≈ {sig(n * 8.314 * T / (V / 1000) / 1000)} kPa",
        steps=[
            dict(text="Pressure in Pa with V in m³; bracket the denominator.", latex=r"P = \dfrac{nRT}{V}", casio_expr=f"{n}*8.314*{T}/({V}/1000)", unit="Pa"),
            dict(text="Convert to atm (1 atm = 101325 Pa).", latex=r"P_{\text{atm}} = \dfrac{P}{101325}", casio_expr=f"{n}*8.314*{T}/({V}/1000)/101325", unit="atm"),
            dict(text="Convert to kPa (final answer).", latex=r"P_{\text{kPa}} = \dfrac{P}{1000}", casio_expr=f"{n}*8.314*{T}/({V}/1000)/1000", unit="kPa"),
        ])


# =============================================================== MATHEMATICS
def math_quadratic(r: random.Random) -> dict:
    a = r.choice([1, 2, 3])
    p, q = r.sample([-5, -4, -3, -2, -1, 1, 2, 3, 4, 6], 2)
    b, c = -a * (p + q), a * p * q
    eq = f"{a if a != 1 else ''}x^2 {'+' if b >= 0 else '-'} {abs(b)}x {'+' if c >= 0 else '-'} {abs(c)} = 0"
    return dict(
        title="Quadratic equation",
        question=f"Solve ${eq}$ using the quadratic formula. Give the larger root as the final answer.",
        given=[f"a = {a}", f"b = {b}", f"c = {c}"],
        answer=f"x₁ = {max(p, q)}, x₂ = {min(p, q)}",
        angle_mode="Deg",
        steps=[
            dict(text="Discriminant.", latex=r"\Delta = b^2 - 4ac", casio_expr=f"({b})^2-4*{a}*({c})"),
            dict(text="Smaller root.", latex=r"x_2 = \dfrac{-b - \sqrt{\Delta}}{2a}", casio_expr=f"(-({b})-sqrt(({b})^2-4*{a}*({c})))/(2*{a})"),
            dict(text="Larger root: the whole numerator and 2a both in brackets (final answer).", latex=r"x_1 = \dfrac{-b + \sqrt{\Delta}}{2a}", casio_expr=f"(-({b})+sqrt(({b})^2-4*{a}*({c})))/(2*{a})"),
        ])


def math_derivative(r: random.Random) -> dict:
    a, b, c, x0 = r.choice([1, 2, 3, -1]), r.choice([-4, -2, 1, 3, 5]), r.choice([-6, -3, 2, 4, 7]), r.choice([-2, -1, 1, 2, 3])
    poly = f"{a}x^3 {'+' if b >= 0 else '-'} {abs(b)}x^2 {'+' if c >= 0 else '-'} {abs(c)}x"
    return dict(
        title="Derivative at a point (slope of tangent)",
        question=f"For $f(x) = {poly}$, find $f'(x)$ and the slope of the tangent line at $x = {x0}$.",
        given=[f"f(x) = {poly}", f"x₀ = {x0}"],
        answer=f"f'({x0}) = {3 * a * x0 ** 2 + 2 * b * x0 + c}",
        steps=[
            dict(text="Power rule term by term.", latex=rf"f'(x) = {3 * a}x^2 {'+' if 2 * b >= 0 else '-'} {abs(2 * b)}x {'+' if c >= 0 else '-'} {abs(c)}"),
            dict(text="Value of f at the point (for the tangent line).", latex=rf"f({x0}) = {a}({x0})^3 + {b}({x0})^2 + {c}({x0})", casio_expr=f"{a}*({x0})^3+{b}*({x0})^2+{c}*({x0})"),
            dict(text="Substitute x₀; bracket negative values before squaring (final answer).", latex=rf"f'({x0}) = {3 * a}({x0})^2 + {2 * b}({x0}) + {c}", casio_expr=f"{3 * a}*({x0})^2+{2 * b}*({x0})+{c}"),
        ])


def math_integral(r: random.Random) -> dict:
    p, q, lo, hi = r.choice([1, 2, 3, 6]), r.choice([-4, -2, 1, 2, 4]), r.choice([0, 1]), r.choice([2, 3, 4])
    return dict(
        title="Definite integral of a polynomial",
        question=f"Evaluate $\\displaystyle\\int_{{{lo}}}^{{{hi}}} \\left({p}x^2 {'+' if q >= 0 else '-'} {abs(q)}x\\right)\\,dx$.",
        given=[f"integrand {p}x² {'+' if q >= 0 else '−'} {abs(q)}x", f"limits {lo} → {hi}"],
        answer=f"≈ {sig(p * (hi ** 3 - lo ** 3) / 3 + q * (hi ** 2 - lo ** 2) / 2, 4)}",
        steps=[
            dict(text="Antiderivative.", latex=rf"F(x) = \dfrac{{{p}}}{{3}}x^3 + \dfrac{{{q}}}{{2}}x^2"),
            dict(text="F(upper) − F(lower); bracket each difference (final answer).", latex=r"\int_a^b f\,dx = F(b) - F(a)",
                 casio_expr=f"{p}/3*({hi}^3-{lo}^3)+{q}/2*({hi}^2-{lo}^2)"),
        ])


def math_system(r: random.Random) -> dict:
    x, y = r.choice([-3, -2, -1, 1, 2, 3, 4]), r.choice([-2, -1, 1, 2, 3, 5])
    a1, b1, a2, b2 = r.choice([1, 2, 3]), r.choice([1, -1, 2]), r.choice([1, 3, 4]), r.choice([-2, -3, 1])
    if a1 * b2 - a2 * b1 == 0:
        b2 += 2
    c1, c2 = a1 * x + b1 * y, a2 * x + b2 * y
    D = f"{a1}*({b2})-{a2}*({b1})"
    return dict(
        title="2×2 linear system (Cramer's rule)",
        question=f"Solve: ${a1}x {'+' if b1 >= 0 else '-'} {abs(b1)}y = {c1}$ and ${a2}x {'+' if b2 >= 0 else '-'} {abs(b2)}y = {c2}$. Give x as the final answer.",
        given=[f"{a1}x + ({b1})y = {c1}", f"{a2}x + ({b2})y = {c2}"],
        answer=f"x = {x}, y = {y}",
        steps=[
            dict(text="Determinant of the coefficient matrix.", latex=r"D = a_1b_2 - a_2b_1", casio_expr=D),
            dict(text="y by Cramer's rule.", latex=r"y = \dfrac{a_1c_2 - a_2c_1}{D}", casio_expr=f"({a1}*({c2})-{a2}*({c1}))/({D})"),
            dict(text="x by Cramer's rule; bracket numerator and D (final answer).", latex=r"x = \dfrac{c_1b_2 - c_2b_1}{D}", casio_expr=f"(({c1})*({b2})-({c2})*({b1}))/({D})"),
        ])


def math_trig(r: random.Random) -> dict:
    opp, hyp = r.choice([3, 5, 6, 7, 8]), r.choice([10, 12, 13, 15])
    return dict(
        title="Right-triangle trigonometry",
        question=f"In a right triangle the side opposite angle θ is {opp} cm and the hypotenuse is {hyp} cm. Find θ and the adjacent side.",
        given=[f"opposite = {opp} cm", f"hypotenuse = {hyp} cm"],
        answer=f"θ ≈ {sig(math.degrees(math.asin(opp / hyp)))}°, adjacent ≈ {sig(math.sqrt(hyp ** 2 - opp ** 2))} cm",
        steps=[
            dict(text="Angle from sine (calculator in Deg).", latex=r"\theta = \sin^{-1}\!\left(\dfrac{\text{opp}}{\text{hyp}}\right)", casio_expr=f"asin({opp}/{hyp})", unit="°"),
            dict(text="Adjacent side by Pythagoras (final answer).", latex=r"\text{adj} = \sqrt{\text{hyp}^2 - \text{opp}^2}", casio_expr=f"sqrt({hyp}^2-{opp}^2)", unit="cm"),
        ])


def math_exponential(r: random.Random) -> dict:
    A, k, B = r.choice([2, 5, 10, 50]), r.choice([0.05, 0.1, 0.2, 0.3, 0.5]), r.choice([3, 4, 8, 20])
    B = A * B
    return dict(
        title="Exponential equation with ln",
        question=f"Solve ${A}e^{{{k}x}} = {B}$ for $x$.",
        given=[f"A = {A}", f"k = {k}", f"B = {B}"],
        answer=f"x ≈ {sig(math.log(B / A) / k, 4)}",
        steps=[
            dict(text="Divide both sides by A.", latex=rf"e^{{{k}x}} = \dfrac{{{B}}}{{{A}}}", casio_expr=f"{B}/{A}"),
            dict(text="Take ln of both sides and divide by k; bracket ln(…) argument (final answer).", latex=r"x = \dfrac{\ln(B/A)}{k}", casio_expr=f"ln({B}/{A})/{k}"),
        ])


GENERATORS: dict[str, tuple[str, str, Callable[[random.Random], dict]]] = {
    "phys_kinematics": ("Physics 1", "Kinematics: final speed & time", phys_kinematics),
    "phys_projectile": ("Physics 1", "Projectile motion", phys_projectile),
    "phys_vectors": ("Physics 1", "Vector addition", phys_vectors),
    "phys_freefall": ("Physics 1", "Free fall", phys_freefall),
    "phys_incline": ("Physics 1", "Incline with friction (Newton's 2nd law)", phys_incline),
    "phys_spring": ("Physics 1", "Spring energy → speed", phys_spring),
    "chem_particles": ("General Chemistry 1", "Mass → moles → particles", chem_particles),
    "chem_molarity": ("General Chemistry 1", "Molarity", chem_molarity),
    "chem_dilution": ("General Chemistry 1", "Dilution M₁V₁ = M₂V₂", chem_dilution),
    "chem_yield": ("General Chemistry 1", "Percent yield", chem_yield),
    "chem_limiting": ("General Chemistry 1", "Limiting reactant", chem_limiting),
    "chem_ideal_gas": ("General Chemistry 1", "Ideal gas law", chem_ideal_gas),
    "math_quadratic": ("Calculus 1", "Quadratic formula", math_quadratic),
    "math_derivative": ("Calculus 1", "Derivative at a point", math_derivative),
    "math_integral": ("Calculus 1", "Definite integral", math_integral),
    "math_system": ("Calculus 1", "2×2 linear system (Cramer)", math_system),
    "math_trig": ("Calculus 1", "Right-triangle trigonometry", math_trig),
    "math_exponential": ("Calculus 1", "Exponential equation (ln)", math_exponential),
}
# difficulty of each generator's questions (Beginner / Intermediate / Advanced)
GEN_LEVEL = {
    "phys_kinematics": "beginner", "phys_vectors": "beginner", "phys_freefall": "beginner",
    "phys_projectile": "intermediate", "phys_spring": "intermediate", "phys_incline": "advanced",
    "chem_particles": "beginner", "chem_molarity": "beginner", "chem_dilution": "beginner",
    "chem_yield": "intermediate", "chem_ideal_gas": "intermediate", "chem_limiting": "advanced",
    "math_quadratic": "beginner", "math_trig": "beginner", "math_derivative": "intermediate",
    "math_integral": "intermediate", "math_exponential": "intermediate", "math_system": "advanced",
}
COURSE_ICON = {"Physics 1": "🧲", "General Chemistry 1": "⚗️", "Calculus 1": "📐"}


def catalog() -> list[dict]:
    return [{"key": k, "course": c, "title": t, "level": GEN_LEVEL.get(k, "intermediate")}
            for k, (c, t, _) in GENERATORS.items()]


def generate(keys: list[str] | None = None, course: str | None = None, count: int = 5,
             seed: int | None = None, levels: list[str] | None = None) -> list[dict]:
    pool = [k for k, (c, _, _) in GENERATORS.items() if (not keys or k in keys) and (not course or c == course)
            and (not levels or GEN_LEVEL.get(k, "intermediate") in levels)]
    if not pool:
        raise ValueError("Bu seçim için soru üretici yok")
    r = random.Random(seed)
    out = []
    for i in range(max(1, min(count, 50))):
        key = pool[i % len(pool)] if len(pool) >= count else r.choice(pool)
        p = GENERATORS[key][2](r)
        p.setdefault("angle_mode", "Deg")
        p["steps"] = enrich_steps(p["steps"], p["angle_mode"])
        p["generator"] = key
        p["course"] = GENERATORS[key][0]
        p["level"] = GEN_LEVEL.get(key, "intermediate")
        out.append(p)
    return out
