"""Turn a plain arithmetic expression into Casio fx-82MS key presses.

Supported syntax (what the AI prompt asks for and what sample data uses):
    numbers: 12, 3.5, 6.022e23, 1.6e-19
    operators: + - * / ^ and parentheses
    functions: sqrt( ) cbrt( ) sin( ) cos( ) tan( ) asin( ) acos( ) atan( ) ln( ) log( ) exp( ) abs( )
    constants: pi, e
Rules applied for the fx-82MS (natural/V.P.A.M. entry):
    * every function gets its own parenthesis pair -> no "sin 30+5" mistakes
    * x^2 uses the [x²] key, x^-1 the [x⁻¹] key, other powers use [^] with a bracketed exponent
    * scientific notation uses [EXP]; negative numbers use [(-)] not [-]
    * pi = [SHIFT][EXP], e^x = [SHIFT][ln], 10^x = [SHIFT][log], sin⁻¹ = [SHIFT][sin] ...
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass

FUNCS = {
    "sqrt": ["√"], "cbrt": ["SHIFT", "√"],  # fx-82MS: ∛ is SHIFT + √ (printed above the √ key)
    "sin": ["sin"], "cos": ["cos"], "tan": ["tan"],
    "asin": ["SHIFT", "sin"], "acos": ["SHIFT", "cos"], "atan": ["SHIFT", "tan"],
    "ln": ["ln"], "log": ["log"], "exp": ["SHIFT", "ln"], "abs": [],
}
TOKEN_RE = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-z_]+)|(\*\*|[-+*/^(),]))")


class CasioError(ValueError):
    pass


def tokenize(expr: str) -> list[tuple[str, str]]:
    expr = (expr.replace("×", "*").replace("·", "*").replace("÷", "/").replace("−", "-")
            .replace("√", "sqrt").replace("π", "pi").replace("**", "^"))
    pos, out = 0, []
    while pos < len(expr):
        if expr[pos].isspace():
            pos += 1
            continue
        m = TOKEN_RE.match(expr, pos)
        if not m or m.end() == pos:
            raise CasioError(f"Bilinmeyen karakter: {expr[pos:pos + 10]!r}")
        num, name, op = m.groups()
        if num:
            out.append(("num", num))
        elif name:
            low = name.lower()
            if low not in FUNCS and low not in ("pi", "e"):
                raise CasioError(f"Bilinmeyen fonksiyon/değişken: {name}")
            out.append(("name", low))
        else:
            out.append(("op", op))
        pos = m.end()
    return out


# ---------------- tiny recursive-descent parser -> AST ----------------
@dataclass
class Node:
    kind: str           # num, const, neg, bin, func, group
    value: str = ""
    left: "Node | None" = None
    right: "Node | None" = None


class _P:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, val=None):
        tok = self.peek()
        if val is not None and tok[1] != val:
            raise CasioError(f"'{val}' bekleniyordu, '{tok[1]}' bulundu")
        self.i += 1
        return tok

    def expr(self):
        n = self.term()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            n = Node("bin", op, n, self.term())
        return n

    def term(self):
        n = self.unary()
        while True:
            k, v = self.peek()
            if v in ("*", "/"):
                self.take()
                n = Node("bin", v, n, self.unary())
            elif k in ("num", "name") or v == "(":   # implicit multiplication: 2pi, 3(4+1)
                n = Node("bin", "*", n, self.unary())
            else:
                return n

    def unary(self):
        if self.peek()[1] == "-":
            self.take()
            return Node("neg", left=self.unary())
        if self.peek()[1] == "+":
            self.take()
            return self.unary()
        return self.power()

    def power(self):
        base = self.atom()
        if self.peek()[1] == "^":
            self.take()
            return Node("bin", "^", base, self.unary())   # right-assoc, allows 2^-1
        return base

    def atom(self):
        k, v = self.take()
        if k == "num":
            return Node("num", v)
        if k == "name":
            if v in ("pi", "e"):
                return Node("const", v)
            self.take("(")
            inner = self.expr()
            self.take(")")
            return Node("func", v, inner)
        if v == "(":
            inner = self.expr()
            self.take(")")
            return Node("group", left=inner)
        raise CasioError(f"Beklenmeyen ifade sonu / sembol: {v}")


def parse(expr: str) -> Node:
    p = _P(tokenize(expr))
    n = p.expr()
    if p.i != len(p.t):
        raise CasioError(f"Fazla sembol: {p.t[p.i][1]}")
    return n


# ---------------- evaluation ----------------
def evaluate(n: Node, angle: str = "Deg") -> float:
    deg = angle.lower().startswith("d")
    if n.kind == "num":
        return float(n.value)
    if n.kind == "const":
        return math.pi if n.value == "pi" else math.e
    if n.kind == "group":
        return evaluate(n.left, angle)
    if n.kind == "neg":
        return -evaluate(n.left, angle)
    if n.kind == "func":
        x = evaluate(n.left, angle)
        f = n.value
        if f in ("sin", "cos", "tan"):
            return getattr(math, f)(math.radians(x) if deg else x)
        if f in ("asin", "acos", "atan"):
            r = getattr(math, f)(x)
            return math.degrees(r) if deg else r
        return {"sqrt": math.sqrt, "cbrt": lambda v: math.copysign(abs(v) ** (1 / 3), v), "ln": math.log,
                "log": math.log10, "exp": math.exp, "abs": abs}[f](x)
    a, b = evaluate(n.left, angle), evaluate(n.right, angle)
    op = n.value
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        if b == 0:
            raise ZeroDivisionError
        return a / b
    return a ** b


# ---------------- key emission ----------------
def _num_keys(s: str) -> list[str]:
    m = re.fullmatch(r"(\d*\.?\d*)(?:[eE]([+-]?)(\d+))?", s)
    mant, sign, exp = m.group(1), m.group(2), m.group(3)
    keys = list(mant)
    if exp is not None:
        keys.append("EXP")
        if sign == "-":
            keys.append("(-)")
        keys.extend(list(exp.lstrip("0") or "0"))
    return keys


def _needs_group(n: Node) -> bool:
    return n.kind in ("bin", "neg")


def keys_for(n: Node) -> list[str]:
    if n.kind == "num":
        return _num_keys(n.value)
    if n.kind == "const":
        return ["SHIFT", "EXP"] if n.value == "pi" else ["SHIFT", "ln", "1", ")"]
    if n.kind == "group":
        return ["("] + keys_for(n.left) + [")"]
    if n.kind == "neg":
        inner = keys_for(n.left)
        return ["(-)"] + (["("] + inner + [")"] if _needs_group(n.left) else inner)
    if n.kind == "func":
        if n.value == "abs":   # fx-82MS has no Abs key: sqrt(x^2)
            return ["√", "("] + keys_for(n.left) + [")", "x²", ")"]
        inner = keys_for(n.left)
        if n.left.kind == "group":
            inner = inner[1:-1]
        return FUNCS[n.value] + ["("] + inner + [")"]
    op = n.value
    left = keys_for(n.left)
    if n.left.kind in ("bin", "neg") and (_prec(n.left) < _prec(n) or n.left.kind == "neg" and op == "^"):
        left = ["("] + left + [")"]
    if op == "^":
        if n.right.kind == "num" and n.right.value == "2":
            return _wrap_base(n.left, left) + ["x²"]
        if n.right.kind == "neg" and n.right.left.kind == "num" and n.right.left.value == "1":
            return _wrap_base(n.left, left) + ["x⁻¹"]
        right = keys_for(n.right)
        if n.right.kind != "num":
            right = right if n.right.kind == "group" else ["("] + right + [")"]
        return _wrap_base(n.left, left) + ["^"] + right
    right = keys_for(n.right)
    # a/(b*c) and a-(b+c) keep brackets; the classic fx-82MS bracket mistake
    if n.right.kind in ("bin", "neg") and (_prec(n.right) < _prec(n) or
                                            (_prec(n.right) == _prec(n) and op in ("-", "/"))):
        right = ["("] + right + [")"]
    sym = {"+": "+", "-": "−", "*": "×", "/": "÷"}[op]
    return left + [sym] + right


def _wrap_base(node: Node, keys: list[str]) -> list[str]:
    if node.kind in ("bin", "neg") and keys[:1] != ["("]:
        return ["("] + keys + [")"]
    return keys


def _prec(n: Node) -> int:
    if n.kind == "neg":
        return 2
    if n.kind != "bin":
        return 9
    return {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}[n.value]


def fmt_result(x: float) -> str:
    if x != x or x in (float("inf"), float("-inf")):
        return "Math ERROR"
    if x == 0:
        return "0"
    ax = abs(x)
    if 1e-3 <= ax < 1e10:
        s = f"{x:.10g}"
        return s
    mant, exp = f"{x:.9e}".split("e")
    mant = mant.rstrip("0").rstrip(".")
    return f"{mant} ×10^{int(exp)}"


def convert(expr: str, angle: str = "Deg") -> dict:
    """Return {'keys': [...], 'result': '..', 'value': float, 'warnings': [...]}"""
    tree = parse(expr)
    keys = keys_for(tree) + ["="]
    try:
        val = evaluate(tree, angle)
    except (ValueError, OverflowError, ZeroDivisionError):
        val = float("nan")
    warnings = []
    names = {k for k in keys}
    if names & {"sin", "cos", "tan"}:
        warnings.append(f"Açı modu {angle} olmalı (fx-82MS: MODE MODE → {'1 = Deg' if angle.lower().startswith('d') else '2 = Rad'}).")
    if "EXP" in keys:
        warnings.append("10 üzeri için [×][1][0][^] değil, [EXP] tuşunu kullan.")
    if "(-)" in keys:
        warnings.append("Negatif sayı için çıkarma [−] yerine [(-)] tuşu.")
    if "÷" in keys and "(" in keys:
        warnings.append("Paydadaki tüm çarpım/toplamı parantez içine al; parantezleri sayarak kapat.")
    return {"keys": keys, "result": fmt_result(val), "value": val, "warnings": warnings}


def enrich_steps(steps: list[dict], angle: str = "Deg") -> list[dict]:
    """Fill casio_keys/result for steps that only give casio_expr."""
    out = []
    for s in steps or []:
        s = dict(s)
        expr = (s.get("casio_expr") or "").strip()
        if expr and not s.get("casio_keys"):
            try:
                c = convert(expr, angle)
                s["casio_keys"] = c["keys"]
                s.setdefault("result", c["result"])
                if math.isfinite(c["value"]):
                    s["value"] = c["value"]
                s["casio_warnings"] = c["warnings"]
            except CasioError as e:
                s["casio_error"] = str(e)
        out.append(s)
    return out
