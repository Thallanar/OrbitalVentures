# Orbital Ventures: instruções para o Claude

Jogo de gestão de empresa espacial em Unreal Engine 5.8, com lógica em C++ e simulação orbital fiel em escala 1:1. Comece por estes documentos:

- [`docs/Roadmap.md`](docs/Roadmap.md): onde o projeto está e o que vem a seguir;
- [`docs/GDD/index.html`](docs/GDD/index.html): o design do jogo;
- [`docs/Arte/ContratoDeModelagem.md`](docs/Arte/ContratoDeModelagem.md): as regras dos modelos 3D.

## Idioma e escrita

- Converse, comente o código, escreva commits, PRs e documentos em **português do Brasil**.
- Os identificadores do código ficam em inglês, como já estão.
- Nas strings de log (`UE_LOG`), sem acento: é o padrão atual, como `"Lancamento autorizado"`.
- **Commits:** título curto que diz o que mudou para quem joga ou desenvolve. No corpo, o porquê, o defeito encontrado e como foi verificado, em prosa.

## Regras do projeto

1. **A simulação vem antes da imagem.** `OrbitalCore` e `VehicleSim` são C++ puro, sem dependência da Unreal, e compilam em `Tools/SimTests`. Lógica nova de física, guiagem ou leitura de consoles entra ali, com teste. A Unreal só desenha.
2. **Os dados mandam e o modelo obedece.** As medidas dos veículos estão em `Source/VehicleSim/Public/Vehicle/`. O código acha os assets pelo nome nos dados e nunca ajusta medidas para "caber" num modelo. Medida que falta vira pedido no contrato.
3. **O voo dentro da Unreal é idêntico ao do `LaunchSim`.** Qualquer mudança que toque o voo é verificada com a comparação de eventos abaixo.
4. **Arte e código não mexem nos mesmos arquivos.** Veja a divisão no contrato. A arte trabalha em branches `arte/*`, numa worktree separada (`../OrbitalVentures-arte`). `.uasset` não faz merge.

## Definição de pronto

Cada implementação só está pronta com tudo isto, no mesmo PR:

1. **Compila e os testes passam:** `Tools/ue.sh build` e `Tools/SimTests/build/SimTests`.
2. **Eventos iguais ao `LaunchSim`**, se o voo foi tocado.
3. **Prova visual**, se o passo tem efeito visível:
   - capturas do jogo em vários instantes de uma única execução;
   - **olhe as imagens** antes de apresentar, porque defeitos de tempo ou de interface aparecem nelas;
   - passe ao usuário os caminhos absolutos e abra as imagens com `xdg-open`.
4. **Documentação acompanha o código:**
   - **Roadmap** (`docs/Roadmap.md`): o passo explicado para quem não conhece o projeto. Diga o que entrega, por que vem agora, a ideia em palavras simples e como sabemos que funciona. A melhor captura vai para a pasta do assunto dela em `docs/img/` (JPG, até 1600 px de largura; veja Imagens) e entra com legenda. O roadmap do GDD continua coerente com ele.
   - **Contrato de modelagem:** a tabela "O que o código usa hoje", o que o passo pede da arte, os pedidos atendidos ou novos e uma entrada datada no Registro.
   - Esses documentos servem de portfólio: precisam se explicar sozinhos.
