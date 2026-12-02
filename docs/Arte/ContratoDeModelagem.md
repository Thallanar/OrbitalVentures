# Contrato de modelagem

Regras para os modelos 3D de foguete entrarem no jogo sem retrabalho. O código monta o foguete a partir dos dados do simulador (`Source/VehicleSim/Public/Vehicle/`), então **os dados mandam e o modelo obedece**: se uma medida do modelo não bate com a definição do veículo, quem muda é o modelo. Se faltar uma medida nos dados, a pendência vai para a seção [Pedidos](#pedidos), não para o código.

O primeiro entregável é o **Kestrel 9**, que substituiu o foguete provisório (cilindros e cone) no M2. A ordem dos passos e o que cada um pede da arte estão no [roadmap](../Roadmap.md).

## Divisão do trabalho

O modelo e o código são feitos em paralelo, por instâncias diferentes. Para não haver conflito:

| Quem | Mexe em | Não mexe em |
|---|---|---|
| Arte | `Tools/Art/`, `Content/Vehicles/`, este documento (seção Pedidos e Registro) | `Source/`, `Config/`, `*.uproject`, `Tools/ue.sh`, `Tools/SimTests/` |
| Código | `Source/`, `Config/`, o resto | `Content/Vehicles/` |

- A arte trabalha numa branch própria, como `arte/kestrel9`, de preferência numa worktree separada.
- `.uasset` é binário, vai pelo Git LFS e **não faz merge**: nunca duas branches mexem no mesmo asset.
- O Python do editor (`PythonScriptPlugin` e `EditorScriptingUtilities`) já está habilitado no `.uproject`. A importação roda no editor completo sem janela, porque o commandlet `-run=pythonscript` não cria o `StaticMeshEditorSubsystem`. O `Tools/Art/import.sh` faz isso:

  ```bash
  source Tools/local.env
  "$UE_ROOT/Engine/Binaries/Linux/UnrealEditor-Cmd" "$PWD/OrbitalVentures.uproject" \
      -ExecutePythonScript="$PWD/Tools/Art/<script>.py" -unattended -nullrhi -stdout \
      -LocalDataCachePath="$UE_DDC_PATH"
  ```

## Fluxo

1. **Fonte:** scripts Python do Blender em `Tools/Art/`, que geram a geometria por procedimento, com as medidas lidas de um único arquivo de parâmetros (`Tools/Art/kestrel9_params.py`). Mudou uma medida, roda de novo. Modelagem à mão entra como `.blend` (já está no LFS), mas só quando o procedimento não der conta.
2. **Exportação:** `blender -b -P Tools/Art/<script>.py` gera FBX em `Intermediate/Art/`. A pasta está fora do git: o FBX é produto de build.
3. **Importação:** um script do editor (`Tools/Art/import_to_unreal.py`) importa os FBX para `Content/Vehicles/`, aplica as configurações abaixo e **verifica as medidas** (veja [Verificação](#verificação)).
4. **No git:** os scripts e os `.uasset` resultantes.

## Unidades e eixos

- **1 unidade do Blender = 1 m.** Na Unreal, 1 unidade = 1 cm: um tanque de 3,66 m tem 366 cm de largura nos limites (bounds) do asset importado. Escala e rotação aplicadas antes de exportar: o objeto não carrega transformação nem escala negativa.
- **O eixo do foguete é +Z**, com o nariz para cima. O código aponta o +Z do ator na direção do empuxo.
- **+X é a "frente" da peça:** é o lado de marcações, da janela da câmera de bordo e da primeira posição de motor. Na Unreal, o +X local da peça precisa sair como +X do asset. Ajuste os eixos da exportação até a verificação passar e registre os parâmetros no script.
- **Pivô no eixo, no plano de referência inferior da peça.** É ele que define onde cada peça começa:

| Peça | Plano de referência (z = 0) | Topo (z = comprimento) |
|---|---|---|
| Estágio 1 | Ponto mais baixo do veículo na plataforma: o plano de saída dos bocais | Plano de separação com o estágio 2, no topo do interestágio |
| Estágio 2 | Plano de separação. O bocal do motor fica abaixo, em z negativo, dentro do interestágio | Interface de carga, onde se apoiam a carenagem e o satélite |
| Carenagem | Interface de carga | Ponta do nariz |
| Motor | Ponto de gimbal, onde o motor se prende ao estágio | O bocal desce em −Z |

Empilhando os comprimentos dos dados (estágio 1, depois estágio 2, depois carenagem), cada peça cai no lugar certo sem ajuste no código.

## Medidas do Kestrel 9

Vêm de `ReferenceVehicles.h`. Quem estiver marcado como "escolha da arte" pode ser decidido no modelo e deve ser anotado no Registro.

| Item | Valor | Origem |
|---|---|---|
| Diâmetro dos estágios 1 e 2 | 3,66 m | dados |
| Comprimento do estágio 1, incluindo o interestágio e os bocais | 41,2 m | dados |
| Comprimento do estágio 2, do plano de separação até a interface de carga | 12,6 m | dados |
| Comprimento da carenagem | 13,1 m | dados |
| Altura total na plataforma | 66,9 m | soma |
| Diâmetro da carenagem | 3,66 m, por enquanto | veja Pedidos |
| Altura do interestágio, parte do estágio 1 | ~6,5 m | escolha da arte |
| Motores do estágio 1 | 9 Harrier-1: 8 em anel e 1 no centro | dados (quantidade) |
| Bocal do Harrier-1 | saída ≤ 0,92 m de diâmetro, ~2,5 m do gimbal à saída | escolha da arte, os 9 cabem em 3,66 m |
| Motor do estágio 2 | 1 Harrier-1 Vac | dados |
| Bocal do Harrier-1 Vac | saída ≤ 3,3 m de diâmetro. A ponta do bocal fica pelo menos 0,5 m acima do fundo do interestágio | escolha da arte, cabe dentro do interestágio |

Nenhuma peça passa do diâmetro do estágio, exceto saliências pequenas: dutos, conduítes, antenas. **Sem pernas de pouso e sem aletas:** o simulador ainda não pousa estágios. Elas entram quando existirem nos dados.

## Peças e nomes

Cada item abaixo é um asset separado. Os motores são peças próprias, reaproveitadas por instância, porque no M3 o editor de foguetes troca motores entre estágios.

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Estágio 1, sem motores | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Stage1` | `Top`, `Engine_00` a `Engine_08` |
| Estágio 2, sem motor | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Stage2` | `Top`, `Engine_00` |
| Metade da carenagem em +Y | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Fairing_A` | — |
| Metade da carenagem em −Y | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Fairing_B` | — |
| Motor de primeiro estágio | `/Game/Vehicles/Engines/SM_Harrier1` | `Exhaust` |
| Motor de vácuo | `/Game/Vehicles/Engines/SM_Harrier1Vac` | `Exhaust` |

- **Sockets** saem do Blender como empties filhos da malha, chamados `SOCKET_<nome>`, que a Unreal importa como sockets da malha estática.
  - `Top`: no eixo, em z = comprimento.
  - `Engine_NN`: no ponto de gimbal de cada motor, com o +Z do socket alinhado ao +Z da peça. `Engine_00` é o central, ou o único. Os do anel seguem em sentido anti-horário visto de cima, a partir de +X.
  - `Exhaust`: centro do plano de saída do bocal. É onde a pluma (Niagara, feita pelo código) vai se prender.
- **As duas metades da carenagem** se dividem pelo plano XZ e têm o **mesmo pivô**: o centro da interface de carga. Assim elas se encaixam sem deslocamento, e o código as gira para fora na ejeção.
- **Nomes:** `SM_` para malhas, `M_` para materiais, `MI_` para instâncias de material e `T_` para texturas. Sem espaço nem acento.

## Geometria e materiais

- **Nanite ligado** em todas as malhas: não há LODs para fazer. O orçamento é de até ~300 mil triângulos por estágio e ~50 mil por motor, generoso para close de câmera.
- **Sem colisão:** o código desliga a colisão das peças. O import não gera malha de colisão.
- **Normais:** cilindros suaves, com quinas duras só nas emendas de anel, nas flanges e nas bordas do bocal.
- **UV0** para material. Sem UV de lightmap: a iluminação é Lumen, dinâmica.
- **Slots de material por função,** sempre com os mesmos nomes, para o código e o editor de foguetes trocarem cores por slot:

| Slot | Uso |
|---|---|
| `Body` | Casca dos tanques e interestágio |
| `Livery` | Faixas e áreas de pintura da empresa do jogador |
| `Metal` | Estruturas expostas, flanges, octaweb |
| `Nozzle` | Interior e exterior dos bocais, que esquentam em voo |
| `Dark` | Isolamento térmico, juntas, detalhes escuros |

- **Materiais PBR** (metallic/roughness), de preferência por parâmetro, sem textura pintada. Textura só para detalhe repetível, como rebites e soldas.
- **Identidade original:** é um foguete fictício. Nada de logotipos, bandeiras de agências ou pintura que copie um lançador real. A pintura de empresa vem do slot `Livery`, preenchido pelo jogo.

## Verificação

O script de importação termina com uma verificação que **falha com erro** se qualquer item abaixo não bater. Uma entrega só está pronta com ela passando.

- Limites de cada estágio e da carenagem: X e Y = diâmetro × 100 cm, Z de 0 até comprimento × 100 cm, com tolerância de 1 cm e as exceções da tabela de medidas (saliências e o bocal do estágio 2, em z negativo).
- A carenagem montada (A + B) tem os mesmos limites que um cilindro com cone de 3,66 m × 13,1 m.
- Todos os sockets da tabela de peças existem, com os nomes exatos.
- Nanite ligado, colisão ausente e só os slots de material da lista.
- O bocal do Harrier-1 Vac, montado no `Engine_00` do estágio 2, não atravessa o interestágio do estágio 1 quando empilhado.

Além disso, uma **imagem de revisão** do foguete montado na plataforma, com os estágios separados lado a lado, renderizada pelo Blender em `Intermediate/Art/review.png`, para o dono do projeto aprovar o visual.

## Satélite Mirante-1

A carga do M2: um satélite de observação da Terra, fictício, de 10 t (`GameModePayloadMass`). As medidas estão em `Tools/Art/mirante1_params.py`, e o espaço disponível é derivado de `kestrel9_params.py`.

- **Plano de referência (z = 0):** a interface de carga, isto é, o socket `Top` do estágio 2. A cinta de fixação desce até z = −0,02 m e assenta no topo do flange do adaptador. É a única parte em z negativo.
- **Envelope:** recolhido, o satélite cabe num cilindro de 1,68 m de raio (o raio interno da carenagem menos 10 cm de folga) e não passa do trecho cilíndrico da carenagem (6,2 m). Hoje ele chega a 1,35 m de raio e 5,0 m de altura.
- **+X é a frente:** o telescópio fica deslocado para +X no topo, com o para-sol mais alto do lado +X.

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Corpo | `/Game/Vehicles/Satellites/Mirante1/SM_Mirante1_Bus` | `Wing_A`, `Wing_B`, `Aperture` |
| Asa solar, usada duas vezes | `/Game/Vehicles/Satellites/Mirante1/SM_Mirante1_SolarWing` | — |

- **Asas:** cada asa tem o pivô na dobradiça, gira em torno do **X local** e se estende em **+Y local**, com as células voltadas para +Z local.
  - `Wing_A` fica na face +Y do corpo, com yaw 0°. `Wing_B` fica na face −Y, com yaw 180°.
  - **Aberta:** rotação zero no socket, com a asa saindo para os lados.
  - **Recolhida:** rotação de 90° em torno do X do socket, no sentido que leva o +Y local da asa para o **−Z do corpo**. A asa desce colada na face, com as células para fora.
  - O código anima uma rotação entre as duas poses.
- **`Aperture`:** centro da abertura do telescópio, para uma câmera do satélite.
- **Slots:** os do foguete, mais dois que só o satélite usa:

| Slot | Uso |
|---|---|
| `Foil` | Manta térmica (MLI) dourada, nas faces do corpo |
| `Solar` | Células das asas |

- **Verificação do satélite:**
  - a cinta no topo do flange;
  - a altura máxima;
  - o corpo e as asas recolhidas dentro do envelope;
  - posição e yaw dos sockets das asas;
  - comprimento e pivô da asa;
  - além das regras comuns: Nanite, colisão, UV0 e slots da lista.

## O que o código usa hoje

Quem modela sabe por esta tabela o que já aparece no jogo e o que ainda só está preparado. O código atualiza a tabela a cada passo do [roadmap](../Roadmap.md).

| Item do contrato | Situação no código | Desde |
|---|---|---|
| `SM_Kestrel9_Stage1`, `SM_Kestrel9_Stage2` | Achados pelo nome do veículo nos dados e empilhados pelos comprimentos dos dados. Sem o asset, a peça volta a ser um cilindro provisório. | M2 passo 4 |
| `Engine_NN` | Um motor por socket, na quantidade que os dados dizem. O código usa só a **posição** do socket. A rotação e a escala já chegam limpas, mas ainda não são lidas. | M2 passo 4 |
| `SM_Kestrel9_Fairing_A` e `_B` | Na ejeção, cada metade é empurrada para o seu lado (A em +Y, B em −Y) e gira em volta do pivô na base, como uma pétala. Depois cai pela gravidade da simulação. Por isso o pivô comum na interface de carga importa. | M2 passo 6 |
| Estágio separado | Solta-se com o motor e cai pela gravidade da simulação, girando devagar em torno do centro dos limites (bounds) da malha. | M2 passo 6 |
| Colisão | Desligada pelo código em todas as peças. | M2 passo 4 |
| `Exhaust` | A pluma de cada motor nasce aqui e vai para −Z do motor. O diâmetro da pluma vem da largura (bounds X) da malha do motor, que é a saída do bocal. | M2 passo 6 |
| `Top` | Ainda não usado: o empilhamento vem dos comprimentos dos dados. | — |
| Mirante-1 (`Bus`, `SolarWing`, `Wing_A/B`) | Dentro da carenagem, sobre o `Top` do 2º estágio, com as asas recolhidas (90° em torno do X do socket). Aparece quando a carenagem é ejetada. A soltura e a abertura das asas entram no passo 7. | M2 passo 6 |
| `Aperture` | Ainda não usado: a câmera do satélite vem depois do passo 7. | — |
| Câmera de bordo | Fica no lado **+X** do 2º estágio, 1,5 m acima do plano de separação e 0,4 m para fora do casco, olhando para trás. Detalhe de casco nesse trecho aparece em close. | M2 passo 6 |
| Slots de material | Ainda não são trocados pelo código. A pintura da empresa (`Livery`) vem no M3. | — |

## Cena: a Terra e a plataforma

Desde o passo 5 do M2, a Terra do jogo é o **Cesium for Unreal**: relevo mundial e imagens de satélite, carregados em tiles. Isso define o mundo onde todo modelo vai aparecer:

- **Origem do mundo:** a plataforma de Alcântara (2,31770° S, 44,36779° O), na altura do sítio nos dados: 16 m acima do elipsoide, a altura do terreno ali.
- **Eixos do mundo:** X para leste, Y para sul e Z para cima, em centímetros. São os eixos do Cesium e da simulação. O foguete fica de pé no +Z do mundo, então o +Z de cada peça continua sendo o eixo do foguete.
- **O chão na plataforma fica em z = 0.** Desde o passo 6 o sítio tem a altura do terreno (16 m). Em volta, o terreno sobe e desce com o relevo real, então um modelo grande, como a plataforma, precisa de uma base que entre um pouco no chão.
- **Sem token do Cesium**, o jogo usa um chão plano em z = 0. Imagens de revisão que dependem do terreno precisam do token.
- **Escala real:** a câmera vai do pé do foguete até a órbita. Detalhe fino só importa a poucos metros; de longe, o que conta é a silhueta e a pintura.

**Próximo asset de cena, ainda não encomendado:** hoje o foguete fica direto sobre o terreno, sem plataforma. Quando ela for pedida, as regras de partida são estas: pivô no ponto onde o foguete se apoia, coincidindo com a origem do mundo; +Z para cima; +X para leste; e uma base que desça abaixo do terreno para esconder o relevo. As medidas e o pedido formal entram nesta seção quando a plataforma for encomendada.

## Pedidos

Medidas ou mudanças que a arte precisa nos dados ou no código. Quem programa lê esta seção e responde aqui.

- ~~**`BLENDER` no `Tools/local.env.example`**~~ e ~~**comando de importação na Divisão do trabalho**~~: atendidos em 2026-11-30.
- ~~**Para a arte — transformação dos sockets**~~: atendido em 2026-11-30. A exportação agora usa `bake_space_transform`, e todos os sockets chegam com escala 1 e rotação zero, exceto o yaw de 180° da `Wing_B` do Mirante-1. A verificação passou a conferir a escala e a rotação completa de cada socket. O código já pode usar a transformação inteira do socket.
- **Medidas do satélite nos dados:** o simulador só conhece a massa da carga (`PayloadMass`). O tamanho do Mirante-1 está só no `mirante1_params.py`. Quando houver contratos com cargas diferentes, as dimensões e o envelope de cada carga precisam entrar nos dados.
- **Para a arte: usage flag Nanite nos materiais.** Ao abrir o jogo, a Unreal avisa: `Material /Game/Vehicles/Materials/MI_Vehicle* missing usage flag Nanite! Default Material will be used in game`. As instâncias são recompiladas a cada abertura até serem salvas com a flag. O import pode ligar `used_with_nanite` no `M_VehicleSurface` e salvar de novo as instâncias.
- **Diâmetro da carenagem:** lançadores desse porte costumam usar carenagem mais larga que o estágio, como 5,2 m. Isso muda o arrasto, então precisa entrar nos dados (`FairingDiameter`) antes do modelo. Até lá, a carenagem tem 3,66 m.

## Registro

Decisões da arte, como "interestágio de 6,4 m" ou "parâmetros de eixo do FBX", com a data.

- 2026-11-30: contrato criado.
- 2026-11-30: primeira entrega do Kestrel 9, gerada por `Tools/Art/build_kestrel9.py` (Blender 5.2.5 LTS) e importada por `Tools/Art/import.sh`, com a verificação passando. Escolhas:
  - Interestágio de 6,5 m (z 34,7 a 41,2 no estágio 1), oco, com o domo do tanque subindo 0,30 m no fundo.
  - Harrier-1: saída de 0,86 m (0,908 m com a aba e o anel de reforço), 2,5 m do gimbal à saída. Gimbals do estágio 1 em z = 2,5 m, anel de 8 motores com raio de 1,30 m, placa térmica em z = 2,2 m.
  - Harrier-1 Vac: saída de 3,2 m, 5,5 m do gimbal à saída, gimbal no plano de separação (`Engine_00` em z = 0). Empilhado, a saída fica a 1,0 m do fundo do interestágio e a 0,7 m do domo.
  - Conduíte no lado −X dos dois estágios, com saliência de 9 cm. A verificação aceita até 10 cm (`MAX_PROTRUSION`).
  - Os limites em Z do estágio 1 são verificados **com os motores montados** nos sockets: a malha sozinha começa em z = 2,2 m, na placa térmica, e são os bocais que chegam a z = 0.
  - FBX: eixos padrão do exportador (frente −Z, cima Y), `FBX_SCALE_NONE`, unidade 1 m. A Unreal espelha o Y do FBX, então o gerador modela no sistema da Unreal e espelha Y na exportação (`FBX_MIRROR_Y`), com as faces invertidas de volta.
  - Materiais: `M_VehicleSurface`, com os parâmetros `BaseColor`, `Metallic`, `Roughness` e `Emissive` (para o bocal quente), e uma instância por slot, `MI_Vehicle<Slot>`, em `/Game/Vehicles/Materials/`.
  - Detalhes do casco: sulcos de solda (5 mm de fundo) a cada ~2,6 m nos tanques, emendas rebaixadas no domo comum e na junção com o interestágio. O interestágio é de compósito, sem soldas.
  - Variação de rugosidade por painel na **cor de vértice, canal R** (0 a 1, 0 nas peças sem variação). O `M_VehicleSurface` soma `R × PanelVariation` (0,10) à `Roughness`. O contrato não fala de cor de vértice; ela não troca slot nem UV.
  - Interior do interestágio: 3 anéis de reforço de 8 cm, 32 longarinas e 4 empurradores de pistão a 45° dos eixos. O vão livre para o bocal do Vac passa a ser 1,71 m de raio (`S1_INTERSTAGE_CLEAR_RADIUS`), e o bocal tem 1,627 m.
  - Topo do estágio 2: aro da interface de carga em z = 12,6 m, convés rebaixado e adaptador cônico com 12 nervuras e um flange de 36 parafusos, tudo abaixo de 12,6 m.
  - O editor sem janela termina com `free(): invalid size` ao fechar, depois de salvar. É um defeito da Unreal no desligamento e não afeta os assets; o `import.sh` decide o resultado pela linha `VERIFICACAO`.
- 2026-11-30: Mirante-1, gerado por `Tools/Art/build_mirante1.py`, com a verificação passando. Escolhas:
  - Corpo hexagonal de 2,5 m entre vértices, de z = 0,4 a 4,0 m, com as faces planas em ±Y (radiadores brancos, onde as asas encostam) e manta térmica nas outras quatro.
  - Asas de 3 painéis de 1,0 × 1,2 m mais um braço de 0,35 m (3,39 m cada, 9,1 m de envergadura aberta), com a dobradiça em z = 3,8 m.
  - Telescópio de 1,1 m de diâmetro com para-sol inclinado (4,75 a 5,0 m), espelho primário, secundário e aranha. No convés: dois rastreadores de estrelas e uma antena parabólica de dados. Embaixo: quatro propulsores de atitude e duas antenas de telemetria.
  - Manta térmica: grade amassada ao longo da normal (até 1,4 cm), com sombreamento suave e variação por painel na cor de vértice R.
- 2026-11-30: sockets com escala 1 e rotação zero. A conversão de eixos do FBX ia nos empties como transformação (escala 100 e roll −90° na Unreal). Com `bake_space_transform=True` ela vai para a geometria. Testei 7 combinações de eixo, escala e bake; só essa mantém as medidas em centímetros e os sockets limpos.
- 2026-12-01 (código): a Terra do Cesium entra no jogo, com origem na plataforma de Alcântara e eixos X leste, Y sul e Z cima. O contrato ganha as seções [O que o código usa hoje](#o-que-o-código-usa-hoje) e [Cena: a Terra e a plataforma](#cena-a-terra-e-a-plataforma). O terreno na plataforma está 16 m acima do elipsoide, contra 0 m nos dados do sítio.
- 2026-12-01 (código): passo 6 do M2. A pluma usa o socket `Exhaust` e a largura da malha do motor; o estágio separado e as metades da carenagem se soltam e caem pela gravidade; o Mirante-1 vai dentro da carenagem com as asas recolhidas; a câmera de bordo fica no lado +X do 2º estágio. O sítio de Alcântara passou a ter 16 m de altura nos dados, e o chão da plataforma fica em z = 0. Novo pedido: a usage flag Nanite nos materiais.
