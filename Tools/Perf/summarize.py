#!/usr/bin/env python3
"""Resume uma medida do Tools/Perf/measure.sh: uma tabela por fase do voo e outra por câmera.

Uso: Tools/Perf/summarize.py Saved/Perf/<nome> [--warmup 30]

Os primeiros segundos (--warmup) ficam numa linha à parte, "carregando": é quando o terreno e os shaders carregam, e
eles não dizem nada sobre o jogo rodando. A memória de vídeo e o uso da GPU vêm do nvidia-smi, juntados pela hora.
"""
import argparse
import bisect
import csv
import os
import sys
import time
from datetime import datetime

PHASE_ORDER = ["carregando", "plataforma", "decolagem", "subida", "separacao", "estagio2", "orbita"]
HITCH_MS = 50.0  # um quadro acima disso é um engasgo visível


def percentile(values, fraction):
    if not values:
        return float("nan")
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def mean(values):
    return sum(values) / len(values) if values else float("nan")


def read_gpu(path):
    """As linhas do nvidia-smi, com a hora local convertida para Unix."""
    samples = []
    if not os.path.exists(path):
        return samples
    with open(path) as handle:
        for row in csv.reader(handle):
            if len(row) < 6:
                continue
            try:
                stamp = datetime.strptime(row[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
                unix = time.mktime(stamp.timetuple()) + stamp.microsecond / 1e6
                samples.append((unix, float(row[1]), float(row[2]), float(row[3]), float(row[4]), float(row[5])))
            except ValueError:
                continue
    return samples


def attach_gpu(rows, gpu):
    """Cada amostra do nvidia-smi vai para o quadro mais próximo na hora, e herda a fase e a câmera dele."""
    times = [r["unix_time"] for r in rows]
    for sample in gpu:
        index = bisect.bisect_left(times, sample[0])
        if index == len(times) or (index > 0 and sample[0] - times[index - 1] < times[index] - sample[0]):
            index -= 1
        if 0 <= index < len(rows) and abs(times[index] - sample[0]) < 1.0:
            rows[index].setdefault("gpu_samples", []).append(sample)


def summarize(rows, key):
    groups = {}
    for row in rows:
        groups.setdefault(row[key], []).append(row)
    lines = []
    for name, group in groups.items():
        frames = [r["frame_ms"] for r in group]
        gpu_rows = [g for r in group for g in r.get("gpu_samples", [])]
        lines.append({
            "name": name,
            "seconds": sum(frames) / 1000.0,
            "fps": 1000.0 * len(frames) / sum(frames) if sum(frames) > 0 else float("nan"),
            "p95": percentile(frames, 0.95),
            "p99": percentile(frames, 0.99),
            "hitches": sum(1 for f in frames if f > HITCH_MS),
            "game": mean([r["game_ms"] for r in group]),
            "render": mean([r["render_ms"] for r in group]),
            "rhi": mean([r["rhi_ms"] for r in group]),
            "gpu": mean([r["gpu_ms"] for r in group]),
            "vram": max((g[1] for g in gpu_rows), default=float("nan")),
            "util": mean([g[2] for g in gpu_rows]),
        })
    return lines


def table(title, lines, order=None):
    if order:
        lines.sort(key=lambda line: order.index(line["name"]) if line["name"] in order else len(order))
    else:
        lines.sort(key=lambda line: -line["seconds"])
    out = [f"### {title}", "",
           "| | tempo (s) | quadros/s | p95 (ms) | p99 (ms) | engasgos >50 ms | jogo (ms) | render (ms) | RHI (ms) | GPU (ms) | VRAM máx (MiB) | uso da GPU (%) |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for l in lines:
        out.append(f"| {l['name']} | {l['seconds']:.0f} | {l['fps']:.0f} | {l['p95']:.1f} | {l['p99']:.1f} | {l['hitches']} | "
                   f"{l['game']:.1f} | {l['render']:.1f} | {l['rhi']:.1f} | {l['gpu']:.1f} | {l['vram']:.0f} | {l['util']:.0f} |")
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("base", help="Saved/Perf/<nome>, sem extensão")
    parser.add_argument("--warmup", type=float, default=30.0, help="segundos iniciais tratados como carregamento")
    args = parser.parse_args()

    rows = []
    with open(args.base + ".csv") as handle:
        for row in csv.DictReader(handle):
            for field in ("unix_time", "real_time", "flight_time", "warp", "frame_ms", "game_ms", "render_ms", "rhi_ms", "gpu_ms"):
                row[field] = float(row[field])
            rows.append(row)
    if not rows:
        sys.exit("Registro vazio.")
    first = rows[0]["real_time"]
    for row in rows:
        if row["real_time"] - first < args.warmup:
            row["phase"] = "carregando"
    gpu = read_gpu(args.base + "_gpu.csv")
    attach_gpu(rows, gpu)

    res = f"{rows[-1]['res_x']}×{rows[-1]['res_y']}"
    total = sum(r["frame_ms"] for r in rows) / 1000.0
    print(f"## {os.path.basename(args.base)}: {res}, {len(rows)} quadros em {total:.0f} s, "
          f"memória de vídeo máxima {max((g[1] for g in gpu), default=float('nan')):.0f} MiB\n")
    print(table("Por fase do voo", summarize(rows, "phase"), PHASE_ORDER))
    print()
    steady = [r for r in rows if r["phase"] != "carregando"]
    print(table("Por câmera (sem o carregamento)", summarize(steady, "camera")))


if __name__ == "__main__":
    main()
