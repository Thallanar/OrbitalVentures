"""Medidas da plataforma de lançamento nos níveis 1 e 3, em metros. O nível 2 é a plataforma do Kestrel 9, que já existia, e
continua em launchpad_params.py.

Fonte única para os geradores (launchpad_n1.py e launchpad_n3.py) e para a verificação na Unreal (import_to_unreal.py). Regras em
docs/Arte/ContratoDeModelagem.md, seção Plataforma de lançamento.

Os três níveis têm o mesmo pivô e os mesmos eixos: a origem é o plano de saída dos bocais, no eixo do foguete; o lado de serviço
(o mastro ou a torre) fica em −X, e o pátio, em z = 0,15 m. Os foguetes de projeto são os do galpão de integração (hangar_params.py).
"""

from types import SimpleNamespace

import hangar_params as H
import layout
from launchpad_params import DECK_Z

D = DECK_Z
N1_ASSET, N3_ASSET = "SM_LaunchPad_N1", "SM_LaunchPad_N3"

# --- Nível 1: o improvisado, para lançadores de uns 20 m ------------------------------------------------------------------------------
N1 = SimpleNamespace(
    rocket=H.SMALL, clear=H.SMALL.radius + 0.02,
    foot=(-26.0, 24.0, -21.0, 21.0), skirt=6.0,
    pit_x=-1.8, pit_half=1.6, pit_r=2.6, trench_end=15.0,          # o defletor raso, num rasgo do pátio
    table_half=2.2, table_top=1.05, hole=0.85, rest=1.20, engines=0.58,
    hinge=(-2.9, 0.0, 1.25),                                        # o eixo em que o mastro deita para −X
    mast_h=18.5, mast_x=(0.25, 1.55), mast_w=1.30, jaws=(8.0, 15.0), cradle_x=-18.0,
)
N1.floor = D - N1.pit_r
N1.plume = D - (N1.pit_r ** 2 - (N1.pit_x + N1.pit_r) ** 2) ** 0.5  # onde o eixo do foguete encontra o defletor
N1.masts = ((-12.0, -18.6, 32.0), (9.0, 18.6, 32.0))                # para-raios estaiados: x, y, topo
N1.cameras = {"Camera_Deck_A": (19.0, 5.5, D + 2.2), "Camera_Deck_B": (19.0, -5.5, D + 2.2),
              "Camera_Table": (1.75, 1.75, N1.table_top + 0.45), "Camera_Tower": (-11.4, -18.6, 20.0)}
N1.sockets = {"Vehicle": (0.0, 0.0, 0.0), "Mast": N1.hinge, "Plume": (0.0, 0.0, N1.plume), "Trench_Exit": (N1.trench_end, 0.0, D),
              "Logo_Conteiner": (13.0, 10.2, D + 1.5), **N1.cameras}
N1.pieces = {"SM_LaunchPad_N1_Mast": "Mast"}
N1.solids = {"Mesa": (1, 1, -2.4, 2.4, -2.4, 2.4), "MastroDeitado": (1, 1, -22.0, -2.4, -1.6, 1.6), "Vala": (1, 1, 2.4, 15.0, -2.2, 2.2),
             "Carreta": (1, 1, -25.4, -3.0, 8.6, 14.4), "Querosene": (1, 1, 3.0, 19.0, -14.0, -9.0), "Instrumentos": (1, 1, 9.4, 21.0, 10.4, 17.4),
             "Gases": (1, 1, -8.6, -3.4, -14.2, -10.8), "Agua": (1, 1, -21.0, -12.0, -13.0, -5.4)}
N1.top = 32.0

