#!/usr/bin/env python3
"""生成纯红黑 CNC 精密齿轮重装风格的 GitHub Profile README SVG 资产（16 个单主题纯红黑 SVG）。

与 yeyunbingyang.github.io 正式版视觉体系 100% 统一：
- 零黄/橙/琥珀杂色，纯红黑 + 冷黑钛拉丝双层装甲；
- 数学精确节圆相切咬合 CNC 钟表齿轮 + 收腰镂空辐条 + 刻度环 + 内六角螺孔 + 红宝石轴承芯 + 静止固定桥板；
- 仅使用 Python 标准库；在 GitHub Actions 中可携带 GITHUB_TOKEN 自动拉取实时 Stars/Forks。
"""
from __future__ import annotations

import argparse
import http.client
import json
import math
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

LANG_COLORS = {
    "Python": "#6c8ebf",
    "HTML": "#ff4a57",
    "JavaScript": "#9ca6b8",
    "TypeScript": "#7e9cc4",
    "LIVE SITE": "#ff1e2d",
}

# 纯红黑 CNC 冷黑钛色板（零黄/橙/琥珀）
PAL = {
    "bg": "#0b0d13",
    "bg_hi": "#161922",
    "bg_lo": "#090b10",
    "frame_a": "#363d4f",
    "frame_b": "#14171f",
    "frame_c": "#262c3a",
    "stripe": "rgba(255,255,255,0.018)",
    "line": "#252a36",
    "red": "#ff1e2d",
    "red_hi": "#ff727d",
    "red_soft": "#240a0e",
    "ink": "#ffffff",
    "muted": "#cbd4e3",
    "tag_bg": "#240d12",
    "tag_bd": "#8f212d",
    "tag_fg": "#ff8a93",
    "sweep_op": "0.14",
}


def visual_width(ch: str) -> float:
    return 1.9 if ord(ch) > 127 else 1.0


def wrap_text(text: str, max_units: float = 48.0, max_lines: int = 2) -> list[str]:
    lines: list[str] = []
    cur = ""
    width = 0.0
    for ch in text:
        cw = visual_width(ch)
        if width + cw > max_units and cur:
            lines.append(cur)
            cur = ch
            width = cw
            if len(lines) == max_lines - 1:
                break
        else:
            cur += ch
            width += cw
    if len(lines) < max_lines:
        rem = text[sum(len(l) for l in lines):]
        out = ""
        rw = 0.0
        truncated = False
        for i, ch in enumerate(rem):
            cw = visual_width(ch)
            if rw + cw > max_units:
                truncated = i < len(rem)
                break
            out += ch
            rw += cw
        if truncated and len(out) > 1:
            out = out[:-1] + "…"
        if out:
            lines.append(out)
    return lines[:max_lines]


def render_tags(tags: list[str], x0: int, y: int) -> str:
    parts = []
    x = x0
    for tag in tags[:4]:
        tw = int(sum(11.8 if ord(c) > 127 else 7.6 for c in tag) + 20)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{tw}" height="23" rx="2" fill="{PAL["tag_bg"]}" stroke="{PAL["tag_bd"]}" stroke-width="1" />'
            f'<text x="{x + 10}" y="{y + 15.8}" class="tag">{escape(tag)}</text>'
        )
        x += tw + 8
    return "\n    ".join(parts)


# ========= CNC 精密钟表齿轮 SVG 原语 =========

def svg_tooth_path(rp: float, teeth: int, m: float, tip_ratio: float = 0.84, root_ratio: float = 1.02) -> str:
    r_tip = rp + m * tip_ratio
    r_root = max(6.0, rp - m * root_ratio)
    step = (math.pi * 2.0) / teeth
    cmds: list[str] = []
    for i in range(teeth):
        a = i * step
        a_r1 = a - step * 0.31
        a_f1 = a - step * 0.21
        a_t1 = a - step * 0.11
        a_t2 = a + step * 0.11
        a_f2 = a + step * 0.21
        a_r2 = a + step * 0.31
        a_gap = a + step * 0.5
        a_next_r1 = a + step - step * 0.31
        p0 = (math.cos(a_r1) * r_root, math.sin(a_r1) * r_root)
        p1 = (math.cos(a_f1) * rp, math.sin(a_f1) * rp)
        p2 = (math.cos(a_t1) * r_tip, math.sin(a_t1) * r_tip)
        p3 = (math.cos(a_t2) * r_tip, math.sin(a_t2) * r_tip)
        p4 = (math.cos(a_f2) * rp, math.sin(a_f2) * rp)
        p5 = (math.cos(a_r2) * r_root, math.sin(a_r2) * r_root)
        pc = (math.cos(a_gap) * (r_root - m * 0.12), math.sin(a_gap) * (r_root - m * 0.12))
        pe = (math.cos(a_next_r1) * r_root, math.sin(a_next_r1) * r_root)
        if i == 0:
            cmds.append(f"M {p0[0]:.2f} {p0[1]:.2f}")
        else:
            cmds.append(f"L {p0[0]:.2f} {p0[1]:.2f}")
        cmds.append(
            f"L {p1[0]:.2f} {p1[1]:.2f} "
            f"L {p2[0]:.2f} {p2[1]:.2f} "
            f"L {p3[0]:.2f} {p3[1]:.2f} "
            f"L {p4[0]:.2f} {p4[1]:.2f} "
            f"L {p5[0]:.2f} {p5[1]:.2f} "
            f"Q {pc[0]:.2f} {pc[1]:.2f} {pe[0]:.2f} {pe[1]:.2f}"
        )
    cmds.append("Z")
    return " ".join(cmds)