5. **Modelo novo ou alterado:** rode `Tools/Art/import.sh --review` e mostre as imagens de `Intermediate/Art/Imagens/revisao/<grupo>/<assunto>/` antes de pedir commit ou PR.
6. **Modelo novo ou alterado: as peças se encontram, sem nada no ar.** É obrigatório conferir que cada parte encosta onde deveria, do jeito que seria na peça de verdade: um corrimão tem pés, um cano entra no tambor ou corre preso numa viga, uma caixa assenta no casco, e nada fica a alguns centímetros do lugar. O gerador chama `encaixe.report(part)` (`Tools/Art/encaixe.py`) no `check_part` de cada peça e para se alguma parte ficar solta, a mais de 2 cm de tudo. Chame também `encaixe.loose_ends(part)`, que acusa a ponta de cabo ou cano que não chega a nada: um cabo encostado no piso pelo meio passa na primeira. A conferência não pega um vão menor que isso, nem uma peça encostada no lugar errado: por isso, olhe também os closes da revisão com zoom, procurando o que flutua. O contrário também é defeito, e pede **muita cautela**: uma parte que invade a outra e a atravessa, como uma antena cortada pelo guarda-corpo ou um cano que passa por dentro de um tanque. Encostar é certo; atravessar, não. A conferência automática não separa as duas coisas, porque um tubo que entra num tambor também cruza as faces dele: confira nos closes, com zoom, cada lugar onde duas partes se cruzam, e, nas peças que se movem, as conferências de colisão do gerador em todo o curso. Os modelos antigos ainda passam por essa revisão (veja o Roadmap).
7. **Modelo novo ou alterado: nada com cara de maquete de escola.** Todo objeto, por menor que seja, precisa ser reconhecido por quem não é da área, sem explicação, e aguentar a câmera de perto. Não valem: uma caixa ou um cilindro no lugar de um objeto, grama de pontas espetadas, árvore de peças grandes que parece de montar, vidro colado por fora da parede. Vale também para o que é só enfeite: jardim, estante, caçamba, poste, muro. Antes de mostrar, faça um close de cada tipo de objeto e pergunte "o que é isto?"; se a resposta depender do código, refaça. Um objeto fraco se conserta na peça comum, e não só no prédio em que apareceu. A lista do que falta está no Roadmap, na revisão dos objetos improvisados.

Commit, push e PR só com o pedido ou a autorização do usuário. Nunca faça merge.

## Imagens

**Nenhuma imagem fica solta.** Cada uma vai para uma pasta conforme a finalidade e o assunto:

| Onde | O que é | Pasta |
|---|---|---|
| `docs/img/` | As do Roadmap, no git | `<grupo>/<assunto>/`, como `foguetes/guara/` |
| `Intermediate/Art/Imagens/` | As que os geradores renderizam, fora do git | `revisao/<grupo>/<assunto>/`, para aprovar um modelo, e `conceitos/<grupo>/`, para os estudos |

- **Grupos:** `foguetes`, `naves`, `satelites`, `base` (as construções), `cenario` (terreno, vegetação, clima e objetos), `jogo` (voo, câmeras, mapa, efeitos e desempenho), `conceitos` e `identidade`. Um grupo novo só quando nenhum destes servir.
- **O assunto tem o mesmo nome nos dois lugares,** em minúsculas, sem acento e com hífen: `quero-quero`, `bancada-teste`.
- **Modelo novo:** acrescente o assunto em `Tools/Art/image_paths.py` antes da primeira imagem. Os geradores pedem o caminho a ele, e um nome sem pasta dá erro.
- **Ao mover ou renomear uma imagem de `docs/img/`,** use `git mv` e corrija os links no mesmo commit.

## Comandos

