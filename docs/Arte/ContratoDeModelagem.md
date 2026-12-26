# Contrato de modelagem

Regras para os modelos 3D de foguete entrarem no jogo sem retrabalho. O código monta o foguete a partir dos dados do simulador (`Source/VehicleSim/Public/Vehicle/`), então **os dados mandam e o modelo obedece**: se uma medida do modelo não bate com a definição do veículo, quem muda é o modelo. Se faltar uma medida nos dados, a pendência vai para a seção [Pedidos](#pedidos), não para o código.

O primeiro entregável é o **Kestrel 9**, que substituiu o foguete provisório (cilindros e cone) no M2. A ordem dos passos e o que cada um pede da arte estão no [roadmap](../Roadmap.md).

## Divisão do trabalho

O modelo e o código são feitos em paralelo, por instâncias diferentes. Para não haver conflito:

| Quem | Mexe em | Não mexe em |
|---|---|---|
| Arte | `Tools/Art/`, `Data/Gardens/`, `Content/Vehicles/`, `Content/Sites/`, `Content/Buildings/`, `Content/Environment/`, este documento (seção Pedidos e Registro) | `Source/`, `Config/`, `*.uproject`, `Tools/ue.sh`, `Tools/SimTests/` |
| Código | `Source/`, `Config/`, o resto | `Content/Vehicles/`, `Content/Sites/`, `Content/Buildings/`, `Content/Environment/` |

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
3. **Importação:** um script do editor (`Tools/Art/import_to_unreal.py`) importa os FBX para `Content/Vehicles/` e `Content/Sites/`, aplica as configurações abaixo e **verifica as medidas** (veja [Verificação](#verificação)).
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
| Estágio 1, sem motores | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Stage1` | `Top`, `Engine_00` a `Engine_08`, `Vent_1`, `Vent_2` |
| Estágio 2, sem motor | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Stage2` | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| Metade da carenagem em +Y | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Fairing_A` | — |
| Metade da carenagem em −Y | `/Game/Vehicles/Kestrel9/SM_Kestrel9_Fairing_B` | — |
| Motor de primeiro estágio | `/Game/Vehicles/Engines/SM_Harrier1` | `Exhaust` |
| Motor de vácuo | `/Game/Vehicles/Engines/SM_Harrier1Vac` | `Exhaust` |

- **Sockets** saem do Blender como empties filhos da malha, chamados `SOCKET_<nome>`, que a Unreal importa como sockets da malha estática.
  - `Top`: no eixo, em z = comprimento.
  - `Engine_NN`: no ponto de gimbal de cada motor, com o +Z do socket alinhado ao +Z da peça. `Engine_00` é o central, ou o único. Os do anel seguem em sentido anti-horário visto de cima, a partir de +X.
  - `Exhaust`: centro do plano de saída do bocal. É onde a pluma (Niagara, feita pelo código) vai se prender.
  - `Rcs_*` e `Vent_*`: os jatos de manobra e os respiros do oxigênio, com o yaw para fora do casco. O vapor dos respiros sai para baixo. As posições estão em `hull_sockets`, no `kestrel9_params.py`.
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
| `Accent`, `Livery2`, `Foil`, `Glass`, `Gloss*` | Detalhes: molduras e etiquetas, forração, mantas, lentes e pintura brilhante (desde 23/12/2026) |

- **Materiais PBR** (metallic/roughness), de preferência por parâmetro, sem textura pintada. Textura só para detalhe repetível, como rebites e soldas.
- **Nada no ar:** cada parte encosta onde deveria, como na peça de verdade. Um corrimão tem pés; um cano sai de um lugar e entra em outro, preso por braçadeiras; uma caixa assenta no casco. Os geradores conferem isso com `Tools/Art/encaixe.py`, que separa a malha em partes soltas e aponta as que ficam a mais de 2 cm de tudo, e a revisão com zoom pega o resto.
- **Nada atravessando:** uma parte encosta na outra, mas não entra nela nem a atravessa, como uma antena cortada por um guarda-corpo. A conferência de encaixe não pega isso (um tubo que entra num tambor também cruza as faces dele): os geradores conferem a colisão das peças que se movem, e a revisão com zoom confere cada cruzamento.
- **Identidade original:** é um foguete fictício. Nada de logotipos, bandeiras de agências ou pintura que copie um lançador real. A pintura de empresa vem do slot `Livery`, preenchido pelo jogo.

## Verificação

O script de importação termina com uma verificação que **falha com erro** se qualquer item abaixo não bater. Uma entrega só está pronta com ela passando.

- Limites de cada estágio e da carenagem: X e Y = diâmetro × 100 cm, Z de 0 até comprimento × 100 cm, com tolerância de 1 cm e as exceções da tabela de medidas (saliências e o bocal do estágio 2, em z negativo).
- A carenagem montada (A + B) tem os mesmos limites que um cilindro com cone de 3,66 m × 13,1 m.
- Todos os sockets da tabela de peças existem, com os nomes exatos.
- Nanite ligado, colisão ausente e só os slots de material da lista.
- As cores de vértice importadas: os materiais leem nelas a variação dos painéis (foguetes) e a secura e a sombra (vegetação).
- O bocal do Harrier-1 Vac, montado no `Engine_00` do estágio 2, não atravessa o interestágio do estágio 1 quando empilhado.

Além disso, uma **imagem de revisão** do foguete montado na plataforma, com os estágios separados lado a lado, renderizada pelo Blender em `Intermediate/Art/Imagens/revisao/foguetes/kestrel9/review.png`, para o dono do projeto aprovar o visual.

## Peças de foguete

O jogador monta o próprio foguete, no editor do M3, com peças compradas ou feitas na fábrica dele. Um foguete nosso é só um **modelo pré-definido**: uma montagem dessas mesmas peças. Por isso a arte modela peças, e não foguetes inteiros. Decisões do dono do projeto em 19/12/2026: o encaixe é por pontos definidos, e a qualidade segue o nível da fábrica.

As medidas estão em `Tools/Art/rocket_parts_params.py`, e o gerador é o `Tools/Art/build_rocket_parts.py`. Existem a **classe pequena** (`S`, 1,2 m de diâmetro), descrita a seguir, a [média](#classe-média) (`M`, 3,66 m) e a [pesada](#classe-pesada) (`H`, 5,2 m).

**Nomes:** `SM_Part_S_Q<1 a 4>_<peça>`, em `/Game/Vehicles/Parts/Small/`. São 44 assets, as mesmas 11 peças em cada qualidade:

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `Mount` | Seção dos motores do 1º estágio, com os pontos por onde a plataforma segura | 0,90 m | `Top`, `Engine_00` em diante |
| `TankS`, `TankM`, `TankL` | Tanques dos dois estágios | 1,5, 3 e 6 m | `Top`, `Vent_1`, `Vent_2` |
| `Interstage` | Interestágio, aberto em cima. Vai com o 1º estágio | 1,90 m | `Top` |
| `MountVac` | Anel do motor do 2º estágio | 0,35 m | `Top`, `Engine_00` |
| `Avionics` | Computadores, antenas, jatos de manobra e o adaptador da carga | 0,40 m | `Top`, `Rcs_1` a `Rcs_4` |
| `Fairing_A`, `Fairing_B` | Metades da carenagem, A em +Y e B em −Y | 2,60 m | — |
| `Engine`, `EngineVac` | Motores do 1º e do 2º estágio | veja abaixo | `Exhaust` |

**As regras do encaixe:**

- **Empilhar:** toda peça tem z = 0 no encaixe de baixo e o socket `Top` no de cima. Montar é pôr a origem de uma no `Top` da outra, sem girar. O conduíte, no lado −X, emenda de peça em peça.
- **Mesmo diâmetro encaixa com mesmo diâmetro**, de qualquer qualidade. Um foguete pode misturar gerações.
- **Motores:** o gimbal vai no socket `Engine_NN`. Um motor só cabe na seção da própria qualidade, porque o número e o espaço deles mudam. O de vácuo serve em qualquer `MountVac`.
- **Propelente:** tanques e motores de um estágio precisam usar o mesmo. Os de Q4 são de metano.
- **Na plataforma:** o fundo do `Mount` fica 1,20 m acima do plano dos bocais, o apoio da mesa do nível 1, com os bocais num círculo de 0,58 m de raio.
- **Limite de tamanho:** 20 m do plano dos bocais à ponta, e 2 cm de saliência, por causa das garras do mastro.

**Os pré-definidos** têm a mesma pilha, com 19,35 m: `Mount`, `TankL`, `TankM`, `Interstage`, `MountVac`, `TankM`, `Avionics` e a carenagem.

| | Q1 · Básico | Q2 · Padrão | Q3 · Avançado | Q4 · De ponta |
|---|---|---|---|---|
| Pré-definido | **Swift 1** | **Swift 5** | **Swift 9** | **Swift 7M** |
| Nível da fábrica | 1 | 1 | 2 | 3 |
| Propelente, com oxigênio líquido | querosene | querosene | querosene | metano |
| Motores do 1º estágio | 1 × Kite-1 | 5 × Shikra-1 | 9 × Hobby-1 | 7 × Besra-1 |
| Empuxo no vácuo, por motor | 208 kN | 44 kN | 25 kN | 29 kN |
| Isp no mar e no vácuo | 252 e 288 s | 270 e 303 s | 283 e 311 s | 312 e 345 s |
| Bocal: diâmetro × comprimento | 0,8 × 1,35 m | 0,34 × 0,88 m | 0,26 × 0,74 m | 0,3 × 0,82 m |
| Motor do 2º estágio | Kite-1 Vac | Shikra-1 Vac | Hobby-1 Vac | Besra-1 Vac |
| Empuxo e Isp no vácuo | 24 kN, 302 s | 25 kN, 322 s | 26 kN, 338 s | 26 kN, 368 s |
| Bocal do 2º estágio | 0,8 × 1,2 m | 0,9 × 1,25 m | 0,9 × 1,3 m | 0,9 × 1,35 m |
| Massa dos motores (1º e 2º) | 290 e 65 kg | 58 e 60 kg | 35 e 52 kg | 44 e 48 kg |
| Tanque seco, por metro | 55 kg | 50 kg | 36 kg | 36 kg |
| Propelente, por metro | 1.077 kg | 1.077 kg | 1.077 kg | 877 kg |
| `Mount`, `MountVac`, `Interstage`, `Avionics` | 150, 30, 115, 40 kg | 140, 25, 100, 35 kg | 105, 22, 76, 33 kg | 100, 19, 68, 30 kg |
| Carenagem (as duas metades) | 75 kg | 60 kg | 45 kg | 40 kg |
| **Carga a 200 km** | **120 kg** | **280 kg** | **450 kg** | **520 kg** |

- **Os números foram voados**, e não só estimados: com eles, os quatro chegam a 200 km a partir de Alcântara no simulador do jogo, com o perfil sugerido pelo pré-voo e 85 a 129 m/s de sobra.
- **Na carga máxima, nenhum aguenta perder um motor na decolagem.** Com menos carga a folga cresce; quanto, é para o código medir quando as peças entrarem nos dados.
- **O que muda de uma geração para a outra,** à vista: Q1, chapa rebitada, com longarinas por fora e bocal de tubos; Q2, anéis de alumínio soldados; Q3, fibra de carbono enrolada e bombas elétricas; Q4, pele lisa, bocal impresso e interestágio vazado, para o 2º estágio acender ainda preso.
- **Slots:** os do foguete, mais `Foil`, `Livery2`, `Accent` e a pintura brilhante.
- **Os jatos e os respiros** estão nas mesmas posições em toda qualidade, e nas três classes: `Rcs_*` a 45°, 135°, 225° e 315°, e `Vent_*` a 140° e 220°, com o yaw para fora.
- **Verificação:** no gerador, medidas, saliências, encaixe das partes, cada motor contra a peça em que se prende e o motor de vácuo com 4° de gimbal sem tocar no interestágio; na importação, encaixes, sockets, diâmetro, e a pilha montada pelos sockets dentro de 20 m.

### Classe média

Em `/Game/Vehicles/Parts/Medium/`, com 3,66 m de diâmetro: `SM_Part_M_Q<1 a 4>_<peça>`, 48 peças, mais o adaptador. O gerador é o `Tools/Art/build_rocket_parts_medium.py`, com as regras de encaixe da classe pequena.

- **O Kestrel 9 é o padrão da classe (Q2).** As peças dele, somadas, dão exatamente as massas, o propelente e os comprimentos de `ReferenceVehicles.h`, e o arquivo de medidas confere isso sozinho.
- **O Kestrel 9 que voa hoje não mudou.** O jogo continua a usar `SM_Kestrel9_*` e `SM_Harrier1*`. Trocar pelas peças é decisão do código, quando elas entrarem nos dados.
- **Comprimentos:** `Mount` 2,6 m, `MountVac` 1,1 m, `TankS` 3,3 m, `TankM` 6,7 m, `TankL` 11,6 m, `TankUpper` 10,3 m, `Interstage` 6,5 m, `Avionics` 1,2 m, `Fairing` 13,1 m.
- **`TankUpper` é só do 2º estágio:** as cargas sobre ele são menores, e por isso ele é bem mais leve que um tanque comum do mesmo tamanho.
- **A pilha dos pré-definidos**, com 66,9 m: `Mount`, dois `TankL`, `TankM`, `Interstage`, `MountVac`, `TankUpper`, `Avionics` e a carenagem.
- **Na plataforma:** o fundo do `Mount` fica 2,20 m acima do plano dos bocais, com eles num círculo de 1,76 m de raio. A saliência máxima é de 10 cm.
- **O motor de vácuo não gira dentro do interestágio.** O bocal do Harrier-1 Vac passa a 6 cm dos reforços, com 0,5° de folga. O gimbal só é liberado depois da separação.

| | Q1 · Básico | Q2 · Padrão | Q3 · Avançado | Q4 · De ponta |
|---|---|---|---|---|
| Pré-definido | **Kestrel 5** | **Kestrel 9** | **Kestrel 7** | **Kestrel 9M** |
| Propelente, com oxigênio líquido | querosene | querosene | querosene | metano sub-resfriado |
| Motores do 1º estágio | 5 × Buteo-1 | 9 × Harrier-1 | 7 × Harrier-2 | 9 × Osprey-1 |
| Empuxo no vácuo, por motor | 1.560 kN | 914 kN | 1.260 kN | 940 kN |
| Isp no mar e no vácuo | 258 e 292 s | 282 e 311 s | 307 e 334 s | 330 e 355 s |
| Bocal: diâmetro × comprimento | 1,1 × 2,5 m | 0,86 × 2,5 m | 1 × 2,5 m | 0,86 × 2,5 m |
| Motor do 2º estágio | Buteo-1 Vac | Harrier-1 Vac | Harrier-2 Vac | Osprey-1 Vac |
| Empuxo e Isp no vácuo | 820 kN, 312 s | 981 kN, 348 s | 1.000 kN, 358 s | 980 kN, 380 s |
| Bocal do 2º estágio | 2,6 × 4,6 m | 3,2 × 5,5 m | 3,2 × 5,5 m | 3,2 × 5,5 m |
| Massa dos motores (1º e 2º) | 1.150 e 900 kg | 470 e 550 kg | 620 e 520 kg | 450 e 500 kg |
| `TankS`, seco + propelente | 2.041 + 43.700 kg | 1.775 + 43.700 kg | 1.314 + 43.700 kg | 1.225 + 38.456 kg |
| `TankM`, seco + propelente | 4.140 + 88.700 kg | 3.600 + 88.700 kg | 2.664 + 88.700 kg | 2.484 + 78.056 kg |
| `TankL`, seco + propelente | 7.170 + 153.500 kg | 6.235 + 153.500 kg | 4.614 + 153.500 kg | 4.302 + 135.080 kg |
| `TankUpper`, seco + propelente | 2.650 + 92.670 kg | 2.200 + 92.670 kg | 1.580 + 92.670 kg | 1.460 + 81.500 kg |
| `Mount`, `MountVac`, `Interstage`, `Avionics` | 4.420, 420, 2.250, 930 kg | 3.400, 350, 1.900, 800 kg | 2.750, 280, 1.418, 620 kg | 2.750, 250, 1.312, 540 kg |
| Carenagem (as duas metades) | 2.300 kg | 1.900 kg | 1.500 kg | 1.350 kg |
| **Carga a 200 km** | **14,5 t** | **24 t** | **31,5 t** | **34 t** |

- **Os números foram voados** no simulador do jogo, a 200 km, saindo de Alcântara, com o perfil que o pré-voo sugere. As cargas da tabela são um pouco menores que o máximo encontrado. Como na classe pequena, com a carga no limite nenhum aguenta perder um motor na decolagem.

**O adaptador** `SM_Part_M_Adapter_S` liga a classe média, embaixo, à pequena, em cima. É um cone nervurado de 2,40 m e 260 kg, o mesmo para todas as qualidades, com o socket `Top` no encaixe de 1,2 m.

### Classe pesada

Em `/Game/Vehicles/Parts/Heavy/`, com 5,2 m de diâmetro: `SM_Part_H_Q<1 a 4>_<peça>`, 52 peças, mais o suporte lateral e o adaptador. O gerador é o `Tools/Art/build_rocket_parts_heavy.py`. O tamanho é o do foguete de projeto da plataforma de nível 3 e do galpão pesado: 110 m, com até três núcleos.

- **Comprimentos:** `Mount` 4 m, `MountVac` 1,6 m, `TankS` 6 m, `TankM` 12 m, `TankL` 17 m, `TankUpper` 20,7 m, `Interstage` 9 m, `Avionics` 1,7 m, `Fairing` 24 m, `SideNose` 6 m.
- **A pilha dos pré-definidos** é a da classe média, com 110 m: `Mount`, dois `TankL`, `TankM`, `Interstage`, `MountVac`, `TankUpper`, `Avionics` e a carenagem.
- **Na plataforma:** o fundo do `Mount` fica 3 m acima do plano dos bocais, com eles num círculo de 2,55 m de raio. A saliência máxima é de 15 cm.

**O encaixe lateral.** Com ele, as mesmas peças montam um foguete de um núcleo ou de três:

- **Um núcleo lateral** é um 1º estágio inteiro, com a ponta `SideNose` no lugar do interestágio: `Mount`, dois `TankL`, `TankM` e `SideNose`, com 56 m.
- **Os sockets `Side_A` (+Y) e `Side_B` (−Y)** ficam no casco do `Mount` (a 1,00 m do encaixe de baixo), do `Interstage` e do `SideNose` (a 0,80 m).
- **O suporte** `SM_Part_H_SideLink`, de 350 kg, vai em cada `Side_*` do núcleo central. O pivô é o casco, e ele se estende em +Y; no `Side_B`, gira 180° em torno do Z. O socket `Core` dele marca o casco do núcleo lateral, a 60 cm.
- **Posição:** o eixo do núcleo lateral fica a 5,80 m do central, na mesma altura. São quatro suportes: dois de cada lado.
- **Na separação,** os suportes saem com o núcleo lateral. O `SideNose` tem os motores que o afastam.
- **As três bases precisam ser da mesma qualidade.** Misturar motores diferentes lado a lado é regra para o código decidir.

| | Q1 · Básico | Q2 · Padrão | Q3 · Avançado | Q4 · De ponta |
|---|---|---|---|---|
| Pré-definido | **Harpia 5** | **Harpia 9** | **Harpia 7** | **Harpia 19M** |
| Propelente, com oxigênio líquido | querosene | querosene | querosene | metano sub-resfriado |
| Motores do 1º estágio | 5 × Talon-1 | 9 × Talon-2 | 7 × Talon-3 | 19 × Garra-1 |
| Empuxo no vácuo, por motor | 5.100 kN | 2.750 kN | 3.750 kN | 1.180 kN |
| Isp no mar e no vácuo | 262 e 295 s | 285 e 313 s | 310 e 336 s | 333 e 357 s |
| Bocal: diâmetro × comprimento | 1,64 × 3,4 m | 1,22 × 3,2 m | 1,5 × 3,4 m | 0,9 × 2,6 m |
| Motor do 2º estágio | Talon-1 Vac | Talon-2 Vac | Talon-3 Vac | Garra-1 Vac |
| Empuxo e Isp no vácuo | 2.500 kN, 315 s | 2.700 kN, 350 s | 2.800 kN, 360 s | 2.700 kN, 382 s |
| Bocal do 2º estágio | 3,6 × 6 m | 4,3 × 7,2 m | 4,3 × 7,2 m | 4,3 × 7,2 m |
| Massa dos motores (1º e 2º) | 3.300 e 2.200 kg | 1.350 e 1.500 kg | 1.800 e 1.350 kg | 560 e 1.300 kg |
| `TankS`, seco + propelente | 7.969 + 160.300 kg | 6.930 + 160.300 kg | 5.128 + 160.300 kg | 4.782 + 141.064 kg |
| `TankM`, seco + propelente | 15.950 + 320.600 kg | 13.870 + 320.600 kg | 10.264 + 320.600 kg | 9.570 + 282.128 kg |
| `TankL`, seco + propelente | 22.586 + 454.200 kg | 19.640 + 454.200 kg | 14.534 + 454.200 kg | 13.552 + 399.696 kg |
| `TankUpper`, seco + propelente | 10.000 + 288.000 kg | 8.400 + 288.000 kg | 6.100 + 288.000 kg | 5.700 + 253.400 kg |
| `Mount`, `MountVac`, `Interstage`, `Avionics` | 10.800, 1.050, 6.100, 2.000 kg | 9.000, 900, 5.200, 1.700 kg | 7.200, 720, 3.900, 1.350 kg | 7.000, 640, 3.600, 1.200 kg |
| Carenagem e `SideNose` | 5.900 e 2.600 kg | 4.950 e 2.200 kg | 3.900 e 1.650 kg | 3.500 e 1.500 kg |
| **Carga a 200 km, núcleo único** | **49 t** | **73 t** | **96 t** | **99 t** |
| **Carga a 200 km, três núcleos** | **105 t** | **160 t** | **208 t** | **228 t** |

- **Núcleo único:** voado no simulador do jogo, a 200 km, saindo de Alcântara.
- **Três núcleos: uma aproximação.** O simulador ainda não tem foguetes laterais. A conta usou um equivalente em série: enquanto os três queimam juntos, com o central a 55%, eles contam como um estágio só; depois que os laterais saem, o resto do central é o estágio seguinte. Os suportes ficaram de fora. O número definitivo é do código.
- Na carga máxima, nenhum dos quatro de núcleo único aguenta perder um motor na decolagem.

**O adaptador** `SM_Part_H_Adapter_M` liga a classe pesada, embaixo, à média, em cima: 3 m e 900 kg.

### Carcará

O primeiro dos modelos pré-definidos novos: um foguete pequeno de **combustível sólido**, com três motores cada vez mais finos, quatro aletas e 19,8 m. As medidas estão em `Tools/Art/carcara_params.py`, e o gerador é o `Tools/Art/build_carcara.py`. As peças ficam em `/Game/Vehicles/Parts/Carcara/`: `SM_Carcara_V<1 ou 2>_<peça>`.

| Peça | O que é | Comprimento | Diâmetro | Sockets |
|---|---|---|---|---|
| `Motor1` | 1º motor, com as bases das aletas | 8,3 m | 1,2 m | `Top`, `Exhaust`, `Fin_1`, `Fin_2`, `Fin_3`, `Fin_4` |
| `Inter12` | Saia do 1º para o 2º | 1,3 m | 1,2 para 0,94 m | `Top` |
| `Motor2` | 2º motor | 2,8 m | 0,94 m | `Top`, `Exhaust` |
| `Inter23` | Saia do 2º para o 3º | 0,9 m | 0,94 para 0,72 m | `Top` |
| `Motor3` | 3º motor | 1,9 m | 0,72 m | `Top`, `Exhaust` |
| `Inter34` | Saia do 3º para o 4º | 0,4 m | 0,72 para 0,84 m | `Top` |
| `Stage4` | Estágio líquido, com os computadores e o adaptador da carga | 0,6 m | 0,84 m | `Top`, `Exhaust`, `Rcs_1` a `Rcs_4` |
| `Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 2,4 m | 0,84 m | — |
| `Fin` | Aleta, quatro por foguete | 2,35 m de altura, 0,56 m para fora | — | — |

- **O encaixe é o das outras peças:** z = 0 embaixo e `Top` em cima, do `Motor1` à carenagem, na ordem da tabela. O bocal de cada motor faz parte dele e desce abaixo do encaixe, para dentro da saia. O topo do `Motor1` tem 1,2 m, o encaixe da classe pequena.
- **As aletas** vão nos sockets `Fin_1` a `Fin_4`. **Estes sockets têm yaw** (0°, 90°, 180° e 270°), ao contrário dos outros: a peça nasce virada para +X e usa a rotação do socket.
- **O quarto estágio é líquido** porque um motor sólido queima até o fim: ele não desliga no instante certo de entrar em órbita. O jogador não controla o empuxo dos três primeiros.

| | Carcará 1 (aço) | Carcará 2 (carbono) |
|---|---|---|
| Nível da fábrica | 1 | 2 |
| 1º motor, sólido | 360 kN; Isp 262 s (238 no mar); 11.200 kg de propelente, 1.500 kg seco | 375 kN; Isp 274 s (248 no mar); 11.800 kg de propelente, 980 kg seco |
| 2º motor, sólido | 110 kN; Isp 280 s; 3.050 kg de propelente, 390 kg seco | 115 kN; Isp 292 s; 3.050 kg de propelente, 235 kg seco |
| 3º motor, sólido | 32 kN; Isp 284 s; 1.020 kg de propelente, 130 kg seco | 34 kN; Isp 295 s; 1.090 kg de propelente, 80 kg seco |
| 4º estágio, líquido | 2,5 kN; Isp 305 s; 260 kg de propelente, 95 kg seco | 2,5 kN; Isp 315 s; 280 kg de propelente, 75 kg seco |
| Carenagem | 45 kg | 35 kg |
| **Carga a 200 km** | **75 kg** | **230 kg** |

- **Voado no simulador do jogo,** a 200 km, saindo de Alcântara, sem estrangular os motores sólidos e sem o limite de aceleração do pré-voo. A pressão dinâmica chega a 65 kPa, e a estrutura dele precisa aguentar mais que os 60 kPa do Kestrel 9.
- **Na plataforma de nível 1:** a mesa é a mesma. As garras dela ficam nas diagonais, e as aletas, nos eixos. O mastro precisa do `SM_Carcara_Collar`, uma meia-lua que preenche o vão da garra de cima, onde o foguete é fino. Ele vai preso ao mastro, em (2,9; 0; 15) a partir da dobradiça, e deita com ele. As mangueiras do mastro não chegam ao casco nos estágios finos, e um foguete sólido quase não precisa delas.
- **Verificação:** no gerador, as medidas e o foguete montado contra a mesa e o mastro de verdade, com o mastro deitando; na importação, encaixes, sockets com o yaw, saliência e altura.

### Tucano

O foguete médio de **hidrogênio**: um tanque largo coberto de espuma laranja, dois sólidos brancos ao lado e a ponta preta com o bico laranja. Tem 65 m de altura e 10,44 m de largura. As medidas estão em `Tools/Art/tucano_params.py`, e o gerador é o `Tools/Art/build_tucano.py`. As peças ficam em `/Game/Vehicles/Parts/Tucano/`: `SM_Tucano_V<1 ou 2>_<peça>`.

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `CoreTail` | Cauda do núcleo, com a placa térmica e o vão do motor | 2,6 m | `Top`, `Side_A`, `Side_B`, `Engine_00` |
| `TankLH2` | Tanque de hidrogênio, com a espuma e a tubulação de oxigênio por fora | 20 m | `Top` |
| `Intertank` | Anel entre os tanques, que recebe o empurrão dos sólidos | 2 m | `Top`, `Side_A`, `Side_B`, `Vent_1`, `Vent_2` |
| `TankLOX` | Tanque de oxigênio | 8 m | `Top` |
| `Interstage` | Interestágio, aberto em cima | 5,4 m | `Top` |
| `Upper` | 2º estágio | 8,6 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `Avionics` | Computadores e o adaptador da carga | 1,2 m | `Top` |
| `Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 15 m | — |
| `Booster` | Sólido lateral, com o bocal e a saia que apoia na mesa | 24,6 m | `Top`, `Exhaust` |
| `BoosterNose` | Ponta do sólido, com os motores que o afastam | 4 m | — |
| `CoreEngine`, `UpperEngine` | Motores de hidrogênio | 2,9 e 3,6 m | `Exhaust` |

- **Diâmetros:** 4,6 m no núcleo inteiro e na carenagem, e 2,4 m nos sólidos, com a saia de 2,84 m. São próprios do Tucano: as peças dele não encaixam nas da classe média.
- **A pilha do núcleo** segue a ordem da tabela, de `CoreTail` à carenagem, pelo `Top`. Os motores vão em `Engine_00`.
- **Os sólidos** ficam a 3,8 m do eixo, em ±Y, com o encaixe de baixo na mesma altura do `CoreTail`. O suporte `SM_Tucano_Link` vai nos sockets `Side_A` e `Side_B` do `CoreTail` e do `Intertank`: são quatro por foguete. **O `Side_B` tem yaw de 180°**, e o código usa a rotação dele.
- **Quem apoia na mesa são os sólidos,** e o núcleo fica pendurado entre eles.
- **Slot novo, `Foam`:** a espuma laranja, com o material `MI_VehicleFoam`. Ela é a cor do material, e não da empresa, e por isso não usa `Accent`.

| | Tucano 1 (padrão) | Tucano 2 (avançado) |
|---|---|---|
| Nível da fábrica | 1 | 2 |
| Cada sólido | 2.400 kN; Isp 275 s (246 no mar); 85.000 kg de propelente, 9.500 kg seco | 2.650 kN; Isp 281 s (252 no mar); 95.000 kg de propelente, 7.200 kg seco |
| Núcleo, com o motor | 1.350 kN; Isp 432 s (330 no mar); 158.000 kg de propelente, 15.500 kg seco | 1.500 kN; Isp 438 s (345 no mar); 160.000 kg de propelente, 13.200 kg seco |
| 2º estágio, com o motor | 180 kN; Isp 450 s; 26.000 kg de propelente, 3.600 kg seco | 200 kN; Isp 462 s; 28.000 kg de propelente, 3.000 kg seco |
| Carenagem | 2.300 kg | 1.800 kg |
| **Carga a 200 km** | **10 t** | **17,3 t** |
| **Carga a 800 km** | **7,4 t** | **12 t** |

- **Voado no simulador do jogo por um equivalente em série,** como os três núcleos do Harpia: enquanto os sólidos queimam, eles e o núcleo contam como um estágio só, com o Isp médio. O número definitivo depende dos estágios em paralelo no código.
- **O hidrogênio rende em órbita alta:** de 200 para 800 km, ele perde só de um quarto a um terço da carga.

**A plataforma dele** é a `SM_LaunchPad_Tucano`, em `/Game/Sites/LaunchPad/`. É a de nível 2 com outra mesa, e a `SM_LaunchPad` não mudou:

- **Iguais:** o pátio, o fosso, a torre, os para-raios, os limites, o pivô e os nomes dos sockets. O código pode trocar uma pela outra.
- **A mesa** tem um furo só para os três jatos e oito garras, quatro em volta da saia de cada sólido.
- **Os braços** são o `SM_LaunchPad_Tucano_Arm`, com 7,55 m, porque o foguete é mais largo. O `Arm_Fairing` desce de 60 para 55,5 m. Eles recolhem como os outros.
- **Uma esfera de hidrogênio** foi posta longe da de oxigênio.
- **Verificação no gerador:** o foguete montado contra a plataforma, e cada braço no curso inteiro, sem nada encostar.

### Gavião

O foguete médio robusto: um núcleo e **quatro laterais em cone que se inclinam para ele**, todos acesos no chão. Tem 54,2 m de altura na plataforma e 11,1 m de ponta a ponta das aletas. Usa querosene, e nada volta. As medidas estão em `Tools/Art/gaviao_params.py`, e o gerador é o `Tools/Art/build_gaviao.py`. As peças ficam em `/Game/Vehicles/Parts/Gaviao/`. Há uma versão só, padrão (fábrica nível 1).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_Gaviao_CoreTail` | Cauda do núcleo, com o berço de cada lateral | 2,4 m | `Top`, `Engine_00`, `Booster_1` a `Booster_4` |
| `SM_Gaviao_CoreTank` | Tanque de baixo, reto, com as conchas onde a ponta dos laterais encaixa | 16 m | `Top` |
| `SM_Gaviao_CoreFlare` | Onde o núcleo se alarga | 3,6 m | `Top` |
| `SM_Gaviao_CoreTop` | Tanque de cima | 4,6 m | `Top`, `Vent_1`, `Vent_2` |
| `SM_Gaviao_Truss` | Interestágio de treliça, aberto | 2,8 m | `Top` |
| `SM_Gaviao_Upper` | 2º estágio, com o peito barrado e a caixa de ligações | 9 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `SM_Gaviao_Avionics` | Computadores e o adaptador da carga | 1 m | `Top` |
| `SM_Gaviao_Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 12,6 m | — |
| `SM_Gaviao_Booster` | Lateral, quatro por foguete | 18,35 m | `Engine_00` a `Engine_02`, `Vent_1` |
| `SM_Gaviao_BoosterEngine` | Motor do lateral, três em cada | 1,75 m | `Exhaust` |
| `SM_Gaviao_CoreEngine`, `SM_Gaviao_UpperEngine` | Motores do núcleo e do 2º estágio | 2,3 e 2,35 m | `Exhaust` |

- **Diâmetros:** o núcleo tem 2,3 m embaixo e 3,2 m em cima; a carenagem, 4,2 m; a base de cada lateral, 3 m. São próprios do Gavião.
- **Os laterais** vão nos sockets `Booster_*` do `CoreTail`, **que têm yaw** (45°, 135°, 225° e 315°). O pivô é o centro da base, com +X para fora. Só o corpo se inclina: a base é plana, e os motores ficam na vertical.
- **A separação:** o lateral se afasta para fora e para baixo, com a ponta abrindo. O gerador confere o caminho: até 3,5 m e 25°, ele não toca no núcleo nem no vizinho.
- **O 2º motor acende antes de o núcleo se soltar,** e o jato sai pelos vãos da treliça. O escudo dourado protege o núcleo.
- **A treliça aberta cria arrasto, e a conta da carga não o inclui:** o simulador usa o diâmetro, e não os detalhes da forma. A perda deve ser pequena, porque são 2,8 m entre dois cilindros da mesma largura, num foguete de 355 t. No primeiro Quero-quero, o foguete inteiro era aberto e pesava 18 t, e por isso ele não chegaria à órbita.

| | Empuxo no vácuo | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| Cada lateral | 1.080 kN (3 × 360) | 268 s no mar, 312 s no vácuo | 42.000 kg | 3.900 kg |
| Núcleo | 1.150 kN | 258 s no mar, 320 s no vácuo | 105.000 kg | 8.300 kg |
| 2º estágio | 380 kN | 350 s no vácuo | 42.000 kg | 3.900 kg |

- **Carga: 10,4 t a 200 km e 4,1 t a 800 km,** com uma carenagem de 2 t. Ele rende bem em órbita baixa e mal em órbita alta, o contrário do Tucano.
- **Voado no simulador do jogo por um equivalente em série,** como o Tucano: enquanto os laterais queimam (119 s), eles e o núcleo contam como um estágio só, com o Isp médio. O número definitivo depende dos estágios em paralelo no código.
- **Com a carga máxima, ele não aguenta perder um motor** nessa conta: o propelente acaba antes da órbita.

**A plataforma dele** é a `SM_LaunchPad_Gaviao`, em `/Game/Sites/LaunchPad/`. É a de nível 2 com outra mesa, e a `SM_LaunchPad` não mudou:

- **Iguais:** o pátio, o fosso, a torre, os para-raios, os limites e os nomes dos sockets.
- **A mesa** tem um furo em trevo para os treze jatos e oito garras, duas na base de cada lateral. Os mastros da cauda foram para os vãos entre os laterais, e cada um abastece o núcleo e os dois vizinhos.
- **Os braços** são o `SM_LaunchPad_Gaviao_Arm`, com 7,75 m, e ficam mais baixos: `Arm_S2` a 34,12 m e `Arm_Fairing` a 46 m. O código já lê a altura dos sockets.
- **Verificação:** no gerador, medidas, os laterais contra o núcleo e entre si, o foguete contra a plataforma e os braços recolhendo, contra o foguete e contra a torre; na importação, encaixes, sockets com o yaw e os limites da plataforma.

### Jaburu

O foguete médio das **cargas volumosas**: um corpo fino de aço polido, com um colar vermelho e uma carenagem de 5,5 m, bem mais larga que ele. Tem 64,6 m de altura na plataforma, usa querosene, e nada volta. As medidas estão em `Tools/Art/jaburu_params.py`, e o gerador é o `Tools/Art/build_jaburu.py`. As peças ficam em `/Game/Vehicles/Parts/Jaburu/`. Há uma versão só, padrão (fábrica nível 1).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_Jaburu_Tail` | Cauda, com a placa dos cinco motores | 2,4 m | `Top`, `Engine_00` a `Engine_04`, `Fin_1` a `Fin_4` |
| `SM_Jaburu_Tank1` | Tanques do 1º estágio | 22,6 m | `Top`, `Vent_1`, `Vent_2` |
| `SM_Jaburu_Interstage` | Interestágio, aberto em cima | 4,2 m | `Top` |
| `SM_Jaburu_Stage2` | 2º estágio | 10,6 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `SM_Jaburu_Collar` | O colar vermelho: computadores e o adaptador largo da carga | 2,6 m | `Top`, `Payload` |
| `SM_Jaburu_Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 20 m | — |
| `SM_Jaburu_Engine` | Motor do 1º estágio, cinco por foguete | 2,6 m | `Exhaust` |
| `SM_Jaburu_UpperEngine` | Motor do 2º estágio | 3,4 m | `Exhaust` |
| `SM_Jaburu_Fin` | Aleta, quatro por foguete | 4,1 m de altura | — |

- **Diâmetros:** 3,04 m no corpo, 3,4 m na base da cauda e 5,5 m na carenagem. São próprios do Jaburu.
- **O espaço é o que ele vende:** 188 m³ no trecho reto da carenagem, contra 52 m³ do Kestrel na mesma conta.
- **As aletas** vão nos sockets `Fin_*`, **que têm yaw** (45°, 135°, 225° e 315°). O pivô é o pé da raiz, com +X para fora.
- **O vermelho do colar é do modelo,** e não da empresa (`GlossRed`): é a marca da ave. As faixas `Livery` e `Accent` mudam com a empresa.

| Estágio | Empuxo no vácuo | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| 1º | 3.800 kN (5 × 760) | 283 s no mar, 312 s no vácuo | 155.000 kg | 9.800 kg |
| 2º | 420 kN | 348 s no vácuo | 46.000 kg | 4.200 kg |

- **Carga: 7 t a 200 km e 0,8 t a 800 km,** voada no simulador do jogo, saindo de Alcântara, com uma carenagem de 4,2 t.
- **O arrasto da carenagem larga está na conta.** O simulador usa o maior diâmetro entre os estágios e não lê o da carenagem. Por isso, a simulação deu 5,5 m aos dois estágios. Com o diâmetro do corpo, a carga seria de 7,6 t.
- **Com a carga máxima, ele não aguenta perder um motor:** o propelente acaba antes da órbita.

**A plataforma dele** é a `SM_LaunchPad_Jaburu`, em `/Game/Sites/LaunchPad/`. É a de nível 2 gerada com outras medidas, e a `SM_LaunchPad` não mudou:

- **Iguais:** o pátio, o fosso, a torre, os para-raios, os limites e os nomes dos sockets.
- **A mesa** tem um furo de 4,4 m e quatro garras a 0°, 90°, 180° e 270°, entre as aletas. Os mastros da cauda chegaram mais perto da torre.
- **Dois braços diferentes,** porque o corpo é fino e a carenagem, larga: `SM_LaunchPad_Jaburu_Arm_S2`, de 8,33 m, no socket `Arm_S2` (34,12 m de altura), e `SM_LaunchPad_Jaburu_Arm_Fairing`, de 7,1 m, no `Arm_Fairing` (51,94 m).
- **Verificação:** no gerador, medidas, o foguete contra a plataforma e cada braço recolhendo, contra o foguete e contra a torre; na importação, encaixes, sockets com o yaw, os limites da plataforma e o comprimento dos braços.

### Albatroz

O foguete pesado de ponta: aço inteiriço, 7 m de diâmetro e 107 m de altura, com **os dois estágios que voltam e pousam nos braços da torre**. Decisão do dono do projeto em 19/12/2026: ele pousa na torre, e as pernas ficam para o Colibri. As medidas estão em `Tools/Art/albatroz_params.py`, e o gerador é o `Tools/Art/build_albatroz.py`. As peças ficam em `/Game/Vehicles/Parts/Albatroz/`: `SM_Albatroz_<peça>`. Há uma versão só, de ponta (fábrica nível 3).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `BoosterTail` | Saia do 1º estágio, com a placa térmica | 4,5 m | `Top`, `Engine_00` a `Engine_18` |
| `BoosterLower` | Tanque de baixo | 22 m | `Top`, `Vent_1`, `Vent_2` |
| `BoosterUpper` | Tanque de cima | 24,5 m | `Top`, `Vent_1`, `Vent_2` |
| `BoosterTop` | Topo do 1º estágio, com os pinos de captura e as grades | 6 m | `Top`, `Pin_A`, `Pin_B`, `GridFin_1` a `GridFin_4`, `Rcs_1` a `Rcs_4` |
| `HotRing` | Anel vazado da separação a quente | 2 m | `Top` |
| `ShipTail` | Saia da nave, com os seis motores por dentro | 5 m | `Top`, `Engine_00` a `_02`, `EngineVac_00` a `_02`, `Tail_A`, `Tail_B`, `Rcs_1`, `Rcs_2` |
| `ShipTank` | Tanques da nave | 17 m | `Top`, `Wing_A`, `Wing_B`, `Vent_1`, `Vent_2` |
| `ShipBay` | Porão de carga, com a porta grande, a escotilha da tripulação e os pinos | 10 m | `Top`, `Pin_A`, `Pin_B` |
| `ShipNose` | Nariz: a cabine com as janelas e o bico amarelo, curvo para a barriga, com as narinas de tubo | 13 m | `Rcs_3` a `Rcs_6` |
| `Engine`, `EngineVac` | Motores a metano, de nível do mar e de vácuo | 2,9 e 3,4 m | `Exhaust` |

- **Eixos:** −X é o lado da torre: no 1º estágio, de aço à vista; na nave, as costas brancas, cobertas de mantas, com a faixa da empresa. +X é a barriga, que enfrenta o ar na volta e leva as telhas pretas. As asas e os pinos ficam em ±Y, e a cauda em V, nas costas.
- **A nave foi redesenhada em 21/12/2026,** para não lembrar uma nave real: as asas compridas e finas da ave, com a ponta preta que dobra, o bico amarelo curvo, cujas narinas de tubo são os jatos de manobra, e a cauda em V. O diâmetro, os motores, os pinos, o porão e a escotilha não mudaram. O desenho dela está em `Tools/Art/albatroz_ship.py`.
- **Não há carenagem:** a carga vai no porão da nave. O modelo da porta é fechado.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Albatroz_Wing_A` e `_B` | `Wing_A` (+Y) e `Wing_B` (−Y), no `ShipTank` | Fixa: a asa de dentro, da raiz à dobra, com a carenagem da raiz |
| `SM_Albatroz_WingTip_A` e `_B` | `Fold`, na asa | O eixo da dobra, nas costas da asa. Gira em torno do **Z**, para as costas (−X), até 90°. O A gira com o yaw positivo, e o B, com o negativo |
| `SM_Albatroz_Elevon_A` e `_B` | `Elevon`, na asa | O tubo da dobradiça, na borda de trás. Gira em torno do **Y**, até ±25° |
| `SM_Albatroz_Tail` | `Tail_A` e `Tail_B`, no `ShipTail`, **que têm yaw** (142° e 218°) | Fixa: uma deriva da cauda em V, que se estende em +X |
| `SM_Albatroz_Rudder` | `Rudder`, na deriva | O leme, a faixa de baixo. Gira em torno do **X** do socket, até ±25° |
| `SM_Albatroz_GridFin` | `GridFin_1` a `GridFin_4`, **que têm yaw** (45°, 135°, 225° e 315°) | O eixo no casco. A peça se estende em +X e gira em torno do X do socket |

| | 1º estágio | Nave |
|---|---|---|
| Motores | 19, de 1.900 kN | 3 de mar e 3 de vácuo, de 1.750 kN |
| Isp | 327 s no mar, 350 s no vácuo | 368 s, nos de vácuo |
| Massa seca | 130.000 kg | 82.000 kg |
| Propelente | 1.650.000 kg | 560.000 kg |
| Reserva para voltar, já incluída | 115.000 kg | 24.000 kg |

- **Carga a 200 km: 34 t voltando, ou 84 t sem voltar.** Com a nave de antes, que pesava 4 t a menos, eram 38 e 88 t. A subida foi voada no simulador do jogo, com a reserva contada como massa seca, e com os seis motores da nave iguais aos de vácuo. **A volta e o pouso não foram simulados:** o simulador ainda não tem esse voo. A reserva é uma estimativa, de uns 2.100 m/s para o 1º estágio e 870 m/s para a nave.

**A plataforma dele** é a `SM_LaunchPad_Albatroz`, em `/Game/Sites/LaunchPad/`: a de nível 3, com os mesmos limites, pivô e nomes de sockets. A `SM_LaunchPad_N3` não mudou. O que é diferente:

- **A mesa** tem um lugar só, para o casco de 7 m, com oito garras.
- **Três braços na torre:** `SM_LaunchPad_Albatroz_Arm` em `Arm_S2` (70 m, o propelente da nave) e em `Arm_Fairing` (80 m), e `SM_LaunchPad_Albatroz_CrewArm` em `Arm_Crew` (89 m), de frente para a escotilha. Recolhem 70° para o −Y.
- **Os trilhos da captura,** na frente da torre, de 34 a 65 m.

| Peça da captura | Vai em | Movimento |
|---|---|---|
| `SM_LaunchPad_Albatroz_Carriage` | `Carriage`, em (-16,65; 0; 55,19) | Sobe e desce em Z. No socket, o topo dos braços está 15 cm abaixo dos pinos do 1º estágio na mesa. O curso vai de 38,4 a 64 m |
| `SM_LaunchPad_Albatroz_Catch_A` | `Catch_A`, no carro | Gira em torno do Z: 0° fechado, e yaw **positivo** até 35° para abrir |
| `SM_LaunchPad_Albatroz_Catch_B` | `Catch_B`, no carro | O espelho: abre com o yaw **negativo** |

- **Como a captura acontece:** o estágio chega entre os braços abertos, eles fecham, e os pinos (`Pin_A` e `Pin_B`) apoiam nos trilhos. O carro então desce o 1º estágio até a mesa. A nave é pega pelos pinos dela, com a base a uns 25 m do chão, e o guindaste da torre a põe em cima do 1º estágio.
- **Fora da captura,** os braços ficam abertos. Antes dela, os três braços da torre ficam recolhidos.
- **Verificação no gerador:** o foguete na mesa; os três braços recolhendo, com as pontas das asas abertas e dobradas; os de captura abrindo e fechando com o foguete na mesa e segurando a nave; o carro no curso inteiro; as pontas das asas dobrando, e os elevons e os lemes indo de −25° a 25°. Nada encosta.

### Guará

O foguete pesado **da Lua**: três estágios em degraus, escarlate com as pontas pretas, como a ave. Tem 8,4 m de diâmetro na base e 108,4 m de altura na plataforma. Nada volta. As medidas estão em `Tools/Art/guara_params.py`, e o gerador é o `Tools/Art/build_guara.py`. As peças ficam em `/Game/Vehicles/Parts/Guara/`. Há uma versão só, de ponta (fábrica nível 3).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_Guara_S1Tail` | Saia do 1º estágio, com a placa dos sete motores | 6 m | `Top`, `Engine_00` a `Engine_06`, `Fin_1` a `Fin_4` |
| `SM_Guara_S1Fuel`, `SM_Guara_S1Lox` | Tanques do 1º estágio, o de querosene e o de oxigênio | 11 e 19 m | `Top`; o de oxigênio, também `Vent_1` e `Vent_2` |
| `SM_Guara_Inter12` | Interestágio em cone, aberto em cima | 5,3 m | `Top` |
| `SM_Guara_S2Lox` | 2º estágio, embaixo, com os cinco motores | 7,5 m | `Top`, `Engine_00` a `Engine_04`, `Vent_1`, `Vent_2` |
| `SM_Guara_S2Fuel` | Tanque de hidrogênio do 2º estágio | 16,5 m | `Top`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `SM_Guara_Inter23` | Interestágio em cone, aberto em cima | 4,2 m | `Top` |
| `SM_Guara_S3` | 3º estágio, o que leva à Lua | 12,5 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `SM_Guara_Unit` | Anel dos computadores, com o suporte da carga | 1,5 m | `Top` |
| `SM_Guara_Engine`, `_Engine2`, `_Engine3` | Motores do 1º, do 2º e do 3º estágios | 3,6, 3,4 e 3,3 m | `Exhaust` |
| `SM_Guara_Fin` | Aleta, quatro por foguete | 5 m de altura | — |

**Duas cabeças, à escolha,** no `Top` do `SM_Guara_Unit`:

| Cabeça | Peças, de baixo para cima | Altura do foguete |
|---|---|---|
| Tripulada | `SM_Guara_ShipAdapter` (4,6 m), `SM_Guara_EscapeCover` (5,8 m) e `SM_Guara_EscapeTower` (11,5 m) | 108,4 m |
| De carga | `SM_Guara_Fairing_A` (+Y) e `SM_Guara_Fairing_B` (−Y), de 20 m | 106,5 m |

- **A nave de dentro** é o [Jabuti](#jabuti), no socket `Ship` do `ShipAdapter`, a 1,95 m do encaixe de baixo. O adaptador é aberto em cima, com o anel de apoio por dentro.
- **A capa e a torre de escape saem juntas,** depois da separação do 1º estágio ou numa emergência. O adaptador fica, e o desenho dele prevê quatro painéis, mas a malha é inteira.
- **Diâmetros:** 8,4 m no 1º estágio, 7,0 m no 2º e 5,4 m no 3º. São próprios do Guará.
- **As aletas** vão nos sockets `Fin_*`, **que têm yaw** (45°, 135°, 225° e 315°). O pivô é o pé da raiz, com +X para fora.
- **O escarlate é do modelo,** e não da empresa (`GlossRed`). As faixas `Livery` mudam com a empresa.

| Estágio | Motores | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| 1º, querosene | 7 × 4.200 kN no vácuo | 295 s no mar, 325 s no vácuo | 1.500.000 kg | 102.000 kg |
| 2º, hidrogênio | 5 × 1.150 kN | 440 s no vácuo | 300.000 kg | 29.000 kg |
| 3º, hidrogênio | 1 × 1.100 kN | 452 s no vácuo | 85.000 kg | 13.500 kg |

- **Carga: 45 t a caminho da Lua.** A subida até 200 km foi voada no simulador do jogo, saindo de Alcântara, com 9 t de capa e torre (ou carenagem). Nessa órbita sobram 3.430 m/s.
- **A ida à Lua é conta, e não voo:** sair da órbita de 200 km pede 3.131 m/s, o que deixa uns 300 m/s de reserva. O simulador ainda não reacende o 3º estágio.
- **Perder um motor na decolagem** não impede a chegada à órbita, com a carga máxima. Se ainda dá para ir à Lua depois disso, não foi conferido.

**A plataforma dele** é a `SM_LaunchPad_Guara`, em `/Game/Sites/LaunchPad/`: a de nível 3, com os mesmos limites, pivô e nomes de sockets. A `SM_LaunchPad_N3` não mudou. O que é diferente:

- **A mesa** tem um lugar só, para o casco de 8,4 m, com oito garras, fora do caminho das aletas.
- **Dois braços e a passarela,** cada um com o seu comprimento, porque o foguete afina em degraus. Recolhem 70° para o −Y.

| Peça | Vai em | Altura | Serve |
|---|---|---|---|
| `SM_LaunchPad_Guara_Arm_S2` | `Arm_S2` | 62 m | O 2º estágio |
| `SM_LaunchPad_Guara_Arm_S3` | `Arm_Fairing` | 80 m | O 3º estágio |
| `SM_LaunchPad_Guara_CrewArm` | `Arm_Crew` | 93 m | A escotilha da capa. **Com a carenagem de carga, fica recolhida** |

- **Verificação:** no gerador, medidas, os motores de cima dentro dos interestágios, as duas cabeças na plataforma e cada braço recolhendo, contra o foguete e contra a torre; na importação, encaixes, sockets com o yaw, a altura com cada cabeça, os limites da plataforma e o comprimento dos braços.

### Sucuri

O foguete da **maior carga de todas**: um núcleo largo, verde com as manchas da cobra, e quatro foguetes sólidos em volta. Tem 8,4 m de diâmetro no núcleo, 17,1 m de ponta a ponta dos sólidos e 109 m de altura na plataforma. Nada volta. As medidas estão em `Tools/Art/sucuri_params.py`, e o gerador é o `Tools/Art/build_sucuri.py`. As peças ficam em `/Game/Vehicles/Parts/Sucuri/`. Há uma versão só, de ponta (fábrica nível 3).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_Sucuri_CoreTail` | Saia do núcleo, com a placa dos sete motores | 6 m | `Top`, `Engine_00` a `_06`, `Booster_1` a `_4`, `Side_1` a `_4` |
| `SM_Sucuri_CoreLower` | Tanque de baixo do núcleo | 22 m | `Top`, `Vent_1`, `Vent_2` |
| `SM_Sucuri_CoreUpper` | Tanque de cima, com o cinturão dos sólidos | 24 m | `Top`, `Side_1` a `_4`, `Vent_1`, `Vent_2` |
| `SM_Sucuri_Interstage` | Interestágio, aberto em cima | 4,5 m | `Top` |
| `SM_Sucuri_S2Lower` | 2º estágio, embaixo, com os cinco motores | 8 m | `Top`, `Engine_00` a `_04` |
| `SM_Sucuri_S2Upper` | Tanque de hidrogênio do 2º estágio | 14 m | `Top`, `Rcs_1` a `_4`, `Vent_1`, `Vent_2` |
| `SM_Sucuri_Unit` | Anel dos computadores, com o suporte da carga | 1,5 m | `Top` |
| `SM_Sucuri_Fairing_A` e `_B` | Metades da carenagem (+Y e −Y) | 26 m | — |
| `SM_Sucuri_Engine`, `_Engine2` | Motores do núcleo e do 2º estágio | 3,6 e 3,4 m | `Exhaust` |
| `SM_Sucuri_BoosterAft` | Saia do sólido, que apoia na mesa | 3 m | `Top`, `Nozzle` |
| `SM_Sucuri_BoosterSegment` | Segmento do sólido, **a mesma malha quatro vezes** | 10,2 m | `Top` |
| `SM_Sucuri_BoosterNose` | Ponta do sólido, com os motores que o afastam | 8 m | — |
| `SM_Sucuri_BoosterNozzle` | Bocal do sólido | 2,2 m | `Exhaust` |
| `SM_Sucuri_Link` | Suporte entre o núcleo e um sólido, oito por foguete | 0,4 m | — |

- **Os sólidos** vão nos sockets `Booster_*` do `CoreTail`, **que têm yaw** (45°, 135°, 225° e 315°), a 6,45 m do eixo. De baixo para cima: a saia, quatro segmentos e a ponta.
- **Os suportes** vão nos sockets `Side_*` do `CoreTail` e do `CoreUpper`, também com yaw. O pivô é o casco do núcleo, com +X para fora.
- **A pele da cobra é do modelo,** e não da empresa: `GlossGreen`, `GlossYellow` e `GlossBlack`. As faixas `Livery` mudam com a empresa.
- **O espaço da carenagem:** 800 m³ no trecho reto, contra 188 m³ do Jaburu na mesma conta.

| | Empuxo no vácuo | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| Cada sólido | 16.000 kN | 248 s no mar, 278 s no vácuo | 600.000 kg | 82.000 kg |
| Núcleo, metano | 7 × 3.300 kN | 325 s no mar, 352 s no vácuo | 1.900.000 kg | 150.000 kg |
| 2º estágio, hidrogênio | 5 × 1.150 kN | 440 s no vácuo | 360.000 kg | 36.000 kg |

- **Carga: 240 t a 200 km,** saindo de Alcântara, com uma carenagem de 16 t. Sobram uns 200 m/s. São 5.430 t na decolagem.
- **Voado no simulador do jogo por um equivalente em série,** como o Tucano: enquanto os sólidos queimam (102 s), eles e o núcleo contam como um estágio só, com o Isp médio. O número definitivo depende dos estágios em paralelo no código.
- **A perda de um motor não foi conferida:** o equivalente junta todos num só.

**A plataforma dele** é a `SM_LaunchPad_Sucuri`, em `/Game/Sites/LaunchPad/`: a de nível 3, com os mesmos limites, pivô e nomes de sockets. A `SM_LaunchPad_N3` não mudou. O que é diferente:

- **A mesa** tem um furo em trevo, para o jato do núcleo e os dos quatro sólidos. São 18 garras: seis no núcleo e três em volta de cada saia.
- **Dois braços iguais,** `SM_LaunchPad_Sucuri_Arm`, em `Arm_S2` (74 m, o 2º estágio) e em `Arm_Fairing` (90 m, o ar da carenagem). Recolhem 70° para o −Y.
- **Sem passarela da tripulação:** ele só leva carga. O socket `Arm_Crew` continua lá, vazio.
- **Verificação:** no gerador, medidas, os motores de cima dentro do interestágio, os sólidos contra o núcleo, o primeiro deles também se soltando, o foguete na plataforma e os braços recolhendo, contra o foguete e contra a torre; na importação, encaixes, sockets com o yaw, a altura do núcleo e a dos sólidos, os limites da plataforma e o comprimento do braço.

### Jabuti

A primeira **nave**: a cápsula da Lua, para quatro astronautas. O casco tem escamas como as do jabuti, e os painéis solares abrem em leque. Vai dentro da ponta tripulada do [Guará](#guará). As medidas estão em `Tools/Art/jabuti_params.py`, e o gerador é o `Tools/Art/build_jabuti.py`. As peças ficam em `/Game/Vehicles/Ships/Jabuti/`.

| Peça | O que é | Tamanho | Sockets |
|---|---|---|---|
| `SM_Jabuti_Capsule` | A cápsula, que volta à Terra, com o escudo térmico embaixo | 3,4 m de altura com o encaixe, 4,3 m de diâmetro com as escamas | `Dock`, `Rcs_1` a `Rcs_4` |
| `SM_Jabuti_Service` | O módulo de serviço: tanques, radiadores e jatos. Fica para trás antes da volta | 2,75 m de altura | `Top`, `Engine_00`, `Wing_A`, `Wing_B`, `Rcs_1` a `Rcs_4`, `Vent_1` a `Vent_4` |
| `SM_Jabuti_Engine` | O motor do serviço | 1,75 m | `Exhaust` |
| `SM_Jabuti_WingArm` | Braço de um painel, com o tambor do leque | 3,1 m | `Gore_00` a `Gore_11` |
| `SM_Jabuti_WingGore` | Um gomo do leque, **a mesma malha doze vezes em cada painel** | 2,1 m | — |

- **Eixos:** +X é a frente, com as duas janelas. −X é a escotilha, de frente para a passarela da torre. Os painéis saem em ±Y.
- **A cápsula** vai no socket `Top` do serviço, e o `Engine`, no `Engine_00`. **O escudo desce 31 cm abaixo da base dela,** para dentro do serviço.
- **Onde ela vai no Guará:** o serviço, no socket `Ship` do `SM_Guara_ShipAdapter`, que agora é aberto em cima e tem o anel em que a nave apoia.

**Como os painéis abrem:**

| Movimento | Peça | Pivô | Dobrado | Aberto |
|---|---|---|---|---|
| 1. O braço levanta | `WingArm`, em `Wing_A` e `Wing_B`, **que têm yaw** (90° e 270°) | O socket, em torno do Y local | Braço para baixo, rente ao casco (a ponta do +X aponta para −Z) | Braço na horizontal, sem rotação |
| 2. O leque abre | `WingGore`, em `Gore_00` a `Gore_11`, **que têm yaw** | O centro do tambor, em torno do Z local | Os doze a 180°, um sobre o outro | Cada um no yaw do seu socket, de 30° em 30° |
| 3. O painel segue o Sol | `WingArm` | O mesmo socket, em torno do X local | — | Qualquer ângulo: as células olham para o +Z do braço. **Os dois lados giram em sentidos opostos:** com +90° no `Wing_A` e −90° no `Wing_B`, os dois olham para o +X da nave |

| Massa e motor (proposta) | |
|---|---|
| Cápsula | 9.000 kg |
| Módulo de serviço, vazio | 6.000 kg |
| Propelente | 12.200 kg |
| Motor | 90 kN, Isp de 325 s |

- **São 27,2 t no total.** O Guará leva 45 t a caminho da Lua, e sobram 17,8 t para um módulo de pouso.
- **O serviço muda a velocidade da nave em 1.900 m/s.** Entrar na órbita da Lua e sair dela pede, em números redondos, 900 m/s cada. É conta, e não voo: o simulador ainda não vai à Lua.
- **Verificação:** no gerador, a nave dobrada dentro da ponta do Guará, com pelo menos 5 cm de folga, e o braço e o leque abrindo passo a passo, sem tocar na nave; na importação, sockets com o yaw, alturas e o lugar da cápsula no Guará, pelos encaixes.

### Tatu

A cápsula pequena, para **dois astronautas em órbita**: um ovo com a carapaça em cintas laranja e pretas, como a do tatu-bola. Vai dentro da carenagem do Kestrel 9, no mesmo flange do Mirante-1. As medidas estão em `Tools/Art/tatu_params.py`, e o gerador é o `Tools/Art/build_tatu.py`. As peças ficam em `/Game/Vehicles/Ships/Tatu/`.

| Peça | O que é | Tamanho | Sockets |
|---|---|---|---|
| `SM_Tatu_Capsule` | A cápsula, que volta à Terra, com o escudo térmico embaixo | 2,9 m de altura com o encaixe, 3,2 m de diâmetro | `Dock`, `Rcs_1` a `Rcs_4` |
| `SM_Tatu_Service` | O módulo de serviço, com os quatro motores. Fica para trás antes da volta | 2,35 m de altura, 2,56 m de diâmetro | `Top`, `Exhaust_00` a `_03`, `Wing_A`, `Wing_B`, `Rcs_1` a `Rcs_4`, `Vent_1`, `Vent_2` |
| `SM_Tatu_WingArm` | A junta que gira a asa | 9 cm | `Panel_1` |
| `SM_Tatu_WingPanel_1`, `_2` e `_3` | As três folhas de cada asa, **as mesmas malhas dos dois lados** | 1 m cada | `Panel_2` na folha 1, `Panel_3` na folha 2 |

- **Eixos:** +X é a frente, com as duas janelas. −X é a escotilha, do lado da torre. Os painéis saem em ±Y.
- **O z = 0 do serviço é a interface de carga:** vai no socket `Top` do `SM_Kestrel9_Stage2`, como o Mirante-1. A cápsula vai no `Top` do serviço, e o escudo dela desce 23 cm abaixo da base.
- **Os motores são parte da malha do serviço.** Os sockets `Exhaust_*` marcam a saída de cada um.

**Como os painéis abrem,** em sanfona. `α` vai de 90° (dobrado) a 0° (aberto):

| Peça | Vai em | Giro em torno do Y local |
|---|---|---|
| `WingArm` | `Wing_A` e `Wing_B`, **que têm yaw** (90° e 270°) | Não dobra. Gira em torno do X local, para o Sol, **em sentidos opostos dos dois lados** |
| `WingPanel_1` | `Panel_1` | α: a ponta do +X vai para −Z |
| `WingPanel_2` | `Panel_2` | 2α, no sentido contrário |
| `WingPanel_3` | `Panel_3` | 2α, no sentido da primeira |

| Massa e motor (proposta) | |
|---|---|
| Cápsula | 3.000 kg |
| Módulo de serviço, vazio | 800 kg |
| Propelente | 500 kg |
| Isp | 310 s |

- **São 4,3 t no total.** O Kestrel 9 leva 10 t a 200 km.
- **O serviço muda a velocidade da nave em 380 m/s,** o que basta para se aproximar de uma estação e voltar. É conta, e não voo.
- **Não há escape de emergência.** Dentro da carenagem, a tripulação não tem como fugir de uma falha na subida. O GDD prevê o aborto com torre de escape, e a decisão está nos Pedidos.
- **Verificação:** no gerador, a nave dobrada no espaço da carenagem, as folhas abrindo passo a passo sem se tocar, e a asa girando sem bater na nave; na importação, sockets com o yaw, alturas e o espaço da carenagem.

### Quero-quero Lunar

O módulo de pouso na Lua, para **dois astronautas**. É o terceiro uso do desenho do Quero-quero: os tanques redondos à vista, porque lá não há ar para atrapalhar. Tem um estágio só: desce, sobe inteiro e pode ser reabastecido. As medidas estão em `Tools/Art/quero_lunar_params.py`, e o gerador é o `Tools/Art/build_quero_lunar.py`. As peças ficam em `/Game/Vehicles/Ships/QueroQueroLunar/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_QueroLunar_Body` | O quadro com os quatro tanques, o convés, a escada e a cabine | `Dock`, `Engine_00`, `Leg_1` a `_4`, `Brace_1` a `_4`, `Wing_A`, `Wing_B`, `Rcs_1` a `_4`, `Vent_1`, `Vent_2` |
| `SM_QueroLunar_Engine` | O motor, que desce e sobe. **O `Engine_00` tem yaw de 50°,** para a bomba ficar entre dois tanques | `Exhaust` |
| `SM_QueroLunar_Leg` | Perna com o amortecedor e a sapata, quatro por nave | — |
| `SM_QueroLunar_BraceA` e `BraceB` | Os dois elos do braço que trava a perna, quatro de cada | `Knee`, no `BraceA` |
| `SM_QueroLunar_WingArm`, `WingPanel_1` e `WingPanel_2` | Os painéis, como os do [Tatu](#tatu), com duas folhas | `Panel_1` no braço, `Panel_2` na folha 1 |
| `SM_QueroLunar_Cradle` | O berço, que fica no foguete | `Ship` |

- **Eixos:** +X é a frente, com a porta e a escada. Os painéis saem em ±Y. **O z = 0 do corpo é o chão,** com as pernas abertas. Ele tem 5,7 m de altura e 7,5 m de ponta a ponta das sapatas.
- **Onde viaja:** na carenagem de carga do Guará. O berço vai no `Top` do `SM_Guara_Unit`, e o corpo, no `Ship` do berço.

**Como as pernas abrem.** Todos os giros são em torno do Y local, em graus, e os sockets `Leg_*` e `Brace_*` **têm yaw** (45°, 135°, 225° e 315°). O `BraceA` vai no `Brace_*`, e o `BraceB`, no `Knee` do `BraceA`:

| Aberta | `Leg` | `BraceA` | `BraceB`, em relação ao `BraceA` |
|---|---|---|---|
| 0% | 25,1° | 124,6° | −155,4° |
| 25% | 18,8° | 88,3° | −133,8° |
| 50% | 12,6° | 64,1° | −107,4° |
| 75% | 6,3° | 40,7° | −74,5° |
| 100% | 0,0° | 0,5° | −5,0° |

- **Entre uma linha e outra, o código resolve o joelho:** a ponta do `BraceB` precisa cair no pino da perna, a 55% do caminho do quadril ao tornozelo. É o problema clássico de dois ossos, com elos de 41,3 cm. A conta está em `brace_angles`, no arquivo de medidas.
- **Os painéis:** a folha 1 gira de 90° (dobrada) a 0°, e a 2, de −180° a 0°. O `WingArm` gira em torno do X, **em sentidos opostos dos dois lados**.

| Massa e motor (proposta) | |
|---|---|
| Nave vazia, com a tripulação | 3.000 kg |
| Propelente | 7.100 kg |
| Motor | 40 kN, Isp de 325 s |

- **Ele muda a própria velocidade em 3.870 m/s.** Descer da órbita da Lua e subir de volta pede, em números redondos, 1.900 m/s cada. É conta, e não voo.
- **Pesa 10,1 t.** O Guará leva 45 t a caminho da Lua: sobra lugar para o que o freia na chegada, que ainda não existe.
- **Verificação:** no gerador, as pernas abrindo em onze passos, com a ponta do braço no pino e sem nada se tocar; as sapatas no chão; os painéis abrindo e girando; o motor; e a nave dobrada no berço, dentro da carenagem do Guará. Na importação, sockets com o yaw, as sapatas no chão e a altura na carenagem.

### Caranguejeira

O módulo que pousa a **carga pesada** na Lua: um corpo de 12 faces sobre seis patas, com os joelhos mais altos que ele, e a carga pendurada embaixo. No chão, guinchos descem a carga, um módulo inteiro da base, sem guindaste. Não leva tripulação. As medidas estão em `Tools/Art/caranguejeira_params.py`, e o gerador é o `Tools/Art/build_caranguejeira.py`. As peças ficam em `/Game/Vehicles/Ships/Caranguejeira/`, e as do estágio de frenagem, em `/Game/Vehicles/Ships/LunarBrake/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Caranguejeira_Body` | O corpo com os três tanques (metano e oxigênio), os suportes do quadril, os guinchos, as travas da carga e o convés | `Engine_00` a `_05`, `Leg_1` a `_6`, `Winch_1` a `_6`, `Rcs_1` a `_3`, `Vent_1`, `Vent_2` |
| `SM_Caranguejeira_Engine` | Um dos seis motores, **com o bocal inclinado 14° para fora** já na malha: o jato não bate na carga | `Exhaust`, na saída inclinada |
| `SM_Caranguejeira_Thigh` | A coxa: o tambor do quadril e duas longarinas, abertas embaixo para a canela dobrar entre elas | `Knee` |
| `SM_Caranguejeira_Shin` | A canela, com o tambor do joelho, o amortecedor e o garfo do tornozelo | `Ankle` |
| `SM_Caranguejeira_Foot` | O pé, com a sapata | — |
| `SM_Caranguejeira_Cable` | **Um metro** de cabo, do pivô para baixo. O código estica a peça em Z, de cada `Winch_*` até o `Lift_*` da carga | — |
| `SM_Caranguejeira_Module` | A carga de exemplo: um módulo de habitação da base, com os pés e os olhais | `Lift_1` a `_6` |
| `SM_Caranguejeira_Cradle` | O berço, que fica no estágio de frenagem: doze tirantes em volta da carga, até o fundo do corpo | `Ship` |
| `SM_LunarBrake_Stage` | O estágio de frenagem: quatro tanques em cápsula, a saia que esconde o motor e os jatos | `Top`, `Engine_00`, `Rcs_1` a `_4` |
| `SM_LunarBrake_Engine` | O motor do estágio | `Exhaust` |

- **Eixos:** +X é a frente. **O z = 0 do corpo é o chão,** com as patas abertas. Ela tem 10,5 m de altura e 15 m de ponta a ponta das sapatas. Os sockets `Engine_*`, `Leg_*`, `Winch_*`, `Rcs_*`, `Vent_*` e `Lift_*` **têm yaw**, para fora: os motores e os guinchos ficam a 0°, 60°, 120°…, e as patas, a 30°, 90°, 150°….
- **A carga presa** fica com o fundo a 1,35 m do chão, e o topo encostado nas travas do corpo. Os cabos saem das polias (`Winch_*`, a 5,46 m) e descem até os olhais (`Lift_*`). Com a carga presa, cada cabo tem 4 cm.
- **Onde viaja:** na carenagem da Sucuri. O estágio vai no topo do `SM_Sucuri_Unit` (o anel dele assenta no suporte da carga), o berço no `Top` do estágio, e o corpo no `Ship` do berço, com a carga presa e as patas dobradas. A pilha tem 13,3 m, e a carenagem, 16 m retos.

**Como as patas abrem.** Cada pata gira em três juntas, sempre em torno do Y local, em graus: a coxa no `Leg_*`, a canela no `Knee` da coxa, e o pé no `Ankle` da canela. Dobradas, as coxas sobem quase em pé, as canelas descem retas por fora do corpo, e os pés ficam de lado, colados nelas:

| Aberta | `Thigh` | `Shin`, em relação à coxa | `Foot`, em relação à canela |
|---|---|---|---|
| 0% | −39,6° | 53,7° | −104,2° |
| 25% | −29,7° | 40,3° | −78,1° |
| 50% | −19,8° | 26,9° | −52,1° |
| 75% | −9,9° | 13,4° | −26,0° |
| 100% | 0° | 0° | 0° |

- **No chão de verdade, as três juntas servem para acertar cada pé no terreno:** o quadril e o joelho levam o tornozelo ao chão, e o pé gira para a sapata deitar. É o mesmo problema de dois ossos do [Quero-quero Lunar](#quero-quero-lunar), com a coxa de 2,63 m e a canela de 7,76 m.
- **Os motores das juntas são tambores,** e não cilindros hidráulicos: a coxa gira só 40°, e um cilindro entre o corpo e ela quase não mudaria de comprimento.

| Massa e motores (proposta) | Caranguejeira | Estágio de frenagem |
|---|---|---|
| Vazia | 9.500 kg | 2.800 kg, mais 600 kg do berço |
| Propelente | 23.500 kg (metano e oxigênio) | 19.000 kg (hipergólico) |
| Carga | 20.000 kg | — |
| Motores | 6 × 30 kN, Isp de 350 s, estranguláveis | 1 × 100 kN, Isp de 325 s |

- **A viagem:** a Sucuri põe 75 t a caminho da Lua; voada no simulador, ela leva 80 t, com 3.406 m/s de sobra a 200 km, e a ida à Lua pede 3.131. O estágio freia a pilha em 925 m/s, para ela ficar em órbita da Lua, e é descartado com o berço. A Caranguejeira desce sozinha, com 2.011 m/s (4.274 m/s sem carga). Descer da órbita baixa pede, em números redondos, 1.950 m/s. É conta, e não voo.
- **O mesmo estágio serve ao Quero-quero Lunar,** com menos propelente: com ele, a frenagem tem 2.800 m/s de sobra. Falta a peça de ligação com o suporte de carga do Guará, que é mais estreito que o da Sucuri.
- **Verificação:** no gerador, os seis motores contra o corpo; as patas abrindo em onze passos, peça contra peça, contra o corpo e contra os motores; as sapatas no chão; a carga presa e no chão sem tocar em nada; e a pilha na carenagem da Sucuri, com o raio, a folga (19 cm) e os encaixes. Na importação, os sockets com o yaw, as sapatas no chão, a carga presa abaixo do corpo e a altura da pilha.

### Saúva

O **cargueiro de contêineres**: uma espinha fina de treliça que leva seis contêineres trocáveis, maiores que ela, em dois anéis de três. Embaixo, o módulo de propulsão, com o motor, quatro tanques de hipergólico e o anel dos jatos; em cima, a cabeça preta, com as câmeras de aproximação, as antenas de formiga e o encaixe de acoplamento. Abastece estações em órbita baixa e queima na volta, sem tripulação. As medidas estão em `Tools/Art/sauva_params.py`, e o gerador é o `Tools/Art/build_sauva.py`. As peças ficam em `/Game/Vehicles/Ships/Sauva/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Sauva_Body` | O anel que prende no Jaburu, a treliça em cone, os tanques, o anel dos jatos, a espinha com as garras e os engates, e a cabeça | `Engine_00`, `Container_1` a `_6`, `Wing_A`, `Wing_B`, `Rcs_1` a `_8`, `Vent_1`, `Vent_2`, `Dock` |
| `SM_Sauva_Engine` | O motor, com o gimbal na origem | `Exhaust`, a 1,32 m abaixo |
| `SM_Sauva_WingArm` | O braço do painel: a junta que gira para o Sol, a viga e o garfo do cotovelo | `Leaf` |
| `SM_Sauva_WingLeaf` | A folha, de 5 m por 1,8 m, com a nervura e as células | — |
| `SM_Sauva_Container_Pressurized` | O contêiner branco, pressurizado, com a porta, as trancas e os corrimãos | — |
| `SM_Sauva_Container_Livery` | O mesmo, na cor da empresa | — |
| `SM_Sauva_Container_Tank` | O tanque amarelo, na armação com diagonais, com o painel de engates na face de fora | — |
| `SM_Sauva_Container_Open` | O aberto, de armação verde, com duas prateleiras de experimentos, um sensor e uma antena | — |

- **Eixos:** **o z = 0 é o plano do anel que prende no adaptador do Jaburu**, no socket `Payload` do `SM_Jaburu_Collar`. +X é a frente, para onde apontam as antenas. A nave tem 11,2 m até o topo do encaixe e 11,6 m até a ponta das antenas.
- **Os contêineres** medem 1,45 m para fora, 1,95 m em volta e 2,95 m de altura (8,3 m³ cada, 50 m³ nos seis). A origem é o centro, com +X para fora; os seis `Container_*` do corpo estão nesse centro, com o yaw para fora (0°, 120° e 240° embaixo; 60°, 180° e 300° em cima). Todos os tipos têm a mesma face de dentro, com os encaixes das quatro garras e o engate, e o pino do braço da estação no teto. Qualquer tipo serve em qualquer lugar.
- **Os painéis:** o `WingArm` vai no `Wing_*` (yaw 0° e 180°) e gira em torno do X local para seguir o Sol, em sentidos opostos dos dois lados. A `WingLeaf` vai no `Leaf` do braço e gira em torno do Y local: **−90° dobrada** (em pé, colada aos contêineres) e **0° aberta**.
- **Onde viaja:** na carenagem do Jaburu, com os painéis dobrados. A menor folga é de 8 cm, na ponta das folhas, e a folha dobrada passa a 6 cm dos contêineres.

| Massa e motor (proposta) | Saúva |
|---|---|
| Vazia | 2.400 kg |
| Propelente | 1.100 kg (hipergólico) |
| Carga | até 3.500 kg, os seis contêineres cheios |
| Motor | 1, com Isp de 320 s |

- **A viagem:** o Jaburu leva 7 t a 200 km, e ela pesa 7 t. Daí sobe sozinha até a estação, perto de 400 km, com 536 m/s cheia (cerca de 115 m/s para subir, mais o encontro e a queima de volta). É conta, e não voo.
- **Verificação:** no gerador, o motor contra o corpo; os quatro tipos em cada um dos seis lugares, contra o corpo e entre si; os painéis abrindo em doze passos e girando até 180°, contra a nave carregada; e a nave dobrada na carenagem do Jaburu, com a folga. Na importação, os sockets com o yaw, o anel em z = 0, a saída do bocal, a altura na carenagem e a medida dos contêineres.

### Capivara

O **rebocador reutilizável entre a Terra e a Lua**, que mora no espaço: um barril de tanques de metano e oxigênio, com 6 m de diâmetro e 16,4 m até o topo do encaixe do focinho. Sobe uma vez, inteira, na carenagem da Sucuri, e depois é reabastecida em órbita. No dorso, três berços com o encaixe de acoplamento, onde as outras naves se prendem para a viagem; no focinho, o encaixe principal, os olhos (as câmeras), os faróis e as orelhas (as antenas); dos lados, os radiadores em sanfona; atrás, os quatro motores e os dois painéis em leque. Não leva tripulação. As medidas estão em `Tools/Art/capivara_params.py`, e o gerador é o `Tools/Art/build_capivara.py`. As peças ficam em `/Game/Vehicles/Ships/Capivara/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Capivara_Body` | O casco, a traseira com a placa dos motores, os três berços, as dobradiças dos radiadores, os mastros das orelhas, os garfos dos leques, os jatos, os olhos, o engate de abastecimento e o encaixe do focinho | `Dock`, `Engine_1` a `_4`, `Cradle_1` a `_3`, `Radiator_A1` a `_A4` e `_B1` a `_B4`, `Ear_1`, `Ear_2`, `Wing_A`, `Wing_B` |
| `SM_Capivara_Engine` | Um dos quatro motores, com o gimbal na origem | `Exhaust`, a 1,90 m abaixo |
| `SM_Capivara_Adapter` | O adaptador, que fica no foguete: o cone curto do suporte da Sucuri até a traseira, com o anel de separação e as molas | `Ship`, no topo |
| `SM_Capivara_RadiatorInner` | A folha de dentro de um radiador, com as juntas da ponta, onde a de fora gira | `Leaf` |
| `SM_Capivara_RadiatorOuter` | A folha de fora | — |
| `SM_Capivara_Ear` | A orelha: a junta, o braço e a antena | — |
| `SM_Capivara_WingArm` | O braço do leque, com o tambor | `Gore_00` a `_11` |
| `SM_Capivara_WingGore` | Um gomo do leque, de 2,6 m de raio | — |

- **Eixos:** **+Z é o eixo da nave**, com o focinho em cima, **z = 0 é o plano da traseira**, que assenta no topo do adaptador, e **o dorso, com os berços, fica em +X**. Os radiadores saem em ±Y e dobram para a barriga (−X).
- **Na Sucuri:** o adaptador vai no topo do `SM_Sucuri_Unit` (o suporte da carga, o mesmo plano da base da carenagem), e a nave no `Ship` dele, com tudo dobrado. A menor folga até a carenagem é de 14 cm, e os bocais passam a 25 cm do adaptador.
- **As naves presas no dorso:** cada berço tem o encaixe de acoplamento a 3,48 m do eixo, virado para +X. A nave presa fica com o encaixe dela de frente para o do berço, 43 cm mais para fora (os anéis macios se tocam, e as pétalas se cruzam), com o eixo dela para −X. O gerador confere o Jabuti e o Quero-quero Lunar, com os painéis abertos: **os dois cabem em qualquer berço, e dois Quero-quero Lunar em quaisquer dois; dois Jabutis, só nos berços 1 e 3.** A Saúva não se prende: as antenas dela passam do encaixe e batem no berço. A Caranguejeira não tem encaixe.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Capivara_RadiatorInner` | `Radiator_*` | A dobradiça, no eixo Z local. Aberta, a folha sai para fora do casco (0°). **Dobrada, gira 90° para a barriga:** no lado B, −90° em Z; **no lado A, +90° em Z e a folha vai virada 180° em X**, para as duas dobrarem por fora do casco nos dois lados |
| `SM_Capivara_RadiatorOuter` | `Leaf` da folha de dentro | Gira em Z: **0° aberta**, na continuação da de dentro, e **180° dobrada**, deitada por fora dela. No movimento, as duas giram juntas: a de dentro `±90° × (1 − u)` e a de fora `180° × (1 − u)`, de u = 0 (dobrado) a 1 |
| `SM_Capivara_Ear` | `Ear_1` e `Ear_2` | Gira em Z, na ponta do mastro, até ±60° |
| `SM_Capivara_WingArm` | `Wing_A` e `Wing_B` (60° e 300°) | Gira em Y: **−90° dobrado** (deitado no casco, para o focinho) e 0° aberto; depois gira em X para seguir o Sol, em sentidos opostos dos dois lados |
| `SM_Capivara_WingGore` | `Gore_*` do braço | Como no Jabuti: fechados, todos a 180°; abertos, cada um no yaw do socket |
| `SM_Capivara_Engine` | `Engine_*` | O gimbal, na origem |

| Massa e motores (proposta) | Capivara |
|---|---|
| Vazia | 22.000 kg |
| Propelente | até 120.000 kg (metano e oxigênio, 144 m³) |
| Motores | 4, com Isp de 370 s |
| Adaptador | fica no foguete |

- **A viagem:** são 142 t, e a Sucuri leva 240 t a 200 km. Cheia, ela muda a velocidade em 6,8 km/s sozinha e em 4,5 km/s com um Jabuti preso (27 t): dá a ida da órbita da Terra até a da Lua, que pede uns 4 km/s, e a volta vazia. É conta, e não voo.
- **Verificação:** no gerador, o encaixe de cada peça; os motores encostando na placa sem atravessar; a nave assentada no adaptador; as duas folhas de cada radiador abrindo em doze passos, contra o casco e uma contra a outra; os leques levantando, abrindo e girando até 180°, contra a nave aberta; as antenas girando; o Jabuti e o Quero-quero Lunar em cada berço e aos pares; e a nave dobrada na carenagem da Sucuri, com a folga. Na importação, os sockets com o yaw, as alturas, o adaptador e as medidas das folhas.

### Jacaré-açu

A **nave da viagem a Marte**, para seis astronautas: um corpo comprido e baixo, de 42 m por 6,8 m, com a barriga de telhas pretas e o dorso coberto por uma couraça de placas. Fica em órbita e nunca pousa; quem desce em Marte é o Teiú, que viaja preso na sela do dorso. É montada em órbita com **três módulos**, cada um lançado numa Sucuri e levado ao lugar pela Capivara. As medidas estão em `Tools/Art/jacareacu_params.py`, e o gerador é o `Tools/Art/build_jacareacu.py`. As peças ficam em `/Game/Vehicles/Ships/JacareAcu/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_JacareAcu_Tail` | A cauda, de 15 m: os tanques de oxigênio e de parte do metano, o vão dos motores, as placas com aletas (os radiadores), os engates de abastecimento dos lados e o mastro da antena | `Next`, `Dock_Front`, `Engine_1` a `_3`, `Wing_A`, `Wing_B`, `Antenna` e os da barriga |
| `SM_JacareAcu_Mid` | O meio, de 15 m: o tanque com o resto do metano atrás, a habitação na frente, as placas de água, a sela do Teiú e o apoio de trás dele | `Next`, `Dock_Rear`, `Dock_Front`, `Wing_A`, `Wing_B`, `Saddle`, `Latch_1` a `_4` e os da barriga |
| `SM_JacareAcu_Head` | A cabeça, de 12 m: a cabine com as janelas, os olhos (as cúpulas de observação), o porto do dorso, a moldura da câmara de ar e os jatos do focinho | `Dock_Rear`, `Dock_Top`, `Hatch` e os da barriga |
| `SM_JacareAcu_Engine` | Um dos três motores, com o gimbal na origem | `Exhaust`, a 1,90 m abaixo |
| `SM_JacareAcu_WingArm` | O braço do painel solar, que gira no ombro | `Panel_1` |
| `SM_JacareAcu_WingPanel_1` a `_4` | As quatro folhas de cada painel, de 2,8 m por 1,9 m | `Panel_2` a `_4`, na folha anterior |
| `SM_JacareAcu_SaddleLatch` | Uma das quatro almofadas da sela: a haste com um rolo de borracha, que encosta nas telhas do Teiú | — |
| `SM_JacareAcu_Hatch` | A porta da câmara de ar | — |
| `SM_JacareAcu_Antenna` | A antena de Marte | — |
| `SM_JacareAcu_BellyDoor_A` e `_B` | As duas portas do vão da barriga, com as telhas por fora. As mesmas nos três módulos | — |
| `SM_JacareAcu_BellyRing` | O anel que sai do vão e assenta na junta do berço da Capivara. O mesmo nos três módulos | — |
| `SM_JacareAcu_AdapterTail` | O adaptador da cauda, que fica no foguete, com 2,10 m | `Ship`, no topo |
| `SM_JacareAcu_AdapterModule` | O adaptador do meio e da cabeça, com 1,00 m | `Ship`, no topo |

- **Eixos:** **+Z é o eixo da nave**, com o focinho em cima; **a barriga é +X e o dorso é −X**, como na Arraia (na Capivara é o contrário). Cada módulo tem a origem no próprio plano de trás.
- **A montagem:** o módulo seguinte vai no `Next` do anterior, sem giro: a cabeça no meio, o meio na cauda. As bordas dos cascos se tocam nesse plano, e os encaixes ficam 21,5 cm para dentro, no fundo de um rebaixo. O encaixe da face de trás é girado meia volta, para as pétalas dos dois se cruzarem.
- **Quem se prende nela:** a Capivara, pelo focinho, em qualquer face (`Dock_Rear`, `Dock_Front`) ou no porto da cabeça (`Dock_Top`), e o Jabuti, no porto. As bases dos dois encaixes ficam a 43 cm. `Dock_Front` olha para +Z, `Dock_Rear` para −Z, e `Dock_Top` e `Saddle` para −X: os sockets só têm yaw.
- **Na montagem, cada módulo viaja nas costas da Capivara,** de barriga para baixo e com o focinho para o mesmo lado. A Capivara fica girada 180° em Z em relação a ele, com a placa do berço a 50 cm da barriga e o centro do `Cradle_*` na altura do `BellyRing` do módulo. A cauda e o meio vão no `Cradle_2`, e a cabeça, no `Cradle_1`.
- **O encaixe da barriga** fica num vão do escudo térmico, de 1,5 m por 1,4 m, coberto por duas portas de telhas. Só abre na montagem, em órbita da Terra: na viagem fica fechado, para o escudo estar inteiro na hora de frear.
- **O espaço do Teiú:** no dorso, de 10.6 a 30.0 m da nave montada, nada passa de 3.73 m do eixo, a não ser o encaixe da sela, as almofadas e o apoio de trás. O lugar exato dele está em [Teiú](#teiú). Com ele preso, o porto da cabeça continua livre para o Jabuti.
- **Na Sucuri:** cada módulo vai dobrado, com as almofadas da sela deitadas, no `Ship` do adaptador, que vai no topo do `SM_Sucuri_Unit`. O módulo fica 45 cm deslocado para a barriga, para o meio da seção cair no eixo do foguete. As folgas até a carenagem são de 13 cm na cauda, 14 cm no meio e 49 cm na cabeça.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_JacareAcu_WingArm` | `Wing_A` e `Wing_B` | Gira em X para seguir o Sol, em sentidos opostos dos dois lados, a volta toda, só com o painel aberto |
| `SM_JacareAcu_WingPanel_1` | `Panel_1` do braço | Gira em Y: 0° aberta e **90° dobrada**, deitada no lado do casco, para a cauda |
| `SM_JacareAcu_WingPanel_2`, `_3` e `_4` | `Panel_*` da folha anterior | Giram em Y: 0° abertas e **−180°, 180° e −180° dobradas**, em sanfona. As quatro se movem juntas, cada uma na mesma fração do seu ângulo |
| `SM_JacareAcu_SaddleLatch` | `Latch_*` | Gira em Z: 0° em pé, encostada no Teiú, e 90° deitada para fora: **−90° nas `Latch_1` e `_2`** (o lado +Y) e **+90° nas `_3` e `_4`** |
| `SM_JacareAcu_Hatch` | `Hatch` | A dobradiça, na borda de baixo. Gira em Z: 0° fechada e **−110° aberta** |
| `SM_JacareAcu_Antenna` | `Antenna` | Gira em X, em volta do mastro, a volta toda |
| `SM_JacareAcu_BellyDoor_A` e `_B` | `BellyDoor_A` e `BellyDoor_B` | Não giram, correm: primeiro **16 cm para dentro (−X)**, depois **75 cm para o lado** (a A para +Y, a B para −Y), por baixo do casco. Com 0, estão fechadas, rentes às telhas |
| `SM_JacareAcu_BellyRing` | `BellyRing` | Corre em X: **−24 cm recolhido**, **+33,9 cm estendido**. Só se move com as portas abertas |
| `SM_JacareAcu_Engine` | `Engine_*` | O gimbal, na origem: conferido até ±6° nos dois eixos, com os três juntos |

| Massa e motores (proposta) | Cauda | Meio | Cabeça | Nave |
|---|---|---|---|---|
| Vazia, com água e mantimentos | 30 t | 43 t | 22 t | 95 t |
| Propelente (metano e oxigênio, 481 m³) | | | | até 400 t, abastecidas em órbita |
| Motores | 3, com Isp de 375 s | — | — | |

- **A viagem:** com o Teiú preso (40 t), ela muda a velocidade em 5,1 km/s. Gasta 3,6 km/s na ida e guarda 66 t de propelente, que sem o Teiú dão 1,9 km/s para a volta. A chegada a Marte e à Terra é freada de raspão na atmosfera, com a barriga de telhas e os painéis dobrados. É conta, e não voo.
- **Os tanques:** o oxigênio (275 m³) e parte do metano vão na cauda; o resto do metano, num tanque atrás da habitação, entre a tripulação e os motores. A habitação fica com 189 m³ no meio e 150 m³ na cabeça.
- **Verificação:** no gerador, o encaixe de cada peça; os módulos juntos, sem se atravessar nas duas junções; os quatro painéis abrindo em doze passos e girando a volta toda, contra o casco e entre as folhas; os três motores a ±6°; as almofadas da sela, a porta e a antena em todo o curso; a Capivara presa pelo focinho em cada uma das cinco posições, e cada módulo nas costas dela, em cada berço, sozinho e já encostado nos outros, com o anel assentando na junta; as portas e o anel da barriga em doze passos; o Jabuti no porto, com a nave montada; o espaço do Teiú; e cada módulo no adaptador, dentro da carenagem da Sucuri, com a folga. Na importação, os sockets com o yaw, as medidas dos módulos, das folhas e dos adaptadores.

### Teiú

A **nave que desce em Marte** com seis astronautas e os traz de volta: 18 m por 5,6 m, no mesmo desenho do Jacaré-açu, mais curta, com quatro patas. Viaja de carona no dorso dele, de barriga para baixo; freia no ar com o escudo de telhas; pousa com os motores dos quatro ombros; e sobe com o motor da cauda, com o **propelente fabricado em Marte**. As medidas estão em `Tools/Art/teiu_params.py`, e o gerador é o `Tools/Art/build_teiu.py`; o casco e as peças comuns às duas naves vêm do `Tools/Art/croc_props.py`. As peças ficam em `/Game/Vehicles/Ships/Teiu/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Teiu_Body` | O casco, com a cabine, os olhos, as quatro naceles com os motores de pouso, os quadris, a moldura da porta, o engate de abastecimento (no lado −Y), as células solares do dorso e o vão da barriga | `Engine`, `Landing_A1`, `_A2`, `_B1`, `_B2`, `Leg_A1`, `_A2`, `_B1`, `_B2`, `Hatch`, `Ladder`, `BellyDoor_A`, `BellyDoor_B`, `BellyRing` |
| `SM_Teiu_LegThigh` | A coxa de uma pata | `Knee` |
| `SM_Teiu_LegShin` | A canela, com o amortecedor | `Ankle` |
| `SM_Teiu_LegFoot` | A sapata, com a sola a 21 cm do tornozelo | — |
| `SM_Teiu_Hatch` | A porta, que aberta vira plataforma | — |
| `SM_Teiu_Ladder` | A escada, de 3 m | — |
| `SM_Teiu_BellyDoor_A` e `_B` | As portas de telhas do vão da barriga | — |
| `SM_Teiu_Adapter` | O adaptador, que fica no foguete, com 1,80 m | `Ship`, no topo |
| `SM_JacareAcu_Engine` | O motor da cauda, **o mesmo do Jacaré-açu** | `Exhaust` |
| `SM_JacareAcu_BellyRing` | O anel da barriga, **o mesmo do Jacaré-açu** | — |

- **Eixos:** como o Jacaré-açu: +Z é o focinho, **a barriga é +X** e o dorso é −X; z = 0 é a traseira. **O chão fica no plano x = 2.65 m** da peça, com as patas abertas.
- **Na sela do Jacaré-açu:** sem girar, a −5,57 m em X e 11,85 m em Z da origem da nave montada (o `BellyRing` dele de frente para o `Saddle`, com 50 cm entre a placa e a barriga). O anel vai estendido, as quatro almofadas da sela ficam em pé (0°) e o apoio de trás é fixo. Ao soltar, ele sai reto para −X e só depois fecha as portas.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Teiu_LegThigh` | `Leg_*` | O quadril. Gira em Z: **dobrada 90°**, em pé ao lado do casco; **aberta 11,3°** |
| `SM_Teiu_LegShin` | `Knee` da coxa | Gira em Z: **dobrada −180°**; **aberta −90°** |
| `SM_Teiu_LegFoot` | `Ankle` da canela | Gira em Z: **dobrada 90°**; **aberta −11,3°**, com a sola plana no chão. Esses ângulos são os do lado A (+Y); **no lado B, todos trocam de sinal**. As três juntas se movem juntas, na mesma fração |
| `SM_Teiu_Hatch` | `Hatch` | A dobradiça, embaixo. Gira em Z: 0° fechada e **−107,5° aberta**, na horizontal com a nave pousada |
| `SM_Teiu_Ladder` | `Ladder` | Gira em X: **90° guardada**, deitada no lado do casco, e **0° no chão** |
| `SM_Teiu_BellyDoor_A` e `_B`, `SM_JacareAcu_BellyRing` | `BellyDoor_*` e `BellyRing` | Como no Jacaré-açu |
| `SM_JacareAcu_Engine` | `Engine` | O gimbal, até ±6° |

| Massa e motores (proposta) | Teiú |
|---|---|
| Vazio | 16.000 kg |
| Tripulação e trajes | 1.000 kg (6 pessoas) |
| Carga para a superfície | 15.800 kg |
| Propelente do pouso | 7.200 kg |
| Propelente da subida, feito em Marte | 37.300 kg (45 m³) |
| Motores | 1 na cauda e 4 de pouso, com Isp de 360 s |

- **A viagem:** chega com 40 t, a carona que o Jacaré-açu leva. O pouso gasta 0,7 km/s, depois da freada na atmosfera, e a subida até a órbita baixa de Marte pede 4,1 km/s. É conta, e não voo.
- **Verificação:** no gerador, o encaixe de cada peça; as patas abrindo em doze passos, contra a nave e entre as juntas, e as solas no chão; a porta, a escada, o encaixe da barriga e o motor em todo o curso, com as patas dobradas e abertas; na sela do Jacaré-açu montado, o anel na junta, as almofadas e o apoio encostando nas telhas, os painéis dele girando a volta toda e o Jabuti no porto da cabeça; e a nave dobrada na carenagem da Sucuri, com 11 cm de folga. Na importação, os sockets com o yaw e as medidas das peças.

### Tamanduá

A **usina que faz em Marte o propelente da volta** do Teiú. Vai antes, sem tripulação, e pousa sozinha. O focinho fura o chão e derrete o gelo; o peito, com a listra do tamanduá-bandeira, junta a água com o ar de Marte e faz metano e oxigênio; os dois tanques os guardam; e a cauda leva um reator pequeno para longe, com os radiadores como o pelo da bandeira. No chão, tem 29 m do reator à broca. As medidas estão em `Tools/Art/tamandua_params.py`, e o gerador é o `Tools/Art/build_tamandua.py`. As peças ficam em `/Game/Vehicles/Ships/Tamandua/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Tamandua_Body` | O quadro, os dois tanques (oxigênio, branco, e metano, na manta dourada), o peito, os quadris e os quatro motores de pouso | `Neck`, `Boom`, `Antenna`, `Fan_A`, `Fan_B`, `Leg_A1`, `_A2`, `_B1`, `_B2`, `Landing_A1`, `_A2`, `_B1`, `_B2`, `Hose_1` (oxigênio), `Hose_2` (metano) |
| `SM_Tamandua_Fan` | As pás de uma entrada de ar | — |
| `SM_Tamandua_Neck` | O pescoço | `Snout` |
| `SM_Tamandua_Snout` | O focinho, com os olhos e os faróis | `Drill` |
| `SM_Tamandua_Drill` | A torre da broca, com a sapata que assenta no chão | `Bit` |
| `SM_Tamandua_Bit` | A broca, com o motor que corre na torre | — |
| `SM_Tamandua_Boom` | A treliça da cauda, com o trilho, o escudo e o reator | `Fin_01` a `Fin_13`, `Stand` |
| `SM_Tamandua_Fin_1` a `_7` | Os radiadores, em sete alturas, da ponta ao meio. São 13 na cauda: `Fin_01` usa a `_1`, `Fin_07` a `_7`, e daí as alturas voltam até a `Fin_13`, com a `_1` | — |
| `SM_Tamandua_Stand` | O cavalete do reator | — |
| `SM_Tamandua_Antenna` | A antena | — |
| `SM_Tamandua_Hose` | Um metro de mangueira ao longo do +X, com 24 divisões, para o código repetir e curvar numa spline | — |
| `SM_Tamandua_HoseEnd` | A ponta da mangueira, que entra no engate, para −X | `Hose`, onde a mangueira começa |
| `SM_Tamandua_ShellBelly` e `_ShellBack` | O casulo da entrada na atmosfera: a metade da barriga, com as telhas, e a do dorso, com os paraquedas | `BellyDoor_A`, `BellyDoor_B`, `BellyRing`, na da barriga |
| `SM_Tamandua_BellyDoor_A` e `_B` | As portas de telhas do encaixe do casulo | — |
| `SM_Tamandua_Adapter` | O adaptador, que fica no foguete, com 1,00 m | `Ship`, no topo |
| `SM_Teiu_LegThigh`, `_LegShin` e `_LegFoot` | As patas, **as mesmas do Teiú** | como nele |
| `SM_JacareAcu_BellyRing` | O anel do encaixe, **o mesmo do Jacaré-açu** | — |

- **Eixos:** como o Teiú: +Z é o focinho, **a barriga é +X** e o dorso é −X. **O chão fica no plano x = 2,65 m.** z = 0 é a traseira do casulo, e todas as peças do corpo vão no mesmo sistema.
- **A viagem:** encolhido no casulo fechado, nas costas da Capivara, como os módulos do Jacaré-açu: cabe em qualquer berço. O casulo freia no ar com as telhas; depois, as duas metades se soltam, a da barriga para +X e a do dorso para −X, e ele abre as patas e pousa com os motores.
- **As mangueiras:** duas, do `Hose_1` e do `Hose_2` (que olham para −Y) até o engate do Teiú, no lado −Y dele: a de fora do anel prateado é a de oxigênio, e a do amarelo, a de metano.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Tamandua_Neck` | `Neck` | O ombro. Gira em Y: 0° encolhido, para a frente, e **−3,0° no chão** |
| `SM_Tamandua_Snout` | `Snout` do pescoço | O cotovelo. Gira em Y: 0° encolhido e **58,6° no chão** |
| `SM_Tamandua_Drill` | `Drill` do focinho | Gira em Y: 0° encolhida e **34,4° no chão**, com a torre em pé. As três juntas se movem juntas, na mesma fração |
| `SM_Tamandua_Bit` | `Bit` da torre | Corre em Z: 0 em cima e **1,55 m furando**. Só com o braço no chão |
| `SM_Tamandua_Boom` | `Boom` | Corre em Z: **8,9 m encolhida**, dentro do quadro, e 0 para fora |
| `SM_Tamandua_Fin_*` | `Fin_01` a `_13` | Correm em Z no trilho. Os sockets são as posições abertas; encolhidos, **todos em z = −9,36 m da cauda**, um ao lado do outro. Só se espalham com a cauda toda para fora |
| `SM_Tamandua_Stand` | `Stand` | Gira em Y: 90° dobrado para trás e **0° no chão**, depois de a cauda sair |
| `SM_Tamandua_Antenna` | `Antenna` | Gira em Y: −104° deitada sobre os tanques e 0° em pé |
| `SM_Tamandua_Fan` | `Fan_A` e `Fan_B` | Gira em X, sem parar, enquanto a usina trabalha |
| As patas e o encaixe do casulo | `Leg_*`, `BellyDoor_*`, `BellyRing` | Os ângulos do [Teiú](#teiú) e o curso do [Jacaré-açu](#jacaré-açu) |

| Produção e massa (proposta) | Tamanduá |
|---|---|
| Para encher um Teiú (37,3 t) | 18 t de gelo e 22 t de ar |
| Energia | 264 MWh, com um reator de 40 kW: **275 dias** |
| Tanques | 27 m³ de oxigênio e 20 m³ de metano |
| Massa | 20 t, mais 5 t de propelente do pouso e 8 t do casulo |

- **A conta:** cada quilo de metano pede 2,25 kg de água e 2,75 kg de gás carbônico, e sobra oxigênio. Quebrar a água é o que mais gasta energia. Com painéis solares, seriam mais de 1.100 m². É conta, e não simulação.
- **Verificação:** no gerador, o encaixe de cada peça; as patas, o braço, a broca, as pás, a cauda, os radiadores, o cavalete e a antena em todo o curso; as sapatas das patas, da broca e do cavalete no chão; encolhido dentro do casulo, com os pés no quadro, e as metades se abrindo; as portas da barriga; o casulo em cada berço da Capivara; e na carenagem da Sucuri, com 18 cm de folga. Na importação, os sockets com o yaw e as medidas das peças.

### Arraia

O **avião espacial do turismo**: um corpo achatado que vira asa, como o peixe, com 13 m de comprimento e 11,5 m de envergadura, as costas brancas, a barriga de telhas pretas, as pontas das asas curvadas para as costas e duas derivas. Leva 6 turistas e 2 pilotos à órbita baixa, por 1 a 3 dias, e volta planando até a pista. As medidas estão em `Tools/Art/arraia_params.py`, e o gerador é o `Tools/Art/build_arraia.py`. As peças ficam em `/Game/Vehicles/Ships/Arraia/`.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_Arraia_Body` | O corpo e as asas: a cabine com o para-brisa, as seis janelas grandes de cada lado, o encaixe de acoplamento nas costas, a moldura da porta, as derivas, a carenagem da cauda com os dois motores e o tubo do paraquedas, e os vãos do trem | `Engine_1`, `Engine_2`, `Elevon_A`/`ElevonAxis_A`, `Elevon_B`/`ElevonAxis_B`, `GearNose`, `GearMain_A`, `GearMain_B`, `Door_<perna>_A` e `_B` de cada perna, `Hatch`, `Chute`, `Dock`, `Rcs_1` a `_6` |
| `SM_Arraia_Engine` | Um dos dois motores, de escape e de manobra | `Exhaust` |
| `SM_Arraia_Elevon_A` e `_B` | A lâmina que sai da borda de trás de cada asa, entre 2,2 e 3,8 m do meio | — |
| `SM_Arraia_GearNose` e `SM_Arraia_GearMain` | As pernas do trem, baixadas, com as rodas e o tirante. A de trás serve aos dois lados | — |
| `SM_Arraia_GearDoor_A` e `_B` | As portas dos vãos do trem, duas por vão, com as telhas por fora | — |
| `SM_Arraia_Hatch` | A porta dos passageiros, nas costas | — |
| `SM_Arraia_ChuteCap` | A tampa do tubo do paraquedas, com as molas que a empurram | — |
| `SM_Arraia_ChuteBag` | A bolsa em que ele viaja dobrado. z = 0 é o fundo dela, virado para a boca do tubo | `Pilot` |
| `SM_Arraia_ChutePilot` | O extrator: o paraquedas pequeno que puxa a bolsa. Abre no material | — |
| `SM_Arraia_Chute` | O paraquedas de frenagem, com os tirantes e a cinta presa no fundo do tubo. Abre no material | `Bag` |
| `SM_Arraia_Adapter` | O adaptador de treliça, no topo do Tucano 2 | `Ship` |

- **Eixos:** como os outros veículos, **+Z é o eixo do foguete**: a Arraia fica em pé, com o nariz em +Z, a barriga em +X e as costas em −X, o lado da torre. **z = 0 é o plano da cauda.** Na pista, o código a deita de barriga (90° em torno do Y): o chão fica no plano **x = 1,75 m** da peça, onde as rodas tocam com o trem baixado.
- **No Tucano 2:** o adaptador vai no `Top` do `SM_Tucano_V2_Avionics`, sem a carenagem, e a Arraia no `Ship` do adaptador. As asas não dobram e ficam por fora do foguete.
- **O braço da tripulação** (`SM_LaunchPad_Tucano_CrewArm`, em `/Game/Sites/LaunchPad/`): a passarela de vidro do nível 3, com 8,63 m. Ele vai no socket `Arm_Fairing` da `SM_LaunchPad_Tucano`, **no lugar do braço da carenagem**, quando o Tucano leva a Arraia. A porta fica na altura dele, de frente para a torre, e o fole chega a 37 cm dela. Recolhe 70° para o −Y, como os outros.

| Peça que se move | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Arraia_Elevon_A` e `_B` | `Elevon_A` e `Elevon_B` | A dobradiça é a borda de trás da asa. **Gira em torno da linha de `Elevon_*` a `ElevonAxis_*`** (a borda é inclinada, e os sockets só têm yaw), até ±25° |
| `SM_Arraia_GearNose` e `SM_Arraia_GearMain` | `GearNose`, `GearMain_A` e `GearMain_B` | A dobradiça, em cima. Baixada, a perna desce em +X. Gira em torno do **Y** para recolher, deitando dentro do corpo: a do nariz até **+90°** (para a cauda), e as de trás até **−90°** (para o nariz), onde o corpo é mais grosso |
| `SM_Arraia_GearDoor_A` e `_B` | `Door_<perna>_A` (a borda +Y do vão) e `Door_<perna>_B` (a borda −Y) | Fechada, rente à barriga. Gira em torno do **Z** até 90° para abrir: a A com o yaw positivo, a B com o negativo. Abre antes de a perna baixar |
| `SM_Arraia_Hatch` | `Hatch` | A dobradiça, na borda de cima (para o nariz). Gira em torno do **Y** até 100° para abrir |
| `SM_Arraia_ChuteCap` | `Chute` | Fechada, com rotação zero. Depois do toque, o código a solta: ela salta para −Z e cai na pista |
| `SM_Arraia_ChuteBag` | `Chute`, a **+10 cm** em Z quando guardada | O código a leva para −Z até o topo do velame (o socket `Bag` do `SM_Arraia_Chute`, com ele cheio) |
| `SM_Arraia_ChutePilot` | `Pilot`, na bolsa | Escondido até a tampa sair. Vai com a bolsa |
| `SM_Arraia_Chute` | `Chute` | Escondido até a bolsa começar a sair. Aberto, o conjunto gira **+2,2°** em Y em volta do socket, ou a boca raspa na pista. O código o solta no fim |

**A abertura do paraquedas.** O `SM_Arraia_Chute` e o `SM_Arraia_ChutePilot` são modelados cheios e mudam de forma no material `M_ParachuteCloth`. O código cria uma instância dinâmica de cada slot e anima dois parâmetros:

| Parâmetro | O que faz |
|---|---|
| `Inflate` | 0 = esticado, 0,5 = meio aberto, 1 = cheio. No tranco da abertura, pode passar um pouco de 1 |
| `Reach` | Até onde ele já saiu, em metros para −Z. O que passa disso fica recolhido naquele ponto, dentro da bolsa. Um número grande (99) mostra tudo |

- **A linha do tempo** está em `Tools/Art/chute_motion.py` (`pose`), em segundos desde que a tampa se solta: o extrator salta em 0,10 e está cheio em 0,62; a bolsa sai de 0,62 a 1,50; o velame fica meio aberto de 1,85 a 2,35, e cheio em 2,95. O [vídeo](../video/m6-arraia-paraquedas.mp4) é feito com essas contas, por `Tools/Art/arraia_pouso.py`.
- **As formas** estão nos mapas UV1 a UV3 da malha, em metros. Por isso estas duas peças têm quatro mapas, precisão cheia nos UVs e **ficam sem o Nanite** e sem o campo de distância, que faria uma segunda sombra, com a forma cheia. Os slots são `ChuteWhite`, `ChuteLivery` (a cor da empresa), `ChuteAccent` e `ChuteLine`.
- **O velame é uma camada só,** com o material de dois lados. Duas camadas caíam no mesmo plano quando ele mudava de forma, e as cores piscavam.

| Massa e motores (proposta) | Arraia |
|---|---|
| Vazia | 11.000 kg |
| Propelente | 3.000 kg |
| Pessoas, bagagem e consumo | 1.200 kg (6 turistas e 2 pilotos) |
| Adaptador | 600 kg, que fica no foguete |
| Motores | 2, com Isp de 310 s |

- **A viagem:** são 15,8 t com o adaptador. O Tucano 2 leva 17,3 t a 200 km com carenagem, e aqui não leva a dele, de 1,8 t. A Arraia tem 668 m/s para ajustar a órbita, manobrar e frear na volta. É conta: o simulador ainda não voa foguetes de sólidos ao lado, nem a volta planando.
- **O escape:** os dois motores ficam na cauda, com os bocais para o adaptador, que é aberto no meio. Numa falha na subida, eles empurram a Arraia para longe do foguete.
- **Verificação:** no gerador, os motores contra o corpo; os elevons de −25° a 25°; as pernas do trem baixando sem se tocar, com as rodas no chão, e recolhidas sem furar o corpo nem as portas; as portas do trem fechadas e abertas; a porta dos passageiros abrindo; e, no Tucano 2 da plataforma, a Arraia e o adaptador sem tocar no foguete, e o braço do 2º estágio e o da tripulação recolhendo sem bater nela. Na importação, os sockets com o yaw, a envergadura, as rodas no chão, o adaptador e o braço.

### Quero-quero

O foguete pequeno mais barato e mais arriscado: baixo e gordo, de chapa rebitada, com **janelas redondas que mostram os tanques**. Tem 1,8 m de diâmetro e 17,8 m de altura na plataforma. O mesmo desenho aparece três vezes na história da empresa: a Sonda do tutorial, este lançador e, mais tarde, o módulo de pouso na Lua. As medidas estão em `Tools/Art/quero_params.py`, e o gerador é o `Tools/Art/build_quero.py`. As peças ficam em `/Game/Vehicles/Parts/QueroQuero/`. Há uma versão só, básica (fábrica nível 1).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_QueroQuero_Tail` | Saia do 1º motor, com as bases das aletas | 1,3 m | `Top`, `Engine_00`, `Fin_1`, `Fin_2`, `Fin_3`, `Fin_4` |
| `SM_QueroQuero_Stage1` | 1º estágio: quatro tanques esféricos e 16 janelas | 7,2 m | `Top`, `Vent_1` |
| `SM_QueroQuero_Inter12` | Interestágio, aberto em cima | 1,4 m | `Top` |
| `SM_QueroQuero_Stage2` | 2º estágio: dois tanques e 8 janelas | 3,3 m | `Top`, `Engine_00`, `Vent_1` |
| `SM_QueroQuero_Inter23` | Anel para o 3º motor | 0,5 m | `Top` |
| `SM_QueroQuero_Stage3` | 3º estágio: quatro tanques pequenos, os computadores e o adaptador da carga | 0,9 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4` |
| `SM_QueroQuero_Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 2 m | — |
| `SM_QueroQuero_Engine1`, `2` e `3` | Os motores, sem bombas | 1,9, 1,15, 0,5 m | `Exhaust` |
| `SM_QueroQuero_Fin` | Aleta, quatro por foguete | 1,9 m de altura | — |

- **Sem bombas:** água oxigenada e querosene, empurrados por gás sob pressão. Por isso os tanques são esferas, e o foguete é pesado para o que leva.
- **As janelas são vãos abertos,** sem vidro, porque o Nanite não aceita material translúcido. O forro, os canos e anéis de luz entre os tanques aparecem por dentro.
- **As aletas** vão nos sockets `Fin_1` a `Fin_4`, **que têm yaw** (45°, 135°, 225° e 315°).
- **O diâmetro é próprio:** as peças dele não encaixam nas da classe pequena, de 1,2 m.

| Estágio | Empuxo no vácuo | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| 1º | 300 kN | 236 s no mar, 266 s no vácuo | 12.000 kg | 1.500 kg |
| 2º | 62 kN | 290 s no vácuo | 3.700 kg | 480 kg |
| 3º | 7 kN | 298 s no vácuo | 520 kg | 115 kg |

- **Carga a 200 km: 190 kg,** voada no simulador do jogo, saindo de Alcântara, com uma carenagem de 60 kg.

**A Sonda** é o primeiro foguete da empresa, para o tutorial: um estágio aberto, em treliça, de 7,1 m, de pé sobre as próprias pernas. Não precisa de plataforma.

| Peça | O que é | Sockets |
|---|---|---|
| `SM_SondaFrame` | A treliça com os três tanques, 3,4 m | `Top`, `Engine_00`, `Leg_1` a `Leg_4` |
| `SM_SondaNose` | A ponta, com o compartimento do paraquedas e a haste de medição, 2,45 m | — |
| `SM_SondaEngine` | O motor, 0,95 m | `Exhaust` |
| `SM_SondaLeg` | Perna com aleta, quatro por foguete | — |

- **As pernas** usam o yaw dos sockets `Leg_*`. O anel de baixo da treliça fica a 1,25 m do chão.
- **Números propostos:** 13,5 kN, Isp de 225 s, 420 kg de propelente e 420 kg secos. Numa conta simples, fora do simulador, ela sobe uns 9 km. O resultado vai de 7 a 12 km conforme o arrasto da treliça, que ninguém mediu.
- O paraquedas não foi modelado.

**A plataforma dele** é a `SM_LaunchPad_QueroQuero`, com o mastro `SM_LaunchPad_QueroQuero_Mast`, em `/Game/Sites/LaunchPad/`: a de nível 1, com as garras 30 cm mais afastadas e um mastro de 14,6 m, que segura o foguete entre as janelas. Limites, pivôs, sockets e movimentos são os da `SM_LaunchPad_N1`, que não mudou.

- **Verificação:** no gerador, medidas, o foguete contra a mesa e o mastro deitando; na importação, encaixes, sockets com o yaw e os limites da plataforma.

### Colibri

O foguete pequeno que volta: um cone fino, de 2,3 m na base e 17,2 m de altura na plataforma, com **motor em anel, sem bocal, e quatro pernas de pouso**. Só o 1º estágio volta, e pousa numa área própria. As medidas estão em `Tools/Art/colibri_params.py`, e o gerador é o `Tools/Art/build_colibri.py`. As peças ficam em `/Game/Vehicles/Parts/Colibri/`. Há uma versão só, avançada (fábrica nível 2).

| Peça | O que é | Comprimento | Sockets |
|---|---|---|---|
| `SM_Colibri_Tail` | Saia do motor, com as dobradiças das pernas | 1,6 m | `Top`, `Engine_00`, `Leg_1` a `Leg_4` |
| `SM_Colibri_Tank1` | Tanques do 1º estágio | 7,4 m | `Top`, `Vent_1`, `Vent_2` |
| `SM_Colibri_Top1` | Topo do 1º estágio: esconde o motor de cima e leva as aletas e os jatos de manobra | 1,2 m | `Top`, `Fin_1` a `Fin_4`, `Rcs_1` a `Rcs_4` |
| `SM_Colibri_Stage2` | 2º estágio | 3,2 m | `Top`, `Engine_00`, `Rcs_1` a `Rcs_4`, `Vent_1` |
| `SM_Colibri_Fairing` | Metades da carenagem, `Fairing_A` (+Y) e `Fairing_B` (−Y) | 2,6 m | — |
| `SM_Colibri_Engine1` | Motor em anel: 16 câmaras em volta de um tampão de cobre | 1,3 m | `Exhaust` |
| `SM_Colibri_Engine2` | Motor de vácuo | 1 m | `Exhaust` |
| `SM_Colibri_Leg` | Perna de pouso, quatro por foguete | 3,2 m | — |
| `SM_Colibri_Fin` | Aleta de controle, quatro por foguete | 0,46 m para fora | — |

- **O que volta:** `Tail`, `Tank1` e `Top1`, com o motor, as pernas e as aletas.
- **As pernas se movem.** O pivô é a dobradiça, e a malha sobe em +Z, com a frente para +X. Use o yaw do socket `Leg_*` e gire em torno do Y local: **−1° dobrada, na subida, e +128° aberta, no pouso**. Abertas, elas têm 7,7 m de ponta a ponta, e o motor fica a 0,45 m do chão.
- **As aletas** usam o yaw dos sockets `Fin_*` e giram em torno do próprio X.
- **O casco é cônico:** as peças só encaixam nesta ordem, e nenhuma serve na classe pequena, de 1,2 m.

| Estágio | Empuxo no vácuo | Isp | Propelente | Massa seca |
|---|---|---|---|---|
| 1º | 352 kN (16 × 22) | 288 s no mar, 322 s no vácuo | 16.500 kg | 1.750 kg |
| 2º | 28 kN | 338 s no vácuo | 2.500 kg | 240 kg |

- **Carga a 200 km: 300 kg** voltando o 1º estágio, com 2.100 kg de propelente guardados para a volta, ou **590 kg** sem voltar. As duas subidas foram voadas no simulador do jogo, saindo de Alcântara, com uma carenagem de 70 kg.
- **A volta é uma estimativa.** A reserva dá uns 2.300 m/s ao estágio vazio, mas o simulador ainda não sabe descer.
- **Com a carga máxima, ele não aguenta perder uma câmara:** o propelente acaba antes da órbita.

**A plataforma dele** é a `SM_LaunchPad_Colibri`, com o mastro `SM_LaunchPad_Colibri_Mast`, em `/Game/Sites/LaunchPad/`: a de nível 1, com as garras mais afastadas e um mastro de 15,6 m com um colar em cima, onde o cone é fino. Limites, pivôs, sockets e movimentos são os da `SM_LaunchPad_N1`, que não mudou.

**A área de pouso** é a `SM_LandingPad`, em `/Game/Sites/LandingPad/`: uma laje de 48 × 48 m (54,3 m com o talude) e 18 m de altura, com o alvo de 16 m de raio, a marca do beija-flor, luzes embutidas, canhões de água e o abrigo das câmeras. O socket `Touchdown` é o centro do alvo, no nível do piso. Qualquer foguete com pernas pode usá-la.

- **Verificação:** no gerador, medidas, o foguete contra a plataforma, o mastro deitando, as pernas em sete ângulos do curso e o motor acima do chão no pouso; na importação, encaixes, sockets com o yaw e os limites da plataforma e da área de pouso.

## Satélite Mirante-1

A carga do M2: um satélite de observação da Terra, fictício, de 10 t (`GameModePayloadMass`). Desde o passo 7c, a tela de pré-voo deixa a massa da carga ir de 1 a 25 t, só para testes: o modelo continua o mesmo, e nada nele depende da massa. As medidas estão em `Tools/Art/mirante1_params.py`, e o espaço disponível é derivado de `kestrel9_params.py`.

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

## Plataforma de lançamento

O primeiro asset de cena: a plataforma onde o foguete fica de pé antes do voo. É fictícia e genérica, sem copiar o Centro de Lançamento de Alcântara nem outro sítio real. No M4, o jogador vai construir plataformas na própria base.

Ela tem três níveis, pela classe do foguete, e cada um é outra geração de tecnologia:

| Nível | Geração | Foguete | Asset |
|---|---|---|---|
| 1 | Improvisada | Pequeno, 20 m | `SM_LaunchPad_N1` ([medidas](#níveis-1-e-3-da-plataforma)) |
| 2 | Industrial | Kestrel 9, 66,9 m | `SM_LaunchPad`, a que o jogo usa hoje, descrita aqui |
| 3 | Ponta | Pesado de três núcleos, 110 m | `SM_LaunchPad_N3` ([medidas](#níveis-1-e-3-da-plataforma)) |

O nível 2 mantém o nome antigo porque o código o acha por ele. As medidas dele estão em `Tools/Art/launchpad_params.py`, e as folgas vêm de `kestrel9_params.py`.

- **Pivô (0, 0, 0):** o ponto de referência do foguete, isto é, o plano de saída dos bocais do estágio 1 no eixo. Ele coincide com a origem do mundo. O foguete se apoia nas garras pela placa térmica, em z = 2,2 m.
- **Eixos:** os do mundo. +X é leste, +Y é sul e +Z é para cima. A torre fica a oeste (−X), do lado do conduíte do foguete. A vala de chamas leva o jato para leste (+X), longe da torre.
  - **No jogo**, o código põe a plataforma girada 90° (yaw), para o foguete sair da mesa já na orientação do voo, sem rolar depois da torre: o +X da plataforma aponta para o sul, a torre fica ao norte, e a vala leva o jato para o sul. O modelo continua nos eixos acima.
- **O chão:** o pátio de concreto fica em z = 0,15 m, 15 cm acima do chão do sítio (z = 0), para não brigar com o terreno. Dele, um talude 1:1 desce 20 m até a base (z = −19,85 m), entrando no chão onde o relevo desce.

| Parte | Medidas |
|---|---|
| Pátio | 90 × 70 m (x de −40 a 50, y de −35 a 35). Placas de 6 m, cada uma com sua variação de rugosidade |
| Fosso e vala | 11 m de largura. Defletor de aço em arco de 9 m de raio, de x = −5 m (no nível do pátio) até o fundo, em z = −8,85 m. Depois, rampa de concreto até o pátio na borda leste |
| Mesa | 15,6 × 15,6 m, com o topo em z = 2,0 m e o fundo das vigas em 1,2 m, e um furo de 3,0 m de raio para o jato. Quatro pernas de concreto em (±7, ±7), fora da vala |
| Garras | Quatro, a 45° dos eixos. A mandíbula entra 11 cm sob a borda da placa térmica, e o poste sobe por fora do casco |
| Mastros da cauda | Dois, na mesa, a 140° e 220°. Cada um leva duas mangueiras até o foguete, em z = 4,5 m |
| Torre umbilical | 8 × 8 m, centrada em x = −14 m, com 72 m de altura e para-raios até 82 m. Treliça de 12 níveis, poço do elevador e painéis da empresa (`Livery`) de 63 a 69 m |
| Braços umbilicais | Dois, na face leste da torre (x = −10 m): estágio 2 em z = 46 m, carenagem em z = 60 m. A placa da ponta fica a 1,98 m do eixo, 5 cm além do conduíte |
| Para-raios | Quatro mastros de 95 m, em (−34, ±29) e (44, ±29), com cabos em catenária entre os topos |
| Detalhes (`launchpad_n2.py`) | Elevador com cabine, escada em zigue-zague no lado sul, pisos com guarda-corpo, leitos de cabos e guincho na torre; canhões e coletor do dilúvio na mesa; duas adutoras vindas do norte; trilhos embutidos no pátio, do sul até a mesa, com 5 m de bitola, como os do galpão; casa elétrica (`ehouse_props.py`), com o transformador ao norte dela; seis postes de projetores de 24 m. Nada disso muda as medidas acima |
| Propelentes | Esfera de oxigênio líquido (4,5 m de raio) em (−29, 17) e dois tanques de querosene em (−28, −15) e (−28, −21), com linhas pelo pátio que sobem por dentro da torre, junto da face leste |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Plataforma | `/Game/Sites/LaunchPad/SM_LaunchPad` | `Vehicle`, `Arm_S2`, `Arm_Fairing`, `Plume`, `Trench_Exit`, `Camera_Deck_A`, `Camera_Deck_B`, `Camera_Table`, `Camera_Tower` |
| Braço umbilical, usado duas vezes | `/Game/Sites/LaunchPad/SM_LaunchPad_Arm` | — |

- **`Vehicle`:** na origem. O estágio 1 vai aqui, com o +X do foguete alinhado ao +X da plataforma: assim o conduíte (−X) fica de frente para a torre.
- **`Arm_S2` e `Arm_Fairing`:** na dobradiça de cada braço, com rotação zero. O braço tem o pivô na dobradiça e se estende em **+X local**, até o foguete. Com rotação zero, ele está conectado. Para recolher, o código gira o braço em torno do Z do socket. Pelo lado −Y o braço não encosta na torre, e o sentido fica a critério do código.
- **`Plume`:** o ponto onde o eixo do foguete encontra o defletor (z = −7,9 m). É ali que o jato bate e o vapor sobe.
- **`Trench_Exit`:** a saída da vala, na borda leste do pátio. É de onde a nuvem de exaustão sai.
- **`Camera_*`:** pontos para as câmeras do código, cada um com um abrigo pequeno. `Deck_A` e `Deck_B` ficam no pátio, do outro lado da vala, a sudeste e a nordeste. `Table` fica no canto da mesa, olhando os motores de baixo. `Tower` fica no topo da torre, olhando o nariz. A rotação é zero, e o código aponta a câmera.
- **Slots:** os do foguete (`Body` para o aço pintado, `Metal`, `Dark` e `Livery`), os das construções (`Livery2`, `Accent`, `Glass`, `LightPanel` e os `Gloss*`) e dois de cenário:

| Slot | Uso |
|---|---|
| `Concrete` | Pátio, talude, fosso, pernas da mesa, sapatas |
| `SootLight`, `Soot` e `SootHeavy` | O concreto queimado no fundo da vala, do tom mais claro ao mais escuro |
| `Lamp` | Luzes de sinalização aérea, vermelhas, com emissão (`Emissive` no `MI_VehicleLamp`) |

- **Verificação da plataforma:**
  - no gerador do Blender: nenhum vértice da plataforma nem dos braços conectados entra no casco acima da placa térmica (raio de 1,93 m, com o conduíte) nem no espaço dos bocais abaixo dela (raio de 1,98 m, com 25 cm de folga para o gimbal);
  - no gerador: cada braço gira de 0 a 70° sem tocar em nada da torre;
  - na importação: os limites (a base e o pé do talude), a posição de cada socket, o pivô e o comprimento do braço, e a ponta de cada braço a até 20 cm do foguete, sem encostar;
  - além das regras comuns: Nanite, colisão, UV0 e slots da lista.

### Níveis 1 e 3 da plataforma

Os dois têm o mesmo pivô e os mesmos eixos do nível 2: a origem é o plano de saída dos bocais, o serviço fica em −X e o pátio, em z = 0,15 m. As medidas estão em `Tools/Art/launchpad_levels_params.py`, os geradores são `launchpad_n1.py` e `launchpad_n3.py`, e os foguetes de projeto são o pequeno e o pesado do galpão de integração (`hangar_params.py`). Nenhum dos dois foguetes existe como modelo: os das imagens de revisão são maquetes e não são exportados.

| Parte | Nível 1 | Nível 3 |
|---|---|---|
| Pátio | x de −26 a 24, y de −21 a 21; o talude desce 6 m | x de −70 a 62, y de −82 a 82; o talude desce 20 m |
| Fosso | Rasgo de 3,2 m de largura e 2,45 m abaixo do chão, com a saída em x = 15 m | Duas valas de 16 m de largura, para +Y e −Y, divididas por uma cunha de aço: crista em z = −5,5 m, fundo em −14 m e saídas em y = ±66 m |
| Mesa | 4,4 × 4,4 m, topo em 1,05 m, apoio do foguete em 1,20 m | 26 × 28 m, topo em 2,6 m, apoio em 3,0 m; um furo só para os três núcleos, que ficam em y = −5,8, 0 e 5,8 m |
| Serviço | Mastro de treliça de 18,5 m, que ergue o foguete e deita para −X antes do voo | Torre de 128 m fechada por duas cascas brancas, com dois elevadores nas costas; a casca sul chega a 135 m |
| Água | Dez tanques de mil litros e uma motobomba | Reservatório de 72 m em (34, 42), quatro adutoras de 1,4 m e uma bacia que recolhe a água |
| Propelentes | Carreta de oxigênio, dois tanques em contêiner e cestos de gás | Duas esferas de 7 m de raio e a ponte de tubos do depósito: eles chegam por −X, por baixo do chão, sobem num poço na borda do pátio e entram na casa de válvulas a 3,45 m |
| Fuga da tripulação | — | Quatro cestas em cabos, do nível de 100 m até um abrigo em (−43, −76) |
| Ponto mais alto | 32 m (para-raios) | 165 m (para-raios) |

| Peça móvel | Socket | Pivô e movimento |
|---|---|---|
| `SM_LaunchPad_N1_Mast` | `Mast`, em (−2,9; 0; 1,25) | Em pé com rotação zero. Para deitar, gira 89,5° em torno do **Y** do socket, com o topo indo para −X, até o cavalete (no FRotator da Unreal, pitch **positivo**). As garras são abertas para +X e soltam o foguete de ré |
| `SM_LaunchPad_N3_Arm`, usado duas vezes | `Arm_S2` (z = 78 m) e `Arm_Fairing` (z = 94 m) | Como o braço do nível 2: ligado com rotação zero, recolhe 70° para o −Y |
| `SM_LaunchPad_N3_CrewArm` | `Arm_Crew` (z = 101 m) | Idem. É a passarela da tripulação, com a sala branca na ponta. Serve quando houver cápsula; sem tripulação, fica recolhida |
| `SM_LaunchPad_N3_Crane` | `Crane`, em (−24; 0; 139) | Lança em +X, giro livre de 360° em torno do Z. No lançamento, deve ficar virada para −X (180°), longe do foguete |

- **Sockets comuns:** `Vehicle`, `Plume`, `Trench_Exit` e os quatro `Camera_*`, com os mesmos nomes do nível 2. O nível 3 tem ainda `Trench_Exit_B`, a outra vala, `Logo_Torre` (na casca sul, olhando para +Y) e `Logo_Agua` (no reservatório, também para +Y). O nível 1 tem `Logo_Conteiner` (para −Y).
- **Chegada do foguete:** no nível 3, por +X, em trilhos de 12 m de bitola. No 2, por +Y. No 1, o foguete vem deitado no próprio mastro.
- **Verificação no gerador:** nada invade o casco nem o espaço dos bocais, e cada peça móvel percorre o curso inteiro sem bater. O ponto de contato é o cruzamento exato das faces.
- **Verificação na importação:** limites, altura, posição de cada socket e, nos braços, o pivô e a folga de até 20 cm até o foguete.

## Identidade visual

O logotipo animado do jogo: o globo de pixels da estação de rastreamento com as três órbitas, sobre um céu estrelado com o nome do jogo. Foi feito pelo dono do projeto, com o ChatGPT, como vídeo de abertura. Os originais e a explicação estão em [`Art/Identidade/`](../../Art/Identidade/README.md); as cores e o giro, em `Tools/Art/identity_params.py`.

| Asset | Caminho | Para quê |
|---|---|---|
| Vídeo de abertura | `Content/Movies/OrbitalVentures_Intro.mp4` (60 s, 1280 × 720, 24 quadros por segundo, H.264, sem som) | O vídeo antes do menu, ou de fundo do menu. É um ciclo: o último quadro emenda no primeiro, então pode tocar em repetição. Fica em `Content/Movies/`, a pasta dos vídeos de abertura da Unreal |
| Fonte de mídia | `/Game/Identity/MS_OV_Intro` | Aponta para o vídeo (`./Movies/OrbitalVentures_Intro.mp4`, relativo a `Content/`), para tocá-lo num `MediaPlayer`, no menu ou num telão |
| Fundo | `/Game/Identity/T_OV_Fundo` | O céu com o nome do jogo, 1672 × 941, como textura de interface (sem mipmaps): o fundo do menu |
| Materiais do holograma | `/Game/Identity/M_OV_Glow` e `M_OV_Ocean`, com as instâncias `MI_OV_Ocean`, `MI_OV_Pixel`, `MI_OV_OrbitAmber` e `MI_OV_OrbitCyan` | Sem iluminação, só emissão. Para montar o globo do logotipo no jogo (no menu, por exemplo), com os modelos que já existem |

- **O globo do logotipo:** `SM_TrackingStation_Globe` com o `MI_OV_Ocean` no slot `Screen` e o `MI_OV_Pixel` no `ScreenLine`; as órbitas `_Orbit_A` (com o `MI_OV_OrbitAmber`), `_B` e `_C` (com o `MI_OV_OrbitCyan`), cada uma num pivô no centro do globo, girado pelo nó e pela inclinação da estação (Rz(nó) · Rx(inclinação): 10° e 28° na A, 80° e 63° na B, 150° e 97° na C, em `identity_params.TILT`). O giro: globo −6°/s, órbita A −30°/s, B −24°/s e C −18°/s, em torno do Z de cada peça: em 60 s, 1, 5, 4 e 3 voltas, e tudo volta à posição de partida.
- **Refazer o vídeo:** `Tools/Art/intro.sh` atualiza a cena com os arcos atuais da estação e o giro de `identity_params.py`, renderiza o ciclo no Blender e monta o mp4. A cena e o vídeo originais, de 8 s, ficam no histórico do git.
- **Preparar ou refazer na Unreal:** `Tools/Art/identity.sh`. Ele roda com a placa de vídeo, para compilar os shaders, e falha se um material não compilar.
- **Nada está ligado:** o vídeo não toca na abertura, e o globo não está em nenhum mapa. O que falta está em [Pedidos](#pedidos), e o vídeo tocar.

## Galpão de integração

A primeira construção da base: o galpão onde o foguete é montado deitado, como na SpaceX, antes de sair num berço sobre trilhos para ser erguido na plataforma. É também o primeiro modelo com os três níveis do GDD ("Construções e níveis"). As medidas estão em `Tools/Art/hangar_params.py`; o gerador é o `Tools/Art/build_hangar.py`, que chama um arquivo por nível (`hangar_n1.py`, `hangar_n2.py` e `hangar_n3.py`); e o foguete de projeto do nível 2 vem de `kestrel9_params.py`.

- **Um asset por nível, e cada nível é outra geração.** As baias, os trilhos, os portões, as lajes e os sockets ficam no mesmo lugar nos três assets: trocar o `_N1` pelo `_N2` no mesmo terreno não tira o foguete do lugar. O que muda é a construção em volta. No nível 1, o galpão pequeno é uma tenda; no 2, ele vira um galpão de aço, e entra o principal; no 3, os três são refeitos como cascas brancas. Até 17/12/2026, cada nível era o anterior com mais peças; foi refeito para seguir a regra das outras construções.
- **Pivô (0, 0, 0):** no chão do sítio, no meio da linha das fachadas dos portões. O piso dos galpões e o pátio ficam em z = 0,15 m, como o pátio da plataforma, e a laje desce 3 m em talude 1:1 em volta, para entrar no terreno.
- **Eixos:** +X é a frente, o lado dos portões e dos trilhos, que seguem para a plataforma. +Y e +Z como nos outros modelos. Nenhuma medida depende do sítio: o galpão serve a qualquer ponto do globo.

| Nível | O que entra | Medidas |
|---|---|---|
| 1 | Tenda de lona em oito arcos de treliça, sobre duas fileiras de contêineres empilhados (três abertos para dentro, como oficinas), com uma baia para lançadores de uns 20 m (1,2 m de diâmetro). Trilhos sobre dormentes, carrinhos com selas, andaimes de rodinha e um pórtico de oficina. Do lado de fora, escritórios em contêiner com deque | Na planta do galpão pequeno (x de −42 a 0, y de 28 a 50), com o alto do arco a 13,5 m. Boca de 12 × 9 m. Antena a 16 m |
| 2 | A tenda vira o galpão pequeno de aço. Entra o principal, com duas baias para o Kestrel 9, ponte rolante, dutos de ar, cabine de controle suspensa no fundo, oficinas nas paredes e motores à espera no corredor do meio; o bloco de apoio de dois andares nos fundos; casas de ar e transformadores do lado de fora, e o rebocador do berço na frente | Galpão de 96 × 44 m (x de −96 a 0, y de −22 a 22), beiral a 20 m e cumeeira a 24,5 m. Portão de 32 × 16 m. Ponte rolante com o trilho a 16,5 m |
| 3 | Os três galpões refeitos como cascas brancas de painéis lisos (seção de cantos redondos), com arcos de luz por dentro, teto solar, fachada de vidro e portões que sobem em lâminas. O galpão pesado tem uma baia larga para três núcleos de 5,2 m e até 110 m. Piso branco, berços autopropelidos, pórticos de inspeção e robôs em trilhos; a sala de controle de vidro e o telão no fundo de cada nave. Um átrio com jardim liga o pesado ao principal; os blocos de apoio viram prédios de vidro com teto solar | Galpão de 150 × 54 m (x de −150 a 0, y de −86 a −32). Altura das cascas: 15 m (pequeno), 26 m (principal) e 38 m (pesado). Portão de 40 × 24 m. Para-raios a 41 m |

A laje de cada nível cobre os galpões e os blocos com 6 m de folga e vai até x = 45 m na frente. Com o talude, o nível 3 ocupa 225 × 162 m. No nível 2, o ponto mais alto são os para-raios da cumeeira, a 27,5 m.

| Parte | Como é |
|---|---|
| Paredes e telhado (níveis 2) | Telha trapezoidal modelada (passo de 25 cm, onda de 4 cm), com variação de rugosidade por chapa de 1 m. Rodapé de 3 m na cor secundária, faixa de janelas altas, faixa da empresa (`Livery`) sob o beiral, calhas, descidas de água, telhas translúcidas e ventiladores na cumeeira |
| Por dentro | Forro 20 cm para dentro da telha, nas paredes e no telhado, para o interior ser visto pelo portão aberto. Pórticos de aço (pilares, vigas do telhado, terças e contraventos) a cada 6, 8 ou 10 m |
| Portão | Sempre aberto. Quatro folhas de correr na cor da empresa, com as bordas na cor de destaque, estacionadas dos dois lados do vão, sob uma viga na frente da fachada. Quando as folhas passam da largura do galpão, um pilar de apoio segura a ponta da viga |
| Baias | Trilhos embutidos no piso, do fundo do galpão até a ponta do pátio. Um berço sobre os trilhos (longarinas, rodas e travessas) com selas em arco a cada 10 m, que ficam 2 cm por fora do casco. Plataformas de trabalho dos dois lados do foguete, com guarda-corpo e escada. Faixas no piso na cor de destaque |
| Ponte rolante | Nos níveis 2 e 3: vigas de rolamento sobre consoles nos pilares, duas vigas-caixão na cor de destaque, cabeceiras com rodas, carro, cabos e o gancho, 2,5 m acima do topo do foguete |
| Blocos de apoio | Escritórios, oficinas e vestiários: chapa na cor secundária, janelas em fita por andar, platibanda, aparelhos de ar no teto e a entrada com marquise |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/IntegrationHangar/SM_IntegrationHangar_N1` | `Bay_1`, `Logo_Front_Pequeno` |
| Nível 2 | `/Game/Buildings/IntegrationHangar/SM_IntegrationHangar_N2` | os do nível 1, mais `Bay_2A`, `Bay_2B`, `Logo_Front_Principal` e `Logo_Roof_Principal` |
| Nível 3 | `/Game/Buildings/IntegrationHangar/SM_IntegrationHangar_N3` | os do nível 2, mais `Bay_3`, `Logo_Front_Pesado` e `Logo_Roof_Pesado` |

- **`Bay_*`:** o ponto de referência do foguete deitado, isto é, o plano de saída dos bocais, no eixo do foguete (no pesado, o eixo do núcleo do meio). O foguete fica com os motores para o portão e o nariz para −X: o +Z do foguete aponta para o −X do galpão. A altura do eixo é a do berço: 1,80 m no nível 1, 3,35 m no 2 e 4,55 m no 3. A rotação do socket é zero, e o código gira o foguete.
- **`Logo_Front_*`:** na fachada do portão de cada galpão, entre a viga do portão e o beiral, com o logotipo olhando para +X.
- **`Logo_Roof_*`:** no meio da água −Y do telhado dos galpões grandes, logo acima da telha, com o logotipo deitado, olhando para +Z. Ali não há telha translúcida. No nível 3, o socket fica sobre a casca (outra altura), e o teto solar fica na metade +Y.
- **Slots:** `Body` (telha e aço pintados), `Metal`, `Dark` e `Concrete`, como na plataforma, mais as três cores da empresa e o vidro. Os níveis novos usam também os slots de detalhe das outras construções (`GlossWhite` no piso e nas peças do nível 3, `LightPanel`, `Screen*`, `Solar`, `Oak`, `Wood`, `Leaf` e `Bark`):

| Slot | Uso |
|---|---|
| `Livery` | A cor primária da empresa: folhas do portão, faixa sob o beiral, marquise da entrada |
| `Livery2` | A cor secundária: rodapé das paredes, moldura e viga do portão, testeiras, blocos de apoio |
| `Accent` | A cor de destaque: ponte rolante, guarda-corpos, bordas das folhas, faixas no piso |
| `Glass` | Vidro das janelas, opaco e escuro, pouco rugoso |

- **Verificação do galpão:**
  - no gerador do Blender: o foguete de cada baia passa pelo portão com 1 m de folga de cada lado e por cima, cabe no comprimento do galpão, nenhum vértice entra no casco deitado (as selas ficam a 2 cm), e nada fica no caminho dele até a ponta do pátio;
  - na importação: os limites (o pé do talude), o fundo da laje, a altura máxima de cada nível, a posição de cada socket e os slots da lista;
  - além das regras comuns: Nanite, colisão, UV0 e sockets com escala 1 e rotação zero.

## Fábrica

Onde os estágios são construídos, antes de seguirem para o galpão de integração. As medidas estão em `Tools/Art/factory_params.py`; o gerador é o `Tools/Art/build_factory.py`, que chama um arquivo por nível (`factory_n1.py`, `factory_n2.py` e `factory_n3.py`) e usa as paredes, os portões, as pontes rolantes, os berços e os blocos do `build_hangar.py`. O estágio de projeto do nível 2 vem de `kestrel9_params.py`.

- **O que vale do galpão de integração:** um asset por nível, cada um outra geração sobre a mesma planta (as linhas, os portões, a laje e os sockets não mudam de lugar); o pivô no chão do sítio, na linha das fachadas; +X como frente; o piso em z = 0,15 m e a laje com talude de 3 m; os slots e as cores da empresa.
- **O fluxo:** a matéria-prima entra pelos fundos (−X), passa pelas estações e sai pela frente (+X) como estágio pronto, deitado num berço sobre trilhos.

| Nível | O que entra | Medidas |
|---|---|---|
| 1 | Oficina de fundo de quintal: um barracão velho de alvenaria reaproveitado, com telhado de fibrocimento ondulado, tesouras de madeira e portas de correr de chapa. Dentro, a calandra que enrola as chapas, as mesas de solda com cortinas, o torno, a furadeira, um CNC pequeno e o pórtico de mão. Fora, os perfis em cavaletes, a caçamba de sucata, a picape, o puxadinho do escritório e os contêineres | Galpão de 48 × 24 m (x de −48 a 0, y de 36 a 60), beiral a 10 m e cumeeira a 12,8 m. Portão de 12 × 7 m |
| 2 | O barracão vira a oficina de aço. Fábrica de tanques, com duas naves sob telhado em dente de serra (com luminárias, dutos, bandejas de cabos, bancadas e consoles); torre de solda vertical; tanques de gás da solda; escritórios de três andares; pátio de chapas com pórtico rolante | Galpão de 120 × 60 m (y de −30 a 30), beiral a 18,5 m e dentes de 4,5 m. Dois portões de 14 × 10 m. Torre de 30 × 26 m e 46 m de altura, com portão de 10 × 37 m |
| 3 | Tudo refeito em branco. As naves de dente de serra ganham painéis lisos, vidro na face da frente, teto solar e piso branco; dentro, robôs em trilhos, pórticos de inspeção e impressoras 3D de metal que fazem domos e anéis. Entra a linha de produção dos núcleos pesados, com duas naves. As torres viram caixas de vidro com treliça diagonal; os pátios de chapas e o almoxarifado, armazéns automáticos; a oficina, o laboratório das impressoras de motor; o pátio de contêineres, um estacionamento com teto solar. Ligação de vidro, filtros brancos da pintura e escritórios de vidro | Galpão de 180 × 68 m (y de −130 a −62), beiral a 24 m e dentes de 5,5 m. Dois portões de 17 × 13 m. Torre de 38 × 34 m e 68 m de altura, com portão de 13 × 56 m. Almoxarifado de 50 × 40 m |

A laje cobre tudo com 6 m de folga e vai até x = 45 m na frente. Com o talude, o nível 3 ocupa 277 × 250 m. As torres têm, acima da altura da tabela, 1,5 m de platibanda e 4 m de mastro com a luz de obstáculo: o ponto mais alto fica a 51,5 m no nível 2 e a 73,5 m no 3. No nível 1, é a antena do escritório, a 15 m.

| Parte | Como é |
|---|---|
| Dente de serra | Cada dente (10 m no nível 2, 12 m no 3) sobe de −X para +X e termina num vidro vertical virado para a frente. É a silhueta que separa a fábrica do galpão de integração, vista de cima |
| Torres | O tanque fica em pé numa mesa giratória, atrás do portão sempre aberto, com plataformas em ferradura a cada 6,5 m e uma ponte no alto. No nível 2, ele tem o diâmetro do Kestrel 9 e a altura dos tanques do 1º estágio (31,1 m); no 3, 5,2 m de diâmetro e 48 m de altura |
| Estações | Do portão para os fundos: o berço vazio do estágio pronto, os tanques em solda orbital (um anel em volta do casco) e os anéis e domos que esperam. No nível 3, robôs dos dois lados. Os tanques, anéis e domos são do modelo: alumínio cru, sem pintura |
| Pátios | Contêineres na oficina. Nos níveis 2 e 3, pilhas de chapas e anéis sob o pórtico rolante, na cor de destaque |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/Factory/SM_Factory_N1` | `Line_1`, `Logo_Front_Oficina` |
| Nível 2 | `/Game/Buildings/Factory/SM_Factory_N2` | os do nível 1, mais `Line_2A` (1º estágio do Kestrel 9), `Line_2B` (2º estágio), `Logo_Front_Tanques` e `Logo_TorreTanques` |
| Nível 3 | `/Game/Buildings/Factory/SM_Factory_N3` | os do nível 2, mais `Line_3A` e `Line_3B` (núcleos pesados de até 60 m), `Logo_Front_Linha` e `Logo_TorreLinha` |

- **`Line_*`:** como os `Bay_*` do galpão: a ponta de trás do estágio deitado (no 1º estágio, o plano dos bocais), no eixo dele, com o nariz para −X. O eixo fica a 1,80 m no nível 1, 3,35 m no 2 e 4,55 m no 3. O `Line_2B` é para o 2º estágio sem o motor, que passaria 5,5 m para fora do berço.
- **`Logo_*`:** na fachada ou no alto da torre, olhando para +X. Não há logotipo no telhado, por causa dos dentes.
- **Slots:** os do galpão de integração, mais `Lamp`, nas luzes de obstáculo das torres (níveis 2 e 3), e os de detalhe (`GlossWhite`, `LightPanel`, `Screen*`, `Solar`, `Oak` e `Wood`).
- **Verificação da fábrica:** a mesma do galpão, no gerador (o estágio passa pelo portão com 1 m de folga, cabe na nave, nada entra no casco e nada fica no caminho dele até a ponta do pátio), nas medidas (nenhum prédio ou pátio ocupa o lugar de outro) e na importação (limites, altura, sockets e slots).

## Bancada de teste

Onde motores e estágios são acesos presos ao chão, antes de voar. As medidas estão em `Tools/Art/teststand_params.py`, e o gerador é o `Tools/Art/build_teststand.py`, com um arquivo por nível (`teststand_n1.py`, `_n2.py` e `_n3.py`) e o banco comum aos três em `teststand_props.py`. É a primeira construção em que **cada nível é outra geração de tecnologia**, como pede o GDD: o que já existe fica no lugar e é reformado. Por isso, ao contrário do galpão e da fábrica, um nível **não** contém todas as peças do anterior.

- **Pivô (0, 0, 0):** no chão do sítio, no eixo da torre do nível 2. O piso fica em z = 0,15 m, com a laje e o talude das outras construções. Nada é escavado: os jatos saem por cima do piso, entre paredes.
- **Eixos:** +X é a frente, por onde chegam os estágios, em trilhos. Todos os jatos saem para −X, então esse lado deve ficar livre no mapa.

| Nível | A ideia | O que entra | O que é reformado |
|---|---|---|---|
| 1 | Improviso | Banco horizontal para um motor: bloco de empuxo de concreto, rampa que desvia o jato, toldo de lona, contêineres de controle, tanques sobre uma carreta, barreiras de concreto | |
| 2 | Industrial | Torre de treliça de 42 m para o 2º estágio em pé, com defletor de aço e monovia; caixa-d'água; parque de tanques; casamata de controle com fresta de vidro | O banco vira uma célula de concreto, com um silenciador de 31 m e chaminé. Saem o toldo, a rampa, a carreta, as barreiras e os contêineres |
| 3 | Ponta | Bancada dupla de concreto, de 100 m, com um vão para o núcleo pesado e outro para o 1º estágio do Kestrel 9; guindaste giratório; dilúvio com dois reservatórios e bacia de reúso; esferas criogênicas; centro de operações de vidro, em balanço | A torre é fechada com painéis e ganha um difusor de vácuo com ejetores de vapor, no lugar do defletor: o motor de vácuo é testado como se estivesse no espaço. Entra a usina de vapor |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −40 a 45, y de 40 a 84 | 14 m (postes de luz) |
| 2 | x de −70 a 66, y de −42 a 84 | 58 m (para-raios) |
| 3 | x de −124 a 106, y de −136 a 84 | 128 m (para-raios) |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/TestStand/SM_TestStand_N1` | `Stand_1`, `Logo_Bloco` |
| Nível 2 | `/Game/Buildings/TestStand/SM_TestStand_N2` | os do nível 1, mais `Stand_2` e `Logo_Caixa` |
| Nível 3 | `/Game/Buildings/TestStand/SM_TestStand_N3` | os do nível 2, mais `Stand_3A`, `Stand_3B` e `Logo_Dupla` |

- **`Stand_1`:** o gimbal do motor deitado, em (0, 60, 2,55), com o bocal para −X: o +Z do motor aponta para o +X da bancada.
- **`Stand_2`:** a origem do 2º estágio em pé (o plano de separação), em (0, 0, 20). O bocal do motor de vácuo desce 5,5 m abaixo dela.
- **`Stand_3A` e `Stand_3B`:** o plano dos bocais do núcleo pesado (até 60 m, 5,2 m de diâmetro), em (0, −111, 28), e do 1º estágio do Kestrel 9, em (0, −89, 28).
- A rotação dos sockets é zero. Os estágios ficam em pé, como na plataforma; só o motor do `Stand_1` é girado pelo código.
- **Slots:** os das plataformas de lançamento (`PAD_SLOTS`): as construções, as pinturas brilhantes, a fuligem, as luzes e as telas. A água da bacia usa o `Glass`.
- **Pistas:** estão em `ROADS`, no `teststand_params.py`. Nada pode ficar em cima delas.
- **Verificação da bancada:**
  - nas medidas: nada ocupa o lugar de outra coisa no mesmo nível, nem de uma pista, e tudo cabe na laje;
  - no gerador: nenhum vértice entra no motor, nos estágios nem nos bocais (os anéis de fixação ficam a 2 cm do casco), e a frente de cada posição fica livre para o estágio entrar; o motor do banco encosta no flange, em x = 0; nada em cima das pistas; nenhuma parte solta nem ponta de cabo no ar;
  - na importação: limites, altura, sockets e slots, como nas outras construções.

## Depósito de propelente

Onde o querosene, o oxigênio e os gases chegam, ficam guardados e seguem para a plataforma. As medidas estão em `Tools/Art/depot_params.py`, e o gerador é o `Tools/Art/build_depot.py`, com os tanques, tubos e mastros do `build_teststand.py`. Como na bancada, cada nível é outra geração de tecnologia, e um nível **não** contém todas as peças do anterior.

- **Pivô (0, 0, 0):** no chão do sítio, no meio do pátio do nível 1. Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, por onde a tubulação sai para a plataforma. Os caminhões entram e saem por −X.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Um caminhão-tanque, três tanques em armação de contêiner, um vaso criogênico, uma bomba sob lona, mangueiras pelo chão e um contêiner de escritório | |
| 2 | Industrial | Posto de descarga coberto, com duas vagas e um caminhão; oito vasos de oxigênio em pé, em dique; quatro tanques de querosene deitados, sob telhado; hélio e nitrogênio em feixes de tubos de alta pressão; casa de bombas; água de incêndio, com canhões em torres; tubulação elevada de 106 m | Sai tudo do nível 1, menos os postes de luz |
| 3 | Ponta | Planta de oxigênio: compressores, resfriamento e a torre fria, de 54 m, que separa o ar; tanque de oxigênio de 26 m de diâmetro; tanque de metano, de concreto, com 30 m; usina de sub-resfriamento; tocha; centro de operações | O posto ganha pilares em Y e teto solar; o querosene vai para um cofre blindado; os vasos ganham uma tela de lâminas; a casa de bombas é revestida; a tubulação vira uma ponte coberta de 166 m; sai a cabine |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −26 a 24, y de −18 a 18 | 12 m (postes de luz) |
| 2 | x de −64 a 64, y de −34 a 38 | 42 m (para-raios) |
| 3 | x de −72 a 124, y de −48 a 112 | 84 m (para-raios) |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/PropellantDepot/SM_PropellantDepot_N1` | `Dock_1`, `Logo_Escritorio` |
| Nível 2 | `/Game/Buildings/PropellantDepot/SM_PropellantDepot_N2` | `Dock_2A`, `Dock_2B`, `Pipe_Out`, `Logo_Posto` |
| Nível 3 | `/Game/Buildings/PropellantDepot/SM_PropellantDepot_N3` | os do nível 2, mais `Logo_Tanque` e `Logo_Torre` |

- **`Dock_*`:** a vaga de um caminhão: o ponto do piso sob a válvula, na traseira da carreta, com a cabine para +X. O caminhão (`Tools/Art/truck.py`) tem 17,5 m. O do `Dock_1` e o do `Dock_2A` fazem parte do modelo; o `Dock_2B` e as duas vagas do nível 3 ficam livres.
- **`Pipe_Out`:** o meio da boca da tubulação, a 7,15 m do chão, de onde o código pode continuá-la até a plataforma: em x = 62 m no nível 2 e 122 m no 3, sempre em y = 28 m. A plataforma de nível 3 recebe os tubos por baixo do chão: o trecho entre os dois precisa descer.
- `Logo_Escritorio` olha para −Y; os outros, para +X. A rotação dos sockets é zero.
- **Slots:** os das construções, mais `Lamp` (níveis 2 e 3) e `Solar` (nível 3).
- **Verificação do depósito:**
  - nas medidas: nada ocupa o lugar de outra coisa, tudo cabe na laje e os mastros ficam a 1 m de tudo (`Tools/Art/layout.py`, o mesmo da bancada);
  - no gerador: o caminhão cabe em cada vaga, e o caminho até a borda da laje está livre;
  - na importação: limites, altura, sockets e slots.

## Controle de missão

De onde os lançamentos são acompanhados. As medidas estão em `Tools/Art/mission_params.py`, e o gerador é o `Tools/Art/build_mission.py`. Os objetos que dão vida (telas, consoles, cadeiras, letreiros, bandeiras, jardim) estão em `Tools/Art/props.py`, e os carros e a van, em `Tools/Art/car.py`, para servirem às próximas construções. Cada nível é outra geração, e um nível **não** contém todas as peças do anterior.

- **Pivô (0, 0, 0):** no chão do sítio, no meio da fachada da sala do nível 2. Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, para onde dão as janelas das salas. Os operadores olham para −X, para os telões, então quem está na frente do prédio vê as telas por trás deles.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Contêiner de 40 pés com a lateral aberta, quatro postos, quadro branco e dois telões; van de telemetria; antenas em tripés; gerador; toldo com café e varal de luzes; mastro de 12 m | |
| 2 | Industrial | Sala de 28 × 20 m e 10,5 m de altura, com 32 consoles em degraus, três telões de 6 m de altura e os relógios; duas alas de escritórios de concreto, com brises; antena no teto; estacionamento, jardim e bandeiras; mastro de 34 m | Sai o acampamento; a van vai para o estacionamento |
| 3 | Ponta | Duas salas redondas de 30 m de diâmetro, com telão curvo de 26 m; edifício em arco de quatro andares, que as une; torre de observação de 58 m; espelho d'água com um monumento; jardins e bosques; campo de seis antenas e duas parabólicas de 16 m; estacionamento com teto solar | O prédio do nível 2 fica no centro, com pele branca, lâminas de vidro, teto solar e consoles novos; saem o mastro, o jardim e o estacionamento antigos |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −14 a 18, y de −15 a 15 | 12 m (mastro) |
| 2 | x de −36 a 46, y de −38 a 38 | 34 m (mastro) |
| 3 | x de −84 a 66, y de −96 a 96 | 58 m (torre) |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/MissionControl/SM_MissionControl_N1` | `Room_1`, `Logo_Van` |
| Nível 2 | `/Game/Buildings/MissionControl/SM_MissionControl_N2` | `Room_2`, `Screen_2`, `Logo_Sala` |
| Nível 3 | `/Game/Buildings/MissionControl/SM_MissionControl_N3` | os do nível 2, mais `Room_3A`, `Room_3B`, `Screen_3A`, `Screen_3B` e `Logo_Torre` |

- **`Room_*`:** o ponto de vista do diretor de voo, em pé, olhando para −X. Serve a uma câmera dentro da sala.
- **`Screen_*`:** o meio do telão do centro, onde o código pode pôr a telemetria viva. No `Screen_2`, ele é plano, com 11,2 × 6 m; nos outros, curvo, com 12,9 m de raio, 13 m de arco e 7,4 m de altura.
- `Logo_Van` olha para −Y; os outros, para +X. A rotação dos sockets é zero.
- **Vidros:** o `Glass` é opaco. Para o interior ser visto de fora, os vãos das salas de controle só têm caixilhos e lâminas de vidro de lado, sem a placa. As outras janelas são opacas, como nas outras construções.
- **Slots novos, acesos:** usam o mesmo material, com emissão, e a emissão inicial foi calculada para 10 lux de Sol.

| Slot | Uso |
|---|---|
| `Screen` | O fundo azul das telas |
| `ScreenLine` | Os traços e letras frios das telas |
| `ScreenWarm` | Os traços de destaque das telas e os relógios |
| `LightPanel` | Luminárias, lâmpadas, postes e a luz diurna dos carros |

- **Pintura dos carros:** `GlossWhite`, `GlossBlack`, `GlossSilver`, `GlossRed` (também as lanternas) e `GlossBlue`, com rugosidade de 0,08 a 0,22. O `GlossGreen` e o `GlossYellow` são do foguete Sucuri. A pintura das paredes (0,45) deixava a lataria com cara de plástico.

- **Outros slots:** os das construções, mais `Lamp`, `Solar` e, do cenário, `Leaf`, `Bark` e `Wood` (os materiais `MI_Env*`).
- **Tamanho:** 90 mil, 480 mil e 919 mil triângulos, com Nanite, sem as plantas do jardim. Boa parte é carro (uns 32 mil cada).
- **Verificação do controle:**
  - nas medidas: nada ocupa o lugar de outra coisa, nem encosta no edifício em arco;
  - no gerador: o ponto de vista de cada sala está livre, e dele se vê o meio do telão;
  - na importação: limites, altura, sockets e slots.

## Centro de P&D

Onde a empresa inventa: motores, materiais, robôs e protótipos. As medidas estão em `Tools/Art/research_params.py`, e o gerador é o `Tools/Art/build_research.py`. Os objetos de oficina e laboratório estão em `Tools/Art/lab_props.py`, para as próximas construções. Cada nível é outra geração, com uma peça fixa: **a garagem onde tudo começou fica nos três**, preservada.

- **Pivô (0, 0, 0):** no chão do sítio, no meio da fachada dos laboratórios do nível 2. O nível 1 fica deslocado, em volta de (0, 46). Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, para onde dão a garagem e as salas abertas.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Garagem de tábuas de 9 × 8 m, com um Harrier-1 no carrinho, outro desmontado na bancada, impressora 3D, ferramentas e computador; foguete de sondagem no trilho; túnel de vento de compensado; carro | |
| 2 | Industrial | Bloco de 44 × 16 m, com cinco salas à vista (química, eletrônica, recepção, robótica e materiais) e dutos coloridos no teto; túnel de vento em circuito fechado de 6 m de diâmetro, com sala de jato livre; câmara de vácuo esférica de 15 m; jardim, estacionamento e torre de meteorologia de 26 m | A garagem vira memorial, num gramado com placa; sai o quintal |
| 3 | Ponta | Três volumes de vidro de 38 × 16 m, empilhados e girados, com terraços plantados; pátio de Marte de 51 × 50 m, com dois jipes-robôs, cratera e passarela; cúpula geodésica de 32 m, com habitat e estufa; área de pouso, com um protótipo de 24 m; praça de exposição e bosque | Os laboratórios perdem os pórticos e os dutos e ganham pele de losangos, teto verde e painéis solares; o túnel e a câmara são pintados; a garagem ganha um abrigo de vidro; o estacionamento ganha teto solar; sai o jardim |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −15 a 22, y de 34 a 62 | 6,6 m (cata-vento); as árvores vão a uns 8 m |
| 2 | x de −72 a 50, y de −38 a 62 | 26 m (torre de meteorologia) |
| 3 | x de −76 a 72, y de −96 a 84 | 47 m (antena da torre) |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/ResearchCenter/SM_ResearchCenter_N1` | `Lab_1`, `Logo_Garagem` |
| Nível 2 | `/Game/Buildings/ResearchCenter/SM_ResearchCenter_N2` | os do nível 1, mais `Lab_2` e `Logo_Laboratorios` |
| Nível 3 | `/Game/Buildings/ResearchCenter/SM_ResearchCenter_N3` | os do nível 2, mais `Lab_3`, `Yard_Mars` e `Pad_Hopper` |

- **`Lab_*`:** pontos de vista de fora para dentro, olhando para −X: o portão da garagem, a sala de eletrônica e o átrio da torre.
- **`Yard_Mars` e `Pad_Hopper`:** o meio do pátio de Marte e o da área de pouso, se o código quiser pôr ali algo que se mexa. Os jipes-robôs e o protótipo de hoje fazem parte do modelo.
- A rotação dos sockets é zero, e os logotipos olham para +X.
- **Vidros:** como no controle de missão, os vãos das salas à vista só têm caixilhos.
- **Slots novos:** `Oak` (madeira envernizada) e `Regolith` (o solo vermelho). Além deles, usa os slots das construções, das telas, da pintura dos carros e do jardim, mais `Nozzle`, `Foil` e `Stone`.
- **Tamanho:** 92 mil, 700 mil e 1,04 milhão de triângulos, com Nanite, sem as plantas do jardim.
- **Verificação do P&D:**
  - nas medidas: nada ocupa o lugar de outra coisa, e os mastros têm folga;
  - no gerador: cada ponto de vista está livre, e dele se enxerga pelo menos 2 m para dentro;
  - na importação: limites, altura, sockets e slots.

## Preparação de cargas

Onde o satélite é testado e fechado na carenagem, antes de seguir para o galpão de integração. As medidas estão em `Tools/Art/payload_params.py`, e o gerador é o `Tools/Art/build_payload.py`. Cada nível é outra geração, e um nível **não** contém todas as peças do anterior.

- **As peças de voo são as mesmas do jogo:** o Mirante-1, as asas solares e as metades da carenagem do Kestrel 9 são copiados dos geradores deles por `Tools/Art/payload_props.py`. Se uma delas mudar, basta gerar este prédio de novo. As cargas pesadas do nível 3 são essas peças ampliadas (1,42× na carenagem, com 5,2 m de diâmetro, como o núcleo pesado).
- **Pivô (0, 0, 0):** no chão do sítio, no meio da fachada da sala do nível 2. O nível 1 fica em volta de (0, 47). Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, para onde dão as salas e por onde saem as cargas.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Barracão de chapa em arco, de 21 × 12,4 m, com uma tenda limpa inflável dentro, filtros com dutos sanfonados e o satélite no carrinho; caminhão com contêiner climatizado; empilhadeira | |
| 2 | Industrial | Sala limpa de 30 × 28 m e 22 m de altura, com ponte rolante, o satélite com uma asa em teste e as metades da carenagem em pé; central de ar; vestiário com chuveiro de ar; jardim e estacionamento | O barracão é pintado e vira recebimento, com prateleiras; sai a tenda |
| 3 | Ponta | Duas linhas robotizadas sob um teto em ondas de 58 × 54 m, com a galeria de visitantes entre elas; câmara acústica com cunhas de espuma; cilindro de vácuo térmico; transportador com a carga encapsulada em pé; bosque | A sala ganha lâminas e teto solar; o vestiário, brises novos; o estacionamento, cobertura solar |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −28 a 30, y de 34 a 66 | 10 m (poste de luz) |
| 2 | x de −42 a 48, y de −36 a 66 | 31 m (para-raios) |
| 3 | x de −66 a 56, y de −130 a 66 | 31 m (para-raios) |

| Asset | Caminho na Unreal | Sockets |
|---|---|---|
| Nível 1 | `/Game/Buildings/PayloadFacility/SM_PayloadFacility_N1` | `Clean_1`, `Logo_Barracao` |
| Nível 2 | `/Game/Buildings/PayloadFacility/SM_PayloadFacility_N2` | os do nível 1, mais `Clean_2` e `Logo_Sala` |
| Nível 3 | `/Game/Buildings/PayloadFacility/SM_PayloadFacility_N3` | os do nível 2, mais `Clean_3A`, `Clean_3B`, `Clean_3C`, `Logo_Linhas` e `Carrier` |

- **`Clean_*`:** pontos de vista de fora para dentro, olhando para −X: o barracão, a sala limpa, as duas linhas e a câmara acústica.
- **`Carrier`:** o chão sob o meio do transportador, que anda ao longo de X. Ele faz parte do modelo.
- A rotação dos sockets é zero, e os logotipos olham para +X.
- **Fundos da sala limpa (níveis 2 e 3):** a comporta de carga, de 9,2 × 9 m, alinhada com a que se vê por dentro (entre as duas fica a antecâmara), a escada de emergência até a cobertura, as venezianas da casa de máquinas, as utilidades e o transformador. A faixa de 8 m atrás da sala fica livre para o caminhão; no nível 3, o bosque começa depois dela.
- **Gente:** nenhuma. As pessoas só entram quando houver a arte delas com movimento: veja [Pessoas](#pessoas-plano).
- **Vidros:** como nas outras, os vãos das salas à vista só têm caixilhos. Os slots são os do centro de P&D.
- **Tamanho:** 150 mil, 682 mil e 1,29 milhão de triângulos, com Nanite, sem as plantas do jardim.
- **Verificação da preparação de cargas:**
  - nas medidas: nada ocupa o lugar de outra coisa, e a carenagem em pé cabe sob a ponte rolante;
  - no gerador: cada ponto de vista está livre, e dele se enxerga pelo menos 2 m para dentro;
  - na importação: limites, altura, sockets e slots.

## Estação de rastreamento

De onde a empresa ouve e enxerga o foguete. As medidas estão em `Tools/Art/tracking_params.py`; o gerador é o `Tools/Art/build_tracking.py`, e as antenas estão em `Tools/Art/antenna_props.py`. Cada nível é outra geração, e um nível **não** contém todas as peças do anterior.

- **As antenas que apontam são peças separadas.** O prédio traz o pedestal e um socket `Ant_*`; a antena vem em duas malhas, para o código virá-la para o foguete.
- **Pivô (0, 0, 0):** no chão do sítio, no meio da fachada do prédio do nível 2. O nível 1 fica em volta dele. Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, para onde dão as salas à vista e as fendas das cúpulas.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Antena de tela de 7,3 m num reboque com sapatas; cabine de 20 pés com a lateral aberta, quatro bastidores e um posto; luneta de rastreio com assento, num tablado; van, gerador, vela de lona e mastro de 12 m | |
| 2 | Industrial | Prédio de concreto de 30 × 22 m, com a sala de rastreio de dois andares à vista, 12 consoles e os gravadores de fita; torre do radar, com sala envidraçada; antena de 18 m; radome geodésico de 11 m; cúpula da luneta; geradores; estacionamento; mastro de 38 m | Sai o acampamento; a antena de 7 m vira monumento no jardim |
| 3 | Ponta | Três antenas de 34 m sobre trilho circular; pirâmide de 26 m com três painéis de radar; sala de operações de 36 × 32 m sob um teto de madeira, com 36 consoles, paredão de telas e um globo de luz; três cúpulas; jardim com relógio de sol; bosque; mastro de 62 m | O prédio ganha pele branca, teto solar, bastidores e consoles novos; a torre, anéis em espiral; o radome e o pedestal são pintados; sai a cúpula de concreto |

| Nível | Laje, sem o talude | Ponto mais alto, sem as antenas |
|---|---|---|
| 1 | x de −16 a 18, y de −16 a 16 | 12 m (mastro) |
| 2 | x de −48 a 48, y de −46 a 46 | 38 m (mastro) |
| 3 | x de −120 a 66, y de −100 a 100 | 62 m (mastro) |

| Asset, em `/Game/Buildings/TrackingStation/` | Sockets |
|---|---|
| `SM_TrackingStation_N1` | `View_1`, `Ant_7`, `Logo_Cabine` |
| `SM_TrackingStation_N2` | `View_2`, `Ant_Radar`, `Ant_18`, `Logo_Predio` |
| `SM_TrackingStation_N3` | os do nível 2, mais `View_3`, `Ant_34A`, `Ant_34B`, `Ant_34C`, `Globe` e `Logo_Operacoes` |

| Antena | Socket do prédio | Raio do prato | Eixo de elevação, sobre o socket |
|---|---|---|---|
| `SM_TrackingStation_Antenna7_Mount` e `_Dish` | `Ant_7` | 3,65 m | 2,6 m |
| `SM_TrackingStation_Radar9_Mount` e `_Dish` | `Ant_Radar` | 4,5 m | 4,1 m |
| `SM_TrackingStation_Antenna18_Mount` e `_Dish` | `Ant_18` | 9 m | 7,2 m |
| `SM_TrackingStation_Antenna34_Mount` e `_Dish` | `Ant_34A`, `Ant_34B` e `Ant_34C` | 17 m | 19,6 m |

- **Como montar uma antena:** a `_Mount` vai no socket `Ant_*`, e gira em torno do Z (o azimute). A `_Dish` vai no socket `Elev` da `_Mount`, e gira em torno do Y (a elevação). Com rotação zero, o prato aponta para **+X**, na horizontal: assim, o yaw da base é o azimute, e o pitch do prato é a elevação. O curso é de 0 a 90°.
- **O globo de luz**, na sala de operações do nível 3, também são peças separadas, todas com o pivô no centro da esfera e postas no socket `Globe`. O globo tem o norte em +Z. Cada arco nasce deitado no plano XY, e os satélites são bolinhas presas a ele, dois por arco, em lados opostos (meia volta um do outro): girar o arco em torno do **Z local** os faz correr pela órbita, sem o arco sair do lugar.

| Peça | Inclinação e nó | Rotação do arco na Unreal, antes do giro |
|---|---|---|
| `SM_TrackingStation_Globe` | — | zero |
| `SM_TrackingStation_Orbit_A` | 28° e 10° | yaw 10, roll −28 |
| `SM_TrackingStation_Orbit_B` | 63° e 80° | yaw 80, roll −63 |
| `SM_TrackingStation_Orbit_C` | 97° e 150° (quase polar) | yaw 150, roll −97 |

- **`View_*`:** pontos de vista de fora para dentro, olhando para −X: a cabine, a sala de rastreio e a sala de operações.
- A rotação dos sockets é zero, e os logotipos olham para +X.
- **O que não se mexe:** a pirâmide e o radome (na vida real, o feixe da pirâmide é apontado sem mover nada), as lunetas, as cúpulas e a antena do monumento.
- **Slots:** os das construções, das telas, da pintura brilhante e do jardim, mais `Oak`. Não há slot novo.
- **Tamanho:** 86 mil, 540 mil e 859 mil triângulos, com Nanite, sem as plantas do jardim. Cada antena tem de 18 mil a 43 mil.
- **Verificação do rastreamento:**
  - nas medidas: nada ocupa o lugar de outra coisa, nenhum prato raspa no chão, e duas antenas não se alcançam em nenhuma posição;
  - no gerador: cada prato percorre de 0 a 90° sem bater na própria base, o giro dele não encontra o prédio, e de cada ponto de vista se enxerga o interior;
  - na importação: limites, altura, sockets, slots, o pivô das duas peças de cada antena e o raio do prato.

## Administração

A cara da empresa para quem chega. As medidas estão em `Tools/Art/admin_params.py`, e o gerador é o `Tools/Art/build_admin.py`. Cada nível é outra geração, com uma peça fixa: **o módulo do começo fica nos três**, primeiro como escritório e depois como café.

- **Pivô (0, 0, 0):** no chão do sítio, no meio da fachada da sede do nível 2. O nível 1 fica deslocado, em volta de (0, 57). Piso, laje e talude como nas outras construções.
- **Eixos:** +X é a frente, para onde dão as entradas e os interiores à vista.

| Nível | A ideia | O que entra | O que é reformado ou sai |
|---|---|---|---|
| 1 | Improviso | Escritório de 12 × 7 m, de dois módulos pré-fabricados, aberto para um deque com pergolado; duas mesas, o quadro de planos, uma maquete e o canto do café; carros e bicicletas | |
| 2 | Industrial | Sede de concreto de 52 × 18 m e seis andares, com fachada em grelha, saguão de 6 m de altura, sala do conselho em balanço no último andar e marquise; auditório redondo de 22 m; fonte com uma escultura de órbitas; jardim, estacionamento e bandeiras | O módulo vira café |
| 3 | Ponta | Torre de 24 andares que torce 80° até o alto, com três jardins suspensos e a agulha a 122 m; passarela até a sede; centro de visitantes de 84 m, com um Kestrel 9 inteiro; planetário de 22 m com um anel; arquibancada com telão; parquinho; parques | A sede fica branca, com jardineiras e teto solar; o auditório ganha ripas de madeira; o estacionamento, cobertura solar |

| Nível | Laje, sem o talude | Ponto mais alto |
|---|---|---|
| 1 | x de −18 a 18, y de 42 a 72 | 9 m (antena) |
| 2 | x de −40 a 50, y de −58 a 72 | 36 m (antena) |
| 3 | x de −112 a 64, y de −154 a 126 | 122 m (agulha da torre) |

| Asset, em `/Game/Buildings/Administration/` | Sockets |
|---|---|
| `SM_Administration_N1` | `Hall_1`, `Logo_Modulo` |
| `SM_Administration_N2` | os do nível 1, mais `Hall_2`, `Hall_2B` e `Logo_Sede` |
| `SM_Administration_N3` | os do nível 2, mais `Hall_3A`, `Hall_3B`, `Logo_Torre`, `Logo_Museu`, `Screen_Publico` e `Planets` |
| `SM_Administration_Planets` | — |

- **O foguete do museu é o de voo:** os dois estágios, os motores, as metades da carenagem e o Mirante-1 são copiados dos geradores deles, em tamanho real e afastados entre si, para mostrar o que há dentro. Se um deles mudar, basta gerar este prédio de novo.
- **`SM_Administration_Planets`:** o móbile do saguão da torre, uma peça separada para girar inteira, devagar, em torno do Z. O pivô é o ponto de fixação, no alto, e vai no socket `Planets`.
- **`Screen_Publico`:** o meio do telão da arquibancada, que olha para **−X**, com 18 × 9,4 m. Serve para a transmissão do lançamento.
- **`Hall_*`:** pontos de vista de fora para dentro, olhando para −X: o módulo, o saguão da sede, a sala do conselho (`2B`), o saguão da torre e o museu.
- A rotação dos sockets é zero, e os logotipos olham para +X.
- **O nome na fachada:** "ORBITAL VENTURES" está modelado nos letreiros. Quando o jogador puder dar nome à empresa, eles precisam virar texto do código.
- **Gente:** nenhuma, como nas outras (veja [Pessoas](#pessoas-plano)).
- **Slots:** os das construções, das telas, da pintura brilhante e do jardim, mais `Oak`, `Regolith`, `Nozzle` e `Foil`. Não há slot novo.
- **Tamanho:** 95 mil, 509 mil e 1,92 milhão de triângulos, com Nanite, sem as plantas do jardim. O nível 3 é a maior malha das construções.
- **Verificação da administração:**
  - nas medidas: nada ocupa o lugar de outra coisa, o foguete aberto cabe no museu, e o planetário fica longe da torre;
  - no gerador: de cada ponto de vista se enxerga o interior, e o móbile gira sem encostar em nada;
  - na importação: limites, altura, sockets, slots e o pivô do móbile.

## Construções de apoio

A portaria, a subestação elétrica e os bombeiros, de **nível único**. As medidas estão em `Tools/Art/support_params.py`, e o gerador é o `Tools/Art/build_support.py`; os veículos estão em `Tools/Art/fire_trucks.py`. Piso, laje e talude como nas outras construções.

- **As cancelas e os veículos são peças separadas**, para o código poder abrir a portaria e mandar os bombeiros a um acidente.
- **Eixos:** +X é a frente. Na portaria, +X é o lado de **fora** da base.

| Asset, em `/Game/Buildings/Support/` | O que é | Laje, sem o talude | Ponto mais alto | Sockets |
|---|---|---|---|---|
| `SM_Support_Gatehouse` | Cobertura em asa sobre quatro faixas (duas entram, em y negativo, e duas saem); guarita; arco da trajetória, com um foguete no alto; casa de identificação; via de 15 m só para as cargas grandes, com portão; maquete de 15 m do Kestrel 9 e o muro com o nome | x de −32 a 36, y de −59 a 40 | 22,5 m | `View_Gate`, `View_Reception`, `Barrier_1` a `Barrier_4`, `Logo_Portico` |
| `SM_Support_Substation` | Torre da linha, dois vãos de alta tensão completos (pórtico, para-raios, seccionadora, disjuntor e transformadores de medida), barramento, dois transformadores de potência, casa de controle, baterias e geradores | x de −46 a 38, y de −30 a 30 | 34 m | `View_Control`, `Logo_Controle` |
| `SM_Support_FireStation` | Galpão de quatro baias, com os armários da equipe; ala com a sala de alarme e terraço; torre de treinamento de 18 m; pátio de treino com fogo; caixa d'água | x de −44 a 34, y de −38 a 38 | 25 m | `View_Hall`, `View_Watch`, `Truck_1` a `Truck_4`, `Logo_Quartel` |

| Peça solta | Vai em | Pivô e movimento |
|---|---|---|
| `SM_Support_Barrier_Arm` | `Barrier_1` a `Barrier_4` | O eixo. Ela se estende em **+Y**, na horizontal. Para abrir, gira em torno do **X** do socket, levantando a ponta, até 85° (no FRotator da Unreal, roll **negativo**) |
| `SM_Support_FireEngine` (autobomba com escada) | `Truck_1` | O chão, no meio do veículo, com a frente em +X |
| `SM_Support_CrashTender` (caminhão de aeroporto 6 × 6) | `Truck_2` e `Truck_3` | Idem |
| `SM_Support_Ambulance` | `Truck_4` | Idem |

- **`Barrier_1` e `_2`** são das faixas de entrada; **`_3` e `_4`**, das de saída.
- **`Truck_*`:** a vaga de cada veículo, já virado para a saída (+X). As rodas e as portas dos veículos não são peças separadas.
- A rotação dos sockets é zero, e os logotipos olham para +X.
- **As portas do quartel** estão recolhidas sob o teto, no modelo.
- **Slots:** os das construções, das telas, da pintura brilhante e do jardim, mais `Oak`, `Nozzle` e `Stone`. Não há slot novo.
- **Tamanho:** 247 mil (portaria), 413 mil (subestação) e 90 mil triângulos (bombeiros), com Nanite, sem as plantas do jardim. Os veículos têm de 28 mil a 39 mil.
- **Verificação das construções de apoio:**
  - nas medidas: nada ocupa o lugar de outra coisa, os veículos cabem nas portas, e a via das cargas tem pelo menos 12 m;
  - no gerador: as quatro cancelas sobem de 0 a 85° sem bater em nada, cada veículo sai da vaga até a rua com o caminho livre, e de cada ponto de vista se enxerga o interior;
  - na importação: limites, altura, sockets, slots, o comprimento da cancela, e o tamanho e o pivô dos veículos.

## Pista de pouso

A pista da **Arraia**, uma construção de **nível único**, comprada quando o jogador libera a nave. As medidas estão em `Tools/Art/runway_params.py`, e o gerador é o `Tools/Art/build_runway.py`. Piso, laje e talude como nas outras construções, contornando a pista, o pátio e o piso dos prédios.

| Asset, em `/Game/Buildings/Runway/` | O que é | Limites, sem o talude | Ponto mais alto | Sockets |
|---|---|---|---|---|
| `SM_Runway` | A pista de 3 km por 60 m, de concreto em placas, com os acostamentos e as áreas de escape (com as divisas amarelas); as pinturas de cabeceira, de eixo, de toque e do ponto de mira; as marcas de pneu nas zonas de toque; as luzes de borda, de eixo, de cabeceira (com as barras de asa), da zona de toque, de rampa e de aproximação (em barras sobre postes, com os flashes sequenciais, até 300 m depois da área de escape); o localizador e a rampa de planeio do ILS, com as casas dos equipamentos; a pista de taxiamento, com as luzes verdes de eixo, a faixa de espera, a barra de parada vermelha, as luzes de guarda, as placas e as luzes azuis de borda; o pátio, com a vaga da Arraia e os mastros de luz; o hangar, com o teto em arco, as claraboias e as plataformas de manutenção; a torre de controle; e o prédio dos pilotos e dos passageiros | x de −1.920 a 1.920, y de −130 a 328 | 35 m | `Door_1`, `Door_2`, `Arraia_Stand`, `Arraia_Hangar`, `Windsock_1`, `Windsock_2`, `View_Tower`, `View_Hangar`, `Logo_Hangar` |
| `SM_Runway_HangarDoor` | Uma folha da porta do hangar: o quadro, as chapas onduladas, as janelas e as rodas | 18 m de largura e 10 m de altura | — | — |

- **Eixos:** a pista corre em **X**, com o meio dela em (0, 0). O pátio, o hangar e a torre ficam do lado **+Y**. O pivô é o chão do sítio.
- **O jogador escolhe onde ela fica,** e o código aplaina o chão embaixo. Em Alcântara, ela cabe paralela à costa, a 1,5 km a oeste da plataforma.
- **Sem números de cabeceira:** eles dependem da direção em que a pista fica. Se o jogo quiser mostrá-los, eles entram como decalque, calculados pelo código.
- **As folhas da porta** vão em `Door_1` e `Door_2`, fechadas, no plano dos trilhos, 90 cm à frente da parede. Para abrir, a `Door_1` corre 18,6 m em −X, e a `Door_2`, 18,6 m em +X, por trás das mãos-francesas da viga.
- **A Arraia** fica deitada de barriga, de trem baixado, nas vagas `Arraia_Stand` (no pátio) e `Arraia_Hangar`: o socket é o chão, e o yaw (270°) põe o nariz para −Y, para fora. O código a deita como em [Arraia](#arraia).
- **As birutas** são as do cenário (`SM_Biruta_*`), postas nos `Windsock_*`, cada um numa base de concreto ao lado da pista.
- **Slots:** os das construções, das luzes e da pintura brilhante (`GlossYellow` nas faixas amarelas, `GlossBlue` nas luzes do taxiamento, `GlossRed` nos postes de aproximação). Não há slot novo.
- **Tamanho:** 105 mil triângulos na pista, com Nanite, e 1,2 mil em cada folha.
- **As placas não têm letras:** a face é a cor da regra (vermelha, obrigatória; amarela, de posição), com o campo escuro da legenda. Os textos dependem do nome que o jogo der à pista e ao taxiamento.
- **Verificação:**
  - nas medidas: nada ocupa o lugar de outra coisa; a porta e a pista de taxiamento têm folga para a envergadura da Arraia, e o hangar tem lugar para as duas folhas abertas;
  - no gerador: as folhas correm de fechadas a abertas sem bater no hangar; a Arraia, rebocada da vaga do pátio até a do hangar, passa pela porta aberta sem tocar em nada; e a conferência de encaixe não acha partes soltas;
  - na importação: os limites com o talude, a altura, os sockets com o yaw, os slots e a largura da folha.

## Fazenda solar

**A fazenda é expansível**, por decisão do dono do projeto (19/12/2026): o jogador puxa campos novos a partir do centro, como num jogo de cidade, e cada um custa um valor. O nível do centro libera os modelos de campo até ele, e no nível 3 todos ficam disponíveis. Por isso ela é feita de módulos.

As medidas estão em `Tools/Art/solar_params.py`, e o gerador é o `Tools/Art/build_solar.py`; o que ela divide com o parque eólico (placas, inversores, baterias, salas de controle) está em `Tools/Art/energy_props.py`.

**O centro**, um por nível, em `/Game/Buildings/SolarFarm/`:

| Asset | O que tem | Laje, sem o talude | Ponto mais alto | Sockets |
|---|---|---|---|---|
| `SM_SolarFarm_N1` | Contêiner com os inversores, transformador, placas em paletes | x de 2 a 26, y de −22 a 22 | 12 m | `View_Control`, `Logo_Controle`, `Fields` |
| `SM_SolarFarm_N2` | Casa de controle, inversores, transformador grande | x de 20 a 56, y de −44 a 44 | 22 m | os mesmos |
| `SM_SolarFarm_N3` | Pavilhão de controle, baterias, jardim com três flores solares | x de 0 a 76, y de −66 a 66 | 28 m | os mesmos, mais `Flower_1` a `Flower_3` |

**Os campos**, que o jogador compra:

| Asset | Modelo | Liberado no nível | Módulo (X × Y) | Potência de pico estimada | Sockets |
|---|---|---|---|---|---|
| `SM_SolarFarm_N1_Field` | Duas mesas fixas sobre a grama | 1 | 16 × 22 m | 13,6 kW | — |
| `SM_SolarFarm_N2_Field` | Quatro fileiras que seguem o Sol, com meia via | 2 | 24 × 44 m | 53,7 kW | `Tracker_1` a `Tracker_4` |
| `SM_SolarFarm_N3_Field` | Duas fileiras duplas de dupla face, sobre pedra branca | 3 | 20 × 44 m | 69,7 kW | `Tracker_1` e `Tracker_2` |
| `SM_SolarFarm_N3_FlowerField` | Duas flores solares num jardim | 3 | 16 × 22 m | 27,0 kW | `Flower_1` e `Flower_2` |

**As peças soltas:**

| Peça | Vai em | Pivô e movimento |
|---|---|---|
| `SM_SolarFarm_N2_Tracker` | `Tracker_*` do campo do nível 2 | O eixo do tubo, no meio dele. Gira em torno do **Y**, até 55° para cada lado; em zero, as placas ficam na horizontal |
| `SM_SolarFarm_N3_Tracker` | `Tracker_*` do campo do nível 3 | Idem, até 60° |
| `SM_SolarFarm_N3_Flower` | `Flower_*` | O eixo de inclinação. Em repouso, olha para o zênite (+Z). Primeiro gira em torno do Z, para o lado do Sol, e depois inclina em torno do Y, até 70° |
| `SM_SolarFarm_Fence` | O contorno do conjunto | O pé do mourão, no começo de um trecho de 2 m em **+Y**. Os fios do alto inclinam para +X, que é o lado de fora |

**Como montar:**

- **A borda dos campos** é a de trás do centro, o socket `Fields`. Ao subir de nível, o código alinha o `Fields` do centro novo com o do antigo: o centro cresce para a frente e para os lados, e os campos ficam onde estão.
- **Reserva de espaço:** desde o nível 1, o jogo guarda o terreno do centro de nível 3 (76 m para a frente e 66 m para cada lado do `Fields`). Nenhum campo entra ali, ou a obra seguinte não caberia.
- **Encaixe:** os campos têm o pivô no meio do módulo e encostam uns nos outros, sem emenda à vista. O talude de um some sob a laje do vizinho, se os dois estão na mesma altura. Todos os lados são múltiplos de 2 m; em Y, os campos medem 22 ou 44 m, e os centros, 44, 88 e 132 m.
- **Giro:** o módulo pode girar 180°, mas não 90°, porque as fileiras só seguem o Sol com o tubo na direção norte-sul. As peças móveis não giram com o módulo. Os campos do nível 1 não giram: as mesas inclinam 12° para −Y, o lado do equador num sítio do hemisfério sul.
- **A via do nível 2:** cada campo traz meia pista na borda −Y. Dois campos, um deles girado 180°, formam a via inteira.
- **A cerca** vai em todo lado sem vizinho. A frente do centro já vem cercada, com a entrada. O mourão fica só no começo do trecho, e num contorno fechado o trecho seguinte traz o dele. A função `outline`, no gerador, mostra o cálculo.

**Medidas e verificação:**

- **A potência é uma estimativa nossa**, pela área de placas. Preços e produção são do M4.
- **Tamanho:** os centros têm 83 mil, 169 mil e 345 mil triângulos, com Nanite, sem as plantas do jardim; os campos, de 2 mil a 15 mil, também sem as peças móveis; as fileiras, 27 mil (nível 2) e 115 mil (nível 3); a flor, 12 mil; e o trecho de cerca, 468.
- **Verificação:** nas medidas, cada campo encaixa noutro igual, e cada centro cabe no seguinte; no gerador, nada acima da laje passa da borda do módulo, e as fileiras e a flor fazem o curso inteiro sem bater; na importação, limites, altura, sockets, slots e o tamanho e o pivô das peças soltas.

## Parque eólico

Três níveis, cada um de outra geração. As medidas estão em `Tools/Art/wind_params.py`, e o gerador é o `Tools/Art/build_wind.py`.

- **A expansão é uma turbina por vez**, com o próprio preço. Como na fazenda solar, o nível do centro libera os modelos até ele, e no nível 3 os três ficam disponíveis. As turbinas do centro vêm com ele.
- **Reserva de espaço:** os três centros têm o mesmo pivô, e cada um cabe no seguinte. O jogo guarda desde o começo a laje do nível 3 e não deixa pôr turbinas nela. Ao subir de nível, as turbinas do centro são trocadas; as compradas à parte ficam.
- **O centro do parque e as turbinas são separados.** O centro (`SM_WindFarm_N1` a `_N3`) tem a sala de controle, o transformador e o lugar das primeiras turbinas. Cada turbina é feita de três peças: torre, nacele e rotor. A torre traz a própria fundação, e por isso o jogo pode pôr mais turbinas em qualquer ponto do terreno.
- **Distância entre turbinas:** pelo menos 3 diâmetros do rotor lado a lado, e 7 na direção do vento. No nível 3, são 480 m e 1.120 m. As três do nível 1, já no centro, ficam a 2,5 diâmetros.
- **Longe da plataforma:** a ponta da pá do nível 3 chega a 198 m de altura.

| Asset, em `/Game/Buildings/WindFarm/` | Laje, sem o talude | Ponto mais alto, sem as turbinas | Sockets |
|---|---|---|---|
| `SM_WindFarm_N1` | x de −28 a 26, y de −40 a 40 | 12 m | `View_Control`, `Logo_Controle`, `Turbine_1` a `Turbine_3` |
| `SM_WindFarm_N2` | x de −34 a 58, y de −42 a 42 | 22 m | os mesmos, com uma turbina só, `Turbine_1` |
| `SM_WindFarm_N3` | x de −46 a 86, y de −58 a 58 | 28 m | idem |

| Turbina | Torre | Altura do eixo | Diâmetro do rotor | Potência de projeto |
|---|---|---|---|---|
| Nível 1 | Treliça, com leme na nacele | 24 m | 11 m | 30 kW |
| Nível 2 | Tubular, em 4 tramos | 78 m | 82 m | 2,3 MW |
| Nível 3 | Tubular, em 6 tramos, com gerador em anel e heliponto | 118 m | 160 m | 6,8 MW |

| Peça solta | Vai em | Pivô e movimento |
|---|---|---|
| `SM_WindFarm_N*_Tower` | `Turbine_*`, ou o terreno | O pé da torre, no chão. A fundação desce até 2,5 m abaixo dele (1,2 m no nível 1) |
| `SM_WindFarm_N*_Nacelle` | `Nacelle`, na torre | O rolamento do alto. Gira em torno do **Z**: o +X aponta para **de onde** o vento vem |
| `SM_WindFarm_N*_Rotor` | `Rotor`, na nacele | O centro do rotor. Gira em torno do **X**, em sentido horário para quem olha de frente (no FRotator da Unreal, roll **negativo**). As pás são fixas no cubo |

- **Tamanho:** os centros têm 113 mil, 239 mil e 359 mil triângulos, com Nanite, sem as plantas do jardim. Uma turbina inteira tem 15 mil, 38 mil e 60 mil.
- **Ritmo de giro sugerido**, com vento bom: 110, 17 e 10 voltas por minuto nos níveis 1, 2 e 3. A ponta da pá anda a 60 a 85 m/s nos três: quanto maior a turbina, mais devagar ela gira.
- **Verificação:** no gerador, as pás passam pela torre com folga em qualquer giro, e a nacele não encosta nelas; na importação, limites, altura, sockets, slots e o encaixe das três peças.
- **Slots das duas construções:** os das construções, das telas, da pintura brilhante e do jardim, mais `Oak`, `Stone` e `SignYellow`. Não há slot novo.

## Pessoas (plano)

Os prédios não têm pessoas. Por decisão do usuário, elas só entram no jogo quando houver a arte delas **com movimento**, e figuras paradas não servem de substituto. Este é o plano, num **pacote próprio**, depois que os prédios estiverem no mapa da base. Nada disto existe ainda no jogo.

- **Para quem serve:** a base inteira, e não só este prédio: técnicos, operários, motoristas e visitantes.
- **O que a arte faz:**
  - um modelo por tipo de pessoa, fora dos prédios, com esqueleto, pivô no chão entre os pés e frente para +X. Há dois estudos para começar, sem esqueleto, em `payload_props.py`: o técnico de sala limpa (`technician`), de macacão, capuz e óculos, e o operário de pátio (`worker`), de capacete e colete. Nenhum mostra a pele, o que dispensa expressão e cabelo;
  - poucas animações: parado, andando, trabalhando com as mãos, olhando o tablet e apontando;
  - nos prédios, um socket para cada lugar de pessoa, `Person_<Tipo>_<Pose>_<n>`. A rotação do socket dá a direção do olhar; hoje os sockets têm rotação zero, e a verificação precisa aceitar esta exceção.
- **O que o código faz:** põe uma pessoa em cada socket e, numa segunda etapa, faz as pessoas andarem entre eles.
- **Desempenho:** a câmera da base vê muita gente pequena. A proposta é animar quem está longe no próprio material (as poses gravadas em textura) e usar o esqueleto só perto da câmera. Isso ainda precisa ser medido, porque o deslocamento de vértices custa mais no Nanite e nas sombras virtuais.
- **Regra de roupa:** o macacão é só dos ambientes limpos e do vestiário; no pátio e no recebimento, capacete e colete.

## O que o código usa hoje

Quem modela sabe por esta tabela o que já aparece no jogo e o que ainda só está preparado. O código atualiza a tabela a cada passo do [roadmap](../Roadmap.md).

| Item do contrato | Situação no código | Desde |
|---|---|---|
| `SM_Kestrel9_Stage1`, `SM_Kestrel9_Stage2` | Achados pelo nome do veículo nos dados e empilhados pelos comprimentos dos dados. Sem o asset, a peça volta a ser um cilindro provisório. | M2 passo 4 |
| `Engine_NN` | Um motor por socket, na quantidade que os dados dizem. O código usa só a **posição** do socket. A rotação e a escala já chegam limpas, mas ainda não são lidas. | M2 passo 4 |
| `SM_Kestrel9_Fairing_A` e `_B` | Na ejeção, cada metade é empurrada para o seu lado (A em +Y, B em −Y) e gira em volta do pivô na base, como uma pétala. Depois cai pela gravidade da simulação. Por isso o pivô comum na interface de carga importa. | M2 passo 6 |
| Estágio separado | Solta-se com o motor e cai pela gravidade da simulação, girando devagar em torno do centro dos limites (bounds) da malha. | M2 passo 6 |
| Colisão | Desligada pelo código em todas as peças. | M2 passo 4 |
| `Exhaust` | A pluma de cada motor nasce aqui e vai para −Z do motor. O diâmetro da pluma vem da largura (bounds X) da malha do motor, que é a saída do bocal. Desde os efeitos do M2, a chama é um volume desenhado dentro de um cilindro das formas básicas da engine, com uma semente por motor; o centro dos `Exhaust` acesos também diz onde nasce o rastro de fumaça. | M2 passo 6; volume nos efeitos do M2 |
| `Top` | Ainda não usado: o empilhamento vem dos comprimentos dos dados. | — |
| Mirante-1 (`Bus`, `SolarWing`, `Wing_A/B`) | Dentro da carenagem, sobre o `Top` do 2º estágio, com as asas recolhidas (90° em torno do X do socket). Aparece quando a carenagem é ejetada. Na soltura, 60 s depois da inserção, o corpo sai para +Z a 0,4 m/s e gira devagar em torno do centro dos limites da malha. Dez segundos depois, as asas vão da pose recolhida à aberta (rotação zero) em 20 s. A câmera de perseguição passa a enquadrar o satélite a 25 m. Depois da soltura, o controle de atitude freia o giro e aponta o +Z do corpo (o telescópio) para a Terra, com o +X na direção do movimento. Abertas, as asas giram em torno do Y delas (o comprimento) até o +Z (as células) ficar de frente para o Sol. | M2 passo 6; soltura no 7a; atitude no 7b |
| `Aperture` | A câmera do satélite: 60 cm à frente do socket, olhando para o +Z dele, com o +X para cima na imagem. Com o satélite apontado para a Terra, ela mostra o chão 200 km abaixo. | M2 passo 7b |
| Câmera de bordo | Fica no lado **+X** do 2º estágio, 1,5 m acima do plano de separação e 0,4 m para fora do casco, olhando para trás. Detalhe de casco nesse trecho aparece em close. | M2 passo 6 |
| `SM_LaunchPad` | Na origem do mundo, girada 90° (yaw): o +X da plataforma aponta para o sul e a torre fica ao norte. O pátio (x de −40 a 50 m e y de −35 a 35 m, nos eixos da plataforma) é recortado do terreno do Cesium, girado junto. | M2, depois do passo 6 |
| `SM_LaunchPad_Arm` em `Arm_Fairing` e `Arm_S2` | Ligados até a contagem final. Na contagem, giram 70° em torno do Z do socket, para o −Y (o leste, com a plataforma girada): o da carenagem de T−10 a T−6 s, o do 2º estágio de T−6 a T−2 s. | M2, depois do passo 6 |
| `SM_LaunchPad_N1` e `SM_LaunchPad_N3`, com as peças `_N1_Mast`, `_N3_Arm`, `_N3_CrewArm` e `_N3_Crane` | Ainda não usados: o jogo só tem a plataforma de nível 2. | — |
| `Vehicle` | O foguete fica na origem, que coincide com o socket, com o +X alinhado ao +X da plataforma: o sul, a orientação do voo. Não há rolamento: o +X continua para o sul até a órbita. | M2, depois do passo 6 |
| `Plume` | Onde o jato bate no defletor: o centro do vapor que transborda em volta da mesa na decolagem, e o ponto de onde a vala parte. | Efeitos do M2 |
| `Trench_Exit` | A saída da vala: a nuvem de exaustão sai daqui, rápida e rente ao chão, na direção de `Plume` para `Trench_Exit` (o sul, com a plataforma girada). | Efeitos do M2 |
| `Camera_*` | Ainda não usados. | — |
| Chão da base (`Data/Sites/Alcantara/relevo.ovhf`) | Desde o M2.5, passo 4b: 5 × 5 km de terreno próprio em volta da plataforma, no lugar do Cesium, plano sob o pátio (`SM_LaunchPad` assenta na altura zero, com 40 m de rampa em volta). Desde o 4c, com o material `M_BaseGround`: as texturas de `Content/Effects/Chao/` com força total, nas cores de uma paleta medida na foto de satélite, que guia onde vai cada tipo de chão. Desde o 4c2, cercado por 20 × 20 km de entorno real (`relevo_entorno.ovhf`), com o mesmo material, visível só na câmera da base. Desde os efeitos do M2, o terreno tem um furo do tamanho do pátio: ali o chão é só o modelo da plataforma, e o fosso e a vala ficam abertos. Como a plataforma não tem colisão, a câmera da base toma a altura do pátio dentro dele. Desde o mar vivo, a costa é refeita (`Terrain::ShapeCoast`): quinas arredondadas, uma praia em rampa de 1:25 que fica 2 m sob a água, e o mar (`M_BaseSea`, uma grade de 300 km) que se recorta na costa. A areia molhada e a película de água são pintadas pela distância até a costa. Desde o 4f, com `-GroundSource=regras`, o tipo de chão sai de regras sobre o relevo (`Terrain::BuildRuleGroundMaps`), sem a foto; e os rios do sítio (`Data/Sites/Alcantara/rios.txt`, do OpenStreetMap) são escavados no relevo, com a água de todos numa superfície só (`M_River`) e a mata ciliar nas margens. Desde o 4g, o chão tem quatro tipos (mato, capim seco, areia e laterita), e o verdor do mato sai das mesmas regras: verde nos vales e perto da água, seco nos altos. | M2.5 passos 4b, 4c, 4c2, 4f e 4g; furo nos efeitos do M2; costa no mar vivo |
| Texturas do chão (`Content/Effects/Chao/T_Chao_<Mato\|Capim\|Areia\|Terra>_<DH\|N>` e `T_Chao_Ruido`) | Provisórias, CC0 da Poly Haven: `leafy_grass` (mato verde), `withered_grass` (capim seco), `coast_sand_01` (areia) e `red_laterite_soil_stones` (laterita), em 2K. Desde o 4g, a `_DH` traz a cor (sRGB) com a altura no alfa, e a `_N`, a normal (DirectX). O mato, o capim e a laterita cobrem 2,5 m de chão; a areia, 6 m. O material usa o desenho da cor (o brilho em volta da média) e metade da variação de cor dela, vezes uma paleta de Alcântara: mato sRGB (0,19; 0,27; 0,15), capim (0,33; 0,32; 0,17), areia (0,74; 0,62; 0,51) e laterita (0,36; 0,25; 0,17). A altura mistura os chãos nas bordas: o mais alto naquele ponto ganha. Cada textura é lida com o ladrilhamento aleatório em hexágonos (desde o 4d), em três escalas: a de sempre, uma três vezes mais fina de perto e uma 14 vezes maior de longe. O `T_Chao_Ruido` não vem da arte: é gerado por `Tools/Effects/ruido.py`. | M2.5 passos 4c e 4g |
| Vegetação (`Content/Environment/`): grama, babaçual, mata ciliar, manguezal e restinga | Desde o passo 4h, onde cada espécie nasce sai do gerador de biomas: os ambientes e as camadas de cada um estão em `Data/Sites/Alcantara/biomas.txt`, com os modelos pelo caminho (veja o passo 4h no [roadmap](../Roadmap.md)). Nenhuma planta nasce no leito dos rios nem a menos de 40 m do pátio. Antes, as camadas eram escritas no código, e espalhadas desde o M2.5, passo 4d, por bioma, pelo mapa de tipos de chão e pela altura acima do mar (veja o passo 4d no [roadmap](../Roadmap.md)): a grama (`Comum/Grama`), a salsa-da-praia e a tiririca só até 300 m da câmera; o babaçu, as três árvores do mangue com as raízes da siriúba, o cajueiro, o murici, o mandacaru e a carnaúba no mapa inteiro. Cada planta ganha giro aleatório e escala de 0,8 a 1,4, conforme o modelo. As árvores ficam em pé; a grama e a vegetação rasteira deitam com a encosta. Nenhum modelo tem colisão nem entra nos campos de distância do Lumen. | M2.5 passos 4d e 4h |
| Cores de vértice da vegetação | Lidas pelo `M_Vegetation`: R a secura, G a sombra. Sem elas na importação, a planta fica preta (veja o Registro de 2026-12-09). | M2.5 passo 4d |
| Pedras, cerca, postes, placas, biruta, luz de obstáculo, contêineres e `Light_NN` dos postes | Ainda não usados: entram com os prédios da base, e as luzes dos postes, com a noite no jogo. | — |
| `SM_IntegrationHangar_N1`, `_N2` e `_N3`, com os sockets `Bay_*` e `Logo_*` | Ainda não usados: o galpão ainda não está no mapa da base, e as cores da empresa (`Livery`, `Livery2` e `Accent`) ainda não são trocadas. | — |
| `SM_Factory_N1`, `_N2` e `_N3`, com os sockets `Line_*` e `Logo_*` | Ainda não usados: a fábrica ainda não está no mapa da base. | — |
| `SM_TestStand_N1`, `_N2` e `_N3`, com os sockets `Stand_*` e `Logo_*` | Ainda não usados: a bancada ainda não está no mapa da base. | — |
| `SM_PropellantDepot_N1`, `_N2` e `_N3`, com os sockets `Dock_*`, `Pipe_Out` e `Logo_*` | Ainda não usados: o depósito ainda não está no mapa da base. | — |
| `SM_MissionControl_N1`, `_N2` e `_N3`, com os sockets `Room_*`, `Screen_*` e `Logo_*` | Ainda não usados: o controle ainda não está no mapa da base. | — |
| `SM_ResearchCenter_N1`, `_N2` e `_N3`, com os sockets `Lab_*`, `Yard_Mars`, `Pad_Hopper` e `Logo_*` | Ainda não usados: o P&D ainda não está no mapa da base. | — |
| `SM_PayloadFacility_N1`, `_N2` e `_N3`, com os sockets `Clean_*`, `Carrier` e `Logo_*` | Ainda não usados: a preparação de cargas ainda não está no mapa da base. | — |
| `SM_TrackingStation_N1`, `_N2` e `_N3`, com os sockets `View_*`, `Ant_*` e `Logo_*`, e as antenas `_Mount` e `_Dish` | Ainda não usados: a estação de rastreamento ainda não está no mapa da base. | — |
| `SM_Administration_N1`, `_N2` e `_N3`, com os sockets `Hall_*`, `Logo_*`, `Screen_Publico` e `Planets`, e o `SM_Administration_Planets` | Ainda não usados: a administração ainda não está no mapa da base. | — |
| `SM_Support_Gatehouse`, `_Substation` e `_FireStation`, com os sockets `View_*`, `Barrier_*`, `Truck_*` e `Logo_*`, e as peças `_Barrier_Arm`, `_FireEngine`, `_CrashTender` e `_Ambulance` | Ainda não usados: as construções de apoio ainda não estão no mapa da base. | — |
| `SM_SolarFarm_N1`, `_N2` e `_N3`, os campos `_N1_Field`, `_N2_Field`, `_N3_Field` e `_N3_FlowerField`, a cerca `_Fence` e as peças `_N2_Tracker`, `_N3_Tracker` e `_N3_Flower` | Ainda não usados: a fazenda solar ainda não está no mapa da base, não há compra de campos e nada gira com o Sol. | — |
| `SM_WindFarm_N1`, `_N2` e `_N3`, com os sockets `View_Control`, `Logo_Controle` e `Turbine_*`, e as peças `_Tower`, `_Nacelle` e `_Rotor` de cada nível | Ainda não usados: o parque eólico ainda não está no mapa da base, e nada gira com o vento. | — |
| `SM_Part_S_Q1_*` a `_Q4_*` `SM_Part_M_*` e `SM_Part_H_*` (peças de foguete das três classes) | Ainda não usadas: os dados do jogo só têm o Kestrel 9, e o editor é o M3. | — |
| `SM_Carcara_V1_*`, `SM_Carcara_V2_*` e `SM_Carcara_Collar` | Ainda não usados: o Carcará entra com as peças nos dados, no M3. | — |
| `SM_Tucano_V1_*`, `SM_Tucano_V2_*`, `SM_Tucano_Link`, `SM_LaunchPad_Tucano` e `SM_LaunchPad_Tucano_Arm` | Ainda não usados: o Tucano entra com as peças nos dados, no M3. | — |
| `SM_Albatroz_*`, `SM_LaunchPad_Albatroz` e as peças `_Arm`, `_CrewArm`, `_Carriage`, `_Catch_A` e `_Catch_B` | Ainda não usados: o Albatroz entra com as peças nos dados (M3), e a captura, com o voo de descida. | — |
| `SM_QueroQuero_*`, `SM_Sonda*`, `SM_LaunchPad_QueroQuero` e o mastro dela | Ainda não usados: o Quero-quero entra com as peças nos dados (M3), e a Sonda, com o tutorial. | — |
| `SM_Colibri_*`, `SM_LaunchPad_Colibri`, o mastro dela e `SM_LandingPad` | Ainda não usados: o Colibri entra com as peças nos dados (M3), e as pernas e a área de pouso, com o voo de descida. | — |
| `SM_Gaviao_*`, `SM_LaunchPad_Gaviao` e `SM_LaunchPad_Gaviao_Arm` | Ainda não usados: o Gavião entra com as peças nos dados, no M3. | — |
| `SM_Jaburu_*`, `SM_LaunchPad_Jaburu`, `SM_LaunchPad_Jaburu_Arm_S2` e `SM_LaunchPad_Jaburu_Arm_Fairing` | Ainda não usados: o Jaburu entra com as peças nos dados, no M3. | — |
| `SM_Guara_*`, `SM_LaunchPad_Guara` e as peças `_Arm_S2`, `_Arm_S3` e `_CrewArm` | Ainda não usados: o Guará entra com as peças nos dados (M3), e a ida à Lua, com o reacendimento do 3º estágio. | — |
| `SM_Jabuti_*` | Ainda não usados: o Jabuti entra com as missões tripuladas à Lua (M6+). | — |
| `SM_Tatu_*` | Ainda não usados: o Tatu entra com as missões tripuladas em órbita. | — |
| `SM_QueroLunar_*` | Ainda não usados: o Quero-quero Lunar entra com o pouso na Lua (M6+). | — |
| `SM_Caranguejeira_*` e `SM_LunarBrake_*` | Ainda não usados: a Caranguejeira e o estágio de frenagem entram com a base na Lua (M6+). | — |
| `SM_Sauva_*` | Ainda não usados: a Saúva entra com a estação em órbita (M6+). | — |
| `SM_Capivara_*` | Ainda não usados: a Capivara entra com as viagens à Lua (M6+). | — |
| `SM_JacareAcu_*` | Ainda não usados: o Jacaré-açu entra com a viagem a Marte (M6+). | — |
| `SM_Teiu_*` | Ainda não usados: o Teiú entra com o pouso em Marte (M6+). | — |
| `SM_Tamandua_*` | Ainda não usados: o Tamanduá entra com o pouso em Marte (M6+). | — |
| `SM_Arraia_*` e `SM_LaunchPad_Tucano_CrewArm` | Ainda não usados: a Arraia entra com o turismo e a pista de pouso (M6+). | — |
| `SM_Runway` e `SM_Runway_HangarDoor` | Ainda não usados: a pista entra com a Arraia e a colocação dos prédios. | — |
| `SM_Sucuri_*`, `SM_LaunchPad_Sucuri` e `SM_LaunchPad_Sucuri_Arm` | Ainda não usados: o Sucuri entra com as peças nos dados, no M3. | — |
| Slots de material | Ainda não são trocados pelo código. A pintura da empresa (`Livery`) vem no M3. | — |
| Câmera livre | Gira em volta do foguete inteiro, do 2º estágio ou do satélite, a qualquer ângulo, inclusive de baixo e de perto: todos os lados do modelo aparecem, e não só os que as outras câmeras mostram. A altura do alvo vem dos comprimentos dos dados; o satélite é tratado como um objeto de 15 m. | M2, depois do 7c |
| Chuva e nevoeiro (`Content/Effects/M_Rain`, `M_RainSplash`) | Do código, sem modelo da arte: as gotas são o cubo das formas básicas da Unreal, esticado, e os respingos, o quadrado delas, deitado no chão. A neblina e o nevoeiro são a névoa do terreno da base. Nenhum modelo de vegetação ou prédio reage à chuva ainda (sem folha molhada, sem poça). | M2.5 passos 4i e 4j |
| Massa da carga | Escolhida na tela de pré-voo, de 1 a 25 t. Muda só a simulação: o Mirante-1 aparece igual com qualquer massa. | M2 passo 7c |

## Cena: a Terra e a plataforma

Desde o passo 5 do M2, a Terra do jogo é o **Cesium for Unreal**: relevo mundial e imagens de satélite, carregados em tiles. Isso define o mundo onde todo modelo vai aparecer:

- **Origem do mundo:** a plataforma de Alcântara (2,31770° S, 44,36779° O), na altura do sítio nos dados: 16 m acima do elipsoide, a altura do terreno ali.
- **Eixos do mundo:** X para leste, Y para sul e Z para cima, em centímetros. São os eixos do Cesium e da simulação. O foguete fica de pé no +Z do mundo, então o +Z de cada peça continua sendo o eixo do foguete.
- **O chão na plataforma fica em z = 0.** Desde o passo 6 o sítio tem a altura do terreno (16 m). Em volta, o terreno sobe e desce com o relevo real, então um modelo grande, como a plataforma, precisa de uma base que entre um pouco no chão.
- **Sem token do Cesium**, o jogo usa um chão plano em z = 0. Imagens de revisão que dependem do terreno precisam do token.
- **Escala real:** a câmera vai do pé do foguete até a órbita. Detalhe fino só importa a poucos metros; de longe, o que conta é a silhueta e a pintura.

**A plataforma** segue estas regras: o pivô coincide com a origem do mundo, a base desce 20 m abaixo do pátio, e o modelo é feito com o +X para leste. No jogo, o código a põe girada 90°, com o +X para o sul. As medidas estão na seção [Plataforma de lançamento](#plataforma-de-lançamento).

## Cenário

A vegetação, as pedras e os objetos pequenos que dão cara a um sítio são organizados **por bioma, não por sítio**. Um bioma é um conjunto de plantas e de chão que aparece junto na natureza, como o manguezal ou a restinga. Cada sítio de lançamento diz quais biomas usa. Um sítio novo reaproveita os biomas que já existem e só cria os que faltam: um manguezal serve tanto a Alcântara quanto a Kourou.

### Os biomas de Alcântara

Alcântara é um mosaico ([fontes](#fontes-do-cenário)): manguezal na faixa do litoral, restinga nas praias, matas de galeria nas beiras dos rios e babaçu no interior. As formações secundárias, com ou sem babaçu, são hoje o tipo de vegetação mais comum no município, e a base fica no meio delas. O quarto bioma, `Comum`, junta as pedras, a grama genérica e os objetos que servem a qualquer sítio.

| Bioma (pasta) | Onde fica em Alcântara | Espécies e itens | Situação |
|---|---|---|---|
| `Babacual` | Interior: mata secundária aberta, a formação mais comum, com e sem babaçu (o babaçual e a capoeira) | Babaçu (*Attalea speciosa*), tucum, embaúba, ipê-amarelo e um arbusto de capoeira | Pronto: o babaçu com sete variações e as quatro espécies da capoeira |
| `MataCiliar` | Beiras de rio, brejos e baixadas úmidas | Buriti (*Mauritia flexuosa*) e juçara (*Euterpe oleracea*) | Pronto: as duas espécies |
| `Manguezal` | Faixa litorânea e margens da baía; o mangue cobre boa parte das bordas da ilha | Mangue-vermelho, siriúba e mangue-branco, as três dominantes | Pronto: as três espécies e um tufo de pneumatóforos |
| `Restinga` | Praias, como a de Itatinga, e dunas baixas | Salsa-da-praia e ciperáceas junto à praia; murici, cajueiro e mandacaru nos fruticetos; carnaúba | Pronto: seis espécies, com a carnaúba |
| `Comum` | Qualquer sítio | Pedras (arenito e dolomito), grama genérica, cerca de arame farpado, postes, placas da base, biruta, luz de obstáculo, contêineres | Prontos |
| `Jardim` | Os jardins dos prédios, em qualquer sítio | Oiti, ipê-amarelo, palmeira-imperial, ixora, cerca-viva, gramado cortado e lírio-da-paz de vaso | Pronto; falta o código plantar (veja [Pedidos](#pedidos)) |

Os biomas e os sítios estão em `Tools/Art/flora_params.py` (`BIOMES` e `SITES`), a mesma fonte do gerador e da verificação.

### Regras

| Regra | Valor |
|---|---|
| Escala | Real, 1 unidade do Blender = 1 m, como o resto do jogo |
| Pivô | No chão (z = 0), no pé da planta, dentro dela: o código põe o pivô sobre a altura do terreno |
| Base enterrada | A geometria desce até 0,5 m abaixo do pivô (`SINK`), para não flutuar num terreno inclinado. As pedras pequenas descem menos (6 a 30 cm), com o valor próprio da variação (`sink`). Os mourões da cerca descem o que as normas pedem: 0,5 m o de suporte e 0,6 m o esticador. O poste da rede desce o engastamento da norma, 1,70 m, e os vãos de cabos ficam no ar |
| Eixos | +Z para cima; o +X não tem significado, e o código gira cada instância à vontade |
| Pasta | `Content/Environment/<Bioma>/<Espécie>/`, com os materiais em `Content/Environment/Materials/` |
| Nomes | `SM_<Espécie>_<Estágio>_NN`, sem acento: `SM_Babacu_Adult_01`, `SM_Babacu_Young_01` |
| Variações | 3 a 5 por espécie, misturando estágios de vida quando eles mudam a forma (a pindoba, o mangue jovem), todas no mesmo arquivo de parâmetros |
| Folhagem | Geometria de verdade, com faces simples e material de dois lados. Nada de recorte por alpha (*masked*), que pesa mais no Nanite |
| Nanite | Ligado, com *shape preservation* em `PreserveArea` nas malhas com folhas: de longe, a copa mantém a área em vez de sumir. A 5.8 também tem `Voxelize`, a técnica nova para folhagem, que fica para testar com medida na M2.5 |
| Colisão | Nenhuma por enquanto, como nas outras malhas. Quando o jogo precisar (construir perto de árvores, por exemplo), vira pedido |
| Vento | Nenhum por enquanto. O movimento por vértice (WPO) custa caro no Nanite e nas sombras virtuais; se entrar, será só perto da câmera |

**Materiais.** A vegetação tem um material mestre próprio, o `M_Vegetation`, de dois lados, com uma instância por slot (`MI_EnvBark`, `MI_EnvLeaf`, `MI_EnvFruit`):

| Slot | Uso |
|---|---|
| `Bark` | Estipe, tronco, galhos, bainhas, raízes e estolões |
| `Leaf` | Folhas, folíolos, a raque (a nervura central da folha) e as partes verdes do cacto |
| `Fruit` | Frutos, flores, cachos, espiguetas e propágulos |

- **Sombra no canal G:** o canal G da cor de vértice escurece a cor (`× (1 − G)`). O gerador marca nele o fundo dos sulcos do mandacaru e as fendas do tronco, sem textura pintada. As outras malhas têm G = 0.
- **Cor viva e cor seca:** o canal R da cor de vértice mistura `BaseColor` (0) com `DryColor` (1). O gerador põe 0 a 0,3 nas folhas verdes (as mais velhas, mais amarelas) e 0,85 a 1 nas folhas secas.
- **Tom por instância:** `InstanceVariation` (0,25) clareia ou escurece cada cópia espalhada pelo terreno, com o `PerInstanceRandom`. Assim, a mesma árvore repetida não parece clonada.
- **Brilho especular:** `Specular`, 0,5 (o padrão da Unreal) em quase tudo. A folha do buriti e a da embaúba usam 0,2, com rugosidade 0,8: grandes e horizontais, elas refletiam o Sol alto direto para a câmera da base. Nas cores do `flora_params.py`, o quinto valor de um slot é o especular, depois do metálico.
- **Cores por espécie:** quando uma espécie tem cor própria (a folha escura e brilhante do mangue-vermelho, a acinzentada da siriúba), ela ganha instâncias `MI_<Espécie>_<Slot>` na pasta dela, com as cores do `flora_params.py`. Os slots sem cor própria ficam com as `MI_Env<Slot>`. A verificação confere qual instância está em cada slot.
- **Usage flags:** Nanite e instâncias (`used_with_instanced_static_meshes`), porque a vegetação vai ser espalhada em massa.
- **Pedras e objetos:** o `M_EnvSurface` tem o mesmo grafo do `M_Vegetation`, mas com um lado só, porque pedras são sólidos fechados. O slot é `Stone`, com a instância `MI_EnvStone`, e cada pedra tem cor própria (`MI_Arenito_Stone`, `MI_Dolomito_Stone`). Na pedra, o R mistura as manchas (a "cor seca") e o G escurece cavidades e sulcos.
- **Madeira e arame:** a cerca usa mais dois slots no `M_EnvSurface`: `Wood` (mourões) e `Wire` (arame), com as instâncias `MI_EnvWood` e `MI_EnvWire` e as cores próprias `MI_Cerca_Wood` e `MI_Cerca_Wire`. O mestre ganhou o parâmetro `Metallic`, com 0 em tudo e 1 no arame galvanizado. No arame, a "cor seca" é a ferrugem.
- **Concreto, porcelana e pintura:** o poste da rede usa mais três slots no `M_EnvSurface`: `Precast` (concreto pré-moldado), `Ceramic` (porcelana vidrada) e `Paint` (pintura, fibra e polímero), com as instâncias `MI_EnvPrecast`, `MI_EnvCeramic` e `MI_EnvPaint` e as cores próprias `MI_PosteRede_<Slot>`. O `Concrete` da plataforma é outro slot, do material dos veículos, e não serve aqui: ele não tem a cor seca nem o escurecimento pelo G. O poste de iluminação acrescenta `Lens` (`MI_EnvLens`), a lente das luminárias: escura, com os LEDs claros na "cor seca".

### Babaçu

A primeira espécie, gerada por `Tools/Art/build_flora.py`. As medidas das fontes: a adulta tem 15 a 20 m (até 30 m nas mais altas) e um estipe isolado de 25 a 60 cm de diâmetro. Ela tem 7 a 30 folhas pinadas, de 4 a 9 m, eretas e levemente arqueadas, com os folíolos regulares, num mesmo plano. A copa tem de 5 a 9 m de diâmetro, em média. Os estágios de vida são a pindoba (sem estipe visível), o palmiteiro e a adulta.

| Asset | Estipe | Folhas | Altura | Copa | Triângulos |
|---|---|---|---|---|---|
| `SM_Babacu_Adult_01` | 11,0 m, 40 cm | 20 verdes e 2 secas, de 7,0 m; 3 cachos | 18,1 m | 11,2 m | 57.604 |
| `SM_Babacu_Adult_02` | 14,5 m, 36 cm | 17 verdes e 1 seca, de 6,5 m; 2 cachos | 21,6 m | 11,0 m | 48.082 |
| `SM_Babacu_Adult_03` | 7,0 m, 46 cm, com 2,5 m de bainhas velhas | 24 verdes e 3 secas, de 7,0 m; 3 cachos | 14,8 m | 11,8 m | 64.688 |
| `SM_Babacu_Young_01` (pindoba) | Sem estipe visível | 9 verdes e 1 seca, de 4,8 m | 5,0 m | 8,5 m | 17.720 |
| `SM_Babacu_Young_02` (pindoba) | Sem estipe visível | 7 verdes e 1 seca, de 3,6 m | 4,2 m | 6,4 m | 14.162 |
| `SM_Babacu_Mid_01` (palmiteiro) | 2,5 m, 42 cm, com 2,0 m de bainhas velhas | 15 verdes e 2 secas, de 6,0 m | 8,8 m | 10,6 m | 31.838 |
| `SM_Babacu_Mid_02` (palmiteiro) | 5,0 m, 40 cm, com 2,5 m de bainhas velhas | 17 verdes e 2 secas, de 6,5 m; 1 cacho | 11,8 m | 10,8 m | 40.994 |

- **Palmiteiro:** o estágio intermediário das fontes. A faixa de altura dele, de 6 a 14 m, é estimativa nossa. As variações de 2026-12-11 atendem ao pedido de babaçus jovens e de porte médio: no babaçual, as copas deixaram de ter todas a mesma altura.

- **Copa:** a coluna mede o dobro da ponta mais afastada do eixo, o extremo da folha mais aberta. É mais que a média das fontes. A verificação aceita até 12 m.
- **Detalhes:** base do estipe alargada, anéis de cicatrizes das folhas, bainhas velhas presas logo abaixo da copa, cachos de coco pendentes e folhas secas penduradas rentes ao estipe. A pindoba tem uma folha seca deitada no chão.
- **Folíolos:** 110 de cada lado da raque, de até 1,05 m (proporcionais ao comprimento da folha), abrindo 38° para a frente, com as pontas caídas.

### Manguezal

As três espécies dominantes nos manguezais da baía de São Marcos, onde fica Alcântara. Numa amostra de um manguezal de São Luís, do outro lado da baía, foram 447 mangues-vermelhos, 119 siriúbas e 54 mangues-brancos em 620 árvores. Por isso o mangue-vermelho é o que deve aparecer mais quando o mangue for espalhado.

As três são árvores de folha larga, feitas por um gerador comum (`tree` no `build_flora.py`):
- **Galhos:** o tronco e os galhos crescem em níveis. Cada galho se divide num número fixo de filhos, com ângulo, comprimento e curvatura da espécie, e o último filho continua o eixo, sem deixar toco na ponta.
- **Altura:** o esqueleto é medido e escalado até a ponta mais alta chegar à altura pedida. A espessura do tronco não muda com a escala.
- **Folhas:** opostas e cruzadas, cada par a 90° do anterior, no tamanho real da espécie, nos dois últimos níveis de ramos. Cada folha é um losango de 2 triângulos. 3% delas saem amarelas.
- **Detalhes de cada espécie:** raízes-escora, raízes aéreas, propágulos e pneumatóforos.

| Espécie | O que a distingue (fontes) | No modelo |
|---|---|---|
| Mangue-vermelho (*Rhizophora mangle*) | Até 25 m. Raízes-escora em arco que partem do tronco e chegam à lama, e raízes aéreas que descem dos galhos | Folha de 12 × 5 cm, verde-escura e brilhante. 22 a 30 raízes-escora em alturas variadas, com um joelho perto do tronco, que se dividem até duas vezes. Raízes aéreas retas e propágulos pendentes de 20 a 30 cm |
| Siriúba (*Avicennia germinans*) | Nas partes mais altas e salinas do mangue. Pneumatóforos que saem da lama até um pouco acima da maré alta, cerca de 20 cm. Folhas de 5 a 8 cm | Folha de 8 × 3 cm, verde-acinzentada, e copa mais aberta. 300 a 500 pneumatóforos de 8 a 22 cm em volta, mais densos perto do tronco, até 6 m |
| Mangue-branco (*Laguncularia racemosa*) | Presente em toda a amostra, mas menor: até 11,3 m num levantamento | Folha de 9 × 4,5 cm, verde-amarelada, e copa mais estreita e alta |

| Asset | Altura | Copa | Triângulos |
|---|---|---|---|
| `SM_MangueVermelho_Adult_01` | 14,0 m | 14,2 m | 217.920 |
| `SM_MangueVermelho_Adult_02` (dois troncos) | 9,0 m | 8,2 m | 269.472 |
| `SM_MangueVermelho_Young_01` | 3,2 m | 3,8 m | 21.456 |
| `SM_Siriuba_Adult_01` | 12,0 m | 12,6 m | 191.450 |
| `SM_Siriuba_Adult_02` (dois troncos) | 8,0 m | 12,3 m | 221.724 |
| `SM_Siriuba_Adult_03` (dois troncos) | 15,0 m | 16,9 m | 229.724 |
| `SM_Siriuba_Pneumatophores_01` (tufo de 3 × 3 m, para espalhar no chão do mangue) | 0,22 m | — | 6.400 |
| `SM_MangueBranco_Adult_01` | 9,0 m | 6,1 m | 129.600 |
| `SM_MangueBranco_Adult_02` (dois troncos) | 6,0 m | 4,0 m | 155.664 |
| `SM_MangueBranco_Adult_03` | 11,0 m | 9,8 m | 129.600 |

- **Copa:** como no babaçu, a coluna mede o dobro da ponta mais afastada do eixo. Na siriúba, ela inclui os pneumatóforos. As fontes não dão o diâmetro da copa dessas espécies, então os limites da verificação (mangue-vermelho e siriúba até 18 m, mangue-branco até 12 m) são nossos, só para pegar um erro grosseiro.
- **Triângulos:** de 130 mil a 270 mil por árvore, bem mais que o babaçu. Uma copa densa com folhas do tamanho real e sem transparência pede dezenas de milhares de folhas por árvore. A M2.5 vai medir o custo de espalhar essas árvores; se pesar, a saída é a técnica `Voxelize` do Nanite ou menos folhas por ramo, e não folhas maiores.
- **O chão do mangue:** a lama, a água da maré e o relevo das margens ficam para a decisão do terreno, como o resto do relevo.

### Restinga

O levantamento da restinga da praia de Itatinga, em Alcântara ([Correia et al., 2020](#fontes-do-cenário)), registrou 148 espécies e descreveu três fisionomias. Elas vão da praia para o interior, e escolhemos as espécies que marcam cada uma:

| Fisionomia | Como é (fonte) | Assets |
|---|---|---|
| Campo aberto, junto à praia | Herbáceo, em solo quase sem matéria orgânica. Salsa-da-praia, *Ipomoea imperati*, *Cyperus ligularis*, *Mitracarpus strigosus* e *Chamaecrista diphylla*, com moitas isoladas de murici de 1 a 1,5 m. A carnaúba aparece aqui e no fruticeto fechado | Salsa-da-praia, *Cyperus ligularis*, murici baixo, carnaúba |
| Fruticeto aberto | Arbustos espaçados de 1,5 a 2 m (murici e *Tocoyena sellowiana*), com solo nu ou capim entre eles | Murici, mandacaru |
| Fruticeto fechado | Lenhosas de 2 a 6 m, com copas juntas; cajueiro, *Manilkara triflora*, *Ouratea fieldingiana* e outras | Cajueiro, mandacaru, carnaúba |

Quatro geradores novos se juntam ao de árvore, que faz o murici e o cajueiro:
- **Tapete rasteiro** (salsa-da-praia): estolões que andam pelo chão, enraízam nos nós e levam em cada nó uma folha num pecíolo, com flores de vez em quando. Cada tapete ocupa um quadrado de 3 m, para espalhar.
- **Touceira** (*Cyperus ligularis*): folhas em fita que saem da base e se curvam, e hastes triangulares com a umbela no topo (brácteas e espiguetas).
- **Palmeira de leque** (carnaúba):
  - **Estipe:** tem anéis, fendas finas na sombra e cor mais clara e gasta embaixo. Na parte de baixo, as bases dos pecíolos velhos são placas curvas, rentes e sobrepostas como escamas, numa espiral densa, cada uma com o entalhe em V da base bifurcada.
  - **Copa:** esférica, com as folhas em espiral, das novas, eretas, às velhas, abertas, e folhas secas penduradas.
  - **Folha:** um pecíolo achatado, grosso e amarelado na base, com espinhos curvos nas bordas, e um leque **plissado**. Cristas e vincos se alternam, e os vincos ficam na sombra, pelo canal G.
  - **Leque:** a metade de dentro é uma superfície contínua (`artlib.grid`, com os vértices compartilhados, para o sombreamento ficar suave). Daí para fora, cada segmento é solto, estreita e cai até a ponta, que seca. O leque todo dobra um pouco para cima ao longo do eixo.
  - **Cachos de flores:** longos, arqueiam para fora da copa.
- **Cacto de costelas** (mandacaru): tronco lenhoso curto, eixo central e braços que nascem dentro dele, fazem um cotovelo e sobem. As costelas são a seção em estrela do `sweep` (`shape`), com a crista fina e o sulco largo e escuro (`shade`, no canal G). Os gomos estreitam nas articulações, e o topo é uma cúpula. A cor vai do verde-azulado no topo ao mais seco e acinzentado perto do chão. Na crista de cada costela, a cada ~3,5 cm, há uma aréola: um tufo de feltro claro com 5 a 7 espinhos radiais e 2 a 4 centrais, amarelados.

| Espécie | Medidas das fontes | No modelo |
|---|---|---|
| Salsa-da-praia (*Ipomoea pes-caprae*) | Estolões que enraízam nos nós, a cada 7,6 a 17,8 cm. Folha em "pé de cabra", mais larga que comprida, de 6,4 a 12 cm. De 10 a 41 cm de altura. Flor rosa-arroxeada | Folha de 6,4 a 10 cm, 1,2 vez mais larga que comprida, num pecíolo de 5 a 16 cm. Raízes nos nós até −0,5 m |
| *Cyperus ligularis* | Touceira do campo aberto. **As fontes consultadas não dão a altura** | 0,55 a 0,9 m, **estimativa nossa**, a confirmar |
| Murici (*Byrsonima crassifolia*) | Moitas de 1 a 2 m na restinga. Folha elíptica, oposta, de 7 a 15 × 3 a 7 cm (média de 11,8 × 6,4 cm) | Arbusto de 2 a 4 troncos, folha de 11,8 × 6,4 cm |
| Cajueiro (*Anacardium occidentale*) | Lenhosa de 2 a 6 m no fruticeto fechado. Folha obovada, alterna, em média 16 × 8 cm | Tronco curto, galhos baixos e abertos que pousam no chão, folha alterna de 16 × 8 cm, mais larga perto da ponta |
| Carnaúba (*Copernicia prunifera*) | Estipe de 10 a 20 m (7 a 15 m noutras fontes) e 15 a 25 cm, com as bases dos pecíolos em espiral embaixo; copa esférica; folha palmada de 0,6 a 1,0 m, dividida até a metade; pecíolo espinhoso de 1,0 a 1,5 m; cachos de 1,5 a 3 m | Estipe de 19 a 25 cm, folha de 0,6 a 1,0 m, pecíolo de 1,0 a 1,5 m, cachos de 1,5 a 2,6 m. **Estimativas nossas:** 32 folhas na copa, 44 segmentos por folha e dobras de 3,2% do diâmetro da folha |
| Mandacaru (*Cereus jamacaru*) | Até 6 a 9 m; ramificado desde a base, tronco de 3 a 5 m com cerca de 20 cm; ramos articulados com 4 a 6 costelas (5 é o comum); aréolas com 5 a 7 espinhos radiais e 2 a 4 centrais | 5 costelas fundas, tronco de 18 a 22 cm, aréolas com o número de espinhos da fonte. **Estimativas nossas:** ramos de 13 cm, aréolas a cada 3,5 cm e espinhos de 0,8 a 4 cm |

| Asset | Altura | Copa | Triângulos |
|---|---|---|---|
| `SM_SalsaDaPraia_Patch_01` a `_03` (tapetes de 3 m) | 0,19 m | 4,0 a 4,3 m | 9.154 a 24.214 |
| `SM_Cyperus_Tuft_01` a `_03` | 0,57 a 0,90 m | 0,8 a 1,2 m | 1.796 a 2.177 |
| `SM_Murici_01` a `_03` | 1,27 a 2,09 m | 1,4 a 2,3 m | 7.056 a 14.112 |
| `SM_Cajueiro_01` a `_03` | 3,22 a 6,02 m | 6,4 a 12,3 m | 35.544 a 47.512 |
| `SM_Carnauba_Adult_01` a `_03` | 6,7 a 13,2 m | 5,3 a 5,6 m | 86.123 a 92.687 |
| `SM_Carnauba_Young_01` (sem estipe visível) | 1,9 m | 3,0 m | 25.405 |
| `SM_Mandacaru_01` a `_03` | 3,8 a 6,5 m | 1,5 a 1,7 m | 25.270 a 101.017 |
| `SM_Mandacaru_Young_01` (uma coluna só) | 1,4 m | 0,2 m | 4.916 |

- **Limites de copa nossos,** como no mangue: salsa-da-praia até 5 m, *Cyperus* até 2,5 m, murici até 4 m, cajueiro até 14 m, mandacaru até 6 m e carnaúba até 8 m.

### Mata ciliar

As beiras dos rios e os brejos do Maranhão, com as duas palmeiras que marcam a água doce. Mesmo gerador das outras palmeiras (`build_flora.py`): o buriti usa a palmeira de leque da carnaúba (`fan_palm`), e a juçara, a palmeira pinada de touceira (`pinnate_palm`, nova).

| Espécie | O que a distingue (fontes) | No modelo |
|---|---|---|
| Buriti (*Mauritia flexuosa*) | Caule solitário, até 20 m, sem espinhos. Folhas costapalmadas, arredondadas, de cerca de 3,5 m, com pecíolo de 1,6 a 4 m e 120 a 236 segmentos. Cachos de 2,5 a 3,7 m; frutos marrom-avermelhados de 5 × 4 cm. Em brejos, matas de galeria, nascentes e veredas, às vezes em buritizais quase puros | 14 folhas com leque de 2,6 a 3,4 m, 330° de abertura e as pontas dos segmentos bem caídas; pecíolo de 1,6 a 3,2 m; 90 segmentos por folha (abaixo da fonte, pelo custo de muitas cópias); estipe liso e cachos longos. O diâmetro do estipe, de 42 a 50 cm, é estimativa nossa |
| Juçara ou açaí (*Euterpe oleracea*) | Touceira com até 35 estipes de 3 a 20 m e 7 a 18 cm, eretos ou inclinados; palmito liso no topo; 12 a 14 folhas pinadas de 2 a 3 m, com as pinas pêndulas de 2 a 4,5 cm; um cone de raízes avermelhadas na base. Em várzeas e beiras de rio | Touceiras de 3 a 12 estipes, o mais alto no meio e os perfilhos inclinados para fora; 11 folhas por estipe, de 2 a 3 m, com 70 pinas de cada lado, pendentes; o palmito liso e o cone de raízes, no slot `Fruit`. O número de estipes e o comprimento das pinas (0,7 m) são estimativa nossa |

| Asset | Altura | Copa | Triângulos |
|---|---|---|---|
| `SM_Buriti_Adult_01` | 17,3 m | 8,8 m | 96.090 |
| `SM_Buriti_Adult_02` | 12,5 m | 9,3 m | 81.147 |
| `SM_Buriti_Adult_03` | 21,6 m | 8,5 m | 97.269 |
| `SM_Buriti_Young_01` | 3,0 m | 5,9 m | 49.699 |
| `SM_Jucara_Clump_01` (8 estipes) | 14,5 m | 8,6 m | 100.408 |
| `SM_Jucara_Clump_02` (5 estipes) | 9,7 m | 9,1 m | 67.828 |
| `SM_Jucara_Clump_03` (12 estipes) | 17,5 m | 12,0 m | 161.840 |
| `SM_Jucara_Young_01` (3 estipes) | 3,3 m | 4,7 m | 26.666 |

- **Folha do buriti fosca:** com o Sol alto, os leques refletiam o Sol direto para a câmera da base e saíam cor de creme. A instância da folha tem rugosidade 0,8 e brilho especular 0,2 (veja Materiais).

### Capoeira

A mata secundária, a formação mais comum do interior de Alcântara, no bioma `Babacual`. São quatro espécies: a embaúba, a pioneira das clareiras; o tucum, uma palmeira baixa e espinhosa; o ipê-amarelo, que floresce na estiagem; e um arbusto.

| Espécie | O que a distingue (fontes) | No modelo |
|---|---|---|
| Tucum (*Astrocaryum vulgare*) | Caule cespitoso, com 0 a 18 perfilhos levemente recurvados, às vezes solitário; 4 a 15 m e 15 a 20 cm; espinhos pretos e flexíveis em quase toda a planta, em anéis no estipe; folha ereta de até 5 a 7 m, com bainha e pecíolo de 1 a 2 m e 73 a 120 pares de pinas irregulares, esbranquiçadas embaixo. Na faixa litorânea pré-amazônica do Maranhão | Touceiras de 1 a 5 estipes; 9 folhas por estipe, de 4,2 a 5,8 m, eretas, com 95 pinas de cada lado em vários planos (as pinas irregulares); anéis de espinhos pretos a cada 10 a 16 cm. O tucum jovem não tem estipe. O número de folhas e o comprimento das pinas (0,9 m) são estimativa nossa |
| Embaúba (*Cecropia*) | Até 25 m e 45 cm (*C. pachystachya*); copa pequena, de poucos galhos grossos; folhas simples, alternas, nas pontas dos ramos, palmatilobadas, de 20 a 35 cm, com 5 a 12 lobos e pecíolo de 16 a 25 cm; face de baixo esbranquiçada | Copa em candelabro: o tronco nu até 60% da altura e 5 galhos que saem juntos do topo dele e sobem, com rosetas de 12 folhas palmadas e peltadas (7 a 10 lobos) nas pontas. A folha tem 40 cm, dentro da faixa de *C. glazioui* (25 a 80 cm), para a copa ler de longe. Não achamos qual embaúba ocorre em Alcântara |
| Ipê-amarelo (*Handroanthus serratifolius*) | Árvore decídua; as maiores com 25 m e 90 cm; ramificação dicotômica e copa ampla; casca pardo-acinzentada; folha composta, de folíolos serreados. No Maranhão, floresce de agosto a outubro | Duas formas, com a mesma árvore e a mesma semente: `Flor`, sem folhas e com cachos de flores amarelas nas pontas dos ramos (a estiagem), e `Folha`, para o resto do ano. A flor tem cor própria por variação (`MI_Ipe_Flor_01_Leaf`). A forma das folhas (simples, de 18 × 8 cm) é estimativa nossa |
| Arbusto da capoeira (genérico) | Não achamos levantamento que nomeie os arbustos das capoeiras de Alcântara | Arbusto de 3 a 5 caules, de 1,5 a 3,5 m, com folha de 10 × 4,5 cm. Estimativa nossa, até haver fonte |

| Asset | Altura | Copa | Triângulos |
|---|---|---|---|
| `SM_Tucum_Clump_01` (3 estipes) | 10,9 m | 8,1 m | 39.991 |
| `SM_Tucum_Clump_02` (1 estipe) | 8,9 m | 7,4 m | 14.368 |
| `SM_Tucum_Clump_03` (5 estipes) | 14,4 m | 9,7 m | 70.765 |
| `SM_Tucum_Young_01` (sem estipe) | 3,7 m | 5,5 m | 9.250 |
| `SM_Embauba_01` | 11,1 m | 5,1 m | 15.255 |
| `SM_Embauba_02` | 7,1 m | 3,4 m | 15.445 |
| `SM_Embauba_03` | 15,1 m | 6,8 m | 15.335 |
| `SM_Embauba_Young_01` | 3,1 m | 1,8 m | 15.265 |
| `SM_Ipe_Flor_01` | 13,0 m | 11,8 m | 43.684 |
| `SM_Ipe_Flor_02` | 9,0 m | 9,2 m | 43.684 |
| `SM_Ipe_Folha_01` | 13,1 m | 12,0 m | 27.300 |
| `SM_Ipe_Folha_02` | 17,0 m | 18,9 m | 27.300 |
| `SM_ArbustoCapoeira_01` (4 caules) | 2,2 m | 2,2 m | 15.648 |
| `SM_ArbustoCapoeira_02` (3 caules) | 3,4 m | 3,8 m | 11.736 |
| `SM_ArbustoCapoeira_03` (5 caules) | 1,6 m | 1,6 m | 19.560 |

- **Folha da embaúba fosca,** como a do buriti, e com o tom seco amarelado, e não o branco do verso: o material mistura a cor seca em cada instância, e o branco deixava a árvore inteira esbranquiçada.
- **Hoje o mapa usa só o ipê com folhas:** o clima do sítio, no próximo passo, vai trocar pela forma florida de agosto a outubro.

### Pedras

As falésias de Alcântara são sedimentares: a Formação Barreiras por cima e o Membro Alcântara da Formação Itapecuru por baixo, com pelitos, arenitos e dolomitos. Na base da falésia da Baronesa, um terraço de abrasão é coberto de dolomito, a pedra usada no calçamento da cidade. Daí as duas pedras do bioma: blocos de **arenito**, avermelhados e mosqueados, caídos das falésias, e lajes de **dolomito**, cinza-creme, aflorando no chão. Elas saem de um gerador só (`rock` no `build_flora.py`):

- **Forma:** uma icosfera nas medidas da pedra, cortada por planos de fratura com quinas arredondadas (um mínimo suave entre a superfície e cada plano). Nas lajes, os cortes são quase todos verticais, mais um no topo. As quinas ganham **lascas** conchoidais (bacias rasas), e algumas pedras têm **fendas** de junta que as atravessam, serpenteando. Em volta das fendas, a malha é subdividida duas vezes antes do relevo, para o fundo e as bordas da fenda ficarem definidos.
- **Relevo em três escalas:** o volume, as ondulações e o grão, ao longo da normal suavizada (sem suavizar, o relevo dobrava a superfície nas quinas vivas).
- **Arenito do Barreiras:** camadas de espessura irregular nas laterais, com algumas faixas **ferruginosas**, escuras e um pouco salientes (mais duras); **estratificação cruzada**, em lâminas inclinadas; **alvéolos** de intemperismo (tafoni) em manchas, mais perto do chão; raros **seixos de quartzo** (claros) e **nódulos de ferro** (escuros); e o mosqueado em duas escalas, com o grão miúdo na cor.
- **Dolomito:** **laminação** fina nas laterais, cavidades de dissolução rasas e **fraturas poligonais** no topo das lajes (um padrão de Voronoi deformado por ruído), com **manchas de líquen** no topo.
- **Todas:** uma mancha de terra até uns 8 cm acima do chão, e a sombra nas cavidades e nas fendas (G).
- **Altura exata:** o gerador estica a pedra em z até o topo chegar à altura pedida, com o pé no `sink` da variação.
- **Cascalho:** pedrinhas de 4 a 22 cm num disco, para espalhar junto dos blocos. **Calçada:** seis lajes de dolomito lado a lado, separadas por juntas de 3 a 8 cm, cada uma com uma altura, como o terraço de abrasão da Baronesa.

| Asset | Tamanho (c × l) | Altura acima do chão | Enterrada | Triângulos |
|---|---|---|---|---|
| `SM_Arenito_Boulder_01` | 1,9 × 1,4 m | 1,10 m | 0,50 m | 204.856 |
| `SM_Arenito_Boulder_02` | 1,1 × 0,9 m | 0,60 m | 0,30 m | 53.274 |
| `SM_Arenito_Boulder_03` | 2,4 × 1,9 m | 1,45 m | 0,50 m | 198.934 |
| `SM_Arenito_Block_01` (anguloso, 9 fraturas) | 2,6 × 1,5 m | 1,30 m | 0,50 m | 236.442 |
| `SM_Arenito_Block_02` | 1,5 × 1,0 m | 0,85 m | 0,50 m | 70.738 |
| `SM_Arenito_Ledge_01` (laje em camadas) | 2,3 × 1,5 m | 0,45 m | 0,50 m | 173.404 |
| `SM_Arenito_Stone_01` e `_02` | 0,45 e 0,32 m | 0,24 e 0,16 m | 0,08 e 0,06 m | 5.120 |
| `SM_Arenito_Gravel_01` e `_02` (cascalho) | discos de 2,4 e 1,6 m | até 0,22 e 0,14 m | 0,06 e 0,05 m | 57.600 e 19.200 |
| `SM_Dolomito_Slab_01` | 2,4 × 1,6 m | 0,28 m | 0,50 m | 175.100 |
| `SM_Dolomito_Slab_02` | 3,6 × 2,2 m | 0,35 m | 0,50 m | 166.082 |
| `SM_Dolomito_Slab_03` | 1,5 × 1,1 m | 0,20 m | 0,30 m | 52.318 |
| `SM_Dolomito_Pavement_01` (calçada, seis lajes) | 4,0 × 3,0 m | 0,25 m | 0,30 m | 253.296 |
| `SM_Dolomito_Stone_01` | 0,7 × 0,5 m | 0,32 m | 0,12 m | 68.468 |
| `SM_Dolomito_Stone_02` | 0,5 × 0,4 m | 0,22 m | 0,08 m | 6.546 |
| `SM_Dolomito_Stone_03` | 0,95 × 0,6 m | 0,42 m | 0,15 m | 79.454 |
| `SM_Dolomito_Gravel_01` (cascalho) | disco de 2,0 m | até 0,16 m | 0,05 m | 23.724 |

- **Tamanhos nossos:** as fontes dizem quais pedras há, mas não o tamanho dos blocos. A verificação aceita ±15% na altura e limita a pegada a 4 m no arenito e a 4,5 m no dolomito (5,5 m na calçada).
- **Triângulos:** os blocos grandes passam de 200 mil, quase todos no relevo fino e em volta das fendas. O Nanite simplifica de longe. Se a M2.5 medir peso demais no espalhamento, as pedras baixam um nível de subdivisão (`detail`) sem mudar mais nada.

### Cerca de arame farpado

A cerca de divisa rural, com quatro fios de arame farpado em mourões de madeira roliça. As medidas são das normas de cercas de divisa de rodovias do DNIT e do DER-PR e da especificação do arame ([fontes](#fontes-do-cenário)):

| Medida | Fonte | No modelo |
|---|---|---|
| Fios | 4, o de baixo a 0,30 m do chão e os outros a cada 0,40 m | 0,30, 0,70, 1,10 e 1,50 m, com até 1 cm de diferença de uma ponta à outra (grampeado à mão) |
| Mourões de suporte | A cada 2,50 m, cravados 0,50 m | Igual; 10 a 13 cm de diâmetro (estimativa nossa) |
| Esticadores | A cada 50 m e nas mudanças de direção, cravados 0,60 m, com duas escoras | Igual; 20 cm de diâmetro (estimativa nossa) |
| Arame | Dois fios de 1,6 mm torcidos, farpas a cada 125 mm | Igual, com uma volta a cada 7,5 cm; cada farpa com 4 pontas de 1,2 cm |

- **Estimativas nossas:** 1,60 m de mourão acima do chão, escoras de 10 cm presas no esticador a 1,0 m de altura e apoiadas no chão a 1,5 m dele, e a barriga do fio entre os mourões (0,8 a 2 cm).
- **Peças modulares:** o trecho tem 10 m, de −5 a +5 m em x, com o pivô no meio, os fios e os três mourões do meio. As emendas vão a cada 10 m, nas pontas: um mourão comum, um esticador (a cada 50 m) ou um canto. Os fios passam na face +Y dos mourões, a 6,5 cm do eixo da cerca. No esticador e no canto eles entram na madeira, como se dessem a volta nela.
- **Canto:** as escoras ficam em +X e +Y, então as duas pernas da cerca saem nessas direções. Um trecho girado 90° vira a perna em +Y.
- **Mourão** (`wood_post` no `build_flora.py`): eixo um pouco torto, seção irregular que afina 15% para cima, calombos e nós, rachaduras de secagem que descem do topo e corte em bisel. O G escurece as rachaduras e os veios, e o R o pé úmido (até uns 35 cm do chão) e manchas compridas de tempo.

| Asset | Peça | Altura | Enterrada | Triângulos |
|---|---|---|---|---|
| `SM_Cerca_Trecho_01` e `_02` | 10 m de cerca, 4 fios e 3 mourões | 1,62 a 1,63 m | 0,50 m | 71.500 |
| `SM_Cerca_Mourao_01` | Mourão de suporte, para as emendas | 1,61 m | 0,50 m | 5.470 |
| `SM_Cerca_Esticador_01` | Esticador com uma escora para cada lado | 1,64 m | 0,60 m | 17.154 |
| `SM_Cerca_Canto_01` | Esticador com escoras em +X e +Y | 1,62 m | 0,60 m | 17.154 |

- **Triângulos:** 80% do trecho é arame. De longe, o fio de 3 mm some, como numa cerca de verdade vista de cima. Se o Nanite mostrar tremulação ou serrilhado no arame, a medida vem na M2.5.
- **Terreno inclinado:** os trechos são retos. Num declive, o código pode inclinar o trecho inteiro, já que os mourões descem 0,5 m. Se isso não bastar, vira pedido.

### Poste da rede elétrica rural

O poste de concreto que acompanha as estradas de Alcântara, com a rede de média tensão (13,8 kV) de cabo nu. O poste é o duplo T (DT) de 11 m, o padrão das distribuidoras, e as estruturas são as da norma de redes rurais da Neoenergia ([fontes](#fontes-do-cenário)). A Equatorial, que atende o Maranhão, não tem norma pública, e as estruturas N1 e U1 são as mesmas nas distribuidoras do Nordeste.

| Medida | Fonte | No modelo |
|---|---|---|
| Poste | DT 11 m / 300 daN; face A (a das gavetas) de 140 mm no topo a 448 mm na base, face B (a lisa) de 110 a 330 mm | Igual. A face A fica de frente para a linha (±X), e a face B para os lados (±Y) |
| Engastamento | e = 0,10 L + 0,60 = 1,70 m | 1,70 m enterrados; 9,30 m acima do chão |
| Gavetas | A primeira começa a 4,525 m do topo | Cinco gavetas, até 0,25 m da base, separadas por travessas de 10 cm (o número e as travessas são estimativa nossa). Na gaveta, a seção é um I: alma de 50 mm e mesas de 4 a 6 cm, com as paredes um pouco inclinadas, como saem da fôrma |
| Furos | 44 por face, a cada 100 mm, do topo até 4,50 m dele; ø 19 mm | Igual: discos escuros nas quatro faces, o primeiro a 150 mm do topo nas faces A e a 100 mm nas faces B |
| Marcas | Traço de referência a 3,00 m da base; identificação gravada na face B a 4,00 m; centro de gravidade pintado | O traço com a letra R, gravado em +Y e pintado de preto em −Y; a identificação gravada de baixo para cima, em três linhas (fabricante fictício "ALC", 11/300 e mês/ano); o símbolo do centro de gravidade em −Y, a 42% do comprimento (estimativa) |
| Cruzeta | Fibra, 90 × 90 mm, 2,4 m, a 150 mm do topo (no primeiro furo); duas mãos-francesas planas de 710 mm | Igual, na face −X (o lado da fonte, como pede a norma). As mãos-francesas descem 0,45 m e ficam com 0,71 m |
| Isoladores | De pilar, de porcelana, 15 kV | Três na N1, em y = −1,10, −0,45 e +1,10 m (medidos no desenho); o cabo passa 0,25 m acima da cruzeta (estimativa) |
| Neutro | 0,95 m abaixo do suporte, na U1 | Numa armação secundária com roldana, na face −X, a 1,15 m do topo (o furo mais perto) nas duas estruturas |
| Cabo | 4 AWG CAA (Swan), 6,35 mm | Igual, com a amarração de fio de alumínio: espiras dos dois lados do isolador e uma volta no pescoço dele |
| Vão | 80 m ou mais na rede rural; flecha de 0,33 m no vão de 80 m a 10 °C | 80 m, com flecha de 0,45 m (uma tarde quente) e 8% de diferença entre os cabos |
| Transformador | A 7,0 m do chão | 45 kVA trifásico (medidas estimadas), pendurado em duas cantoneiras na face +X, com três chaves fusíveis numa segunda cruzeta, três para-raios na tampa, a baixa tensão numa armação de quatro estribos na face −Y e o fio terra descendo pelo poste |

- **Cores:** o concreto (`Precast`) tem respingo de terra no pé, escorridos de chuva mais fortes no alto e as gavetas mais sujas, tudo no R. O G escurece os furos e as marcas: pouco na gravação e quase preto na tinta. A porcelana (`Ceramic`) é marrom vidrada. A cruzeta de fibra, o transformador e os para-raios usam `Paint`, cinza, e o cabo de baixa tensão é o mesmo slot com o G quase todo, o que dá o preto do isolamento. As ferragens e os cabos nus usam `Wire`.
- **Peças modulares:** os vãos são peças separadas, com o pivô no chão, no meio, e os cabos de x = −40 a +40 m. Um poste vai em cada ponta. O poste traz um pedaço de cabo de 1,2 m em cada fase, amarrado no isolador, que se sobrepõe ao vão. A linha corre em X, e o código gira o conjunto.
- **Pontos dos cabos:** a função `pole_wires` do `flora_params.py` dá onde cada cabo passa. O poste e o vão usam a mesma conta, então os dois sempre se encontram.

| Asset | Peça | Altura | Enterrada | Triângulos |
|---|---|---|---|---|
| `SM_PosteRede_N1_01` | Poste com a estrutura N1 (trifásica) e o neutro | 9,45 m | 1,70 m | 25.632 |
| `SM_PosteRede_U1_01` | Poste com a estrutura U1 (monofásica) e o neutro | 9,61 m | 1,70 m | 17.984 |
| `SM_PosteRede_Trafo_01` | N1 com transformador, chaves fusíveis e para-raios | 9,45 m | 1,70 m | 44.296 |
| `SM_PosteRede_VaoN1_01` | Vão de 80 m: três fases e o neutro | 9,45 m (o cabo mais baixo a 7,7 m) | no ar | 12.800 |
| `SM_PosteRede_VaoU1_01` | Vão de 80 m: a fase e o neutro | 9,60 m (o cabo mais baixo a 7,7 m) | no ar | 6.400 |

- **Verificação dos vãos:** em vez da base enterrada, a importação confere a altura livre: nenhum cabo abaixo de 5,5 m. O alcance horizontal de 80 m tem limite próprio na variação.
- **Terreno inclinado:** os cabos são parábolas entre pontos na mesma altura. Num declive, o código pode inclinar o vão inteiro. Se as pontas não encontrarem os postes, vira pedido.
- **Fica para depois:** a rede de baixa tensão entre postes (o transformador já sai com os cabos até a armação), a estrutura de fim de linha e a de ângulo, com estais.

### Poste de iluminação

Os postes de luz das vias e dos pátios da base: aço galvanizado, cônico e contínuo, fixado por flange numa base de concreto. As medidas são da especificação de postes de aço da Rioluz, a companhia de iluminação do Rio de Janeiro ([fontes](#fontes-do-cenário)). As luminárias e os projetores são genéricos, de LED, sem marca.

| Medida | Fonte | No modelo |
|---|---|---|
| Poste curvo | 9 m de altura útil, braço com projeção de 2,50 m, raio de curvatura de 2,55 m, ponta de 58 mm | Igual. O arco tem 80°, e a ponta sai 10° acima da horizontal (estimativa) |
| Braço duplo | Os braços a 180° | Igual; o segundo braço nasce da mesma coluna |
| Poste reto de 12 m | Topo de 114 mm, com adaptador | Igual, com uma travessa de 1,6 m e quatro projetores |
| Torre de 20 m | Topo de 125 mm | Igual, com 16 lados, uma emenda de encaixe na metade, uma coroa de 0,85 m de raio com oito projetores e um captor de raios de 1,5 m (estimativas) |
| Conicidade | Entre 1:80 e 1:100 | 1:90: o curvo chega a 17 cm na base, e a torre a 35 cm |
| Fixação | Tipo II: flange soldado na base, com chumbadores | Flange de 34 cm (curvo), 42 cm (12 m) ou 80 cm (torre), com 4 ou 8 chumbadores, arruela e porca dupla, sobre uma base de concreto que sobe 10 cm acima do chão (medidas estimadas) |
| Acabamento | Galvanizado a fogo, com o topo tampado | Igual. O zinco velho escurece em manchas e escorridos (R) |

- **Altura útil:** vai do assentamento (o topo do flange) ao topo do poste, como na especificação. O flange fica 12 a 14 cm acima do chão, então o topo do poste curvo fica a 9,12 m.
- **Detalhes:** janela de inspeção com dois parafusos no pé do poste curvo e porta com fechadura no pé da torre; número do ponto pintado de preto no fuste ("017", "P04", "T01"). A luminária tem aletas no dorso e a lente escura com 36 LEDs claros, e o projetor tem aletas atrás, moldura, 12 LEDs e a lira.
- **Materiais:** aço galvanizado em `Wire`, a base em `Precast`, as luminárias em `Paint` (cinza-escuro) e um slot novo, `Lens`, para as lentes. Na lente, a "cor seca" (R = 1) é a dos LEDs.
- **Sockets `Light_NN`:** um por luminária ou projetor, no centro da lente, com escala 1 e só o yaw: o yaw é para onde a luz aponta. Na luminária de via, a luz desce. Nos projetores, ela sai pelo +X do socket, inclinada para baixo: 30° no poste de 12 m (`FLOOD_TILT`) e 25° na torre (`CROWN_TILT`). Por enquanto, nada acende: a luz é pedido para o código.

| Asset | Peça | Altura | Enterrada | Triângulos | Sockets |
|---|---|---|---|---|---|
| `SM_PosteLuz_Curvo_01` | Curvo de 9 m, um braço | 9,27 m | 0,80 m | 6.008 | `Light_01` (yaw 0) |
| `SM_PosteLuz_CurvoDuplo_01` | Curvo de 9 m, dois braços | 9,27 m | 0,80 m | 8.436 | `Light_01` e `_02` (yaw 0 e 180) |
| `SM_PosteLuz_Projetores_01` | Reto de 12 m, quatro projetores para +X | 12,33 m | 1,00 m | 7.220 | `Light_01` a `_04` (yaw 0) |
| `SM_PosteLuz_Torre_01` | Torre de 20 m, coroa com oito projetores | 21,64 m | 2,00 m | 15.948 | `Light_01` a `_08` (yaw 0, 45, … 315) |

### Texto e direção: a exportação espelhada

A Unreal espelha o Y do FBX ao importar. O foguete e o satélite já são exportados espelhados, para chegar certos. A vegetação é simétrica e não precisava disso. Os postes, por outro lado, têm texto e lados certos: a identificação gravada, o "45 kVA" e o yaw das luzes. Por isso, as espécies com `mirror_export=True` no `flora_params.py` espelham o Y só durante a exportação (malha, normais e sockets), e as imagens de revisão mostram a peça como o jogo vai mostrar.

### Placas da base

Só as placas que contam a história de uma base de lançamento: a **área restrita** no perímetro e os **alertas** dos riscos que a base tem de verdade. Placas de trânsito ficaram de fora, porque não diriam nada sobre o jogo. As regras são da ABNT NBR 16820, reproduzida na Nota Técnica 2-05 do Corpo de Bombeiros do RJ ([fontes](#fontes-do-cenário)):

| Regra | Fonte | No modelo |
|---|---|---|
| Tamanho | Área da placa maior que L² / 200 (L = distância de leitura) | Área restrita de 1,20 × 0,90 m (lida a ~15 m), alertas de 0,60 × 0,85 m, zona de exclusão de 1,80 × 1,20 m (~20 m) e a placa da cerca de 0,60 × 0,38 m |
| Alerta | Triângulo de fundo amarelo, faixa e pictograma pretos; A-1 (alerta geral, sempre com mensagem), A-2 (incêndio), A-3 (explosão) | Explosivos (A-3), querosene (A-2) e oxigênio líquido (A-1, com "oxidante e frio extremo") |
| Proibição | Círculo branco, faixa e barra vermelhas, pictograma preto; P-2 (proibido produzir chama) | Igual |
| Cores | Vermelha 5R 4/14 e amarela 5Y 8/12 (Munsell) | Nas cores próprias da espécie |
| Letras | Caixa alta, Helvetica Bold; altura h = L / 125 | Uma fonte de traço em negrito, no `build_flora.py` (`SIGN_FONT`), com os acentos do português; o tamanho se ajusta para a linha mais longa caber na chapa |
| Altura | Nível superior: 1,80 m ou mais do chão | A borda de baixo a 1,80 m |

- **Construção (estimativas nossas):** chapa de alumínio de 2 mm com a borda dobrada, presa por abraçadeiras em postes de tubo galvanizado de 2" (um ou dois), com 0,6 m enterrados. A placa da cerca é amarrada com arame nos fios de 1,10 e 1,50 m. O pivô dela fica no meio da placa, e no jogo ele vai 1,4 cm à frente do fio (`FENCE_WIRE_Y + 0,0156`).
- **Textos:** genéricos, sem a marca de nenhuma instituição real. A área restrita pode ganhar o nome da empresa do jogador mais tarde.
- **Materiais:** dois slots novos no `M_EnvSurface`. `Sign` é a película branca, com o vermelho no R e o preto no G, e `SignYellow` a amarela, com o preto no G. As letras e os pictogramas são faces chapadas um pouco à frente da chapa, cada traço numa camada, para não brigarem pelo pixel.

| Asset | Placa | Altura | Triângulos |
|---|---|---|---|
| `SM_Placa_AreaRestrita_01` | Área restrita, em dois postes | 2,70 m | 6.052 |
| `SM_Placa_AreaRestritaCerca_01` | Área restrita, amarrada na cerca | 1,10 a 1,50 m (no ar) | 2.896 |
| `SM_Placa_Explosivos_01` | Perigo, explosivos (A-3) | 2,65 m | 2.272 |
| `SM_Placa_Inflamavel_01` | Cuidado, inflamável (A-2) | 2,65 m | 1.788 |
| `SM_Placa_Oxigenio_01` | Oxigênio líquido, oxidante e frio extremo (A-1) | 2,65 m | 3.550 |
| `SM_Placa_ProibidoChama_01` | Proibido produzir chama (P-2) | 2,65 m | 2.742 |
| `SM_Placa_ZonaExclusao_01` | Zona de exclusão de lançamento, com moldura zebrada | 3,00 m | 5.939 |

### Biruta

Toda base de lançamento tem uma: o vento decide se o lançamento sai. Se a simulação ganhar vento, a biruta vira um indicador de verdade. Ela segue o padrão da OACI (Anexo 14): cone de tecido com 3,6 m de comprimento e 0,9 m na boca, laranja e branco em cinco faixas, com as pontas laranja. Fica toda esticada com 15 nós ou mais e pende uns 30° com 6 nós ([fontes](#fontes-do-cenário)).

- **Peças separadas:** o mastro (`SM_Biruta_Mastro_01`, 6 m, estimativa nossa) tem o socket `Sock` no pivô do giro. As três mangas têm o pivô no eixo do giro e apontam para +X: `SM_Biruta_MangaCheia_01` (vento forte), `SM_Biruta_MangaMeia_01` (moderado, pende 30°) e `SM_Biruta_MangaMurcha_01` (calmo, quase pendurada). O código gira a manga para onde o vento vai e troca a peça com a força dele.
- **Tecido:** um slot novo, `Cloth`, de dois lados (no `M_Vegetation`, como as folhas), laranja-aviação, com o branco das faixas no R. A manga murcha amassa e enruga.
- **Verificação:** as mangas ficam no ar, como os vãos de cabo, e a verificação aceita o pé até 4 m abaixo do pivô.

### Luz de obstáculo

A luz vermelha de baixa intensidade, tipo A da OACI (fixa, 10 cd ou mais, 360°), que vai no topo das estruturas altas. `SM_LuzObstaculo_01` é a luminária de LED (15 cm, estimativa nossa), com a cúpula vermelha e o socket `Light_01` no centro dela. A torre de iluminação de 20 m ganhou o suporte e o socket `Obstacle_01`, onde o código a põe. A torre da plataforma pode ganhar o mesmo socket depois.

### Contêineres

Numa base, o contêiner é depósito de equipamento e escritório da campanha de lançamento. As medidas são da ISO 668 e da especificação técnica de um contêiner seco de 20 pés ([fontes](#fontes-do-cenário)):

| Medida | Fonte | No modelo |
|---|---|---|
| Externas | 20 pés: 6,058 × 2,438 × 2,591 m; 40 pés: 12,192 m de comprimento | Igual |
| Laterais | Aço de 1,6 mm (2,0 mm nas pontas), corrugado na vertical em trapézio | Faces de 72 e 70 mm, rampas de 68 mm, 36 mm de fundura, passo de 278 mm (perfil de fabricante) |
| Frente e teto | Frente corrugada; teto estampado | Frente com faces de 110 e 104 mm e 45,6 mm de fundura; teto com 20 mm de fundura e passo de 209 mm |
| Portas | 2,0 mm, corrugadas na horizontal; 4 dobradiças por folha; 2 barras de travamento galvanizadas por folha, com cames e batentes | Cinco corrugações de 36 mm; barras de 33 mm com cames, três guias e a alavanca com a trava (estimativa); a folha da esquerda abre primeiro |
| Estrutura | Trilhos de cima de 60 × 60 mm, de baixo em "C" de 158 mm; cantos ISO 1161, 6 mm acima do teto | Igual; cantos de 178 × 162 × 118 mm, com as aberturas ovais (estimativa) |
| Empilhadeira | Bolsos de 360 × 115 mm, a 2,05 m de centro a centro | Igual, no de 20 pés |

- **Variações e cores:** cada contêiner tem a sua cor: o 20 pés azul, o 20 pés aberto vermelho-óxido, o 40 pés verde e o escritório branco. Por isso o pipeline ganhou **cores por variação**: `colors` na variação vira a instância `MI_<Variação>_<Slot>` (sem o "SM_"), na pasta da espécie, com prioridade sobre a da espécie. A ferrugem é a "cor seca" (R): escorridos do alto, a barra de baixo e pontos; o G suja a parte de baixo.
- **Marcações:** o código do dono e o número de série (fictícios, "OVCU", de Orbital Ventures, com o dígito de controle) e o tipo ISO ("22G1" ou "42G1") nas portas e nas laterais; os pesos e a placa CSC de inox na folha da esquerda. São tinta branca (`Sign`), na fonte das placas, picadas em pedaços de 8 mm que seguem a corrugação, deitados na superfície.
- **Aberto:** as portas giradas a 270°, encostadas nas laterais. As paredes, a frente e o teto ganham a face de dentro, e o piso de compensado (`Wood`) aparece.
- **Escritório de campanha:** na lateral −Y, duas janelas com vidro escuro (`Lens`) e grade, a porta de pessoal com a escada de dois degraus e o corrimão, a condensadora do ar-condicionado (`Sign`, branca) com a grade da hélice e os tubos, a luminária e a placa "CONTROLE DE CAMPANHA". Desse lado, o código não é pintado.
- **Pivô:** no chão, no meio; a frente em −X e as portas em +X. Apoiado pelos cantos de baixo, sem nada enterrado.

| Asset | Peça | Comprimento | Triângulos |
|---|---|---|---|
| `SM_Conteiner_20_01` | 20 pés, fechado, azul | 6,058 m | 24.686 |
| `SM_Conteiner_20_Aberto_01` | 20 pés, portas abertas, vermelho-óxido | 6,058 m | 36.478 |
| `SM_Conteiner_40_01` | 40 pés, fechado, verde | 12,192 m | 35.866 |
| `SM_Conteiner_Escritorio_01` | 20 pés, escritório de campanha, branco | 6,058 m | 25.644 |

### Grama

O "matinho" de todo jogo: uma gramínea de campo **genérica**, sem espécie e sem bioma próprio, para cobrir o chão em massa em qualquer sítio. As gramíneas próprias de cada bioma (o capim da mata secundária, por exemplo) podem vir depois, sem substituir esta.

| Medida | Valor | Origem |
|---|---|---|
| Largura da folha | 4 a 8 mm | Estimativa nossa, de gramíneas de campo e pasto comuns no Brasil |
| Touceira | 20 a 50 cm de altura, com 110 a 240 folhas | Estimativa |
| Haste florida | 50 a 90 cm, com a panícula no último quarto | Estimativa |
| Gramado baixo | 8 a 30 cm | Estimativa |

Como a grama não é de uma espécie, não há fonte a citar: as faixas acima são nossas e ficam em `flora_params.py` (`GRAMA`), onde a verificação as confere.

- **A folha:** uma lâmina de geometria de verdade, dobrada em V na nervura (pega luz dos dois lados e não some quando vista de lado), mais larga no primeiro terço, afinando até a ponta, que cede ao próprio peso, e um pouco torcida. São 9 segmentos: com 6, as curvas mostravam quinas.
- **Cor de vértice:** o R põe a ponta um pouco mais seca que a base (e as folhas secas inteiras), e o G escurece a base de cada folha, como a sombra dentro da touceira, sem textura e sem oclusão calculada.
- **Base enterrada:** a grama desce só 5 cm (as manchas, 8 e 10 cm), e não os 50 cm das plantas: a peça é pequena e não flutua num terreno inclinado.
- **Manchas:** pedaços de gramado feitos de várias touceiras pequenas num contorno irregular, mais ralas e mais baixas na borda. Assim, espalhadas umas sobre as outras, não mostram a emenda.
- **Espigas:** colmo quase reto, panícula com ramos curtos e espiguetas no slot `Fruit`.
- **Material:** o slot `Leaf` com as cores da grama (`MI_Grama_Leaf`) e o `Fruit` das espiguetas (`MI_Grama_Fruit`), com *preserve area* no Nanite, como toda folhagem.

| Asset | Peça | Altura | Triângulos |
|---|---|---|---|
| `SM_Grama_Tufo_01` | Touceira média | 0,36 m | 6.460 |
| `SM_Grama_Tufo_02` | Touceira baixa, um pouco seca | 0,23 m | 4.180 |
| `SM_Grama_Tufo_03` | Touceira alta e cheia | 0,45 m | 9.120 |
| `SM_Grama_Seca_01` | Touceira quase toda seca | 0,29 m | 5.700 |
| `SM_Grama_Espiga_01` | Touceira com sete hastes floridas | 0,78 m | 12.204 |
| `SM_Grama_Mancha_01` | Gramado baixo de 1 m | 0,17 m | 41.800 |
| `SM_Grama_Mancha_02` | Gramado de 1,5 m, mais alto e com mais folhas secas | 0,28 m | 64.600 |

- **Peso:** espalhar a grama em massa é o caso mais pesado do cenário: centenas de milhares de instâncias de folhas finas no Nanite. O passo 4d mede. Se pesar, as saídas são menos folhas por mancha, a grama só perto da câmera (com o chão texturizado fazendo o papel dela de longe) ou a técnica `Voxelize`, nessa ordem, e não folhas mais largas.

### Jardins dos prédios

As plantas de paisagismo, comuns em qualquer cidade brasileira. O gerador é o `Tools/Art/garden_flora.py`, chamado pelo `build_flora.py`. As alturas e as cores estão em `flora_params.py` e são estimativas nossas, dentro do porte de árvores de rua ainda jovens.

| Asset | O que é | Altura | Triângulos |
|---|---|---|---|
| `SM_Oiti_01` a `_03` | Oiti (*Moquilea tomentosa*), de copa redonda e fechada: a árvore de sombra | 6,2 a 9,3 m | 335 a 665 mil |
| `SM_IpeJardim_01` e `_02` | Ipê-amarelo em flor, sem folhas, como na estiagem | 5,2 e 6,3 m | 740 mil |
| `SM_PalmeiraImperial_01` e `_02` | Palmeira-imperial (*Roystonea oleracea*) | 9,9 e 12,9 m | 29 mil |
| `SM_Ixora_01` e `_02` | Ixora (*Ixora coccinea*), arbusto de flores vermelhas | 0,7 e 0,9 m | 88 mil |
| `SM_CercaViva_01` e `SM_CercaViva_Baixa_01` | Um metro de cerca-viva aparada, ao longo do X | 0,9 e 0,5 m | 162 e 96 mil |
| `SM_Gramado_01` a `_03` | Um quadrado de 1 m de gramado cortado, que emenda de lado a lado | 6 cm | 64 mil |
| `SM_Gramado_Beira_01` | O mesmo, com 25 cm de lado, para as beiras e as curvas | 6 cm | 4 mil |
| `SM_LirioVaso_01` | Lírio-da-paz, a planta de vaso dos interiores | 0,8 m | 13 mil |

**As plantas não estão na malha do prédio.** Um metro quadrado de gramado tem 6.400 folhas, e a administração de nível 3 tem mais de 9 mil m² dele: não cabe num modelo. Cada planta é um modelo só, repetido em cópias, e o prédio traz um arquivo, `Data/Gardens/<asset do prédio>.txt`, que diz onde cada uma fica:

```text
planta <modelo> <x> <y> <z> <giro> <escala x> <escala y> <escala z>
grama  <modelo> <x> <y> <z> <giro> <escala x> <escala y> <colunas> <linhas>
```

- **Eixos:** metros e graus, na origem do prédio e nos eixos da Unreal. O giro é o yaw.
- **`grama`** é um bloco de quadrados. O (x, y) é o **canto** do bloco, girado em volta dele, e o centro do quadrado (i, j) fica em ((i + 0,5) × lado × escala x, (j + 0,5) × lado × escala y). O lado é 1 m no `SM_Gramado` e 0,25 m no `SM_Gramado_Beira`.
- **As variações:** `SM_Gramado` não traz o número. O jogo sorteia `_01`, `_02` ou `_03` para cada quadrado e o gira em múltiplos de 90°, o que esconde a repetição. A escala do bloco vale por fora desse giro. A `SM_Gramado_Beira` só tem a `_01`.
- **O que fica na malha:** o meio-fio, a terra dos canteiros e dos vasos e um fundo verde liso sob a grama, a 8 cm do piso. De longe, sem as cópias, é ele que se vê.
- **O arquivo é gerado,** junto com o FBX. A importação confere que os modelos citados existem.

Só estas plantas: `Tools/Art/import.sh --only jardim`. As imagens de um prédio mostram as cópias no lugar.

### O que fica para depois

A vegetação já está no mapa da base (passo 4d da etapa M2.5 do [roadmap](../Roadmap.md)). As **pedras e os objetos** do bioma Comum entram com os prédios da base. Do espalhamento, a arte pode esperar:

- **Muitas cópias de cada modelo:** de centenas de milhares (a grama) a dezenas de milhares (o babaçu). Uma variação a mais custa pouco; um modelo mais pesado custa em todas as cópias.
- **Escala de 0,8 a 1,4:** uma variação precisa continuar plausível nessa faixa.
- **A grama é vista de 1 a 300 m,** e as árvores, de 1 m a 10 km (no modo mapa). De longe, conta a silhueta e o tom médio da copa.
- ~~**Pedido para depois:** mais babaçus jovens e de porte médio.~~ Atendido em 2026-12-11: duas pindobas e dois palmiteiros (veja Babaçu).
- **Onde cada espécie nasce** não está mais no código: o `Data/Sites/<sítio>/biomas.txt` diz os ambientes e as espécies de cada um. Uma espécie nova entra no jogo com uma linha `modelo` numa camada desse arquivo.

### Verificação

- **No gerador do Blender:** a base enterrada exatamente 0,5 m, a altura na faixa do estágio de vida (adulta: 12 a 22 m; pindoba: 2,5 a 7 m) e a copa até 12 m. Com erro, o gerador para antes de exportar.
- **Na importação:** as regras comuns (Nanite, colisão, UV0, só os slots da lista), *preserve area* ligado nas malhas com folhas, o z mínimo (−50 cm, ou o `sink` da pedra e da grama), a altura na faixa da espécie, o pivô dentro da planta, a copa pelos limites e a instância de material de cada slot. O `M_Vegetation` precisa estar com dois lados, o `M_EnvSurface` com um só, e os dois com as duas usage flags.
- **Imagens de revisão:** `Intermediate/Art/Imagens/revisao/cenario/vegetacao/review_flora_*.png`, com uma pessoa de 1,75 m para a escala:
  - babaçu: as quatro variações lado a lado, a copa de perto, a vista de cima (como a câmera de RTS) e a vista de quem está a pé;
  - manguezal: cada espécie lado a lado, as raízes-escora do mangue-vermelho, os pneumatóforos da siriúba e um trecho de mangue visto de cima;
  - restinga: o campo aberto de perto, a salsa-da-praia em close, as espécies lado a lado, os mandacarus (de longe e de perto), as carnaúbas (lado a lado, a copa e o estipe) e uma faixa da praia ao fruticeto fechado vista de cima;
  - pedras: o arenito e o dolomito, cada um em fila com a pessoa, de perto, num detalhe da superfície e (no arenito) o bloco anguloso; a calçada de lajes; e um afloramento misturado visto de cima;
  - cerca: uma cerca em L com canto, esticador e emendas, vista de lado, o arame e as farpas de perto, o esticador, o canto e a vista de cima;
  - poste da rede: os três postes lado a lado, a cruzeta da N1 de perto, o transformador, o concreto (gavetas, furos e marcas pintadas), a identificação gravada, e uma linha trifásica e uma monofásica com vãos de 80 m, vistas da estrada e de cima;
  - poste de iluminação: os quatro lado a lado, a luminária por baixo e de lado, o pé com o flange e a janela, os projetores, a coroa da torre e o pé da torre;
  - placas: todas em fila, a área restrita, os alertas, a zona de exclusão e a placa amarrada na cerca; a biruta, com as três mangas; e a luz de obstáculo de perto;
  - contêineres: os quatro juntos, as portas de perto, o aberto por dentro, o canto com o código e o escritório;
  - grama: as sete variações em fila, duas touceiras de perto, as espigas de perto e um campo de 30 × 30 m espalhado (de pé, a 9 m e de cima, como a câmera de RTS).
- **Resolução:** desde 2026-12-05, as imagens de revisão saem em 3200 × 2000 (6,4 MP), renderizadas na GPU (`artlib.review_render`, OptiX, com a CPU de reserva), com o redutor de ruído também na GPU e a cena mantida entre uma imagem e outra (`use_persistent_data`). Medido nas 9 imagens das pedras: de 27,3 s para 7,1 s por imagem, com a CPU de 9,3 para 2,0 núcleos ocupados e a GPU de 16% para 67% de uso.

### Fontes do cenário

- [Alcântara (Maranhão)](https://pt.wikipedia.org/wiki/Alc%C3%A2ntara_(Maranh%C3%A3o)), na Wikipédia: manguezais no litoral e mata aberta com babaçu no interior.
- [Ambientes de ocorrência e flora acompanhante do gênero *Himatanthus* em Alcântara](https://www.scielo.br/j/rbpm/a/kd35BNmGFYxbPKDdKydBDLF/?format=html&lang=pt) (Revista Brasileira de Plantas Medicinais): formações secundárias com e sem babaçu como a vegetação mais comum.
- [Florística e formas de vida da restinga de Alcântara](https://lebufma.com.br/wp-content/uploads/2022/11/2020_Correia-et-al_Floristica-e-formas-de-vida-restinga-Alcantara-MA-final.pdf) (Correia et al., 2020, *Revista Brasileira de Geografia Física*): 148 espécies na praia de Itatinga, as três fisionomias, as espécies de cada uma e as alturas.
- [Dissertação da UFMA sobre Alcântara](https://tedebc.ufma.br/jspui/bitstream/tede/5346/2/DISSERTACAO___Anderson.pdf): manguezais nas bordas da ilha; mangue-vermelho, siriúba e mangue-branco dominantes nas Reentrâncias Maranhenses.
- [Métricas de babaçu](https://wiki-baites.ufma.br/pt-br/metricas/M%C3%A9tricasDeBabacu) (wiki da UFMA): altura, estipe, número e comprimento de folhas, copa e estágios.
- [Composição florística e fitossociológica do manguezal da zona portuária de São Luís](https://www.researchgate.net/publication/325890808_COMPOSICAO_FLORISTICA_E_FITOSSOCIOLOGICA_DO_MANGUEZAL_DA_ZONA_PORTUARIA_DE_SAO_LUIS_MARANHAO_BRASIL): 447 mangues-vermelhos, 119 siriúbas e 54 mangues-brancos em 620 árvores; o mangue-branco em todas as parcelas.
- [*Scientia Plena*](https://www.scientiaplena.org.br/sp/article/download/1010/532): o mangue-branco chegando a 11,3 m.
- [*Rhizophora mangle*](https://en.wikipedia.org/wiki/Rhizophora_mangle), na Wikipédia: até 25 m de altura.
- [Dissertação da UFRN](https://repositorio.ufrn.br/server/api/core/bitstreams/cafa1b47-92ad-4ceb-ab84-07c0e61cc177/content): as raízes aéreas do mangue-vermelho, em arco do tronco até o chão, e as raízes respiratórias da *Avicennia*.
- [UF/IFAS](https://ask.ifas.ufl.edu/publication/FR321) e [manual de mangue do Sea Grant de Porto Rico](https://issuu.com/seagrantpr/docs/mangrove_students_handbook/s/25394473): pneumatóforos da siriúba até um pouco acima da maré alta (até cerca de 20 cm) e folhas de 5 a 8 cm.
- [Salsa-da-praia, UF/IFAS](https://edis.ifas.ufl.edu/publication/EP587/pdf) e [*Ipomoea pes-caprae*](https://en.wikipedia.org/wiki/Ipomoea_pes-caprae), na Wikipédia: estolões, nós, folha e altura.
- [Murici, Embrapa](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/859538/1/foldermurici.pdf) e [Plantas para o Futuro, Região Norte](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1144560/1/Plantas-para-o-Futuro-Norte-222-237.pdf) (Embrapa): folha do murici.
- [Morfologia foliar do cajueiro](https://periodicoscientificos.ufmt.br/ojs/index.php/afor/article/view/19885/15952): folha de 16 × 8 cm em média.
- [Mandacaru, Britannica](https://www.britannica.com/plant/mandacaru), [ESALQ/USP](https://www.esalq.usp.br/d-plant/node/2280) e [Embrapa](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/876299/1/RE10072.pdf): altura, tronco e costelas.
- [Fenologia da *Copernicia prunifera* numa área de Caatinga do RN](http://www.scielo.br/j/cerne/a/8ZfBtXNjssPQkqGhFZL6w5d/?lang=pt) (*Cerne*): estipe de 10 a 20 m por 15 a 25 cm, com os pecíolos velhos presos na base. [Projeto Carnarte: botânica da carnaúba](http://projetocarnarte.blogspot.com/2010/02/botanica-da-carnauba-copernicia.html), [*Copernicia prunifera*](https://en.wikipedia.org/wiki/Copernicia_prunifera) (Wikipédia) e [Palmpedia](https://palmpedia.net/wiki/C._prunifera): folha, pecíolo espinhoso, bainhas em espiral, copa e cachos (fontes de divulgação, coerentes com a da *Cerne*).
- [Buriti](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1019828/1/Buriti.pdf) (Plantas para o Futuro, Região Nordeste, cap. 5, Embrapa) e [folheto do buriti](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/859495/1/folderburiti.pdf) (Embrapa Rondônia): caule, altura, folha costapalmada, pecíolo, segmentos, cachos, frutos e habitat.
- [Açaí](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1144331/1/Plantas-para-o-Futuro-Norte-304-324.pdf) (Plantas para o Futuro, Região Norte, Embrapa), [tipos de açaizais](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/344922/1/CPAFAP2002Tiposacaizais.pdf) (Embrapa Amapá) e [morfologia de acessos](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1164779/1/Morfologia-de-acessos.pdf) (Embrapa): a touceira, os estipes, as folhas e as pinas pêndulas, o cone de raízes.
- [Tucumã e tucum](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1144349/1/Plantas-para-o-Futuro-Norte-1138-1156.pdf) (Plantas para o Futuro, Região Norte, Embrapa) e [ESALQ/USP](https://www.esalq.usp.br/d-plant/node/2511): o tucum (*A. vulgare*), os perfilhos, a altura, os espinhos em anéis, a folha e a ocorrência no Maranhão.
- [Embaúba](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1140767/1/Especies-Arboreas-Brasileiras-vol-2-Embauba.pdf) e [Imbaúba-do-norte](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1140497/1/Especies-Arboreas-Brasileiras-vol-5-Imbauba-do-Norte.pdf) (Espécies Arbóreas Brasileiras, vols. 2 e 5, Embrapa), e [embaúba-vermelha](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1139867/1/Especies-Arboreas-Brasileiras-vol-4-Embauba-Vermelha.pdf) (vol. 4): altura, copa, folha, lobos e pecíolo.
- [Pau-d'arco-amarelo](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1140571/1/Especies-Arboreas-Brasileiras-vol-5-Pau-dArco-Amarelo.pdf) (Espécies Arbóreas Brasileiras, vol. 5, Embrapa): o ipê decíduo, a copa, a casca e a floração de agosto a outubro no Maranhão.
- [Babaçu](https://www.alice.cnptia.embrapa.br/alice/bitstream/doc/1050840/1/Babacu.pdf) (Embrapa) e [*Acta Amazonica*](https://doaj.org/article/7772bcb410eb4792951536bb07dedc45) (2011): estipe de 25 a 44 cm e altura máxima de cerca de 30 m.
- [Falésia da Baronesa](https://repositorio.usp.br/bitstreams/ab8b4f31-a8fd-47ae-986b-f51875fa69ef) (USP): a falésia na Formação Barreiras e no Membro Alcântara da Formação Itapecuru, e o terraço de abrasão de dolomito, usado no calçamento da cidade.
- [Dissertação da UFPA sobre a paligorsquita da Formação Alcântara](https://www.repositorio.ufpa.br/bitstream/2011/11888/1/Dissertacao_MineralogiaGeoquimicaPalygorskita.pdf): pelitos, arenitos e dolomitos aflorando nas falésias de Alcântara.
- [DNIT 099/2009-ES: cercas de divisa](https://www.gov.br/dnit/pt-br/assuntos/planejamento-e-pesquisa/ipr/coletanea-de-normas/coletanea-de-normas/especificacao-de-servico-es/dnit099_2009_es.pdf): os quatro fios (0,30 m e três intervalos de 0,40 m), os esticadores a cada 50 m e nas mudanças de direção, com duas escoras, e a profundidade dos mourões.
- [DER-PR ES-OC 11/18: cercas](https://www.der.pr.gov.br/sites/der/arquivos_restritos/files/documento/2019-10/esoc1118cercas.pdf): mourões a cada 2,50 m.
- [DNER-EM 366/97: arame farpado](https://www.gov.br/dnit/pt-br/assuntos/planejamento-e-pesquisa/ipr/coletanea-de-normas/coletanea-de-normas/especificacao-de-material-em/dner_em_366_97.pdf), que segue a NBR 6317, e o [catálogo da Belgo](https://www.belgo.com.br/wp-content/uploads/2023/01/catalogo_agro_2022.pdf): fio de 1,6 mm e farpas a cada 125 mm.
- [Neoenergia DIS-ETE-011 rev. 06: postes de concreto armado para redes de distribuição](https://www.neoenergia.com/documents/d/rn/dis-ete-011-rev-06-pdf) (Anexo I, Tabela 1, e Anexo II, Desenho 1): as medidas do poste DT de 11 m, a conicidade, as gavetas, os furos e as marcas.
- [Eletropaulo NTE-8.280: poste duplo T](https://www.enel.com.br/content/dam/enel-br/one-hub-brasil---2018/sp/padroes-normas-tecnicas-espec/NTE-8.280%20-%20POSTE%20DUPLO%20T%20v3.pdf) (Anexo A): o desenho da seção, a fórmula do engastamento e os furos de 19 mm.
- [Neoenergia DIS-NOR-018 rev. 01: estruturas para redes aéreas com condutores nus até 36,2 kV](https://neoenergia.com/documents/d/pernambuco/dis-nor-018) (Anexo I, Estruturas 1 e 6, e Anexo IX, Quadro 10): as estruturas U1 e N1, a cruzeta de fibra de 2,4 m, as mãos-francesas de 710 mm, os isoladores, o cabo 4 CAA e as flechas dos vãos rurais.
- [Light PTL0426DT/18: dimensionamento de postes](https://www.light.com.br/Documentos%20Compartilhados/Compartilhamento-infra/PTL0426DT%2018%20R1%20.pdf) (Anexo I e exemplo 3): a confirmação das medidas do DT de 11 m e o transformador a 7,0 m do chão.
- [Rioluz EM-RIOLUZ-04: postes de aço](https://rioluz.prefeitura.rio/wp-content/uploads/sites/54/2022/11/EM-RIOLUZ004.pdf) (itens 2, 3.3.2, 3.3.3 e 3.4): os postes retos e curvos, a projeção e o raio do braço, as pontas, a conicidade, a fixação por flange e a galvanização.
- [CBMERJ, Nota Técnica 2-05 (3ª ed., 2023): sinalização de segurança](https://www.cbmerj.rj.gov.br/wp-content/uploads/2024/05/NT2-05_3Edio_2023.pdf), que reproduz a ABNT NBR 16820: a área mínima das placas (6.1.3), as cores (Tabela 2), a proibição (Tabela 3), o alerta (Tabela 4) e a altura das letras (Tabela 8).
- [*Windsock*](https://en.wikipedia.org/wiki/Windsock), na Wikipédia: o padrão da OACI (3,6 × 0,9 m, laranja e branco em cinco faixas) e o comportamento com o vento (FAA e Transport Canada).
- [Orga L85SA, luz de obstáculo de baixa intensidade](https://orga.nl/low-intensity-obstruction-lights/l85sa-r-dc-10/): o tipo A da OACI (Anexo 14, Vol. I, 6.3.2), vermelho, fixo, 10 cd, 360°.
- [ISO 668](https://en.wikipedia.org/wiki/ISO_668), na Wikipédia, e a [especificação técnica de um contêiner seco de 20 pés](https://www.container-box.com/images/bh/tech.pdf) (container-box.com): as medidas, a abertura da porta, os bolsos de empilhadeira, as chapas, os trilhos, os cantos, as barras de travamento e as dobradiças.
- [Perfil laterítico da Ilha de Itacupim](https://bdm.ufpa.br/bitstreams/a5cb9485-2a92-4426-b01d-e1233beb00bf/download) (UFPA): a crosta laterítica ferruginosa da região do Gurupi, no Pará, e não de Alcântara. Por isso a laterita saiu do bioma.

## Objetos comuns

As peças que aparecem em mais de um prédio ficam em arquivos próprios, e um defeito se conserta ali. **Nenhuma pode ter cara de maquete:** quem olha precisa saber o que é, mesmo de perto (regra no `CLAUDE.md`; a lista do que falta está no [Roadmap](../Roadmap.md)).

| Peça | Arquivo |
|---|---|
| Mangueiras, motobomba e canhão de incêndio, sempre ligados a uma boca com posição e direção | `skid_props.py` |
| Contêineres, portas, janelas e ar-condicionado | `container_props.py` |
| Canos com curvas e flanges, registros, postes de luz e câmeras | `pad_props.py` |
| Casa elétrica e transformador | `ehouse_props.py` |
| Acesso ao alto dos tanques: a espiral, o patamar, a plataforma e o corrimão contínuo | `stairs_props.py` |
| Jardins: onde ficam a grama, as árvores, os arbustos e os vasos, com o meio-fio e os canteiros | `jardim.py` (as plantas estão em [Jardins dos prédios](#jardins-dos-prédios)) |

## Pedidos

Medidas ou mudanças que a arte precisa nos dados ou no código. Quem programa lê esta seção e responde aqui.

- **Para o código: plantar os jardins dos prédios.** Ao pôr uma construção no mapa, ler `Data/Gardens/<asset>.txt`, se existir, e criar as cópias como instâncias, no referencial do prédio (o formato está em [Jardins dos prédios](#jardins-dos-prédios)). Sem isso, o prédio aparece com um tapete verde liso e sem árvores. Dois cuidados: o gramado precisa sumir com a distância, como a grama do cenário, e o peso de tudo isso **ainda não foi medido**. Se pesar, o ipê (740 mil triângulos) e a densidade do gramado são os primeiros a emagrecer.
- ~~**Para a arte: o globo da identidade dando a volta inteira.**~~ Atendido em 2026-12-17: o vídeo virou um ciclo de 60 s, no ritmo do globo da estação (uma volta do globo e 5, 4 e 3 voltas dos arcos), que emenda quando se repete. Os satélites de cada arco passaram para lados opostos.
- **Para o código: tocar o vídeo de abertura.** O `MS_OV_Intro` está pronto, mas a Unreal no Linux só toca mp4 com o plugin **Electra Player**, desligado no `OrbitalVentures.uproject`. Para usar: ligar o plugin; para o jogo empacotado, levar a pasta junto (`+DirectoriesToAlwaysStageAsUFS=(Path="Movies")` no `DefaultGame.ini`); e escolher como tocar: como vídeo de abertura da Unreal (`+StartupMovies=OrbitalVentures_Intro` em `[/Script/MoviePlayer.MoviePlayerSettings]`) ou num `MediaPlayer` no menu, que permite pular e emendar com o globo ao vivo.
- **Para o código: a plataforma por nível.** Quando o jogador puder escolher o nível (M4), o `ALaunchPadActor` precisa de três coisas que hoje são fixas: o nome do asset, o retângulo do pátio (o do nível 3 tem 132 × 164 m, e o furo do terreno acompanha) e a lista de peças móveis com o eixo e o ângulo de cada uma. A fumaça do nível 3 sai por duas valas (`Trench_Exit` e `Trench_Exit_B`).
- ~~**`BLENDER` no `Tools/local.env.example`**~~ e ~~**comando de importação na Divisão do trabalho**~~: atendidos em 2026-11-30.
- ~~**Para a arte — transformação dos sockets**~~: atendido em 2026-11-30. A exportação agora usa `bake_space_transform`, e todos os sockets chegam com escala 1 e rotação zero, exceto o yaw de 180° da `Wing_B` do Mirante-1. A verificação passou a conferir a escala e a rotação completa de cada socket. O código já pode usar a transformação inteira do socket.
- **Medidas do satélite nos dados:** o simulador só conhece a massa da carga (`PayloadMass`). O tamanho do Mirante-1 está só no `mirante1_params.py`. Quando houver contratos com cargas diferentes, as dimensões e o envelope de cada carga precisam entrar nos dados. A câmera livre também precisa delas: hoje, ela trata o satélite como um objeto de 15 m, um número escrito no código.
- ~~**Para a arte: usage flag Nanite nos materiais**~~: atendido em 2026-12-02. O `import_to_unreal.py` liga `used_with_nanite` no `M_VehicleSurface` e salva de novo as instâncias, e a verificação confere a flag. Numa execução com imagem (`-RenderOffScreen`), o aviso `missing usage flag Nanite` não aparece mais.
- ~~**Para o código: a plataforma no jogo.**~~ Atendido em 2026-12-02: a `SM_LaunchPad` fica na origem, com um braço em cada socket `Arm_*`, e os braços giram 70° para o −Y durante a contagem final de 15 s.
- ~~**Para o código: a orientação do foguete na plataforma.**~~ Atendido em 2026-12-02: na mesa, o +X do foguete fica alinhado ao +X da plataforma, e o conduíte de frente para a torre. A primeira versão fazia um rolamento de 90° depois da torre, porque o voo usa o +X para o sul. Ele foi trocado pela plataforma girada 90° no mundo: o foguete sai da mesa já na orientação do voo.
- ~~**Para o código: recortar o terreno sob a plataforma.**~~ Atendido em 2026-12-02 com um `CesiumCartographicPolygon` e uma `CesiumPolygonRasterOverlay` no retângulo do pátio.
- ~~**Para o código: pôr a vegetação no terreno.**~~ Atendido em 2026-12-09, no passo 4d da M2.5: a grama, o babaçual, o manguezal e a restinga estão espalhados pelo mapa da base, com giro e escala variados, e o tom de cada instância vem do `PerInstanceRandom` do material.
- ~~**Para a arte: mais babaçus jovens e de porte médio.**~~ Atendido em 2026-12-11 (veja Babaçu). Hoje há três adultos e um jovem, e dentro das manchas o babaçual parece plantação, com as copas na mesma altura. Duas ou três variações entre o jovem e o adulto, e mais um jovem, quebram isso. Sem pressa: o código as espalha assim que existirem, pelo nome.
- **Para a arte: o mecanismo de giro das asas do Mirante-1.** Desde o 7b, com a asa aberta, o código a gira em torno do Y local dela (o comprimento) para as células acompanharem o Sol, a até 3°/s. Hoje o painel gira solto no socket, sem nada que explique o movimento, e a câmera livre mostra isso de perto. Satélites reais têm um motor na raiz de cada asa (SADA, *solar array drive assembly*) e uma haste (*yoke*) entre ele e o painel. O pedido:
  - **No `SM_Mirante1_Bus`:** a carcaça fixa do motor em cada socket `Wing_A/B`, um cilindro curto com o eixo no Y do socket, saindo da face lateral do corpo.
  - **No `SM_Mirante1_SolarWing`:** a parte que gira (o eixo de saída e a haste até o painel), centrada no Y local que passa pela origem da malha. Assim, girar em torno do Y do socket gira só o que deve girar, e a carcaça fica parada no corpo.
  - **O que não muda:** o pivô na dobradiça, a pose recolhida (90° em torno do X do socket) e a aberta (rotação zero). Recolhida, a haste precisa caber no envelope da carenagem, como o resto do satélite.
- **Para o código: o galpão de integração no mapa da base.** Os três níveis estão prontos (veja Galpão de integração). O pedido: pôr um dos níveis no mapa, perto da plataforma, com os trilhos (+X) virados para ela, recortar o terreno sob a laje como na plataforma e, quando houver a escolha das cores da empresa, preencher `Livery`, `Livery2` e `Accent` nas construções, como o `Livery` no foguete. Os sockets `Bay_*` recebem o foguete deitado quando houver a montagem.
- **Para o código: a fábrica no mapa da base.** O mesmo pedido do galpão de integração, com os três níveis prontos (veja Fábrica): recortar o terreno sob a laje, que no nível 3 tem 277 × 250 m com o talude, e preencher as cores da empresa. Os sockets `Line_*` recebem o estágio pronto quando houver a fabricação. As duas construções são irmãs: os trilhos saem por +X nas duas.
- **Para o código: a bancada de teste no mapa da base.** O mesmo pedido das outras construções, com dois cuidados: o lado −X fica livre, porque é para lá que saem os jatos, e a bancada fica longe dos outros prédios. Trocar de nível é trocar o modelo inteiro, porque há peças que saem. Quando houver o teste estático, a pluma e a fumaça do voo servem aqui, a partir dos sockets `Stand_*`.
- **Para o código: o depósito de propelente no mapa da base.** O mesmo pedido das outras construções. A distância até a plataforma conta no jogo: perto é eficiente, e longe é seguro. A tubulação sai pelo `Pipe_Out`, e um trecho reto que se repita até a plataforma pode ser pedido à arte quando o código souber o caminho.
- **Para o código: o controle de missão no mapa da base.** O mesmo pedido das outras construções, e mais três:
  - **conferir o brilho das telas e luminárias** (`Screen`, `ScreenLine`, `ScreenWarm` e `LightPanel`) no jogo, com a exposição automática. Os valores saíram de uma conta, e só foram vistos no Blender; eles estão em `PAINT`, no `import_to_unreal.py`;
  - sem pressa: um vidro transparente para os vãos das salas, que precisa ser uma malha separada, porque o Nanite não aceita material translúcido;
  - sem pressa: a telemetria do voo nos telões (`Screen_*`) e uma câmera dentro da sala (`Room_*`).
- **Para o código: o centro de P&D no mapa da base.** O mesmo pedido das outras construções. Com ele, os prédios grandes somam vários milhões de triângulos: meça o desempenho com todos no mapa antes de decidir se algum precisa emagrecer.
- **Para o código: a preparação de cargas no mapa da base.** O mesmo pedido das outras construções. Ela fica bem perto do galpão de integração, para onde segue a carga encapsulada. A frente (+X) e os fundos (−X, com a comporta de carga) precisam de acesso.
- **Para o código: a estação de rastreamento no mapa da base.** O mesmo pedido das outras construções, e mais dois:
  - **montar as antenas** nos sockets `Ant_*` (veja Estação de rastreamento). Sem isso, o prédio aparece só com os pedestais;
  - **apontá-las para o foguete** durante o voo, com velocidade limitada: perto da plataforma, uma antena de 34 m não acompanha. Como referência, até 0,5°/s na de 34 m, 5°/s na de 18 m, 15°/s na de 7 m e 30°/s no radar. São valores de aparência, propostos pela arte. Fora do voo, elas podem ficar paradas ou seguir um satélite.
- **Para o código: o globo de luz girando.** Montar o globo e os três arcos no socket `Globe` (veja Estação de rastreamento). O globo gira em torno do Z, com o yaw **diminuindo**, que é o sentido da Terra; os arcos, em torno do Z local, no mesmo sentido. Uma volta do globo por minuto, e 12, 15 e 20 s por volta nos arcos A, B e C: em 60 s, todos fecham um número inteiro de voltas (1, 5, 4 e 3), como no vídeo de abertura (veja Identidade visual), e o globo volta à posição de partida. Sem pressa, e para quando houver vários satélites em voo: trocar os arcos pelas **órbitas reais** do jogador, com a inclinação e o nó de cada uma.
- **Para o código: a administração no mapa da base.** O mesmo pedido das outras construções, e mais:
  - pôr o móbile no socket `Planets`, girando a uma volta a cada 90 s, como ponto de partida;
  - medir o desempenho antes: o nível 3 tem 1,92 milhão de triângulos, fora as plantas do jardim. Se pesar, o parque dos fundos e o foguete do museu são os primeiros a emagrecer;
  - sem pressa: a transmissão do lançamento no telão da arquibancada (`Screen_Publico`).
- **Para o código: as construções de apoio no mapa da base.** O mesmo pedido das outras construções, e mais:
  - a portaria fica na borda da base, com o +X para fora, e a via das cargas alinhada com o caminho até a plataforma;
  - montar as cancelas e os veículos nos sockets (veja Construções de apoio). Sem isso, as baias aparecem vazias;
  - sem pressa: abrir a cancela quando algo chega, e mandar os caminhões de bombeiro ao local de uma falha (veja o M2.6 no [roadmap](../Roadmap.md)).
- **Para a arte e o código, depois dos prédios no mapa: as pessoas com movimento.** O plano está em [Pessoas](#pessoas-plano).
- **Para o código: as peças de foguete nos dados (M3).** Hoje o `FVehicleDef` só conhece estágios inteiros. O editor precisa de peças com tipo, diâmetro, comprimento, massa, propelente, qualidade e nome do asset, e de uma função que some uma pilha delas num `FVehicleDef`. A proposta de números das três classes está em [Peças de foguete](#peças-de-foguete); quando entrarem em `Source/VehicleSim/`, os dados passam a mandar, e o modelo obedece.
- **Para o código: o voo da Sonda (tutorial).** Uma subida vertical sem guiagem para órbita, com o arrasto de um corpo aberto, e a descida de paraquedas. O `FLaunchSimulation` hoje só sabe ir para a órbita.
- **Para o código: a volta e a captura do Albatroz.** O simulador precisa de um voo de descida: a manobra de retorno, a reentrada com as grades e as asas, a frenagem e a chegada aos braços da torre. Só com ele a reserva de propelente da tabela deixa de ser estimativa. Os movimentos da torre estão em [Albatroz](#albatroz).
- **Para o código: a volta do Colibri.** O mesmo voo de descida, terminando em pernas: elas abrem pouco antes do toque, e o alvo é o socket `Touchdown` da `SM_LandingPad`. É o caso mais simples dos dois e um bom primeiro passo. Os ângulos estão em [Colibri](#colibri). Falta também escolher onde a área de pouso fica no mapa da base.
- **Para o código: um braço por socket.** O `LaunchPadActor` põe a mesma malha em `Arm_S2` e `Arm_Fairing`. O Jaburu e o Guará precisam de duas, com comprimentos diferentes. Veja [Jaburu](#jaburu) e [Guará](#guará).
- **Para o código: a ida à Lua do Guará.** Três coisas que o `FLaunchSimulation` ainda não faz: esperar em órbita e reacender o 3º estágio, soltar a capa com a torre de escape (hoje só há a carenagem) e o escape numa emergência. Os números estão em [Guará](#guará).
- **Para a arte e o código: os jatos de manobra, nas naves e nos foguetes.** Pedido do dono do projeto em 20/12/2026. São os bocais pequenos, em grupos de quatro, que giram a nave e a movem de lado no espaço.
  - **Do código:** um sopro branco e curto em cada jato que empurra, só nos que fazem aquele giro. Sem ar, o gás abre num leque e some logo, e não há som.
  - **Da arte, antes disso:** um socket `Rcs_*` por grupo, com o yaw para fora do casco. **Atendido nas naves em 20/12/2026:** o Jabuti, o Tatu, o Quero-quero Lunar, a Caranguejeira, o estágio de frenagem e a Saúva têm os sockets. Os dois primeiros têm quatro grupos no serviço e quatro pares na cápsula, cada um com o socket. Os respiros dos tanques também têm o deles, `Vent_*`.
  - **Nos foguetes:** os jatos entram nos estágios de cima, que precisam se apontar entre uma queima e outra, no [repasse de detalhes](../Roadmap.md#arte--repasse-de-detalhes-nos-foguetes-em-andamento). 
    - **Kestrel 9 atendido em 23/12/2026:** o estágio 2 tem `Rcs_1` a `Rcs_4`. Os dois estágios têm `Vent_1` e `Vent_2`, para o código soltar o vapor do oxigênio durante a espera na plataforma e parar pouco antes da decolagem.
    - **Albatroz atendido em 23/12/2026:** o topo do 1º estágio tem `Rcs_1` a `Rcs_4`, para ele se virar na volta. Os dois tanques dele e o da nave têm respiros; no Albatroz, o metano também ferve.
    - **Sucuri atendida em 23/12/2026:** `Rcs_1` a `Rcs_4` no `S2Upper`, e respiros nos dois tanques do núcleo e no de hidrogênio.
    - **Guará atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `S2Fuel` e no `S3`, e respiros nos tanques gelados. O de querosene, que não ferve, só tem válvula de alívio.
    - **Tucano atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Upper`, e respiros nele e no `Intertank`, por onde respiram os dois tanques de espuma.
    - **Jaburu atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Stage2`, e respiros nele e no `Tank1`.
    - **Gavião atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Upper`, e respiros nele, no `CoreTop` e em cada lateral (`Vent_1`).
    - **Colibri atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Top1`, que volta, e no `Stage2`, e respiros nele e no `Tank1`.
    - **Quero-quero atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Stage3`, e um respiro no `Stage1` e outro no `Stage2`. A Sonda não tem jatos nem respiros.
    - **Peças de foguete atendidas em 23/12/2026:** nas três classes, `Rcs_1` a `Rcs_4` no `Avionics` e `Vent_1` e `Vent_2` em todo tanque.
    - **Carcará atendido em 23/12/2026:** `Rcs_1` a `Rcs_4` no `Stage4`. Não há respiros: os motores sólidos não têm nada que ferva.
- **Para o código: os painéis do Jabuti e do Tatu.** No Jabuti, o braço levanta, o leque abre e o painel segue o Sol. No Tatu, as folhas abrem em sanfona. Os pivôs estão em [Jabuti](#jabuti) e [Tatu](#tatu).
- **Para o código: as pernas do Quero-quero Lunar.** O braço que trava cada perna tem um joelho, e o código precisa resolver o ângulo dele a cada quadro. A tabela e a conta estão em [Quero-quero Lunar](#quero-quero-lunar).
- **Para o dono do projeto e a arte: quem freia o Quero-quero Lunar na chegada à Lua.** Ele gasta tudo para descer e subir. Para entrar na órbita da Lua, precisa de um estágio de frenagem por baixo ou da carona de outra nave. O Guará tem peso de sobra para isso. **Atendido em 20/12/2026, por decisão do dono do projeto:** um estágio de frenagem separado, o mesmo para as duas naves, descartado antes do pouso. Está em [Caranguejeira](#caranguejeira). Falta a ligação com o Guará.
- **Para o código: as patas e os cabos da Caranguejeira.** As três juntas de cada pata acertam o pé no terreno (a tabela está em [Caranguejeira](#caranguejeira)). Os cabos são uma peça de um metro que o código estica em Z, da polia até o olhal, enquanto a carga desce. Os motores são inclinados 14° para fora: o jato precisa da direção do bocal, e os sockets só têm yaw, então o código soma a inclinação ao `Exhaust`.
- **Para o dono do projeto: o que a Caranguejeira faz depois de descer a carga.** Ela fica parada sobre o módulo. Pode servir de abrigo para ele, ou, com propelente feito na Lua, saltar para o lado e voltar à órbita.
- **Para o código: os contêineres e os painéis da Saúva.** Na estação, um contêiner sai do `Container_*` para fora, puxado pelo pino do teto, e o código escolhe o tipo de cada lugar pela carga. Os painéis abrem no cotovelo e seguem o Sol na junta do braço; os ângulos estão em [Saúva](#saúva).
- **Para o dono do projeto e a arte: a estação.** A Saúva tem onde encaixar, mas ainda não há estação. Ela entra com os módulos da empresa "dona dos destinos", com o mesmo encaixe de acoplamento e um braço que alcance o pino dos contêineres.
- **Para o código: a Capivara.** Os radiadores abrem em sanfona, com as duas folhas girando juntas, e no lado A a folha vai virada; os leques levantam, abrem e seguem o Sol, como os do Jabuti; e as naves presas no dorso ficam de frente para o encaixe do berço. Os ângulos estão em [Capivara](#capivara).
- **Para o dono do projeto: as travas dos berços.** Na proposta, elas abriam e fechavam. Ficaram fixas, nas caixas dos cantos, e quem segura a nave presa são os ganchos do próprio encaixe de acoplamento: uma trava que se fechasse sobre a nave presa atravessaria o casco do Jabuti, que se alarga logo abaixo do encaixe. **Aprovado pelo dono do projeto em 21/12/2026,** junto com a Saúva fora do dorso.
- **Para o código: o Jacaré-açu.** Os três módulos são naves separadas até se juntarem, cada um no `Next` do anterior; a barriga dele é +X, ao contrário da Capivara. Os painéis dobram em sanfona antes de frear na atmosfera, e as almofadas da sela deitam para os lados. Os ângulos estão em [Jacaré-açu](#jacaré-açu).
- **Para a arte: o encaixe do Teiú.** A proposta era ele viajar com as costas no dorso do Jacaré-açu. **Atendido em 22/12/2026, de outro jeito:** ele viaja de barriga para baixo, com o mesmo encaixe de portas de telhas dos módulos. As quatro travas da sela viraram almofadas, e entrou o apoio de trás.
- **Para a arte e o código: a usina de propelente de Marte.** O Teiú volta com metano e oxigênio fabricados lá, por decisão do dono do projeto (22/12/2026): o jogador manda antes, sem tripulação, uma usina que os tira do ar e do gelo, e só depois vão os astronautas. **O modelo foi atendido em 22/12/2026:** é o [Tamanduá](#tamanduá). Faltam as regras no código: escolher um lugar com gelo, encher os tanques em uns 275 dias, mostrar quanto falta e só deixar a tripulação partir com eles cheios; e as mangueiras, com a peça `Hose` numa spline até o Teiú.
- **Para o código: o Teiú.** As patas têm três juntas, com o sinal trocado de um lado para o outro; os motores de pouso são fixos, nos `Landing_*`, e sopram para +X; e a escada só desce com a nave no chão. Os ângulos estão em [Teiú](#teiú).
- **Para o código: a Arraia.** O braço da tripulação troca o da carenagem no Tucano quando ele leva a Arraia. Os elevons giram em torno de uma linha inclinada, entre dois sockets; o trem, a porta e o paraquedas, em torno do Y. Na pista, ela fica deitada de barriga, com o chão em x = 1,75 m da peça. Os ângulos estão em [Arraia](#arraia).
- **Para a arte: a pista de pouso da Arraia.** É a construção seguinte, aprovada em 21/12/2026: a pista de 3 km por 60 m, as luzes de aproximação, o taxiamento, o pátio, uma torre de controle pequena e o hangar da Arraia, num nível só. **Atendido em 21/12/2026:** está em [Pista de pouso](#pista-de-pouso).
- **Para o dono do projeto: o tamanho da pista no cenário (decisão pendente, 21/12/2026).** Com as luzes de aproximação, a pista tem 3,8 km, e o mapa da base de Alcântara tem 5 km; ela só cabe paralela à costa, a oeste da plataforma, e o chão ali varia de −42 a 10 m. Três saídas, se ficar apertado: encurtar a pista (a Arraia é leve e pousa devagar, e uns 2 km devem bastar, 2,6 km com as luzes); tirar as luzes de aproximação da ponta que dá para a base; ou aumentar o mapa da base. A decisão fica para quando o código posicionar os prédios e der para ver a pista no terreno. Mudar o comprimento é um número no `runway_params.py`, e as conferências refazem o resto.
- **Para o código: a pista de pouso.** O chão embaixo dela precisa ser aplainado onde o jogador a puser, e as folhas da porta do hangar correm em X. A Arraia é deitada nas vagas, e as birutas do cenário vão nos `Windsock_*`.
- **Para o dono do projeto: o escape do Tatu.** Dentro da carenagem, a tripulação não escapa de uma falha na subida. Duas saídas: uma capa com torre de escape, como a do Guará, ou motores de escape no módulo de serviço. Nos dois casos, o Tatu voaria à mostra, no lugar da carenagem, com uma peça de ligação para o Kestrel 9.
- **Para o código: o diâmetro da carenagem no arrasto.** `FLaunchSimulation::ReferenceArea` olha só os estágios. Uma carenagem mais larga que o corpo, como a do Jaburu e a do Gavião, precisa de um campo próprio nos dados.
- **Para o código: motores sólidos nos dados (M3).** O `MinThrottle = 1` já impede de estrangular, mas o simulador ainda corta o empuxo na hora da órbita, o que um motor sólido não faz. O Carcará resolve isso com um 4º estágio líquido; o editor precisa avisar quem monta um foguete que termina em sólido. Os dados também precisam do empuxo que varia ao longo da queima e da descarga que sobra no fim.
- **Para o código: foguetes laterais no simulador (M3).** O `FLaunchSimulation` queima um estágio por vez. O triplo da classe pesada precisa de estágios em paralelo: núcleos que queimam juntos, o central com o empuxo reduzido, a separação dos laterais como evento, e a área frontal dos três no arrasto. As peças e os encaixes estão em [Classe pesada](#classe-pesada). O Tucano, o Gavião e o [Sucuri](#sucuri) também dependem disso.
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
- 2026-12-01: plataforma de lançamento, gerada por `Tools/Art/build_launchpad.py`, com a verificação passando. Escolhas:
  - Fictícia e genérica, pensada também para as plataformas que o jogador vai construir no M4. A torre fica a oeste, porque o conduíte do Kestrel 9 está em −X. A vala leva o jato para leste, longe da torre e na direção dos lançamentos de Alcântara.
  - Pátio em z = 0,15 m, logo acima do chão do sítio, que o código fixou em z = 0 no passo 6. O plano de saída dos bocais (z = 0) fica dentro do furo da mesa, sobre o fosso. A mesa se apoia em pernas, com 1 m de vão até o pátio, então dá para ver os motores de lado.
  - Atende o pedido da usage flag Nanite: o `import_to_unreal.py` liga `used_with_nanite` no `M_VehicleSurface`.
  - Garras a 45° dos eixos, para não cruzar o conduíte (−X) nem a frente (+X). Ponto mais perto do eixo acima da placa térmica: a placa umbilical, a 1,982 m.
  - Os mastros dos para-raios levam faixas no slot `Livery` em vez do laranja de sinalização aérea: a pintura da empresa marca o sítio. As luzes vermelhas cumprem a sinalização.
  - Dois slots novos, `Concrete` e `Lamp`, com instâncias `MI_VehicleConcrete` e `MI_VehicleLamp` do mesmo `M_VehicleSurface`. A emissão vem do parâmetro `Emissive`, que já existia para o bocal quente.
  - O `artlib` ganhou vigas e tubos entre dois pontos (`beam`, `tube`) e geometria com transformação (`transformed`), para treliças e canos.
- 2026-12-02 (código): o voo acelerado com a Terra do Cesium deixa de travar a GPU (`r.OneFrameThreadLag=0`, ligado no `CesiumEarth.cpp`). Nada muda para a arte: o Nanite continua ligado em todas as malhas, e o que o código usa dos modelos é o mesmo. Os testes desligaram o Nanite só para isolar a causa.
- 2026-12-02 (código): a plataforma entra no jogo. Atende os três pedidos dela: a `SM_LaunchPad` na origem com os braços, que se recolhem na contagem final; o +X do foguete para o leste na mesa, com um programa de rolamento depois da torre; e o terreno recortado sob o pátio. Nada muda nos modelos. A tabela [O que o código usa hoje](#o-que-o-código-usa-hoje) ganhou as linhas da plataforma.
- 2026-12-02 (código): passo 7a do M2. O Mirante-1 se solta 60 s depois da inserção e abre as asas da pose recolhida à aberta, exatamente como as poses do contrato. Nada muda nos modelos. Com a câmera a 25 m, o satélite inteiro aparece em close: o corpo, a manta térmica e a borda das asas ficam em primeiro plano.
- 2026-12-02 (código): o foguete tomba devagar logo acima da torre (0,75°/s a partir de 200 m), gira com inércia (até 2°/s, acelerando a 0,5°/s²) e troca de estágio em três tempos: corte, separação 2 s depois e ignição 4 s depois. O rolamento vai de 100 a 1000 m, junto com o tombo. A câmera de bordo entra no corte e mostra o 1º estágio ainda preso por 2 s, então o topo do interestágio e a base dos motores do 1º estágio aparecem em close. Nada muda nos modelos.
- 2026-12-02 (código): a plataforma passa a ser posta girada 90° no mundo (torre ao norte, vala para o sul), e o rolamento do foguete sai: ele girava 90° em torno do eixo logo depois da torre, com pico de 10°/s. O modelo não muda. A câmera do solo virou duas: uma a 1 km a sudoeste, que enquadra a plataforma, e uma de rastreio a 2 km a sul-sudoeste. A face sul da plataforma, com a vala, passa a ser a que mais aparece.
- 2026-12-02 (código): passo 7b do M2, o mapa orbital. Ele não usa modelos: a Terra é a do Cesium, e as órbitas e os marcadores são linhas desenhadas pelo código. Nada muda para a arte. Um pedido possível para depois: um ícone ou modelo simplificado do satélite para o mapa, já que a 20 mil km um modelo de verdade some.
- 2026-12-02 (código): passo 7b, revisão das câmeras em órbita. O socket `Aperture` passa a ser usado pela câmera do satélite, e o satélite aponta o +Z do corpo (o telescópio) para a Terra, com o +X na direção do movimento, como o contrato já descrevia. A perseguição mostra o satélite por trás e de cima, com as asas abertas de ponta a ponta. Nada muda nos modelos.
- 2026-12-02 (código): as asas do Mirante-1, depois de abertas, giram em torno do próprio comprimento (o Y da asa) para as células acompanharem o Sol: com o telescópio para a Terra, as células, do mesmo lado do corpo, olhariam o chão. Nada muda no modelo, mas um pedido possível para depois: um eixo de painel (solar array drive) visível na base de cada asa, já que agora ela gira ali.
- 2026-12-03: seção [Cenário](#cenário) e o babaçu, a primeira espécie, gerado por `Tools/Art/build_flora.py`, com a verificação passando. Escolhas:
  - O cenário é organizado por bioma (`Content/Environment/<Bioma>/<Espécie>/`), e cada sítio lista os biomas que usa. Alcântara tem quatro: `Babacual`, `Manguezal`, `Restinga` e `Comum`. Começamos pelo babaçu, a formação mais comum no município.
  - Quatro variações: três adultas (14,8 a 21,6 m) e uma pindoba (5 m, sem estipe). Cada uma tem de 18 mil a 65 mil triângulos, bem abaixo do orçamento das peças do foguete.
  - Um material mestre próprio, `M_Vegetation`, de dois lados, em vez do `M_VehicleSurface`: as folhas são faces simples, e o canal R da cor de vértice passa a misturar a cor viva com a seca, em vez de mudar a rugosidade.
  - A copa saiu com 12,6 a 15,9 m na primeira versão. Deixei as folhas mais velhas mais eretas (50° em vez de 25°) e mais curtas na adulta baixa, como as fontes descrevem (folhas eretas, levemente arqueadas).
  - O `artlib` ganhou `sweep` (tubo ao longo de uma curva, para raques, galhos e raízes) e `ribbon` (fita de faces simples, para folhas), e três slots novos: `Bark`, `Leaf` e `Fruit`.
- 2026-12-03: o manguezal: mangue-vermelho, siriúba e mangue-branco, com três variações cada, e um tufo de pneumatóforos para espalhar. A verificação passou. Escolhas:
  - Um gerador comum de árvore de folha larga (`tree` no `build_flora.py`), com o que muda entre as espécies nos dados (`Species` e `Tree` no `flora_params.py`). Ele também deve servir à restinga.
  - A primeira versão parecia uma árvore pelada de inverno, com cerca de 10 mil folhas e ramos longos e nus. Ficou com um nível a mais de ramos, folhas nos dois últimos níveis, copa mais compacta e folhas no tamanho de cima da faixa das fontes. Cada folha caiu para 2 triângulos. O tamanho das folhas continua o real.
  - As raízes-escora começaram como arcos iguais, uma gaiola. Agora saem em alturas variadas, fazem um joelho perto do tronco e se dividem.
  - O último ramo de cada galho continua o eixo, porque a ponta do tronco ficava como um toco nu acima da forquilha.
  - Cores por espécie em instâncias próprias (`MI_<Espécie>_<Slot>`), em vez de uma cor só de folha para todo o jogo.
- 2026-12-03: a restinga: salsa-da-praia, *Cyperus ligularis*, murici, cajueiro e mandacaru, com 3 ou 4 variações cada, escolhidos pelas três fisionomias do levantamento de Itatinga. A verificação passou. Escolhas:
  - Três geradores novos (tapete rasteiro, touceira e cacto de costelas), e o de árvore ganhou folha alterna e folha mais larga perto da ponta, para o cajueiro. O `artlib.sweep` ganhou `shape`, a forma da seção, para as costelas.
  - A lista de fontes citava 116 espécies na restinga de Itatinga, número tirado de um resumo de busca. Lido o artigo, são 148, e a lista foi corrigida.
  - Galhos baixos que desciam abaixo do chão, no cajueiro grande, agora pousam nele (z mínimo de 6 cm), como os cajueiros de praia, que esparramam.
  - Na primeira versão, o mandacaru tinha pontas de lápis: a cúpula do topo cabia entre dois pontos do ramo. A cúpula ganhou pontos próprios.
  - Duas medidas são estimativas e estão marcadas: a altura do *Cyperus ligularis* e o diâmetro dos ramos do mandacaru.
  - O mandacaru parecia de plástico: liso, brilhante e de uma cor só. Ganhou costelas mais fundas (45% do raio), sombra no fundo dos sulcos pelo canal G (que entrou no `M_Vegetation`), cor que envelhece para baixo, cera fosca (rugosidade de 0,78) e aréolas com espinhos. Os braços passaram a nascer dentro do eixo, porque a ponta aberta aparecia como um furo na emenda. O `artlib.sweep` agora aceita uma cor por anel (`panel` em lista) e devolve os quadros de cada anel, para pôr detalhes na superfície.
- 2026-12-03: a carnaúba, quatro variações (três adultas de 6,6 a 13,1 m e uma jovem sem estipe), com um gerador de palmeira de leque. A verificação passou. Na primeira versão, as bases dos pecíolos saíam do estipe como espetos esparsos, um porco-espinho, e as folhas velhas pendiam tanto que os pecíolos nus pareciam pernas de aranha. As bases ficaram rentes e juntas (uma a cada 1,8 cm de altura, em espiral), e as folhas velhas, menos caídas.
- 2026-12-03: a carnaúba, mais condizente com a realidade. Com folhas chapadas como discos de raios, um furo no centro de cada leque, pecíolos de varetas e as bases do tronco como blocos, ela parecia sintética. Mudou:
  - **Leque:** ficou plissado e suave, com a metade de dentro numa superfície contínua e os vincos na sombra. As pontas dos segmentos secam, e o leque dobra um pouco ao longo do eixo.
  - **Pecíolo:** engrossa e amarela na base.
  - **Estipe:** ganhou anéis, fendas e cor gasta embaixo.
  - **Bases velhas:** passaram de caixas a placas curvas, rentes e sobrepostas, com o entalhe em V.
  - **`artlib`:** ganhou `grid`, uma superfície com os vértices compartilhados.
- 2026-12-04: as pedras do bioma `Comum`: três blocos de arenito, um tufo de cascalho e três de dolomito, com um gerador de pedra. A verificação passou. Escolhas:
  - O plano dizia "laterita". A pesquisa não achou crosta laterítica em Alcântara: as falésias são de arenito e pelito, com dolomito na base. A laterita foi trocada pelas duas pedras que as fontes confirmam.
  - Um material mestre novo, `M_EnvSurface`, com o grafo do `M_Vegetation` e um lado só, e o slot `Stone`. As pedras são sólidos fechados, e os dois lados só custariam desenho.
  - As pedras pequenas descem menos que os 0,5 m das plantas: cada variação tem o seu `sink`, que o gerador e a verificação usam.
  - Na primeira versão, o arenito parecia um bolo de camadas, com sulcos fundos, regulares e serrilhados e metade da pedra em manchas brancas. As camadas ficaram rasas, de espessura irregular e só nas laterais, e as manchas ficaram menores e cor de caulim. As quinas ficaram mais vivas (a pedra era um pão redondo).
  - O dolomito tinha crateras grandes e redondas, que viravam rasgos verticais nas laterais. As cavidades ficaram rasas, de 1,5 a 6 cm, mais pequenas que grandes, e só no topo.
  - Na `create_icosphere` do Blender 5, `subdivisions=1` já é o icosaedro, e cada chamada invalida as referências aos vértices criados antes. O cascalho pega os seus pela posição na lista.
- 2026-12-05: a cerca de arame farpado do bioma `Comum`: dois trechos de 10 m, um mourão de emenda, um esticador e um canto, com as medidas das normas do DNIT e do DER-PR. Escolhas:
  - Dois slots novos no `M_EnvSurface`, `Wood` e `Wire`, e o parâmetro `Metallic` no mestre (0 por padrão), para o arame galvanizado.
  - A `sweep` da `artlib` ganhou `ring(i, ângulo)`: raio, cor e deslocamento por vértice. Com ela, as rachaduras do mourão descem do topo e afinam, e o topo é cortado em bisel.
  - Na primeira versão, os mourões pareciam canos de plástico, lisos e de cor uniforme: as manchas de tempo eram largas e cobriam metade da madeira, e o resultado era um cinza médio. Ganharam seção irregular, afinamento, calombos, nós e rachaduras na geometria; as manchas ficaram mais finas e num quarto da superfície, os veios mais marcados, e a madeira mais clara e prateada.
  - O arame era um tubo liso de 3,2 mm e passou a ter dois fios torcidos, como o de verdade.
- 2026-12-05: o poste da rede elétrica rural do bioma `Comum`: o poste de concreto DT de 11 m com as estruturas N1 e U1, um poste N1 com transformador e os vãos de 80 m das duas redes. As medidas são das normas da Neoenergia (DIS-ETE-011 e DIS-NOR-018). Escolhas:
  - Três slots novos no `M_EnvSurface`: `Precast`, `Ceramic` e `Paint`. O `Concrete` da plataforma é do material dos veículos e não tem a cor seca nem o escurecimento pelo G.
  - Os vãos ficam no ar. Para eles, a verificação troca a base enterrada pela altura livre (nenhum cabo abaixo de 5,5 m), e o alcance de 80 m tem limite próprio. O `flora_params.py` ganhou `z_min` e `crown_max` por variação.
  - Os pontos por onde os cabos passam saem de uma função só (`pole_wires`), usada pelo poste e pelo vão.
  - Os furos são discos escuros sobre a face, e não buracos de verdade: são 176 por poste, e de perto já leem como furo. A identificação gravada e as marcas pintadas são traços de uma fonte simples, levados para a face inclinada do poste.
  - Na primeira versão, o "45 kVA" do transformador saiu espelhado, o concreto estava limpo demais e a amarração do isolador era um anel flutuando em volta da cabeça. O texto foi virado, as manchas e os escorridos ficaram mais fortes, com pintas de fungo, e o isolador ganhou um pescoço, por onde a amarração passa.
- 2026-12-05: o poste de iluminação do bioma `Comum`: curvo de 9 m com um e com dois braços, reto de 12 m com quatro projetores e torre de 20 m com coroa de oito projetores, com as medidas da especificação de postes de aço da Rioluz. Escolhas:
  - Um slot novo, `Lens`, e os sockets `Light_NN`, com só o yaw, para o código acender as luzes. A verificação confere o yaw de cada um.
  - **Exportação espelhada:** a Unreal espelha o Y do FBX, e o texto dos postes da rede ("ALC", "11/300", "45 kVA") chegaria espelhado no jogo, embora as imagens do Blender o mostrassem certo. As espécies com texto ou direção (os dois postes) agora espelham o Y só na exportação.
  - Na primeira versão, a lente da luminária era clara, com os LEDs escuros. Ficou ao contrário, como numa luminária de verdade: placa escura e LEDs claros.
  - A primeira importação achou sockets faltando: no Blender, todas as variações ficam na mesma cena, e o segundo `SOCKET_Light_01` virava `SOCKET_Light_01.001`. Depois de exportar cada variação, o gerador renomeia os sockets dela e libera os nomes para a próxima.
- 2026-12-05: as pedras de novo, com mais detalhe e mais peças: de 7 para 18. Escolhas:
  - O relevo era um ruído só, de baixa frequência, e as pedras pareciam sabonetes. Agora tem três escalas de ruído, lascas nas quinas, fendas de junta e, por pedra, o que a geologia do lugar dá: no arenito, faixas ferruginosas, estratificação cruzada, alvéolos, seixos e nódulos; no dolomito, laminação, fraturas poligonais no topo e líquen.
  - As fendas finas (4 a 9 mm) saíam tracejadas e serrilhadas, porque caíam entre os vértices. Ficaram com 2,5 a 4 cm, serpenteando, e a malha é subdividida em volta delas.
  - O relevo, deslocado ao longo da normal de verdade, dobrava a superfície nas quinas vivas e fazia "cascas". Ele passou a usar a normal suavizada, e as quinas do arenito ficaram mais arredondadas (5 cm).
  - Os nódulos escuros, sorteados numa grade cúbica, formavam uma trama regular de pontinhos. Agora são raros e sorteados por célula de Voronoi.
  - O cascalho e a calçada montam várias pedras na mesma malha. Como cada icosfera nova invalida as referências aos vértices anteriores, o gerador guarda índices.
- 2026-12-05: as placas da base, a biruta e a luz de obstáculo. Escolhas:
  - O usuário descartou as placas de trânsito: o cenário só leva o que tem a ver com a base. Ficaram a área restrita e os alertas dos riscos reais (explosivos, querosene, oxigênio líquido e chama), mais a zona de exclusão da contagem.
  - Três slots novos: `Sign` e `SignYellow` (as películas, no `M_EnvSurface`) e `Cloth` (o tecido, de dois lados, no `M_Vegetation`). Uma fonte de traço própria, com os acentos.
  - Na primeira versão, os traços das letras se sobrepunham no mesmo plano e deixavam quadradinhos nas juntas (z-fighting), com pontas espetando nas curvas; a chama parecia um feijão; os cantos da faixa zebrada tinham cunhas. Cada traço ganhou a sua camada e juntas redondas, a chama ganhou o contorno com ponta e línguas, e a faixa passou a ser listras na chapa inteira, com o miolo amarelo por cima.
  - A placa da cerca tinha o pivô fora dela; agora ele fica no meio da placa.
  - As peças no ar (vãos, placa da cerca e mangas da biruta) têm, cada uma, a altura livre mínima (`clearance`) que a verificação confere.
- 2026-12-06: os contêineres do bioma `Comum`: 20 pés fechado e aberto, 40 pés e o escritório de campanha. Escolhas:
  - Cores por variação no pipeline (`colors` na variação, instâncias `MI_<Variação>_<Slot>`), porque cada contêiner tem a sua cor.
  - Na primeira versão, as marcações saíram na cor da pintura (o `Paint` não tem branco) e foram para a película branca (`Sign`); nas rampas da corrugação, os pedaços de texto ficavam de pé, com a normal da parede plana, e passaram a usar a normal da superfície ali; a fonte não tinha o 6, o 8 e o 9; e, no escritório, o código ficava atrás da luminária.
  - A folha da esquerda não é a da direita espelhada: espelhar viraria a face. As duas usam a mesma orientação, e a da esquerda tem a dobradiça na outra ponta.
- 2026-12-06: as imagens de revisão ficaram quase 4 vezes mais rápidas. O render já era na GPU, mas o redutor de ruído (OpenImageDenoise) rodava na CPU, e o Cycles preparava a cena do zero a cada imagem: a CPU ficava com 9,3 núcleos ocupados, e a GPU, com 16% de uso. Com `denoising_use_gpu` e `use_persistent_data`, as 9 imagens das pedras passaram de 246 s para 64 s, sem mudança visível. O gerador agora imprime o tempo e os núcleos de CPU de cada imagem.
- 2026-12-06 (código): o passo 7c, a tela de pré-voo. Antes da contagem, o jogador escolhe a carga, a órbita e o perfil de subida, e a tela mostra o voo previsto. Não pede nada da arte, e nenhum modelo mudou. A carga pode ir de 1 a 25 t, mas o modelo é sempre o do Mirante-1: a tabela [O que o código usa hoje](#o-que-o-código-usa-hoje) ganhou a linha da massa da carga. Quando a carga vier dos contratos (M4), cada satélite vai precisar do próprio modelo, e esse pedido entra aqui.
- 2026-12-06 (código): a câmera livre. O jogador gira em volta do foguete com o mouse e vê o modelo de qualquer lado, de perto e de baixo. Não pede nada novo, mas tudo o que estiver em qualquer face do modelo passa a ser visto. A envergadura do satélite com as asas abertas ainda não está nos dados (o código usa 15 m): entrou no pedido "Medidas do satélite nos dados", em [Pedidos](#pedidos).
- 2026-12-06 (código): pedido novo para a arte, o mecanismo de giro das asas do Mirante-1 (veja [Pedidos](#pedidos)). Jogando com a câmera livre, o usuário notou que o painel girando para o Sol "quebra o desenho": ele gira solto no socket, sem um motor que explique o movimento. Corrigido no código, no mesmo passo: as asas apareciam retorcidas na soltura por um giro não inicializado. Os modelos não mudam.
- 2026-12-06 (código): M2.5, passo 2, a câmera de RTS sobre Alcântara. Medida de 20 km a 30 m: o desempenho é bom em todas as alturas, mas o chão do Cesium é uma foto de satélite de perto de 1 m por pixel, nítida de longe, borrada a 200 m e um borrão verde abaixo de 100 m. Para a arte, isso confirma o passo 4: a base vai precisar de uma área local detalhada, com materiais de chão (terra batida, areia, grama rasteira, asfalto e concreto) e a vegetação do cenário espalhada. Os pedidos de materiais de chão entram aqui quando o passo 4 começar. Veja as imagens em [docs/Roadmap.md](../Roadmap.md#passo-2--a-câmera-de-rts-sobre-alcântara-).
- 2026-12-07 (código): M2.5, passo 4a, o relevo da base. A área de 5 × 5 km em volta da plataforma tem agora um mapa de alturas nos dados do sítio (`Data/Sites/Alcantara/relevo.ovhf`, uma altura a cada 5 m, no Z do mundo do jogo). É sobre esse chão que o terreno próprio (4b) vai ser montado e o cenário (4d) espalhado. Para a arte, uma medida útil: o platô da plataforma fica uns 41 m acima do mar, com falésias na costa leste. Ainda não há pedidos novos; os materiais de chão entram no 4c.
- 2026-12-07 (código): M2.5, passo 4b, o terreno próprio da base no jogo. O pátio da plataforma deixou de ser um recorte no Cesium e passou a ser um trecho plano do nosso chão, na altura zero, com uma rampa de 40 m em volta. Nada muda na `SM_LaunchPad`. A tabela [O que o código usa hoje](#o-que-o-código-usa-hoje) ganhou a linha do chão da base.
- 2026-12-07 (código): M2.5, passo 4c, o material do chão da base. Uma foto de satélite da área, tirada pelo jogo e guardada só no cache local (a imagem do Bing não pode ir para o repositório), guia o tipo de chão. A foto só guia onde vai cada tipo de chão; as texturas, três CC0 da Poly Haven provisórias, `grass_ground`, `coast_sand_01` e `red_dirt_mud_01` (polyhaven.com, licença CC0, sem atribuição obrigatória), entram com força total, coloridas por uma paleta medida na foto, importadas em `Content/Effects/Chao/` pelo `Tools/Effects/make_effects.py`. **Pedido novo para a arte**, sem pressa: as nossas texturas de chão para substituí-las, com o mesmo nome de arquivo, 2K, cor e normal (DirectX), cobrindo 3 m cada, de preferência já nas cores de Alcântara: o mato rasteiro do platô, a areia da praia de Alcântara e a terra avermelhada da Formação Barreiras. Basta trocar os arquivos: o material não muda.
- 2026-12-07 (código): M2.5, passo 4c2, o horizonte da base e o modo mapa. Na vista da base, o Cesium some, e em volta do mapa entra a região real de Alcântara: um segundo relevo de 20 × 20 km (`Data/Sites/Alcantara/relevo_entorno.ovhf`, a cada 25 m), sem colisão, com o mesmo material do chão guiado por uma segunda foto, terminando no mar. Um plano de água faz o mar até o horizonte, e a névoa é leve. Ao tirar todo o zoom, a câmera entra no modo mapa, com o mapa inteiro e o resto escurecido, como no Surviving Mars. A primeira versão, com uma faixa de terreno fictício e névoa densa, foi descartada depois de jogada. Não pede nada da arte agora.
- 2026-12-09: a grama genérica, no bioma `Comum`: três touceiras, uma seca, uma com espigas e duas manchas de gramado para cobrir o chão. Veja [Grama](#grama). Escolhas:
  - Grama genérica, sem espécie: o "matinho" que cobre o chão de qualquer sítio. Por isso as medidas são estimativas nossas, sem fonte.
  - A base desce 5 a 10 cm (`sink` da variação), e não os 50 cm das plantas.
  - Na primeira versão, as touceiras pareciam capim ornamental (poucas folhas, longas, finas e abertas demais), as curvas das folhas mostravam quinas e as espiguetas flutuavam soltas no ar, sem os ramos da panícula. As touceiras ganharam o dobro de folhas, mais curtas, mais largas e mais em pé; a folha passou de 6 para 9 segmentos; e os ramos da panícula foram desenhados, com as espiguetas presas a eles.
  - Nada no código muda: o espalhamento é o passo 4d.
- 2026-12-09 (arte, achado pelo código no passo 4d): **as cores de vértice não chegavam à Unreal.** A importação usava o padrão do importador de FBX, que as descarta, e então todo material lia branco. Na vegetação, o `M_Vegetation` faz cor × (1 − G), e a planta ficava preta no jogo: a grama espalhada no 4d apareceu como manchas pretas. Nos foguetes e na plataforma, a variação de rugosidade dos painéis (o R) virava um valor só. As imagens de revisão não mostravam nada, porque são do Blender, que lê as cores direto. Correções:
  - a importação passou a trazer as cores de vértice (`VertexColorImportOption.REPLACE`);
  - a malha antiga é apagada antes de importar, porque, ao substituir um asset, a Unreal reaproveita as opções guardadas nele e ignora as novas (a primeira tentativa, só com a opção, não mudou nada);
  - a verificação confere a opção em toda malha.
  As 99 malhas (cenário, foguetes, satélite e plataforma) foram importadas de novo, sem mudança de geometria; a verificação passou. No jogo, a grama e as árvores saem com as cores certas, e o foguete na plataforma e em voo continua igual de longe.
- 2026-12-09 (código): M2.5, passo 4d, a vegetação no mapa da base. A grama genérica, a salsa-da-praia e a tiririca nascem só até 300 m da câmera, em blocos de 100 m gerados em segundo plano, e rareiam aos poucos de 150 a 300 m. O babaçual, o manguezal e a restinga (cajueiro, murici, mandacaru e carnaúba) cobrem o mapa inteiro: 88 mil árvores. O bioma sai do mapa de tipos de chão e da altura acima do mar. O material do chão passou a ler as texturas com o ladrilhamento aleatório em hexágonos, porque os ladrilhos de 3 m desenhavam uma grade. Pede da arte, para depois, mais babaçus jovens e de porte médio. Atende o pedido "pôr a vegetação no terreno". O defeito das cores de vértice, achado aqui, é corrigido pela arte num PR próprio.
- 2026-12-10 (código): os efeitos do lançamento (veja "Efeitos · A chama e a fumaça do lançamento" no [roadmap](../Roadmap.md)). A chama de cada motor virou um volume que tremula, com os diamantes de choque ao nível do mar, desenhado dentro de um cilindro das formas básicas a partir do `Exhaust`. A fumaça da decolagem usa pela primeira vez os sockets `Plume` e `Trench_Exit` da plataforma: a nuvem sai pela vala, transborda em volta da mesa e se espalha pelo pátio, e o rastro nasce atrás dos `Exhaust` acesos. O terreno da base ganhou um furo do tamanho do pátio, porque tampava o fosso e a vala, que descem até 8,85 m abaixo do chão. Nada novo é pedido à arte: os sockets já estavam no lugar certo.
- 2026-12-10 (código): o mar vivo (veja "Efeitos · O mar vivo" no [roadmap](../Roadmap.md)). O mar da vista da base ganhou ondas, o brilho do Sol, a arrebentação e a espuma na praia, tudo no material `M_BaseSea`, sem arte. A costa do relevo foi refeita: as quinas foram arredondadas, e a terra encontra a água numa praia em rampa, em vez do degrau de 2 ou 3 m do relevo mundial. Com isso, a linha d'água andou alguns metros em alguns trechos, e as plantas espalhadas pela altura acima do mar (o mangue e a restinga) acompanham. Nada é pedido à arte.
- 2026-12-11 (código): M2.5, passo 4f, o chão por regras e os rios (veja "4f · O chão por regras e os rios" no [roadmap](../Roadmap.md)). Com `-GroundSource=regras`, o tipo de chão de cada ponto sai do relevo, e não da foto de satélite; a vegetação segue as mesmas regras, com a mata ciliar nas margens dos rios e nenhuma planta no leito. Os rios vêm do OpenStreetMap (licença ODbL, atribuição no cabeçalho de `rios.txt`), escavados no relevo, e a água deles é desenhada pelo código (`M_River`). Nada é pedido à arte; quando a superfície do chão for revista, o passo seguinte, as texturas podem virar um pedido.
- 2026-12-11 (código): M2.5, passo 4g, a superfície do chão (veja "4g · A superfície do chão" no [roadmap](../Roadmap.md)). O chão ganhou um quarto tipo, o capim seco, e o mapa das regras, um quarto canal, o verdor do mato: verde nos vales, perto dos rios e no mangue; seco nos altos e na restinga. As texturas provisórias da Poly Haven (CC0) mudaram: `leafy_grass` no lugar de `grass_ground`, `withered_grass` (nova) e `red_laterite_soil_stones` no lugar de `red_dirt_mud_01`, a terra vermelha das falésias; a areia continua `coast_sand_01`. De cada uma vem também a altura, que o `Tools/Effects/baixar_texturas.sh` junta ao alfa da cor e que mistura os chãos nas bordas. **O pedido de texturas próprias continua**, agora com quatro (mato, capim, areia e laterita), cada uma com cor, normal (DirectX) e altura, 2K. A altura precisa ocupar a faixa inteira de 0 a 1: o material compara a de um chão com a do outro. A vegetação não mudou neste passo. No mesmo pacote, o fluxo do rio (`M_River`) e o mar (`M_BaseSea`) foram corrigidos: o ruído deles saía em faixas retas a oeste da plataforma.
- 2026-12-11 (código e arte): M2.5, passo 4h, o gerador de biomas e as espécies (veja "4h · O gerador de biomas e as espécies" no [roadmap](../Roadmap.md)). Onde cada planta nasce saiu do código para os dados: `Data/Sites/Alcantara/biomas.txt` lista os ambientes (mangue, restinga, mata ciliar, borda das clareiras, campo sujo, babaçual com 30% do interior e capoeira) e as camadas de cada um, e `Terrain::BuildHabitatMap` decide o ambiente de cada ponto. Sete espécies novas, geradas por `Tools/Art/build_flora.py` e importadas com a verificação passando: buriti e juçara (bioma novo, `MataCiliar`), tucum, embaúba, ipê-amarelo (florido e com folhas) e um arbusto de capoeira (no `Babacual`), além de duas pindobas e dois palmiteiros de babaçu, que atendem ao pedido de 2026-12-09. O gerador de flora ganhou a palmeira pinada de touceira (`pinnate_palm`), a folha palmada e a copa em candelabro (`candelabra`) da árvore, e a forma florida (`flowering`). O `M_Vegetation` ganhou o parâmetro `Specular`. **Pedidos novos para a arte**, sem pressa: a espécie de embaúba de Alcântara e os arbustos das capoeiras de lá, se uma fonte os nomear; e a folha composta do ipê, hoje simples.
- 2026-12-12 (código): M2.5, passo 4i, o clima e o tempo (veja "4i · O clima e o tempo" no [roadmap](../Roadmap.md)). O material do chão (`M_BaseGround`) ganhou as estações (`SeasonLush`), o chão molhado (`Wetness`) e as sombras das nuvens (`Coverage`, `CloudDarkness`, `WindX`, `WindY` e `CloudTime`), todas desenhadas no próprio material. O `M_Rain`, novo, em `Content/Effects/`, é do código. As camadas do `biomas.txt` ganharam `meses=`: o ipê com folhas vale de novembro a julho, e o florido, de agosto a outubro. **Para a arte, sem pressa:** as copas das árvores não escurecem sob as sombras das nuvens (só o chão), e a chuva é um risco cinza; uma gota de chuva própria e um tom de folha molhada ajudariam no refinamento da chuva.
- 2026-12-13 (código): M2.5, passo 4j, a chuva de verdade e o nevoeiro (veja "4j · A chuva de verdade e o nevoeiro" no [roadmap](../Roadmap.md)). O `M_Rain` foi refeito (cor dividida pela exposição, brilho e ordem por instância, esmaecimento com a distância), e o `M_RainSplash`, novo, desenha os respingos; os dois, em `Content/Effects/`, são do código. O `clima.txt` aceita a chave opcional `nevoeiro=<dias>`; Alcântara não a usa. A tabela [O que o código usa hoje](#o-que-o-código-usa-hoje) ganhou a linha da chuva e do nevoeiro. **Para a arte:** nada é pedido agora. A gota acabou não precisando de modelo (um risco fino no tamanho real lê melhor que uma malha de gota). O tom de folha molhada e as poças continuam como ideias para depois.
- 2026-12-14: galpão de integração nos três níveis, gerado por `Tools/Art/build_hangar.py`, a primeira construção da base. Escolhas:
  - Um asset por nível, cada um com tudo do anterior: o complexo cresce sem demolir, como pede o GDD ("subir de nível é uma obra que acrescenta peças ao que já existe"). O galpão pequeno do nível 1 continua nos níveis 2 e 3, para os lançadores pequenos.
  - Montagem horizontal: o foguete fica deitado num berço sobre trilhos, com os motores para o portão, e sai pela frente (+X) até a plataforma. Os trilhos já seguem até a ponta do pátio.
  - Portão sempre aberto, com o interior modelado só no que aparece por ele: piso, berços, plataformas, pórticos, ponte rolante e o forro. Sem mobília nem salas.
  - Três slots novos para as cores da empresa e o vidro: `Livery2`, `Accent` e `Glass`, no mesmo material das peças (`M_VehicleSurface`). As cores iniciais são as da revisão: azul-petróleo, cinza e laranja.
  - A pasta `Content/Buildings/` é nova e é da arte: as construções são da empresa e servem a qualquer sítio, e não só a Alcântara.
- 2026-12-15: fábrica nos três níveis, gerada por `Tools/Art/build_factory.py`. Escolhas:
  - Telhado em dente de serra nos níveis 2 e 3 e torres de solda, para a fábrica não se confundir com o galpão de integração na vista de cima. A oficina do nível 1 fica com o telhado de duas águas.
  - O trabalho em andamento (tanques, anéis e domos) faz parte do modelo; o estágio pronto, não: o berço fica vazio, com o socket `Line_*`.
  - Os tanques do jogo saem de soldas a cada 2,6 m, o mesmo passo dos anéis do casco do Kestrel 9.
  - A `artlib.py` monta as caixas e as transformações direto nos vértices, e não por `bmesh.ops`, que percorre a malha inteira a cada chamada: a geração da fábrica caiu de 6 minutos para 6 segundos. Os outros 128 modelos foram comparados com os de antes, face a face: iguais, com diferenças de arredondamento de até 2 mm.
- 2026-12-15: bancada de teste nos três níveis, gerada por `Tools/Art/build_teststand.py`. Escolhas:
  - **Cada nível é outra geração de tecnologia**, por decisão do usuário: no galpão e na fábrica, o nível seguinte parecia só uma versão maior do anterior. As peças antigas são reformadas ou saem. A regra vale para as próximas construções e está no GDD.
  - O difusor de vácuo do nível 3 existe nas bancadas reais de motores de vácuo: sem ele, o bocal grande do Harrier-1 Vac não funcionaria direito ao nível do mar.
  - A bancada dupla tem um vão para cada diâmetro, porque o anel de fixação encosta no casco.
  - O `import.sh` ganhou `--only <gerador>` (`hangar`, `factory`, `teststand`, `depot`, `mission`, `research` ou `payload`), que gera, importa e salva só uma construção; a verificação continua completa.
  - Nas imagens de revisão das construções, uma cópia de cada nível continuava visível por cima do seguinte. Só as imagens eram afetadas, e os três geradores foram corrigidos.
- 2026-12-15: depósito de propelente nos três níveis, gerado por `Tools/Art/build_depot.py`. Escolhas:
  - A evolução é a da logística: no nível 1, o propelente chega e fica sobre rodas; no 2, é guardado em instalações fixas; no 3, o oxigênio é feito no local, a partir do ar.
  - O tanque de metano já está no nível 3, embora nenhum motor do jogo o use: fica pronto para quando houver motores a metano, como prevê o GDD.
  - O caminhão-tanque está em `Tools/Art/truck.py`, para servir a outras construções: cabine de cantos arredondados, rodados duplos, gabinete de válvulas, calços e cones. A primeira versão, só de caixas, foi recusada pelo usuário: um objeto que todo mundo conhece precisa de mais detalhe que um prédio, porque o olho compara.
  - O querosene vai para um cofre de concreto, longe do oxigênio e dos caminhões, com os painéis solares em cima.
  - A conferência da planta (sobreposição, laje e mastros) saiu da bancada para `Tools/Art/layout.py`, para servir a todas as próximas construções.
- 2026-12-15: controle de missão nos três níveis, gerado por `Tools/Art/build_mission.py`. Escolhas:
  - Mais detalhe que nas construções anteriores, por pedido do usuário: quem aproxima a câmera deve encontrar o que ver. Consoles, telas, canecas e carros são modelados, e não sugeridos.
  - As telas são geometria com cor acesa, e não textura: o mapa-múndi é feito de pontos, testados contra contornos simplificados dos continentes.
  - `u` cresce para −Y numa tela que olha para +X, porque o mundo da Unreal é de mão esquerda. Na primeira versão, o mapa saiu espelhado.
  - Numa tela curva, os traços ficam 4 mm à frente da superfície, e a superfície precisa de trechos curtos: com trechos de 70 cm, as colunas do mapa sumiam atrás dela.
  - Os carros foram refeitos por pedido do usuário: os primeiros pareciam de massinha. O que faz um carro parecer carro são os vincos, as frestas entre as peças e o brilho da pintura. A lataria é calculada, com as caixas de roda recortadas, e os vidros, faróis, grades e frestas são projetados sobre ela com raios.
  - As árvores e o gramado são do modelo, porque são jardim e não vegetação do sítio: servem a qualquer lugar do globo.
- 2026-12-15: centro de P&D nos três níveis, gerado por `Tools/Art/build_research.py`. Escolhas:
  - A garagem fica nos três níveis, igual: a evolução se vê no que cresce em volta dela. É a única construção que o jogador nunca perde.
  - O motor em exposição é o Harrier-1, com as medidas de `kestrel9_params.py` e mais detalhe que o do foguete (tubos de refrigeração, turbobomba e atuadores), porque aqui ele é visto de perto.
  - Cada prédio grande do nível 3 tem uma silhueta própria (volumes girados, cúpula, esfera e protótipo), para o campus ser reconhecido de longe.
- 2026-12-15: preparação de cargas nos três níveis, gerada por `Tools/Art/build_payload.py`. Escolhas:
  - O satélite e a carenagem são as malhas de voo, e não cópias redesenhadas: o que o jogador vê sendo montado é o que ele vê voar.
  - Uma versão de teste tinha técnicos e operários parados. Eles saíram por decisão do usuário: pessoas só com movimento (veja [Pessoas](#pessoas-plano)).
  - Na revisão, os fundos da sala limpa eram uma parede lisa, e a câmera da base gira: entraram a comporta, a escada e as utilidades. O bosque do nível 3 recuou 8 m, porque fechava a passagem.
  - O vestiário mostra a ordem de se vestir, com o banco de transpor que separa o lado da rua do lado limpo.
  - A evolução é a do controle do ambiente: uma tenda dentro de um barracão, uma sala inteira limpa e, por fim, robôs, que sujam menos que gente.
- 2026-12-16: estação de rastreamento nos três níveis, gerada por `Tools/Art/build_tracking.py`. Escolhas:
  - As antenas são peças separadas, em duas malhas cada uma. Uma antena colada no prédio nunca poderia acompanhar o foguete, que é a razão de ela existir.
  - A evolução é a do modo de apontar: uma antena num reboque; antenas que giram sobre torres; e, por fim, um radar que aponta sem se mexer, ao lado das gigantes que escutam longe.
  - O globo de luz e os arcos dele viraram peças separadas depois que o usuário perguntou se eles girariam.
  - A primeira antena fica no jardim nos níveis 2 e 3, como a garagem do P&D.
  - O gerador move cada prato de 10 em 10 graus contra a própria base. Na primeira versão, o contrapeso batia no quadro de comando, um reforço e os cabos ficavam no caminho dele, e o prato do radar encostava na passarela.
  - Na primeira importação, três das quatro bases chegaram sem o socket `Elev`: o Blender não repete nomes, e, com todas na cena, ele virava `Elev.001`. O gerador agora exporta uma antena de cada vez, e foi a verificação que pegou.
  - As cúpulas estavam em fila ao longo do X, e a fenda de uma olhava para a outra. Agora estão lado a lado.
- 2026-12-16: administração nos três níveis, gerada por `Tools/Art/build_admin.py`. Escolhas:
  - O módulo do começo nunca sai: vira o café do jardim, como a garagem do P&D e a primeira antena do rastreamento.
  - A torre é a construção mais alta da base, para ser o marco que se vê de longe. Ela torce porque as lâminas da fachada seguem o giro, e as que são da cor da empresa desenham uma espiral.
  - O museu tem um foguete de verdade, e não uma réplica: são as malhas de voo, abertas em partes.
  - Na primeira versão, as lajes dos andares cortavam as árvores dos jardins suspensos. Agora cada jardim tem três andares de altura livre.
- 2026-12-16: construções de apoio (portaria, subestação e bombeiros), geradas por `Tools/Art/build_support.py`. Escolhas:
  - Nível único: elas não contam a evolução da empresa, e sim que a base funciona.
  - Cancelas e veículos em peças separadas, com a mesma ideia das antenas do rastreamento. O gerador ergue cada cancela e tira cada veículo da baia para conferir o caminho.
  - A cabine da autobomba é a do caminhão da empresa, com as cores trocadas. O caminhão de aeroporto tem cabine própria.
  - Na primeira versão, o portão das cargas especiais não levava a lugar nenhum: o arco, o jardim e o estacionamento fechavam o caminho. Ele ganhou uma via própria, que atravessa a portaria.
- 2026-12-17: plataforma de lançamento nos níveis 1 e 3, e o nível 2 detalhado. Escolhas:
  - O nível 2 continua `SM_LaunchPad`, com os mesmos limites, sockets e medidas. Os eventos do voo no jogo saem iguais aos do `LaunchSim`.
  - No nível 3, o jato se divide para os dois lados em vez de sair por uma vala só: assim a torre ocupa um lado e o foguete chega pelo outro.
  - Mastro, braços, passarela e guindaste são peças separadas, para o código mover.
  - Defeito antigo achado: no fim do giro, os braços do nível 2 raspavam nas diagonais e numa viga da torre. Elas recuaram 18 cm. A primeira conferência media a distância pelo centro das faces e errava nas vigas compridas; agora mede o ponto em que as faces se cruzam.
  - Sem pessoas, como nas outras construções.
- 2026-12-17: galpão de integração refeito por geração, como as outras construções. Escolhas:
  - As baias, os trilhos, os portões, as lajes e os sockets não mudam: o foguete fica no mesmo lugar nos três níveis.
  - Nível 1: tenda de lona sobre contêineres, com os escritórios também em contêiner. Nível 2: os galpões de aço de antes, agora com o que faz deles um lugar de trabalho. Nível 3: cascas brancas com arcos de luz, robôs e um átrio com jardim.
  - As funções de `build_hangar.py` continuam as mesmas, porque a fábrica e outras construções as usam.
  - Conferência nova: nada fica no caminho do foguete, da baia até a ponta do pátio.
  - O foguete pequeno e o pesado das imagens de revisão são as maquetes da plataforma: não são exportados.
- 2026-12-17: fábrica refeita por geração, como o galpão de integração. Escolhas:
  - As linhas, os portões, a laje e os sockets não mudam: o estágio pronto fica no mesmo lugar nos três níveis.
  - Nível 1: um barracão velho de alvenaria, com telhado de fibrocimento e tesouras de madeira, onde a peça que define a fábrica é a calandra, que enrola as chapas dos tanques. Nível 2: a fábrica industrial de antes, com o que faz dela um lugar de trabalho. Nível 3: tudo em branco, com robôs e impressoras 3D de metal.
  - As funções de `build_factory.py` continuam as mesmas, porque o depósito, a bancada, a plataforma e o galpão as usam.
- 2026-12-17: identidade visual, feita pelo dono do projeto com o ChatGPT: o vídeo de abertura e a cena do Blender. Entram como estão (`Art/Identidade/` e `Content/Movies/`); `Tools/Art/identity.sh` prepara na Unreal o fundo, a fonte de mídia e os materiais do holograma, com as cores e o giro lidos da cena. Nada é ligado. O primeiro material do oceano usava um nó de código (Custom) que perdia a ligação das entradas e não compilava; com `-nullrhi` o erro passava em silêncio, e por isso a preparação roda com a placa de vídeo e confere o registro.
- 2026-12-17: o globo da identidade dá a volta inteira. O vídeo de 8 s, que parava no meio do giro (o globo girava 60° em 10 s), virou um ciclo de 60 s no ritmo do globo da estação de rastreamento: uma volta do globo e 5, 4 e 3 voltas dos arcos. Para fechar o ciclo, o arco B passou de 16 para 15 s por volta, também no pedido do globo ao código. A pedido do dono do projeto, os dois satélites de cada arco ficaram em lados opostos (estavam a 126°, e um quase seguia o outro), na estação e no vídeo. A cena passou a ser atualizada por `Tools/Art/build_intro.py`; na primeira tentativa, os arcos sumiram, porque a malha do FBX vem 100 vezes maior e a escala fica no objeto importado: a troca agora aplica a transformação na malha e confere as medidas pelos vértices.
- 2026-12-19: fazenda solar e parque eólico nos três níveis, gerados por `Tools/Art/build_solar.py` e `Tools/Art/build_wind.py`. Escolhas:
  - **O que se move é peça solta:** as fileiras, as flores solares, as naceles e os rotores vão em sockets, para o código girá-los com o Sol e o vento. As fileiras repetidas são uma malha só, instanciada.
  - **A turbina é separada do centro do parque**, porque turbinas grandes precisam de centenas de metros entre elas, e nenhuma laje teria esse tamanho.
  - **O rotor fica na vertical**, sem a inclinação de uns 5° das turbinas reais, porque os sockets têm rotação zero. A folga até a torre vem das pás, que nascem curvadas para o vento.
  - **Expansão por módulos:** na primeira versão, o campo de placas era colado ao centro. O dono do projeto pediu que os parques cresçam como num jogo de cidade, e o centro foi separado dos campos. A borda dos campos é a mesma linha nos três níveis, para a subida de nível não passar por cima do que o jogador já comprou.
  - As duas construções dividem as peças de `Tools/Art/energy_props.py`, e o transformador grande é o da subestação.
  - O `import.sh` aceita uma lista, `--only solar,wind`: a verificação confere todos os assets, e duas construções novas precisam entrar juntas.
  - Defeito achado nas imagens: o telão curvo do pavilhão saía vazio, porque um fundo reto, de ponta a ponta, passava na frente do desenho. Os traços agora são cortados em pedaços curtos, que seguem a curva.
- 2026-12-19: as peças de foguete da classe pequena, geradas por `Tools/Art/build_rocket_parts.py`. Escolhas:
  - **Peças, e não foguetes:** a arte ia modelar os próximos foguetes como modelos fixos. O dono do projeto lembrou que o jogador cria o próprio foguete, como já dizia o GDD, e que os nossos são só pré-definidos, um de cada qualidade.
  - **As medidas vieram dos prédios:** o diâmetro, a altura e o círculo dos motores são os limites da plataforma de nível 1 e do galpão pequeno, feitos antes.
  - **Dimensionados no simulador do jogo**, e não por fórmula. Os motores de vácuo de Q3 e Q4 encolheram para 0,90 m, porque, com o gimbal, tocavam no interestágio.
  - Defeitos achados nas imagens: o conduíte atravessava a parede do interestágio, e a faixa da empresa saía serrilhada sobre as fitas de carbono.
- 2026-12-19: as peças de foguete da classe média e o adaptador para a pequena. Escolhas:
  - **O gerador serve a qualquer classe:** ele desenha numa unidade em que o raio é sempre o mesmo e escala a malha para metros, com mais rebites, furos e reforços nas classes maiores. A classe pequena foi gerada de novo e conferida: as mesmas 44 peças, com o mesmo número de triângulos.
  - **O Kestrel 9 foi repartido, e não redesenhado:** as peças Q2 somam os números do jogo. Para isso o tanque do 2º estágio virou uma peça própria, porque nos dados ele é muito mais leve por metro que os do 1º.
  - Na primeira conta, o foguete de ponta levava menos carga que o avançado, porque o metano ocupa mais espaço. Ele passou a usar metano sub-resfriado, mais denso, que o depósito de nível 3 já produz.
- 2026-12-19: as peças de foguete da classe pesada, com o encaixe lateral. Escolhas:
  - **O núcleo lateral é feito das peças que já existem**, e só a ponta é nova. Assim, o jogador passa de um para três núcleos sem aprender outro sistema.
  - **O suporte é um só para as quatro qualidades**, como o adaptador: é a peça que liga, e não a que voa melhor.
  - O Harpia 19M tem dois anéis de motores em volta do central. Com muitos motores pequenos, a perda de um pesa menos.
- 2026-12-19: os pré-definidos viraram **versões de um foguete por classe**, por decisão do dono do projeto: quatro qualidades da mesma arquitetura são o mesmo modelo. Os nomes mudaram para mostrar isso: Swift 1, 5, 9 e 7M; Kestrel 5, 9, 7 e 9M; e Harpia 5, 9, 7 e 19M. O número é a quantidade de motores por núcleo, e o M, o metano. Os assets não mudaram. Os outros modelos de cada classe, com desenhos novos, estão em planejamento.
- 2026-12-19: o plano dos modelos pré-definidos novos, três por classe, e as peças do primeiro, o Carcará. Escolhas:
  - O dono do projeto pediu modelos diferentes de verdade, e não versões do mesmo. O estudo de silhuetas dos nove está em `Tools/Art/build_rocket_concepts.py`, e cada um se reconhece só pela sombra.
  - O Tuiuiú do primeiro plano virou Guará, porque tuiuiú e jaburu são a mesma ave.
  - O Quero-quero era aberto, em treliça, e não chegaria à órbita por causa do arrasto. O lançador ganhou casco, com janelas, e o desenho aberto ficou para a sonda do tutorial e para o módulo de pouso na Lua.
  - No Carcará, a conferência contra o mastro achou a aleta de trás encostando nos canos: as aletas ficaram 8 cm mais curtas.
- 2026-12-20: o Tucano em peças e a plataforma de nível 2 adaptada. Escolhas:
  - **Mais estreito que no estudo:** o núcleo passou de 5,4 para 4,6 m, e os sólidos, de 3,1 para 2,4 m, para os três jatos caírem dentro da vala de 11 m que já existe.
  - **Uma plataforma própria, e não uma mesa solta:** a mesa faz parte da malha da `SM_LaunchPad`, que o jogo usa hoje. O gerador reaproveita todas as outras partes dela.
  - A espuma ganhou um slot, porque o laranja dela é do material e não muda com as cores da empresa.
- 2026-12-19: o Albatroz em peças e a plataforma com os braços de captura. Escolhas:
  - **Os braços de captura ficam abaixo dos outros.** Se o carro corresse a torre inteira, bateria nos braços de propelente. O curso curto basta: o 1º estágio é pego poucos metros acima da mesa, e o guindaste, que a torre já tinha, levanta a nave.
  - **As grades ficam acima dos pinos,** para os braços passarem por baixo delas.
  - A mesa do `launchpad_n3.py` passou a aceitar outro raio de casco e outros núcleos. As plataformas antigas, geradas de novo, saíram iguais.
  - A asa da frente dobra só 45°: com mais, ela encosta no casco.
- 2026-12-19: o Quero-quero e a Sonda em peças. Escolhas:
  - **Três estágios, e não dois:** com tanques pesados e motores fracos, dois não chegavam à órbita. O casco passou de 1,6 para 1,8 m, para caberem tanques maiores.
  - **Parede dupla nas janelas:** a Unreal não desenha o verso de uma face. Sem o forro de dentro, pela janela se veria o céu do outro lado.
  - A mesa e o mastro do `launchpad_n1.py` passaram a aceitar outro raio de casco e outra altura de mangueiras.
  - **Ideia anotada para depois, do dono do projeto:** as naves também terão vários modelos. A do Albatroz ficou perto demais de uma nave real e será redesenhada com elas (veja o GDD).
- 2026-12-19: o Colibri em peças, a plataforma adaptada e a área de pouso. Escolhas:
  - **Só o 1º estágio volta.** Num foguete deste tamanho, trazer também o 2º gastaria a carga inteira.
  - **As pernas são peças soltas,** e não parte do casco, porque precisam se mexer.
  - **A perna dobrada fica a 1° da vertical,** e não colada no cone: colada, o pé encostava no casco.
  - **A área de pouso não é do Colibri:** tem nome próprio e serve a outros foguetes com pernas.
- 2026-12-20: o Gavião em peças e a plataforma de nível 2 adaptada. Escolhas:
  - **O núcleo só se alarga acima dos laterais.** No estudo de silhueta, a ponta deles entrava no casco.
  - **Base plana e motores na vertical:** se o lateral inteiro se inclinasse, um lado da base ficaria 23 cm mais alto que o outro, e ele não apoiaria na mesa.
  - **Três motores por lateral, o peito barrado e o bico na carenagem** dão a ele uma cara própria: foguetes reais com laterais em cone têm outro desenho.
  - **A caixa de ligações do 2º estágio** chega ao raio da carenagem, que é mais larga que o corpo. Assim, um braço só serve aos dois encaixes.
  - A mesa do Tucano passou a aceitar outros apoios. Gerada de novo, a dele saiu idêntica, vértice a vértice.
- 2026-12-20: o Jaburu em peças e a plataforma de nível 2 adaptada. Escolhas:
  - **O limite dele é o espaço, e não o peso.** A classe média já tinha quem levasse mais carga, e faltava quem levasse algo grande.
  - **A cabeça preta e o colar vermelho** vêm da ave. No estudo de silhueta, a carenagem era quase toda branca.
  - **Dois braços na torre:** um só, como no Gavião, exigiria uma caixa de 1,2 m saindo do corpo fino.
  - A plataforma sai inteira do gerador de nível 2, com as medidas trocadas só durante a geração.
- 2026-12-20: o Guará em peças e a plataforma de nível 3 adaptada. Escolhas:
  - **O desenho mudou depois do estudo de silhueta:** os degraus, o xadrez grande e os cinco motores em cruz lembravam demais um lançador real, o que o contrato proíbe. Ele ficou escarlate, com as pontas pretas, e o xadrez virou uma faixa fina. Os motores são sete, em anel.
  - **Os estágios de cima engordaram,** de 6,6 para 7,0 m e de 5,0 para 5,4 m: com tanques finos e compridos, a torre de escape não cabia nos 110 m do galpão.
  - **O batente da escotilha é vertical,** embora a capa seja um cone, para o fole da passarela encostar por inteiro.
  - Defeitos achados nas imagens: as soldas apareciam como tracejado entre as longarinas, e os painéis da empresa no adaptador eram chapas retas, descoladas da curva.
- 2026-12-20: o Sucuri em peças e a plataforma de nível 3 adaptada. Escolhas:
  - **O recorde de carga é dele:** 240 t, contra 228 t do Harpia 19M de três núcleos.
  - **Os sólidos nas diagonais,** para os braços da torre e os mastros da cauda passarem entre eles.
  - **Um segmento só, repetido quatro vezes:** é como os sólidos reais são montados, e custa uma malha.
  - **As manchas são malha, e não textura:** duas camadas rentes ao casco, sem repetição visível. Elas não atravessam os encaixes, para cada peça poder ser vista sozinha no editor.
  - A mesa do `launchpad_n3.py` passou a aceitar um furo de outra forma e garras fora dos núcleos. A original, a do Albatroz e a do Guará, geradas de novo, saíram iguais, vértice a vértice.
- 2026-12-20: o estudo das naves e o Jabuti em peças. Escolhas:
  - **Nomes de bichos de casco, de patas e de carga:** Tatu, Jabuti, Saúva, Quero-quero Lunar, Caranguejeira, Arraia e a nave do Albatroz, redesenhada. Os foguetes ficaram com as aves e a cobra.
  - **O primeiro estudo foi refeito com acabamento,** a pedido do dono do projeto: os painéis solares eram retângulos lisos. As peças detalhadas viraram uma biblioteca, o `Tools/Art/ship_props.py`, que vai servir também ao repasse dos foguetes.
  - **O leque é feito de gomos soltos,** e não de uma malha só, para abrir de verdade e caber dobrado ao lado do módulo de serviço.
  - **O Guará mudou por dentro:** o adaptador da nave era um cilindro fechado. Ficou aberto, com um anel de apoio e um socket novo, o `Ship`.
  - **O casco afinou uns 10 cm no diâmetro** em relação ao estudo, para as escamas não tocarem na capa.
- 2026-12-20: o Tatu em peças. Escolhas:
  - **O mesmo flange do Mirante-1:** o Tatu entra no Kestrel 9 sem mudar nada no foguete. O módulo de serviço ganhou um anel de apoio embaixo, e os motores foram para fora dele.
  - **As dobradiças ficam ora na frente, ora nas costas das folhas,** para elas se empilharem dobradas. Por isso são três malhas, e não uma repetida.
  - **Os painéis encurtaram em relação ao estudo,** de 1,10 para 0,96 m de largura: dobrados, os cantos precisam caber na carenagem.
  - **A escotilha foi para −X,** o lado da torre, como no Jabuti.
  - **Sockets `Rcs_*` e `Vent_*`** no Tatu e no Jabuti, para o código soltar os sopros de gás.
- 2026-12-20: o Quero-quero Lunar em peças. Escolhas:
  - **Um estágio só,** e não dois, como no módulo da Apollo: a nave inteira sobe de volta e pode ser usada de novo.
  - **As pernas dobram para a vertical,** encostadas no quadro. Um braço com joelho trava cada uma aberta, porque um amortecedor só, entre o quadro e a perna, não encolhia o bastante.
  - **O quadro cresceu 27 cm no raio** em relação ao estudo, e os tanques, 6 cm: antes, as diagonais atravessavam os tanques, e o propelente não dava para descer e subir.
  - **O berço é uma peça do foguete,** e não da nave: as sapatas dobradas não aguentam o peso dela na subida.
- 2026-12-20: a Caranguejeira e o estágio de frenagem em peças. Escolhas:
  - **Um estágio de frenagem separado,** e não tanques maiores na nave: ele a põe na órbita da Lua e é descartado, e a nave pousa mais leve. Serve também ao Quero-quero Lunar.
  - **Ela viaja na Sucuri,** a única que leva 75 t a caminho da Lua. Com 20 t de carga, sobram 4,6 t.
  - **Três juntas em cada pata,** e não duas: dobradas, as sapatas precisam ficar de lado para caber na carenagem, e no chão o pé acerta o terreno.
  - **Os motores do quadril e do joelho são tambores,** e não cilindros, porque a coxa gira pouco.
  - **Os motores ficam inclinados para fora,** como no estudo, para o jato não bater na carga. Os jatos de manobra foram para as quinas dos motores, acima deles, e os respiros e as placas para a chanfradura de baixo: na faixa do meio, os motores do quadril ocupavam quase toda a volta.
  - **A carga de exemplo** é um módulo de habitação, com o teto em manta térmica: em branco brilhante, o teto refletia o céu como vidro.
- 2026-12-21: a Saúva em peças. Escolhas, aprovadas pelo dono do projeto:
  - **Ela viaja no Jaburu,** e não num foguete pesado: a carenagem de 5,5 m cabe a nave com os contêineres, e as 7 t que ele leva bastam para uma carga que ocupa muito espaço e pesa pouco. O Jaburu ganha função.
  - **Ela abastece estações em órbita baixa.** A Lua fica para uma variante, depois.
  - **Os contêineres são peças trocáveis,** com a cor dizendo o tipo. Todos têm a mesma face de dentro e o mesmo pino no teto.
  - **Os painéis saem do anel dos jatos,** num braço que passa por baixo dos contêineres, e a folha dobra em pé, por fora deles. No estudo, eles saíam em ±Y; aqui, em ±X, onde um contêiner de baixo e um vão de cima deixam a folha passar reta. A folha ficou com 1,8 m de largura, contra 2,7 m no estudo, para caber entre os contêineres e a carenagem.
  - **Os contêineres afastaram do eixo,** de 1,42 m no estudo para 1,5 m, e afinaram para 1,45 m: antes, a espinha encostava neles, e dois do mesmo anel ficavam a 3 cm um do outro.
  - **As antenas encolheram:** a ponta delas tocava na carenagem.
- 2026-12-21: a nave nova do Albatroz. Escolhas, aprovadas pelo dono do projeto:
  - **Ela substitui a de antes no mesmo foguete,** com os mesmos encaixes, motores, pinos, porão e escotilha. As quatro abas (`AftFlap`, `ForeFlap`) saíram, e os assets delas foram apagados.
  - **Desce de barriga,** com as asas freando e dando sustentação; perto do chão, vira e é pega pelos pinos na torre, como antes. Os elevons e os lemes são peças soltas.
  - **As pontas das asas dobram para as costas,** como as da ave no chão. O eixo fica nas costas da asa, para a ponta dobrar sem entrar na raiz. Abertas, as asas têm 25,6 m de ponta a ponta; dobradas, 17,8 m.
  - **As peças continuam em quatro trechos,** e as asas, a cauda e o bico, que atravessam os trechos, foram desenhados nas alturas da nave inteira (`Tools/Art/albatroz_ship.py`).
  - **A massa seca subiu 4 t,** para 82 t, e a carga, voada de novo no simulador com a mesma sobra de 73 m/s, caiu para 34 t voltando e 84 t sem voltar.
  - **A cauda em V é mais baixa que a do estudo** (6,6 m, contra 10,2 m), e o elevon começa 0,8 m depois da raiz: a carenagem da raiz batia nele.
  - **O friso entre a barriga e as costas é interrompido nos pinos,** onde passam os braços de captura.
- 2026-12-21: a Arraia em peças. Escolhas, aprovadas pelo dono do projeto:
  - **Leva 6 turistas e 2 pilotos à órbita baixa,** com janelas grandes: a vista é o que se vende.
  - **Sobe à mostra no Tucano 2,** num adaptador, sem carenagem: as asas não dobram e não caberiam em nenhuma.
  - **Escapa com os próprios motores,** sem torre: eles ficam na cauda e também manobram e freiam na volta. No estudo, eles saíam rentes à barriga e entravam no corpo, que é fino na cauda; subiram para as costas, em naceles.
  - **O braço da tripulação é a passarela de vidro do nível 3,** encurtada, e entra no lugar do braço da carenagem do Tucano. A porta foi para as costas, na altura dele. As costas são abauladas acima dela, e o braço termina a 12 cm do ponto mais saliente.
  - **As derivas foram para dentro e encurtaram atrás,** e os elevons para fora: no estudo, a deriva ficava em cima do elevon.
  - **Cada elevon gira em torno de uma linha entre dois sockets.** A dobradiça é a borda de trás da asa, que é inclinada, e um socket só tem yaw.
  - **Revisão do dono do projeto, no mesmo dia:** na imagem do voo, as portas do trem furavam as costas, e o elevon parecia solto. As portas e o tirante iam presos na perna, e saíam do corpo quando ela deitava; viraram peças próprias, que fecham rentes à barriga, e o tirante ficou curto, do lado para onde a perna deita. O elevon era uma faixa diagonal da asa, com a dobradiça para fora e a borda solta para dentro; agora é uma lâmina que sai da borda de trás, com a dobradiça nela. As pernas de trás foram para 1 m do meio e recolhem para o nariz, onde o corpo é mais grosso; a conferência nova recolhe o trem e procura qualquer ponto fora do corpo.
  - **Segunda revisão do dono do projeto: partes no ar.** Num close, os corrimãos da porta flutuavam (eram só o tubo, sem pés), e a maçaneta ficava 1 cm acima da tampa. Os corrimãos ganharam os pés, e a maçaneta, dois pés na tampa. O mesmo defeito apareceu na Caranguejeira, e daí veio a conferência de encaixe, `Tools/Art/encaixe.py`, que agora roda nos geradores das duas.
- 2026-12-21: a Capivara em peças. A proposta foi aprovada pelo dono do projeto; as mudanças nela saíram das conferências:
  - **Rebocador reutilizável entre a Terra e a Lua, que mora no espaço,** sem tripulação: sobe uma vez e é reabastecido em órbita, pelo engate da barriga.
  - **Sobe inteira na Sucuri,** e não dobrada, como no estudo: com 6 m de diâmetro e 18,7 m com o adaptador, cabe na carenagem.
  - **O casco afinou** de 6,8 m no estudo para 6 m, para os radiadores dobrados caberem na carenagem. A curva suave do perfil estufava 5 cm no meio do trecho reto, e as folhas dobradas raspavam: o perfil ganhou dois pontos que o seguram reto.
  - **Os radiadores viraram sanfonas** de duas folhas de 2 m, quatro de cada lado, que dobram por cima da barriga; no estudo, eram chapas de 5,4 m, que não caberiam. Abertos, vão a 7,3 m do eixo.
  - **Os leques foram para 60° do dorso,** e não para os lados: dobrados, deitam no casco entre os berços e os radiadores.
  - **As naves presas:** o Jabuti e o Quero-quero Lunar, conferidos em cada berço e aos pares. A Saúva ficou de fora (as antenas dela batem no berço), e a Caranguejeira não tem encaixe.
  - **A massa:** 22 t vazia e 120 t de propelente. Na proposta, a conta da velocidade saiu errada (3,5 km/s); a certa é 6,8 km/s vazia e 4,5 km/s com um Jabuti.
  - **As travas dos berços ficaram fixas** (veja os Pedidos).
- 2026-12-21: a pista de pouso da Arraia. Escolhas:
  - **Uma construção só,** com a pista, o taxiamento, o pátio, o hangar, a torre e o prédio dos passageiros, numa laje única: o jogador a põe inteira, e o código aplaina o chão embaixo.
  - **O talude contorna a união dos retângulos do piso,** e não cada um: em cada borda, só os trechos que dão para fora. Nas quinas de dentro, a sobra de um fica por baixo do outro.
  - **Sem números de cabeceira,** porque dependem da direção em que a pista fica.
  - **A porta do hangar tem duas folhas de correr,** em peças soltas, e o hangar tem 80 m de frente, para as duas caberem abertas ao lado do vão de 36 m. Os montantes que seguravam o trilho ficavam no meio do vão; viraram mãos-francesas fora dele.
  - **O radome da torre ficava apoiado só no meio:** a conferência de encaixe o achou, e ele ganhou o fundo fechado.
  - **Mais luzes e detalhes, a pedido do dono do projeto:** a zona de toque, as barras de asa, os flashes de aproximação, as luzes verdes e a barra de parada do taxiamento, as luzes de guarda, as placas, as luzes do pátio, o ILS (localizador e rampa de planeio) e as marcas de pneu. As luzes de guarda e as placas ficavam na grama, fora do acostamento, e a conferência de encaixe as achou soltas; foram para o acostamento.
- 2026-12-21: a antena da Caranguejeira, achada pelo dono do projeto, atravessava o guarda-corpo do convés: o prato, inclinado para fora, passava da borda. Foi para 1,85 m do eixo, com 36 cm de raio, por dentro do guarda-corpo.
- 2026-12-21: a Caranguejeira e o estágio de frenagem sem partes no ar, achadas pela conferência de encaixe. Os cabos dos motores dos joelhos corriam 7 cm acima das coxas, sem nada que os segurasse: agora saem do tambor do quadril, correm sobre a longarina com três braçadeiras e entram no motor do joelho. As caixas sobre os quadris estavam onde o casco é largo, mas mais acima, onde ele afina, ficavam 13 cm fora; agora encostam nele. As escoras dos tanques do estágio partiam de entre dois nós do quadro, sem viga ali; agora saem do montante, na direção de cada tanque.
- 2026-12-22: o Jacaré-açu em peças. A proposta foi aprovada pelo dono do projeto em 21/12; as mudanças nela saíram das contas e das conferências:
  - **Três módulos, cada um numa Sucuri,** juntados em órbita. O casco afinou de 7,8 m no estudo para 6,8 m, e ficou um pouco mais alto (5,1 m), para os tanques caberem.
  - **Parte do metano foi para o módulo do meio.** As 400 t pedem 481 m³, uns 18 m de casco cheio, e a cauda só tem 15 m. O tanque fica atrás da habitação, e o metano passa para a cauda por uma linha na junção.
  - **Só as placas do meio, e duas da cabeça, guardam água.** As da cauda, longe da tripulação, viraram radiadores, com aletas; as amarelas e a crista dupla são escudo.
  - **A sela fica sobre a habitação,** e não no meio exato da couraça: ali o túnel do encaixe chega à tripulação, e não a um tanque.
  - **Os motores ficaram em linha,** no fundo de um vão, e não em triângulo: a cauda é larga e baixa.
  - **Entraram duas coisas que não estavam na proposta:** um porto no dorso da cabeça, por onde a tripulação chega no Jabuti, e a antena de longo alcance, na cauda.
  - **A Capivara leva os módulos nas costas,** a pedido do dono do projeto (22/12), com um encaixe na barriga de cada um. Antes, ela ia em pé, presa pelo focinho no porto da cabeça, e depois deitada, de cabeça para baixo, por cima do dorso; as duas pareciam estranhas. O encaixe fura o escudo térmico, e por isso tem as portas de telhas, como as que o ônibus espacial tinha na barriga, onde o tanque externo se prendia. As telhas passaram a ter o mesmo passo nos três módulos (37,5 cm), para as portas serem iguais. **Aprovado pelo dono do projeto em 22/12/2026,** junto com o resto do modelo.
  - **As travas da sela sobem deitadas:** em pé, elas ficavam a 6 cm da carenagem.
  - **Achados nos closes, que a conferência automática não pega:** a moldura da porta entrava nas travas da junção, os parafusos das placas furavam os canos, as pontas dos corrimãos eram abertas e uma emenda do casco furava a chapa do ombro. Corrigidos.
- 2026-12-22: o Teiú em peças. Escolhas, aprovadas pelo dono do projeto em cima de um estudo dele na sela e pousado. O modelo pronto e a sela nova do Jacaré-açu foram **aprovados por ele no mesmo dia:**
  - **Viaja de barriga para baixo no Jacaré-açu,** com o mesmo encaixe, as mesmas portas de telhas e o mesmo anel dos módulos.
  - **Volta com propelente feito em Marte.** A subida pede 37 t, e a carona inteira é de 40 t.
  - **Os motores de pouso ficam dentro das naceles,** e não para fora, como no estudo: na entrada, o calor pegaria os bocais.
  - **As patas dobram em pé, ao lado do casco,** com a canela correndo ao lado da coxa. No estudo, elas deitavam para a cauda.
  - **A porta vira plataforma, e a escada é uma peça ao lado dela,** que gira de deitada no casco até o chão.
  - **O casco ficou menor que o do estudo** (18 m por 5,6 m, contra 19 m por 6,8 m), para caber na Sucuri com as patas e as naceles.
  - **Achados nos closes, que a conferência automática não pega:** o casco passava por dentro da boca das naceles e atravessava os bocais, e elas foram para fora, presas por um pilone; e, dobradas, as sapatas ficavam na linha da barriga, no caminho do calor da entrada, e subiram.
  - **Achado pelo dono do projeto na imagem da pata:** o cabo do sensor da canela começava e acabava no meio do tubo, encostado nele, mas sem sair de nada (por encostar, passava na conferência). Ganhou um conector em cada ponta e braçadeiras.
  - **As placas do dorso levam células solares,** que mantêm a nave ligada enquanto espera no chão.
  - **No Jacaré-açu:** as travas da sela viraram almofadas (a cabeça em T entraria nas telhas do Teiú), e entrou o apoio de trás, sobre a primeira placa da crista. O resto dele não mudou, conferido face por face.
  - **O casco, as telhas, as placas, as janelas e as portas** das duas naves saíram do gerador do Jacaré-açu para o `croc_props.py`.
- 2026-12-22: o Tamanduá, a usina de propelente de Marte, em peças. Escolhas, aprovadas pelo dono do projeto em cima de um estudo. O modelo pronto foi **aprovado por ele no mesmo dia:**
  - **O bicho veio da função:** o focinho comprido que busca o gelo no chão e a cauda comprida que afasta o reator são o tamanduá-bandeira, e a listra preta do peito também.
  - **Um reator de 40 kW na ponta da cauda,** e não painéis: seriam mais de 1.100 m², e as tempestades de poeira os parariam.
  - **O casulo de telhas não estava no estudo:** sem ele, a usina não aguentaria a entrada na atmosfera. Tem o mesmo encaixe de portas dos módulos do Jacaré-açu.
  - **A cauda corre inteira para dentro do quadro,** por um túnel entre as travessas, e os radiadores ficam um ao lado do outro no trilho, como cartas. O focinho viaja esticado.
  - **As patas são as do Teiú,** sem nenhuma mudança.
  - **As mangueiras são uma peça de um metro,** para o código curvar.
  - **Peças que se atravessavam:** o dono do projeto achou a caixa do rádio por cima da porta de serviço. A conferência de encaixe não acusa, porque quem se cruza conta como encostado. Uma varredura nova, `encaixe.crossings` (`--cruzamentos` no gerador), lista todos os pares que se cruzam, para olhar um a um, e achou mais oito casos, que nenhum close mostrava: as pontas dos tanques dentro do peito, uma travessa do quadro por dentro de um bocal, as escoras dos quadris nos tanques, o cabo de força nos berços e numa travessa, um cano nascendo numa cinta, as garrafas de gás no tanque e os faróis enterrados no focinho. Todos corrigidos. Um nono, o cabo de força fazendo um laço no piso, apareceu num close: a conta da curva passava do ponto quando um trecho comprido encontrava um curto.
- 2026-12-23: o repasse de detalhes dos foguetes começa pelo Kestrel 9, que é o que voa no jogo e era o mais liso. As medidas, os encaixes e a pintura não mudaram. **Aprovado pelo dono do projeto no mesmo dia,** depois de ele olhar cada imagem.
  - **Cada detalhe tem função:** respiros do oxigênio, válvulas de alívio do querosene, jatos de manobra no estágio 2, escotilhas, portas de serviço, câmeras, antenas, as ferragens das garras e as cintas que seguram as metades da carenagem.
  - **As placas umbilicais ficam onde a plataforma já encostava:** de frente para os dois mastros da cauda e para os dois braços da torre. Antes, eles chegavam a um casco liso.
  - **Os motores saem de poços na placa térmica.** O Harrier-1 e o de vácuo passaram a ser os da classe média (`SM_Part_M_Q2_Engine`), com computador e cabos. Têm as mesmas medidas.
  - **Por dentro,** à mostra na separação: garrafas de hélio, cone de empuxo e manta no estágio 2, e forração acústica na carenagem.
  - **A saliência máxima continua 10 cm,** e agora vale também para a carenagem, que antes tinha de ser lisa. A verificação da importação aceita isso.
  - **Uma biblioteca nova,** `Tools/Art/rocket_props.py`, com os detalhes rentes ao casco, para os outros foguetes. As peças das naves saem até 15 cm e bateriam na plataforma.
  - **O gerador confere o foguete contra a plataforma inteira,** face por face. A primeira passada achou os aros dos poços entrando nas garras da mesa.
  - **Uma ferramenta nova,** `Tools/Art/varredura.py`, passa a conferência de encaixe e a lista de cruzamentos em qualquer gerador. No Kestrel 9, nada solto. Nos outros foguetes, ela achou milhares de partes soltas (veja o [roadmap](../Roadmap.md#arte--repasse-de-detalhes-nos-foguetes-em-andamento)).
  - **Achado pelo dono do projeto:** os cabos entre os computadores do estágio 2 não chegavam às caixas. Encostavam no piso pelo meio, e por isso passavam na conferência. Agora vão de conector a conector, com uma presilha, e a conferência nova `encaixe.loose_ends` acusa toda ponta de cabo ou cano que não chega a nada.
  - **Os geradores das peças de foguete** mudaram num ponto pequeno, a boca do escape e o coletor da garganta dos motores. Os assets delas só mudam na próxima importação, no repasse das peças.
  - **O foguete do museu,** na administração, ainda é o antigo, até ela ser gerada de novo.
- 2026-12-23: o repasse de detalhes chega ao Albatroz. As formas, as medidas e os movimentos não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **Quase 1.450 partes soltas, e poucas causas:** as telhas pretas eram lâminas sem espessura, a 2,3 cm da manta. Ganharam corpo até encostar. As golas dos motores de vácuo e os corrimãos da escotilha estavam a até 10 cm do lugar.
  - **O 1º estágio, que era um cano liso,** ganhou motores em poços, ferragens nas oito garras, portas e escotilha, respiros, tampas de inspeção, reforços nas juntas, câmeras viradas para baixo e jatos de manobra.
  - **As placas umbilicais** da saia têm um engate de frente para cada mangueira do mastro. As dos braços trocaram os dois tubos lisos por engates.
  - **Defeitos antigos que ninguém tinha visto:** a antena parabólica do nariz estava ao contrário, com o prato para o casco; telhas atravessavam a chapa dos pinos de captura e o friso prateado da borda; as mantas cobriam pedaços do friso amarelo; e a moldura da porta do porão não fechava nos cantos.
  - **A antena parabólica do `ship_props.py`** tinha as nervuras a 6 mm do prato. A correção chega às outras naves quando elas forem geradas de novo.
  - **A plataforma dele não mudou.** A torre, dividida com a de nível 3, o Guará e o Sucuri, tem 618 grupos soltos, que ficam para o repasse das plataformas, as quatro juntas.
- 2026-12-23: o repasse de detalhes chega à Sucuri. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **351 grupos soltos no foguete, e quatro causas:** as manchas da pele pairavam a até 2,6 cm do casco e viraram pintura grossa, de 1 cm, com a borda até ele; os painéis de som da carenagem, a 3,5 cm da parede, viraram uma forração acolchoada; as garrafas de gás do 2º estágio ganharam berço e cano; e as chapas de inspeção viraram portas de verdade.
  - **Peças que se atravessavam:** as longarinas do interestágio furavam as carenagens dos motores de separação. Agora param antes delas, das portas e das garras.
  - **Algumas manchas deram lugar** aos respiros e às tampas dos tanques. As outras estão onde estavam.
  - **O que entrou:** motores em poços, ferragens nas dezoito garras, a placa das mangueiras, escotilhas no interestágio e na carenagem, respiros, jatos de manobra, câmeras viradas para baixo, antenas, a cinta e os fechos da carenagem e os cabos entre os computadores.
  - **As funções que ela divide com o Guará e o Gavião foram corrigidas na origem.** Os assets deles não mudaram: recebem a correção no repasse de cada um.
  - **A plataforma dela não mudou:** os 631 grupos soltos da torre ficam para o repasse das plataformas.
- 2026-12-23: o repasse de detalhes chega ao Guará. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **240 grupos soltos no foguete:** os painéis de som da carenagem, as garrafas de gás dos estágios de cima, as chapas de inspeção e os painéis pintados do adaptador da nave têm as mesmas causas da Sucuri. Os empurradores da separação, só dele, não alcançavam a parede, que no cone fica mais longe embaixo.
  - **Defeitos antigos:** as placas dos braços da torre passavam por cima do conduíte, no 2º e no 3º estágio. Ficaram mais estreitas, e a do 3º tem os engates em coluna. Na torre de escape, o tubo do meio entrava num buraco aberto do motor. E os canos finos furavam por 1 cm a tampa das caixas em que entram no casco, nele e na Sucuri.
  - **Os jatos de manobra do 3º estágio** eram caixas com três bocais, sem sockets. Agora são os da biblioteca, com quatro bocais cada um.
  - **O que entrou:** motores em poços, ferragens nas oito garras, a placa das mangueiras, uma escotilha em cada interestágio e na carenagem, respiros, câmeras, dobradiças e fechos na porta da capa, e os cabos entre os computadores.
  - **Na Sucuri,** um respiro do `CoreLower` ficava em cima de uma solda e andou 4° para o lado. Os anéis de encaixe dos dois ganharam as mesmas divisões da pele: com menos, a borda ficava denteada.
  - **A plataforma dele não mudou:** os 647 grupos soltos da torre ficam para o repasse das plataformas.
- 2026-12-23: o repasse de detalhes chega ao Tucano, nas duas versões. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **274 grupos soltos nas duas versões:** painéis de som da carenagem, garrafas de hélio, o cone de empuxo do 2º estágio, que parava antes do fundo, e o fundo dos sólidos.
  - **O bocal de cada sólido estava 60 cm no ar,** abaixo do fundo do motor. Ganhou a peça que o prende e os suportes dos atuadores.
  - **O motor do núcleo atravessava a placa térmica:** o vão tinha 62 cm de raio, e as bombas chegam a uns 95 cm. Agora tem 1,02 m, e o gerador confere os dois motores contra as peças em que se prendem.
  - **A tubulação de oxigênio** terminava num cotovelo quebrado, furado pelas nervuras do anel. Ganhou curva lisa e uma chapa em cada ponta. As chapas de apoio dos sólidos acompanham a inclinação da saia.
  - **O que entrou:** ferragens para as garras dos sólidos, escotilhas no interestágio e na carenagem, placas de frente para os mastros e os braços da torre, respiros, jatos de manobra, câmeras, a cinta da carenagem e os cabos entre os computadores.
  - **A plataforma e o braço dele não mudaram:** os 150 grupos soltos ficam para o repasse das plataformas, junto com a de nível 2.
- 2026-12-23: o repasse de detalhes chega ao Jaburu. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **174 grupos soltos:** os painéis de som da carenagem, as garrafas de hélio e os empurradores da separação.
  - **Os motores atravessavam a placa térmica,** como no Tucano: as bombas chegam a 50 cm do eixo, e o furo tinha 34 cm. Agora cada um sai de um poço de 51 cm, e o gerador confere os motores contra as peças em que se prendem.
  - **Os dois canos do tanque** acabavam no ar. Entram no casco por uma caixa em cada ponta.
  - **O que entrou:** ferragens nas quatro garras, portas, placas de frente para os mastros e os braços da torre, escotilhas no interestágio e na carenagem, respiros, jatos de manobra no lugar dos furos, câmeras, antenas, a cinta da carenagem e os cabos entre os computadores. As soldas verticais desviam das peças.
  - **A mesma conferência nos foguetes já aprovados** achou cruzamentos escondidos. Na nave do Albatroz, as bombas furavam as golas de manta dos seis motores: no lugar delas há um aro largo e baixo. No Kestrel 9 e no 1º estágio do Albatroz, um cano entrava 1 cm no reforço do gimbal, que ficou mais fino. A Sucuri e o Guará estavam limpos.
  - **A plataforma e os braços dele não mudaram:** os 153 grupos soltos ficam para o repasse das plataformas.
- 2026-12-23: o repasse de detalhes chega ao Gavião. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **90 grupos soltos no foguete:** os painéis de som da carenagem e as garrafas de hélio do 2º estágio.
  - **Os motores do núcleo e dos laterais atravessavam a placa térmica,** como no Tucano e no Jaburu. Cada um sai agora de um poço, e o gerador confere os três modelos contra as peças em que se prendem.
  - **Pontas no ar:** os canos do núcleo e dos laterais acabavam sem entrar em nada, e ganharam uma caixa em cada ponta. A base de cada aleta é reta e o lateral se inclina: o alto dela ficava a 4 cm do casco, e agora entra nele.
  - **O que entrou:** ferragens nas garras dos laterais, placas de frente para os mastros e os braços da torre, engates na caixa de ligações, portas, uma escotilha na carenagem, respiros, jatos de manobra, câmeras, a cinta da carenagem e os cabos entre os computadores.
  - **A placa de cada lateral é rente,** com 1,8 cm: a mangueira do mastro para a 6 cm do casco, e a plataforma não mudou. O ângulo dela (72,5°) é o da mangueira.
  - **A plataforma e o braço dele não mudaram:** os 149 grupos soltos ficam para o repasse das plataformas.
- 2026-12-23: o repasse de detalhes chega ao Colibri. As formas e as cores não mudaram, e das medidas, só a largura com as pernas abertas. **Aprovado pelo dono do projeto no mesmo dia.**
  - **4 grupos soltos no foguete:** as garrafas de hélio do 2º estágio, que ganharam um berço e o cano delas.
  - **Defeitos que a conferência não via:** o teto da saia ficava 5 cm abaixo do lugar e cortava o motor em anel. A casca de cada perna passava por dentro das orelhas da dobradiça, que ficaram 3,6 cm mais afastadas, com um pino que as atravessa. Uma das cinco portas do 2º estágio ficava embaixo do conduíte. E os empurradores da separação estavam a 1 cm da parede, sem suporte.
  - **O pé de cada perna,** achado pelo dono do projeto na revisão: o amortecedor só encostava de raspão na borda dele. Ganhou um tornozelo, com uma esfera presa num colar parafusado, e o pé andou 9 cm para receber a haste reta. A largura com as pernas abertas foi de 7,9 para 7,7 m, e a altura do pouso é a mesma.
  - **As peças da biblioteca entram em escala menor,** de 0,42 a 0,7: elas foram feitas para corpos de 3 m ou mais, e este tem de 1,1 a 2,3 m.
  - **O que entrou:** uma placa curva de frente para as mangueiras do mastro, os engates na ligação com a mesa, chapas rentes onde as garras apertam (elas ficam a 1 cm do casco), trincos para as pernas dobradas, dois radares de pouso, câmeras, respiros, jatos de manobra, uma escotilha e a forração na carenagem.
  - **Para o repasse das plataformas:** além dos 107 grupos soltos da plataforma e dos 14 do resto, as mangueiras do mastro de nível 1 aparecem por fora da caixa em que terminam.
- 2026-12-23: o repasse de detalhes chega ao Quero-quero e à Sonda. As formas, as medidas e as cores não mudaram, menos a treliça da Sonda. **Aprovado pelo dono do projeto no mesmo dia.**
  - **8 grupos soltos no foguete:** os quatro tanques e as quatro garrafas do 3º estágio, que ganharam berços no piso e canos até a coluna do motor.
  - **A treliça da Sonda tinha quatro faces, e as barras passavam por dentro dos três tanques:** o meio de cada face ficava a 36 cm do eixo, e os tanques têm 44 cm de raio. Agora tem oito faces, com quatro tubos finos a mais. Os canos e os fios, que também entravam nos tanques ou acabavam no ar, passam por fora e chegam à coluna do motor. O gerador confere os três tanques.
  - **No 1º estágio, os canos furavam os tanques redondos,** porque entre eles e o forro sobram 2,7 cm: viraram dutos achatados. Os anéis de luz têm um vão para eles.
  - **O 2º motor não se prendia em nada.** Ganhou uma cruz de seis vigas. No 1º, os canos do motor cruzavam a cruz dele, que girou 30°.
  - **O que entrou:** um conduíte por fora, entre as janelas e as aletas, as placas das mangueiras do mastro, ferragens de frente para as garras da mesa, portas, respiros, válvulas de alívio, jatos de manobra, câmeras, empurradores da separação, e a escotilha, os fechos e a forração da carenagem. A Sonda ganhou a tampa do paraquedas, uma câmera e tornozelos nos pés.
  - **`rocket_props.mini`** põe as peças da biblioteca em escala menor. Nasceu no Colibri e agora serve aos dois.
  - **A plataforma e o mastro dele não mudaram:** os 109 grupos soltos ficam para o repasse das plataformas.
- 2026-12-23: o repasse de detalhes chega às peças de foguete, nas três classes e nas quatro qualidades. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **69 grupos soltos:** 8 nas pequenas, 16 nas médias e 45 nas pesadas. Eram as travas da carenagem, nos cones, as garrafas de hélio e os cabos dos computadores.
  - **Os motores do 1º estágio atravessavam a placa térmica,** que era fechada, em todas as doze qualidades. Cada um sai agora de um poço do tamanho da bomba dele, e o gerador confere os motores contra o `Mount`, o `MountVac` e o `Interstage`.
  - **No adaptador da classe média,** o fundo de dentro furava o cone e aparecia por fora como um anel preto. Ficou mais raso.
  - **Portas:** no `Mount` das classes pequena e pesada e no `Avionics`, uma ficava embaixo do conduíte. Os tubos de enchimento do fundo do `Mount` caíam dentro dos poços e viraram uma placa no lado −X.
  - **O casco rebitado da Q1 ganhou recortes:** as longarinas param em volta de cada porta. No carbono da Q3, cada peça assenta numa base por cima das fitas.
  - **O que entrou:** ferragens para as garras da plataforma (menos na classe pequena, onde só cabem 2 cm de saliência), escotilha e câmeras no interestágio, respiros, válvulas de alívio e tampas de inspeção nos tanques, jatos de manobra, antenas, o computador e os cabos de cada motor, e a cinta, os fechos, a escotilha e a forração da carenagem.
  - **`G.engine`, `G.joint` e `G.skin` são de quase todos os foguetes:** nenhum deles muda. As opções novas só valem quando pedidas.
- 2026-12-23: o repasse de detalhes chega ao Carcará, nas duas versões, e termina nos foguetes. As formas, as medidas e as cores não mudaram. **Aprovado pelo dono do projeto no mesmo dia.**
  - **16 grupos soltos, 8 em cada versão:** os três bocais não se prendiam no motor e ganharam uma flange aparafusada. No 4º estágio, o motor e os quatro tanques flutuavam: agora há uma coluna até o piso, berços e canos.
  - **Os atuadores dos bocais** acabavam no ar em cima e encostavam de raspão embaixo. Ganharam um suporte em cada ponta.
  - **O conduíte** parava no fim de cada motor. Agora passa também pelas saias, e as longarinas dão lugar a ele. As chapas onde a mesa segura atravessavam a parede de dentro e ficaram só por fora.
  - **O que entrou,** dentro dos 2 cm de saliência: portas nos motores e nas saias, antenas, câmeras viradas para as aletas, jatos de quatro bocais no lugar dos pares de furos, garrafas de gás, os cabos dos computadores, e a cinta, os fechos, a escotilha e a forração da carenagem.
  - **O gerador confere** cada bocal dentro da saia, além do encaixe, da mesa e do mastro. O colar do mastro não mudou.
  - **O mastro da plataforma de nível 1,** achado pelo dono do projeto na revisão do colar: os anéis das garras tinham as pontas ocas, os braços delas acabavam ao lado das colunas, atravessando a mangueira grossa, e os pistões não se prendiam em nada. Os braços saem agora das colunas, por fora das mangueiras, os pistões têm um suporte no piso e um olhal nos anéis, e cada ponta tem uma ponteira.
  - **No mesmo mastro:** a mangueira grossa era maior que a caixa em que termina, todas começavam no ar, no pé, e a lâmpada de cima estava solta. O conserto vale para `SM_LaunchPad_N1_Mast`, `SM_LaunchPad_Colibri_Mast` e `SM_LaunchPad_QueroQuero_Mast`, que usam a mesma função, e os geradores deles passam a conferir o encaixe do mastro. As mesas e os pátios continuam para o repasse das plataformas.
- 2026-12-23: começa o repasse das plataformas, pela de **nível 1**, com as cópias do Colibri e do Quero-quero e a área de pouso. As medidas, os limites e os sockets não mudaram; a forma, só na sala de instrumentos e na escada da carreta. **Aprovado pelo dono do projeto.**
  - **107 grupos soltos em cada plataforma e 12 na área de pouso,** quase todos em objetos usados por outros prédios, corrigidos na origem: o caminhão-tanque (eixos, pés, estepe, para-lamas, escada e lanternas), os refletores, as torres de luz, os tanques em armação, as barreiras, a empilhadeira e a plataforma elevatória.
  - **A escada da carreta,** achada pelo dono do projeto na revisão: era reta e entrava na calota do tanque. Agora acompanha a curva a 10 cm dela, com pés, do teto do gabinete à passarela.
  - **O contêiner foi refeito,** a pedido do dono do projeto: a janela era um bloco preto colado na parede, e a porta, uma tábua por fora dela. `container_props.py` tem agora a chapa corrugada, as portas de carga com as barras de trava, a janela de correr recuada, com persiana, a porta dentro do marco, a escadinha de grade, o quadro elétrico, o ar-condicionado e as grelhas. O tamanho é o mesmo. A casca nova chega aos outros prédios com contêineres no repasse de cada um.
  - **387 pontas abertas,** a maioria nas gaiolas dos tanques de água. O anel de água da mesa é agora uma peça fechada.
  - **Achados nos closes:** a mangueira de gás atravessava os cilindros, as mangueiras espirais do caminhão e o cabo das torres de luz saíam em zigue-zague, e o cabo das câmeras acabava no ar. Os cilindros ganharam o fundo do cesto e a ligação com o coletor.
  - **A conferência de encaixe** (`encaixe.py`) às vezes acusava uma parte presa: olhava uma amostra dos vértices numa ordem que mudava a cada execução. Agora a ordem é fixa, e todo grupo é conferido por inteiro antes de ser acusado. O limite continua em 2 cm.
  - **Os geradores conferem** o encaixe e as pontas da plataforma, do mastro e da área de pouso, e param se algo ficar solto.
  - **Os outros prédios que usam esses objetos** ainda não foram importados de novo: recebem o conserto no repasse de cada um.
- 2026-12-24: repasse da plataforma de **nível 2**, com as cópias do Tucano, do Gavião e do Jaburu. As medidas, os limites e os sockets não mudaram. **Aprovado pelo dono do projeto.**
  - **Os 149 a 153 grupos soltos de cada plataforma** estão corrigidos, e também as pontas abertas de cabos e canos. Parte saiu com os objetos consertados no nível 1. O resto eram luminárias, corrimãos, leitos de cabos, o coletor de água da vala, a plataforma da esfera e o vaporizador.
  - **A torre:** a cabine do elevador atravessava os pisos cheios, que ganharam a abertura do poço, a tela e uma porta por andar. Os guarda-corpos estavam enterrados nas diagonais, e as diagonais fechavam a saída da escada. A escada ficou 70 cm mais longe da torre, sobre uma laje própria, com uma passarela até o meio da face sul em cada nível, menos no que o painel da empresa tapa.
  - **As linhas de propelente** passavam por dentro das vigas, dos guarda-corpos e dos leitos de cabos. Sobem agora em x = −11,1 m, com uma braçadeira por piso, e chegam à caixa da dobradiça de cada braço.
  - **A tubulação,** achada pelo dono do projeto na revisão: os canos se encontravam em quina ou numa bola. `pad_props.py` tem agora `bend_pipe` (um tubo só, com curvas e flanges), `joint` (o par de flanges) e `line_valve` (a válvula na linha).
  - **A esfera de oxigênio:** a escada começava a 3,4 m do chão, os tirantes acabavam ao lado das pernas, a saída atravessava uma delas, e o vaporizador não se ligava a nada. As pernas giraram meio passo (22,5°). A escada e a plataforma do topo valem também para a esfera de hidrogênio do Tucano.
  - **A casa elétrica foi refeita,** a pedido do dono do projeto: era uma caixa com uma tampa. `ehouse_props.py` tem a casa de 12 × 7,5 m sobre vigas de aço, com telhado de duas águas, calhas, porta dupla, porta de serviço e a passagem dos cabos, e o transformador, com a bacia do óleo e o muro corta-fogo.
  - **A mesa:** o guarda-corpo passava na frente da escada, que atravessava a mureta da vala. A escada foi para y = 6,8 m, e o guarda-corpo agora também fecha o lado da torre.
  - **No teto,** o para-raios atravessava a casa de máquinas do elevador e foi para o canto noroeste. As luzes de obstáculo têm base e grade, e os projetores, braços.
  - **Os abrigos das câmeras,** que este contrato pede, faltavam na `SM_LaunchPad` e na do Jaburu, e voltaram.
  - **Os geradores conferem** o encaixe e as pontas das quatro plataformas e dos braços, e param se algo ficar solto.
  - **Em objetos usados por outros prédios:** a escada em zigue-zague ganhou pés no corrimão, a de marinheiro, as pontas fechadas, e o furgão, os eixos e as travessas do assoalho. Os assets desses prédios recebem o conserto no repasse de cada um.
  - **Para o repasse do nível 3:** a escada das esferas ficou mais larga e precisa ser conferida no pátio dele, e os canos ainda têm bolas nas quinas. A fuligem da vala (`scorch`), comum aos três níveis, é uma mancha recortada em pontas, que no jogo parece uma sombra quebrada: precisa de uma borda esfumada.
  - **Triângulos:** a `SM_LaunchPad` tem cerca de 208 mil. O desempenho no jogo ainda não foi medido, e fica para a medição do fim do repasse.
- 2026-12-24: repasse da plataforma de **nível 3**, com as cópias do Guará, do Sucuri e do Albatroz. As medidas, os limites e os sockets não mudaram. **Aprovado pelo dono do projeto,** com um conserto pedido nas mangueiras dos braços. Com ela, o repasse das plataformas termina.
  - **534 grupos soltos na de nível 3, e de 618 a 647 nas cópias,** corrigidos, e também as pontas abertas. A maioria eram as placas das cascas, a 10 cm do fundo, e as placas solares, sem estrutura.
  - **Os acessos da torre:** os elevadores paravam a 85 cm dos pisos, e ganharam uma ponte e uma porta por andar. Entre dois pisos da torre há agora o piso da tripulação, na altura da passarela, com o caminho até as cestas de fuga; no Guará, ele coincide com um piso comum. A plataforma das cestas entrava na casca e saiu dela.
  - **As linhas dos braços** acabavam no ar. Sobem em três planos, para nenhuma atravessar a outra, e chegam a uma chapa fixa, de onde saem as mangueiras. As mangueiras saíam tortas dos encaixes, achado do dono do projeto na revisão.
  - **As casas de válvulas e de energia foram refeitas:** eram caixas com vidro e porta colados. `pavilion_props.py` tem a fachada de placas com vãos de verdade, o vidro recuado, a porta de correr, a passagem de cano, a cobertura solar com estrutura, a unidade de ar e o gabinete de baterias.
  - **A ponte de tubos** começava cortada no ar e furava o telhado da casa de válvulas. **Para a colocação de prédios:** ela não espera mais tubos vindos do depósito pelo alto. O `Pipe_Out` do depósito continua a 7,15 m, e o trecho que um dia ligar os dois precisa descer ao chão no caminho.
  - **As quatro adutoras** se atravessavam nas duas curvas, porque a ordem delas estava trocada. Entram agora na mesa, e não por baixo dela.
  - **A mesa** não tinha a chapa dos quatro cantos, e ganhou guarda-corpo a leste, aberto na escada e no caminho do eretor.
  - **A fuligem da vala** usa três slots novos, `SootLight`, `Soot` e `SootHeavy`, com as instâncias `MI_VehicleSootLight`, `MI_VehicleSoot` e `MI_VehicleSootHeavy`. Vale para os três níveis: por isso todas as plataformas com vala foram importadas de novo.
  - **Em objetos usados por outros prédios:** as placas solares ficaram finas, sem vão entre a placa e o fundo, e aceitam uma estrutura (`deck`); a bomba ganhou pés, e a gaiola da escada de marinheiro nasce nos montantes. Os assets desses prédios recebem o conserto no repasse de cada um.
  - **Os geradores conferem** o encaixe e as pontas das quatro plataformas e das peças móveis, e param se algo ficar solto.
  - **Triângulos:** a `SM_LaunchPad_N3` tem cerca de 400 mil. O desempenho no jogo ainda não foi medido.
- 2026-12-24: segunda passada nas **dez naves**: zero partes soltas, zero pontas no ar e closes revistos com zoom. As medidas, os limites e os sockets que já existiam não mudaram, com uma exceção: o socket `Chute` da Arraia desceu 5 cm, para o eixo do tubo. **Aprovado pelo dono do projeto,** que achou nas imagens boa parte dos defeitos.
  - **Caranguejeira:** os motores de pouso ficavam 13 cm abaixo do suporte, no ar, e ganharam naceles, com placa de empuxo, gimbal, escoras e canos. Nas canelas, o tubo azul virou uma garrafa de nitrogênio com o cano até o amortecedor, e o cabo vai do joelho ao tornozelo.
  - **Quero-quero Lunar:** o piso de ripas soltas virou oito painéis de grade. O motor estava 4 cm abaixo do suporte.
  - **Arraia:** a cauda tem uma carenagem só, no lugar das naceles soltas. As portas do trem principal estavam a 17 cm do corpo, e ganharam bordas e dobradiças. O paraquedas agora abre em etapas, com três peças novas (veja a seção dela).
  - **Tamanduá:** o quadro tem nós parafusados nos cantos, e os motores de pouso saem de placas de empuxo entre as travessas. Os suportes da mangueira estavam fora das braçadeiras.
  - **Saúva:** o motor usava a cabeça da classe maior, com o bocal esmagado. A altura da saída não mudou. As células das placas acompanham a folha, as trancas dos contêineres têm guias, e as antenas não atravessam mais as janelas.
  - **Capivara, Jacaré-açu e Teiú:** as vigas da placa dos motores vão de parede a parede. **Jabuti:** as antenas estavam enterradas no casco. **Tatu:** o mastro da antena chega ao casco.
  - **Conferências novas:** `encaixe.apart` monta a nave e acusa a peça que não encosta em nenhuma outra: as outras olham cada peça sozinha, e um motor pendurado passava. Os dez geradores param com ela. `Tools/Art/pontas.py` lista os tubos tampados que terminam no ar. Ele não para o gerador, porque pinos e eixos também aparecem.
  - **Em `ship_props.py`,** `gimbal_mount` prende um motor pequeno pelo topo, com os canos até as bombas: use-o em toda nave nova. O motor é uma peça separada, e sem ele fica no ar.
  - **O material novo,** `M_ParachuteCloth`, com quatro instâncias `MI_VehicleChute*`, é o único das naves que muda a forma da malha. Foi testado dentro da Unreal, com seis poses lado a lado e o meio aberto em movimento. A sequência no pouso fica para o passo do código.
- 2026-12-25: **a bancada de teste refeita, e as peças comuns que ela trouxe.** Medidas, lugares e sockets são os de antes; só um poste do nível 1 mudou de lugar, de x = 28 para 24,5 m, porque ficava no meio da pista do nível 2.
  - **Bancada:** os três níveis saem limpos da conferência (eram 9, 68 e 148 grupos soltos). O nível 1 tem 195 mil triângulos, o 2, 491 mil, e o 3, 1,35 milhão: **o peso no jogo ainda não foi medido**.
  - **Motores:** no gerador das peças de foguete, o duto do gerador de gás saía fora do centro e acabava na quina da bomba, e o de combustível entrava torto. Mudaram os motores do Kestrel 9, do Tucano, do Gavião, do Jaburu, do Guará, do Sucuri, do Albatroz e das peças das três classes. As medidas não mudaram.
  - **Peças novas para usar em tudo:** `skid_props.py` (a mangueira só se liga a uma boca com posição e direção; a motobomba; o canhão de incêndio) e `stairs_props.py` (o acesso aos tanques, com patamar e o corrimão numa linha só). As plataformas de nível 1, 2 e 3, as cópias delas e a área de pouso já usam.
  - **Fachadas de placas** (`pavilion_props.py`): o fundo escuro ficava no mesmo plano das placas da fachada vizinha e riscava as quinas de preto. A plataforma de nível 3 foi corrigida junto.
  - **Conferências novas:** `Tools/Art/atravessa.py` corre um raio pelo eixo de cada cano e lista as partes que ele fura; `pontas.py` passou a aceitar os prédios.
  - **Montagem mais rápida:** `artlib.Part.transformed` não reindexa mais a malha inteira a cada tubo. O nível 3 caiu de 119 s para 5 s, com a malha idêntica.
- 2026-12-25: **os jardins refeitos: plantas de verdade, em cópias.** A grama de pontas espetadas, as árvores de copa em bola e as cercas de bloco saíram dos dez geradores que as usavam.
  - **Oito tipos de planta novos,** no bioma `Jardim` (veja [Jardins dos prédios](#jardins-dos-prédios)). A copa cresce por colonização do espaço: os galhos avançam até os pontos de luz, e não há duas iguais.
  - **As plantas saíram da malha dos prédios** e viraram posições em `Data/Gardens/`. São 23 construções e módulos com jardim. O que os outros sistemas usam (medidas, sockets, slots) não mudou.
  - **Defeitos achados no caminho:** árvores e arbustos nasciam direto do concreto, e agora têm canteiro de terra com meio-fio; os vasos não tinham terra; e o meio-fio de fora fechava a passagem dos caminhos. Os gramados ganharam meio-fio também nas curvas, e os telhados verdes e a arquibancada receberam a mesma grama.
  - **Nas ferramentas:** `--shots=` e `--rascunho` valem agora para todas as construções, e o `import.sh` aceita `--only jardim`.
  - **Visto no jogo,** com as plantas espalhadas pelo mapa por um `biomas.txt` temporário: as cores e as sombras saem certas. Não é medida de desempenho.
  - **Importação mais rápida:** os materiais de uma malha são aplicados de uma vez. Antes, cada um remontava a malha inteira, e um prédio levava até três minutos e meio. No modo `--only`, os materiais próprios das plantas não eram salvos, e agora são.