def svg_spoke_cutouts(r_out: float, r_in: float, spokes: int, stroke: str) -> str:
    if r_out <= r_in + 4.0:
        return ""
    sector = (math.pi * 2.0) / spokes
    gap = max(0.16, 0.34 - (r_out / 140.0) * 0.11)
    parts: list[str] = []
    for i in range(spokes):
        a0 = i * sector + gap
        a1 = (i + 1) * sector - gap
        large = 1 if (a1 - a0) > math.pi else 0
        x0, y0 = math.cos(a0) * r_out, math.sin(a0) * r_out
        x1, y1 = math.cos(a1) * r_out, math.sin(a1) * r_out
        x2, y2 = math.cos(a1) * r_in, math.sin(a1) * r_in
        x3, y3 = math.cos(a0) * r_in, math.sin(a0) * r_in
        d = (
            f"M {x0:.2f} {y0:.2f} "
            f"A {r_out:.2f} {r_out:.2f} 0 {large} 1 {x1:.2f} {y1:.2f} "
            f"L {x2:.2f} {y2:.2f} "
            f"A {r_in:.2f} {r_in:.2f} 0 {large} 0 {x3:.2f} {y3:.2f} Z"
        )
        parts.append(f'<path d="{d}" fill="#06070a" fill-opacity="0.9" stroke="{stroke}" stroke-width="0.9" />')
    return "\n      ".join(parts)


def svg_hex_bolts(bolt_r: float, r: float) -> str:
    parts: list[str] = []
    for i in range(6):
        a = (i / 6.0) * math.pi * 2.0
        cx, cy = math.cos(a) * bolt_r, math.sin(a) * bolt_r
        pts = " ".join(
            f"{cx + math.cos((k / 6.0) * math.pi * 2.0 - math.pi / 6.0) * r:.2f},{cy + math.sin((k / 6.0) * math.pi * 2.0 - math.pi / 6.0) * r:.2f}"
            for k in range(6)
        )
        parts.append(f'<polygon points="{pts}" fill="#090b10" stroke="#9aa8c2" stroke-opacity="0.58" stroke-width="0.65" />')
    return "\n      ".join(parts)


def svg_precision_gear(
    cx: float,
    cy: float,
    teeth: int,
    m: float,
    spokes: int,
    rot_class: str,
    phase_deg: float,
    gid_prefix: str,
    coaxial: int = 0,
    highlight: bool = False,
    opacity: float = 1.0,
) -> str:
    rp = (m * teeth) / 2.0
    r_root = rp - m * 1.05
    r_rim_in = r_root * 0.78
    r_hub = max(10.0, rp * 0.27)
    r_win_out = r_rim_in - 2.4
    r_win_in = r_hub + 2.8
    r_core = max(3.0, r_hub * 0.30)

    tooth_d = svg_tooth_path(rp, teeth, m, 0.84, 1.02)
    outer_stroke = "#ff2e3d" if highlight else "#6f7c96"
    outer_sw = 1.35 if highlight else 1.0
    spoke_stroke = "#ff3a49" if highlight else "#7e8ca6"
    spokes_svg = svg_spoke_cutouts(r_win_out, r_win_in, spokes, spoke_stroke)

    # 5°/15° 分度刻度线
    tick_count = 36 if rp > 42 else 24
    major = 3 if rp > 42 else 2
    tick_segs: list[str] = []
    r_t_out = r_root - 2.0
    for i in range(tick_count):
        a = (i / tick_count) * math.pi * 2.0
        tlen = 4.0 if i % major == 0 else 2.0
        tick_segs.append(
            f"M {math.cos(a) * (r_t_out - tlen):.1f} {math.sin(a) * (r_t_out - tlen):.1f} "
            f"L {math.cos(a) * r_t_out:.1f} {math.sin(a) * r_t_out:.1f}"
        )
    ticks_d = " ".join(tick_segs)

    coax_svg = ""
    if coaxial > 0:
        cm = m * 0.52
        crp = (cm * coaxial) / 2.0
        coax_d = svg_tooth_path(crp, coaxial, cm, 0.78, 0.92)
        coax_svg = f'<path d="{coax_d}" fill="#222733" stroke="{"#ff4a57" if highlight else "#8d9bb4"}" stroke-opacity="0.72" stroke-width="0.9" />'

    bolts_svg = svg_hex_bolts(r_hub * 0.68, max(1.3, r_hub * 0.115)) if r_hub >= 12.0 else ""
    energy_r = r_rim_in + (r_root - r_rim_in) * 0.48
    energy_op = "0.88" if highlight else "0.34"

    return f"""<g transform="translate({cx:.2f}, {cy:.2f})" opacity="{opacity:.2f}">
    <g class="{rot_class}">
      <g transform="rotate({phase_deg:.3f})">
        <path d="{tooth_d}" fill="url(#{gid_prefix}_metal)" stroke="{outer_stroke}" stroke-opacity="0.86" stroke-width="{outer_sw}" />
        {spokes_svg}
        <circle r="{rp:.2f}" fill="none" stroke="#c0cee6" stroke-opacity="0.2" stroke-width="0.7" stroke-dasharray="3 3" />
        <circle r="{energy_r:.2f}" fill="none" stroke="#ff1e2d" stroke-opacity="{energy_op}" stroke-width="{1.2 if highlight else 0.9}" />
        <path d="{ticks_d}" stroke="#c3d2eb" stroke-opacity="0.34" stroke-width="0.65" fill="none" />
        {coax_svg}
        <circle r="{r_hub:.2f}" fill="url(#{gid_prefix}_hub)" stroke="#c3d2ec" stroke-opacity="0.44" stroke-width="0.95" />
        {bolts_svg}
        <circle r="{r_core + 1.8:.2f}" fill="#08090d" />
        <circle r="{r_core:.2f}" fill="url(#{gid_prefix}_ruby)" />
        <circle cx="{-r_core * 0.3:.2f}" cy="{-r_core * 0.3:.2f}" r="{max(0.8, r_core * 0.22):.2f}" fill="#ffffff" fill-opacity="0.75" />
      </g>
    </g>
  </g>"""