```bash
# Simulação fora do motor
cmake -S Tools/SimTests -B Tools/SimTests/build -DCMAKE_BUILD_TYPE=Release && cmake --build Tools/SimTests/build
./Tools/SimTests/build/SimTests
./Tools/SimTests/build/LaunchSim --event-log

# Unreal (caminhos e token em Tools/local.env, fora do git; modelo em Tools/local.env.example)
Tools/ue.sh build

# Jogar à mão: compila e abre o jogo numa janela (--tela-cheia, --sem-compilar)
Tools/jogar.sh

# Comparação de eventos: precisa sair igual ao LaunchSim --event-log, tirando o prefixo "Display: "
Tools/ue.sh editor -game -nullrhi -unattended -stdout -AutoLaunch -FlightWarp=50 -QuitWhenFlightEnds \
  | grep -E "LogFlight.*(EVENT|RESULT)"

# Capturas sem janela: Saved/Screenshots/Voo_T+0065.png etc. -FlightWarp=10 encurta a espera até a órbita
Tools/ue.sh editor -game -RenderOffScreen -windowed -ResX=1600 -ResY=900 -ForceRes -AutoLaunch \
  -FlightWarp=1 -ScreenshotAt=1,61,158,171,300 -ScreenshotWarmup=25 -QuitAfterScreenshot

# Trechos em vídeo: Saved/Videos/Voo_T+0150-0175.mp4 (os quadros passam por Intermediate/Clips/ e são apagados)
Tools/record_clip.sh 0-20,150-175

# Materiais do código (Content/Effects/: M_Plume, a fumaça M_Smoke e o chão da base, M_BaseGround), gerados por Tools/Effects/make_effects.py;
# as texturas CC0 do chão são baixadas uma vez por Tools/Effects/baixar_texturas.sh, que junta a altura ao alfa da cor e gera o ruído das manchas (Tools/Effects/ruido.py)
Tools/Effects/baixar_texturas.sh && Tools/Effects/build.sh

# Desempenho: registro quadro a quadro, nvidia-smi junto e resumo por fase e câmera em Saved/Perf/<nome>_resumo.md
Tools/Perf/measure.sh Voo1080 -RenderOffScreen -windowed -ResX=1920 -ResY=1080 -ForceRes -AutoLaunch \
  -ScreenshotAt=660 -ScreenshotWarmup=60 -QuitAfterScreenshot
# Câmera da base: percurso de 20 km a 30 m medindo cada altura (-BaseSurvey=1000,200,30 escolhe as alturas,
# -BaseFocus=-400,400 olha o mato em vez da plataforma); fecha sozinho no fim
Tools/Perf/measure.sh Base1080 -RenderOffScreen -windowed -ResX=1920 -ResY=1080 -ForceRes -BaseSurvey -ScreenshotName=Base
# Relevo da base: amostra o Cesium em 5 x 5 km a cada 5 m e grava o .ovhf (precisa de imagem: com -nullrhi as alturas
# saem erradas); Tools/Terrain/relevo.py desenha o arquivo
Tools/ue.sh editor -game -RenderOffScreen -windowed -ResX=1280 -ResY=720 -ForceRes -SampleTerrain=Data/Sites/Alcantara/relevo.ovhf
Tools/Terrain/relevo.py Data/Sites/Alcantara/relevo.ovhf /tmp/relevo.jpg
# Perfis da GPU e do processador em instantes do voo: -ConsoleAt="-10:ProfileGPU;61:stat dumpframe -ms=0.3"
Tools/Perf/gpu_profile.py Saved/Perf/Voo1080.log

# Modelos: Blender, importação na Unreal e verificação; --review renderiza as imagens
Tools/Art/import.sh --review
# Só uma construção (kestrel9, launchpad, hangar, factory, teststand, depot, mission, research, payload, tracking, admin, support, solar, wind, rocket_parts, rocket_parts_medium, rocket_parts_heavy, carcara, tucano, albatroz, quero, colibri, gaviao, jaburu, guara, sucuri, jabuti, tatu, quero_lunar, caranguejeira, sauva, capivara, jacareacu, teiu, tamandua, arraia, runway ou jardim, as plantas dos jardins): os outros assets não são regravados
Tools/Art/import.sh --review --only teststand

# Encaixe e cruzamentos de todas as peças de um gerador, sem exportar (o nome é o do build_*.py; a lista sai em Intermediate/Art/varredura/)
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/varredura.py -- kestrel9

# Tubos e cabos tampados que terminam no ar, que a conferência não acusa: uma lista para olhar (Intermediate/Art/varredura/pontas_<nome>.txt)
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/pontas.py -- sauva caranguejeira

# Canos, cabos e corrimãos que atravessam outra parte pelo meio, num prédio (o nível é opcional): a lista sai em Intermediate/Art/varredura/atravessa_<nome>.txt
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/atravessa.py -- teststand 3
# Um nível só da bancada, em rascunho e com algumas imagens, para corrigir sem esperar (se uma parte ficar solta, o gerador para e as imagens não são refeitas)
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/build_teststand.py -- --no-export --review --rascunho --nivel=2 --shots=N2,N2_anel

# As plantas dos jardins, em rascunho e só alguns closes; nos prédios, --rascunho e --shots= fazem o mesmo (as plantas são cópias à parte: Tools/Art/jardim.py e Data/Gardens/)
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/build_flora.py -- --only=Jardim --no-export --review --rascunho --closes=cena,cerca

# O vídeo da abertura do paraquedas da Arraia (--previa --quadros=0,40,80 para conferir antes)
source Tools/local.env && "$BLENDER" -b --factory-startup -P Tools/Art/arraia_pouso.py

# Identidade visual (Art/Identidade/ e Content/Movies/): prepara em /Game/Identity o fundo, a fonte de mídia do vídeo e os materiais do holograma
Tools/Art/identity.sh
# O vídeo de abertura: atualiza a cena do Blender, renderiza o ciclo de 60 s e monta Content/Movies/OrbitalVentures_Intro.mp4 (depois, identity.sh)
Tools/Art/intro.sh

# Rios de um sítio, do OpenStreetMap (licença ODbL): latitude, longitude, meia largura em m e o arquivo
Tools/Terrain/rios.py -2.31770 -44.36779 10000 Data/Sites/Alcantara/rios.txt
```

