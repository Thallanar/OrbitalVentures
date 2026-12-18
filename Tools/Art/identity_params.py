"""A identidade visual do jogo: as cores e o movimento do globo do logotipo, lidos da cena original (Art/Identidade/OrbitalVentures_Hologram.blend).

Fonte única para a importação (import_identity.py) e para o código que um dia montar o globo no jogo. Regras em docs/Arte/ContratoDeModelagem.md, seção
Identidade visual.
"""

VIDEO = "Movies/OrbitalVentures_Intro.mp4"          # relativo a Content/: a pasta que a Unreal usa para os vídeos de abertura
VIDEO_SECONDS, VIDEO_SIZE, VIDEO_FPS = 60.0, (1280, 720), 24
BACKDROP = "OrbitalVentures_Fundo.png"              # o céu com o nome do jogo, 1672 × 941, em Art/Identidade/
FOLDER = "/Game/Identity"

# Os meshes são os do globo de luz da estação de rastreamento (tracking_params.py), com os materiais de holograma no lugar dos de tela.
GLOBE_MESH = "/Game/Buildings/TrackingStation/SM_TrackingStation_Globe"
ORBIT_MESHES = {"A": "/Game/Buildings/TrackingStation/SM_TrackingStation_Orbit_A",
                "B": "/Game/Buildings/TrackingStation/SM_TrackingStation_Orbit_B",
                "C": "/Game/Buildings/TrackingStation/SM_TrackingStation_Orbit_C"}

# Material de cada slot do globo e de cada órbita: o nome da instância e a cor da emissão (linear) com a intensidade, como no Blender.
GLOW = {"MI_OV_Pixel": ((0.46, 0.78, 1.0), 2.3),         # os pixels dos continentes (slot ScreenLine do globo)
        "MI_OV_OrbitAmber": ((1.0, 0.19, 0.026), 2.7),   # a órbita A
        "MI_OV_OrbitCyan": ((0.04, 0.48, 1.0), 3.0)}     # as órbitas B e C
# O oceano: a cor sai de uma rampa sobre a borda do globo (1 − |normal · vista|), do azul-noite no centro ao ciano na borda.
OCEAN_RAMP = ((0.0, (0.001, 0.006, 0.03)), (0.4, (0.001, 0.016, 0.076)), (0.72, (0.004, 0.056, 0.22)), (0.93, (0.008, 0.26, 0.78)), (1.0, (0.08, 0.65, 1.0)))
OCEAN_STRENGTH = 1.65
SLOTS = {"Globe": {"Screen": "MI_OV_Ocean", "ScreenLine": "MI_OV_Pixel"}, "A": "MI_OV_OrbitAmber", "B": "MI_OV_OrbitCyan", "C": "MI_OV_OrbitCyan"}

# Cada órbita é um arco plano; a inclinação e o nó (em graus) são os da estação, em tracking_params.ORBITS: a peça vai num pivô girado
# Rz(nó) · Rx(inclinação), no centro do globo, e gira em torno do próprio Z. Na cena do Blender, com o Y espelhado, os dois ângulos têm o sinal trocado.
TILT = {"A": (28.0, 10.0), "B": (63.0, 80.0), "C": (97.0, 150.0)}

# O movimento, em graus por segundo em torno do Z de cada peça (negativo: horário, visto de cima). O mesmo do globo da estação de rastreamento (veja o
# pedido "o globo de luz girando" no contrato): uma volta do globo por minuto e 12, 15 e 20 s por volta nos arcos. Em CYCLE segundos, todos dão um número
# inteiro de voltas (1, 5, 4 e 3), e o último quadro do vídeo emenda no primeiro.
CYCLE = 60.0
SPIN = {"Globe": -6.0, "A": -30.0, "B": -24.0, "C": -18.0}