def svg_bridge(x1: float, y1: float, x2: float, y2: float, half_w: float = 5.5) -> str:
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 36.0:
        return ""
    ang = math.degrees(math.atan2(dy, dx))
    slot = (
        f'<rect x="24" y="-1.8" width="{length - 48:.2f}" height="3.6" rx="1.8" fill="#06070a" fill-opacity="0.72" />'
        if length > 70.0
        else ""
    )
    return f"""<g transform="translate({x1:.2f}, {y1:.2f}) rotate({ang:.2f})">
    <rect x="12" y="{-half_w + 2.2:.2f}" width="{length - 24:.2f}" height="{half_w * 2:.2f}" rx="3.5" fill="#000000" fill-opacity="0.45" />
    <rect x="12" y="{-half_w:.2f}" width="{length - 24:.2f}" height="{half_w * 2:.2f}" rx="3.5" fill="#1b1f29" fill-opacity="0.88" stroke="#9aa8c2" stroke-opacity="0.34" stroke-width="0.9" />
    {slot}
    <circle cx="18" cy="0" r="2.7" fill="#12151c" stroke="#c0cee6" stroke-opacity="0.52" stroke-width="0.65" />
    <line x1="16.2" y1="0" x2="19.8" y2="0" stroke="#06070a" stroke-width="0.75" />
    <circle cx="{length - 18:.2f}" cy="0" r="2.7" fill="#12151c" stroke="#c0cee6" stroke-opacity="0.52" stroke-width="0.65" />
    <line x1="{length - 19.8:.2f}" y1="0" x2="{length - 16.2:.2f}" y2="0" stroke="#06070a" stroke-width="0.75" />
  </g>"""


def svg_corner_screws(w: int, h: int, cut: int = 18) -> str:
    pts = [(10, 10), (w - cut - 4, 10), (cut + 4, h - 10), (w - 10, h - 10)]
    return "\n    ".join(
        f'<g><circle cx="{x}" cy="{y}" r="3.4" fill="#3a4254" stroke="#0c0e14" stroke-width="0.9" />'
        f'<circle cx="{x - 0.7:.1f}" cy="{y - 0.7:.1f}" r="1.2" fill="#b7c2d6" fill-opacity="0.65" /></g>'
        for x, y in pts
    )


def common_gear_defs(prefix: str) -> str:
    return f"""<linearGradient id="{prefix}_metal" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#353c4c" />
      <stop offset="36%" stop-color="#191d27" />
      <stop offset="72%" stop-color="#101219" />
      <stop offset="100%" stop-color="#2a303e" />
    </linearGradient>
    <radialGradient id="{prefix}_hub" cx="35%" cy="35%" r="70%">
      <stop offset="0%" stop-color="#454e61" />
      <stop offset="65%" stop-color="#181b24" />
      <stop offset="100%" stop-color="#0b0d12" />
    </radialGradient>
    <radialGradient id="{prefix}_ruby" cx="35%" cy="35%" r="70%">
      <stop offset="0%" stop-color="#ff8a93" />
      <stop offset="45%" stop-color="#ff1e2d" />
      <stop offset="100%" stop-color="#3b060a" />
    </radialGradient>"""


def mesh_child(px: float, py: float, pz: int, pphase_deg: float, cz: int, m: float, dir_deg: float) -> tuple[float, float, float]:
    th = math.radians(dir_deg)
    dist = m * (pz + cz) / 2.0
    cx = px + math.cos(th) * dist
    cy = py + math.sin(th) * dist
    pphase = math.radians(pphase_deg)
    cphase = th + math.pi - (math.pi / cz) + (pz / cz) * (th - pphase)
    return cx, cy, math.degrees(cphase)


# ========= 资产 1：Banner 头图 (1200×260) =========

