/* ThreeStudy · created by cont — Physics I lesson figures.
   Hand-drawn inline SVG (no textbook figures, no images, no AI). Static diagrams + a few small interactive ones.
   Keyed by lesson pool_key and section title; lessons.js calls lessonFig(lesson, section) and initLessonFigs(root). */
(() => {
const K = { mint: "#5eead4", amber: "#fbbf24", sky: "#38bdf8", pink: "#f472b6", lime: "#a3e635", violet: "#a78bfa",
  rose: "#fb7185", text: "#d5dedb", mute: "#8a9693", dim: "#4b5653", body: "#1b2725", bodyS: "#3f514d" };
const r1 = (v) => Math.round(v * 10) / 10;
const D2R = Math.PI / 180;
const SUP = { "-": "⁻", 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹" };
const sup = (n) => String(n).split("").map((c) => SUP[c] || c).join("");

// ------------------------------------------------------------------ drawing helpers
const svg = (w, h, b) => `<svg viewBox="0 0 ${w} ${h}" class="fig-svg" xmlns="http://www.w3.org/2000/svg" font-family="Inter,system-ui,sans-serif" font-size="13">${b}</svg>`;
const ln = (x1, y1, x2, y2, c = K.mute, w = 1.5, d = "") =>
  `<line x1="${r1(x1)}" y1="${r1(y1)}" x2="${r1(x2)}" y2="${r1(y2)}" stroke="${c}" stroke-width="${w}" stroke-linecap="round"${d ? ` stroke-dasharray="${d}"` : ""}/>`;
function ar(x1, y1, x2, y2, c = K.mint, w = 2.4, h = 9) {
  const dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy);
  if (L < 1.5) return "";
  h = Math.min(h, L * 0.6);
  const ux = dx / L, uy = dy / L, bx = x2 - ux * h, by = y2 - uy * h, px = -uy * h * 0.5, py = ux * h * 0.5;
  return ln(x1, y1, bx + ux, by + uy, c, w) +
    `<polygon points="${r1(x2)},${r1(y2)} ${r1(bx + px)},${r1(by + py)} ${r1(bx - px)},${r1(by - py)}" fill="${c}"/>`;
}
// polar arrow: from (x,y), length L, math angle a (degrees, counter-clockwise, y up)
const arp = (x, y, L, a, c, w) => ar(x, y, x + L * Math.cos(a * D2R), y - L * Math.sin(a * D2R), c, w);
const tx = (x, y, s, c = K.text, o = {}) =>
  `<text x="${r1(x)}" y="${r1(y)}" fill="${c}" text-anchor="${o.a || "middle"}" font-size="${o.s || 13}"${o.b ? ' font-weight="600"' : ""}>${s}</text>`;
// italic variable with optional subscript, e.g. V("v","0")
const V = (n, sub = "") => `<tspan font-style="italic">${n}</tspan>${sub ? `<tspan dy="3" font-size="9">${sub}</tspan><tspan dy="-3">​</tspan>` : ""}`;
const ci = (x, y, r, f = "none", s = K.mute, w = 1.5) => `<circle cx="${r1(x)}" cy="${r1(y)}" r="${r1(r)}" fill="${f}" stroke="${s}" stroke-width="${w}"/>`;
const rc = (x, y, w, h, f = K.body, s = K.bodyS, rx = 4, extra = "") =>
  `<rect x="${r1(x)}" y="${r1(y)}" width="${r1(w)}" height="${r1(h)}" rx="${rx}" fill="${f}" stroke="${s}" stroke-width="1.5"${extra}/>`;
const pa = (d, s = K.mute, w = 1.5, f = "none", dash = "", extra = "") =>
  `<path d="${d}" stroke="${s}" stroke-width="${w}" fill="${f}" stroke-linejoin="round" stroke-linecap="round"${dash ? ` stroke-dasharray="${dash}"` : ""}${extra}/>`;
const pt = (cx, cy, r, a) => [cx + r * Math.cos(a * D2R), cy - r * Math.sin(a * D2R)];
function arc(cx, cy, r, a1, a2, c = K.amber, w = 1.6) {
  const [x1, y1] = pt(cx, cy, r, a1), [x2, y2] = pt(cx, cy, r, a2);
  return pa(`M${r1(x1)} ${r1(y1)} A${r} ${r} 0 ${Math.abs(a2 - a1) > 180 ? 1 : 0} ${a2 > a1 ? 0 : 1} ${r1(x2)} ${r1(y2)}`, c, w);
}
function ground(x1, x2, y, c = K.dim) {
  let s = ln(x1, y, x2, y, K.mute, 1.6);
  for (let x = x1 + 4; x < x2; x += 10) s += ln(x, y + 1, x - 7, y + 8, c, 1);
  return s;
}
function wall(x, y1, y2) {
  let s = ln(x, y1, x, y2, K.mute, 1.6);
  for (let y = y1 + 4; y < y2; y += 10) s += ln(x - 1, y, x - 8, y + 7, K.dim, 1);
  return s;
}
function spring(x1, x2, y, n = 9, amp = 7, c = K.mute) {
  const lead = 8, seg = (x2 - x1 - 2 * lead) / n;
  let d = `M${r1(x1)} ${y} L${r1(x1 + lead)} ${y}`;
  for (let i = 0; i < n; i++) d += ` L${r1(x1 + lead + seg * (i + 0.5))} ${r1(y + (i % 2 ? amp : -amp))}`;
  return pa(d + ` L${r1(x2 - lead)} ${y} L${r1(x2)} ${y}`, c, 1.6);
}
function fpath(f, a, b, X, Y, n = 90) {
  let d = "";
  for (let i = 0; i <= n; i++) { const t = a + (b - a) * i / n; d += `${i ? "L" : "M"}${r1(X(t))} ${r1(Y(f(t)))} `; }
  return d;
}
// axes with arrowheads from origin (ox,oy), lengths w,h, labels
const axes = (ox, oy, w, h, xl, yl) => ar(ox, oy, ox + w, oy, K.mute, 1.4, 7) + ar(ox, oy, ox, oy - h, K.mute, 1.4, 7) +
  tx(ox + w, oy + 16, xl, K.mute, { a: "end", s: 12 }) + tx(ox + 9, oy - h + 8, yl, K.mute, { a: "start", s: 12 });
const ang = (x1, y1, x2, y2) => Math.atan2(-(y2 - y1), x2 - x1) / D2R; // math angle of a screen vector
const box = (cx, cy, w, h, deg, label = "", f = K.body) =>
  `<g transform="rotate(${r1(-deg)} ${r1(cx)} ${r1(cy)})">${rc(cx - w / 2, cy - h / 2, w, h, f)}${label ? tx(cx, cy + 4, label, K.text, { s: 12 }) : ""}</g>`;

const fig = (cap, body) => `<figure class="fig">${body}<figcaption>${cap}</figcaption></figure>`;
const rng = (k, label, min, max, step, val) =>
  `<label>${label}<input type="range" data-k="${k}" min="${min}" max="${max}" step="${step}" value="${val}"><span class="fig-out" data-o="${k}"></span></label>`;
const live = (name, cap, ctl, h = 220) =>
  `<figure class="fig" data-live="${name}"><svg viewBox="0 0 360 ${h}" class="fig-svg" xmlns="http://www.w3.org/2000/svg" font-family="Inter,system-ui,sans-serif" font-size="13"></svg>
   <div class="fig-ctl">${ctl}</div><div class="fig-read" data-read></div><figcaption>${cap}</figcaption></figure>`;
const playBtn = `<button type="button" class="btn-xs" data-play>⏸ Durdur</button>`;

// ================================================================== WEEK 1 · Measurement
const W1 = {
  "Prefixes (ön ekler)": () => {
    const X = (e) => 22 + (e + 9) / 18 * 316, P = [[-9, "n", "nano"], [-6, "µ", "micro"], [-3, "m", "milli"], [-2, "c", "centi"],
      [0, "–", "base"], [3, "k", "kilo"], [6, "M", "mega"], [9, "G", "giga"]];
    let b = ln(X(-9), 70, X(9), 70, K.mute, 1.6);
    for (let e = -9; e <= 9; e++) b += ln(X(e), 66, X(e), 74, K.dim, 1);
    P.forEach(([e, p, name], i) => {
      const c = e < 0 ? K.sky : e > 0 ? K.amber : K.mint;
      b += ln(X(e), 60, X(e), 80, c, 2) + tx(X(e), 50, p, c, { s: 17, b: 1 }) + tx(X(e), e === -2 ? 114 : 98, "10" + sup(e), K.text, { s: 12 }) + (e === -2 ? tx(X(e), 128, "centi", K.mute, { s: 10 }) : "") +
        (e === -2 ? "" : tx(X(e), 28, name, K.mute, { s: 10 }));
    });
    for (const e of [-9, -6, -3, 0, 3, 6]) b += pa(`M${X(e) + 4} 58 Q${(X(e) + X(e + 3)) / 2} 38 ${X(e + 3) - 4} 58`, K.dim, 1, "none", "3 3");
    return fig("Each main prefix step is a factor of $10^3$. Moving right multiplies by 1000; moving left divides by 1000.", svg(360, 134, b));
  },
  "Unit conversion (birim dönüşümü)": () => {
    const term = (cx, nN, nU, dN, dU, cutN, cutD) => {
      const u = (y, s, cut) => tx(cx + 3, y, s, cut ? K.rose : K.text, { a: "start", s: 15 }) +
        (cut ? ln(cx + 1, y + 3, cx + 7 + s.length * 8.5, y - 12, K.rose, 1.8) : "");
      return tx(cx - 3, 46, nN, K.text, { a: "end", s: 15 }) + u(46, nU, cutN) + ln(cx - 38, 56, cx + 38, 56, K.mute, 1.5) +
        tx(cx - 3, 76, dN, K.text, { a: "end", s: 15 }) + u(76, dU, cutD);
    };
    const b = term(52, "72", "km", "1", "h", 1, 1) + tx(108, 62, "×", K.mute, { s: 18 }) + term(168, "1000", "m", "1", "km", 0, 1) +
      tx(224, 62, "×", K.mute, { s: 18 }) + term(278, "1", "h", "3600", "s", 1, 0) + tx(330, 62, "=", K.mute, { s: 18 }) +
      tx(375, 62, "20 m/s", K.mint, { s: 16, b: 1 }) + tx(168, 104, "each fraction equals 1, so the value does not change", K.mute, { s: 11 });
    return fig("Chain conversion factors so that unwanted units cancel (red), leaving only the unit you want.", svg(420, 112, b));
  },
  "Significant figures (anlamlı basamak)": () => {
    const X = (cm) => 30 + (cm - 2) * 300;
    let b = rc(14, 76, 332, 36, "#1f2a28", K.bodyS, 3);
    for (let i = 0; i <= 10; i++) { const x = X(2 + i / 10); b += ln(x, 76, x, i % 5 ? 88 : 96, K.mute, i % 10 ? 1 : 1.6); }
    b += tx(X(2), 108, "2 cm", K.text, { s: 11 }) + tx(X(3), 108, "3 cm", K.text, { s: 11 }) +
      rc(0, 44, X(2.47), 26, "rgba(94,234,212,.18)", K.mint, 3) + ln(X(2.47), 40, X(2.47), 80, K.amber, 1.5, "3 3") +
      ar(X(2.4), 32, X(2.4), 46, K.sky, 1.5, 6) + ar(X(2.5), 32, X(2.5), 46, K.sky, 1.5, 6) +
      tx(X(2.47), 22, "2.4 | 7", K.amber, { s: 15, b: 1 }) + tx(70, 22, "certain: 2.4", K.sky, { s: 11 }) + tx(300, 22, "estimated: 7", K.amber, { s: 11 });
    return fig("The edge falls between 2.4 and 2.5 cm. Write 2.47 cm: two certain digits plus one estimated digit gives 3 significant figures.",
      svg(360, 118, b));
  },
  "Order-of-magnitude estimates": () => {
    const X = (e) => 22 + (e + 10) / 18 * 316, M = [[-10, "atom"], [-7, "virus"], [-5, "cell"], [-3, "ant"], [0.2, "human"], [2, "building"],
      [3.9, "Everest"], [7.1, "Earth"]];
    let b = ln(X(-10), 84, X(8), 84, K.mute, 1.6);
    for (let e = -10; e <= 8; e += 2) b += ln(X(e), 80, X(e), 88, K.dim, 1) + tx(X(e), 104, "10" + sup(e), K.mute, { s: 11 });
    M.forEach(([e, n], i) => { const y = i % 2 ? 30 : 52; b += ln(X(e), y + 4, X(e), 84, K.dim, 1, "2 3") + ci(X(e), 84, 4, K.mint, K.mint) + tx(X(e), y, n, K.text, { s: 11 }); });
    return fig("Sizes in metres on a powers-of-ten scale. An estimate only needs the right power of ten to show whether an answer is reasonable.",
      svg(360, 112, b));
  },
};

// ================================================================== WEEK 2 · Motion in one dimension
const W2 = {
  "Displacement vs distance": () => {
    const X = (m) => 40 + m * 35;
    let b = ln(X(-1), 112, X(8), 112, K.mute, 1.6);
    for (let m = -1; m <= 8; m++) b += ln(X(m), 108, X(m), 116, K.dim, 1) + tx(X(m), 132, m, K.mute, { s: 11 });
    b += ar(X(0), 62, X(7), 62, K.sky) + tx(X(3.5), 54, "7 m forward", K.sky, { s: 12 }) +
      ln(X(7), 62, X(7), 84, K.dim, 1, "2 3") + ar(X(7), 84, X(3), 84, K.amber) + tx(X(5), 100, "4 m back", K.amber, { s: 12 }) +
      ci(X(0), 112, 5, K.mint, K.mint) + ci(X(3), 112, 5, K.pink, K.pink) + tx(X(0), 150, "start", K.mint, { s: 11 }) + tx(X(3), 150, "end", K.pink, { s: 11 }) +
      tx(20, 16, "distance = 7 + 4 = 11 m", K.text, { a: "start", s: 12 }) + tx(20, 34, "displacement Δx = 3 − 0 = +3 m", K.mint, { a: "start", s: 12 });
    return fig("Distance adds up the whole path; displacement only compares the end point with the start point (and has a sign).", svg(360, 158, b));
  },
  "Average and instantaneous velocity": () => {
    const X = (t) => 45 + t * 56, Y = (x) => 180 - x * 9.3, f = (t) => 0.6 * t * t + 0.5 * t;
    const t1 = 1.2, t2 = 4, s = (f(t2) - f(t1)) / (t2 - t1), m = 1.2 * t1 + 0.5;
    const b = axes(45, 180, 300, 172, V("t"), V("x")) + pa(fpath(f, 0, 5, X, Y), K.text, 2.2) +
      ln(X(t1 - 0.6), Y(f(t1) - 0.6 * s), X(t2 + 0.5), Y(f(t2) + 0.5 * s), K.amber, 1.8, "6 4") +
      ln(X(t1 - 0.9), Y(f(t1) - 0.9 * m), X(t1 + 1.8), Y(f(t1) + 1.8 * m), K.mint, 2) +
      ci(X(t1), Y(f(t1)), 5, K.mint, K.mint) + ci(X(t2), Y(f(t2)), 5, K.amber, K.amber) +
      tx(X(t1) + 4, Y(f(t1)) + 20, "P", K.mint, { a: "start" }) + tx(X(t2) + 8, Y(f(t2)) + 4, "Q", K.amber, { a: "start" }) +
      tx(X(0.25), 30, "secant slope = average v (P to Q)", K.amber, { a: "start", s: 12 }) +
      tx(X(0.25), 48, "tangent slope = instantaneous v at P", K.mint, { a: "start", s: 12 });
    return fig("On an $x$–$t$ graph the average velocity between P and Q is the slope of the secant; the instantaneous velocity at P is the slope of the tangent.",
      svg(360, 202, b));
  },
  "Acceleration": () => {
    const X = (t) => 45 + t * 34, Y = (v) => 170 - v * 14;
    const b = axes(45, 170, 190, 160, V("t"), V("v")) + ln(X(0), Y(2), X(5), Y(10), K.mint, 2.4) + ln(X(0), Y(6), X(5), Y(6), K.sky, 2.4) +
      ln(X(0), Y(10.5), X(5), Y(2.5), K.pink, 2.4) +
      tx(X(5) + 8, Y(10) + 4, "a > 0: speeding up", K.mint, { a: "start", s: 12 }) + tx(X(5) + 8, Y(6) + 4, "a = 0: constant v", K.sky, { a: "start", s: 12 }) +
      tx(X(5) + 8, Y(2.5) + 4, "a < 0: slowing down", K.pink, { a: "start", s: 12 }) +
      tx(X(2.5), 192, "acceleration = slope of the v–t graph", K.mute, { s: 11 });
    return fig("Acceleration is the slope of the velocity–time graph. A negative slope with positive velocity means the object is slowing down.",
      svg(360, 198, b));
  },
  "Constant-acceleration equations": () => live("kin1d",
    "Change $v_0$ and $a$. The shaded area under the $v$–$t$ graph equals the displacement, which is the height reached on the $x$–$t$ graph after 6 s.",
    rng("v0", "v₀", -10, 10, 1, 4) + rng("a", "a", -4, 4, 0.5, -1.5), 210),
  "Free fall (serbest düşme)": () => {
    let b = ln(70, 26, 70, 300, K.dim, 1, "3 4") + tx(70, 18, "0 m", K.mute, { s: 11 });
    [0, 1, 2, 3].forEach((t) => {
      const y = 28 + 4.9 * t * t * 5.4, v = 9.8 * t;
      b += ci(110, y, 8, "rgba(94,234,212,.25)", K.mint, 2) + ar(130, y, 130, y + v * 1.2, K.sky, 2.2, 8) + ar(94, y - 4, 94, y + 12, K.pink, 1.6, 6) +
        tx(150, y + 4, `t = ${t} s · v = ${(v).toFixed(1)} m/s · fallen ${(4.9 * t * t).toFixed(1)} m`, K.text, { a: "start", s: 12 });
    });
    b += tx(150, 190, "pink: a = g = 9.8 m/s², always down", K.pink, { a: "start", s: 11 }) +
      tx(150, 172, "blue: v grows 9.8 m/s each second", K.sky, { a: "start", s: 11 });
    return fig("A ball dropped from rest, shown every 1 s. The acceleration $g$ never changes, so the velocity grows linearly and the gaps grow like $t^2$.",
      svg(360, 306, b));
  },
};

// ================================================================== WEEK 3 · Vectors
const W3 = {
  "Scalars and vectors": () => {
    const O = [60, 165], A = [205, 132], R = [258, 40];
    const b = ln(O[0], O[1], O[0] + R[0] - A[0], O[1] + R[1] - A[1], K.dim, 1.2, "5 4") + ln(O[0] + R[0] - A[0], O[1] + R[1] - A[1], R[0], R[1], K.dim, 1.2, "5 4") +
      ar(O[0], O[1], A[0], A[1], K.mint) + ar(A[0], A[1], R[0], R[1], K.sky) + ar(O[0], O[1], R[0], R[1], K.amber, 2.8) +
      tx(140, 168, "A", K.mint, { b: 1 }) + tx(246, 94, "B", K.sky, { b: 1, a: "start" }) + tx(140, 88, "R = A + B", K.amber, { b: 1, a: "end" }) +
      tx(300, 180, "head-to-tail", K.mute, { s: 11 });
    return fig("Vectors add head-to-tail: put the tail of $\\vec B$ on the head of $\\vec A$; the resultant goes from the first tail to the last head (dashed: the same result as a parallelogram).",
      svg(360, 190, b));
  },
  "Components (bileşenler)": () => live("comps",
    "Drag the sliders. $A_x = A\\cos\\theta$ and $A_y = A\\sin\\theta$; their signs follow the quadrant the vector points into.",
    rng("A", "A", 1, 10, 0.5, 8) + rng("th", "θ", 0, 360, 5, 35), 230),
  "Magnitude and direction": () => {
    const O = [205, 126], s = 20, T = [O[0] - 3 * s, O[1] - 4 * s], W = [O[0] + 3 * s, O[1] + 4 * s];
    const b = ln(40, O[1], 345, O[1], K.dim, 1) + ln(O[0], 12, O[0], 212, K.dim, 1) +
      ar(O[0], O[1], W[0], W[1], K.rose, 1.8) + ln(O[0], O[1], W[0], W[1], "#0000", 1) +
      ar(O[0], O[1], T[0], T[1], K.mint, 2.8) + arc(O[0], O[1], 24, 0, 126.9, K.mint) + arc(O[0], O[1], 34, 0, -53.1, K.rose) +
      tx(T[0] - 6, T[1] - 6, "A = (−3, 4)", K.mint, { a: "end", b: 1 }) +
      tx(224, 38, "tan⁻¹(4 / −3) = −53.1°", K.rose, { a: "start", s: 11 }) + tx(224, 54, "→ wrong direction ✗", K.rose, { a: "start", s: 11 }) +
      tx(224, 78, "add 180°: 126.9° ✓", K.mint, { a: "start", s: 12, b: 1 }) + tx(266, 196, "−53.1°", K.rose, { s: 11 });
    return fig("$\\tan^{-1}$ only returns angles between −90° and 90°. When $A_x<0$ add 180°, then check the answer against a sketch.", svg(360, 216, b));
  },
  "Unit vectors": () => {
    const P = (x, y, z) => [150 + y * 30 - x * 18, 146 + x * 13 - z * 30], O = P(0, 0, 0);
    const a = P(2, 0, 0), b2 = P(2, 3, 0), c = P(2, 3, 2);
    const b = ln(O[0], O[1], ...P(4, 0, 0), K.dim, 1.2) + ln(O[0], O[1], ...P(0, 6.2, 0), K.dim, 1.2) + ln(O[0], O[1], ...P(0, 0, 4), K.dim, 1.2) +
      tx(...P(4.3, 0, 0), V("x"), K.mute) + tx(P(0, 6.4, 0)[0], P(0, 6.4, 0)[1] + 4, V("y"), K.mute) + tx(P(0, 0, 4.2)[0], P(0, 0, 4.2)[1], V("z"), K.mute) +
      ln(...O, ...a, K.dim, 1.2, "4 4") + ln(...a, ...b2, K.dim, 1.2, "4 4") + ln(...b2, ...c, K.dim, 1.2, "4 4") + ln(...O, ...b2, K.dim, 1, "2 4") +
      ar(...O, ...P(1, 0, 0), K.pink, 2.8) + ar(...O, ...P(0, 1, 0), K.sky, 2.8) + ar(...O, ...P(0, 0, 1), K.lime, 2.8) +
      tx(P(1, 0, 0)[0] - 10, P(1, 0, 0)[1] + 4, "î", K.pink, { b: 1, s: 15 }) + tx(P(0, 1, 0)[0] + 2, P(0, 1, 0)[1] + 18, "ĵ", K.sky, { b: 1, s: 15 }) +
      tx(P(0, 0, 1)[0] - 10, P(0, 0, 1)[1] + 6, "k̂", K.lime, { b: 1, s: 15 }) +
      ar(...O, ...c, K.amber, 2.6) + tx(c[0] + 8, c[1] - 6, "A = 2î + 3ĵ + 2k̂", K.amber, { a: "start", b: 1 });
    return fig("$\\hat i, \\hat j, \\hat k$ have length 1 and point along $x$, $y$, $z$. A vector is its components times the unit vectors (dashed path: 2 along $x$, 3 along $y$, 2 along $z$).",
      svg(360, 212, b));
  },
  "Dot (scalar) product": () => {
    const O = [45, 160], aA = 12, aB = 52, A = pt(...O, 270, aA), B = pt(...O, 155, aB), p = 155 * Math.cos((aB - aA) * D2R), F = pt(...O, p, aA);
    const off = [Math.sin(aA * D2R) * 12, Math.cos(aA * D2R) * 12];
    const b = ar(...O, ...A, K.mint) + ar(...O, ...B, K.sky) + ln(...B, ...F, K.dim, 1.4, "4 4") +
      ln(O[0] + off[0], O[1] + off[1], F[0] + off[0], F[1] + off[1], K.amber, 4) + arc(...O, 34, aA, aB, K.text) +
      tx(O[0] + 44, O[1] - 18, "θ", K.text, { a: "start" }) + tx(A[0] - 4, A[1] - 10, "A", K.mint, { b: 1 }) + tx(B[0] - 8, B[1] - 4, "B", K.sky, { b: 1, a: "end" }) +
      tx((O[0] + F[0]) / 2 + 6, (O[1] + F[1]) / 2 + 30, "B cos θ", K.amber, { b: 1 }) +
      tx(345, 40, "A · B = A (B cos θ)", K.text, { a: "end", b: 1 }) + tx(345, 58, "= " + V("A", "x") + V("B", "x") + " + " + V("A", "y") + V("B", "y") + " + " + V("A", "z") + V("B", "z"), K.mute, { a: "end", s: 12 });
    return fig("The dot product multiplies $A$ by the part of $\\vec B$ that lies along $\\vec A$ (the projection $B\\cos\\theta$). Perpendicular vectors give zero.",
      svg(360, 186, b));
  },
  "Cross (vector) product": () => {
    const O = [110, 160], A = [265, 160], B = [185, 112], AB = [A[0] + B[0] - O[0], A[1] + B[1] - O[1]], C = [110, 36];
    const b = pa(`M${O} L${A} L${AB} L${B} Z`, K.mint, 1, "rgba(94,234,212,.12)", "4 3") + ar(...O, ...A, K.mint) + ar(...O, ...B, K.sky) +
      ar(...O, ...C, K.amber, 2.8) + arc(...O, 30, 0, ang(...O, ...B), K.text) + tx(O[0] + 38, O[1] - 6, "θ", K.text, { a: "start", s: 12 }) +
      tx(A[0] + 6, A[1] + 4, "A", K.mint, { a: "start", b: 1 }) + tx(B[0] - 2, B[1] - 8, "B", K.sky, { b: 1 }) +
      tx(C[0] + 10, C[1] + 8, "C = A × B", K.amber, { a: "start", b: 1 }) +
      tx(232, 146, "area = AB sin θ", K.mint, { s: 11 }) +
      tx(20, 196, "right hand: fingers from A to B, thumb gives C.  B × A = −A × B", K.mute, { a: "start", s: 11 });
    return fig("$\\vec A\\times\\vec B$ is perpendicular to both vectors; its size equals the area of the parallelogram they span.", svg(360, 204, b));
  },
};

// ================================================================== WEEK 4 · Motion in two dimensions
const bez = (t, p0, p1, p2, p3) => (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t * t * p2 + t ** 3 * p3;
const W4 = {
  "Position, velocity, acceleration vectors": () => {
    const X = [30, 110, 260, 340], Y = [175, 15, 25, 160], t = 0.33, P = [bez(t, ...X), bez(t, ...Y)];
    const dx = bez(t + 0.01, ...X) - P[0], dy = bez(t + 0.01, ...Y) - P[1], L = Math.hypot(dx, dy), u = [dx / L, dy / L];
    const O = [18, 188];
    const b = pa(`M${X[0]} ${Y[0]} C${X[1]} ${Y[1]}, ${X[2]} ${Y[2]}, ${X[3]} ${Y[3]}`, K.dim, 2, "none", "6 5") + ci(...O, 3, K.mute, K.mute) +
      ar(...O, ...P, K.mute, 1.6) + ci(...P, 5, K.text, K.text) + ar(...P, P[0] + u[0] * 75, P[1] + u[1] * 75, K.sky, 2.6) +
      ar(...P, P[0] + 18, P[1] + 55, K.pink, 2.6) + tx(P[0] - 40, P[1] + 70, V("r"), K.mute, { s: 15 }) +
      tx(P[0] + u[0] * 75 + 6, P[1] + u[1] * 75 - 4, V("v") + " (tangent)", K.sky, { a: "start" }) +
      tx(P[0] + 26, P[1] + 78, V("a") + " (toward the inside of the bend)", K.pink, { a: "start" });
    return fig("$\\vec v$ is always tangent to the path. $\\vec a$ points toward the inside of the curve when the direction changes (plus a forward part if the speed also changes).",
      svg(360, 196, b));
  },
  "Projectile motion (eğik atış)": () => live("proj",
    "Set the launch speed and angle. Horizontal velocity (blue) stays the same; vertical velocity (pink) shrinks, is zero at the top, then grows downward. Dashed curve: the complementary angle $90°-\\theta$, which lands at the same spot.",
    rng("v", "v₀", 5, 30, 1, 20) + rng("th", "θ", 5, 85, 1, 40) + playBtn, 220),
  "Range and maximum height": () => {
    const g = 9.8, v = 20, X = (x) => 25 + x * 7.4, Y = (y) => 172 - y * 7.4;
    let b = ground(10, 350, 172);
    [[15, K.dim], [30, K.sky], [45, K.mint], [60, K.amber], [75, K.pink]].forEach(([a, c]) => {
      const vx = v * Math.cos(a * D2R), vy = v * Math.sin(a * D2R), T = 2 * vy / g, H = vy * vy / 2 / g;
      let d = ""; for (let i = 0; i <= 60; i++) { const t = T * i / 60; d += `${i ? "L" : "M"}${r1(X(vx * t))} ${r1(Y(vy * t - g * t * t / 2))} `; }
      b += pa(d, c, a === 45 ? 2.8 : 2) + tx(X(vx * T / 2), Y(H) - 6, a + "°", c, { s: 12, b: 1 });
    });
    b += tx(X(40.8), 190, "R(45°) = v₀²/g", K.mint, { a: "end", s: 11 });
    return fig("Same launch speed, different angles. 45° gives the longest range; complementary angles (30° & 60°, 15° & 75°) give equal ranges, but the steeper one goes higher and stays longer in the air.",
      svg(360, 196, b));
  },
  "Horizontal launch": () => {
    const X = (x) => 40 + x * 8, Y = (y) => 40 + y * 8, vx = 10;
    let b = rc(-4, 40, 44, 170, "#18201f", K.bodyS, 2) + ground(40, 350, 200) +
      pa(fpath((t) => t, 0, 2.02, (t) => X(vx * t), (t) => Y(4.9 * t * t)), K.dim, 1.2, "none", "4 4");
    for (let i = 0; i <= 4; i++) {
      const t = i * 0.5, x = X(vx * t), y = Y(4.9 * t * t);
      b += ln(x, 30, x, y, K.dim, 1, "2 4") + ln(40, y, x, y, K.dim, 1, "2 4") + ci(x, 30, 2.5, K.sky, K.sky) + ci(44, y, 2.5, K.pink, K.pink) +
        ci(x, y, 6, "rgba(94,234,212,.25)", K.mint, 2) + ar(x, y, x + vx * 2.2, y, K.sky, 2, 7) + (i ? ar(x, y, x, y + 9.8 * t * 2.2, K.pink, 2, 7) : "");
    }
    b += tx(200, 20, "x: equal steps (vₓ constant)", K.sky, { s: 11 }) + tx(56, 172, "y: growing steps", K.pink, { a: "start", s: 11 });
    return fig("Launched horizontally from a cliff, shown every 0.5 s. The horizontal and vertical motions are independent: constant $v_x$, and free fall in $y$.",
      svg(360, 212, b));
  },
  "Uniform circular motion": () => {
    const C = [150, 105], r = 80;
    let b = ci(...C, r, "none", K.dim, 1.5) + ci(...C, 3, K.mute, K.mute);
    [35, 155, 265].forEach((a, i) => {
      const P = pt(...C, r, a);
      b += ci(...P, 6, K.text, K.text) + arp(...P, 58, a + 90, K.sky) + ar(...P, ...pt(...C, r - 46, a), K.pink);
      const tp = pt(...P, 58, a + 90);
      if (!i) b += tx(tp[0] - 8, tp[1] + 14, V("v"), K.sky, { b: 1, s: 15, a: "end" }) + tx(...pt(...pt(...C, r - 24, a), 14, a + 90), V("a", "c"), K.pink, { b: 1, s: 15 }) +
        ln(...C, ...P, K.dim, 1, "3 3");
    });
    b += tx(255, 70, "speed constant", K.text, { a: "start", s: 12 }) + tx(255, 88, "direction changes", K.text, { a: "start", s: 12 }) +
      tx(255, 118, V("a", "c") + " = v² / r", K.pink, { a: "start", b: 1 }) + tx(255, 136, "always to the centre", K.pink, { a: "start", s: 11 });
    return fig("In uniform circular motion $\\vec v$ is tangent and the centripetal acceleration always points to the centre, so the two are perpendicular.", svg(360, 200, b));
  },
  "Relative velocity (bağıl hız)": () => {
    let b = rc(0, 0, 360, 30, "#141c1a", "none", 0) + rc(0, 182, 360, 30, "#141c1a", "none", 0) + rc(0, 30, 360, 152, "rgba(56,189,248,.07)", "none", 0) +
      ln(0, 30, 360, 30, K.mute) + ln(0, 182, 360, 182, K.mute);
    for (const [x, y] of [[250, 70], [290, 120], [230, 160], [320, 60]]) b += ar(x, y, x + 22, y, "rgba(56,189,248,.45)", 1.4, 6);
    b += ar(80, 176, 80, 50, K.mint) + ar(80, 50, 190, 50, K.sky) + ar(80, 176, 190, 50, K.amber, 2.8) + ln(190, 50, 190, 30, K.dim, 1, "3 3") +
      tx(72, 120, V("v", "BW"), K.mint, { a: "end", b: 1 }) + tx(135, 44, V("v", "WE"), K.sky, { b: 1 }) + tx(150, 128, V("v", "BE"), K.amber, { a: "start", b: 1 }) +
      tx(200, 22, "lands downstream", K.mute, { a: "start", s: 11 }) + `<polygon points="70,186 90,186 86,196 74,196" fill="${K.text}"/>` +
      tx(195, 205, V("v", "BE") + " = " + V("v", "BW") + " + " + V("v", "WE"), K.text, { a: "start", s: 12 });
    return fig("A boat aims straight across (velocity relative to water) while the river carries it sideways. Its velocity relative to the Earth is the vector sum.",
      svg(360, 212, b));
  },
};

// ================================================================== WEEK 4 · Laws of motion
const W4L = {
  "First law: inertia (eylemsizlik)": () => {
    let b = ln(10, 84, 350, 84, "#7dd3fc", 1.6);
    [40, 110, 180, 250, 320].forEach((x, i) => b += `<ellipse cx="${x}" cy="76" rx="18" ry="7" fill="${K.body}" stroke="${K.mint}" stroke-opacity="${0.3 + i * 0.17}" stroke-width="2"/>` +
      ar(x - 10, 56, x + 22, 56, K.sky, 2, 7));
    b += tx(180, 24, "ΣF = 0  →  same velocity: same speed, same direction", K.text, { s: 12 }) + tx(180, 104, "a puck on smooth ice, equal time intervals", K.mute, { s: 11 });
    return fig("With no net force an object keeps its velocity. It does not need a force to keep moving; it needs a force to change its motion.", svg(360, 112, b));
  },
  "Second law": () => {
    const b = ground(10, 350, 150) + rc(100, 34, 50, 36) + tx(125, 57, V("m"), K.text) + ar(40, 52, 98, 52, K.amber) + ar(130, 22, 190, 22, K.pink) +
      rc(100, 96, 80, 54) + tx(140, 128, "2" + V("m"), K.text) + ar(40, 123, 98, 123, K.amber) + ar(140, 86, 170, 86, K.pink) +
      tx(30, 46, V("F"), K.amber, { a: "end" }) + tx(30, 118, V("F"), K.amber, { a: "end" }) + tx(196, 26, V("a"), K.pink, { a: "start" }) +
      tx(176, 90, V("a") + " / 2", K.pink, { a: "start" }) + tx(250, 70, "a = ΣF / m", K.text, { a: "start", b: 1, s: 15 });
    return fig("The same net force gives half the acceleration to twice the mass: $\\vec a = \\sum\\vec F/m$, and $\\vec a$ points along the net force.", svg(360, 160, b));
  },
  "Third law: action–reaction": () => {
    const b = ground(10, 350, 110) + rc(90, 50, 80, 60) + rc(170, 50, 80, 60) + tx(130, 86, "A", K.text, { b: 1 }) + tx(210, 86, "B", K.text, { b: 1 }) +
      ar(170, 40, 238, 40, K.amber) + ar(170, 126, 102, 126, K.sky) +
      tx(204, 30, "force on B by A", K.amber, { s: 12 }) + tx(136, 146, "force on A by B", K.sky, { s: 12 }) +
      tx(180, 168, "equal size, opposite direction, acting on DIFFERENT objects", K.mute, { s: 11 });
    return fig("Action–reaction forces never cancel each other, because they act on different objects. Draw each one only on the free-body diagram of the object it acts on.",
      svg(360, 176, b));
  },
  "Weight and normal force": () => {
    const b = ground(20, 160, 130) + rc(60, 80, 60, 50) + ar(90, 105, 90, 45, K.mint) + ar(90, 105, 90, 165, K.amber) +
      tx(98, 52, V("n"), K.mint, { a: "start", b: 1 }) + tx(98, 162, V("m") + V("g"), K.amber, { a: "start", b: 1 }) + tx(90, 186, "at rest: n = mg", K.text, { s: 12 }) +
      rc(210, 18, 110, 140, "rgba(255,255,255,.02)", K.dim, 6) + ground(214, 316, 130) + rc(240, 80, 50, 50) +
      ar(265, 105, 265, 27, K.mint) + ar(265, 105, 265, 165, K.amber) + ar(334, 110, 334, 60, K.pink, 2.2) +
      tx(273, 36, V("n"), K.mint, { a: "start", b: 1 }) + tx(273, 162, V("m") + V("g"), K.amber, { a: "start", b: 1 }) + tx(342, 92, V("a"), K.pink, { a: "start" }) +
      tx(265, 186, "lift speeding up:", K.text, { s: 12 }) + tx(265, 202, "n = m(g + a) > mg", K.text, { s: 12 });
    return fig("The normal force is whatever the surface must push to stop you sinking into it. It equals $mg$ only on a level floor with no vertical acceleration.",
      svg(360, 208, b));
  },
  "Tension and free-body diagrams (serbest cisim diyagramı)": () => {
    const k = [110, 100], a1 = [40, 22], a2 = [170, 22], u1 = [a1[0] - k[0], a1[1] - k[1]], u2 = [a2[0] - k[0], a2[1] - k[1]];
    const L1 = Math.hypot(...u1), L2 = Math.hypot(...u2), c1 = [u1[0] / L1, u1[1] / L1], c2 = [u2[0] / L2, u2[1] / L2];
    // solve T1 c1 + T2 c2 = (0, W) in screen coords (W upward = negative y)
    const W = 80, det = c1[0] * c2[1] - c1[1] * c2[0], T1 = (0 * c2[1] - (-W) * c2[0]) / det, T2 = (c1[0] * (-W) - c1[1] * 0) / det;
    const F = [282, 92];
    const b = ln(14, 22, 196, 22, K.mute, 2) + ln(...a1, ...k, K.text, 1.6) + ln(...a2, ...k, K.text, 1.6) + ln(...k, 110, 128, K.text, 1.6) +
      pa("M96 128 L124 128 L132 146 L88 146 Z", K.amber, 1.5, "rgba(251,191,36,.18)") + ci(...k, 3, K.text, K.text) +
      tx(60, 70, "1", K.mute, { s: 11 }) + tx(152, 70, "2", K.mute, { s: 11 }) + ln(222, 10, 222, 190, K.dim, 1, "2 5") +
      ln(F[0] - 60, F[1], F[0] + 60, F[1], K.dim, 1, "3 3") + ln(F[0], F[1] - 80, F[0], F[1] + 90, K.dim, 1, "3 3") +
      ar(...F, F[0] + c1[0] * T1, F[1] + c1[1] * T1, K.sky) + ar(...F, F[0] + c2[0] * T2, F[1] + c2[1] * T2, K.mint) + ar(...F, F[0], F[1] + W, K.amber) +
      ci(...F, 4, K.text, K.text) + tx(F[0] + c1[0] * T1 - 6, F[1] + c1[1] * T1 - 4, V("T", "1"), K.sky, { a: "end", b: 1 }) +
      tx(F[0] + c2[0] * T2 + 6, F[1] + c2[1] * T2 - 4, V("T", "2"), K.mint, { a: "start", b: 1 }) + tx(F[0] + 8, F[1] + W - 2, V("m") + V("g"), K.amber, { a: "start", b: 1 }) +
      tx(110, 186, "the situation", K.mute, { s: 11 }) + tx(282, 196, "free-body diagram of the knot", K.mute, { s: 11 });
    return fig("Isolate one object (here the knot), draw every force on it as an arrow from one point, choose axes, then write $\\sum F_x = 0$ and $\\sum F_y = 0$.",
      svg(360, 204, b));
  },
  "Connected objects": () => {
    const b = ln(20, 80, 258, 80, K.mute, 2) + ln(40, 80, 40, 150, K.mute, 2) + ln(240, 80, 240, 150, K.mute, 2) +
      ci(262, 82, 12, K.body, K.mute, 1.6) + ci(262, 82, 2.5, K.mute, K.mute) + ln(150, 70, 262, 70, K.text, 1.4) + ln(274, 82, 274, 130, K.text, 1.4) +
      rc(90, 50, 60, 30) + tx(120, 70, V("m", "1"), K.text) + rc(256, 130, 36, 40) + tx(274, 155, V("m", "2"), K.text) +
      ar(152, 60, 200, 60, K.amber, 2.2) + tx(176, 52, V("T"), K.amber, { b: 1 }) + ar(286, 128, 286, 98, K.amber, 2.2) + tx(296, 108, V("T"), K.amber, { a: "start", b: 1 }) +
      ar(274, 172, 274, 210, K.pink, 2.2) + tx(284, 206, V("m", "2") + V("g"), K.pink, { a: "start", b: 1 }) +
      ar(92, 36, 140, 36, K.lime, 2) + tx(86, 40, V("a"), K.lime, { a: "end" }) + ar(318, 130, 318, 168, K.lime, 2) + tx(326, 154, V("a"), K.lime, { a: "start" }) +
      tx(20, 206, "same rope → same T and same size of a", K.mute, { a: "start", s: 11 });
    return fig("Two objects joined by a light rope over a frictionless pulley share the tension $T$ and the size of the acceleration. Write Newton's 2nd law for each one separately.",
      svg(360, 216, b));
  },
};

// ================================================================== WEEK 5 · Friction, circular dynamics
const W5 = {
  "Friction (sürtünme)": () => {
    const b = axes(45, 175, 300, 165, "applied force " + V("F"), "friction " + V("f")) + ln(45, 175, 185, 52, K.mint, 2.4) + ln(185, 52, 185, 88, K.dim, 1.4, "3 3") +
      ln(185, 88, 335, 88, K.amber, 2.4) + ln(45, 52, 185, 52, K.dim, 1, "3 4") + ln(45, 88, 185, 88, K.dim, 1, "3 4") +
      tx(40, 56, "μₛn", K.mint, { a: "end", s: 12 }) + tx(40, 92, "μₖn", K.amber, { a: "end", s: 12 }) +
      tx(120, 140, "at rest: fₛ = F", K.mint, { s: 12 }) + tx(260, 78, "sliding: fₖ = μₖn", K.amber, { s: 12 }) + tx(185, 192, "starts to slide", K.mute, { s: 11 });
    return fig("Static friction matches the push until it reaches its maximum $\\mu_s n$. Once the object slides, kinetic friction is constant and a little smaller.",
      svg(360, 200, b));
  },
  "Inclined plane (eğik düzlem)": () => live("incline",
    "Tilt the slope and change the static friction coefficient. The block starts sliding when $\\tan\\theta > \\mu_s$ (here $\\mu_k$ is taken as $0.8\\,\\mu_s$).",
    rng("th", "θ", 0, 60, 1, 25) + rng("mu", "μₛ", 0, 1, 0.05, 0.5), 230),
  "Uniform circular motion dynamics": () => {
    const C = [150, 108], r = 78, a = 150, P = pt(...C, r, a), tdir = a + 90, E = pt(...P, 100, tdir);
    const b = ci(...C, r, "none", K.dim, 1.4, ) + ci(...C, 4, K.mute, K.mute) + ln(...C, ...P, K.text, 1.4) + ci(...P, 7, K.text, K.text) +
      ln(...P, ...E, K.dim, 1.4, "5 5") + arp(...P, 55, tdir, K.sky) + ar(...P, ...pt(...C, r - 50, a), K.amber) +
      tx(...pt(...P, 66, tdir + 12), V("v"), K.sky, { b: 1, s: 15 }) + tx(...pt(...pt(...C, r - 25, a), 14, a + 90), V("T"), K.amber, { b: 1, s: 15 }) +
      tx(236, 168, "dashed: if the string", K.mute, { a: "start", s: 11 }) + tx(236, 182, "breaks, it flies off", K.mute, { a: "start", s: 11 }) + tx(236, 196, "along the tangent", K.mute, { a: "start", s: 11 }) +
      tx(240, 130, "ΣF toward centre", K.text, { a: "start", s: 12 }) + tx(240, 148, "= m v² / r", K.amber, { a: "start", b: 1 });
    return fig("Top view of a ball whirled on a string. The tension supplies the centripetal force; without it the ball moves off along the tangent, not outward.",
      svg(360, 204, b));
  },
  "Flat and banked curves": () => {
    const A = [50, 172], Bp = [310, 86], th = ang(...A, ...Bp), M = [(A[0] + Bp[0]) / 2, (A[1] + Bp[1]) / 2];
    const nx = -Math.sin(th * D2R), ny = -Math.cos(th * D2R), Cc = [M[0] + nx * 17, M[1] + ny * 17], N = 80;
    const b = ln(...A, ...Bp, K.mute, 2.4) + ln(A[0], A[1], 330, A[1], K.dim, 1, "4 4") + arc(...A, 40, 0, th, K.text) + tx(A[0] + 50, A[1] - 6, "θ", K.text, { a: "start" }) +
      box(...Cc, 56, 26, th) + ar(...Cc, Cc[0] + nx * N, Cc[1] + ny * N, K.mint) + ar(...Cc, Cc[0], Cc[1] + 76, K.amber) +
      ln(Cc[0] + nx * N, Cc[1] + ny * N, Cc[0], Cc[1] + ny * N, K.dim, 1, "3 3") + ar(...Cc, Cc[0] + nx * N, Cc[1], K.pink, 2) +
      tx(Cc[0] + nx * N - 4, Cc[1] + ny * N - 6, V("n"), K.mint, { b: 1, s: 15 }) + tx(Cc[0] + 8, Cc[1] + 74, V("m") + V("g"), K.amber, { a: "start", b: 1 }) +
      tx(Cc[0] + nx * N - 6, Cc[1] + 16, "n sin θ", K.pink, { a: "end", s: 12 }) + ar(130, 80, 20, 80, K.dim, 1.6) + tx(24, 72, "to the centre of the curve", K.mute, { a: "start", s: 11 }) +
      tx(345, 22, "n cos θ = mg", K.text, { a: "end", s: 12 }) + tx(345, 40, "n sin θ = mv²/r", K.pink, { a: "end", s: 12 }) +
      tx(345, 58, "no friction needed if tan θ = v²/(rg)", K.mute, { a: "end", s: 11 });
    return fig("On a banked curve the horizontal part of the normal force points to the centre and supplies the centripetal force (on a flat road only friction can).",
      svg(360, 200, b));
  },
  "Vertical circles": () => {
    const C = [130, 104], r = 78, T = [C[0], C[1] - r], Bt = [C[0], C[1] + r];
    const b = ci(...C, r, "none", K.dim, 1.4) + ci(...C, 3, K.mute, K.mute) + ln(...C, ...T, K.text, 1.2) + ln(...C, ...Bt, K.text, 1.2) +
      ci(...T, 7, K.text, K.text) + ci(...Bt, 7, K.text, K.text) +
      ar(T[0] - 9, T[1], T[0] - 9, T[1] + 44, K.amber) + ar(T[0] + 9, T[1], T[0] + 9, T[1] + 34, K.pink) +
      ar(Bt[0] - 9, Bt[1], Bt[0] - 9, Bt[1] - 64, K.amber) + ar(Bt[0] + 9, Bt[1], Bt[0] + 9, Bt[1] + 34, K.pink) +
      tx(T[0] - 16, T[1] + 30, V("T"), K.amber, { a: "end", b: 1 }) + tx(T[0] + 16, T[1] + 30, V("m") + V("g"), K.pink, { a: "start", b: 1 }) +
      tx(Bt[0] - 16, Bt[1] - 40, V("T"), K.amber, { a: "end", b: 1 }) + tx(Bt[0] + 16, Bt[1] + 30, V("m") + V("g"), K.pink, { a: "start", b: 1 }) +
      tx(226, 44, "top: T + mg = mv²/r", K.text, { a: "start", s: 11 }) + tx(232, 62, "slack if v < √(gr)", K.mute, { a: "start", s: 11 }) +
      tx(226, 178, "bottom: T − mg = mv²/r", K.text, { a: "start", s: 11 }) + tx(232, 196, "tension is largest here", K.mute, { a: "start", s: 11 });
    return fig("For a ball on a string in a vertical circle, take the direction toward the centre as positive at each point: at the top both forces point to the centre, at the bottom only the tension does.",
      svg(360, 228, b));
  },
  "Atwood machine": () => {
    const b = ln(130, 10, 230, 10, K.mute, 2) + ln(180, 10, 180, 40, K.mute, 1.6) + ci(180, 40, 22, K.body, K.mute, 1.6) + ci(180, 40, 3, K.mute, K.mute) +
      ln(158, 40, 158, 118, K.text, 1.4) + ln(202, 40, 202, 140, K.text, 1.4) + rc(140, 118, 36, 36) + rc(180, 140, 44, 52) +
      tx(158, 141, V("m", "1"), K.text) + tx(202, 171, V("m", "2"), K.text) +
      ar(132, 136, 132, 96, K.amber, 2.2) + ar(132, 136, 132, 170, K.pink, 2.2) + ar(232, 166, 232, 126, K.amber, 2.2) + ar(232, 166, 232, 216, K.pink, 2.2) +
      tx(124, 104, V("T"), K.amber, { a: "end", b: 1 }) + tx(124, 168, V("m", "1") + V("g"), K.pink, { a: "end", b: 1 }) +
      tx(240, 132, V("T"), K.amber, { a: "start", b: 1 }) + tx(240, 214, V("m", "2") + V("g"), K.pink, { a: "start", b: 1 }) +
      ar(96, 150, 96, 120, K.lime, 2) + ar(270, 150, 270, 180, K.lime, 2) + tx(88, 140, V("a"), K.lime, { a: "end" }) + tx(278, 170, V("a"), K.lime, { a: "start" }) +
      tx(300, 60, "a = (m₂ − m₁) g", K.text, { s: 12 }) + ln(250, 66, 350, 66, K.mute, 1) + tx(300, 82, "m₁ + m₂", K.text, { s: 12 });
    return fig("Atwood machine ($m_2>m_1$): the heavier side goes down. Both masses feel the same tension and have the same size of acceleration.", svg(360, 228, b));
  },
};

// ================================================================== WEEK 6 · Work and kinetic energy
const W6 = {
  "Work by a constant force": () => {
    const C = [105, 108], th = 32, F = pt(...C, 95, th);
    const b = ground(10, 350, 130) + rc(70, 86, 70, 44) + rc(240, 86, 70, 44, "none", K.dim, 4, ' stroke-dasharray="4 4"') +
      ar(...C, ...F, K.amber, 2.8) + ln(...C, F[0], C[1], K.lime, 2, "5 4") + ln(F[0], C[1], ...F, K.dim, 1.4, "3 3") + arc(...C, 30, 0, th, K.text) +
      tx(C[0] + 38, C[1] - 6, "θ", K.text, { a: "start" }) + tx(F[0] + 6, F[1], V("F"), K.amber, { a: "start", b: 1, s: 15 }) +
      tx(F[0] + 4, C[1] + 16, "F cos θ", K.lime, { a: "start", s: 12 }) + ar(70, 152, 240, 152, K.mint) + tx(155, 172, "displacement " + V("d"), K.mint, { s: 12 }) +
      tx(345, 22, "W = F d cos θ", K.text, { a: "end", b: 1, s: 15 }) + tx(345, 40, "only the part along d does work", K.mute, { a: "end", s: 11 });
    return fig("Only the component of the force along the displacement does work. A force perpendicular to the motion (θ = 90°), such as the normal force here, does zero work.",
      svg(360, 180, b));
  },
  "Work as a dot product and integral": () => {
    const X = (t) => 45 + t * 290, Y = (f) => 165 - f * 130, f = (t) => 0.35 + 0.5 * Math.sin(Math.PI * t * 1.05) * Math.exp(-t * 0.6);
    let area = `M${X(0.15)} ${Y(0)} `; for (let i = 0; i <= 50; i++) { const t = 0.15 + 0.7 * i / 50; area += `L${r1(X(t))} ${r1(Y(f(t)))} `; }
    area += `L${X(0.85)} ${Y(0)} Z`;
    const b = pa(area, "none", 0, "rgba(94,234,212,.2)") + axes(45, 165, 300, 150, V("x"), V("F") + "(" + V("x") + ")") + pa(fpath(f, 0, 1, X, Y), K.text, 2.2) +
      ln(X(0.15), Y(0), X(0.15), Y(f(0.15)), K.mint, 1.4, "3 3") + ln(X(0.85), Y(0), X(0.85), Y(f(0.85)), K.mint, 1.4, "3 3") +
      tx(X(0.15), 182, V("x", "i"), K.mint) + tx(X(0.85), 182, V("x", "f"), K.mint) + tx(X(0.5), Y(0.2), "W = ∫ F dx = area", K.mint, { b: 1 });
    return fig("When the force changes with position, the work is the area under the $F$–$x$ graph between the start and end points.", svg(360, 190, b));
  },
  "Spring work (Hooke's law)": () => {
    const b = wall(22, 40, 100) + ground(22, 190, 100) + spring(22, 120, 80) + rc(120, 62, 40, 38) + ln(95, 44, 95, 112, K.dim, 1.2, "3 3") +
      tx(95, 38, "x = 0", K.mute, { s: 11 }) + ar(95, 122, 120, 122, K.lime, 1.8, 6) + tx(108, 140, V("x"), K.lime) + ar(140, 54, 100, 54, K.amber, 2.2) +
      tx(120, 26, V("F", "s") + " = −k" + V("x"), K.amber, { a: "start", s: 12 }) +
      pa("M215 170 L320 170 L320 65 Z", "none", 0, "rgba(94,234,212,.2)") + axes(215, 170, 130, 150, V("x"), V("F")) + ln(215, 170, 336, 54, K.text, 2.2) +
      ln(320, 170, 320, 65, K.mint, 1.2, "3 3") + tx(320, 186, V("x"), K.mint) + tx(312, 64, "k" + V("x"), K.text, { a: "end", s: 12 }) +
      tx(285, 150, "W = ½kx²", K.mint, { b: 1 });
    return fig("A spring pulls back with a force proportional to the stretch. The work to stretch it is the triangle area under $F = kx$: $\\tfrac12 kx^2$.", svg(360, 194, b));
  },
  "Kinetic energy and the work–energy theorem": () => {
    const b = ground(10, 350, 70) + rc(40, 40, 40, 30) + ar(60, 30, 85, 30, K.sky, 2) + rc(270, 40, 40, 30) + ar(290, 30, 345, 30, K.sky, 2) +
      ar(90, 55, 150, 55, K.amber, 2.2) + tx(120, 48, V("F", "net"), K.amber, { s: 12 }) + tx(66, 22, V("v", "i"), K.sky, { a: "start", s: 12 }) +
      tx(300, 22, V("v", "f"), K.sky, { a: "start", s: 12 }) + ar(60, 84, 290, 84, K.dim, 1.4) + tx(175, 98, V("d"), K.mute) +
      rc(70, 145, 40, 30, "rgba(56,189,248,.4)", K.sky) + tx(90, 192, V("K", "i"), K.sky) + tx(140, 160, "+", K.text, { s: 20 }) +
      rc(170, 125, 40, 50, "rgba(251,191,36,.4)", K.amber) + tx(190, 192, V("W", "net"), K.amber) + tx(240, 160, "=", K.text, { s: 20 }) +
      rc(270, 95, 40, 80, "rgba(94,234,212,.4)", K.mint) + tx(290, 192, V("K", "f"), K.mint);
    return fig("Work–energy theorem: the net work done on an object equals its change in kinetic energy, $W_{net} = K_f - K_i$. Negative net work would make the last bar shorter.",
      svg(360, 200, b));
  },
};

// ================================================================== WEEK 7 · Potential energy
const W7 = {
  "Gravitational potential energy": () => {
    const b = ground(10, 350, 182) + rc(160, 118, 130, 12, K.body, K.bodyS, 2) + ln(172, 130, 172, 182, K.bodyS, 4) + ln(278, 130, 278, 182, K.bodyS, 4) +
      ci(225, 36, 10, "rgba(94,234,212,.3)", K.mint, 2) + ln(80, 36, 215, 36, K.dim, 1, "3 3") + ln(80, 118, 160, 118, K.dim, 1, "3 3") +
      ar(80, 110, 80, 40, K.sky, 1.6, 6) + ar(80, 44, 80, 178, K.amber, 1.6, 6) + ar(120, 44, 120, 114, K.sky, 1.6, 6) +
      tx(128, 84, V("h", "2"), K.sky, { a: "start" }) + tx(70, 140, V("h", "1"), K.amber, { a: "end" }) +
      tx(165, 110, "U = 0 if the table is the reference", K.sky, { a: "start", s: 11 }) + tx(10, 204, "U = 0 if the floor is the reference", K.amber, { a: "start", s: 11 }) +
      tx(250, 30, "U = mgh", K.text, { a: "start", b: 1 });
    return fig("$U_g = mgy$ depends on where you put $y = 0$, but the change $\\Delta U = mg\\,\\Delta y$ (the only thing that matters physically) does not.", svg(360, 210, b));
  },
  "Elastic potential energy": () => {
    const X = (x) => 180 + x * 140, Y = (u) => 160 - u * 130;
    const b = axes(40, 160, 300, 150, V("x"), V("U")) + ln(180, 160, 180, 20, K.dim, 1, "3 3") + pa(fpath((x) => x * x, -1, 1, X, Y), K.mint, 2.4) +
      tx(180, 176, "0", K.mute, { s: 11 }) + tx(X(-0.8), 176, "compressed", K.mute, { s: 11 }) + tx(X(0.8), 176, "stretched", K.mute, { s: 11 }) +
      ln(X(-0.7), Y(0.49), X(0.7), Y(0.49), K.amber, 1.4, "4 3") + ci(X(-0.7), Y(0.49), 4, K.amber, K.amber) + ci(X(0.7), Y(0.49), 4, K.amber, K.amber) +
      tx(180, Y(0.49) - 8, "same U for ±x", K.amber, { s: 12 }) + tx(X(0.5), 40, "Uₛ = ½kx²", K.mint, { b: 1, s: 15 });
    return fig("Elastic potential energy grows with the square of the deformation, the same for compression and stretching, and is zero at the natural length.", svg(360, 186, b));
  },
  "Conservative vs non-conservative forces": () => {
    const A = [50, 150], B = [310, 50];
    const b = ln(...A, ...B, K.mint, 2.4) + pa(`M${A} C 90 30, 160 210, 200 120 S 300 210, ${B}`, K.amber, 2.4) +
      ci(...A, 6, K.text, K.text) + ci(...B, 6, K.text, K.text) + tx(A[0] - 10, A[1] + 4, "A", K.text, { a: "end", b: 1 }) + tx(B[0] + 10, B[1] + 4, "B", K.text, { a: "start", b: 1 }) +
      tx(120, 78, "path 1", K.mint, { s: 12 }) + tx(260, 172, "path 2", K.amber, { s: 12 }) +
      tx(20, 200, "gravity: same work on both paths (conservative)", K.text, { a: "start", s: 12 }) +
      tx(20, 218, "friction: longer path, more energy lost (non-conservative)", K.mute, { a: "start", s: 12 });
    return fig("A force is conservative when its work depends only on the end points, not on the path. Then it has a potential energy, and around a closed loop its work is zero.",
      svg(360, 226, b));
  },
  "Conservation of mechanical energy": () => live("track",
    "A frictionless track: $K+U$ stays constant, energy only moves between the bars. Tick friction to see mechanical energy turn into internal (thermal) energy.",
    `<label class="!flex-none"><input type="checkbox" data-k="fr"> friction</label>` + playBtn, 230),
  "Force from potential energy": () => {
    const X = (t) => 40 + t * 300, Y = (u) => 180 - u * 125, U = (t) => 0.9 - 0.72 * Math.exp(-(((t - 0.28) / 0.13) ** 2)) + 0.12 * Math.exp(-(((t - 0.64) / 0.07) ** 2)) + 0.1 * Math.max(0, 0.1 - t) * 10;
    const dU = (t) => (U(t + 0.001) - U(t - 0.001)) / 0.002, fa = (t, c) => {
      const x = X(t), y = Y(U(t)) - 14, s = -Math.sign(dU(t));
      return ar(x - s * 2, y, x + s * 26, y, c, 2.2, 7);
    };
    const b = axes(40, 180, 305, 170, V("x"), V("U") + "(" + V("x") + ")") + pa(fpath(U, 0.03, 1, X, Y), K.text, 2.4) +
      ci(X(0.28), Y(U(0.28)) - 7, 7, K.mint, K.mint) + ci(X(0.64), Y(U(0.64)) - 7, 7, K.amber, K.amber) + ci(X(0.9), Y(U(0.9)) - 7, 7, K.sky, K.sky) +
      fa(0.15, K.mint) + fa(0.42, K.mint) + fa(0.585, K.amber) + fa(0.70, K.amber) +
      tx(X(0.28), Y(U(0.28)) + 22, "stable", K.mint, { s: 12, b: 1 }) + tx(X(0.64), Y(U(0.64)) - 26, "unstable", K.amber, { s: 12, b: 1 }) +
      tx(X(0.9), Y(U(0.9)) - 22, "neutral", K.sky, { s: 12, b: 1 }) + tx(190, 210, "F = −dU/dx: the arrows point downhill", K.text, { s: 12 });
    return fig("The force points down the slope of the $U(x)$ curve. At a minimum small pushes are pulled back (stable); at a maximum they grow (unstable).", svg(360, 218, b));
  },
};

// ================================================================== WEEK 9 · Momentum (Turkish lesson)
const W9 = {
  "Impulse (itme) ve impulse–momentum teoremi": () => {
    const X = (t) => 45 + t * 290, Y = (f) => 165 - f, P1 = 135, spike = (t) => (t > 0.08 && t < 0.24 ? P1 * Math.sin(Math.PI * (t - 0.08) / 0.16) ** 2 : 0),
      wide = (t) => (t > 0.36 && t < 0.84 ? P1 / 3 * Math.sin(Math.PI * (t - 0.36) / 0.48) ** 2 : 0);
    const b = pa(fpath(spike, 0.08, 0.24, X, Y) + "Z", K.rose, 2, "rgba(251,113,133,.22)") + pa(fpath(wide, 0.36, 0.84, X, Y) + "Z", K.mint, 2, "rgba(94,234,212,.22)") +
      axes(45, 165, 300, 160, V("t"), V("F")) + tx(X(0.22), Y(P1) + 14, "sert duvar", K.rose, { a: "start", s: 12 }) + tx(X(0.22), Y(P1) + 30, "kısa Δt, büyük F", K.mute, { a: "start", s: 11 }) +
      tx(X(0.6), Y(P1 / 3) - 22, "hava yastığı", K.mint, { s: 12 }) + tx(X(0.6), Y(P1 / 3) - 8, "uzun Δt, küçük F", K.mute, { s: 11 }) +
      tx(345, 30, "iki alan eşit: aynı J = Δp", K.text, { a: "end", s: 12, b: 1 });
    return fig("Kuvvet–zaman grafiğinin altındaki alan itmedir. Aynı momentum değişimi daha uzun sürede olursa ortalama kuvvet küçülür.", svg(360, 186, b));
  },
  "Momentumun korunumu": () => {
    const b = tx(10, 20, "önce: toplam p = 0", K.mute, { a: "start", s: 12 }) + ground(10, 350, 70) + rc(110, 40, 70, 30) + rc(196, 48, 34, 22) +
      spring(180, 196, 56, 4, 5) + tx(145, 60, "M", K.text) + tx(213, 63, "m", K.text, { s: 12 }) +
      tx(10, 104, "sonra: Mv₁ + mv₂ = 0", K.mute, { a: "start", s: 12 }) + ground(10, 350, 160) + rc(60, 130, 70, 30) + rc(260, 138, 34, 22) +
      tx(95, 150, "M", K.text) + tx(277, 153, "m", K.text, { s: 12 }) + ar(60, 120, 20, 120, K.sky) + ar(294, 126, 354, 126, K.amber) +
      tx(40, 186, "yavaş, sola", K.sky, { s: 11 }) + tx(310, 186, "hızlı, sağa", K.amber, { s: 11 });
    return fig("Patlama/geri tepme: iç kuvvetler momentumu değiştirmez. Başlangıçta toplam momentum sıfırsa sonra da sıfırdır; ağır parça yavaş, hafif parça hızlı gider.",
      svg(360, 194, b));
  },
  "Çarpışma türleri": () => live("coll",
    "Kütleleri ve hızı değiştir, çarpışma türünü seç. Momentum çubukları her zaman eşit kalır; esnek olmayan çarpışmada kinetik enerjinin bir kısmı kaybolur.",
    rng("m1", "m₁", 1, 5, 0.5, 2) + rng("m2", "m₂", 1, 5, 0.5, 3) + rng("v", "v₁", 1, 6, 0.5, 4) +
    `<label class="!flex-none"><select class="field !py-1" data-k="type"><option value="e">esnek</option><option value="p">yapışan (tamamen esnek olmayan)</option></select></label>`, 210),
  "Tek boyutta esnek çarpışma (2. cisim duruyorsa)": () => {
    const b = tx(10, 22, "önce", K.mute, { a: "start", s: 12 }) + ground(10, 350, 70) + ci(120, 54, 15, "rgba(94,234,212,.25)", K.mint, 2) +
      ci(220, 54, 15, "rgba(251,191,36,.2)", K.amber, 2) + ar(138, 54, 188, 54, K.sky) + tx(220, 58, "0", K.mute, { s: 11 }) +
      tx(10, 112, "sonra (m₁ = m₂)", K.mute, { a: "start", s: 12 }) + ground(10, 350, 160) + ci(170, 144, 15, "rgba(94,234,212,.25)", K.mint, 2) +
      ci(270, 144, 15, "rgba(251,191,36,.2)", K.amber, 2) + ar(288, 144, 338, 144, K.sky) + tx(170, 148, "0", K.mute, { s: 11 }) +
      tx(180, 186, "eşit kütleler hızlarını değiş tokuş eder", K.text, { s: 12 });
    return fig("Eşit kütleli iki top esnek çarpışırsa gelen top durur, duran top onun hızıyla devam eder (bilardo).", svg(360, 194, b));
  },
  "İki boyutta çarpışmalar ve kütle merkezi": () => {
    const O = [60, 178], s = 12, P1 = [O[0] + 10 * s, O[1]], P = [O[0] + 10 * s, O[1] - 12 * s];
    const b = ar(...O, ...P1, K.mint) + ar(...P1, ...P, K.sky) + ar(...O, ...P, K.amber, 2.8) + arc(...O, 40, 0, 50.2, K.text) +
      tx(O[0] + 48, O[1] - 12, "50.2°", K.text, { a: "start", s: 12 }) + tx((O[0] + P1[0]) / 2, O[1] + 18, "p₁ = 10 kg·m/s (doğu)", K.mint, { s: 12 }) +
      tx(P1[0] + 8, (P1[1] + P[1]) / 2, "p₂ = 12 kg·m/s (kuzey)", K.sky, { a: "start", s: 12 }) +
      tx(P[0] - 64, P[1] + 40, "p = 15.6", K.amber, { a: "end", s: 12, b: 1 }) + tx(345, 30, "v = p / (m₁ + m₂) = 3.12 m/s", K.text, { a: "end", s: 12 });
    return fig("İki boyutta momentum vektör olarak toplanır: x ve y bileşenleri ayrı ayrı korunur. (Konudaki 2 kg + 3 kg örneği.)", svg(360, 200, b));
  },
};

// ================================================================== WEEK 10 · Rotation
const W10 = {
  "Angular quantities": () => {
    const C = [70, 168], r = 140, a = 48, P = pt(...C, r, a);
    const b = ln(...C, C[0] + r + 20, C[1], K.dim, 1.4) + ln(...C, ...P, K.dim, 1.4) + arc(...C, r, 0, a, K.mint, 4) + arc(...C, 34, 0, a, K.amber) +
      ci(...C, 3, K.mute, K.mute) + tx(C[0] + 44, C[1] - 14, "θ", K.amber, { a: "start", b: 1 }) + tx(C[0] + r / 2, C[1] + 16, V("r"), K.text) +
      tx(...pt(...C, r + 16, a / 2), V("s"), K.mint, { b: 1, s: 16 }) +
      tx(345, 50, "θ = s / r  (radians)", K.text, { a: "end", b: 1, s: 14 }) + tx(345, 72, "ω = dθ/dt,  α = dω/dt", K.text, { a: "end", s: 12 }) +
      tx(345, 94, "1 rev = 2π rad = 360°", K.mute, { a: "end", s: 12 });
    return fig("An angle in radians is arc length divided by radius, so it has no unit. Every point of a rigid body turns through the same θ, ω and α.", svg(360, 194, b));
  },
  "Linking to linear quantities": () => {
    const C = [125, 120], R = 86, a = 40, P = pt(...C, R, a), Q = pt(...C, R / 2, 160);
    const b = ci(...C, R, K.body, K.bodyS, 1.6) + ci(...C, 3, K.mute, K.mute) + ln(...C, ...P, K.dim, 1.2, "3 3") + ln(...C, ...Q, K.dim, 1.2, "3 3") +
      arc(...C, 22, 200, 320, K.lime, 2) + ar(...pt(...C, 22, 316), ...pt(...C, 22, 330), K.lime, 2, 7) + tx(C[0], C[1] + 40, "ω, α", K.lime, { s: 12 }) +
      ci(...P, 5, K.text, K.text) + arp(...P, 66, a + 90, K.sky) + ar(...P, ...pt(...C, R - 46, a), K.pink) + arp(...pt(...C, R + 12, a), 34, a + 90, K.amber, 2) +
      ci(...Q, 5, K.text, K.text) + arp(...Q, 33, 250, K.sky) +
      tx(P[0] - 52, P[1] - 46, V("v"), K.sky, { b: 1 }) + tx(P[0] - 38, P[1] + 30, V("a", "c"), K.pink, { b: 1 }) + tx(P[0] + 28, P[1] - 6, V("a", "t"), K.amber, { b: 1, a: "start" }) +
      tx(345, 60, "v = rω", K.sky, { a: "end", b: 1 }) + tx(345, 82, V("a", "t") + " = rα", K.amber, { a: "end", b: 1 }) + tx(345, 104, V("a", "c") + " = rω² = v²/r", K.pink, { a: "end", b: 1 }) +
      tx(345, 140, "half the radius →", K.mute, { a: "end", s: 11 }) + tx(345, 156, "half the speed", K.mute, { a: "end", s: 11 });
    return fig("All points share ω and α, but linear speed and acceleration grow with the distance $r$ from the axis.", svg(360, 212, b));
  },
  "Moment of inertia (eylemsizlik momenti)": () => {
    const axis = (x, y1, y2) => ln(x, y1, x, y2, K.amber, 1.4, "5 4");
    const b = axis(60, 18, 98) + `<ellipse cx="60" cy="58" rx="42" ry="15" fill="none" stroke="${K.mint}" stroke-width="4"/>` +
      axis(180, 18, 98) + `<ellipse cx="180" cy="62" rx="42" ry="15" fill="${K.body}" stroke="${K.bodyS}"/><ellipse cx="180" cy="56" rx="42" ry="15" fill="rgba(94,234,212,.25)" stroke="${K.mint}" stroke-width="1.6"/>` +
      `<circle cx="300" cy="58" r="34" fill="rgba(94,234,212,.2)" stroke="${K.mint}" stroke-width="1.6"/><ellipse cx="300" cy="58" rx="34" ry="10" fill="none" stroke="${K.mint}" stroke-opacity=".5"/>` + axis(300, 14, 102) +
      tx(60, 122, "hoop: MR²", K.text, { b: 1, s: 12 }) + tx(180, 122, "disk: ½MR²", K.text, { b: 1, s: 12 }) + tx(300, 122, "sphere: ⅖MR²", K.text, { b: 1, s: 12 }) +
      rc(55, 160, 110, 9, "rgba(94,234,212,.3)", K.mint, 3) + axis(110, 140, 190) + rc(205, 160, 110, 9, "rgba(94,234,212,.3)", K.mint, 3) + axis(205, 140, 190) +
      tx(110, 212, "rod, centre: ¹⁄₁₂ ML²", K.text, { b: 1, s: 12 }) + tx(260, 212, "rod, end: ⅓ ML²", K.text, { b: 1, s: 12 });
    return fig("Moments of inertia about the dashed axis, for equal mass $M$. The more mass far from the axis, the larger $I$ and the harder it is to spin up.", svg(360, 222, b));
  },
  "Torque (tork)": () => {
    const O = [70, 140], P = [250, 140], u = [-0.5, -0.866], Ft = [P[0] + u[0] * 90, P[1] + u[1] * 90], foot = [P[0] + u[0] * 90, P[1] + u[1] * 90];
    const hex = Array.from({ length: 6 }, (_, i) => pt(...O, 14, i * 60 + 30).map(r1).join(",")).join(" ");
    const b = rc(60, 132, 200, 16, K.body, K.bodyS, 8) + `<polygon points="${hex}" fill="${K.bodyS}" stroke="${K.mute}"/>` + ci(...O, 3, K.text, K.text) +
      ar(...O, P[0] - 4, P[1], K.dim, 1.4) + tx(160, 170, V("r"), K.mute, { s: 15 }) + ln(P[0], P[1], P[0] + u[0] * 120, P[1] + u[1] * 120, K.dim, 1.2, "5 4") +
      ar(P[0], P[1], P[0] - u[0] * 0 + u[0] * 70, P[1] + u[1] * 70, K.amber, 2.8) + tx(P[0] + u[0] * 70 + 12, P[1] + u[1] * 70 + 4, V("F"), K.amber, { a: "start", b: 1, s: 15 }) +
      ln(...O, ...foot, K.mint, 2, "6 4") + tx((O[0] + foot[0]) / 2 - 8, (O[1] + foot[1]) / 2 - 6, V("d") + " = r sin φ", K.mint, { a: "end", s: 12 }) +
      arc(...P, 26, 0, 120, K.text) + tx(P[0] + 20, P[1] - 26, "φ", K.text, { a: "start" }) +
      tx(345, 40, "τ = r F sin φ = F d", K.text, { a: "end", b: 1, s: 14 }) + tx(345, 60, "d: lever arm", K.mint, { a: "end", s: 11 });
    return fig("Torque depends on how far from the axis the force acts and in what direction. The lever arm $d$ is the perpendicular distance from the axis to the line of the force.",
      svg(360, 186, b));
  },
};

// ================================================================== WEEK 11 · Rolling and angular momentum
const W11 = {
  "Rolling without slipping": () => {
    const wheel = (x, top, mid, bot, lab) => {
      const y = 92, r = 36;
      return ci(x, y, r, K.body, K.bodyS, 1.6) + ci(x, y, 3, K.text, K.text) + ci(x, y - r, 3, K.text, K.text) + ci(x, y + r, 3, K.text, K.text) +
        (top ? ar(x, y - r, x + top, y - r, K.sky, 2.2, 7) : "") + (mid ? ar(x, y, x + mid, y, K.sky, 2.2, 7) : "") + (bot ? ar(x, y + r, x + bot, y + r, K.sky, 2.2, 7) : "") +
        tx(x, 156, lab, K.text, { s: 12 });
    };
    const b = ground(10, 360, 128) + wheel(55, 28, 28, 28, "translation") + tx(117, 96, "+", K.text, { s: 20 }) + wheel(175, 28, 0, -28, "rotation") +
      tx(237, 96, "=", K.text, { s: 20 }) + wheel(295, 56, 28, 0, "rolling") + tx(300, 46, "2v", K.sky, { a: "start", s: 12, b: 1 }) +
      tx(331, 88, "v", K.sky, { a: "start", s: 12, b: 1 }) + tx(286, 124, "0", K.mint, { a: "end", s: 12, b: 1 }) + tx(180, 22, V("v", "cm") + " = Rω", K.text, { s: 13, b: 1 });
    return fig("Rolling = sliding forward + spinning. The contact point is momentarily at rest, the centre moves at $v_{cm}$ and the top at $2v_{cm}$.", svg(370, 164, b));
  },
  "Kinetic energy of rolling": () => {
    const rows = [["sliding (no friction)", 0, K.dim], ["solid sphere", 0.4, K.mint], ["solid disk", 0.5, K.sky], ["hoop / ring", 1, K.amber]];
    let b = tx(10, 18, "speed at the bottom of the same slope, v = √(2gh / (1 + I/MR²))", K.mute, { a: "start", s: 11 });
    rows.forEach(([n, c, col], i) => {
      const y = 44 + i * 34, v = Math.sqrt(1 / (1 + c));
      b += tx(130, y + 5, n, K.text, { a: "end", s: 12 }) + rc(140, y - 9, 190 * v, 18, col + "55", col, 4) + tx(140 + 190 * v + 6, y + 5, (v).toFixed(2), col, { a: "start", s: 12, b: 1 });
    });
    return fig("Released together from the same height, the object with less of its mass far from the axis wins: some of the energy goes into spinning instead of moving forward (values in units of $\\sqrt{2gh}$).",
      svg(360, 168, b));
  },
  "Conservation of angular momentum": () => {
    const sk = (x, arm, n, lab, lab2) => {
      let s = ln(x - arm, 92, x + arm, 92, K.text, 3) + ci(x - arm, 92, 6, K.mint, K.mint) + ci(x + arm, 92, 6, K.mint, K.mint) + ci(x, 92, 16, K.body, K.text, 2);
      for (let i = 0; i < n; i++) s += arc(x, 92, arm + 12, 30 + i * 120, 90 + i * 120, K.lime, 2) + ar(...pt(x, 92, arm + 12, 86 + i * 120), ...pt(x, 92, arm + 12, 96 + i * 120), K.lime, 2, 7);
      return s + tx(x, 166, lab, K.text, { s: 12 }) + tx(x, 182, lab2, K.mute, { s: 11 });
    };
    const b = sk(95, 50, 1, "arms out", "I large → ω small") + sk(270, 24, 3, "arms in", "I small → ω large") + tx(180, 18, "L = I ω = constant", K.text, { b: 1, s: 14 });
    return fig("Top view of a spinning skater. With no outside torque $L = I\\omega$ stays the same, so pulling the arms in (smaller $I$) makes the spin faster.", svg(360, 190, b));
  },
};

// ================================================================== WEEK 12 · Static equilibrium
const W12 = {
  "Conditions for equilibrium": () => {
    const b = `<polygon points="180,128 164,160 196,160" fill="${K.bodyS}" stroke="${K.mute}"/>` + ln(150, 160, 210, 160, K.mute, 1.6) +
      rc(30, 120, 300, 8, "rgba(94,234,212,.2)", K.mint, 2) + rc(60, 82, 40, 38) + rc(292, 92, 26, 28) + tx(80, 106, V("m", "1"), K.text) + tx(305, 110, V("m", "2"), K.text, { s: 11 }) +
      ar(80, 128, 80, 178, K.amber) + ar(305, 128, 305, 168, K.amber) + ar(180, 120, 180, 30, K.mint) +
      tx(88, 174, V("m", "1") + V("g"), K.amber, { a: "start", s: 12 }) + tx(298, 166, V("m", "2") + V("g"), K.amber, { a: "end", s: 12 }) + tx(188, 40, V("n"), K.mint, { a: "start", b: 1 }) +
      ln(80, 192, 180, 192, K.sky, 1.4) + ln(180, 192, 305, 192, K.pink, 1.4) + tx(130, 206, V("d", "1"), K.sky) + tx(242, 206, V("d", "2"), K.pink) +
      tx(20, 22, "ΣF = 0:  n = m₁g + m₂g", K.text, { a: "start", s: 12 }) + tx(20, 40, "Στ = 0:  m₁g d₁ = m₂g d₂", K.text, { a: "start", s: 12 });
    return fig("A body in static equilibrium needs both: no net force (it doesn't start moving) and no net torque about any point (it doesn't start turning).", svg(360, 212, b));
  },
  "Centre of gravity (ağırlık merkezi)": () => {
    const b = ln(50, 70, 310, 70, K.text, 4) + ci(60, 70, 22, "rgba(94,234,212,.25)", K.mint, 2) + ci(300, 70, 13, "rgba(251,191,36,.25)", K.amber, 2) +
      tx(60, 110, "3 kg", K.text, { s: 11 }) + tx(300, 102, "1 kg", K.text, { s: 11 }) + `<polygon points="120,74 110,94 130,94" fill="${K.bodyS}" stroke="${K.mute}"/>` +
      ci(120, 70, 7, K.body, K.pink, 2) + ln(113, 70, 127, 70, K.pink, 1.5) + ln(120, 63, 120, 77, K.pink, 1.5) + tx(120, 46, "cg", K.pink, { b: 1 }) +
      tx(180, 132, V("x", "cg") + " = (3·60 + 1·300) / (3 + 1) = 120", K.text, { s: 12 }) + tx(180, 150, "closer to the heavier mass", K.mute, { s: 11 });
    return fig("The centre of gravity is the mass-weighted average position. Supporting the object there balances it: the weights produce no net torque about that point.",
      svg(360, 158, b));
  },
  "Strategy": () => {
    const H = [40, 150], E = [300, 150], Wp = [40, 40], M = [170, 150], u = [Wp[0] - E[0], Wp[1] - E[1]], L = Math.hypot(...u), c = [u[0] / L, u[1] / L];
    const b = wall(40, 20, 205) + rc(40, 144, 262, 12, K.body, K.bodyS, 2) + ln(...E, ...Wp, K.text, 1.4) + ci(...H, 5, K.text, K.text) +
      ar(...M, M[0], M[1] + 48, K.amber) + tx(M[0] + 8, M[1] + 44, V("W"), K.amber, { a: "start", b: 1 }) +
      ar(...E, E[0] + c[0] * 90, E[1] + c[1] * 90, K.sky) + tx(E[0] + c[0] * 90 + 4, E[1] + c[1] * 90 - 8, V("T"), K.sky, { b: 1 }) +
      ar(...H, H[0] + 62, H[1], K.mint, 2.2) + ar(...H, H[0], H[1] - 40, K.mint, 2.2) + tx(H[0] + 60, H[1] + 22, V("R", "x"), K.mint) + tx(H[0] + 10, H[1] - 30, V("R", "y"), K.mint, { a: "start" }) +
      tx(345, 24, "torques about the hinge:", K.text, { a: "end", s: 11 }) + tx(345, 40, V("R", "x") + " and " + V("R", "y") + " drop out", K.text, { a: "end", s: 11 });
    return fig("Draw every force on the beam, choose the pivot where an unknown force acts (the hinge) so it drops out of $\\sum\\tau = 0$, then use $\\sum F_x = 0$ and $\\sum F_y = 0$.",
      svg(360, 206, b));
  },
  "Stress, strain, Young's modulus": () => {
    const b = rc(40, 14, 60, 10, K.bodyS, K.mute, 2) + rc(60, 24, 20, 120, "rgba(94,234,212,.2)", K.mint, 2) + ln(55, 130, 85, 130, K.dim, 1, "3 3") +
      ar(70, 144, 70, 184, K.amber) + tx(78, 180, V("F"), K.amber, { a: "start", b: 1 }) + ln(96, 24, 96, 130, K.dim, 1) + tx(100, 80, V("L"), K.text, { a: "start" }) +
      ar(92, 132, 92, 144, K.pink, 1.4, 5) + tx(98, 142, "Δ" + V("L"), K.pink, { a: "start", s: 12 }) +
      axes(180, 176, 170, 160, "strain ΔL/L", "stress F/A") + ln(180, 176, 232, 92, K.mint, 2.4) +
      pa("M232 92 Q 262 58 300 56 T 330 66", K.text, 2.2) + tx(338, 70, "×", K.rose, { s: 16, b: 1 }) + ci(232, 92, 4, K.amber, K.amber) +
      tx(226, 86, "elastic limit", K.amber, { a: "end", s: 11 }) + tx(212, 150, "slope = Y", K.mint, { a: "start", s: 12, b: 1 }) + tx(322, 92, "breaks", K.rose, { a: "end", s: 11 });
    return fig("Young's modulus $Y$ = stress / strain is the slope of the straight, elastic part. Past the elastic limit the wire no longer returns to its length.", svg(360, 196, b));
  },
  "Shear and bulk modulus": () => {
    const b = ground(20, 170, 140) + rc(40, 60, 100, 80, "none", K.dim, 0, ' stroke-dasharray="4 4"') +
      pa("M40 140 L65 60 L165 60 L140 140 Z", K.mint, 1.6, "rgba(94,234,212,.2)") + ar(90, 48, 165, 48, K.amber) + tx(128, 40, V("F"), K.amber, { b: 1 }) +
      ln(140, 60, 165, 60, K.pink, 3) + tx(152, 76, "Δx", K.pink, { s: 12 }) + tx(30, 104, V("h"), K.text, { a: "end" }) + tx(95, 170, "shear: S = (F/A) / (Δx/h)", K.text, { s: 11 }) +
      rc(225, 40, 100, 100, "none", K.dim, 0, ' stroke-dasharray="4 4"') + rc(237, 52, 76, 76, "rgba(56,189,248,.2)", K.sky, 2) +
      ar(275, 14, 275, 48, K.amber) + ar(275, 166, 275, 132, K.amber) + ar(199, 90, 233, 90, K.amber) + ar(351, 90, 317, 90, K.amber) +
      tx(275, 186, "bulk: B = −ΔP / (ΔV/V)", K.text, { s: 11 });
    return fig("Shear modulus: a sideways force tilts the block. Bulk modulus: pressure from all sides shrinks the volume (the minus sign makes $B$ positive).", svg(360, 194, b));
  },
};

// ================================================================== WEEK 13 · Oscillations
const W13 = {
  "Simple harmonic motion (basit harmonik hareket)": () => live("shm",
    "The block on a spring and its position recorded over time (newest at the top). Change amplitude and mass: the period depends only on $m$ and $k$, not on the amplitude.",
    rng("A", "A", 0.2, 1, 0.05, 0.7) + rng("m", "m (kg)", 0.5, 4, 0.25, 1) + playBtn, 240),
  "Velocity and acceleration": () => {
    const X = (t) => 50 + t * 145, rows = [["x", K.mint, (t) => Math.cos(2 * Math.PI * t)], ["v", K.sky, (t) => -Math.sin(2 * Math.PI * t)], ["a", K.pink, (t) => -Math.cos(2 * Math.PI * t)]];
    let b = "";
    rows.forEach(([n, c, f], i) => {
      const y0 = 42 + i * 72;
      b += ln(50, y0, 345, y0, K.dim, 1) + tx(36, y0 + 5, V(n), c, { b: 1, s: 15 }) + pa(fpath(f, 0, 2, X, (v) => y0 - v * 26), c, 2.2);
    });
    for (const t of [0, 0.25, 0.5]) b += ln(X(t), 12, X(t), 214, K.text, 1, "2 4");
    b += tx(X(0), 228, "0", K.mute, { s: 11 }) + tx(X(0.25), 228, "T/4", K.mute, { s: 11 }) + tx(X(0.5), 228, "T/2", K.mute, { s: 11 }) + tx(X(2), 228, "2T", K.mute, { s: 11 });
    return fig("$x = A\\cos\\omega t$, $v = -A\\omega\\sin\\omega t$, $a = -A\\omega^2\\cos\\omega t$. At the ends ($x=\\pm A$) the speed is zero and the acceleration is largest; at the centre the speed is largest and $a=0$.",
      svg(360, 234, b));
  },
  "Energy": () => {
    const X = (x) => 180 + x * 130, Y = (e) => 170 - e * 140;
    const b = axes(30, 170, 315, 160, V("x"), "energy") + ln(X(-1), Y(1), X(1), Y(1), K.lime, 1.6, "5 4") + pa(fpath((x) => x * x, -1, 1, X, Y), K.mint, 2.4) +
      pa(fpath((x) => 1 - x * x, -1, 1, X, Y), K.amber, 2.4) + ln(X(-1), 170, X(-1), Y(1), K.dim, 1, "2 3") + ln(X(1), 170, X(1), Y(1), K.dim, 1, "2 3") +
      tx(X(-1), 186, "−A", K.mute, { s: 12 }) + tx(X(1), 186, "+A", K.mute, { s: 12 }) + tx(180, 186, "0", K.mute, { s: 12 }) +
      tx(X(1) + 4, Y(1) - 6, "E = ½kA²", K.lime, { a: "end", s: 12, b: 1 }) + tx(180, 150, "U = ½kx²", K.mint, { s: 12, b: 1 }) +
      tx(180, 66, "K = E − U", K.amber, { s: 12, b: 1 });
    return fig("Total energy stays at $\\tfrac12 kA^2$. At the turning points it is all potential, at the centre all kinetic.", svg(360, 192, b));
  },
  "Pendulum (sarkaç)": () => {
    const Pv = [80, 18], L = 130, th = 25, B = [Pv[0] + L * Math.sin(th * D2R), Pv[1] + L * Math.cos(th * D2R)];
    const out = [Math.sin(th * D2R), Math.cos(th * D2R)], tan = [-Math.cos(th * D2R), Math.sin(th * D2R)], g = 72;
    const b = ln(40, 18, 120, 18, K.mute, 2) + ln(...Pv, Pv[0], Pv[1] + L + 20, K.dim, 1, "4 4") + ln(...Pv, ...B, K.text, 1.6) +
      arc(Pv[0], Pv[1], 34, -90, -90 + th, K.text) + tx(Pv[0] + 8, Pv[1] + 46, "θ", K.text, { a: "start" }) + tx(Pv[0] + 36, Pv[1] + 64, V("L"), K.mute, { a: "start" }) +
      ci(...B, 10, "rgba(94,234,212,.3)", K.mint, 2) + ar(...B, B[0], B[1] + g, K.amber) + ar(...B, B[0] - out[0] * 62, B[1] - out[1] * 62, K.sky) +
      ar(...B, B[0] + tan[0] * g * Math.sin(th * D2R), B[1] + tan[1] * g * Math.sin(th * D2R), K.pink, 2.2) +
      ln(...B, B[0] + out[0] * g * Math.cos(th * D2R), B[1] + out[1] * g * Math.cos(th * D2R), K.lime, 1.6, "4 3") +
      tx(B[0] + 8, B[1] + g, V("m") + V("g"), K.amber, { a: "start", b: 1 }) + tx(B[0] - out[0] * 62 - 6, B[1] - out[1] * 62, V("T"), K.sky, { a: "end", b: 1 }) +
      tx(B[0] - 34, B[1] + 30, "mg sin θ", K.pink, { a: "end", s: 12 }) + tx(345, 40, "restoring force −mg sin θ ≈ −mg θ", K.text, { a: "end", s: 12 }) +
      tx(345, 60, "(small angles, θ in rad)", K.mute, { a: "end", s: 11 }) + tx(345, 88, "T = 2π √(L/g)", K.mint, { a: "end", b: 1, s: 14 });
    return fig("Only the component of gravity along the arc, $mg\\sin\\theta$, pulls the bob back. For small angles it is proportional to θ, so the motion is simple harmonic.", svg(360, 214, b));
  },
  "Damping and resonance": () => {
    const X = (t) => 20 + t * 150, Y = (x) => 80 - x * 52, f = (t) => Math.exp(-2.2 * t) * Math.cos(2 * Math.PI * 5 * t);
    const X2 = (w) => 200 + w * 70, Y2 = (a) => 150 - a * 26, amp = (w, b) => 1 / Math.sqrt((1 - w * w) ** 2 + (b * w) ** 2);
    const b = ln(20, 80, 175, 80, K.dim, 1) + pa(fpath((t) => Math.exp(-2.2 * t), 0, 1, X, Y), K.dim, 1.2, "none", "4 4") +
      pa(fpath((t) => -Math.exp(-2.2 * t), 0, 1, X, Y), K.dim, 1.2, "none", "4 4") + pa(fpath(f, 0, 1, X, Y, 200), K.mint, 2) +
      tx(95, 160, "damped: amplitude decays", K.text, { s: 11 }) + axes(200, 150, 150, 135, "ω_d", V("A")) +
      pa(fpath((w) => Math.min(amp(w, 0.2), 5), 0, 2, X2, Y2, 150), K.pink, 2.2) + pa(fpath((w) => amp(w, 0.8), 0, 2, X2, Y2), K.sky, 2.2) +
      ln(X2(1), 150, X2(1), 18, K.dim, 1, "3 3") + tx(X2(1), 166, "ω₀", K.mute, { s: 12 }) + tx(X2(1.15), 26, "light damping", K.pink, { a: "start", s: 11 }) +
      tx(X2(1.5), Y2(0.9) - 10, "heavy", K.sky, { a: "start", s: 11 }) + tx(275, 186, "resonance at ω_d ≈ ω₀", K.text, { s: 11 });
    return fig("Left: friction makes the amplitude shrink exponentially. Right: driven at its natural frequency $\\omega_0$ an oscillator responds most strongly; less damping means a taller, sharper peak.",
      svg(360, 194, b));
  },
};

// ================================================================== WEEK 14 · Gravitation
const W14 = {
  "Newton's law of gravitation": () => {
    const b = ci(90, 70, 32, "rgba(56,189,248,.25)", K.sky, 2) + ci(270, 70, 18, "rgba(251,191,36,.25)", K.amber, 2) +
      tx(90, 75, V("m", "1"), K.text) + tx(270, 75, V("m", "2"), K.text, { s: 12 }) + ar(124, 70, 176, 70, K.mint) + ar(250, 70, 198, 70, K.mint) +
      tx(150, 60, V("F", "12"), K.mint, { s: 12 }) + tx(222, 60, V("F", "21"), K.mint, { s: 12 }) + ln(90, 120, 270, 120, K.mute, 1.2) +
      ln(90, 114, 90, 126, K.mute, 1.2) + ln(270, 114, 270, 126, K.mute, 1.2) + tx(180, 138, V("r") + " (centre to centre)", K.mute, { s: 12 }) +
      tx(180, 24, "F = G m₁ m₂ / r²", K.text, { b: 1, s: 15 });
    return fig("Every two masses attract each other with equal and opposite forces along the line joining their centres; double the distance → one quarter the force.", svg(360, 146, b));
  },
  "Free-fall acceleration": () => {
    const X = (r) => 45 + r * 58, Y = (g) => 175 - g * 14, g = (r) => 9.8 / r / r;
    let b = axes(45, 175, 305, 160, V("r"), V("g")) + `<path d="M45 175 L45 ${r1(175 - 60)} A58 58 0 0 1 ${X(1)} 175 Z" fill="rgba(56,189,248,.15)" stroke="${K.sky}"/>` +
      pa(fpath(g, 1, 5, X, Y), K.mint, 2.4);
    [[1, "9.8"], [2, "2.45"], [3, "1.09"]].forEach(([r, s]) => b += ci(X(r), Y(g(r)), 4, K.amber, K.amber) + ln(X(r), 175, X(r), Y(g(r)), K.dim, 1, "2 3") +
      tx(X(r) + 8, Y(g(r)) - 6, s + " m/s²", K.amber, { a: "start", s: 11 }) + tx(X(r), 190, r === 1 ? "R" : r + "R", K.mute, { s: 11 }));
    return fig("Above a planet $g = GM/r^2$ with $r$ measured from the centre: at twice Earth's radius $g$ is a quarter of 9.8 m/s².", svg(360, 196, b));
  },
  "Circular orbits": () => {
    const C = [140, 112], r = 82, a = 35, S = pt(...C, r, a);
    const b = ci(...C, r, "none", K.dim, 1.4) + ci(...C, 26, "rgba(56,189,248,.3)", K.sky, 2) + tx(...C, "", K.text) + ln(...C, ...S, K.dim, 1, "3 3") +
      rc(S[0] - 7, S[1] - 5, 14, 10, K.text, K.text, 2) + arp(...S, 60, a + 90, K.mint) + ar(...S, ...pt(...C, r - 44, a), K.pink) +
      tx(S[0] - 36, S[1] - 18, V("v"), K.mint, { b: 1, s: 15, a: "end" }) + tx(S[0] - 6, S[1] + 34, V("F", "g"), K.pink, { b: 1, s: 15 }) + tx(C[0] + 34, C[1] + 22, V("r"), K.mute) +
      tx(345, 66, "GMm / r² = m v² / r", K.text, { a: "end", s: 12 }) + tx(345, 90, "v = √(GM / r)", K.mint, { a: "end", b: 1, s: 14 }) +
      tx(345, 114, "T² = 4π² r³ / GM", K.amber, { a: "end", b: 1, s: 14 });
    return fig("In a circular orbit gravity is the centripetal force. A satellite is in free fall: it keeps falling toward the planet but moves sideways fast enough to keep missing it.",
      svg(360, 204, b));
  },
  "Kepler's laws": () => live("kepler",
    "Kepler 1: the orbit is an ellipse with the Sun at one focus. Kepler 2: the shaded wedges are swept in equal times, so the planet is fastest near the Sun (perihelion) and slowest far away (aphelion). Kepler 3: $T^2 \\propto a^3$.",
    playBtn, 254),
  "Gravitational potential energy and escape speed": () => {
    const X = (r) => 30 + r * 52, Y = (u) => 54 + u * 130, U = (r) => 1 / r;
    const b = ar(30, 54, 350, 54, K.mute, 1.4, 7) + ar(30, 196, 30, 14, K.mute, 1.4, 7) + tx(346, 70, V("r"), K.mute, { a: "end", s: 12 }) +
      tx(24, 22, V("U"), K.mute, { a: "end", s: 12 }) + tx(24, 58, "0", K.mute, { a: "end", s: 11 }) +
      pa(fpath(U, 1, 6.2, X, Y), K.mint, 2.4) + ln(X(1), 54, X(1), 200, K.dim, 1, "2 3") + tx(X(1), 210, "R", K.mute, { s: 11 }) +
      ln(X(1), Y(1 / 3), X(3), Y(1 / 3), K.amber, 2) + ci(X(3), Y(1 / 3), 4, K.amber, K.amber) + tx(X(3) + 8, Y(1 / 3) + 4, "E < 0: bound, turns back", K.amber, { a: "start", s: 11 }) +
      tx(200, 46, "E ≥ 0: escapes", K.sky, { s: 11 }) + tx(X(2.2), Y(1 / 2.2) + 28, "U = −GMm/r", K.mint, { a: "start", s: 12, b: 1 }) +
      tx(345, 196, V("v", "esc") + " = √(2GM/R)", K.text, { a: "end", b: 1, s: 13 });
    return fig("Gravitational potential energy is negative and rises toward zero far away. An object escapes if its total energy $K+U$ is at least zero, which sets the escape speed.",
      svg(360, 214, b));
  },
};

const FIGS = {
  "physics and measurement": W1, "motion in one dimension": W2, "vectors": W3, "motion in two dimensions": W4, "laws of motion": W4L,
  "circular motion and applications of newtons laws": W5, "work and kinetic energy": W6, "potential energy and conservation of energy": W7,
  "linear momentum and collisions": W9, "rotation of a rigid object about a fixed axis": W10, "rolling motion and angular momentum": W11,
  "static equilibrium and elasticity": W12, "oscillatory motion": W13, "universal gravitation": W14,
};

// ================================================================== interactive figures
const LIVE = {};
function setup(el, draw) {
  const s = el.querySelector("svg"), st = {};
  const read = () => el.querySelectorAll("[data-k]").forEach((i) => { st[i.dataset.k] = i.type === "checkbox" ? i.checked : i.tagName === "SELECT" ? i.value : +i.value; });
  read();
  el.querySelectorAll("[data-k]").forEach((i) => i.addEventListener("input", () => { read(); draw(s, st, true); }));
  queueMicrotask(() => draw(s, st, true)); // after the caller has finished its own setup
  return { s, st };
}
const out = (el, k, v) => { const o = el.querySelector(`[data-o="${k}"]`); if (o) o.textContent = v; };
const readout = (el, html) => { el.querySelector("[data-read]").innerHTML = html; };
// runs frame(dt) while the figure is on screen; pause button support; stops when the lesson is re-rendered
function animate(el, frame) {
  const btn = el.querySelector("[data-play]");
  let on = !matchMedia("(prefers-reduced-motion: reduce)").matches, vis = true, last = 0;
  const label = () => { if (btn) btn.textContent = on ? "⏸ Durdur" : "▶ Oynat"; };
  if (btn) btn.onclick = () => { on = !on; label(); };
  label();
  if ("IntersectionObserver" in window) new IntersectionObserver((e) => { vis = e[0].isIntersecting; }).observe(el);
  const tick = (t) => {
    if (!el.isConnected) return;
    const dt = Math.min(0.05, last ? (t - last) / 1000 : 0); last = t;
    if (on && vis) frame(dt);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

LIVE.kin1d = (el) => {
  setup(el, (s, st) => {
    const v0 = st.v0, a = st.a, T = 6, vT = v0 + a * T;
    out(el, "v0", ` ${v0} m/s`); out(el, "a", ` ${a} m/s²`);
    const x = (t) => v0 * t + a * t * t / 2;
    let vm = Math.max(5, Math.abs(v0), Math.abs(vT)), xm = 10;
    for (let t = 0; t <= T; t += 0.1) xm = Math.max(xm, Math.abs(x(t)));
    const panel = (x0, title) => ln(x0, 105, x0 + 140, 105, K.dim, 1) + ln(x0, 22, x0, 188, K.mute, 1.2) + tx(x0 + 70, 14, title, K.mute, { s: 12 }) +
      "";
    const Xv = (t) => 30 + t / T * 140, Yv = (v) => 105 - v / vm * 80, Xx = (t) => 205 + t / T * 140, Yx = (v) => 105 - v / xm * 80;
    s.innerHTML = panel(30, "v–t (0 to 6 s)") + panel(205, "x–t (0 to 6 s)") + pa(`M${Xv(0)} 105 L${Xv(0)} ${Yv(v0)} L${Xv(T)} ${Yv(vT)} L${Xv(T)} 105 Z`, "none", 0, "rgba(94,234,212,.2)") +
      ln(Xv(0), Yv(v0), Xv(T), Yv(vT), K.sky, 2.4) + pa(fpath(x, 0, T, Xx, Yx, 60), K.mint, 2.4) + ln(Xx(T), 105, Xx(T), Yx(x(T)), K.mint, 1, "3 3") +
      tx(26, 30, "+" + r1(vm), K.mute, { a: "end", s: 9 }) + tx(26, 188, "−" + r1(vm), K.mute, { a: "end", s: 9 }) +
      tx(201, 30, "+" + Math.round(xm), K.mute, { a: "end", s: 9 }) + tx(201, 188, "−" + Math.round(xm), K.mute, { a: "end", s: 9 }) +
      (v0 * vT < 0 ? ci(Xv(-v0 / a), 105, 4, K.amber, K.amber) + tx(Xv(-v0 / a), 202, "turns around", K.amber, { s: 10 }) : "");
    readout(el, `v(6 s) = <b>${r1(vT)}</b> m/s · area = Δx = <b>${r1(x(T))}</b> m`);
  });
};

LIVE.comps = (el) => {
  setup(el, (s, st) => {
    const A = st.A, th = st.th, O = [180, 118], k = 10, Ax = A * Math.cos(th * D2R), Ay = A * Math.sin(th * D2R), T = [O[0] + Ax * k, O[1] - Ay * k];
    out(el, "A", ` ${A}`); out(el, "th", ` ${th}°`);
    s.innerHTML = ln(40, O[1], 320, O[1], K.dim, 1) + ln(O[0], 12, O[0], 224, K.dim, 1) + tx(326, O[1] + 4, V("x"), K.mute, { a: "start" }) + tx(O[0] + 6, 16, V("y"), K.mute, { a: "start" }) +
      ln(...T, T[0], O[1], K.dim, 1, "3 3") + ln(...T, O[0], T[1], K.dim, 1, "3 3") + ar(...O, T[0], O[1], K.pink, 2.6) + ar(T[0], O[1], ...T, K.lime, 2.6) +
      ar(...O, ...T, K.mint, 3) + arc(...O, 22, 0, th || 0.01, K.amber) +
      tx(T[0] + (Ax >= 0 ? 8 : -8), T[1] + (Ay >= 0 ? -6 : 16), V("A"), K.mint, { b: 1, a: Ax >= 0 ? "start" : "end", s: 15 }) +
      tx((O[0] + T[0]) / 2, O[1] + (Ay >= 0 ? 18 : -8), V("A", "x"), K.pink, { b: 1 }) + tx(T[0] + (Ax >= 0 ? 8 : -8), (O[1] + T[1]) / 2 + 4, V("A", "y"), K.lime, { b: 1, a: Ax >= 0 ? "start" : "end" });
    readout(el, `A<sub>x</sub> = ${A}·cos ${th}° = <b>${r1(Ax * 10) / 10}</b> · A<sub>y</sub> = ${A}·sin ${th}° = <b>${r1(Ay * 10) / 10}</b>`);
  });
};

LIVE.proj = (el) => {
  const g = 9.8, X0 = 30, G = 196;
  let k = 3.2;
  let t = 0, hold = 0;
  const { s, st } = setup(el, (s, st, reset) => { if (reset) { t = 0; hold = 0; } out(el, "v", ` ${st.v} m/s`); out(el, "th", ` ${st.th}°`); draw(); });
  function path(v, a) {
    const vx = v * Math.cos(a * D2R), vy = v * Math.sin(a * D2R), T = 2 * vy / g;
    let d = ""; for (let i = 0; i <= 60; i++) { const tt = T * i / 60; d += `${i ? "L" : "M"}${r1(X0 + vx * tt * k)} ${r1(G - (vy * tt - g * tt * tt / 2) * k)} `; }
    return { d, vx, vy, T, H: vy * vy / 2 / g, R: vx * T };
  }
  function draw() {
    k = 300 * g / Math.max(st.v, 14) ** 2;
    const p = path(st.v, st.th), q = path(st.v, 90 - st.th), tt = Math.min(t, p.T), x = X0 + p.vx * tt * k, vyt = p.vy - g * tt, y = G - (p.vy * tt - g * tt * tt / 2) * k;
    s.innerHTML = ground(10, 350, G) + pa(q.d, K.dim, 1.4, "none", "5 5") + pa(p.d, K.mint, 2.2) +
      ln(X0 + p.R / 2 * k, G, X0 + p.R / 2 * k, G - p.H * k, K.amber, 1.2, "3 3") + tx(X0 + p.R / 2 * k + 5, G - p.H * k / 2, "H", K.amber, { a: "start", s: 12 }) +
      ci(X0 + p.R * k, G, 3.5, K.amber, K.amber) + tx(Math.min(X0 + p.R * k, 345), G + 16, "R", K.amber, { s: 12, a: p.R * k > 300 ? "end" : "middle" }) +
      arc(X0, G, 26, 0, st.th, K.text) + ar(x, y, x + p.vx * 1.6, y, K.sky, 2.2, 7) + ar(x, y, x, y - vyt * 1.6, K.pink, 2.2, 7) + ci(x, y, 6, K.text, K.text);
    readout(el, `flight time <b>${p.T.toFixed(2)}</b> s · max height H = <b>${p.H.toFixed(1)}</b> m · range R = <b>${p.R.toFixed(1)}</b> m`);
  }
  animate(el, (dt) => {
    const T = 2 * st.v * Math.sin(st.th * D2R) / g;
    if (t < T) t += dt; else if ((hold += dt) > 0.9) { t = 0; hold = 0; }
    draw();
  });
};

LIVE.incline = (el) => {
  setup(el, (s, st) => {
    const th = st.th, mus = st.mu, muk = 0.8 * mus, L = 240, B0 = [40, 214], top = [B0[0] + L * Math.cos(th * D2R), B0[1] - L * Math.sin(th * D2R)];
    out(el, "th", ` ${th}°`); out(el, "mu", ` ${mus.toFixed(2)}`);
    const t = th * D2R, along = [Math.cos(t), -Math.sin(t)], nrm = [-Math.sin(t), -Math.cos(t)], M = [B0[0] + along[0] * 140 + nrm[0] * 16, B0[1] + along[1] * 140 + nrm[1] * 16];
    const g = 70, slides = Math.tan(t) > mus + 1e-9, fr = slides ? muk * Math.cos(t) * g : Math.sin(t) * g, down = [-along[0], -along[1]];
    const a = slides ? 9.8 * (Math.sin(t) - muk * Math.cos(t)) : 0;
    s.innerHTML = pa(`M${B0} L${r1(top[0])} ${r1(top[1])} L${r1(top[0])} ${B0[1]} Z`, K.mute, 1.6, "rgba(255,255,255,.03)") + arc(...B0, 34, 0, th || 0.01, K.text) +
      tx(B0[0] + 40, B0[1] - 6, "θ", K.text, { a: "start" }) + box(...M, 44, 30, th) +
      ar(...M, M[0], M[1] + g, K.amber) + ln(...M, M[0] + down[0] * g * Math.sin(t), M[1] + down[1] * g * Math.sin(t), K.pink, 1.6, "4 3") +
      ln(...M, M[0] - nrm[0] * g * Math.cos(t), M[1] - nrm[1] * g * Math.cos(t), K.lime, 1.6, "4 3") + ar(...M, M[0] + nrm[0] * g * Math.cos(t), M[1] + nrm[1] * g * Math.cos(t), K.mint) +
      (fr > 1 ? ar(M[0] + nrm[0] * -12, M[1] + nrm[1] * -12, M[0] + nrm[0] * -12 + along[0] * fr, M[1] + nrm[1] * -12 + along[1] * fr, K.rose, 2.2) : "") +
      tx(M[0] + 6, M[1] + g + 2, V("m") + V("g"), K.amber, { a: "start", b: 1 }) + tx(M[0] + nrm[0] * g * Math.cos(t) - 4, M[1] + nrm[1] * g * Math.cos(t) - 6, V("n"), K.mint, { b: 1 }) +
      tx(350, 24, "mg sin θ (down the slope)", K.pink, { a: "end", s: 11 }) + tx(350, 40, "mg cos θ (into the slope)", K.lime, { a: "end", s: 11 }) +
      tx(350, 56, slides ? "kinetic friction μₖn" : "static friction fₛ", K.rose, { a: "end", s: 11 }) +
      (slides ? ar(M[0] - nrm[0] * 46 + down[0] * 6, M[1] - nrm[1] * 46 + down[1] * 6, M[0] - nrm[0] * 46 + down[0] * 50, M[1] - nrm[1] * 46 + down[1] * 50, K.sky, 2.4) +
        tx(M[0] - nrm[0] * 46 + down[0] * 28 + 4, M[1] - nrm[1] * 46 + down[1] * 28 + 16, V("a"), K.sky, { s: 12, b: 1 }) : "");
    readout(el, `tan θ = <b>${Math.tan(t).toFixed(2)}</b> ${slides ? ">" : "≤"} μₛ = ${mus.toFixed(2)} → ` +
      (slides ? `<span style="color:${K.sky}">slides, a = g(sin θ − μₖ cos θ) = <b>${a.toFixed(2)}</b> m/s²</span>` : `<span style="color:${K.mint}">stays at rest</span>`));
  });
};

LIVE.track = (el) => {
  const Xp = (x) => 16 + x * 226, Yp = (y) => 186 - y * 120, y = (x) => (2 * x - 1) ** 2 * 0.92 + 0.38 * Math.exp(-(((x - 0.5) / 0.09) ** 2)),
    dy = (x) => (y(x + 1e-4) - y(x - 1e-4)) / 2e-4, H = y(0.03);
  let x = 0.03, dir = 1, E = H, th = 0;
  const { s, st } = setup(el, (s, st) => { if (!st.fr) { x = 0.03; dir = 1; E = H; th = 0; } draw(); });
  const bar = (i, val, c, n) => { const h = val / H * 110; return rc(258 + i * 26, 214 - h, 18, h, c + "66", c, 2) + tx(267 + i * 26, 228, n, c, { s: 11 }); };
  function draw() {
    const U = y(x), Kk = Math.max(0, E - U);
    s.innerHTML = pa(fpath(y, 0, 1, Xp, Yp), K.mute, 2.4) + ln(Xp(0), Yp(E), Xp(1), Yp(E), K.lime, 1, "4 4") + tx(Xp(0) + 2, Yp(E) - 6, "E", K.lime, { a: "start", s: 11 }) +
      ci(Xp(x), Yp(U) - 8, 8, K.mint, K.text, 1.5) + ln(20, 214, 245, 214, K.dim, 1) +
      `<g transform="translate(0,0)">${ln(255, 214, 360, 214, K.dim, 1)}${bar(0, Kk, K.amber, "K")}${bar(1, U, K.sky, "U")}${bar(2, th, K.rose, "Q")}${bar(3, E + th, K.lime, "Σ")}</g>`;
    readout(el, `K = <b>${Math.round(Kk / H * 100)}%</b> · U = <b>${Math.round(U / H * 100)}%</b>` + (st.fr ? ` · thermal = <b>${Math.round(th / H * 100)}%</b>` : "") + " of the total");
  }
  animate(el, (dt) => {
    for (let i = 0; i < 8; i++) {
      const h = dt / 8, sp = Math.sqrt(Math.max(0, 2 * 3.2 * (E - y(x)))) + 0.02, nx = x + dir * sp * h / Math.sqrt(1 + dy(x) ** 2);
      if (y(nx) >= E || nx <= 0.005 || nx >= 0.995) dir = -dir; else {
        if (st.fr) { const loss = Math.min(E - y(nx), 0.05 * Math.abs(nx - x) * 3); E -= loss; th += loss; }
        x = nx;
      }
    }
    if (st.fr && E - y(0.5) < 0.004 && Math.abs(x - 0.5) > 0.1 && E < 0.06) { /* resting */ }
    draw();
  });
};

LIVE.coll = (el) => {
  let t = 0;
  const { s, st } = setup(el, (s, st) => { out(el, "m1", ` ${st.m1} kg`); out(el, "m2", ` ${st.m2} kg`); out(el, "v", ` ${st.v} m/s`); t = 0; draw(); });
  function res() {
    const { m1, m2, v } = st;
    if (st.type === "p") { const vf = m1 * v / (m1 + m2); return [vf, vf]; }
    return [(m1 - m2) / (m1 + m2) * v, 2 * m1 / (m1 + m2) * v];
  }
  function draw() {
    const { m1, m2, v } = st, w1 = 20 + m1 * 7, w2 = 20 + m2 * 7, k = 24, x2s = 190, tc = (x2s - (20 + w1)) / (v * k);
    const [v1f, v2f] = res();
    let x1, x2;
    if (t < tc) { x1 = 20 + v * k * t; x2 = x2s; } else { x1 = 20 + v * k * tc + v1f * k * (t - tc); x2 = x2s + v2f * k * (t - tc); }
    const p0 = m1 * v, K0 = m1 * v * v / 2, K1 = m1 * v1f * v1f / 2 + m2 * v2f * v2f / 2, bh = (val) => val / Math.max(p0, K0) * 60;
    const after = t >= tc;
    s.innerHTML = `<defs><clipPath id="clipColl"><rect x="0" y="0" width="360" height="110"/></clipPath></defs><g clip-path="url(#clipColl)">` +
      ground(0, 360, 96) + rc(x1, 96 - w1 * 0.7, w1, w1 * 0.7, "rgba(94,234,212,.25)", K.mint) + rc(x2, 96 - w2 * 0.7, w2, w2 * 0.7, "rgba(251,191,36,.2)", K.amber) +
      tx(x1 + w1 / 2, 92, V("m", "1"), K.text, { s: 11 }) + tx(x2 + w2 / 2, 92, V("m", "2"), K.text, { s: 11 }) +
      (after ? (Math.abs(v1f) > 0.05 ? arp(x1 + w1 / 2, 96 - w1 * 0.7 - 10, Math.abs(v1f) * 8, v1f > 0 ? 0 : 180, K.sky, 2) : "") +
        (Math.abs(v2f) > 0.05 ? arp(x2 + w2 / 2, 96 - w2 * 0.7 - 10, v2f * 8, 0, K.sky, 2) : "") : arp(x1 + w1 / 2, 96 - w1 * 0.7 - 10, v * 8, 0, K.sky, 2)) + "</g>" +
      ln(20, 196, 340, 196, K.dim, 1) + tx(95, 120, "momentum", K.mute, { s: 11 }) + tx(265, 120, "kinetic energy", K.mute, { s: 11 }) +
      rc(60, 196 - bh(p0), 26, bh(p0), K.sky + "55", K.sky, 2) + rc(104, 196 - bh(p0), 26, bh(p0), K.sky + "55", K.sky, 2) +
      rc(230, 196 - bh(K0), 26, bh(K0), K.amber + "55", K.amber, 2) + rc(274, 196 - bh(K1), 26, bh(K1), K.amber + "55", K.amber, 2) +
      tx(73, 208, "önce", K.mute, { s: 10 }) + tx(117, 208, "sonra", K.mute, { s: 10 }) + tx(243, 208, "önce", K.mute, { s: 10 }) + tx(287, 208, "sonra", K.mute, { s: 10 });
    readout(el, `sonra: v₁ = <b>${v1f.toFixed(2)}</b> m/s, v₂ = <b>${v2f.toFixed(2)}</b> m/s · p = ${p0.toFixed(1)} kg·m/s (korunur) · K: ${K0.toFixed(1)} J → ${K1.toFixed(1)} J` +
      (K0 - K1 > 0.01 ? ` <span style="color:${K.rose}">(kayıp ${(K0 - K1).toFixed(1)} J)</span>` : ""));
  }
  animate(el, (dt) => { t += dt; if (t > 4.2) t = 0; draw(); });
};

LIVE.shm = (el) => {
  let t = 0, trail = [];
  const { s, st } = setup(el, (s, st) => { out(el, "A", ` ${st.A}`); out(el, "m", ` ${st.m}`); trail = []; t = 0; draw(); });
  const k = 20, xe = 190;
  function draw() {
    const w = Math.sqrt(k / st.m), A = st.A * 90, x = A * Math.cos(w * t), v = -A * w * Math.sin(w * t), a = -A * w * w * Math.cos(w * t), bx = xe + x;
    let d = ""; trail.forEach((p, i) => d += `${i ? "L" : "M"}${r1(p)} ${r1(96 + (trail.length - 1 - i) * 1.2)} `);
    s.innerHTML = wall(16, 26, 78) + ground(16, 350, 78) + spring(16, bx - 20, 60, 12, 7) + rc(bx - 20, 42, 40, 36) + ln(xe, 30, xe, 236, K.dim, 1, "3 4") +
      tx(xe + 4, 104, "x = 0", K.mute, { s: 10, a: "start" }) + ln(xe - A, 92, xe - A, 236, K.dim, 0.8, "2 5") + ln(xe + A, 92, xe + A, 236, K.dim, 0.8, "2 5") +
      ar(bx, 34, bx + v * 0.18, 34, K.sky, 2, 7) + ar(bx, 22, bx + a * 0.06, 22, K.pink, 2, 7) + pa(d, K.mint, 2) +
      tx(352, 110, "time ↓", K.mute, { a: "end", s: 10 }) + tx(22, 104, "velocity", K.sky, { a: "start", s: 10 }) + tx(22, 118, "acceleration", K.pink, { a: "start", s: 10 });
    readout(el, `ω = √(k/m) = <b>${w.toFixed(2)}</b> rad/s · T = 2π√(m/k) = <b>${(2 * Math.PI / w).toFixed(2)}</b> s (k = 20 N/m)`);
    return bx;
  }
  animate(el, (dt) => { t += dt; trail.push(draw()); if (trail.length > 118) trail.shift(); });
};

LIVE.kepler = (el) => {
  const a = 140, e = 0.6, b = a * Math.sqrt(1 - e * e), C = [176, 120], F = [C[0] + a * e, C[1]];
  const pos = (M) => { let E = M; for (let i = 0; i < 8; i++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E)); return [C[0] + a * Math.cos(E), C[1] - b * Math.sin(E)]; };
  const wedge = (M1, M2, c) => { let d = `M${r1(F[0])} ${r1(F[1])} `; for (let i = 0; i <= 24; i++) { const p = pos(M1 + (M2 - M1) * i / 24); d += `L${r1(p[0])} ${r1(p[1])} `; } return pa(d + "Z", c, 1, c + "33"); };
  const s = el.querySelector("svg"), dM = 0.55;
  let M = 0;
  function draw() {
    const P = pos(M);
    s.innerHTML = `<ellipse cx="${C[0]}" cy="${C[1]}" rx="${a}" ry="${r1(b)}" fill="none" stroke="${K.dim}" stroke-width="1.4"/>` +
      wedge(-dM / 2, dM / 2, K.amber) + wedge(Math.PI - dM / 2, Math.PI + dM / 2, K.amber) + wedge(M - dM, M, K.mint) +
      ci(...F, 11, "rgba(251,191,36,.6)", K.amber, 2) + ci(C[0] - a * e, C[1], 2.5, K.dim, K.dim) + ci(...P, 7, K.sky, K.text, 1.5) +
      tx(352, 248, "perihelion: fastest", K.text, { a: "end", s: 11 }) + tx(8, 248, "aphelion: slowest", K.text, { a: "start", s: 11 }) +
      tx(F[0], F[1] + 30, "Sun", K.amber, { s: 11 });
  }
  draw();
  readout(el, "Green wedge: area swept in the last moment. It is long and thin far away, short and wide near the Sun, but always the same size.");
  animate(el, (dt) => { M = (M + dt * 2 * Math.PI / 9) % (2 * Math.PI); draw(); });
};

// ================================================================== QUESTION FIGURES (final topics)
// Keyed by lesson pool_key and question title. They draw the setup only, never the answer.
const car = (x, y, w, label, c = K.body) => rc(x, y - 26, w, 22, c) + ci(x + w * 0.22, y - 3, 6, K.dim, K.mute) +
  ci(x + w * 0.78, y - 3, 6, K.dim, K.mute) + tx(x + w / 2, y - 11, label, K.text, { s: 12 });
const ball = (x, y, r, label, c = K.mint) => ci(x, y, r, c === K.mint ? "rgba(94,234,212,.22)" : "rgba(251,191,36,.2)", c, 2) + tx(x, y + 4, label, K.text, { s: 11 });
const dimV = (x, y1, y2, label, c = K.mute) => ar(x, (y1 + y2) / 2, x, y1, c, 1.3, 6) + ar(x, (y1 + y2) / 2, x, y2, c, 1.3, 6) +
  tx(x + 6, (y1 + y2) / 2 + 4, label, K.text, { a: "start", s: 12 });
const dimH = (x1, x2, y, label, c = K.mute) => ar((x1 + x2) / 2, y, x1, y, c, 1.3, 6) + ar((x1 + x2) / 2, y, x2, y, c, 1.3, 6) +
  tx((x1 + x2) / 2, y - 6, label, K.text, { s: 12 });
const pivot = (x, y) => pa(`M${x} ${y} L${x - 10} ${y + 16} L${x + 10} ${y + 16} Z`, K.mute, 1.5, K.body);
const disk = (cx, cy, R, c = K.mint) => ci(cx, cy, R, "rgba(94,234,212,.12)", c, 2) + ci(cx, cy, 3, K.text, K.text);
const spin = (cx, cy, r, label) => arc(cx, cy, r, 200, 320, K.amber, 1.8) + arp(...pt(cx, cy, r, 320), 9, 50, K.amber, 1.8) +
  tx(cx + r + 6, cy + r * 0.75, label, K.amber, { a: "start", s: 12 });
const person = (x, y, s = 1, armsOut = true) => ci(x, y - 46 * s, 7 * s, K.body, K.text) + ln(x, y - 39 * s, x, y - 14 * s, K.text, 2) +
  ln(x, y - 14 * s, x - 7 * s, y, K.text, 2) + ln(x, y - 14 * s, x + 7 * s, y, K.text, 2) +
  (armsOut ? ln(x - 24 * s, y - 32 * s, x + 24 * s, y - 32 * s, K.text, 2) : ln(x - 6 * s, y - 34 * s, x - 6 * s, y - 22 * s, K.text, 2) + ln(x + 6 * s, y - 34 * s, x + 6 * s, y - 22 * s, K.text, 2));
const ask = (x, y, s, o = {}) => tx(x, y, s, K.amber, Object.assign({ s: 12, b: 1 }, o));

const PQ = {
  "linear momentum and collisions": {
    "Arabanın momentumu": () => fig("Momentum kütle × hızdır ve hızla aynı yöndedir.",
      svg(360, 110, ground(10, 350, 82) + car(110, 80, 110, "1500 kg") + ar(226, 64, 300, 64, K.sky) + tx(263, 54, "v = 20 m/s", K.sky, { s: 12 }) + ask(180, 30, "p = ?"))),
    "İtme ve hız değişimi": () => fig("Ortalama kuvvet × süre = itme = momentumdaki değişim.",
      svg(360, 120, ground(10, 350, 92) + ball(150, 72, 20, "0.5 kg") + ar(70, 72, 126, 72, K.rose, 3) + tx(96, 60, "F = 200 N", K.rose, { s: 12 }) +
        tx(96, 112, "Δt = 0.05 s", K.mute, { s: 12 }) + ask(250, 76, "Δv = ?"))),
    "Yapışan arabalar: kaybolan enerji": () => fig("Yapışan çarpışmada momentum korunur, kinetik enerji korunmaz.",
      svg(360, 178, tx(10, 18, "önce", K.mute, { a: "start", s: 12 }) + ground(10, 350, 72) + car(60, 70, 70, "2 kg") + ar(136, 52, 186, 52, K.sky) +
        tx(161, 42, "6 m/s", K.sky, { s: 12 }) + car(210, 70, 90, "4 kg") + tx(255, 34, "duruyor", K.mute, { s: 11 }) +
        tx(10, 108, "sonra (yapışık)", K.mute, { a: "start", s: 12 }) + ground(10, 350, 162) + car(110, 160, 70, "2 kg") + car(180, 160, 90, "4 kg") +
        ar(276, 142, 320, 142, K.sky) + ask(298, 130, "v = ?"))),
    "Esnek çarpışma": () => fig("Esnek çarpışmada hem momentum hem kinetik enerji korunur.",
      svg(360, 178, tx(10, 18, "önce", K.mute, { a: "start", s: 12 }) + ground(10, 350, 72) + ball(100, 54, 14, "1") + ar(118, 54, 168, 54, K.sky) +
        tx(143, 44, "4 m/s", K.sky, { s: 12 }) + ball(230, 50, 20, "3", K.amber) + tx(230, 92, "duruyor", K.mute, { s: 11 }) +
        tx(10, 108, "sonra", K.mute, { a: "start", s: 12 }) + ground(10, 350, 162) + ball(120, 144, 14, "1") + ask(120, 124, "?") +
        ball(260, 140, 20, "3", K.amber) + ar(284, 140, 330, 140, K.sky) + ask(307, 128, "v₂ = ?"))),
    "Balistik sarkaç": () => fig("Saplanma anında momentum korunur; sonra blok yükselirken mekanik enerji korunur.",
      svg(360, 190, ln(150, 14, 290, 14, K.mute, 2) + ln(190, 14, 190, 120, K.mute, 1.3) + ln(250, 14, 250, 120, K.mute, 1.3) + rc(180, 120, 80, 36) +
        tx(220, 143, "2 kg", K.text, { s: 12 }) + ln(190, 14, 214, 92, K.dim, 1.2, "4 4") + ln(250, 14, 274, 92, K.dim, 1.2, "4 4") +
        `<rect x="204" y="92" width="80" height="36" rx="4" fill="none" stroke="${K.dim}" stroke-dasharray="4 4"/>` +
        rc(60, 134, 22, 8, K.amber, K.amber, 2) + ar(88, 138, 170, 138, K.amber) + tx(70, 124, "0.01 kg", K.mute, { s: 11 }) + ask(120, 168, "v = ?") +
        dimV(300, 92, 120, "h = 0.2 m"))),
    "İki boyutta yapışan cisimler": () => fig("x ve y yönlerinde momentum ayrı ayrı korunur.",
      svg(360, 226, ball(70, 140, 16, "2 kg") + ar(90, 140, 170, 140, K.sky) + tx(130, 160, "5 m/s (doğu)", K.sky, { s: 12 }) +
        ball(200, 205, 16, "3 kg", K.amber) + ar(200, 186, 200, 152, K.amber) + tx(212, 176, "4 m/s (kuzey)", K.amber, { a: "start", s: 12 }) +
        ci(200, 140, 4, K.text, K.text) + ar(200, 140, 262, 76, K.text, 2.4) + ln(200, 140, 280, 140, K.dim, 1.2, "4 4") + arc(200, 140, 34, 0, 46, K.amber) +
        ask(244, 132, "θ = ?", { a: "start" }) + ask(270, 66, "v = ?", { a: "start" }))),
  },
  "potential energy and conservation of energy": {
    "Potential energy": () => fig("Yukarı kaldırılan cismin potansiyel enerjisi mgh kadar artar.",
      svg(360, 170, ground(10, 350, 150) + rc(150, 126, 50, 22) + tx(175, 141, "2 kg", K.text, { s: 11 }) +
        `<rect x="150" y="26" width="50" height="22" rx="4" fill="none" stroke="${K.mint}" stroke-dasharray="4 4"/>` + ar(175, 120, 175, 56, K.mint) +
        dimV(240, 37, 137, "h = 15 m") + ask(100, 40, "ΔU = ?"))),
    "Dropped stone": () => fig("Durgun hâlden düşen taş: kaybettiği potansiyel enerji kinetik enerjiye dönüşür.",
      svg(360, 180, ground(10, 350, 160) + ci(150, 26, 9, K.body, K.text) + tx(130, 30, "v = 0", K.mute, { a: "end", s: 12 }) +
        ln(150, 38, 150, 146, K.dim, 1.2, "4 4") + ci(150, 150, 9, "none", K.dim) + ar(166, 120, 166, 152, K.sky) + ask(176, 140, "v = ?", { a: "start" }) +
        dimV(240, 26, 150, "h = 20 m"))),
    "Roller coaster": () => {
      const f = (x) => 150 - (100 * Math.exp(-(((x - 90) / 45) ** 2)) + 40 * Math.exp(-(((x - 250) / 40) ** 2)));
      return fig("Sürtünme yoksa her noktada K + U aynıdır.",
        svg(360, 180, ground(10, 350, 160) + pa(fpath(f, 20, 340, (t) => t, (y) => y), K.mute, 2.2) + rc(78, f(90) - 16, 24, 14, K.mint, K.mint, 3) +
          tx(90, f(90) - 24, "30 m · 2 m/s", K.mint, { s: 12 }) + rc(238, f(250) - 16, 24, 14, K.amber, K.amber, 3) + ask(250, f(250) - 24, "12 m · v = ?") +
          ln(90, f(90), 90, 160, K.dim, 1, "3 4") + ln(250, f(250), 250, 160, K.dim, 1, "3 4")));
    },
    "Ramp into a spring": () => fig("Rampadaki potansiyel enerji önce kinetik enerjiye, sonra yayın esneklik enerjisine dönüşür.",
      svg(360, 160, ground(10, 350, 140) + wall(340, 100, 140) + pa("M20 40 Q70 138 160 140", K.mute, 2.2) + box(32, 50, 22, 16, -60, "", K.mint) +
        tx(48, 34, "1.5 kg", K.mint, { a: "start", s: 11 }) + dimV(14, 46, 140, "") + tx(6, 96, "2 m", K.text, { a: "start", s: 12 }) +
        spring(260, 340, 128, 8, 7) + rc(244, 118, 16, 20, K.body) + tx(300, 110, "k = 600 N/m", K.text, { s: 12 }) + ask(250, 100, "x = ?"))),
    "Rough ramp": () => {
      const A = [40, 150], B = [300, 150], T = [40, 150 - 260 * Math.tan(30 * D2R)];
      return fig("Sürtünmeli eğik düzlem: sürtünme kuvvetinin yaptığı iş mekanik enerjiyi azaltır.",
        svg(360, 175, pa(`M${A} L${B} L${T} Z`, K.mute, 1.8, K.body) + box(70, T[1] + 12, 30, 18, -30, "3 kg", K.mint) + arc(300, 150, 36, 150, 180, K.amber) +
          tx(254, 144, "30°", K.amber, { s: 12 }) + tx(240, 70, "L = 5 m", K.text, { s: 12 }) + tx(240, 88, "μk = 0.2", K.mute, { s: 12 }) +
          ask(300, 120, "v = ? (altta)", { a: "end" })));
    },
    "Bungee jump": () => fig("En alt noktada hız sıfırdır: düşülen yükseklik boyunca kaybolan mgh, ipte esneklik enerjisi olarak depolanır.",
      svg(360, 230, rc(120, 14, 120, 12, K.body) + tx(180, 10, "köprü", K.mute, { s: 11 }) + pa("M180 26 L186 70 L174 110 L180 130", K.mint, 1.8) +
        dimV(240, 26, 130, "15 m (gerilmemiş)") + pa("M180 130 L188 150 L172 170 L188 190 L180 205", K.amber, 1.8) + person(180, 225, 0.4, false) +
        dimV(240, 130, 205, "x = ?", K.amber) + tx(120, 205, "70 kg", K.text, { a: "end", s: 12 }) + tx(120, 222, "k = 200 N/m", K.mute, { a: "end", s: 12 }))),
  },
  "rotation of a rigid object about a fixed axis": {
    "Disk energy": () => fig("Dönen diskin kinetik enerjisi ½Iω²; dolu disk için I = ½MR².",
      svg(360, 160, disk(160, 80, 60) + ln(160, 80, 220, 80, K.text, 1.4) + tx(190, 74, "R = 0.3 m", K.text, { s: 12 }) + spin(160, 80, 70, "ω = 20 rad/s") +
        tx(160, 112, "M = 2 kg", K.mute, { s: 12 }))),
    "Rod about its end": () => fig("Uçtan geçen eksen: paralel eksen teoremi I = I_cm + Md².",
      svg(360, 150, rc(50, 70, 260, 12, K.body) + ci(56, 76, 6, K.text, K.text) + tx(56, 104, "eksen", K.mute, { s: 11 }) +
        ar(304, 140, 304, 86, K.rose, 2.6) + tx(314, 124, "F = 15 N", K.rose, { a: "start", s: 12 }) + dimH(56, 304, 56, "L = 2 m, M = 3 kg") +
        ask(120, 130, "I = ?  α = ?"))),
    "Spinning a disk": () => fig("Kenara teğet kuvvet tork verir: τ = FR = Iα.",
      svg(360, 170, disk(150, 86, 60) + ln(150, 86, 150, 26, K.text, 1.4) + tx(156, 58, "R = 0.5 m", K.text, { a: "start", s: 12 }) +
        ar(150, 26, 250, 26, K.rose, 2.6) + tx(250, 18, "F = 40 N", K.rose, { a: "end", s: 12 }) + tx(150, 166, "M = 10 kg", K.mute, { s: 12 }) +
        ask(280, 100, "α = ?"))),
    "Bucket on a windlass": () => fig("İp hem kovayı tutar hem silindiri döndürür: kova için Newton'un 2. yasası, silindir için τ = Iα, ve a = αR.",
      svg(360, 200, ln(90, 30, 150, 30, K.mute, 2) + ln(120, 30, 120, 70, K.mute, 1.6) + disk(120, 70, 30) + tx(84, 68, "M = 6 kg", K.mute, { a: "end", s: 12 }) + tx(84, 84, "R = 0.2 m", K.mute, { a: "end", s: 12 }) +
        ln(150, 70, 150, 150, K.text, 1.6) + rc(132, 150, 36, 30, K.body) + tx(150, 170, "2 kg", K.text, { s: 11 }) + ar(176, 156, 176, 190, K.sky) +
        ask(186, 182, "a = ?", { a: "start" }) + ar(160, 140, 160, 112, K.mint, 1.8) + ask(166, 128, "T = ?", { a: "start" }) + dimV(250, 150, 190, "2 m düşüş"))),
  },
  "rolling motion and angular momentum": {
    "Rolling speed": () => fig("Kaymadan yuvarlanma: merkezin hızı v = ωR.",
      svg(360, 150, ground(10, 350, 130) + disk(170, 80, 50) + ln(170, 80, 170, 30, K.text, 1.3) + tx(176, 50, "R = 0.35 m", K.text, { a: "start", s: 12 }) +
        spin(170, 80, 60, "ω = 20 rad/s") + ar(170, 80, 250, 80, K.sky) + ask(262, 84, "v = ?", { a: "start" }))),
    "Sphere down an incline": () => {
      const T = [40, 40], B = [320, 150];
      return fig("Yuvarlanan cisim enerjisini öteleme ve dönme arasında paylaşır; bu yüzden kayan bir kutudan yavaştır.",
        svg(360, 170, pa(`M${T} L${B} L${T[0]} ${B[1]} Z`, K.mute, 1.8, K.body) + ci(70, 34, 16, "rgba(94,234,212,.2)", K.mint, 2) +
          dimV(24, 40, 150, "") + tx(30, 100, "3 m", K.text, { a: "start", s: 12 }) + ask(300, 130, "v = ?", { a: "end" })));
    },
    "Spinning skater": () => fig("Dış tork yokken açısal momentum korunur: I küçülünce ω büyür.",
      svg(360, 150, person(100, 130, 1.4, true) + spin(100, 70, 46, "2 dev/s") + tx(100, 146, "I = 4 kg·m²", K.mute, { s: 12 }) +
        ar(170, 80, 210, 80, K.mute, 1.6) + person(270, 130, 1.4, false) + spin(270, 70, 30, "") + ask(306, 52, "ω = ?", { a: "start" }) +
        tx(270, 146, "I = 1.6 kg·m²", K.mute, { s: 12 }))),
    "Bullet into a rod": () => fig("Çarpışma anında eksene göre açısal momentum korunur: mvr = I_toplam·ω.",
      svg(360, 170, rc(170, 20, 12, 130, K.body) + ci(176, 85, 5, K.text, K.text) + tx(164, 89, "eksen (merkez)", K.mute, { a: "end", s: 11 }) +
        rc(40, 26, 20, 7, K.amber, K.amber, 2) + ar(66, 29, 162, 29, K.amber) + tx(100, 18, "10 g · 300 m/s", K.amber, { s: 12 }) +
        dimV(240, 20, 150, "L = 1.2 m, M = 2 kg") + ask(120, 130, "ω = ?"))),
  },
  "static equilibrium and elasticity": {
    "Balancing a seesaw": () => fig("Denge: pivota göre torkların toplamı sıfır.",
      svg(360, 150, ground(10, 350, 130) + pivot(180, 114) + rc(30, 108, 300, 8, K.body) + person(70, 108, 0.7) + tx(70, 50, "25 kg", K.text, { s: 12 }) +
        person(290, 108, 0.95) + tx(290, 38, "45 kg", K.text, { s: 12 }) + dimH(70, 180, 128, "1.8 m") + dimH(180, 290, 128, "x = ?", K.amber))),
    "Beam on two supports": () => fig("Hem kuvvetlerin toplamı hem torkların toplamı sıfır olmalı.",
      svg(360, 160, rc(40, 90, 280, 10, K.body) + pivot(46, 100) + pivot(314, 100) + ar(46, 140, 46, 104, K.mint) + ar(314, 140, 314, 104, K.mint) +
        ask(46, 154, "N₁ = ?") + ask(314, 154, "N₂ = ?") + person(133, 90, 0.8) + tx(133, 40, "50 kg", K.text, { s: 12 }) + ar(180, 100, 180, 128, K.rose, 1.8) +
        tx(186, 124, "20 kg (orta)", K.rose, { a: "start", s: 11 }) + dimH(46, 133, 22, "2 m") + dimH(46, 314, 8, ""))),
    "Steel wire": () => fig("Uzama ΔL = FL/(AY): uzun ve ince tel daha çok uzar.",
      svg(360, 170, ln(140, 14, 220, 14, K.mute, 2) + ln(180, 14, 180, 120, K.text, 1.6) + rc(160, 120, 40, 26, K.body) + ar(180, 148, 180, 166, K.rose) +
        tx(190, 162, "600 N", K.rose, { a: "start", s: 12 }) + dimV(110, 14, 120, "") + tx(100, 70, "3 m", K.text, { a: "end", s: 12 }) +
        tx(196, 70, "A = 2 mm², Y = 2×10¹¹ Pa", K.mute, { a: "start", s: 11 }) + ask(260, 130, "ΔL = ?"))),
    "Ladder against a wall": () => {
      const F = [110, 170], W = [110 + 140 * Math.cos(60 * D2R) * 1.0, 170 - 140 * Math.sin(60 * D2R)], Wx = W[0] + 5;
      return fig("Sürtünmesiz duvar sadece yatay kuvvet uygular; zeminde normal kuvvet ve sürtünme vardır.",
        svg(360, 195, ground(30, 260, 170) + wall(Wx, 20, 170) + ln(...F, ...W, K.amber, 6) + arc(...F, 30, 0, 60, K.text) + tx(F[0] + 36, F[1] - 8, "60°", K.text, { a: "start", s: 12 }) +
          ar(Wx, W[1], Wx - 50, W[1], K.mint) + tx(Wx - 54, W[1] - 8, "N_duvar", K.mint, { a: "end", s: 11 }) + ar(...F, F[0], F[1] - 50, K.mint) +
          tx(F[0] - 6, F[1] - 54, "N", K.mint, { a: "end", s: 11 }) + ar(...F, F[0] + 44, F[1], K.rose) + tx(F[0] + 30, F[1] + 18, "f", K.rose, { s: 12 }) +
          ar((F[0] + W[0]) / 2, (F[1] + W[1]) / 2, (F[0] + W[0]) / 2, (F[1] + W[1]) / 2 + 40, K.sky) + tx((F[0] + W[0]) / 2 + 6, (F[1] + W[1]) / 2 + 40, "15 kg · g", K.sky, { a: "start", s: 11 }) +
          ask(300, 60, "μs (en az) = ?")));
    },
    "Wrench torque": () => fig("Kuvvet kola dik ise tork τ = rF.",
      svg(360, 130, ci(80, 70, 14, K.body, K.text) + tx(80, 104, "cıvata", K.mute, { s: 11 }) + rc(90, 64, 200, 12, K.body) + ar(280, 120, 280, 82, K.rose, 2.6) +
        tx(290, 110, "80 N", K.rose, { a: "start", s: 12 }) + dimH(80, 280, 50, "r = 0.25 m") + ask(160, 112, "τ = ?"))),
    "Sign on a hinged beam": () => {
      const H = [50, 170], E = [290, 170], Cw = [50, 170 - 240 * Math.tan(30 * D2R)];
      return fig("Menteşeye göre tork alınırsa menteşe kuvveti denklemden düşer; önce ip gerilmesi bulunur.",
        svg(360, 248, wall(44, 20, 240) + rc(50, 164, 240, 12, K.body) + ci(...H, 5, K.text, K.text) + ln(...Cw, E[0], E[1], K.mint, 1.6) +
          arc(...E, 40, 180, 150, K.amber) + tx(E[0] - 50, E[1] - 6, "30°", K.amber, { s: 12 }) + ask(170, Cw[1] + 50, "T = ?") +
          ln(286, 176, 286, 196, K.text, 1.3) + rc(256, 196, 60, 30, K.body) + tx(286, 216, "25 kg", K.text, { s: 11 }) + dimH(50, 290, 242, "2 m, 10 kg") +
          ask(64, 200, "menteşe = ?", { a: "start" })));
    },
  },
};

// ================================================================== public API
const CSS = `.fig{margin:1rem 0 .25rem;padding:.75rem .75rem .6rem;border-radius:.9rem;background:rgba(0,0,0,.28);border:1px solid rgba(255,255,255,.07)}
.fig-svg{width:100%;height:auto;max-height:360px;max-width:640px;margin:0 auto;display:block;user-select:none;-webkit-user-select:none}
.fig figcaption{font-size:.8rem;color:#8a9693;margin-top:.55rem;line-height:1.5;white-space:normal}
.fig-ctl{display:flex;flex-wrap:wrap;gap:.45rem 1rem;align-items:center;font-size:.8rem;color:#c9d3d0;margin-top:.5rem}
.fig-ctl label{display:flex;align-items:center;gap:.45rem;flex:1 1 9.5rem;min-width:0}
.fig-ctl input[type=range]{flex:1;min-width:4rem}
.fig-out{font-variant-numeric:tabular-nums;color:#a7f3e0;min-width:3.4rem;font-size:.75rem}
.fig-read{font-size:.8rem;color:#c9d3d0;margin-top:.45rem;font-variant-numeric:tabular-nums}
.fig-read:empty{display:none}.fig-read b{color:#a7f3e0;font-weight:600}`;

window.lessonFig = (lesson, section) => {
  const f = (FIGS[(lesson && lesson.pool_key) || ""] || {})[(section && section.title) || ""];
  if (!f) return "";
  try { return f(); } catch (e) { console.warn("figure", section.title, e); return ""; }
};
function figCss() {
  if (!document.getElementById("fig-css")) { const st = document.createElement("style"); st.id = "fig-css"; st.textContent = CSS; document.head.appendChild(st); }
}
window.initLessonFigs = (root) => {
  figCss();
  (root || document).querySelectorAll("[data-live]").forEach((el) => {
    if (el._fig) return; el._fig = 1;
    try { LIVE[el.dataset.live] && LIVE[el.dataset.live](el); } catch (e) { console.warn("live figure", el.dataset.live, e); }
  });
};
window.problemFig = (poolKey, title) => {
  const f = (PQ[poolKey || ""] || {})[title || ""];
  if (!f) return "";
  figCss();
  try { return f(); } catch (e) { console.warn("question figure", title, e); return ""; }
};
window.__FIGS = FIGS; // for the preview/test page
window.__PQ = PQ;
})();
