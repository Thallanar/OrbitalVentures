# Identidade visual

A identidade visual do Orbital Ventures, feita pelo dono do projeto com o ChatGPT em dezembro de 2026. A cena recebeu dois ajustes por script (`Tools/Art/build_intro.py`): os arcos passaram a ser os atuais da estação de rastreamento, com os satélites em lados opostos, e o giro virou um ciclo de 60 s que fecha. A cena e o vídeo originais ficam no histórico do git. O que a Unreal usa é preparado a partir daqui por `Tools/Art/identity.sh`.

| Arquivo | O que é |
|---|---|
| `OrbitalVentures_Hologram.blend` | A cena do vídeo de abertura (Blender 5.2, Cycles, 1280 × 720, 24 quadros por segundo, 1440 quadros). O globo de pixels e as três órbitas são os modelos do globo de luz da estação de rastreamento (`SM_TrackingStation_Globe` e `_Orbit_A/B/C`), com materiais de holograma; atrás deles, um plano com a imagem do fundo, embutida no arquivo |
| `OrbitalVentures_Fundo.png` | A imagem do fundo, tirada do `.blend`: o céu estrelado com o nome do jogo, 1672 × 941 |

O vídeo pronto, um ciclo de 60 s que emenda quando se repete, está em `Content/Movies/OrbitalVentures_Intro.mp4`, a pasta que a Unreal usa para os vídeos de abertura.

## As cores e o movimento

Estão em `Tools/Art/identity_params.py`, lidos da cena:

- **Oceano:** uma rampa de cor sobre a borda do globo, do azul-noite no centro ao ciano na borda, com intensidade 1,65.
- **Continentes:** pixels azul-claro, intensidade 2,3.
- **Órbitas:** a A em âmbar (intensidade 2,7); a B e a C em ciano (3,0).
- **Inclinação das órbitas:** a mesma da estação: A 28° (nó 10°), B 63° (nó 80°), C 97° (nó 150°).
- **Giro, em torno do eixo de cada peça:** globo −6°/s, órbita A −30°/s, B −24°/s e C −18°/s (negativo é horário, visto de cima): em 60 s, 1, 5, 4 e 3 voltas.

Mudar a identidade é mudar a cena e esses números, e rodar `Tools/Art/intro.sh` (o vídeo) e `Tools/Art/identity.sh` (a Unreal) de novo.
