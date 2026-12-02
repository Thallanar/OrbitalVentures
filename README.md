# Orbital Ventures (nome provisório)

Jogo de gestão de empresa espacial com construção de base estilo RTS, projeto de foguetes e simulação orbital fiel em escala 1:1. Motor: Unreal Engine 5, lógica em C++.

- **Documento de design completo (GDD + arquitetura): [`docs/GDD/index.html`](docs/GDD/index.html)** &mdash; abra no navegador.
- **Roadmap didático, com o que já foi feito e as provas em imagem: [`docs/Roadmap.md`](docs/Roadmap.md)**
- Regras para os modelos 3D: [`docs/Arte/ContratoDeModelagem.md`](docs/Arte/ContratoDeModelagem.md)

## Estrutura

```
OrbitalVentures.uproject
Config/                  configuração do projeto UE
Source/
  OrbitalVentures/       módulo principal do jogo
  OrbitalCore/           mecânica orbital em C++ puro (compila também fora do motor)
  CelestialBodies/       corpos celestes, efemérides, renderização de planetas
  VehicleSim/            simulação de veículo em estágios, guidance, falhas
  RocketDesign/          editor de foguetes
  BaseBuilding/          construção de base (RTS)
  Company/               finanças, contratos, P&D, concorrentes IA
  Missions/              objetivos de missão e campanha
  GameUI/                interface (UMG/CommonUI)
  SaveSystem/            serialização do estado da simulação
Tools/SimTests/          simulação sem o UE: testes e lançamento em linha de comando
docs/GDD/index.html      documento de design (GDD + arquitetura técnica)
docs/Roadmap.md          roadmap didático, com imagens em docs/img/
docs/Arte/               contrato de modelagem
```

## Simulação sem o Unreal: testes e lançamento em linha de comando

O `OrbitalCore` e o `VehicleSim` são C++ puro e compilam fora do motor.

```bash
cmake -S Tools/SimTests -B Tools/SimTests/build -DCMAKE_BUILD_TYPE=Release
cmake --build Tools/SimTests/build
./Tools/SimTests/build/SimTests      # testes automatizados
./Tools/SimTests/build/LaunchSim     # assiste a um lançamento do Kestrel 9 de Alcântara pela telemetria
```

Exemplos do `LaunchSim`:

```bash
./Tools/SimTests/build/LaunchSim --inclination 51.6              # órbita da ISS
./Tools/SimTests/build/LaunchSim --engine-out 60:1:1             # perde 1 motor do 1º estágio em T+60 s
./Tools/SimTests/build/LaunchSim --payload 25                    # perto do limite de carga
./Tools/SimTests/build/LaunchSim --site cabo                      # mesmo voo a partir do Cabo Canaveral
./Tools/SimTests/build/LaunchSim --pitchover 300 --aggressiveness 1   # giro cedo e agressivo demais
./Tools/SimTests/build/LaunchSim --help
```

## Unreal Engine 5.8 no Linux

Usamos a versão pré-compilada para Linux (https://www.unrealengine.com/linux). Ela já traz o compilador (clang) e o .NET; não é preciso instalar nada no sistema.

> ⚠️ A engine extraída ocupa **~77 GB**, e o cache de shaders cresce dezenas de GB. Por padrão, a Unreal guarda esse cache na pasta do usuário: aponte `UE_DDC_PATH` para um disco com espaço.

1. Extraia o zip num caminho **sem espaços** (alguns scripts de build quebram com espaço no caminho).
2. Copie `Tools/local.env.example` para `Tools/local.env` e ajuste `UE_ROOT` e `UE_DDC_PATH`.
3. Use o script do projeto:
   ```bash
   Tools/ue.sh build          # compila o editor com os módulos do projeto
   Tools/ue.sh editor         # abre o editor, com o cache em UE_DDC_PATH
   Tools/ue.sh projectfiles   # gera os arquivos de projeto do VS Code
   ```

O `.uproject` aponta para a UE **5.8**.

### Primeiro voo na Unreal

O projeto abre direto na plataforma de Alcântara, com o Kestrel 9 provisório e a telemetria na tela:

```bash
Tools/ue.sh editor -game
```

Abra o console (tecla à esquerda do `1`) e digite `ov.Launch`. `ov.Warp 10` acelera o tempo 10 vezes. A tecla **C** alterna as câmeras (automática, solo, perseguição e bordo), e `ov.Camera bordo` escolhe uma.

Os consoles de telemetria ficam por cima da imagem: verde é nominal, âmbar é atenção e vermelho é falha. Para conferir o visual sem abrir janela, o jogo salva capturas em `Saved/Screenshots/Voo_T+0065.png` e assim por diante, nos instantes do voo pedidos:

```bash
Tools/ue.sh editor -game -RenderOffScreen -windowed -ResX=1600 -ResY=900 -ForceRes -AutoLaunch -FlightWarp=1 -ScreenshotAt=1,61,158,171,300 -ScreenshotWarmup=25 -QuitAfterScreenshot
```

Com o Cesium ligado, capture em velocidade normal (`-FlightWarp=1`): com o tempo acelerado, a GPU cai depois de uns 150 s de voo (pendência registrada no [roadmap](docs/Roadmap.md)). `-FlightCamera=bordo` fixa uma câmera.

Trechos do voo em vídeo (MP4 em `Saved/Videos/`, gravados quadro a quadro sem janela; precisa de um `ffmpeg` com libx264):

```bash
Tools/record_clip.sh 0-20,150-175     # decolagem e separação
```

O material da pluma dos motores (`Content/Effects/M_Plume`) é gerado por script: `Tools/Effects/build.sh`.

Para verificar a ponte sem janela: o voo dentro da Unreal precisa produzir os mesmos eventos, nos mesmos instantes, que o `LaunchSim`.

```bash
Tools/ue.sh editor -game -nullrhi -unattended -stdout -AutoLaunch -FlightWarp=50 -QuitWhenFlightEnds | grep -E "LogFlight.*(EVENT|RESULT)"
./Tools/SimTests/build/LaunchSim --event-log
```

## Git

Assets binários (`.uasset`, `.umap`, texturas, áudio) vão via **Git LFS** (`.gitattributes`). Rode `git lfs install` uma vez na máquina.
