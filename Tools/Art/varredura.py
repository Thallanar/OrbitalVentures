"""Passa a conferência de encaixe e a lista de cruzamentos (encaixe.py) em todas as peças de um gerador, sem exportar nada.

    blender -b --factory-startup -P Tools/Art/varredura.py -- kestrel9 [saida.txt] [menor_parte_em_m]

O nome é o do gerador, sem o "build_". O arquivo de saída (padrão: Intermediate/Art/varredura/<nome>.txt) tem quatro tipos de linha:
    PECA;<asset>;<faces>;<grupos soltos>;<tipos de cruzamento>
    SOLTO;<asset>;<material>;<tamanho>;<lugar>         um grupo de partes no ar, a mais de 2 cm do corpo
    PONTA;<asset>: ...                                 a ponta de um cabo ou cano que não chega a nada
    CRUZA;<asset>;<parte>;<parte>;<vezes>;<lugares>    duas partes que se cruzam: pode ser um encaixe certo, e quem modela confere
"""

import runpy
import sys
from pathlib import Path

ART = Path(__file__).resolve().parent
args = sys.argv[sys.argv.index("--") + 1:]
name = args[0]
out = Path(args[1]) if len(args) > 1 else ART.parents[1] / "Intermediate" / "Art" / "varredura" / f"{name}.txt"
small = float(args[2]) if len(args) > 2 else 0.05
sys.path.insert(0, str(ART))
sys.argv = [f"build_{name}.py", "--", "--no-export"]
import artlib  # noqa: E402
import encaixe  # noqa: E402

out.parent.mkdir(parents=True, exist_ok=True)
seen = set()
build = artlib.Part.build
with out.open("w") as f:
    def checked(self, *a, **k):
        if self.name.startswith("SM_") and self.name not in seen:
            seen.add(self.name)
            loose, cross = encaixe.floating(self), encaixe.crossings(self, small)
            f.write(f"PECA;{self.name};{len(self.bm.faces)};{len(loose)};{len(cross)}\n")
            f.writelines(f"SOLTO;{self.name};{slot};{100 * s:.1f} cm;({c.x:.3f}, {c.y:.3f}, {c.z:.3f})\n" for c, s, slot in loose)
            ends = encaixe.loose_ends(self)
            f.writelines(f"PONTA;{line}\n" for line in ends)
            f.writelines(line + "\n" for line in cross)
            f.flush()
            print(f"varredura: {self.name}: {len(loose)} grupos soltos, {len(ends)} pontas soltas, {len(cross)} tipos de cruzamento")
        return build(self, *a, **k)
    artlib.Part.build = checked
    runpy.run_path(str(ART / f"build_{name}.py"), run_name="__main__")
print("varredura:", out)
