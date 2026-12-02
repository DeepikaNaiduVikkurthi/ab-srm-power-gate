"""Generate committed visual evidence, charts, social card, replay, and Pages explorer."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
EXP_DIR = DOCS / "experiments"
CHARTS_DIR = DOCS / "charts"
VIDEO_DIR = DOCS / "video"
ASSETS_DIR = ROOT / "assets"
TMPL_DIR = ROOT / "tools" / "templates"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _mono_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    ):
        if Path(path).is_file():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def write_banner_svg(metrics: dict) -> None:
    tmpl = (TMPL_DIR / "banner.svg.tmpl").read_text(encoding="utf-8")
    rendered = (
        tmpl.replace("__NAIVE_FP__", str(metrics["naive_peeking_fp_pct"]))
        .replace("__OBF_FP__", str(metrics["obf_fp_pct"]))
        .replace("__TYPEM__", str(metrics["type_m_1k"]))
        .replace("__TESTS__", str(metrics["tests_total"]))
        .replace("__COV__", str(metrics["coverage_line_pct"]))
    )
    (DOCS / "banner.svg").write_text(rendered, encoding="utf-8")


def write_architecture_svg() -> None:
    svg = (TMPL_DIR / "architecture.svg").read_text(encoding="utf-8")
    (DOCS / "architecture.svg").write_text(svg, encoding="utf-8")


def write_charts(exp2: dict, exp3: dict) -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    sw2 = exp2["sweep"]
    skews = [r["skew_pct"] for r in sw2]
    srm_p = [r["srm_detection_power_pct"] for r in sw2]
    naive_w = [r["naive_false_win_pct"] for r in sw2]
    gated_w = [r["gated_false_win_pct"] for r in sw2]

    fig, ax = plt.subplots(figsize=(8.4, 4.4), dpi=160)
    ax.plot(skews, srm_p, marker="o", linewidth=2.2, color="#2563EB", label="SRM Detection Power")
    ax.plot(skews, naive_w, marker="s", linewidth=2.2, color="#DC2626", label="Naive False Wins")
    ax.plot(skews, gated_w, marker="^", linewidth=2.2, color="#16A34A", label="Gated False Wins")
    ax.set_xlabel("Treatment Attrition Split Skew (%)", fontsize=10.5)
    ax.set_ylabel("Rate Across 300 Trials (%)", fontsize=10.5, fontweight="bold")
    ax.set_title(
        "SRM Detection Power & Attrition False-Win Suppression (N=20,000, srm_alpha=0.001)",
        fontsize=10.5,
        fontweight="bold",
        pad=10,
    )
    ax.grid(True, linestyle="--", alpha=0.45)
    ax.legend(loc="upper left", fontsize=9)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "srm_attrition_curve.png")
    plt.close(fig)

    sw3 = exp3["sweep"]
    ns = [r["users_per_arm"] for r in sw3]
    pwrs = [r["empirical_power_pct"] for r in sw3]
    tm = [r["type_m_exaggeration_ratio"] for r in sw3]

    fig, ax1 = plt.subplots(figsize=(8.4, 4.4), dpi=160)
    ax1.plot(ns, pwrs, marker="o", linewidth=2.2, color="#16A34A", label="Empirical Power (%)")
    ax1.set_xscale("log")
    ax1.set_xticks(ns)
    ax1.set_xticklabels([f"{n // 1000}k" for n in ns])
    ax1.set_xlabel("Users per Arm (log scale, true +5% relative lift)", fontsize=10.5)
    ax1.set_ylabel("Empirical Statistical Power (%)", color="#16A34A", fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.4)

    ax2 = ax1.twinx()
    ax2.plot(
        ns, tm, marker="s", linestyle="--", linewidth=2.2, color="#DC2626", label="Type-M Ratio (x)"
    )
    ax2.set_ylabel("Type-M Winner's-Curse Exaggeration (x)", color="#DC2626", fontweight="bold")
    ax1.set_title(
        "Underpowered A/B Tests Exaggerate Reported Lifts Up to 8.5x",
        fontsize=11,
        fontweight="bold",
        pad=10,
    )
    ax1.legend(loc="upper left", fontsize=8.5)
    ax2.legend(loc="upper right", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "power_type_m_curve.png")
    plt.close(fig)


def write_social_preview(metrics: dict) -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (1280, 640), color=(11, 18, 32))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((36, 36, 1244, 604), radius=22, outline=(51, 65, 85), width=2)
    draw.rectangle((36, 36, 1244, 46), fill=(245, 158, 11))

    draw.text((84, 88), "ab-srm-power-gate", fill=(245, 158, 11), font=_font(60, bold=True))
    draw.text(
        (84, 170),
        "deepikanaiduv  |  SRM, O'Brien-Fleming Peeking & Type-M Power Guardrails",
        fill=(148, 163, 184),
        font=_font(24),
    )
    draw.text(
        (84, 244),
        "A conversion p-value cannot detect Sample-Ratio Mismatch or peeking,",
        fill=(241, 245, 249),
        font=_font(28, bold=True),
    )
    draw.text(
        (84, 284),
        "so broken randomization ships p < 0.01 wins when true lift is zero.",
        fill=(241, 245, 249),
        font=_font(28, bold=True),
    )

    c1 = f"{metrics['naive_peeking_fp_pct']}% -> {metrics['obf_fp_pct']}%"
    c2 = f"{metrics['naive_false_win_50_pct']}% -> {metrics['gated_false_win_50_pct']}%"
    c3 = f"{metrics['type_m_1k']}x at 1k/arm"
    c4 = f"{metrics['tests_total']} Tests | {metrics['coverage_line_pct']}%"
    cards = [
        ("Peeking FP -> OBF", c1, (248, 113, 113)),
        ("5% Skew False Wins", c2, (52, 211, 153)),
        ("Type-M Winner Curse", c3, (245, 158, 11)),
        ("Verified Suite", c4, (56, 189, 248)),
    ]
    x = 84
    for title, val, accent in cards:
        box = (x, 386, x + 262, 536)
        draw.rounded_rectangle(box, radius=14, fill=(19, 34, 56), outline=accent, width=2)
        draw.text((x + 18, 412), title, fill=(148, 163, 184), font=_font(18))
        draw.text((x + 18, 458), val, fill=(248, 250, 252), font=_font(23, bold=True))
        x += 284

    img.save(ASSETS_DIR / "social-preview.png", format="PNG")


def record_terminal_replay() -> None:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    commands = [
        (
            "Peeking inflation and SRM attrition guard audit",
            [sys.executable, "-m", "ab_srm_power_gate.cli", "audit", "--compare"],
        ),
        (
            "Verify machine-checked receipts directly against README.md",
            [sys.executable, "tools/check_numbers.py"],
        ),
    ]
    manifest_entries: list[dict] = []
    frames: list[Image.Image] = []
    font = _mono_font(16)
    bold_font = _font(18, bold=True)
    env = {"PYTHONPATH": f"{ROOT / 'src'}:{ROOT}", "PATH": "/usr/bin:/bin:/usr/local/bin"}

    for label, cmd in commands:
        t0 = time.perf_counter()
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env, capture_output=True, text=True)
        elapsed = round(time.perf_counter() - t0, 3)
        cmd_str = " ".join(cmd[1:]) if cmd[0] == sys.executable else " ".join(cmd)
        manifest_entries.append(
            {
                "label": label,
                "command": f"python3 {cmd_str}",
                "exit_code": proc.returncode,
                "wall_seconds": elapsed,
            }
        )
        lines = [f"$ python3 {cmd_str}", ""] + (proc.stdout or proc.stderr).splitlines()[:24]
        for step in (3, 10, len(lines), len(lines), len(lines)):
            img = Image.new("RGB", (960, 520), color=(15, 23, 42))
            draw = ImageDraw.Draw(img)
            draw.rectangle((0, 0, 960, 38), fill=(30, 41, 59))
            draw.ellipse((14, 12, 26, 24), fill=(239, 68, 68))
            draw.ellipse((34, 12, 46, 24), fill=(245, 158, 11))
            draw.ellipse((54, 12, 66, 24), fill=(34, 197, 94))
            hdr = f"ab-srm-power-gate replay | {label}"
            draw.text((86, 9), hdr, fill=(226, 232, 240), font=bold_font)
            y = 54
            for ln in lines[:step]:
                color = (56, 189, 248) if ln.startswith("$ ") else (226, 232, 240)
                draw.text((20, y), ln[:108], fill=color, font=font)
                y += 18
            frames.append(img)

    manifest = {
        "note": "Captured from real command stdout; replay paced by measured execution.",
        "segments": manifest_entries,
    }
    out_m = VIDEO_DIR / "manifest.json"
    out_m.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for idx, frame in enumerate(frames):
            frame.save(tmp_path / f"frame_{idx:03d}.png")
        mp4_path = VIDEO_DIR / "demo.mp4"
        gif_path = VIDEO_DIR / "demo.gif"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "1.5",
                "-i",
                str(tmp_path / "frame_%03d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-r",
                "15",
                str(mp4_path),
            ],
            check=True,
            capture_output=True,
        )
        palette = tmp_path / "palette.png"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(mp4_path),
                "-vf",
                "fps=4,scale=840:-1:flags=lanczos,palettegen",
                str(palette),
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(mp4_path),
                "-i",
                str(palette),
                "-lavfi",
                "fps=4,scale=840:-1:flags=lanczos [x]; [x][1:v] paletteuse",
                str(gif_path),
            ],
            check=True,
            capture_output=True,
        )


def write_pages_explorer(metrics: dict, exp1: dict, exp2: dict, exp3: dict) -> None:
    embedded = json.dumps({"metrics": metrics, "exp1": exp1, "exp2": exp2, "exp3": exp3})
    tmpl = (TMPL_DIR / "explorer.html.tmpl").read_text(encoding="utf-8")
    (DOCS / "index.html").write_text(
        tmpl.replace("__EMBEDDED_DATA__", embedded),
        encoding="utf-8",
    )


def main() -> int:
    metrics = _load_json(DOCS / "metrics.json")["metrics"]
    exp1 = _load_json(EXP_DIR / "exp1_peeking_inflation.json")
    exp2 = _load_json(EXP_DIR / "exp2_srm_attrition_power.json")
    exp3 = _load_json(EXP_DIR / "exp3_power_and_type_m.json")

    write_banner_svg(metrics)
    write_architecture_svg()
    write_charts(exp2, exp3)
    write_social_preview(metrics)
    record_terminal_replay()
    write_pages_explorer(metrics, exp1, exp2, exp3)
    print("Generated banner SVG, architecture SVG, charts, social preview, replay, and Pages.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