- Com o Cesium ligado, use `-ScreenshotWarmup=20`: o terreno leva alguns segundos para carregar. O lançamento espera a espera terminar.
- `-ScreenshotName=<nome>` troca o prefixo das capturas.
- **O jogo começa na tela de pré-voo** (carga, órbita e perfil de subida, com a previsão ao vivo). Espaço ou o botão confirmam e iniciam a contagem. `-AutoLaunch` pula o pré-voo e voa o perfil padrão, o mesmo do `LaunchSim` sem opções. No console, `ov.Preflight carga 15` muda um ajuste (`carga`, `altitude`, `inclinacao`, `giro`, `taxa`, `tombo`, `sugestao 0|1`) e `ov.Preflight confirmar` confirma.
- `-PreflightShots="carga 15,giro 200"` captura a tela de pré-voo como chega (`<nome>_Prevoo_0.png`) e depois de cada comando, com as contas prontas, e então confirma sozinho. Use sem `-AutoLaunch`. O voo que segue pode ser comparado com `LaunchSim --payload 15 --suggest --event-log` (sem a linha `SUGGEST`).
- `-ScreenshotAt` aceita instantes negativos, durante a contagem final de 15 s: `-ScreenshotAt=-14,-8,1` gera `Voo_T-0014.png` etc. A espera (`-ScreenshotWarmup`) precisa ser maior que a contagem para pegar o começo dela. No jogo, Espaço ou `ov.Launch` inicia a contagem, e `ov.Launch 0` lança na hora. As setas ↑ e ↓ mudam a aceleração do tempo, e o console abre com F10.
- Os vídeos não pesam mais na GPU que as capturas: durante o trecho, o tempo avança 1/30 s por quadro, por mais que o quadro demore. O custo é tempo e disco (~1 GB de PNG temporário por 25 s). Os melhores trechos vão para `docs/video/`.
- `-FlightCamera=solo|perseguicao|bordo|mapa|satelite|livre|base` fixa uma câmera; sem ele, o diretor automático escolhe. No jogo, a tecla C e `ov.Camera` fazem o mesmo, e M abre e fecha o mapa orbital (a roda do mouse aproxima e afasta). Na câmera livre, arrastar com o botão esquerdo ou direito gira em volta do foguete, e a roda aproxima; `-FreeCameraSpin=30` a faz girar sozinha nas capturas, `-FreeCameraPitch=-20` olha de baixo, `-FreeCameraZoom=0.3` aproxima (até 40 afasta) e `-FreeCameraAim=-0.6` desce o alvo para os motores. A câmera `base` é a de RTS, com o cursor visível: o cursor nas bordas da tela, W/A/S/D e ←/→ movem, Q/E giram, a roda aproxima e afasta, e arrastar com o botão do meio gira (lados) e inclina (cima, mais aérea; baixo, mais plana), com a sensibilidade em `ov.BaseLookSensitivity` (padrão 3); ela esconde os consoles do voo. A cada troca de câmera, um aviso no alto da tela diz qual é.
- **O relógio da partida** começa em 01/01/2026 e anda um dia a cada 30 s na vista da base (P pausa; 1, 2 e 3 escolhem 1×, 2× e 4×); para na contagem e no voo. `-GameDate=<dia>` (desde 01/01/2026), `-WeatherSeed=<n>`, `-ClockSpeed=<0-3>` e `-Weather=<limpo|nuvens|nublado|chuva|temporal|nevoeiro>` fixam as capturas; `-NoWeather` tira o relógio e o tempo. No console, `ov.Date <dia|dd/mm>`, `ov.TimeSpeed <0-3>` e `ov.Weather <céu|auto>` (força o tempo, para testar: vale nos dias seguintes, até `ov.Weather auto` ou um lançamento adiado; aceita sinônimos em inglês). O clima do sítio está em `Data/Sites/Alcantara/clima.txt` (a chave `nevoeiro=<dias>` é opcional; Alcântara não tem nevoeiro), e as contas, em `Source/VehicleSim/Public/Weather/Weather.h` (C++ puro, testado).
- **O voo com vento:** o pré-voo confirmado voa com o vento do dia e escreve `Vento do voo: v,de,va,de_a` no log; a comparação de eventos desse voo é com `LaunchSim --wind v,de,va,de_a`. `-AutoLaunch` voa sem vento, como o `LaunchSim` sem opções; `-AutoLaunchWeather` usa o vento do dia (e o escreve no log). `-PreflightShots` confirma o pré-voo de novo a cada adiamento, até um dia de tempo bom.
- `Content/Effects/` é do código, e `Content/Vehicles/` é da arte.