def render_banner_svg() -> str:
    m = 4.6
    mx, my, mz, mph = 974.0, 134.0, 24, 0.0
    ax, ay, aph = mesh_child(mx, my, mz, mph, 14, m, -142.0)
    bx, by, bph = mesh_child(mx, my, mz, mph, 12, m, 36.0)

    # 严格按齿数反比同步转速：dur_child = dur_main * (z_child / z_main)
    dur_m = 24.0
    dur_a = dur_m * (14.0 / 24.0)
    dur_b = dur_m * (12.0 / 24.0)

    g_sat_a = svg_precision_gear(ax, ay, 14, m, 5, "ra", aph, "bn", highlight=False)
    g_sat_b = svg_precision_gear(bx, by, 12, m, 5, "rb", bph, "bn", highlight=False)
    g_main = svg_precision_gear(mx, my, 24, m, 6, "rm", mph, "bn", coaxial=12, highlight=True)
    br_a = svg_bridge(mx, my, ax, ay, 5.2)
    br_b = svg_bridge(mx, my, bx, by, 5.2)

    dial_segs = []
    for i in range(60):
        a = (i / 60.0) * math.pi * 2.0
        r0 = 92 if i % 5 == 0 else 96
        r1 = 104
        col = "#ff2938" if i % 5 == 0 else "#6d7890"
        op = "0.8" if i % 5 == 0 else "0.32"
        dial_segs.append(
            f'<line x1="{mx + math.cos(a) * r0:.1f}" y1="{my + math.sin(a) * r0:.1f}" '
            f'x2="{mx + math.cos(a) * r1:.1f}" y2="{my + math.sin(a) * r1:.1f}" '
            f'stroke="{col}" stroke-opacity="{op}" stroke-width="{1.8 if i % 5 == 0 else 0.9}" />'
        )
    dial_svg = "\n      ".join(dial_segs)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 260" width="1200" height="260" role="img" aria-label="yeyunby 纯红黑 CNC 精密齿轮重装 Banner">
  <defs>
    {common_gear_defs("bn")}
    <pattern id="bn_carbon" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
      <rect width="12" height="12" fill="#08090e" />
      <rect width="2.5" height="12" fill="#11141d" />
    </pattern>
    <pattern id="bn_hazard" width="24" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">
      <rect width="12" height="8" fill="#ff1e2d" />
      <rect x="12" width="12" height="8" fill="#090b10" />
    </pattern>
    <linearGradient id="bn_frame" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#3c4457" />
      <stop offset="45%" stop-color="#171a23" />
      <stop offset="100%" stop-color="#2b3140" />
    </linearGradient>
    <radialGradient id="bn_glow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#ff1e2d" stop-opacity="0.34" />
      <stop offset="55%" stop-color="#ff1e2d" stop-opacity="0.08" />
      <stop offset="100%" stop-color="#ff1e2d" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="bn_sweep" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ff1e2d" stop-opacity="0" />
      <stop offset="50%" stop-color="#ff1e2d" stop-opacity="0.14" />
      <stop offset="100%" stop-color="#ff1e2d" stop-opacity="0" />
    </linearGradient>
    <clipPath id="bn_clip">
      <polygon points="0,0 1174,0 1200,26 1200,260 26,260 0,234" />
    </clipPath>
    <clipPath id="bn_inner_clip">
      <polygon points="4,4 1172,4 1196,28 1196,256 28,256 4,232" />
    </clipPath>
  </defs>
  <style>
    .title {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 64px; font-weight: 900; letter-spacing: -1.5px; fill: #f3f5f9; }}
    .subtitle {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 21px; font-weight: 600; fill: #d6dfec; letter-spacing: 0.6px; }}
    .meta {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 14.5px; font-weight: 700; fill: #ff727d; letter-spacing: 1.2px; }}
    .muted {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13.5px; fill: #bcc6d8; letter-spacing: 0.9px; }}
    .rm {{ animation: cw {dur_m:.3f}s linear infinite; }}
    .ra {{ animation: ccw {dur_a:.3f}s linear infinite; }}
    .rb {{ animation: ccw {dur_b:.3f}s linear infinite; }}
    .arc-rot {{ animation: ccw 18s linear infinite; }}
    .pulse {{ animation: blink 1.1s steps(2, start) infinite; }}
    .sweep {{ animation: scan 8s ease-in-out infinite; }}
    @keyframes cw {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes ccw {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    @keyframes blink {{ 0%, 49% {{ opacity: 1; }} 50%, 100% {{ opacity: 0.15; }} }}
    @keyframes scan {{ 0% {{ transform: translateX(-320px); }} 100% {{ transform: translateX(1280px); }} }}
    @media (prefers-reduced-motion: reduce) {{ .rm, .ra, .rb, .arc-rot, .pulse, .sweep {{ animation: none !important; }} }}
  </style>
  <g clip-path="url(#bn_clip)">
    <rect width="1200" height="260" fill="url(#bn_frame)" />
  </g>
  <g clip-path="url(#bn_inner_clip)">
    <rect width="1200" height="260" fill="url(#bn_carbon)" />
    <rect width="1200" height="6" fill="url(#bn_hazard)" opacity="0.92" />
    <rect class="sweep" x="0" y="0" width="240" height="260" fill="url(#bn_sweep)" />
    <circle cx="{mx:.0f}" cy="{my:.0f}" r="142" fill="url(#bn_glow)" />

    <!-- 左侧 45° 激光引线 -->
    <polyline points="492,202 680,202 742,134 868,134" fill="none" stroke="#ff1e2d" stroke-opacity="0.38" stroke-width="1.6" />
    <circle cx="680" cy="202" r="3.6" fill="#0b0d13" stroke="#ff4a57" stroke-width="1.3" />
    <circle cx="742" cy="134" r="3.6" fill="#0b0d13" stroke="#ff4a57" stroke-width="1.3" />

    <!-- 右侧 CNC 精密三重咬合齿轮反应堆 -->
    {dial_svg}
    {g_sat_a}
    {g_sat_b}
    {g_main}
    {br_a}
    {br_b}
    <g transform="translate({mx:.2f}, {my:.2f})">
      <g class="arc-rot">
        <circle r="79" fill="none" stroke="#ff2938" stroke-opacity="0.72" stroke-width="3.2" stroke-dasharray="56 109" />
      </g>
    </g>

    <!-- 左侧标题区 -->
    <g transform="translate(62, 58)">
      <polygon points="0,-16 64,-16 58,4 -6,4" fill="#ff1e2d" />
      <text x="10" y="-1" font-family="ui-monospace, Consolas, monospace" font-size="12" font-weight="800" fill="#ffffff">MK-9</text>
      <text x="78" y="-1" class="meta">UNIT // yeyunbingyang</text>
      <text x="0" y="76" class="title">yeyunby</text>
      <rect x="278" y="26" width="7" height="56" fill="#ff1e2d" class="pulse" />
      <text x="0" y="122" class="subtitle">AI 工作台 · 设计系统 · 本机效率工具</text>
      <line x1="0" y1="144" x2="430" y2="144" stroke="#ff1e2d" stroke-width="2" opacity="0.78" />
      <text x="0" y="168" class="muted">CNC MECHA CHASSIS  /  PRECISION GEARS  /  OPEN SOURCE</text>
    </g>
    {svg_corner_screws(1200, 260, 26)}
  </g>
  <polygon points="0.5,0.5 1173.5,0.5 1199.5,26.5 1199.5,259.5 26.5,259.5 0.5,233.5" fill="none" stroke="#ff1e2d" stroke-opacity="0.55" stroke-width="1.4" />
</svg>
"""


# ========= 资产 2：Pages 引导卡 (1200×88) =========

def render_pages_cta_svg() -> str:
    m = 2.6
    gx, gy, gz, gph = 1044.0, 44.0, 18, 0.0
    hx, hy, hph = mesh_child(gx, gy, gz, gph, 12, m, 14.0)
    g1 = svg_precision_gear(gx, gy, 18, m, 5, "cm1", gph, "ct", highlight=True, opacity=0.92)
    g2 = svg_precision_gear(hx, hy, 12, m, 5, "cm2", hph, "ct", highlight=False, opacity=0.88)
    br = svg_bridge(gx, gy, hx, hy, 3.6)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 88" width="1200" height="88" role="img" aria-label="进入完整交互式个人主页 yeyunbingyang.github.io">
  <defs>
    {common_gear_defs("ct")}
    <pattern id="ct_brush" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
      <rect width="12" height="12" fill="#0f1219" />
      <rect width="2" height="12" fill="#151822" />
    </pattern>
    <linearGradient id="ct_shine" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ff1e2d" stop-opacity="0" />
      <stop offset="50%" stop-color="#ff1e2d" stop-opacity="0.16" />
      <stop offset="100%" stop-color="#ff1e2d" stop-opacity="0" />
    </linearGradient>
    <clipPath id="ct_clip">
      <polygon points="0,0 1180,0 1200,20 1200,88 20,88 0,68" />
    </clipPath>
  </defs>
  <style>
    .label {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 21px; font-weight: 800; fill: #ffffff; }}
    .sub {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 14px; font-weight: 600; fill: #ff7a84; letter-spacing: 0.4px; }}
    .cm1 {{ animation: cw 16s linear infinite; }}
    .cm2 {{ animation: ccw {16.0 * 12.0 / 18.0:.3f}s linear infinite; }}
    .shine {{ animation: glide 6s ease-in-out infinite; }}
    .arrow {{ animation: nudge 2.2s ease-in-out infinite; }}
    @keyframes cw {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes ccw {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    @keyframes glide {{ 0% {{ transform: translateX(-260px); }} 100% {{ transform: translateX(1260px); }} }}
    @keyframes nudge {{ 0%, 100% {{ transform: translateX(0); }} 50% {{ transform: translateX(6px); }} }}
    @media (prefers-reduced-motion: reduce) {{ .cm1, .cm2, .shine, .arrow {{ animation: none !important; }} }}
  </style>
  <g clip-path="url(#ct_clip)">
    <rect width="1200" height="88" fill="url(#ct_brush)" />
    <rect class="shine" x="0" y="0" width="240" height="88" fill="url(#ct_shine)" />
    <rect x="0" y="0" width="7" height="88" fill="#ff1e2d" />
    <rect x="11" y="16" width="3" height="56" fill="#ff1e2d" fill-opacity="0.45" />
    {g1}
    {g2}
    {br}
    <g transform="translate(36, 0)">
      <text x="0" y="40" class="label">进入完整交互式个人主页</text>
      <text x="0" y="64" class="sub">yeyunbingyang.github.io  ·  CNC 精密齿轮底盘 × 45° 激光回路 × NT-D 实心爆甲</text>
    </g>
    <g class="arrow">
      <text x="1142" y="53" font-family="-apple-system, BlinkMacSystemFont, Segoe UI, sans-serif" font-size="26" font-weight="800" fill="#ff4a57">→</text>
    </g>
    {svg_corner_screws(1200, 88, 20)}
  </g>
  <polygon points="0.5,0.5 1179.5,0.5 1199.5,20.5 1199.5,87.5 20.5,87.5 0.5,67.5" fill="none" stroke="#ff1e2d" stroke-opacity="0.54" stroke-width="1.3" />
</svg>
"""


# ========= 资产 3：分节条 (1200×46) =========

def render_section_svg(sec: dict) -> str:
    num = escape(sec["num"])
    title = escape(sec["title"])
    sub = escape(sec["subtitle"])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 46" width="1200" height="46" role="img" aria-label="{title}">
  <style>
    .t {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 19px; font-weight: 800; fill: #ffffff; }}
    .s {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12.5px; font-weight: 600; fill: #bcc6d8; letter-spacing: 1.2px; }}
    .n {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13.5px; font-weight: 800; fill: #ffffff; }}
  </style>
  <polygon points="0,0 1188,0 1200,12 1200,46 12,46 0,34" fill="#11141c" stroke="#303647" stroke-width="1.1" />
  <polygon points="0,0 56,0 68,23 56,46 12,46 0,34" fill="#ff1e2d" />
  <text x="19" y="28" class="n">{num}</text>
  <text x="82" y="29" class="t">{title}</text>
  <text x="342" y="27" class="s">// {sub}</text>
  <polyline points="620,23 860,23 876,15 1168,15" fill="none" stroke="#ff1e2d" stroke-opacity="0.58" stroke-width="1.4" />
  <circle cx="860" cy="23" r="3" fill="#0d0f15" stroke="#ff4a57" stroke-width="1.1" />
  <circle cx="876" cy="15" r="3" fill="#0d0f15" stroke="#ff4a57" stroke-width="1.1" />
  <line x1="620" y1="30" x2="730" y2="30" stroke="#343b4d" stroke-width="1.8" />
  <polygon points="1178,9 1186,15 1178,21 1170,15" fill="#ff1e2d" />
</svg>
"""


# ========= 资产 4：项目装甲卡 (常规 584×204 / 宽卡 1200×186) =========

def render_card_svg(card: dict) -> str:
    slug = card["slug"].replace("-", "_")
    code = escape(card["code"])
    name = escape(card["name"])
    lang = card["lang"]
    lang_col = LANG_COLORS.get(lang, PAL["red"])
    is_hub = bool(card.get("isHub"))
    has_demo = bool(card.get("demoUrl"))
    cta = escape(card.get("cta") or "OPEN REPO →")
    stars = int(card.get("stars", 0))
    forks = int(card.get("forks", 0))
    delay = float(card.get("delay", 0))

    desc_lines = wrap_text(card["desc"], max_units=40.0 if not card.get("wide") else 78.0, max_lines=2)
    desc_y0 = 100 if not card.get("wide") else 96
    desc_svg = "\n    ".join(
        f'<text x="26" y="{desc_y0 + i * 21}" class="desc">{escape(line)}</text>'
        for i, line in enumerate(desc_lines)
    )

    # NT-D 顶部微缩散热栅格
    vents = " ".join(
        f'<rect x="{124 + i * 11}" y="0" width="7" height="3.5" fill="#ff1e2d" fill-opacity="0.72" />'
        for i in range(6)
    )

    if card.get("wide"):
        tags_w = render_tags(card.get("tags", []), 26, 120)
        m = 3.8
        gx, gy, gz, gph = 992.0, 92.0, 22, 0.0
        ax, ay, aph = mesh_child(gx, gy, gz, gph, 14, m, -148.0)
        bx, by, bph = mesh_child(gx, gy, gz, gph, 12, m, 24.0)
        g_a = svg_precision_gear(ax, ay, 14, m, 5, "wga", aph, slug, opacity=0.9)
        g_b = svg_precision_gear(bx, by, 12, m, 5, "wgb", bph, slug, opacity=0.88)
        g_m = svg_precision_gear(gx, gy, 22, m, 6, "wgm", gph, slug, coaxial=11, highlight=True, opacity=0.96)
        br1 = svg_bridge(gx, gy, ax, ay, 4.4)
        br2 = svg_bridge(gx, gy, bx, by, 4.4)
        return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 186" width="1200" height="186" role="img" aria-label="{name}">
  <defs>
    {common_gear_defs(slug)}
    <pattern id="pat_{slug}" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
      <rect width="12" height="12" fill="{PAL['bg']}" />
      <rect width="2.5" height="12" fill="#13161f" />
    </pattern>
    <linearGradient id="fr_{slug}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{PAL['frame_a']}" />
      <stop offset="50%" stop-color="{PAL['frame_b']}" />
      <stop offset="100%" stop-color="{PAL['frame_c']}" />
    </linearGradient>
    <linearGradient id="sw_{slug}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ff1e2d" stop-opacity="0" />
      <stop offset="50%" stop-color="#ff1e2d" stop-opacity="{PAL['sweep_op']}" />
      <stop offset="100%" stop-color="#ff1e2d" stop-opacity="0" />
    </linearGradient>
    <clipPath id="cl_{slug}">
      <polygon points="0,0 1178,0 1200,22 1200,186 22,186 0,164" />
    </clipPath>
    <clipPath id="cli_{slug}">
      <polygon points="3,3 1176,3 1197,24 1197,183 24,183 3,162" />
    </clipPath>
  </defs>
  <style>
    .code {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12.5px; font-weight: 800; fill: #fff; letter-spacing: 0.6px; }}
    .meta-r {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12.5px; font-weight: 600; fill: {PAL['muted']}; letter-spacing: 0.7px; }}
    .title {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 26px; font-weight: 800; fill: {PAL['ink']}; }}
    .desc {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 15px; fill: {PAL['muted']}; }}
    .tag {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12px; font-weight: 600; fill: {PAL['tag_fg']}; }}
    .stat {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13.5px; font-weight: 700; fill: {PAL['ink']}; }}
    .cta {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13.5px; font-weight: 700; fill: {PAL['red_hi']}; letter-spacing: 0.6px; }}
    .sweep {{ animation: mv 9s ease-in-out {delay:.1f}s infinite; }}
    .wgm {{ animation: cw 22s linear infinite; }}
    .wga {{ animation: ccw {22.0 * 14.0 / 22.0:.3f}s linear infinite; }}
    .wgb {{ animation: ccw {22.0 * 12.0 / 22.0:.3f}s linear infinite; }}
    @keyframes mv {{ 0% {{ transform: translateX(-280px); }} 100% {{ transform: translateX(1280px); }} }}
    @keyframes cw {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes ccw {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    @media (prefers-reduced-motion: reduce) {{ .sweep, .wgm, .wga, .wgb {{ animation: none !important; }} }}
  </style>
  <g clip-path="url(#cl_{slug})">
    <rect width="1200" height="186" fill="url(#fr_{slug})" />
  </g>
  <g clip-path="url(#cli_{slug})">
    <rect width="1200" height="186" fill="url(#pat_{slug})" />
    <rect class="sweep" x="0" y="0" width="220" height="186" fill="url(#sw_{slug})" />
    <rect x="0" y="0" width="5" height="186" fill="#ff1e2d" />
    {vents}
    <polygon points="26,18 90,18 98,28 90,38 26,38" fill="#ff1e2d" />
    <text x="58" y="32" text-anchor="middle" class="code">{code}</text>
    <text x="756" y="33" text-anchor="end" class="meta-r">{escape(lang.upper())}  ·  WIDE MODULE</text>
    <text x="26" y="75" class="title">{name}</text>
    {desc_svg}
    {tags_w}
    <line x1="26" y1="152" x2="756" y2="152" stroke="{PAL['line']}" stroke-dasharray="4 4" stroke-width="1" />
    <circle cx="33" cy="169" r="4.5" fill="{lang_col}" />
    <text x="45" y="173" class="meta-r">{escape(lang)}</text>
    <text x="150" y="173" class="stat">★ {stars}   ⑂ {forks}</text>
    <text x="756" y="173" text-anchor="end" class="cta">{cta}</text>

    <!-- 右侧战术齿轮舱 -->
    <g>
      <line x1="792" y1="16" x2="792" y2="170" stroke="{PAL['line']}" stroke-width="1" stroke-dasharray="4 4" />
      <polygon points="838,136 992,168 1146,136 992,104" fill="none" stroke="#ff1e2d" stroke-opacity="0.22" stroke-width="1" />
      {g_a}
      {g_b}
      {g_m}
      {br1}
      {br2}
      <text x="992" y="175" text-anchor="middle" class="meta-r">HD-2D // CNC GEAR DRIVE</text>
    </g>
    {svg_corner_screws(1200, 186, 22)}
  </g>
  <polygon points="0.5,0.5 1177.5,0.5 1199.5,22.5 1199.5,185.5 22.5,185.5 0.5,163.5" fill="none" stroke="#ff1e2d" stroke-opacity="0.45" stroke-width="1.3" />
</svg>
"""

    # 常规卡右侧暗槽：2 枚低干扰精确咬合 CNC 齿轮（位于文字右侧留白区，绝不穿透正文）
    m = 2.9
    gx, gy, gz, gph = 516.0, 118.0, 20, 0.0
    sx, sy, sph = mesh_child(gx, gy, gz, gph, 12, m, -122.0)
    g_sub = svg_precision_gear(sx, sy, 12, m, 5, "gs", sph, slug, opacity=0.42)
    g_main = svg_precision_gear(gx, gy, 20, m, 6, "gm", gph, slug, coaxial=10, highlight=has_demo, opacity=0.5)
    br = svg_bridge(gx, gy, sx, sy, 3.2)

    top_right = (
        f'<g><rect x="460" y="17" width="98" height="22" rx="2" fill="{PAL["red_soft"]}" stroke="#ff1e2d" stroke-width="1" />'
        f'<circle cx="472" cy="28" r="2.8" fill="#ff1e2d" class="dot" />'
        f'<text x="514" y="32" text-anchor="middle" class="live">{"PORTAL" if is_hub else "LIVE DEMO"}</text></g>'
        if has_demo
        else f'<text x="558" y="32" text-anchor="end" class="meta-r">{escape(lang.upper())}</text>'
    )
    tags_svg = render_tags(card.get("tags", []), 26, 134)
    stats_svg = (
        '<text x="128" y="186" class="stat">CNC GEARS · CTRL+K</text>'
        if is_hub
        else f'<text x="128" y="186" class="stat">★ {stars}   ⑂ {forks}</text>'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 584 204" width="584" height="204" role="img" aria-label="{name}">
  <defs>
    {common_gear_defs(slug)}
    <pattern id="pat_{slug}" width="12" height="12" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">
      <rect width="12" height="12" fill="{PAL['bg']}" />
      <rect width="2.5" height="12" fill="#13161f" />
    </pattern>
    <linearGradient id="fr_{slug}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{PAL['frame_a']}" />
      <stop offset="50%" stop-color="{PAL['frame_b']}" />
      <stop offset="100%" stop-color="{PAL['frame_c']}" />
    </linearGradient>
    <linearGradient id="sw_{slug}" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#ff1e2d" stop-opacity="0" />
      <stop offset="50%" stop-color="#ff1e2d" stop-opacity="{PAL['sweep_op']}" />
      <stop offset="100%" stop-color="#ff1e2d" stop-opacity="0" />
    </linearGradient>
    <clipPath id="cl_{slug}">
      <polygon points="0,0 564,0 584,20 584,204 20,204 0,184" />
    </clipPath>
    <clipPath id="cli_{slug}">
      <polygon points="3,3 562,3 581,22 581,201 22,201 3,182" />
    </clipPath>
  </defs>
  <style>
    .code {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12.5px; font-weight: 800; fill: #fff; letter-spacing: 0.6px; }}
    .live {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 11.5px; font-weight: 800; fill: #ff8a93; letter-spacing: 0.4px; }}
    .meta-r {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12.5px; font-weight: 600; fill: {PAL['muted']}; letter-spacing: 0.7px; }}
    .title {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 23px; font-weight: 800; fill: {PAL['ink']}; }}
    .desc {{ font-family: "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif; font-size: 14.5px; fill: {PAL['muted']}; }}
    .tag {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 12px; font-weight: 600; fill: {PAL['tag_fg']}; }}
    .stat {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13px; font-weight: 700; fill: {PAL['ink']}; }}
    .cta {{ font-family: "Cascadia Mono", Consolas, ui-monospace, monospace; font-size: 13px; font-weight: 700; fill: {PAL['red_hi']}; letter-spacing: 0.6px; }}
    .sweep {{ animation: mv 8.5s ease-in-out {delay:.1f}s infinite; }}
    .dot {{ animation: blink 1.6s ease-in-out infinite; }}
    .gm {{ animation: cw 24s linear infinite; }}
    .gs {{ animation: ccw {24.0 * 12.0 / 20.0:.3f}s linear infinite; }}
    @keyframes mv {{ 0% {{ transform: translateX(-200px); }} 100% {{ transform: translateX(660px); }} }}
    @keyframes blink {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    @keyframes cw {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
    @keyframes ccw {{ from {{ transform: rotate(360deg); }} to {{ transform: rotate(0deg); }} }}
    @media (prefers-reduced-motion: reduce) {{ .sweep, .dot, .gm, .gs {{ animation: none !important; }} }}
  </style>
  <g clip-path="url(#cl_{slug})">
    <rect width="584" height="204" fill="url(#fr_{slug})" />
  </g>
  <g clip-path="url(#cli_{slug})">
    <rect width="584" height="204" fill="url(#pat_{slug})" />
    {g_sub}
    {g_main}
    <g opacity="0.45">{br}</g>
    <rect class="sweep" x="0" y="0" width="160" height="204" fill="url(#sw_{slug})" />
    <rect x="0" y="0" width="4" height="204" fill="#ff1e2d" />
    {vents}
    <polygon points="26,18 90,18 98,28 90,38 26,38" fill="#ff1e2d" />
    <text x="58" y="32" text-anchor="middle" class="code">{code}</text>
    {top_right}
    <text x="26" y="75" class="title">{name}</text>
    {desc_svg}
    {tags_svg}
    <line x1="26" y1="164" x2="558" y2="164" stroke="{PAL['line']}" stroke-dasharray="4 4" stroke-width="1" />
    <circle cx="32" cy="182" r="4.2" fill="{lang_col}" />
    <text x="44" y="186" class="meta-r">{escape(lang)}</text>
    {stats_svg}
    <text x="558" y="186" text-anchor="end" class="cta">{cta}</text>
    {svg_corner_screws(584, 204, 20)}
  </g>
  <polygon points="0.5,0.5 563.5,0.5 583.5,20.5 583.5,203.5 20.5,203.5 0.5,183.5" fill="none" stroke="#ff1e2d" stroke-opacity="{"0.62" if has_demo else "0.42"}" stroke-width="1.3" />
</svg>
"""


def fetch_repo_stats(owner: str, repo: str, token: str | None) -> tuple[int, int] | None:
    url = f"https://api.github.com/repos/{owner}/{repo}"
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "yeyunbingyang-cnc-card-gen"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return int(data.get("stargazers_count", 0)), int(data.get("forks_count", 0))
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, json.JSONDecodeError, ValueError, OSError) as exc:
        print(f"提示：拉取 {owner}/{repo} 统计失败，保留默认值：{exc}", file=sys.stderr)
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="生成纯红黑 CNC 精密齿轮重装 Profile README SVG 资产")
    parser.add_argument("--config", type=Path, default=Path("profile.config.json"))
    parser.add_argument("--out-dir", type=Path, default=Path("assets"))
    parser.add_argument("--offline", action="store_true", help="离线模式，不请求 GitHub API")
    parser.add_argument("--mock-stats", type=Path, help="离线测试用 stats JSON（{repo: {stars, forks}}）")
    args = parser.parse_args()

    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    owner = cfg["owner"]
    sec_dir = args.out_dir / "sections"
    card_dir = args.out_dir / "cards"
    args.out_dir.mkdir(parents=True, exist_ok=True)
    sec_dir.mkdir(parents=True, exist_ok=True)
    card_dir.mkdir(parents=True, exist_ok=True)

    mock_data = json.loads(args.mock_stats.read_text(encoding="utf-8")) if args.mock_stats else None
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    (args.out_dir / "banner.svg").write_text(render_banner_svg(), encoding="utf-8", newline="\n")
    (args.out_dir / "pages-cta.svg").write_text(render_pages_cta_svg(), encoding="utf-8", newline="\n")

    for sec in cfg["sections"]:
        (sec_dir / f"{sec['id']}.svg").write_text(render_section_svg(sec), encoding="utf-8", newline="\n")

    for card in cfg["cards"]:
        repo = card.get("repo", "")
        if repo:
            if mock_data and repo in mock_data:
                card["stars"] = int(mock_data[repo].get("stars", card.get("stars", 0)))
                card["forks"] = int(mock_data[repo].get("forks", card.get("forks", 0)))
            elif not args.offline:
                res = fetch_repo_stats(owner, repo, token)
                if res is not None:
                    card["stars"], card["forks"] = res
        (card_dir / f"{card['slug']}.svg").write_text(render_card_svg(card), encoding="utf-8", newline="\n")

    total = 2 + len(cfg["sections"]) + len(cfg["cards"])
    print(f"已生成 {total} 个纯红黑 CNC 精密齿轮 SVG 资产（输出目录：{args.out_dir}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
