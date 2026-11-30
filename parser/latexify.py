"""Best-effort conversion of slide equations (unicode text) to KaTeX-friendly LaTeX."""
from __future__ import annotations

import re

GREEK = {
    "α": r"\alpha", "β": r"\beta", "γ": r"\gamma", "δ": r"\delta", "ε": r"\varepsilon", "θ": r"\theta",
    "λ": r"\lambda", "μ": r"\mu", "ν": r"\nu", "π": r"\pi", "ρ": r"\rho", "σ": r"\sigma", "τ": r"\tau",
    "φ": r"\phi", "ω": r"\omega", "Δ": r"\Delta", "Σ": r"\Sigma", "Ω": r"\Omega", "Φ": r"\Phi",
    "Θ": r"\Theta", "Λ": r"\Lambda", "η": r"\eta", "κ": r"\kappa", "χ": r"\chi", "ψ": r"\psi",
}
SYMBOLS = {
    "×": r"\times ", "·": r"\cdot ", "⋅": r"\cdot ", "÷": r"\div ", "−": "-", "–": "-", "±": r"\pm ",
    "→": r"\rightarrow ", "⇌": r"\rightleftharpoons ", "⟶": r"\rightarrow ", "≈": r"\approx ",
    "≠": r"\neq ", "≤": r"\le ", "≥": r"\ge ", "∞": r"\infty ", "∝": r"\propto ", "°": r"^{\circ}",
    "∫": r"\int ", "∑": r"\sum ", "∂": r"\partial ", "∇": r"\nabla ", "½": r"\tfrac{1}{2}",
    "¼": r"\tfrac{1}{4}", "⅓": r"\tfrac{1}{3}", "‖": r"\|", "ℏ": r"\hbar ", "%": r"\%",
}
SUP = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4", "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8",
       "⁹": "9", "⁻": "-", "⁺": "+", "ⁿ": "n"}
SUB = {"₀": "0", "₁": "1", "₂": "2", "₃": "3", "₄": "4", "₅": "5", "₆": "6", "₇": "7", "₈": "8",
       "₉": "9", "₊": "+", "₋": "-", "ₓ": "x", "ᵧ": "y", "ₐ": "a", "ₑ": "e", "ᵢ": "i", "ₙ": "n",
       "ₜ": "t", "ₘ": "m", "ₖ": "k", "ₚ": "p", "ᵣ": "r", "ₛ": "s"}
FUNCS = ["sin", "cos", "tan", "ln", "log", "exp", "arcsin", "arccos", "arctan", "lim", "max", "min"]
MATH_CHARS = set("=+−-×·÷^√/∫∑∂≈≤≥→Δθπλμωαβγσρ²³₀₁₂₃⁻½") | set(GREEK)


def _runs(text: str, table: dict, wrap: str) -> str:
    out, buf = [], ""
    for ch in text + "\0":
        if ch in table:
            buf += table[ch]
        else:
            if buf:
                out.append(f"{wrap}{{{buf}}}")
                buf = ""
            if ch != "\0":
                out.append(ch)
    return "".join(out)


def looks_like_equation(s: str) -> bool:
    s = s.strip()
    if len(s) < 3 or len(s) > 160 or "=" not in s and "→" not in s and "⟶" not in s:
        return False
    words = re.findall(r"[A-Za-z]{4,}", s)
    mathy = sum(1 for c in s if c in MATH_CHARS or c.isdigit())
    return (mathy >= 2 or bool(re.match(r"^\s*[A-Za-z_]{1,4}\s*=\s*\S", s))) and len(words) <= 6


def to_latex(s: str) -> str:
    s = s.strip().rstrip(".;,")
    if not s:
        return ""
    s = _runs(s, SUP, "^")
    s = _runs(s, SUB, "_")
    # √(…) and √x
    s = re.sub(r"√\s*\(([^()]*)\)", r"\\sqrt{\1}", s)
    s = re.sub(r"√\s*([A-Za-z0-9_.^{}\\]+)", r"\\sqrt{\1}", s)
    # (actual yield / theoretical yield) -> fraction of the bracket contents
    s = re.sub(r"\(([^()]+?)\s+/\s+([^()]+?)\)", r"\\frac{\1}{\2}", s)
    # "lhs = A / B" with a spaced slash: the whole right side is the fraction
    m = re.match(r"^(.*?=\s*)(.+?)\s+/\s+(.+)$", s)
    if m and _balanced(m.group(2)) and _balanced(m.group(3)) and "=" not in m.group(3):
        s = m.group(1) + r"\frac{%s}{%s}" % (m.group(2).strip(), _strip(m.group(3).strip()))
    # simple a/b fractions with atom operands: Δx/Δt, m/V, (x+y)/z
    gr = "\u0370-\u03ff"
    atom = rf"(\([^()]+\)|[{gr}]?[A-Za-z{gr}]+(?:_\{{[^}}]*\}}|_[A-Za-z0-9])?(?:\^\{{[^}}]*\}})?|\d+(?:\.\d+)?)"

    def _frac(mm: re.Match) -> str:
        start = mm.start()
        if mm.group(1).startswith("(") and start > 0 and s[start - 1].isalpha():
            return mm.group(0)  # sin(2θ)/g -> leave, a function argument is not a numerator
        return r"\frac{%s}{%s}" % (_strip(mm.group(1)), _strip(mm.group(2)))
    s = re.sub(atom + r"\s*/\s*" + atom, _frac, s)
    for k, v in GREEK.items():
        s = re.sub(re.escape(k) + r"(?=[A-Za-z])", lambda _m, v=v: v + " ", s)
        s = s.replace(k, v)
    for k, v in SYMBOLS.items():
        s = s.replace(k, v)
    s = re.sub(r"->", r"\\rightarrow ", s)
    for f in FUNCS:
        s = re.sub(rf"(?<![\\A-Za-z]){f}(?![A-Za-z])", rf"\\{f}", s)
    # v0 -> v_0, x1 -> x_1 (single letter variable followed by single digit)
    s = re.sub(r"(?<![A-Za-z\\{])([a-zA-Z])(\d)(?![\d.])", r"\1_{\2}", s)
    s = re.sub(r"\*", r"\\cdot ", s)
    # plain lowercase words -> upright text (yield, actual, mol …)
    s = re.sub(r"(?<![\\A-Za-z])((?:[A-Z][a-z]{3,})|[a-z]{3,})(?![A-Za-z])",
               lambda m: m.group(1) if m.group(1) in FUNCS else r"\text{%s}" % m.group(1), s)
    s = re.sub(r"\}\s+\\text\{", " ", s)  # \text{a} \text{b} -> \text{a b}
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _balanced(x: str) -> bool:
    depth = 0
    for ch in x:
        depth += ch == "("
        depth -= ch == ")"
        if depth < 0:
            return False
    return depth == 0


def _strip(x: str) -> str:
    return x[1:-1] if x.startswith("(") and x.endswith(")") else x