## A máquina

- **No máximo um job pesado por vez:** build da Unreal, jogo, importação ou Blender. Outra instância do Claude (a da arte) pode estar rodando os dela. Antes de começar, confira:
  ```bash
  pgrep -af "UnrealEditor|ShaderCompileWorker|UnrealBuildTool|blender"
  ```
  Prefira `-nullrhi` quando a imagem não importa.
- **GPU:** RTX 5060 Ti de 16 GB, desde 14/12/2026. Antes, era uma RTX 3060 Ti de 8 GB, e um jogo aberto pelo usuário já fez a Unreal cair por falta de memória de vídeo (`VulkanMemory.cpp ... Out Of Memory`). Com 16 GB isso é menos provável, mas antes das capturas confira o `nvidia-smi` assim mesmo. Nunca feche processos do usuário: peça.
- **Medidas de desempenho têm placa:** os números de quadros por segundo e de milissegundos no Roadmap e nas armadilhas abaixo, de antes de 14/12/2026, são da RTX 3060 Ti. Eles ficam como estão, como estatística daquela placa: não os apague nem os compare direto com medidas novas. Numa medida nova, diga a placa, e, para comparar as duas, meça o mesmo cenário na placa atual.
- Se o `ue.sh` não achar a Unreal, confira se o disco do `UE_ROOT` está montado.

## Armadilhas conhecidas