# --- Nível 3: o de ponta, para os pesados de três núcleos e 110 m ------------------------------------------------------------------------
N3 = SimpleNamespace(
    rocket=H.HEAVY, clear=H.HEAVY.radius + 0.35, core_length=62.0, stage2_top=86.0,
    foot=(-70.0, 62.0, -82.0, 82.0), skirt=20.0,
    pit_half=8.0, apex=-5.5, pit_floor=-14.0, pit_curve=15.0, trench_end=66.0,      # a cunha divide o jato para +Y e −Y
    table=(13.0, 14.0), table_top=2.6, hole=3.9, rest=3.0, engines=2.75,
    tower_x=-24.0, tower_half=(7.0, 8.4), tower_top=128.0, tower_step=6.0,
    hinge_x=-15.5, arms={"Arm_S2": 78.0, "Arm_Fairing": 94.0}, crew_z=101.0, crane_z=139.0,
    water=(34.0, 42.0), water_top=72.0,
)
N3.arm_length = -N3.hinge_x - N3.clear - 0.05
N3.masts = ((-62.0, -56.0, 165.0), (-62.0, 56.0, 165.0), (54.0, -68.0, 165.0), (54.0, 68.0, 165.0))
N3.cameras = {"Camera_Deck_A": (30.0, 22.0, D + 2.6), "Camera_Deck_B": (30.0, -22.0, D + 2.6),
              "Camera_Table": (11.6, 12.6, N3.table_top + 0.6), "Camera_Tower": (-16.6, 5.4, 124.0)}
N3.sockets = {"Vehicle": (0.0, 0.0, 0.0), **{k: (N3.hinge_x, 0.0, z) for k, z in N3.arms.items()}, "Arm_Crew": (N3.hinge_x, 0.0, N3.crew_z),
              "Crane": (N3.tower_x, 0.0, N3.crane_z), "Plume": (0.0, 0.0, N3.apex), "Trench_Exit": (0.0, N3.trench_end, D),
              "Trench_Exit_B": (0.0, -N3.trench_end, D), "Logo_Torre": (N3.tower_x, N3.tower_half[1] + 0.3, 119.0),
              "Logo_Agua": (N3.water[0], N3.water[1] + 11.3, 62.0), **N3.cameras}
N3.pieces = {"SM_LaunchPad_N3_Arm": "Arm_S2", "SM_LaunchPad_N3_CrewArm": "Arm_Crew", "SM_LaunchPad_N3_Crane": "Crane"}
N3.solids = {"Mesa": (3, 3, -13.0, 13.0, -14.0, 14.0), "ValaSul": (3, 3, -9.2, 9.2, 14.0, 66.0), "ValaNorte": (3, 3, -9.2, 9.2, -66.0, -14.0),
             "Torre": (3, 3, -38.0, -15.5, -13.0, 13.0), "Trilhos": (3, 3, 13.0, 62.0, -7.2, 7.2), "CaixaDagua": (3, 3, 26.0, 42.0, 34.0, 50.0),
             "Bacia": (3, 3, 20.0, 48.0, -60.0, -34.0), "EsferaSul": (3, 3, -63.0, -45.0, 25.0, 43.0), "EsferaNorte": (3, 3, -63.0, -45.0, -43.0, -25.0),
             "Valvulas": (3, 3, -54.0, -41.0, -8.0, 8.0), "Ponte": (3, 3, -70.0, -54.0, -3.0, 3.0), "Energia": (3, 3, -50.0, -30.0, 56.0, 74.0),
             "Abrigo": (3, 3, -52.0, -34.0, -81.0, -67.0)}
N3.top = 165.0


def check():
    for n, level in ((N1, 1), (N3, 3)):
        layout.check(f"launchpad N{level}", n.solids, {level: n.foot}, lambda _, n=n: n.masts)
        if n.hole < n.engines + 0.2:
            raise ValueError(f"launchpad N{level}: furo da mesa estreito para os bocais")
        if not n.table_top < n.rest:
            raise ValueError(f"launchpad N{level}: mesa acima do apoio do foguete")
    if N1.hinge[2] + N1.mast_h > N1.rocket.length + 1.0 or N1.hinge[0] - N1.mast_h < N1.foot[0] + 3.0:
        raise ValueError("launchpad N1: mastro comprido demais")
    if N3.tower_top < N3.rocket.length + 10.0:
        raise ValueError("launchpad N3: torre baixa para o foguete")
    if not N3.core_length + 4 < N3.arms["Arm_S2"] < N3.stage2_top < N3.arms["Arm_Fairing"]:
        raise ValueError("launchpad N3: braço fora do estágio dele")


check()
