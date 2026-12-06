#!/usr/bin/env python3
"""Lê os perfis do ProfileGPU num log da Unreal e mostra as etapas mais caras de cada um.

Uso: Tools/Perf/gpu_profile.py Saved/Perf/<nome>.log [--min-ms 0.3] [--depth 6]

Cada "ProfileGPU" (pedido, por exemplo, com -ConsoleAt) gera uma árvore por pipeline da GPU (gráfico e cálculo). O
tempo inclusivo de cada etapa soma as etapas de dentro. O script mostra as que passam de --min-ms, com a indentação
da árvore, até a profundidade --depth.
"""
import argparse
import re

TIME = re.compile(r"([0-9.]+) ms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("log")
    parser.add_argument("--min-ms", type=float, default=0.3)
    parser.add_argument("--depth", type=int, default=6)
    args = parser.parse_args()

    section = None
    with open(args.log, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if "Comando em" in line and "ProfileGPU" in line:
                print("\n## " + line.split("Display: ", 1)[-1].strip())
            match = re.search(r"LogRHI: Display: (\w+ pipeline \d+ - GPU \d+)", line)
            if match:
                section = match.group(1)
                print(f"\n### {section}")
                continue
            if "LogRHI: Display:" not in line or line.count("┃") < 3:
                continue
            columns = line.rstrip("\n").split("┃")
            inclusive = TIME.search(columns[2])
            if not inclusive:
                continue
            name = columns[3].rstrip()
            depth = (len(name) - len(name.lstrip(" "))) // 3
            if float(inclusive.group(1)) >= args.min_ms and depth <= args.depth:
                print(f"{float(inclusive.group(1)):7.3f} ms  {name}")


if __name__ == "__main__":
    main()