- **Sem `CESIUM_ION_TOKEN`, o chão é plano** e o jogo avisa no log. O voo é o mesmo, mas as imagens não mostram a Terra.
- **`r.OneFrameThreadLag=0` custa desempenho perto do chão:** na plataforma, 88 quadros por segundo contra 111 com o valor 1 (M2.5, passo 1). Em voo, quase nada.
- **`r.OneFrameThreadLag=0` com o Cesium:** o `CesiumEarth.cpp` liga essa variável. Sem ela, o voo acelerado (10× ou mais) trava a GPU perto de T+200 s, com `VK_ERROR_DEVICE_LOST` no log e `Xid 109` e `Xid 31` em `journalctl -k`. Não tire sem repetir vários voos a 10× com o token: a queda nem sempre acontece no mesmo instante, e um voo que passa não prova nada. A história está no `docs/Roadmap.md`, logo depois do passo 6. Mesmo com ela, ainda houve 1 queda em 10 execuções aceleradas (a 10×, em órbita): numa queda numa execução sem janela, confira `journalctl -k | grep Xid` e repita.
- **Malha escondida até o meio do voo não aparece.** A Unreal só desenha uma malha depois de preparar o shader dela ("Preparing Shaders" na tela). Por isso a pluma existe desde o início, com brilho zero.
- **Ordem do quadro:** a simulação avança em `OnWorldPreActorTick`, antes dos atores, e o GameMode (câmeras) depende do ator do foguete. Algo que leia a posição do foguete num quadro deve rodar depois disso, ou ficará um quadro atrás: 500 m a 3 km/s com o tempo 10×.
- **Medida de altura do terreno com `-nullrhi`:** sai sem sentido (cerca de −19 km). Use a das execuções com imagem: 16,0 m em Alcântara.
- **`LogClass: Error: ... FCesiumMetadataPropertyStatisticValue::Semantic`:** vem do próprio Cesium 2.31.0. Ignore.
- **`free(): invalid size` ao fechar o editor sem janela:** acontece depois de salvar. O `import.sh` decide o resultado pela linha `VERIFICACAO: OK`.
- **Eixos:** o mundo tem origem na plataforma de Alcântara, com X para leste, Y para sul e Z para cima, em centímetros, como no Cesium. Os modelos têm +Z no eixo do foguete.
- **Mão esquerda:** o mundo da Unreal é de mão esquerda. Numa malha gerada por código, a frente de um triângulo fica para onde aponta (v2 − v0) × (v1 − v0); com a regra da mão direita, ela fica de costas e invisível (aconteceu no terreno da base).
- **Vista da base sem o Cesium:** na câmera `base`, o Cesium entra em `PlayerController->HiddenActors` (esconder o ator não pega os pedaços novos que ele cria), e aparecem o entorno real (`Data/Sites/Alcantara/relevo_entorno.ovhf`, 20 × 20 km, amostrado com `-SampleTerrain=<arquivo> -SampleHalfSize=10000 -SampleSpacing=25`), o mar vivo e uma névoa leve; nas outras câmeras, o contrário. A câmera da base fica presa ao mapa (zoom até 6 km); mais um giro da roda para fora entra no modo mapa (vista fixa do mapa inteiro, o resto escurecido, menos véu do ar e exposição −1,5 EV), e um para dentro sai. O jogo abre nela (menos com `-AutoLaunch` ou `-FlightCamera`), e a primeira contagem passa o lançamento ao diretor automático. Nas capturas, `-BasePitch=<graus>` (abaixo do horizonte) e `-BaseYaw=<graus>` fixam a inclinação e a direção do `-BaseSurvey`, e `-BaseMapMode` captura no modo mapa. Sem o percurso, `-BaseFocus=<x>,<y>`, `-BaseYaw`, `-BaseHeight=<m>` e `-BasePitch` fixam a câmera da base, para os vídeos: `Tools/record_clip.sh 0-15 -FlightCamera=base -BaseFocus=590,0 -BaseYaw=0 -BaseHeight=45 -BasePitch=35` grava a praia, a uns 550 m a leste da plataforma.
- **Chão da base:** com `Data/Sites/Alcantara/relevo.ovhf`, o jogo monta 5 × 5 km de terreno próprio e recorta o Cesium na área; `-NoBaseTerrain` volta ao Cesium sozinho. A cor do chão é uma foto de satélite da área que o jogo tira na primeira vez e guarda em `Saved/Cache/ChaoBase/`: ela não pode ir para o git (Bing, repositório público). Apagar o arquivo faz tirar outra. O entorno tem a sua (`Alcântara_20000m_4096px.png`), tirada logo depois da do mapa. Na primeira abertura sem o cache, a câmera sobe por uns 2 s ("Preparando o chão da base") para a foto; uma foto incompleta (o Cesium sem chegar a 100%) não vai para o cache.
- **Vegetação da base:** a grama e a vegetação rasteira só existem até 300 m da câmera (blocos de 100 m gerados em segundo plano); as árvores cobrem o mapa inteiro, sorteadas ao abrir o jogo (uns 3 s, em segundo plano). `-NoVegetation` tira tudo, para comparar o desempenho. Onde cada espécie nasce está nos dados, em `Data/Sites/Alcantara/biomas.txt` (os ambientes e as camadas, com os modelos pelo caminho); o ambiente de cada ponto sai de `Terrain::BuildHabitatMap`, e o sorteio, de `Terrain::ScatterCell` (C++ puro, testados). Uma espécie nova entra no jogo com uma linha `modelo` no arquivo, sem compilar. `-DumpHabitats=<arquivo.ppm>` grava o mapa de ambientes como imagem (o leste em cima; gire 90° para o norte ficar em cima).
- **Rios que saem do relevo:** um rio pode sair da área de um relevo (o mapa tem só 5 km). Fora dela, `Field.Sample` devolve a altura da borda, um vale inventado: em `CarveRivers`, esses pontos herdam o nível do ponto de dentro mais próximo, e um encontro de rios fora do relevo não vale. Antes, o nível inventado de um rio de fora subia por um córrego do mapa, e a água ficava 10 m acima do vale.
- **Câmera da base e água:** a água dos rios do mapa tem colisão só de consulta, no canal de visibilidade, para o raio da câmera (`FBaseCamera::GroundHeight`) parar na superfície e não despencar até o fundo do leito. Uma consulta futura que precise do chão sob a água (a colocação de prédios) deve ignorar esse componente.
- **Importação travada ao fechar:** depois de `VERIFICACAO: OK`, o editor da importação às vezes trava com `double free` e fica girando, sem sair. Encerre só ele (o processo com `import_to_unreal.py` na linha de comando, e não o `import.sh`). A importação salva de novo todos os assets, mesmo sem mudança: antes do commit, restaure os que não mudaram.
- **Shaders depois de mudar um material:** a primeira execução recompila; enquanto isso, a tela mostra "Preparing Shaders" e as malhas saem pretas ou cinza. Capturas logo depois de mudar o `M_Vegetation` precisam de uma execução longa antes (várias alturas no `-BaseSurvey`).
- **Cores de vértice:** o `M_Vegetation` lê a secura (R) e a sombra (G) da cor de vértice. O importador de FBX da Unreal as descarta por padrão, e ao substituir um asset ele reaproveita as opções antigas guardadas nele: o `import_to_unreal.py` apaga a malha antes de importar e confere a opção. Uma planta preta no jogo é esse defeito.
- **Fumaça do lançamento:** `ALaunchSmokeActor`, baforadas instanciadas com o `M_Smoke`, reordenadas de trás para a frente a cada quadro (a Unreal desenha instâncias translúcidas na ordem). `-NoSmoke` tira a fumaça, para comparar o desempenho. O `M_Smoke` é sem iluminação, com luz própria: com a iluminação pixel a pixel da Unreal, a fumaça custava 2,6 ms a mais. O `Tools/Effects/build.sh` regrava os materiais do chão sem mudança: depois dele, `git restore Content/Effects/M_BaseGround.uasset Content/Effects/M_BaseHorizon.uasset Content/Effects/M_BaseSea.uasset` se eles não mudaram.
- **Chão por regras e rios:** `-GroundSource=regras` troca a foto de satélite por regras sobre o relevo (`Terrain::BuildRuleGroundMaps`), no mapa e no entorno, e nem tira a foto; o padrão ainda é a foto. Os rios (`Data/Sites/Alcantara/rios.txt`) são escavados nos dois modos; `-NoRivers` os tira, para comparar o desempenho. A água dos rios é uma superfície só por grade (`Terrain::BuildRiverSurface`) com uma textura dos campos (beira de todos os rios juntos, correnteza e largura): uma faixa por rio deixava sempre uma emenda nos encontros. O fluxo do `M_River` usa a posição do mundo levada pela correnteza; não gire a posição pela direção (desenha curvas de nível) nem some ao desenho um salto que cresça com o tempo (depois de minutos de partida, vira linhas). `-SeaTimeStart=<s>` começa o relógio da água adiantado, para conferir a água numa partida longa.
- **Superfície do chão (`M_BaseGround`, passo 4g):** quatro chãos (mato, capim seco, areia, laterita), misturados pela altura da textura (o alfa da `_DH`) e não pela média. O verdor do mato vem do canal A do mapa de tipos (`Terrain::BuildRuleGroundMaps`; o mapa da foto o deixa em 255, todo verde). As manchas de 14 a 437 m vêm do `T_Chao_Ruido`: as texturas da Poly Haven só têm detalhe miúdo, que de longe vira uma cor só. As leituras de um chão de peso zero são puladas num desvio; por isso as derivadas (`ddx`/`ddy`) são calculadas fora dele e passadas prontas ao ladrilhamento em hexágonos.
- **Hash de inteiros no HLSL:** use `asuint(int2(i))`, e não `uint2(int2(i))`. O compilador da GPU junta as duas conversões numa só, de float para uint, e toda coordenada negativa vira zero: o ruído do rio (a oeste da plataforma) saía em faixas retas. Num ruído que parece "alinhado" num eixo do mundo, pinte só ele num quadro de depuração.
- **Mar da base (`M_BaseSea`):** é uma grade (`Terrain::BuildSeaMesh`), e não um plano escalado. Com o plano de 300 km × 1 de escala, a normal saía errada (o mar não recebia o Sol); com dois triângulos, a profundidade perto da câmera errava centímetros e a linha d'água tremia. A beira d'água é o recorte do material (a distância até a costa, da textura que `Terrain::ShapeCoast` gera), e não o encontro com o terreno, que fica 2 m sob a água. Para a Unreal, a água é fosca (rugosidade 0,8): com a rugosidade baixa, o Lumen traça a reflexão da tela inteira de mar (1,6 ms). O reflexo do céu e o brilho do Sol vêm do material.
- **Abaixo da plataforma, a atmosfera não tem Sol:** o topo do planeta do `SkyAtmosphere` fica na origem, e os nós `SkyAtmosphereLightIlluminance`/`Direction` medidos num pixel abaixo dele (o mar, a 41 m) devolvem zero. Meça num ponto acima da origem (o pino se chama `World Position`, com espaço) ou passe a direção da luz por parâmetro.
- **O Sol está a 81°, e não a 35°:** o `ADirectionalLight` nasce com o componente a −46°, e o GameMode soma os −35° dele. Ficou assim por decisão do usuário (o dia e a noite vêm depois). O brilho do Sol na água aparece com a câmera quase a pino.
- **Animação nos vídeos:** o `record_clip.sh` fixa o passo do voo (`SetFixedFrameStep`). Algo animado com o tempo real salta nos vídeos: leia `GetFixedFrameStep()` do `UFlightSimulationSubsystem`, como o mar.
- **Link do BaseBuilding e do VehicleSim:** depois de mudar o módulo `BaseBuilding` ou o `VehicleSim`, o primeiro `Tools/ue.sh build` às vezes falha com `libUnrealEditor-<módulo>.so: section table goes past the end of file` (ou `unable to find library -lUnrealEditor-GameUI`) (o link do módulo do jogo lê o `.so` ainda sendo escrito). Rode o build de novo.
- **Tempo na tela:** as sombras das nuvens estão no material do chão (uma função de luz no Sol custava 4,7 ms). Num dia fechado, a luz do céu sobe quando a do Sol cai: o `SkyAtmosphere` é iluminado pelo próprio Sol, e, sem isso, a exposição automática devolvia o dia de sol. Mesmo assim a sombra ficava marcada; por isso, sob as nuvens, o Sol também perde a sombra (`SetShadowAmount`, até 0,1) e ganha um disco largo (`SetLightSourceAngle`, até 5°). Nos materiais translúcidos, o deslocamento de vértices não funcionou aqui, e o `PerInstanceRandom` não compilou; o `PerInstanceCustomData` funciona (`M_Smoke`, `M_Rain`, `M_RainSplash`). Uma luz própria (emissive) aparece muito mais forte do que a conta sugere: o Sol está a 10 lux, e a exposição automática amplia tudo; a chuva divide a cor pelo nó `EyeAdaptation` para ter o mesmo brilho em qualquer dia.
- **Chuva (`ARainActor`, passo 4j):** as gotas e os respingos são montados uma vez, em `Build`, e nunca refeitos (refazer dezenas de milhares de instâncias na troca do tempo travava a tela). A intensidade é o parâmetro `Shown` contra a ordem de cada instância (`PerInstanceCustomData`); o vento gira a caixa inteira, e a velocidade a estica. A caixa fica sobre o ponto que a câmera da base olha (`FBaseCamera::GetViewTarget`), em tamanho real até 60 m de distância e crescendo daí; as gotas somem de 150 a 500 m e os respingos de 50 a 120 m. Quanto chove na tela sai de `Weather::RainAtGround` (testado). De longe, a chuva e o nevoeiro são a névoa do terreno (`ABaseTerrainActor::SetRainFog`): ela começa na câmera (com um início afastado, a borda virava um semicírculo no modo mapa) e a densidade cai com a distância. Os riscos translúcidos precisam do "responsive AA" e da velocidade do translúcido, ou o TSR os apaga em movimento.
- **Sockets:** chegam com escala 1 e rotação zero, e a verificação confere isso. O código ainda usa só a posição dos sockets dos motores.
