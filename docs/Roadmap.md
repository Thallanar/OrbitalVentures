# Roadmap do Orbital Ventures

Este documento conta, em ordem, como o jogo está sendo construído: o que cada etapa entrega, por que ela vem naquele momento, a ideia por trás dela em palavras simples e como sabemos que ela funciona. Ele serve para retomar o trabalho a qualquer momento e para apresentar o projeto a quem não o conhece.

O design completo do jogo (pilares, economia, campanha, arte) está no [documento de design](GDD/index.html). As regras para os modelos 3D estão no [contrato de modelagem](Arte/ContratoDeModelagem.md).

## O jogo em uma frase

Você dirige uma empresa espacial: constrói a base, projeta foguetes e disputa contratos e marcos históricos com concorrentes. Os voos seguem uma simulação orbital fiel, com a Terra em escala real (1:1). O jogo é feito na Unreal Engine 5, com a lógica em C++.

A base pode ficar em qualquer lugar da Terra, escolhido no começo da partida, como em Surviving Mars: a latitude, o mar na direção dos lançamentos, o clima e o terreno definem a dificuldade. Há também sítios prontos, nos centros de lançamento reais. **Alcântara, que aparece em quase tudo abaixo, é o sítio de referência:** é onde cada peça do jogo (o voo, o terreno, o mar, a vegetação) está sendo construída e testada, de um jeito que sirva para outros sítios depois.

## Visão geral

| Marco | O que entrega | Situação |
|---|---|---|
| **M0** | Estrutura do projeto | ✅ concluído |
| **M1** | Núcleo orbital: a física de órbitas, testada fora do motor | ✅ concluído |
| **M2** | Primeiro satélite em órbita baixa, voando dentro do jogo | ✅ concluído |
| **M2.5** | Prova técnica: desempenho do voo e a vista da base sobre a Terra 1:1 | a seguir |
| **M2.6** | Falhas visíveis: explosão, motor apagando e segurança de voo | a fazer |
| **M3** | Editor de foguetes | a fazer |
| **M4** | Base RTS e economia | a fazer |
| **M5** | Pesquisa e desenvolvimento e campanha inicial | a fazer |
| **M6+** | Lua, Marte, concorrência e, por último, multiplayer | a fazer |

## Como o trabalho é feito

Três regras atravessam todos os marcos. Elas explicam boa parte das escolhas abaixo.

1. **A simulação vem antes da imagem.** A física (`OrbitalCore` e `VehicleSim`) é C++ puro e compila sem a Unreal. Ela é testada no terminal, onde um teste roda em milissegundos. A Unreal só desenha o que a simulação calcula, e o voo dentro do jogo precisa produzir exatamente os mesmos eventos, nos mesmos instantes, que o voo no terminal.
2. **Os dados mandam e o modelo obedece.** As medidas de um foguete estão nos dados do simulador. O modelo 3D é gerado por script a partir delas e só é aceito se uma verificação automática confirmar que as medidas batem. Veja o [contrato de modelagem](Arte/ContratoDeModelagem.md).
3. **Cada passo visível tem prova visual.** O jogo tira capturas de tela sozinho, sem abrir janela, em instantes escolhidos do voo (`-ScreenshotAt`). As melhores ficam em [`docs/img/`](img/) e aparecem neste documento.

---

## M0 · Estrutura do projeto ✅

**Entregou:** o projeto da Unreal Engine 5.8 com dez módulos C++, a configuração de renderização (Lumen, sombras virtuais, Vulkan) e o Git LFS para os arquivos binários.

**Por que dez módulos desde o início:** cada sistema do jogo (órbitas, veículos, base, empresa, missões, interface, salvamento) fica num módulo próprio, com dependências explícitas. Assim, a física não pode depender da interface por acidente, e partes como o `OrbitalCore` continuam compilando fora da Unreal.

## M1 · Núcleo orbital ✅

**Entregou:** a matemática das órbitas, no módulo `OrbitalCore`.

| Peça | O que é, em palavras simples |
|---|---|
| Elementos orbitais | Os seis números que descrevem uma órbita: tamanho, formato, inclinação e orientação, e onde o objeto está nela. |
| Propagação analítica | Calcular onde o satélite estará daqui a um tempo qualquer de uma vez só, sem simular passo a passo. Serve para acelerar o tempo sem custo. |
| Integradores (RK4 e Verlet) | Simular passo a passo quando há forças além da gravidade, como empuxo e arrasto. São dois métodos numéricos com compromissos diferentes entre precisão e estabilidade. |
| Achatamento da Terra (J2) | A Terra é mais larga no equador. Esse excesso de massa faz o plano das órbitas girar lentamente, e o jogo reproduz isso. |
| Atmosfera padrão de 1976 | A tabela de pressão, temperatura e densidade do ar por altitude, usada no arrasto e no empuxo dos motores. |
| Terra elipsoidal (WGS84) | A forma oficial da Terra usada pelo GPS. Numa Terra esférica, o erro de altitude chegaria a 5 km no Cabo Canaveral e a 21 km nos polos. |

**Como sabemos que funciona:** testes automatizados contra valores publicados, compilados com gcc e clang (`Tools/SimTests`). Hoje são 56 testes, contando os do M2.

## M2 · Primeiro satélite em órbita baixa ✅

**Objetivo:** lançar o foguete Kestrel 9 de Alcântara, no Maranhão, levar o satélite Mirante-1 a uma órbita de 200 km e assistir a tudo dentro do jogo. É no M2 que a escala 1:1 é provada na prática: um foguete de 67 m sobre uma Terra de 12.700 km de diâmetro, sem tremer nem perder precisão.

**Por que Alcântara:** é perto do equador (2,3° S). Ali a rotação da Terra dá mais velocidade ao foguete, e o sítio alcança órbitas de baixa inclinação que o Cabo Canaveral não alcança. Um teste confirma uma órbita de 5° a partir de Alcântara.

### Passo 1 · Simulador de voo ✅

O módulo `VehicleSim` voa o foguete do chão até a órbita. Ele reproduz:

- empuxo que muda com a pressão do ar;
- estágios que se separam;
- arrasto;
- giro gravitacional, em que o foguete se inclina aos poucos e deixa a gravidade curvar a trajetória;
- guiagem em malha fechada, que corrige o rumo até a inserção em órbita;
- perda de motor e limite estrutural.

O tempo avança em passos fixos. Acelerar o tempo executa mais passos por quadro e não muda o resultado.

O `LaunchSim` mostra o voo inteiro pela telemetria, no terminal:

```bash
./Tools/SimTests/build/LaunchSim                         # voo nominal de Alcântara
./Tools/SimTests/build/LaunchSim --engine-out 60:1:1     # perde um motor em T+60 s
```

### Passo 2 · Ponte com a Unreal ✅

Um subsystem da Unreal avança a simulação a cada quadro e converte a posição do foguete para o mundo do jogo. A origem desse mundo fica na plataforma de Alcântara, com os eixos leste, norte e cima.

**Como sabemos que funciona:** com o tempo acelerado 50 vezes, o voo dentro da Unreal produz os mesmos 9 eventos, nos mesmos instantes, que o `LaunchSim`: decolagem, início do giro, Max-Q, corte e separação do 1º estágio, ignição do 2º, ejeção da carenagem e inserção em órbita. O resultado é o mesmo: `OrbitAchieved apo=205.5 peri=199.7` desde que o sítio ganhou a altura real do terreno, no passo 6. Essa comparação é repetida a cada mudança.

### Passo 3 · Consoles de telemetria ✅

Os painéis de voo, propulsão, trajetória e eventos ficam por cima da imagem, com o relógio da missão. Cada leitura tem uma cor:

- **verde:** nominal;
- **âmbar:** atenção, como a pressão dinâmica a 80% do limite da estrutura;
- **vermelho:** falha.

A regra fica no `VehicleSim` e é testada fora do motor: um voo nominal nunca sai do verde, a perda de motor acende âmbar e a falha estrutural acende vermelho.

### Passo 4 · Kestrel 9 e Mirante-1 ✅

Os modelos 3D são gerados no Blender por script, a partir de um único arquivo de medidas. Depois são importados na Unreal com uma verificação que falha se qualquer medida não bater com os dados do simulador.

![As peças do Kestrel 9: o foguete montado, o 1º estágio com os nove motores, o 2º estágio com o motor de vácuo e as duas metades da carenagem](img/foguetes/kestrel9/m2-kestrel9-pecas.jpg)

*O Kestrel 9 montado e as peças separadas: 1º estágio com nove motores Harrier-1, 2º estágio com o Harrier-1 Vac e as duas metades da carenagem.*

![O satélite Mirante-1 com as asas abertas e, ao lado, recolhido dentro da carenagem](img/satelites/mirante1/m2-mirante1.jpg)

*O Mirante-1 com as asas solares abertas e, ao lado, recolhido dentro da carenagem do Kestrel 9.*

A verificação já pegou dois erros antes de eles chegarem ao jogo: a Unreal espelha um eixo do formato FBX, e os pontos de encaixe dos motores (sockets) chegavam com escala 100. Os dois foram corrigidos na origem, e as decisões estão no [Registro do contrato](Arte/ContratoDeModelagem.md#registro).

### Passo 5 · A Terra com Cesium, em Alcântara ✅

O plugin **Cesium for Unreal** traz o relevo do mundo inteiro e imagens de satélite, carregados em pedaços (tiles) conforme a câmera se aproxima. O mundo do Cesium tem a mesma origem e os mesmos eixos que a ponte do passo 2, então o foguete simulado e o terreno desenhado ficam no mesmo lugar.

![O Kestrel 9 na plataforma em Alcântara, com o relevo e o mar ao fundo, e os consoles de telemetria em T+0](img/jogo/voo/m2-cesium-alcantara-T0.jpg)

*T+0: o Kestrel 9 na plataforma, com o terreno real de Alcântara e o mar ao fundo.*

![O foguete subindo no céu azul em T+65 s, perto do Max-Q, com os nove motores acesos](img/jogo/voo/m2-voo-T65.jpg)

*T+65 s: a 12,7 km, a Mach 1,8, perto do Max-Q (pressão dinâmica máxima, 42 kPa).*

![A curvatura da Terra e a atmosfera vistas de 114 km, com o 2º estágio em voo](img/jogo/voo/m2-voo-T172.jpg)

*T+172 s: a 114 km, depois da separação e da ejeção da carenagem, com a curvatura da Terra e a atmosfera.*

**Detalhes que valem explicar:**

- **O token:** o Cesium precisa de um token do Cesium ion em `Tools/local.env`, um arquivo que não vai para o git. Sem o token, o jogo usa um chão plano, e o voo é idêntico.
- **A altura do terreno:** o terreno medido na plataforma está 16 m acima do elipsoide, e o sítio nos dados estava a 0 m. Com isso, o foguete começava enterrado 16 m no chão. O passo 6 corrigiu: o sítio agora tem 16 m nos dados.
- **Prova:** as capturas acima saíram de uma única execução sem janela. O jogo espera o terreno carregar e só então lança, para que cada captura saia no instante pedido.

### Arte · A plataforma de lançamento ✅ modelo pronto

Até aqui, o Kestrel 9 ficava de pé direto sobre o terreno. A plataforma é o primeiro asset de cenário. Ela tem a mesa de lançamento com as garras, o fosso e a vala de chamas, a torre umbilical com dois braços que chegam até o foguete, quatro mastros de para-raios e os tanques de propelente. Ela vem agora porque o passo 6 precisa de lugares fixos para as câmeras e de um ponto onde o jato bate no chão.

![O Kestrel 9 na plataforma: a torre umbilical com os dois braços, a mesa sobre o fosso, a vala de chamas para leste, os mastros de para-raios e os tanques de propelente](img/base/plataforma/m2-plataforma.jpg)

*O Kestrel 9 na mesa de lançamento, numa renderização de revisão do Blender. A torre fica a oeste, e a vala leva o jato para leste.*

**A ideia, em palavras simples:** a plataforma é desenhada em volta do foguete, e não o contrário. As medidas saem do mesmo arquivo do Kestrel 9: a altura da placa térmica onde as garras seguram, o raio do anel de motores que define o furo da mesa, e o lado do conduíte, que decide de que lado fica a torre. Se o foguete mudar, a plataforma é gerada de novo.

**Como sabemos que funciona:** o gerador confere, vértice a vértice, que nada da plataforma nem dos braços entra no foguete. O ponto mais próximo é a placa umbilical, a 5 cm do conduíte. A importação na Unreal confere a base, o pivô e cada ponto de encaixe: o foguete, os braços, o ponto onde o jato bate, a saída da vala e quatro câmeras. Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#plataforma-de-lançamento).

**No código:** a plataforma entrou no jogo depois do passo 6. Veja [A plataforma no jogo](#a-plataforma-no-jogo-).

### Passo 6 · Câmeras, pluma e separação de estágios ✅

O voo ganha o que se espera de uma transmissão de lançamento: câmeras que acompanham, o fogo dos motores e as peças que se soltam.

**Três câmeras e um diretor automático.**

- **Solo:** fica parada e fecha o zoom conforme o foguete sobe, como as câmeras de rastreio de um centro de lançamento. Desde a correção do tombo, são duas: uma a 1 km a sudoeste, que enquadra a plataforma até T+8, e uma de rastreio a 2 km a sul-sudoeste, quase de lado para a trajetória. Na primeira versão, a câmera ficava a 350 m e, olhando de baixo, fazia o foguete parecer muito mais inclinado do que estava.
- **Perseguição:** acompanha o foguete de lado, a 200 m.
- **Bordo:** fica no casco do 2º estágio, olhando para trás, como as câmeras dos lançadores reais.

No automático, o jogo mostra o solo nos primeiros 20 s, a câmera de bordo desde o corte dos motores do 1º estágio até 16 s depois da separação, e a perseguição no resto. A tecla **C** alterna as câmeras, e o comando `ov.Camera` escolhe uma.

![O Kestrel 9 decolando, visto da câmera no solo, com o mar de Alcântara ao fundo](img/jogo/voo/m2-passo6-solo-T1.jpg)

*T+0: a câmera no solo na decolagem, com a pluma dos nove motores começando.*

**A pluma muda com a altitude.** Cada motor tem duas camadas: um núcleo brilhante e um envelope mais tênue. Perto do chão, a pressão do ar segura o gás, e a pluma é estreita. Conforme o ar rarefaz, o gás se expande e a pluma se abre. A pressão vem da mesma atmosfera padrão que o simulador usa no empuxo. Cada pluma se prende ao ponto `Exhaust` do modelo do motor, e só os motores acesos na simulação brilham. Numa falha, o motor apagado fica escuro.

![O Kestrel 9 em T+61 s, perto do Max-Q, visto de lado pela câmera de perseguição, com a pluma dos nove motores](img/jogo/voo/m2-passo6-pluma-T61.jpg)

*T+61 s: perto do Max-Q, a 11 km e Mach 1,6, com a pluma já mais longa que na decolagem.*

**As peças soltas caem de verdade.** Quando o 1º estágio se separa, ou quando a carenagem é ejetada, a peça vira um corpo próprio na simulação. Ela parte com a velocidade do foguete mais um empurrão (molas na separação, as metades da carenagem para os lados) e passa a seguir só a gravidade da Terra, calculada no mesmo referencial e com a mesma física do voo. Um teste garante que o resultado não depende de como os quadros dividem o tempo, como já valia para o voo.

![A câmera de bordo depois da separação: o bocal do motor de vácuo aceso e o 1º estágio ficando para trás](img/jogo/voo/m2-passo6-bordo-T158.jpg)

*T+158 s: a câmera de bordo mostra o bocal do motor de vácuo aceso e o 1º estágio ficando para trás, com a Terra à esquerda.*

![As duas metades da carenagem se abrindo como pétalas, com o Mirante-1 exposto no topo do 2º estágio](img/jogo/voo/m2-passo6-carenagem-T171.jpg)

*T+171 s: a carenagem se abre em duas metades, e o Mirante-1 aparece no topo do 2º estágio.*

**Em vídeo:** [a decolagem, de T+0 a T+20](video/m2-passo6-decolagem.mp4), na câmera do solo, e [a separação, de T+150 a T+175](video/m2-passo6-separacao.mp4). Esta mostra a perseguição até o corte, a câmera de bordo com o 1º estágio ficando para trás e a carenagem se abrindo. Os vídeos são gravados pelo próprio jogo, sem janela, um quadro a cada 1/30 s de voo (`Tools/record_clip.sh`). Como o tempo do voo só avança quando o quadro anterior foi gravado, o vídeo sai em velocidade real mesmo com a GPU desenhando devagar.

**Defeitos que o passo 6 encontrou e corrigiu:**

- **Foguete enterrado:** o foguete começava 16 m abaixo do chão (veja o passo 5).
- **Câmera atrasada:** a simulação avançava depois de o foguete e as câmeras se moverem no quadro. A 3 km/s com o tempo acelerado, a câmera de bordo ficava 500 m atrás do foguete. Agora a simulação avança no começo do quadro, e o foguete e as câmeras se movem no mesmo instante.
- **Pluma invisível:** a Unreal só desenha um objeto depois de preparar o shader dele. Uma pluma escondida até a ignição nunca ficava pronta. Agora ela existe desde o início, com brilho zero.

**Pendências que ficaram registradas:**

- **Atitude instantânea:** na ignição do 2º estágio, a guiagem virava o foguete cerca de 40° de uma vez, e na câmera de bordo o 1º estágio pulava para fora do quadro. Corrigido depois do passo 7a (veja [O foguete gira devagar](#correção--o-foguete-gira-devagar-)).
- **Cesium com o tempo acelerado:** com o tempo 10× mais rápido e o Cesium ligado, a GPU caía perto de T+200 s. Corrigido logo depois do passo 6 (veja a seção seguinte).
- **Mirante-1:** a soltura do satélite e a abertura das asas ficam para o passo 7. A simulação termina na inserção em órbita, e o satélite precisa de uma órbita que continue andando.

### Correção · O voo acelerado com a Terra do Cesium ✅

**O que entrega:** o voo inteiro, da plataforma à órbita, com o terreno do Cesium e o tempo acelerado 10× ou 50×. Antes, a placa de vídeo travava perto de T+200 s, e o jogo fechava com `VK_ERROR_DEVICE_LOST`.

**Por que agora:** o passo 7 mostra a órbita, e chegar até ela em velocidade normal leva mais de sete minutos. O tempo acelerado é como o jogador vai assistir aos voos, e as capturas e os vídeos do projeto também dependem dele.

**A ideia em palavras simples.** Para ganhar velocidade, a Unreal trabalha em duas linhas ao mesmo tempo: enquanto uma desenha o quadro atual, a outra já prepara o seguinte. O Cesium cria e apaga pedaços do terreno (tiles) conforme a câmera anda. Com o tempo 10× mais rápido, a câmera anda 10× mais por quadro, e o Cesium troca tiles em massa justamente nessa sobreposição. Num desses momentos, a placa de vídeo encontra um dado que acabou de mudar e trava. A correção tira a sobreposição: cada quadro termina de ser desenhado antes de o próximo começar a ser preparado. Na Unreal, isso é a variável `r.OneFrameThreadLag=0`, ligada pelo código quando a Terra do Cesium entra no jogo.

![O Kestrel 9 a 149 km de altitude em T+3:29, com o tempo 10× e a Terra do Cesium ao fundo](img/jogo/voo/m2-cesium-10x-T210.jpg)

*T+3:29 com o tempo 10×: o 2º estágio a 149 km, já depois do ponto em que a GPU caía. A captura saiu da mesma execução que foi da decolagem à órbita.*

**Como achamos a causa.** A queda se repetia: em 16 de 17 voos de teste a 10×, a GPU travou entre T+180 s e T+210 s. No registro do kernel, ela não conseguia trocar de tarefa (`CTX SWITCH TIMEOUT`) e, em seguida, lia um endereço de memória inválido. Os marcadores da GPU apontavam o culling do Nanite, a etapa que decide quais partes dos modelos aparecem na tela. Desligando um recurso por vez, descartamos a iluminação global (Lumen), as sombras virtuais, a tesselação, o streaming do Nanite, a memória de vídeo (o pico foi de 4,7 GB, de 8) e as peças soltas. Duas coisas evitavam a queda: desligar o Nanite ou congelar o terreno depois da decolagem. Uma opção de diagnóstico que obriga a CPU a esperar a GPU também evitava. Ela não acusou nenhum dado errado, o que apontou para um problema de **sincronia**, e não de conteúdo. Testamos então as opções de sincronia uma a uma, e só a que tira a sobreposição entre as linhas resolveu.

**Como sabemos que funciona:**

- Com a correção, o voo chegou à órbita em 9 de 9 execuções a 10× e a 50×, contra 16 quedas em 17 sem ela.
- A 1×, como antes, o voo inteiro roda sem falhas.
- Os eventos continuam idênticos aos do `LaunchSim`, e os 56 testes da simulação passam.
- O custo é de uns 8% nos quadros por segundo, medido no voo sem janela (cerca de 124 contra 135).

**O que fica para depois:** a causa está dentro da Unreal ou do Cesium, não no nosso código. Quando sair uma versão nova de um dos dois, vale tirar a correção e repetir o teste (`-FlightWarp=10` com o Cesium, em execuções repetidas, porque a queda não acontece sempre no mesmo instante).

**Atualização, no passo 7b:** a correção reduziu as quedas, mas não as eliminou. Nos registros guardados das execuções aceleradas com o Cesium depois dela, houve 1 queda em 10, contra 16 em 17 antes. Ela aconteceu numa gravação a 10×, em órbita, com a câmera de perseguição no satélite e a Terra passando rápido por baixo. Em velocidade normal, ou jogando com o tempo acelerado só por alguns instantes, não houve quedas. A investigação continua na etapa M2.5, a de desempenho, onde a carga da GPU vai ser medida de verdade.

### A plataforma no jogo ✅

**O que entrega:** o Kestrel 9 agora espera na plataforma de lançamento, e não sobre o terreno nu. Antes da decolagem, há uma contagem final de 15 s. Nela, os braços da torre se soltam do foguete, primeiro o da carenagem e depois o do 2º estágio. O foguete fica na mesa com o conduíte voltado para a torre, já na orientação do voo.

**Por que agora:** a plataforma já estava modelada, e as próximas imagens do projeto partem dela. O passo 7 também precisa de uma contagem final, que é onde a tela de pré-voo vai terminar.

![O Kestrel 9 na plataforma em T−11 s, com a torre umbilical atrás dele, os braços, a esfera de oxigênio e os mastros de para-raios, com o mar de Alcântara ao fundo](img/base/plataforma/m2-plataforma-no-jogo.jpg)

*T−11 s, pela câmera perto da plataforma, a 1 km a sudoeste: a torre fica ao norte do foguete, e a contagem final já começou.*

**As ideias em palavras simples:**

- **A plataforma manda no lugar do foguete.** O ponto de referência dela é o mesmo do foguete e fica na origem do mundo. Um braço vai em cada ponto de encaixe (socket) que a arte deixou na torre.
- **Os braços giram para sair do caminho.** Cada um gira 70° em torno da própria dobradiça, para o lado onde não há torre. A 90°, ele ficaria rente à face da torre.
- **A contagem é de verdade.** A tecla **Espaço** (ou o comando `ov.Launch`) inicia uma contagem de 15 s, e o relógio dos consoles mostra `T−00:00:12`, por exemplo. A contagem anda no tempo do jogo, sem a aceleração: o tempo acelerado vale só para o voo. As capturas aceitam instantes negativos (`-ScreenshotAt=-14,-8,-4`).
- **A plataforma vai girada no mundo, e o foguete não rola.** A arte modelou a plataforma com a torre a oeste, do lado do conduíte do foguete. Na primeira versão, o foguete saía da mesa com a frente para o leste e, depois da torre, girava 90° em torno do próprio eixo até a orientação do voo, com a frente para o sul, a orientação de que dependem a câmera de perseguição, a de bordo e a abertura da carenagem. Jogando, o usuário estranhou esse giro, que chegava a 10°/s. Agora o código põe a plataforma girada 90°: a torre fica ao norte, e a vala leva o jato para o sul. O foguete sai da mesa já na orientação do voo, como o Falcon 9, cuja plataforma é alinhada com a direção do lançamento. O recorte do terreno gira junto com o pátio.
- **Dá para jogar o lançamento.** Sem usar o console, o jogador inicia a contagem com Espaço, acelera ou desacelera o tempo com as setas ↑ e ↓ (1×, 2×, 5×, 10×, 50× e 100×) e troca a câmera com C. O console abre com F10, porque nem todo teclado tem a tecla à esquerda do 1 que a Unreal usa por padrão.
- **O terreno é recortado sob o pátio.** O relevo real de Alcântara sobe e desce em volta da plataforma e, em alguns pontos, cobria o pátio. Um polígono do Cesium recorta o terreno no retângulo do pátio (90 × 70 m), e a malha da plataforma, com o talude, ocupa o lugar.

![Os braços em T−14, T−8 e T−4: os dois ligados, depois só o do 2º estágio e, por fim, nenhum](img/base/plataforma/m2-plataforma-bracos.jpg)

*T−14, T−8 e T−4 s: os dois braços ligados; o da carenagem já recolhido; os dois fora, escondidos atrás da torre nesta vista. Capturas da primeira versão, com a plataforma ainda com a torre a oeste.*

![O pátio sem o recorte do terreno, em cima, e com ele, embaixo: sem o recorte, o relevo cobre o pátio em volta da esfera de oxigênio e dos tanques](img/base/plataforma/m2-plataforma-recorte.jpg)

*Em cima, sem o recorte, o relevo cobre o pátio em volta da esfera e dos tanques. Embaixo, com o recorte, o pátio aparece inteiro, com a vala de chamas à direita. Também da primeira versão, com a torre a oeste; hoje o retângulo recortado gira junto com a plataforma.*

**Como sabemos que funciona:**

- Outro teste confere o relógio da contagem: a 9,5 s do zero, ele mostra `T-00:00:10`.
- Os eventos do voo continuam idênticos aos do `LaunchSim`, e os 58 testes passam.
- As capturas acima saíram de uma única execução, da contagem à subida. A de comparação, sem o recorte, saiu de uma execução à parte, com o recorte desligado só para a imagem.

**O que fica para depois:**

- **Câmeras na plataforma:** os pontos de câmera da plataforma (`Camera_Deck_A` e os outros) ficam para quando o jogador puder trocar de câmera na contagem.
- **Lançamento sem capturas:** com `-AutoLaunch` e sem capturas, como na comparação de eventos, o lançamento continua imediato, sem contagem, e os braços somem de uma vez. Isso não aparece em nenhuma imagem.
- **Vapor e jato no defletor:** os pontos `Plume` e `Trench_Exit` ainda não são usados.

### Passo 7 · Órbita, mapa orbital e tela de pré-voo ✅

O passo foi dividido em três partes, cada uma com o próprio PR: **7a**, a órbita que continua e a soltura do Mirante-1; **7b**, o mapa orbital, a Terra vista de longe com a órbita desenhada; **7c**, a tela de pré-voo, onde o jogador escolhe a órbita antes da contagem.

#### 7a · A órbita continua e o Mirante-1 se solta ✅

**O que entrega:** depois da inserção em órbita, o voo não para mais. O 2º estágio segue em órbita, um minuto depois o Mirante-1 se solta, e em seguida as asas solares se abrem.

**Por que agora:** até aqui, a simulação parava na inserção, e o foguete ficava congelado no espaço. O mapa orbital (7b) precisa de uma órbita que ande.

**A ideia em palavras simples:**

- **O mesmo passo da simulação, sem empuxo.** Depois da inserção, a simulação entra numa fase nova, *em órbita*. A física é a mesma do voo: gravidade com o achatamento da Terra (J2) e o arrasto, ínfimo a 200 km. O resultado do voo ("órbita atingida") continua sendo decidido na inserção, como antes.
- **A soltura é um evento da simulação.** Ela acontece um intervalo fixo depois da inserção, um dado do veículo (`PayloadSeparationDelay`, 60 s no Kestrel 9). O voo só termina depois dela: o `LaunchSim` e a comparação de eventos agora incluem a linha `PayloadSeparation`.
- **O satélite vira um corpo próprio**, como o estágio separado e a carenagem. Ele parte com a velocidade do foguete, mais 0,4 m/s das molas do adaptador, e um giro residual lento. Dez segundos depois, cada asa gira da pose recolhida até a aberta, em 20 s.
- **A câmera de perseguição passa para o satélite**, a 25 m, depois da soltura.

![A soltura do Mirante-1: o satélite saindo do 2º estágio, as asas a meio caminho e as asas abertas](img/jogo/voo/m2-passo7a-soltura.jpg)

*T+8:16, T+8:34 e T+8:55, com o tempo 10×: o satélite deixa o 2º estágio, as asas se abrem e ficam retas.*

**Como sabemos que funciona:**

- Um teste confere a soltura 60 s depois da inserção e o fim do voo nesse instante.
- O mesmo teste confere a massa do estágio sem a carga e uma volta inteira em órbita depois: a energia muda menos de 0,01%, e a altitude fica entre o perigeu e o apogeu.
- Outro teste confere que, sem carga, o voo termina na inserção.
- Os eventos do jogo continuam idênticos aos do `LaunchSim`, agora até a soltura, e os 60 testes passam.
- As capturas saíram de uma única execução a 10×, sem erros de GPU.

**O que fica para depois:** a câmera do satélite (o socket `Aperture`) e o que acontece com o 2º estágio depois da soltura, que hoje só segue em órbita. Foguetes reais fazem uma queima para reentrar e não deixar lixo espacial.

#### Correção · O foguete tomba devagar, gira com inércia e troca de estágio em três tempos ✅

**O que entrega:** um voo que se move como um lançador real. Logo acima da torre, o foguete começa a tombar devagar, e a gravidade continua o movimento. Na troca de estágio, os motores desligam, o estágio se separa e o 2º estágio acende, cada coisa no seu tempo, sem giros bruscos.

**Por que agora:** jogando, o usuário apontou três coisas, uma depois da outra:

1. **Um "pulo" na separação:** o 1º estágio aparecia solto e sumia de repente. Na ignição do 2º estágio, a guiagem pedia uma direção 42° diferente, e a simulação virava o foguete num único passo de 0,05 s, com a câmera de bordo girando junto.
2. **Um giro que parecia "alguém girando o volante":** as primeiras correções limitaram o giro a 10°/s e depois a 2°/s constantes, mas o giro ainda começava e parava de repente.
3. **Uma decolagem que tombava com muita agressividade:** o foguete inclinava 15,5° a 2°/s logo depois da torre.

**A ideia em palavras simples.** Num foguete real, quase todo o giro da subida é feito pela gravidade:

1. **Subida vertical:** o foguete sobe reto até passar a torre.
2. **O tombo (pitch over):** o controle inclina o jato do motor e tomba o foguete devagar para o leste, menos de 1° por segundo.
3. **Giro gravitacional:** quando a direção do movimento alcança o nariz, o controle passa só a manter os dois alinhados. A gravidade puxa a trajetória para baixo, e o foguete vai deitando junto, sem forçar a estrutura contra o ar.

Foram quatro mudanças, todas na simulação:

- **Inércia:** a simulação tem uma dinâmica de atitude simples (`StepAttitude`, função pura, com teste). O giro acelera a no máximo 0,5°/s², não passa de 2°/s e freia a tempo de parar na direção pedida. São dois dados novos do veículo: `MaxAttitudeRate` e `MaxAttitudeAcceleration`.
- **O tombo é pedido devagar:** o perfil de subida ganhou uma taxa de tombo (`PitchoverRate`, 0,75°/s). A guiagem começa a inclinar o foguete a 200 m, logo acima da torre, e continua nessa taxa. Quando o movimento alcança o nariz, o giro gravitacional assume, também a cerca de 0,75°/s, sem emenda visível.
- **A subida foi afinada para isso:** medimos com o `LaunchSim` centenas de combinações da altura de início, da taxa e do ângulo máximo do tombo, com 5, 10 e 15 t de carga. Exigimos três coisas: chegar à órbita perdendo um motor na decolagem (um requisito do GDD), em Alcântara e no Cabo; pouco giro do 2º estágio; e bom Δv. Com o tombo lento, o 1º estágio entrega o 2º já na direção certa, e o 2º corrige cerca de 1°.
- **A troca de estágio tem três tempos, como no Falcon 9:** o corte dos motores, a separação 2 s depois e a ignição do 2º estágio 4 s depois dela. As plumas apagam e acendem em meio segundo, encolhendo junto com o empuxo. A câmera de bordo entra no corte dos motores, então dá para ver o estágio ainda preso, as molas o empurrando e ele se afastando.

Além disso, duas coisas que não eram da física pesavam na imagem:

- **O foguete girava em torno do próprio eixo:** era o rolamento da plataforma, 90° com pico de 10°/s logo depois da torre. Ele saiu: a plataforma passou a ficar girada no mundo (veja [A plataforma no jogo](#a-plataforma-no-jogo-)).
- **A câmera do solo exagerava o tombo:** ela ficava a 350 m da plataforma e, a 500 m de altura, olhava 55° para cima, quase ao longo do eixo do foguete. Nesse ângulo, 5° de inclinação aparecem na tela como 20 a 30°. Agora são duas câmeras, como nas transmissões: uma perto, para a plataforma, até T+8, e uma de rastreio, a 2 km e quase de lado para a trajetória, que mostra a inclinação como ela é.

![A arfagem antes e agora: na decolagem, o chute de 12° de uma vez virou um tombo contínuo a 0,75°/s; na troca de estágio, o salto de 42° virou uma correção de cerca de 1°](img/jogo/voo/m2-arfagem-antes-depois.jpg)

*A arfagem (o ângulo do nariz acima do horizonte), calculada pelo `LaunchSim`. A linha tracejada é o voo antes das correções. À direita, as linhas verticais marcam o corte, a separação e a ignição de agora; antes, o corte e a separação eram o mesmo instante, e a ignição vinha 3 s depois.*

![A separação vista pela câmera de bordo: o 1º estágio ainda preso, se separando e já distante, com a ignição do 2º estágio](img/jogo/voo/m2-giro-separacao.jpg)

*T+2:34,5, T+2:38 e T+2:43, pela câmera de bordo: o 1º estágio ainda preso depois do corte dos motores; separado, com a fresta aparecendo entre os dois; e já distante, alaranjado pela pluma do 2º estágio, que acendeu em T+2:39,5. A Terra continua no quadro o tempo todo. Em vídeo: [a troca de estágio, de T+148 a T+175](video/m2-giro-separacao.mp4), e [a decolagem e o tombo, de T+0 a T+50, com as duas câmeras do solo](video/m2-giro-decolagem.mp4).*

**Como sabemos que funciona:**

| | Antes | Agora |
|---|---|---|
| Início do giro | chute de 12° num passo, a 1000 m | tombo a 0,75°/s a partir de 200 m, que emenda no giro gravitacional |
| Tombo mais rápido do 1º estágio | 12° num passo | 0,9°/s |
| Giro em torno do próprio eixo | 90° logo depois da torre (desde a plataforma), com pico de 10°/s | nenhum |
| Troca de estágio | corte e separação juntos, ignição 3 s depois | corte, separação 2 s depois, ignição 4 s depois |
| Giro do 2º estágio na ignição | 42° num passo de 0,05 s | cerca de 1° |
| Δv que sobra na órbita | 2211 m/s | 2393 m/s |
| Max-Q | 42,2 kPa | 45,8 kPa (limite: 60) |
| Inserção em órbita | T+7:14,8 | T+7:12,7 |

- A subida nova é também mais eficiente: sobram 182 m/s a mais de Δv.
- Testes novos conferem:
  - a inércia: o giro parte do repouso, nunca muda de velocidade mais que o limite por passo e para no alvo sem passar dele;
  - o tombo suave: em nenhum segundo do voo do 1º estágio o nariz cai mais que 1°;
  - a troca de estágio: a separação 2 s depois do corte e a ignição 4 s depois da separação.
- Dois testes passaram a dizer o cenário que querem provar: o tombo agressivo que quebra a estrutura é pedido de uma vez, e o perfil tímido começa tarde, a 1000 m.
- O voo ainda chega à órbita perdendo um motor na decolagem, em Alcântara e no Cabo.
- Os 62 testes passam (o teste do rolamento saiu junto com ele), e os eventos do jogo continuam idênticos aos do `LaunchSim`.
- Os vídeos foram conferidos quadro a quadro.

**O que fica para depois:** o perfil foi afinado para 10 t. Com 5 ou 15 t, o 2º estágio corrige uns 15° na ignição, sempre devagar. Na tela de pré-voo (7c), o jogador vai poder ajustar o perfil à carga, e o jogo pode sugerir o melhor. *Feito no 7c: a sugestão ajusta o perfil a cada carga, e o 2º estágio volta a corrigir uns 2°.*

#### 7b · O mapa orbital ✅

**O que entrega:** a Terra vista de longe, com a órbita desenhada e um marcador onde o veículo está. A tecla **M** abre e fecha o mapa, a roda do mouse aproxima e afasta, e o comando `ov.Camera mapa` também o escolhe. No automático, o mapa entra sozinho 100 s depois da soltura do satélite, quando ele já abriu as asas e apontou o telescópio para a Terra.

**Por que agora:** depois da inserção, as câmeras de perto mostram o satélite, mas não mostram *onde* ele está nem *que órbita* ele faz. O mapa é a vista que o jogo vai usar para acompanhar satélites, planejar manobras e, mais adiante, ir à Lua.

**A ideia em palavras simples:**

- **A Terra é a mesma do voo.** De longe, o Cesium carrega só os pedaços grossos do terreno, e o planeta inteiro aparece em escala real, com a atmosfera em volta. Não há um "modelo de Terra" separado para o mapa.
- **A órbita vem da física, não de uma animação.** A partir da posição e da velocidade de cada corpo, uma função pura do `OrbitalCore` (`SampleOrbitPath`, com teste) calcula a elipse inteira que ele percorre. Ela é levada ao mundo com a rotação da Terra de um único instante, então a elipse fecha.
- **Durante a subida, o mapa mostra o arco que o foguete percorreria se o motor desligasse:** sai de Alcântara, sobe até o apogeu e volta ao chão. Ele cresce durante a subida e, na inserção, vira a volta completa a 200 km. É o jeito mais claro de ver o foguete "ganhando órbita". Matematicamente, esse arco faz parte de uma elipse que atravessa a Terra, mas a primeira versão desenhava a elipse inteira, e o usuário, jogando, achou o círculo confuso. Agora a parte por dentro do planeta fica de fora.
- **A parte de trás aparece apagada.** A 200 km de altura, a órbita fica colada na Terra, e metade dela passa atrás do planeta. Cada órbita é desenhada duas vezes: uma normal, que o planeta esconde, e outra por cima, apagada, que mostra o caminho do outro lado.
- **Depois da soltura, duas órbitas:** o satélite em azul e o 2º estágio em cinza, quase sobrepostas.
- **A câmera** fica acima do plano da órbita e mira um ponto entre o centro da Terra e o satélite, então ele fica dentro do quadro, com o planeta atrás. As linhas têm a mesma espessura na tela a qualquer distância.

![O mapa orbital em T+4:25, T+7:20 e T+9:20: primeiro o arco da subida, de Alcântara até o apogeu e de volta ao chão; depois a órbita completa na inserção; e, depois da soltura, a órbita do satélite em azul e a do estágio em cinza](img/jogo/mapa-e-prevoo/m2-passo7b-mapa.jpg)

*T+4:25, T+7:20 e T+9:20 (tempo 10×): o arco da subida sobre o Atlântico; na inserção, a órbita fecha a volta, com a parte atrás do planeta apagada; depois da soltura, o satélite (azul) e o 2º estágio (cinza) seguem órbitas quase iguais.*

**Como sabemos que funciona:**

- Um teste confere a elipse: os pontos ficam no plano da órbita, entre o perigeu e o apogeu, e a volta fecha. Para uma trajetória aberta, eles vão até o raio pedido de cada lado.
- As capturas acima saíram de uma única execução a 10×, sem erros de GPU. Outra execução, no automático, confirma o diretor: a perseguição no satélite, a câmera do satélite a partir de T+8:52,8 e o mapa a partir de T+9:52,8.
- Os 64 testes passam, e os eventos do jogo continuam idênticos aos do `LaunchSim`. Testes novos conferem o apontamento para a Terra e o painel de trajetória na mesa.

**As câmeras em órbita, revistas depois do teste manual.** Jogando, o usuário notou cinco problemas, todos corrigidos neste passo:

- **O satélite girava sem parar.** O giro lento da soltura, que é realista, nunca era freado. Agora ele tem controle de atitude em três fases: 10 s com o giro da soltura, uns 20 s de frenagem e o apontamento do telescópio para a Terra (o nadir), girando a até 2°/s, com a frente na direção do movimento. Depois ele acompanha a órbita, sempre apontado. A orientação de apontamento é uma função pura da simulação (`NadirPointing`, com teste).
- **As asas ficavam com as células viradas para a Terra.** No modelo, as células ficam do mesmo lado do telescópio, e com o telescópio para baixo, os painéis olhavam o chão. Satélites reais têm um motor na base de cada asa, que gira o painel em torno do próprio comprimento para acompanhar o Sol enquanto o corpo aponta para a Terra. Agora as asas fazem isso, a até 3°/s, a partir da luz do Sol da cena.
- **A câmera do solo ficava toda verde em órbita:** ela continua em Alcântara, e com o foguete abaixo do horizonte, a linha de visão atravessava o planeta. Agora, se a Terra fica no caminho ou o foguete passa de 80 km (onde ele vira um ponto até com o zoom máximo), a câmera do solo dá lugar à perseguição.
- **Uma câmera nova, no satélite:** fica no telescópio (o ponto `Aperture` do modelo) e mostra para onde ele aponta: a Terra, 200 km abaixo. Ela entra no ciclo da tecla C e no diretor automático, de 40 s a 100 s depois da soltura.
- **Na mesa, o painel de trajetória mostrava a "latitude":** era a inclinação da órbita, o ângulo entre o plano da trajetória e o equador. Para o foguete parado, girando com a Terra, ela é igual à latitude de Alcântara, e o perigeu fica perto do centro da Terra. São números certos que só confundem antes da decolagem, e por isso o painel agora mostra "—" até o foguete sair da mesa.

A perseguição do satélite também mudou: a câmera fica atrás dele na órbita e um pouco acima, com as asas abertas de ponta a ponta e a Terra embaixo do quadro, por mais que ele gire. No automático, depois da soltura, a sequência é: a perseguição (as asas abrindo), a câmera do satélite (enquanto ele se aponta para a Terra) e o mapa.

![O satélite depois da soltura: girando para apontar o telescópio para a Terra; já apontado, com as asas voltadas para o Sol; e a vista da câmera do satélite sobre a África Central](img/jogo/mapa-e-prevoo/m2-passo7b-satelite.jpg)

*T+9:02 e T+10:42, pela perseguição: o satélite girando para apontar o telescópio para a Terra e, depois, apontado, com o anel de fixação para cima e as células das asas voltadas para o Sol. T+21:42, pela câmera do satélite: a África Central, com nuvens e rios, 200 km abaixo.*

**O que fica para depois:** marcar no mapa o apogeu e o perigeu, com a altura, e girar a câmera com o mouse. Os consoles já mostram esses números.

#### 7c · A tela de pré-voo ✅

**O que entrega:** antes da contagem, o jogo abre a tela de pré-voo, por cima da plataforma. À esquerda, o jogador escolhe a missão (a carga, de 1 a 25 t, a altitude da órbita, de 150 a 1000 km, e a inclinação) e o perfil de subida (onde o giro começa, a taxa do tombo e o ângulo até onde o foguete tomba). À direita, a tela mostra o voo previsto para essas escolhas: se chega à órbita, a órbita que sai, o Δv que sobra, o Max-Q contra o limite da estrutura, quanto o 2º estágio precisa girar ao acender e se o voo sobrevive à perda de um motor. Espaço ou o botão iniciam a contagem final.

**Por que agora:** é a última peça do M2. Até aqui, o voo usava um perfil fixo, afinado à mão para 10 t. Com 15 t, o mesmo perfil ainda chega à órbita, mas entrega o voo ao 2º estágio 11° fora da direção que a guiagem quer. Com 25 t, ele não chega. O GDD pede que o jogador ajuste a subida sem pilotar, e o editor de foguetes (M3) vai precisar disso para cada projeto novo.

**A ideia em palavras simples:**

- **A previsão é o próprio voo.** Não há uma fórmula aproximada: a cada ajuste, o jogo simula o voo inteiro, com os mesmos passos que ele vai executar depois, do chão até a inserção. Um voo leva uns 10 ms no processador, menos que um quadro. Por isso, o que a tela promete é exatamente o que acontece. Se o voo chega à órbita, a previsão também simula o mesmo voo perdendo um motor um segundo depois da decolagem: é o requisito de confiabilidade do GDD.
- **Tudo ao vivo, sem botão de calcular.** As contas rodam em segundo plano, nos núcleos livres, e a tela mostra o resultado assim que fica pronto. Arrastar um controle nunca trava a imagem.
- **O jogo sugere o melhor perfil.** Para cada carga e órbita, uma busca simula uns 200 perfis: 150 numa grade de altura do giro, taxa do tombo e ângulo, e mais 36 em volta das seis melhores células. Divididos entre os núcleos, eles levam de 0,3 a 0,5 s. Vence o que deixa mais Δv sobrando, descontados 5 m/s por grau de giro do 2º estágio, entre os que sobrevivem à perda de um motor. Com o perfil sugerido, o 2º estágio acende na direção certa e quase não gira, e isso é melhor para o voo e para a imagem.
- **O jogador decide quanto quer mexer.** Com a caixa "Seguir o perfil sugerido" marcada, o perfil acompanha a sugestão a cada mudança de carga ou órbita. Mexer num controle do perfil passa o controle para o jogador. Ao lado de cada controle, o valor sugerido fica à vista, e fica âmbar quando o escolhido se afasta dele.
- **As cores são as dos consoles.** Verde é nominal. Âmbar é atenção: sobram menos de 150 m/s de Δv, o 2º estágio gira mais de 10° ou o voo não aguenta perder um motor. Vermelho é falha, com o motivo em palavras.

![A tela de pré-voo com 15 t e o perfil de 10 t: os controles da missão e do perfil à esquerda, o foguete na plataforma ao centro e a previsão à direita, com o giro do 2º estágio em âmbar](img/jogo/mapa-e-prevoo/m2-passo7c-prevoo.jpg)

*A tela de pré-voo com 15 t e o giro começando a 200 m, o perfil de 10 t. O voo chega à órbita, mas o 2º estágio gira 10,9° ao acender, e o resumo no alto fica âmbar. Ao lado do controle "Início do giro", o valor sugerido para 15 t, 250 m, aparece em âmbar porque o escolhido é outro.*

![Três previsões lado a lado: 10 t com o perfil sugerido, tudo verde; 15 t com o perfil de 10 t, o giro do 2º estágio em âmbar; 25 t, sem propelente para a órbita, em vermelho](img/jogo/mapa-e-prevoo/m2-passo7c-previsoes.jpg)

*A previsão em três casos. **10 t**, perfil sugerido: tudo verde. **15 t com o perfil de 10 t**: chega à órbita com 1393 m/s, até 6 m/s a mais que o sugerido, mas o 2º estágio gira 10,9° em vez de 2,3°, e a busca prefere girar pouco. **25 t**: com esse perfil, o propelente acaba antes da órbita. Com o perfil sugerido, chega com 13 m/s, mas não sobrevive à perda de um motor.*

O que a busca escolhe, para a órbita de 200 km a leste de Alcântara:

| Carga | Início do giro | Taxa do tombo | Ângulo do tombo | Δv que sobra | Giro do 2º estágio |
|---|---|---|---|---|---|
| 5 t | 150 m | 0,75°/s | 36,5° | 3862 m/s | 2,1° |
| 10 t | 200 m | 0,75°/s | 26,0° | 2393 m/s | 2,1° |
| 15 t | 250 m | 0,75°/s | 40,0° | 1387 m/s | 2,3° |
| 20 t | 300 m | 0,75°/s | 36,5° | 627 m/s | 1,4° |

Quanto mais pesado o foguete, mais devagar ele sobe, e mais alto o tombo precisa começar. Para órbitas mais altas, a busca escolhe tombos mais lentos e mais tardios: para 500 km com 10 t, a 500 m e 0,5°/s.

**Como sabemos que funciona:**

- Para 10 t, a busca chega sozinha ao perfil que tinha sido afinado à mão no `LaunchSim`: 200 m, 0,75°/s e agressividade 0,6.
- Os testes novos conferem:
  - que a previsão é o voo: o instante da inserção, o Δv e o Max-Q saem iguais aos de um voo simulado à parte;
  - a falha: a previsão de um tombo que quebra a estrutura diz quando e com que pressão;
  - que a sugestão muda com a carga, sobrevive à perda de um motor e gira pouco o 2º estágio;
  - que ela mantém a órbita pedida e admite quando nenhum perfil chega lá, como com 30 t;
  - que o resultado é o mesmo em paralelo ou em série;
  - os limites e os passos dos controles e as cores da leitura.
- O `LaunchSim` ganhou `--suggest`, que voa com o perfil sugerido: dá para conferir qualquer caso no terminal.
- As capturas acima saíram de uma única execução: a tela como chega, depois 15 t, o giro a 200 m, 25 t, de novo 15 t e a sugestão de volta. Em seguida, a contagem e o voo com 15 t. Os eventos desse voo saíram idênticos aos de `LaunchSim --payload 15 --suggest`, e o voo padrão (`-AutoLaunch`, que pula o pré-voo) continua idêntico ao do `LaunchSim`.
- Os 75 testes passam.

**Um defeito achado no caminho.** Na primeira comparação do voo de 15 t, os eventos bateram, mas o instante da linha final (`RESULT`) saiu 0,05 s depois no jogo. A 10× com imagem, um quadro executa vários passos da simulação, e o voo termina num deles. Os passos seguintes, já em órbita, rodavam no mesmo quadro, e o resumo saía com o estado de depois. A comparação sem janela só batia porque, ali, os quadros são curtos. Agora a simulação para no passo em que o voo termina e guarda o resto do tempo para o quadro seguinte. Um teste confere isso com blocos de 7 s.

**O que fica para depois:**

- **Órbitas elípticas:** a guiagem só sabe inserir em órbita circular. Perigeu e apogeu separados, como o GDD pede, precisam de uma guiagem que corte no perigeu com a velocidade da elipse.
- **Perfis salvos por foguete:** uma pergunta em aberto no GDD, que volta no M3, com o editor.
- **A carga ajustável é só para testes:** o modelo continua o do Mirante-1, de 10 t. Com os contratos (M4), a carga vem da missão.

#### Câmera livre ✅

**O que entrega:** uma câmera nova, a **livre**, que gira em volta do foguete em qualquer ângulo. Ela entra no ciclo da tecla C e no comando `ov.Camera livre`. Arrastar o mouse com o botão esquerdo ou o direito gira a câmera em volta do foguete, e a roda aproxima e afasta. Funciona na plataforma, durante o pré-voo e a contagem, e em todo o voo.

**Por que agora:** até aqui, o jogador via o foguete só pelos ângulos que o diretor escolhia. Jogando, o usuário pediu para olhar o foguete de todos os lados. É também a câmera de que o editor de foguetes (M3) vai precisar para mostrar um projeto.

**A ideia em palavras simples:**

- **Ela acompanha o que está voando:** o foguete inteiro na plataforma e na subida, o 2º estágio depois da separação e o satélite depois da soltura. A altura do que ainda voa vem dos dados do veículo, e a distância inicial faz o alvo inteiro caber na imagem.
- **O "para cima" é a vertical local**, a direção do centro da Terra até o foguete. Por isso, girar a câmera é igual na plataforma e em órbita, a 200 km.
- **Perto do chão, ela não entra na terra:** olhando de baixo, a câmera para 2 m acima do nível do pátio.
- **Para as capturas,** `-FreeCameraSpin=<graus/s>` faz a câmera girar sozinha, e `-FreeCameraPitch=<graus>` escolhe o ângulo inicial.

![A câmera livre olhando de baixo: o foguete na plataforma na contagem, a subida em T+30 s e o satélite depois da soltura, com o 2º estágio ao fundo](img/jogo/cameras/m2-camera-livre.jpg)

*Uma única execução, com a câmera girando sozinha a 30°/s e olhando 20° de baixo para cima: o foguete na plataforma em T−9 s, visto do nível do pátio; a subida em T+30 s; e o Mirante-1 em T+8:50, com o 2º estágio ao fundo.*

**Dois defeitos achados jogando, na soltura do satélite:**

- **As asas apareciam retorcidas.** O giro de cada asa para o Sol começava com um valor não inicializado: na Unreal, um `FQuat` criado sem valor fica com o que estiver na memória. Na soltura, a rotação da asa era multiplicada por esse lixo, e as asas apareciam abertas antes da hora e deformadas. Nas capturas do 7b, a memória estava limpa por acaso, e o defeito não apareceu. Agora o giro começa na identidade, sem rotação.
- **A câmera livre saltava.** Na soltura, o alvo passa do 2º estágio, de 26 m, para o satélite, de 15 m, e a câmera mudava de lugar num só quadro. O mesmo acontecia na separação dos estágios. Agora ela desliza do alvo antigo ao novo em 2 s.

**Como sabemos que funciona:** as capturas acima e outras duas execuções, de cima e de longe, mostram o alvo no centro da imagem em todas as fases do voo. A primeira versão ficava perto demais: com 50° de campo na horizontal, a vertical tem uns 30°, e os 67 m do foguete não cabiam. A distância inicial passou de 1,6 para 2,6 vezes o tamanho do alvo. Um [vídeo da soltura com a câmera livre](video/m2-soltura-camera-livre.mp4), de T+488 a T+516 s, mostra o deslize da câmera e as asas recolhidas até abrirem 10 s depois, sem deformação. A câmera não toca o voo: a simulação é a mesma.

**O M2 termina** quando o jogador lança o Kestrel 9 de Alcântara, assiste ao voo dentro do jogo e vê o Mirante-1 em órbita no mapa. Com o 7c, isso está pronto: o jogador escolhe a missão e o perfil, lança, acompanha a subida e vê o satélite em órbita no mapa.

### Efeitos · A chama e a fumaça do lançamento ✅

**O que entrega:** o fogo dos motores e a fumaça da decolagem com cara de lançamento de verdade.

- **A chama dos nove motores** passou de dois cones lisos a um volume que tremula e se rasga. Ao nível do mar, cada motor tem os discos claros dos diamantes de choque, e as nove chamas se juntam numa coluna laranja.
- **Na decolagem,** a nuvem de vapor e exaustão sai rolando pela vala de chamas, transborda em volta da mesa, sobe em coluna e é levada pelo vento.
- **No céu,** o foguete deixa um rastro de fumaça que se alarga com a altitude.
- **O fosso e a vala de chamas aparecem.** Antes, o chão da base os cobria de areia.

**Por que agora:** depois do chão e da vegetação do M2.5, o lançamento era a parte mais pobre da imagem. O fogo dos motores, desenhado no passo 6, eram dois cones com brilho, e a decolagem não levantava fumaça nenhuma. É o momento que o jogador mais vai assistir, e as próximas coisas animadas, como o mar, seguem o mesmo caminho.

**A ideia em palavras simples:**

- **A chama é um volume calculado.** O material da pluma (`M_Plume`, gerado por `Tools/Effects/make_effects.py`) não pinta a superfície de um cone. Para cada pixel, ele percorre a linha de visão da câmera dentro de um cilindro invisível e soma a luz de uma chama descrita por fórmulas: o raio e o brilho em cada ponto, uma turbulência que escorre do bocal para trás e a cor pela temperatura, do quase branco no miolo ao vermelho na borda. Por isso a chama tem a mesma forma vista de qualquer ângulo. Os **diamantes de choque** são discos claros a cada 1,2 diâmetro do bocal. Eles só existem com ar em volta e somem por volta de 4 km de altitude, quando a chama se abre num leque largo e tênue. Cada motor tem uma semente própria, então nenhum tremula igual ao vizinho.
- **A fumaça é feita de baforadas.** São esferas instanciadas (`ALaunchSmokeActor`), e o material `M_Smoke` desenha cada uma como um volume macio, de borda roída por ruído. Cada baforada nasce num ponto com uma velocidade, cresce com a raiz da idade, como uma nuvem que se mistura ao ar, perde a velocidade própria e passa a ser levada pelo vento. Por ser quente, sobe um pouco. Há quatro fontes:
  - a **saída da vala** (o socket `Trench_Exit` do modelo da plataforma), rápida e rente ao chão;
  - a **mesa**, o vapor que transborda em volta dela;
  - o **pátio**, quando o foguete já subiu uns metros e o jato bate direto no chão;
  - o **rastro**, uma baforada a cada poucos metros atrás da chama, maiores e mais ralas quanto menos ar houver. Ele some perto de 45 km.

  As três primeiras dependem de quanto do jato ainda bate na plataforma, de tudo na mesa a nada a 120 m de altura.
- **Como a nuvem se desfaz:**
  - **turbulência:** cada baforada leva um empurrão aleatório que muda devagar e cresce com ela, e a nuvem se espalha e perde a forma de bolas;
  - **rasgo com a idade:** o material come a baforada por dentro conforme ela envelhece, e ela vira fiapos antes de sumir;
  - **vento em camadas:** uns 4 m/s de leste no chão, os alísios de Alcântara, mais forte no alto e mudando de força e direção a cada um ou dois quilômetros. Com isso, o rastro, que dura de 3 a 5 minutos, vai sendo torcido.
- **A luz da chama** deixa alaranjada a parte da fumaça mais perto dela: a base da nuvem na decolagem e o começo do rastro.
- **Tudo corre no tempo do voo.** Acelerar o tempo só desfaz a nuvem mais depressa. A fumaça é só imagem: não entra na simulação, e o voo não muda.

![Seis quadros: a chama dos nove motores ao sair da torre e a 29 km, aberta num leque; a nuvem de vapor na decolagem vista do solo e de cima, cobrindo o pátio; o começo do rastro, alaranjado pela chama; e o rastro inteiro a 14 km](img/jogo/efeitos/m2-efeitos-chama-fumaca.jpg)

*Em cima: a chama em T+4 s, saindo da torre, e em T+96 s, a 29 km, já aberta. No meio: a decolagem vista do solo em T+3 s, com a nuvem saindo pela vala, e de cima em T+20 s, cobrindo o pátio e subindo em coluna. Embaixo: em T+40 s, o começo do rastro, alaranjado pela chama, e em T+70 s, o rastro inteiro, de Alcântara a 14 km.*

![O pátio da plataforma de cima, antes e depois: à esquerda, a vala de chamas cheia de areia do terreno; à direita, a vala aberta, com a rampa de concreto e a sombra](img/jogo/efeitos/m2-efeitos-fosso.jpg)

*O fosso antes (à esquerda), coberto pelo chão da base, e depois (à direita), aberto.*

**Como sabemos que funciona:**

- **Os 98 testes passam,** e os eventos do voo dentro do jogo são iguais aos do `LaunchSim`.
- **As capturas** de vários instantes de uma mesma execução, de cima, do solo e de longe, mostram a nuvem nascendo, crescendo, sendo levada pelo vento e sumindo, e o rastro do chão até a alta atmosfera.
- **Quadros seguidos de um vídeo** da decolagem quase não mudam entre si: nenhuma baforada pisca ao trocar de lugar na ordem de desenho.
- **O desempenho,** em 1920 × 1080 na câmera da base, durante os primeiros 45 s:

  | Momento | Quadros por segundo | Custo da fumaça na GPU |
  |---|---|---|
  | T+0 a T+10 | 98 | 0,9 ms |
  | T+30 a T+40 | 87 | 2,5 ms |
  | Sem fumaça (`-NoSmoke`) | 108 a 111 | — |
- **O usuário jogou** e aprovou a chama, a fumaça e a dissipação.

**Defeitos achados no caminho:**

- **A chama era um tubo fino.** Na primeira versão, a chama de cada motor só se abria perto do fim, onde já quase não brilhava. A soma dos nove motores virava uma coluna reta e granulada. Uma réplica do shader em Python mostrou o motivo, e agora a chama se abre logo depois do bocal.
- **A fumaça custava 4 a 5,7 ms.** O perfil da GPU mostrou que o gargalo não era o ruído, e sim a iluminação: com dezenas de baforadas umas sobre as outras, a Unreal calculava o Sol e as sombras em cada camada. Agora o material calcula a própria luz, com o Sol que já passou pela atmosfera e a luz do céu, e a translucência caiu de 4,0 para 1,8 ms com a mesma aparência.
- **Bolas de algodão.** As primeiras baforadas eram poucas, rápidas e de borda dura, e a nuvem saía como bolas separadas. Ficaram mais numerosas, mais lentas, de borda mais larga e mais ralas ao crescer.
- **"Preparing Shaders" na decolagem.** A Unreal só desenha um material depois de preparar o shader dele, e a fumaça só existia depois da ignição. Uma baforada invisível desde a abertura do jogo prepara o shader antes da hora, como já era feito com a pluma.
- **O chão tampava a vala de chamas.** O terreno da base (passo 4b do M2.5) era um plano em z = 0 sob o pátio, e o fosso desce até 8,85 m abaixo dele. Agora o terreno tem um furo do tamanho do pátio.
- **A câmera da base caía sobre a plataforma.** Ela mede a altura do chão com um raio para baixo, e o modelo da plataforma não tem colisão: com o furo, o raio passava direto até o mar, a 41 m abaixo do pátio. O usuário achou o defeito jogando. Agora, dentro do pátio, a câmera toma a altura dele.

**O que fica para depois:**

- **Sobre o pátio, a nuvem fica rala** e desenha o contorno dele. A suavização onde a fumaça encosta no chão (meio raio da baforada) é maior que a distância ao pátio.
- **De muito perto,** dentro da nuvem, a fumaça vira uma névoa lisa, sem detalhe.

### Efeitos · O mar vivo ✅

**O que entrega:** o mar da vista da base deixou de ser um plano liso de uma cor só. Agora ele se mexe.

- **Ondas** vêm do mar com os alísios, de leste e nordeste, e cobrem o mar até o horizonte.
- **O brilho do Sol** cintila nas ondas, e o céu se reflete mais quanto mais rente se olha.
- **Na praia,** outras ondas correm paralelas à costa e quebram em espuma rendada. A espuma da beira sobe e desce a areia no ritmo delas.
- **A água é turva,** verde-acinzentada como a da baía, e barrenta perto da praia.
- **A beira d'água é uma curva lisa** a qualquer distância. Atrás dela vêm uma película de água rasa e a areia molhada, mais escura.

O escopo foi decidido com o usuário: só a imagem de um mar vivo. Sem maré e sem fundo do mar de verdade, porque nada disso muda o jogo. O mar só aparece na câmera da base; no voo, continua o do Cesium.

**Por que agora:** depois da chama e da fumaça, o mar era a maior superfície parada da vista da base. Ele ocupa metade do mapa, a leste da plataforma.

**A ideia em palavras simples:**

- **As ondas estão na luz, e não na malha.** A superfície da água continua plana. O material `M_BaseSea` (gerado por `Tools/Effects/make_effects.py`) calcula, para cada pixel, para onde a água estaria virada naquele instante, somando 16 ondas:
  - cada onda tem um comprimento sorteado entre uns 70 m e 0,8 m e corre na velocidade das águas profundas, em que as ondas longas andam mais rápido;
  - a inclinação total segue a medida de mares reais com vento de uns 6 m/s;
  - um ruído entorta as cristas e varia a altura das ondas em grupos, para elas não formarem uma grade regular.

  Uma onda pequena demais para a tela (menos de dez pixels) sai do desenho, e a inclinação dela vira rugosidade. É por isso que, de longe, o brilho do Sol se abre num rastro largo, como no mar de verdade.
- **A luz da água é calculada no material,** como a da fumaça. O céu refletido entra pela fórmula de Fresnel da água: 2% de frente e quase tudo rente. O Sol entra como um ponto de brilho que se abre com a rugosidade. A reflexão da Unreal (Lumen), num plano quase espelhado, deixava o centro da imagem escuro e as bordas claras.
- **O mar sabe onde está a costa por uma distância.** Os dados de relevo não têm o fundo do mar. Então o jogo calcula, ao abrir, a distância de cada ponto até a costa, em C++ puro e com testes (`Terrain::ComputeShoreDistance`), e guarda numa textura de 20 × 20 km. Dela saem a água barrenta no raso, a direção das ondas da praia e a zona de arrebentação, entre 60 e 5 m da água.
- **A praia foi refeita.** O relevo mundial do Cesium não tem praia: o mar dele é plano, e a terra sobe 2 ou 3 m de uma vez, no contorno de uma máscara de uns 30 m, em trechos retos com quinas. Agora `Terrain::ShapeCoast` faz assim:
  - desfoca a distância até a costa, o que arredonda as quinas (40 m no mapa, 80 m no entorno) sem fechar os rios;
  - em terra, desenha uma rampa de praia de 1:25, que se junta ao relevo, primeiro desfocado e depois o original;
  - no mar, faz o fundo descer.
- **A beira d'água é desenhada pixel a pixel.** O encontro de um plano com os triângulos de 5 m do terreno é sempre uma linha reta dentro de cada triângulo, e de perto aparecia como uma poligonal. Agora a praia fica 2 m abaixo da água, o mar se recorta onde a distância até a costa fica negativa, e a areia aparece por baixo. A distância é lida com interpolação bicúbica, que é suave, e o chão (`M_BaseGround`) usa a mesma distância para a película e a areia molhada. Assim, a curva é a mesma nos dois materiais.
- **O plano do mar virou uma grade.** O mar era um quadrado de 300 km com dois triângulos. Com os vértices a 150 km, a profundidade calculada perto da câmera errava alguns centímetros, e o erro mudava com o movimento dela. Na rampa de 1:25, cada centímetro movia a linha d'água 25 cm, e ela tremia. Agora são quadrados de 200 m até 12 km do centro, que crescem até 150 km (`Terrain::BuildSeaMesh`).
- **O relógio é o do jogo.** As ondas aceleram junto com o tempo, e nos vídeos andam o mesmo passo fixo do voo, 1/30 s por quadro.

![Quatro quadros do mar vivo: a costa a 1500 m, com as ondas no mar aberto e o brilho do Sol; a praia a 400 m, com a faixa de arrebentação; o brilho do Sol cintilando nas ondas, visto de cima; e a beira d'água a 30 m, uma curva lisa com a espuma e a areia molhada](img/jogo/efeitos/m2-efeitos-mar.jpg)

*Em cima: a costa a leste da plataforma a 1500 m, com as ondas e o brilho do Sol no mar aberto, e a 400 m, com as linhas de arrebentação. Embaixo: o brilho do Sol (que em Alcântara fica quase a pino) visto de 250 m, e a beira d'água a 30 m. O vídeo [`m2-efeitos-mar-praia.mp4`](video/m2-efeitos-mar-praia.mp4) mostra as ondas quebrando na praia.*

**Como sabemos que funciona:**

- **Os 108 testes passam.** Dez deles são novos e cobrem quatro coisas:
  - a distância à costa: reta, numa ilha, nos limites e nos mipmaps, e a junção do mapa com o entorno;
  - a praia em escada, que vira uma curva com a mesma altura em toda a costa, sem dentes;
  - a margem sob a água;
  - a grade do mar.

  Os eventos do voo dentro do jogo são iguais aos do `LaunchSim`.
- **Capturas de 6 km a 12 m** mostram a beira d'água lisa e sem quinas, e o modo mapa sem moiré.
- **Um vídeo de perto,** comparado quadro a quadro: a variação brusca entre quadros seguidos caiu de 9,9 para 0,85 depois da correção do relógio do vídeo.
- **O desempenho,** em 1920 × 1080 na câmera da base com o mar enchendo a tela, em tempo de GPU:

  | Altura | Mar liso (antes) | Mar vivo |
  |---|---|---|
  | 400 m | 7,8 ms | 8,5 ms |
  | 60 m | 8,3 ms | 8,8 ms |
- **O usuário jogou,** olhou a praia de perto e aprovou.

**Defeitos achados no caminho:**

- **O mar nunca tinha recebido o Sol.** O plano tinha escala 300 000 × 300 000 × 1, e a normal saía errada: só a luz azulada do céu chegava, e a água ficava azul-marinho. Os modos de visualização só da iluminação e sem iluminação isolaram o defeito.
- **Uma reflexão que ninguém via custava 1,6 ms.** O perfil da GPU mostrou o Lumen traçando a reflexão de toda a água lisa, mesmo sem usá-la. A água passou a ser fosca para a Unreal, e o reflexo vem do material.
- **O brilho do Sol não aparecia.** Eram três causas:
  - o nó da atmosfera media o Sol no pixel, e o mar, 41 m abaixo da plataforma, fica "dentro" do planeta da atmosfera, cujo topo está na origem;
  - o pino desse nó se chama `World Position`, com espaço, e a primeira ligação não pegou;
  - o Sol do jogo está a 81° de altura, e não a 35°, porque a luz direcional da Unreal já nasce inclinada −46° e o código soma os −35° dele.

  O Sol ficou como está, por decisão do usuário: o dia e a noite vêm mais à frente.
- **Riscos em degraus e blocos na espuma.** O ruído usava um hash de seno, que dava valores diferentes para o mesmo canto da grade conforme o arredondamento. Ele virou um hash de inteiros e um ruído de gradiente com as oitavas giradas.
- **Uma queda da GPU** (`VK_ERROR_DEVICE_LOST`, Xid 13) numa gravação. A causa provável: antes de a textura da costa ficar pronta, o material lia fora da textura preta padrão. Agora os limites vêm da própria textura, e nada é lido antes dela.
- **As ondas saltavam nos vídeos.** O relógio do mar seguia o tempo real enquanto o do voo andava o passo fixo. Agora ele segue o passo do voo (`GetFixedFrameStep`).

**O que fica para depois:**

- **O mar só existe na câmera da base.** Nas câmeras do voo, dentro do mapa, o chão pinta o mar sem ondas, e fora dele aparece o mar do Cesium.
- **De longe,** os brilhos do Sol ainda formam fileiras fracas, das duas ondas mais longas.

## M2.5 · Prova técnica: desempenho e a vista da base

**O que entrega:** uma resposta com números para a pergunta "uma base de RTS bonita, sobre a Terra em escala real, roda bem nesta máquina?". A resposta vem antes de investir no editor de foguetes (M3) e na base (M4). Se a resposta for "não do jeito atual", ainda dá tempo de mudar o desenho sem jogar trabalho fora.

**Por que agora:** até aqui, a câmera só acompanhou um foguete. Um RTS é diferente: a câmera fica no alto, vê a base inteira, desce até o chão e passeia por quilômetros de terreno, com dezenas ou centenas de prédios na tela. É o modo em que o jogador passa mais tempo, e nada no projeto ainda o testou.

**A ideia em palavras simples.** Escala 1:1 não quer dizer desenhar a Terra inteira. O Cesium só carrega o terreno em volta da câmera, com detalhe fino perto e grosso longe, e o mesmo vale para os prédios com o Nanite. O custo depende do que está na tela, e não do tamanho do planeta. A base ocupa poucos quilômetros quadrados. Os riscos de verdade são outros três:

- **O chão visto de perto:** as imagens de satélite são fotos tiradas de cima. Numa câmera de RTS, inclinada e a algumas dezenas de metros, elas ficam borradas e planas, sem relevo fino nem vegetação. É um risco de qualidade, mais que de desempenho.
- **Muitos prédios e luzes:** sombras, iluminação global (Lumen) e luzes da base crescem com o número de estruturas.
- **Três modos com custos diferentes:** a base (perto e detalhada), o voo (do chão à órbita) e o mapa orbital (o planeta inteiro, simplificado). Cada um pode ter o próprio orçamento e as próprias configurações, em vez de um só ajuste para tudo.

**Os passos:**

1. ✅ **Medir o voo de verdade:** a 1080p e a 1440p, com o perfil de cada quadro e da GPU, separando plataforma, decolagem, subida, separação, 2º estágio e órbita. Feito sem janela e confirmado em tela cheia. Veja [Passo 1 · Medir o voo](#passo-1--medir-o-voo-).
2. ✅ **Câmera de RTS sobre Alcântara:** girar, inclinar e aproximar de 20 km até 30 m do chão, medindo quadros por segundo, memória de vídeo e o carregamento do terreno. Com capturas de cada altura, para julgar a qualidade do chão.
3. ⏭️ **Teste de carga de prédios** (pulado: a base vai ter prédios modelados por nós): centenas de cópias de estruturas provisórias espalhadas pela base, com sombras e luzes, até achar onde a máquina começa a sofrer.
4. **O chão da base:** comparar o terreno do Cesium com uma área local detalhada (relevo próprio, materiais e vegetação) recortada do Cesium, como já fizemos com o pátio da plataforma. O GDD já previa "uma área detalhada no sítio de lançamento" como saída para esse risco.
5. **Orçamento e níveis de qualidade:** fixar uma meta, por exemplo 60 quadros por segundo no nível alto numa RTX 3060 Ti, a 1080p (os monitores desta máquina) com folga para 1440p, e criar os níveis baixo, médio, alto e ultra, para outras máquinas.

**Como vamos saber que funciona:** uma tabela de medidas por cenário (voo, base vazia, base cheia, cada altura de câmera), capturas da câmera de RTS e, no fim, uma decisão escrita aqui: o que fica como está, o que muda e quanto custa cada nível de qualidade.

**Já pronto para o passo 4: o cenário de Alcântara (arte).** O passo 4 vai espalhar vegetação, pedras e objetos pelo chão da base, então os modelos vieram antes, num pacote de arte. Eles são organizados por bioma, e não por sítio: um sítio novo reaproveita os biomas que já existem.

- **Babaçual:** o babaçu, em quatro estágios.
- **Manguezal:** o mangue-vermelho, a siriúba e o mangue-branco.
- **Restinga:** salsa-da-praia, ciperácea, murici, cajueiro, mandacaru e carnaúba.
- **Comum** (os objetos da base):
  - 18 pedras de arenito e de dolomito, as rochas das falésias de Alcântara;
  - a cerca de arame farpado;
  - o poste da rede elétrica rural, com vãos de cabo;
  - os postes de iluminação, com sockets para as luzes;
  - as placas de área restrita e de risco;
  - a biruta e a luz de obstáculo;
  - quatro contêineres, entre eles o escritório da campanha de lançamento.
  - a grama genérica, o "matinho" de todo jogo: touceiras, uma com espigas, e manchas de gramado feitas para cobrir o chão sem mostrar a emenda.

Tudo sai de geradores em Python no Blender, a partir de medidas de normas e de levantamentos botânicos e geológicos. As fontes estão no [contrato de modelagem](Arte/ContratoDeModelagem.md#cenário). Ainda nada aparece no jogo: o espalhamento é trabalho do passo 4.

![Uma faixa de restinga vista de cima, como a câmera de RTS: salsa-da-praia e ciperáceas perto da praia, murici e mandacaru no meio, cajueiros no fruticeto fechado](img/cenario/vegetacao/m2-cenario-restinga.jpg)

*A restinga vista de cima, como a câmera de RTS vai ver: da praia (salsa-da-praia e ciperáceas) ao fruticeto fechado (cajueiros), com mandacarus e muricis no meio.*

![Os quatro contêineres: 20 pés azul fechado, 20 pés vermelho com as portas abertas, 40 pés verde e o escritório branco ao fundo](img/cenario/objetos/m2-cenario-conteineres.jpg)

*Os contêineres, nas medidas da ISO 668, com as corrugações, as ferragens das portas e as marcações pintadas. O branco, ao fundo, é o escritório da campanha de lançamento.*

![Um campo de grama de 30 × 30 m visto à altura de uma pessoa: manchas de gramado cobrindo o chão, com touceiras e hastes floridas na frente](img/cenario/vegetacao/m2-cenario-grama.jpg)

*A grama genérica espalhada num campo de teste: manchas de gramado ao fundo e touceiras na frente, algumas com espigas. Cada folha é geometria de verdade, dobrada na nervura, com a ponta mais seca. A caixa cinza é a pessoa de 1,75 m, para a escala.*

### Passo 1 · Medir o voo ✅

**O que entrega:** os primeiros números de desempenho do jogo, medidos do mesmo jeito que todas as medidas seguintes vão ser, e uma ferramenta para repetir a medida a qualquer momento.

**A ferramenta:**

- `-PerfLog=<nome>` grava cada quadro em `Saved/Perf/<nome>.csv`: o tempo do quadro, o das linhas de execução do jogo, de renderização e do RHI e o da GPU, com a fase do voo, a câmera e a aceleração do tempo.
- `Tools/Perf/measure.sh <nome> [argumentos do jogo]` roda o jogo com o registro, mede a memória de vídeo e o uso da GPU com o `nvidia-smi` ao mesmo tempo e resume tudo por fase e por câmera (`Tools/Perf/summarize.py`). A tabela inclui a média, os piores quadros (p95 e p99) e os engasgos acima de 50 ms.
- `-ConsoleAt="-10:ProfileGPU;61:stat dumpframe -ms=0.3"` roda comandos do console em instantes do voo. Com o `ProfileGPU`, o log ganha o custo de cada etapa do desenho na GPU, e `Tools/Perf/gpu_profile.py` mostra as mais caras.

**Como medimos:** o voo inteiro, da plataforma ao mapa orbital, com o tempo normal (1×) e as câmeras do diretor automático, sem janela, a 1920×1080 e a 2560×1440, numa RTX 3060 Ti de 8 GB com um i5-12400. Os monitores desta máquina são de 1920×1080 a 144 Hz. O minuto de carregamento fica fora das médias.

![Quadros por segundo em cada fase do voo, a 1080p e a 1440p: entre 100 e 133 em voo, 88 e 68 na plataforma, todos acima da meta de 60](img/jogo/desempenho/m25-passo1-quadros.jpg)

*Em voo, o jogo roda entre 100 e 133 quadros por segundo nas duas resoluções. A plataforma, parada perto do chão, é a cena mais lenta: 88 a 1080p e 68 a 1440p.*

| | 1080p | 1440p |
|---|---|---|
| Quadros por segundo em voo | 118 a 133 | 100 a 115 |
| Na plataforma | 88 | 68 |
| Piores quadros em voo (p99) | 12 a 14 ms | 13 a 15 ms |
| Tempo da GPU por quadro | 6,4 a 8,0 ms | 7,8 a 9,8 ms |
| Memória de vídeo, no máximo | 5,95 GB | 6,38 GB |
| Engasgos acima de 50 ms em 11 min de voo | 5 | 6 |

**O que os números dizem:**

- **O voo tem folga.** Ele passa da meta de 60 quadros por segundo com sobra, e a GPU gasta uns 8 ms dos 16,7 ms que um quadro a 60 tem. Sobram uns 8 ms para a base.
- **A resolução quase não pesa.** A 1440p, com 78% mais pixels, a GPU gasta só uns 20% a mais. A imagem não é desenhada na resolução da tela: a 1080p, ela sai a 1400×788, e o TSR (o anti-serrilhado temporal da Unreal) a amplia. O custo é quase todo fixo por quadro.
- **Para onde vai a GPU, a 1080p:**
  - o TSR, uns 2 ms, metade deles só para atualizar o histórico, guardado em 3840×2160, o dobro da tela, no nível "Epic";
  - as sombras virtuais, de 1 a 1,9 ms, mais em órbita, onde a sombra cobre a Terra inteira;
  - o campo de distância, uns 0,9 ms, recalculado porque o foguete se move;
  - a iluminação direta, uns 0,8 ms;
  - o Lumen, uns 2,3 ms, que roda em paralelo, no pipeline de cálculo.
- **A memória de vídeo é o recurso mais justo:** até 6,4 GB dos 8 GB, quase tudo do terreno e das imagens do Cesium. É ela que mais vai limitar a base.
- **Na plataforma, o gargalo não é a GPU, que fica só 60% a 70% ocupada.** No processador, o Cesium gasta 2,7 ms por quadro escolhendo os pedaços de terreno de perto, e a linha de execução do jogo passa 8 ms esperando a renderização. A espera vem do `r.OneFrameThreadLag=0`, que o `CesiumEarth.cpp` liga para evitar a [queda da GPU no voo acelerado](#correção--o-voo-acelerado-com-a-terra-do-cesium-): com ele, o jogo não prepara um quadro enquanto o anterior é desenhado. Com o valor de volta a 1, a plataforma sobe de 88 para 111 quadros por segundo (+26%), e o voo quase não muda.

**O que isso muda nos próximos passos:**

- A vista da base (passo 2) vai ser parecida com a plataforma: perto do chão, com o Cesium carregando detalhe fino. Ela já começa sem a folga do voo.
- A troca do `r.OneFrameThreadLag` vale 20% justamente ali. Antes de mexer, é preciso repetir vários voos acelerados (a queda é aleatória), e talvez ligá-la só nas cenas paradas.
- O TSR e as sombras são os primeiros botões dos níveis de qualidade (passo 5): o histórico a 100% em vez de 200% economiza uns 0,5 ms.

**A confirmação em tela cheia:** o mesmo voo a 1×, em tela cheia no monitor de 1080p, com o usuário olhando, quase todo pela câmera livre. Em voo, deu de 118 a 123 quadros por segundo, com a GPU em 7,2 a 7,8 ms por quadro e no máximo 5,99 GB de memória de vídeo, sem erros de GPU. São os mesmos números da medida sem janela: desenhar na tela não muda o custo.

**O que fica para depois:** a linha diagonal que aparece às vezes no céu, perto do horizonte, que entra na lista de qualidade.

### Passo 2 · A câmera de RTS sobre Alcântara ✅

**O que entrega:** a primeira câmera da base e a resposta para duas perguntas: o jogo roda bem olhando a base de cima, em qualquer altura? E o chão do Cesium serve de perto?

**A câmera da base:** é uma câmera nova, `base`, no ciclo da tecla C e em `ov.Camera base`. Ela olha um ponto no chão:
- **o cursor nas bordas da tela**, como em todo RTS, **W, A, S e D** e as setas **← e →** movem o ponto, mais rápido quanto mais alto (as setas ↑ e ↓ continuam acelerando o tempo). Na câmera da base, o cursor fica visível, para a rolagem pelas bordas e, mais tarde, para selecionar prédios;
- **Q e E** giram;
- **a roda** aproxima e afasta, de 30 m a 25 km do ponto olhado;
- **arrastar com o botão do meio** (a roda pressionada) gira para os lados e inclina: para cima, a visão fica mais aérea; para baixo, mais plana, até 5° acima do horizonte. Na primeira versão, quem girava eram os botões esquerdo e direito, e o usuário, testando, preferiu o botão do meio, que deixa os outros dois livres para selecionar coisas na base. A sensibilidade começou em 1,2° por unidade do mouse e ficou dura; o padrão passou a 3°, ajustável no console com `ov.BaseLookSensitivity`. Inclinar também afastava a câmera: ela guardava a altura, e para manter a altura olhando mais de lado, o olho ia para longe. Agora ela guarda a distância até o ponto olhado: inclinar gira em volta do ponto, e só a roda muda o zoom.

A altura é medida do chão de verdade, por um raio contra o terreno do Cesium, e a câmera nunca entra num morro. Sem o jogador mexer, ela inclina sozinha conforme a altura: 35° abaixo do horizonte a 30 m e 65° a 20 km.

**Que câmera é esta?** A cada troca de câmera, pela tecla C, pelo `ov.Camera` ou pelo diretor automático, um aviso aparece por 2 s no alto da tela. Ele mostra o nome da câmera, se foi o diretor que a escolheu e os controles dela, como "botão do meio arrasta: gira e inclina" na câmera da base. O usuário pediu o aviso quando as câmeras passaram de seis.

**Como medimos:** `-BaseSurvey` faz um percurso automático, a 1080p, sem janela. A câmera desce por 10 alturas, de 20 km a 30 m. Em cada uma, ela espera o terreno do Cesium carregar e registra quanto demorou, fica parada 2 s, faz uma captura e mede 10 s girando devagar. Com `-BaseFocus=x,y`, o ponto olhado sai da plataforma para o mato em volta.

![A câmera da base a 20 km, 2 km e 500 m de altura sobre Alcântara: o litoral, o centro de lançamento e a plataforma](img/jogo/cameras/m25-passo2-alturas.jpg)

*A 20 km, 2 km e 500 m. De cima, as imagens de satélite do Cesium mostram bem o litoral, as estradas e o centro de lançamento.*

| Altura | Quadros por segundo | GPU por quadro | Terreno carregado em |
|---|---|---|---|
| 20 km | 115 | 7,8 ms | 1,4 s (a primeira vez) |
| 10 km a 500 m | 121 | 7,7 ms | 0,2 a 0,4 s |
| 200 m | 111 | 8,5 ms | 0,4 s |
| 100 m | 106 | 8,9 ms | 0,2 s |
| 50 m e 30 m | 101 | 9,3 ms | 0,1 s |

- **O desempenho não é problema.** Em todas as alturas, o jogo passa de 100 quadros por segundo, e a memória de vídeo fica em 5,1 GB, menos que no voo.
- **O carregamento também não.** Descendo, o terreno fica completo em menos de meio segundo.
- **Não há engasgos.** O único quadro acima de 50 ms em cada altura é o da gravação da captura no disco, sempre o 2º quadro da medida.
- **A lentidão da plataforma no passo 1 era outra coisa.** Esperávamos que olhar de perto do chão fosse lento, como a plataforma no passo 1 (88 quadros por segundo). Não é. Aqui, sem os consoles e sem a câmera de solo com zoom, o `r.OneFrameThreadLag` também não muda nada: com e sem ele, os números são iguais. A lentidão do passo 1 vem então da cena da contagem: a câmera de solo com teleobjetiva, que obriga o Cesium a carregar detalhe longe, e os consoles. Essa conta fica para o passo 5, nos níveis de qualidade.

**O chão de perto, o risco que se confirmou:**

![O chão do Cesium a 1000 m, 200 m e 30 m de altura, olhando o mato perto da plataforma: nítido de longe, borrado de perto](img/jogo/cameras/m25-passo2-chao.jpg)

*O mesmo ponto no mato, a 570 m da plataforma, a 1000 m, 200 m e 30 m de altura. A imagem de satélite tem perto de 1 m por pixel. Ela serve muito bem de longe, começa a amolecer a 200 m e, abaixo de 100 m, vira um borrão verde, sem relevo fino nem plantas.*

É o risco que o Roadmap já previa: as imagens de satélite são fotos tiradas de cima, e de perto não há detalhe para mostrar. Uma câmera de RTS passa boa parte do tempo entre 50 m e 300 m, então o chão do Cesium sozinho não serve para a base. Isso torna o **passo 4** obrigatório: uma área local detalhada em volta da base, com relevo próprio, materiais de chão e a vegetação do cenário de Alcântara, que já está pronta. O Cesium continua servindo para tudo acima de uns 300 m e para o voo.

**Dois defeitos achados no caminho:**
- **As capturas saíam borradas** nas primeiras rodadas: no quadro em que a câmera salta de uma altura para outra, o motor vê um movimento enorme, e o borrão de movimento e o TSR borram a imagem por alguns quadros. A medida passou a esperar 2 s parada antes da captura.
- **A lista de alturas era lida só até a primeira vírgula.** Faltava o `false` no `FParse::Value`, como já acontecia no `-ScreenshotAt`.

**O que fica para depois:**
- **O borrão de movimento:** numa câmera de base, ele costuma ficar desligado. A decisão entra nos níveis de qualidade.
- **O chão detalhado (passo 4)** e a carga de prédios (passo 3), agora sobre uma base que já sabemos que roda.

### Passo 4 · O chão da base

**O que entrega:** um chão próprio para a base, numa área de 5 × 5 km em volta da plataforma, que fica bonito de perto, onde o Cesium vira um borrão (veja o passo 2). O passo 3, a carga de prédios provisórios, foi pulado: a base vai ter prédios modelados por nós, e medir caixas provisórias agora diria pouco sobre eles.

**As decisões, tomadas com o usuário:**

- **Terreno próprio, e não detalhe sobre o Cesium:** a área é recortada do Cesium e trocada por um terreno nosso. Ele pode ser editado durante o jogo, por exemplo para aplainar o chão sob um prédio.
- **Uma malha nossa, e não o Landscape da Unreal:** o Landscape só se edita no editor e pede um nível montado à mão. O nosso terreno é uma malha de alturas em blocos, gerada por código, com a lógica em C++ puro e testada fora do motor, como a física.
- **Texturas CC0 por enquanto:** texturas de domínio público para grama, areia, terra e concreto. Mais tarde, a arte faz as nossas, e o material por camadas permite trocá-las sem mexer no código.
- **5 × 5 km:** cabem a plataforma, a base e muito espaço para crescer.

**As partes**, cada uma com o próprio PR:

1. ✅ **4a · Relevo:** amostrar o Cesium na área e guardar um mapa de alturas nos dados do sítio.
2. ✅ **4b · Terreno:** a malha em blocos, o recorte do Cesium e a emenda na borda.
3. ✅ **4c · Material:** texturas de mato, areia e terra com força total, nas cores de Alcântara, onde a foto de satélite indica.
4. ✅ **4c2 · Horizonte e modo mapa:** a vista da base troca o Cesium pela região real em volta do mapa, até o mar, e o zoom máximo mostra só o mapa, com o resto escurecido.
5. ✅ **4d · Vegetação:** a grama perto da câmera e as árvores no mapa inteiro, por bioma, e o chão sem a grade dos ladrilhos.
6. ✅ **4f · O chão por regras e os rios:** o tipo de chão de cada ponto sai do relevo, e não da foto de satélite, e os rios reais do sítio correm no mapa.
7. ✅ **4g · A superfície do chão:** texturas de Alcântara, mato verde e capim seco, mistura pela altura e manchas em todas as distâncias.
8. ✅ **4h · O gerador de biomas e as espécies:** o mapa vira um mosaico de ambientes (mata ciliar, babaçual, capoeira, campo sujo), decidido por regras que servem a qualquer sítio, com sete espécies novas de Alcântara.
9. ✅ **4i · O clima e o tempo:** a partida ganha uma data; o clima do sítio traz as estações e o tempo de cada dia, que aparece na vista da base e decide se um lançamento sai.
10. ✅ **4j · A chuva de verdade e o nevoeiro:** chuva comum e temporal bem diferentes, gotas finas no tamanho real que respingam no chão, neblina de chuva de longe e o nevoeiro como mais um céu do sorteio.
11. **4e · Medida:** o percurso da base de novo, comparando com o Cesium puro.

#### 4a · O relevo ✅

**O que entrega:** o relevo de 5 × 5 km em volta da plataforma, num arquivo de dados do sítio: `Data/Sites/Alcantara/relevo.ovhf`, com 1001 × 1001 alturas, uma a cada 5 m (4 MB, no Git LFS).

**A ideia em palavras simples:**

- **O relevo vem do próprio Cesium.** O jogo pede ao Cesium a altura de cada ponto da grade, em lotes de 4096 (`-SampleTerrain`). O milhão de pontos sai em 25 s.
- **As alturas já estão no mundo do jogo.** O Cesium dá a altura acima do elipsoide, a forma matemática da Terra. O jogo converte cada uma para o Z do mundo, que tem o zero na plataforma e já desconta a curvatura da Terra: a 2,5 km da plataforma, o chão "desce" uns 0,5 m. Assim, o nosso terreno vai encostar no do Cesium na borda, sem degrau.
- **O mapa de alturas é C++ puro** (`Terrain::FHeightfield`, no módulo `BaseBuilding`). Ele lê a altura em qualquer ponto, interpolando entre os quatro vizinhos, calcula a normal e grava e lê o arquivo. É a base do terreno do 4b, e vai servir também para aplainar o chão sob os prédios.

![O relevo de 5 × 5 km em volta da plataforma: o platô, as falésias na costa leste, os vales a oeste e ao sul, e o mar](img/cenario/terreno/m25-passo4a-relevo.jpg)

*O relevo amostrado, com o norte em cima, sombreado pela luz do noroeste. A plataforma (o círculo vermelho) fica num platô, e o mar, a leste, está 41 m abaixo dela: a altura das falésias de Alcântara. Os triângulos no sombreado são da malha do relevo mundial do Cesium, de uns 30 m de resolução aqui; o terreno do 4b vai suavizá-los e ganhar relevo fino.*

**Como sabemos que funciona:**

- **A plataforma, no arquivo, fica a 0,04 m**, e o jogo põe a origem do mundo no chão dela.
- **O mar, a leste, sai a −41,3 m e plano**, com só 0,16 m de variação: o nível do mar visto do platô.
- **Os 5 testes novos conferem:**
  - a grade;
  - a interpolação, exata num plano inclinado;
  - a normal;
  - a gravação e a leitura do arquivo;
  - a recusa de um arquivo que não é um relevo.
- **Os 80 testes passam.**
- `Tools/Terrain/relevo.py` desenha qualquer `.ovhf`: é a imagem acima.

#### 4b · O terreno ✅

**O que entrega:** o chão próprio da base no jogo, com 5 × 5 km de relevo de verdade em volta da plataforma, no lugar do Cesium. O Cesium continua em volta, recortado na área.

**A ideia em palavras simples:**

- **O relevo é preparado antes de virar malha,** em C++ puro e com testes (`Terrain::`, no `BaseBuilding`):
  - **suavizado:** um filtro de 20 m apaga os triângulos do relevo de 30 m do Cesium;
  - **com relevo fino:** ondulações de até 0,6 m que o Cesium não tem, sempre as mesmas, fora do mar, que continua liso;
  - **plano sob o pátio da plataforma,** com uma rampa de 40 m até o relevo em volta. Antes, o pátio era um recorte no Cesium.

  Nenhuma dessas mudanças chega à borda: numa faixa de 150 m, o relevo continua o do Cesium, e o terreno encosta nele sem degrau.
- **A malha vem em 400 blocos de 250 m,** um componente cada, para a Unreal descartar sozinha os que saem da vista. São 2 milhões de triângulos, montados em 1,5 s ao abrir o jogo. Os blocos vizinhos compartilham a linha da emenda, então não há frestas entre eles.
- **Saias na borda:** na borda externa, cada bloco tem uma "saia" que desce 30 m na vertical. De longe, o Cesium desenha o terreno dele com menos detalhe, e a saia esconde qualquer fresta que isso abriria.
- **O chão tem colisão:** a câmera da base mede a altura nele, e os prédios vão se apoiar nele.
- **`-NoBaseTerrain`** volta ao Cesium sozinho, para comparar.

![O terreno próprio da base a 5 km de altura, a borda oeste com o Cesium a 300 m e o pátio da plataforma assentado no chão a 100 m, ainda com a cor provisória](img/cenario/terreno/m25-passo4b-terreno.jpg)

*A 5 km, o quadrado de 5 × 5 km do terreno, com a sombra da falésia; a 300 m, a borda oeste, onde a estrada de terra do Cesium termina exatamente na emenda, sem fresta nem degrau; a 100 m, o pátio assentado no chão plano. A cor é provisória: o material, com a foto de satélite da área e as texturas de perto, é o 4c.*

**Como sabemos que funciona:**

- **Os 5 testes novos conferem:**
  - a suavização, que apaga dentes de 4 m sem mexer na borda;
  - o relevo fino, limitado, repetível e fora do mar;
  - o pátio plano com rampa;
  - os blocos, que cobrem a grade sem sobrar nem repetir;
  - a malha, que segue o relevo e vira para fora.
- **Os 85 testes passam.**
- **As capturas das duas bordas, oeste em terra e leste no mar, de 1000 m a 100 m,** mostram a emenda limpa.
- **O desempenho continua bom:** de 94 a 131 quadros por segundo de 20 km a 30 m, a 1080p, com a mesma memória de vídeo de antes (5,1 GB). A medida completa, contra o Cesium sozinho, é o 4e.

**Um defeito achado no caminho:** na primeira versão, o terreno ficou invisível. No lugar dele, aparecia o céu, visto através do recorte do Cesium. Os triângulos estavam de costas: eu escolhi a frente pela regra da mão direita, e o mundo da Unreal é de mão esquerda (X para leste, Y para sul, Z para cima). Os testes agora conferem a frente pela regra da Unreal.

**O que fica para depois:**

- **Níveis de detalhe:** todos os blocos usam a grade inteira, de 5 m. Se o 4e mostrar que pesa, os blocos longe da câmera passam a usar uma grade mais rala, e as saias que já existem escondem as emendas entre níveis.
- **Aplainar durante o jogo,** sob cada prédio: a função já existe (`FlattenRect`), falta refazer só os blocos afetados.

#### 4c · O material ✅

**O que entrega:** o chão da base desenhado como num jogo. Ele tem texturas nítidas de mato, areia e terra, nas cores de Alcântara, no lugar certo de cada uma, e o mar tem cor própria.

**Como chegamos aqui.** A primeira versão usava a própria foto de satélite como cor do chão, para emendar com o Cesium em volta, e só acrescentava um detalhe fraco de perto. Jogando, o usuário não viu diferença, e apontou uma questão de desenho: um RTS mostra só o mapa em que se joga, e não o mundo inteiro em volta. Com isso, o chão não precisa mais emendar com o Cesium, e as texturas passaram a ter força total. A vista da base sem o Cesium em volta é a parte seguinte, o 4c2.

**A ideia em palavras simples:**

- **A foto de satélite só guia.** O jogo fotografa os 5 × 5 km de cima uma vez, como o Cesium os desenha, a 1,22 m por pixel. O material lê essa foto desfocada, a uns 10 m por pixel, e decide em cada ponto que chão vai ali:
  - **mato**, onde o verde domina, em relação ao brilho do ponto, para a mata escura também contar;
  - **areia**, onde a foto é clara;
  - **terra**, no resto;
  - **mar**, pela altura, abaixo do nível da água.
- **As texturas dão o desenho, e a paleta dá a cor.** São três texturas CC0 da Poly Haven: `grass_ground`, `coast_sand_01` e `red_dirt_mud_01`. Elas são de chão de clima temperado, e o "mato" delas é bege ou oliva. Por isso, delas ficam só o desenho (os pedriscos, o capim, os grãos) e o relevo das normais. A cor vem de uma paleta medida na própria foto de Alcântara: o verde da mata, o bege da praia, a terra avermelhada das estradas.
- **Da foto, fica só uma variação leve de claro e escuro**, para a mata fechada sair mais escura que as clareiras e o mapa não ficar uniforme.
- **Contra a repetição:** cada textura é lida em duas escalas, a segunda girada 90°, que não se alinham. De longe, a partir de uns 300 m, ela vira a cor média, para o ladrilho não aparecer como padrão.
- **A foto fica no cache local, nunca no repositório.** A imagem do Cesium vem do Bing Maps, que não pode ser redistribuído, e este repositório é público. Na primeira vez, o jogo tira a foto ao abrir e a grava em `Saved/Cache/ChaoBase/`, fora do git, como o próprio Cesium guarda em disco os pedaços que baixa. Durante os 2 s da foto, a câmera do jogo sobe até o ponto de onde ela é tirada, com o aviso "Preparando o chão da base". Das outras vezes, ela vem do cache no primeiro quadro.
- **O material é gerado por script** (`Tools/Effects/make_effects.py`, `M_BaseGround`), como a pluma, e as texturas são baixadas por `Tools/Effects/baixar_texturas.sh`.

![O mapa da base a 500 m, com a mata, as estradas e o pátio; o mato a 100 m; a praia a 100 m e a 30 m, com a areia, a terra avermelhada e a borda da mata](img/cenario/terreno/m25-passo4c-material.jpg)

*A 500 m, o mapa se lê de cara: a mata em verde, com clareiras mais claras, e as estradas e o pátio em areia batida. A 100 m, o mato. Na praia, a 100 m e a 30 m, a areia com pedriscos, a faixa de terra avermelhada e a borda da mata.*

**Como sabemos que funciona:**

- **A foto:** sai em 1,8 s na primeira abertura, nítida na área inteira, e a cópia do cache confere a orientação, com o mar a leste.
- **A abertura com o cache** mostra o chão pronto desde o primeiro quadro.
- **O desempenho fica igual ao do 4b:** de 93 a 117 quadros por segundo, de 20 km a 30 m, com 0,1 GB a mais de memória de vídeo.
- **Uma ressalva honesta:** o usuário, jogando, ainda notou pouca diferença. Nas alturas mais usadas no RTS, o chão é sobretudo cor, e a mudança grande, a mata em 3D, só vem no 4d.

**Defeitos achados no caminho:**

- **No jogo de verdade, a primeira foto saía borrada.** Com a câmera de solo ativa, o Cesium dividia o carregamento entre ela, com zoom, e a câmera da foto, e nunca chegava a 100%. A foto saiu depois do limite de um minuto, nítida só num quarto da área, e foi para o cache. As medidas sem janela usavam a câmera da base, já do alto, e não pegaram isso. Agora a câmera do jogo fica no ponto da câmera da foto enquanto ela não sai. E só uma foto completa vai para o cache.
- **A foto, tirada logo ao abrir, deixava um buraco:** por mais de 12 s, o chão em volta da plataforma ficava azul. E recortar o Cesium depois o fazia recarregar tudo, com buracos. O cache resolveu os dois: das outras vezes, o Cesium já nasce recortado.
- **As texturas prontas tinham as cores erradas para Alcântara:** o mato saía bege, e a areia, cinza. A solução foi a paleta medida na foto.
- **A mata escura virava terra:** com o verde medido em valor absoluto, a copa escura não passava do limite. Agora o verde é medido em relação ao brilho do ponto.
- **A repetição em listras e a beira do mar em blocos.** As listras foram resolvidas pela segunda escala girada. Os blocos vinham da foto-guia, que de lado era lida mais borrada; agora ela é lida num nível fixo de desfoque.

**O que fica para depois:**

- **A mata em 3D (4d):** de perto, o mato ainda parece um gramado.
- **As texturas próprias da arte** entram no lugar das CC0 trocando seis arquivos, sem mexer no material.
- **A foto tem a data da imagem do Bing:** para atualizar, basta apagar o arquivo do cache.

#### 4c2 · O horizonte da base e o modo mapa ✅

**O que entrega:** na vista da base, o mapa de 5 × 5 km e, em volta dele, a região real de Alcântara continuando até 10 km da plataforma, com relevo, mata, estradas e a costa. Ao tirar todo o zoom, a câmera entra no **modo mapa**: uma vista fixa do mapa inteiro, com o norte para cima e o que está fora dele escurecido. No voo e em órbita, o Cesium volta, porque o foguete precisa da Terra inteira.

**Por que agora:** jogando, o usuário apontou que um RTS mostra só o mapa em que se joga, e que o mundo do Cesium em volta, com outra cor e outro detalhe, competia com ele. A referência que ele trouxe foi o Surviving Mars: o terreno continua um pouco além do mapa, para dar a ideia de que o mundo segue, e no zoom máximo o jogo mostra só a região jogável, com as laterais escuras.

**Como chegamos aqui.** A primeira versão cercava o mapa com uma faixa de terreno fictício, gerada por código, que se perdia numa névoa densa. Jogando, o usuário achou ruim:

- a névoa tomava a vista;
- na borda, a textura de tipos de chão esticada virava riscos;
- de muito perto, o chão ficava borrado.

O que está aqui é a segunda versão, que troca o terreno inventado pelo real.

**A ideia em palavras simples:**

- **Um interruptor por câmera.** Na câmera da base, o Cesium entra na lista de atores escondidos do jogador. A Unreal aplica essa lista a cada quadro a todas as peças do ator, inclusive aos pedaços de terreno que o Cesium cria depois; esconder o ator em si deixava esses pedaços à vista. Nas outras câmeras, ele volta.
- **O entorno é Alcântara de verdade.** Um segundo relevo, `Data/Sites/Alcantara/relevo_entorno.ovhf`, com 20 × 20 km a cada 25 m, é amostrado do Cesium como o do mapa (4a). Ele vira uma malha mais grossa, sem colisão, com um buraco onde está o mapa, e usa o mesmo material do chão, guiado por uma segunda foto de satélite de 20 km.
- **A curvatura da Terra é desfeita.** O mundo do jogo é plano e tangente à Terra na plataforma, e o chão real "cai" com a distância (a distância ao quadrado sobre duas vezes o raio): 16 m nos cantos do entorno. Sem a correção, o mar formava uma rampa e saía em dois tons. Agora o relevo é endireitado (`Terrain::Uncurve`), e o mar fica numa altura só.
- **O fim é no mar.** Nos últimos 2,5 km, o entorno desce até ficar abaixo da água (`Terrain::SinkBorder`): de longe, a terra termina numa costa, e não num degrau. O mar é um plano de água de 300 km.
- **A névoa é leve:** começa a 4 km da câmera e só suaviza o horizonte.
- **O modo mapa**, como no Surviving Mars:
  - já no zoom máximo, mais um giro da roda para fora leva a câmera, em 0,6 s, a uma vista fixa: 10 km do centro do mapa, 65° de inclinação, o norte para cima;
  - o mapa ocupa quase toda a altura da tela, e não há rolagem;
  - fora dele, o entorno e o mar escurecem num tom azulado;
  - um giro da roda para dentro volta à vista em que o jogador estava.

  Duas correções foram necessárias. O véu azul do ar diminui no modo mapa, porque de 10 km de altura ele lavava as cores. E a exposição desce 1,5 EV: a exposição automática mede a tela toda e, vendo o resto escuro, clareava o mapa até estourar.
- **O chão de perto ficou nítido.** Abaixo de 100 m entra uma terceira leitura, mais fina, das texturas. Abaixo de 250 m, a variação de claro e escuro tirada da foto vai sumindo, porque de perto ela é só uma mancha borrada.
- **A câmera fica presa ao mapa:** o ponto olhado não sai dos 5 × 5 km, e o zoom vai até 6 km antes do modo mapa.
- **O jogo abre na câmera da base**, a pedido do usuário, olhando a plataforma de cima, com o pré-voo por cima. Na contagem, o diretor automático assume o lançamento, como numa transmissão, e a tecla C volta à base quando o jogador quiser. As execuções de teste e captura (`-AutoLaunch`, `-FlightCamera`) continuam com o diretor. A rolagem pelas bordas só começa depois que o mouse se mexe: com o cursor parado num canto ao abrir, a câmera rolava sozinha até a borda do mapa.

![Quatro vistas da base: a 4,5 km, a costa de Alcântara com o mapa e o entorno juntos; o modo mapa, com o mapa de 5 × 5 km em cores e o resto escuro e azulado; e duas vistas baixas a 300 m, para oeste e para o norte, com a terra continuando até o horizonte](img/cenario/terreno/m25-passo4c2-horizonte.jpg)

*Em cima, à esquerda, a 4,5 km: não se vê onde o mapa termina e o entorno começa. À direita, o modo mapa: o mapa inteiro, com o norte para cima e o que está fora escurecido. Embaixo, a 300 m da borda oeste e da borda norte, olhando para fora: a terra real continua com as estradas, a praia e o mar até o horizonte, sem parede de névoa.*

**Como sabemos que funciona:**

- **Os testes novos conferem:**
  - o relevo endireitado deixa o mar plano;
  - o mar afundado não toca a praia;
  - a borda do entorno termina abaixo do mar;
  - a malha deixa o buraco sob o mapa;
  - a classificação do chão preenche o que falta na foto.
- **Os 92 testes passam.**
- **No voo,** depois de passar pela câmera da base, a contagem, a perseguição e a câmera de bordo mostram o Cesium de volta.
- **O desempenho fica no mesmo patamar:** de 95 a 102 quadros por segundo de 5 km a 30 m, em 1920 × 1080, com até 5,6 GB de memória de vídeo. A versão com a faixa fictícia dava de 92 a 116; o entorno real é uma malha maior e custa cerca de 1 ms de GPU. Os engasgos acima de 50 ms são só o momento de gravar cada captura.

**Defeitos achados no caminho:**

- **Os pedaços novos do Cesium escapavam do esconderijo.** Resolvido pela lista de atores escondidos.
- **A costa saía em blocos de uns 100 m.** Eu atribuí os blocos ao Cesium em volta, e estava errado: eram da classificação feita no shader, com limites duros sobre a foto desfocada. Agora a classificação é feita uma vez, em C++ puro, com teste (`Terrain::BuildGroundClassMap`), e suavizada de verdade, e o material só a lê.
- **Uma faixa bege contornava o mapa.** A foto do entorno é tirada com o Cesium recortado na área do mapa, e o recorte sai preto. Agora o preto conta como falta de dado, e a classificação o preenche com o que está em volta.
- **A névoa encobria o próprio mapa** na primeira versão. Agora é leve, e quem dá a ideia de continuidade é o terreno real.
- **A borda do plano do mar** aparecia no horizonte nas vistas baixas. E a água muito lisa deixava claras as bordas da imagem, pelo reflexo da tela (SSR).
- **O modo mapa estourava** quando o resto escureceu. A exposição automática clareava a tela toda; agora ela desce junto com o modo mapa.

**O que fica para depois:**

- **Nuvens da foto do Bing:** no entorno, algumas manchas claras são nuvens que a classificação toma por areia. No modo mapa, ficam escuras como o resto.
- **A vegetação 3D (4d)**, que vai mudar mais a cara do mapa que qualquer textura.

#### 4d · A vegetação ✅

**O que entrega:** o mapa coberto pelo cenário de Alcântara, que já estava modelado. Onde a foto de satélite mostra mato, há grama de verdade, em 3D, e babaçuais com clareiras entre eles. Rente à água do estuário, há mangue; na areia baixa da costa, a restinga. E o chão perdeu a grade de quadrados que os ladrilhos de textura desenhavam.

**Por que agora:** nas alturas em que o RTS é jogado, o chão sozinho era sobretudo cor, e o próprio passo 4c já dizia que a mudança grande viria da mata em 3D. Jogando, o usuário confirmou: "a inclusão da vegetação fez minhas dúvidas serem sanadas e agora vejo que estamos no caminho certo". A grama e as árvores também são a prova de desempenho que faltava: centenas de milhares de plantas na tela.

**A ideia em palavras simples:**

- **Onde cada planta nasce é C++ puro, com teste** (`Terrain::ScatterCell`). O chão é coberto por uma grade fixa de candidatos, por exemplo um a cada 0,9 m para o gramado e um a cada 9 m para os babaçus. Cada candidato é sorteado dentro do seu quadrado, e o sorteio depende só da posição dele na grade. Por isso, um pedaço do chão gerado de novo sai igual, e dois pedaços vizinhos emendam sem buraco nem repetição.
- **O que decide se o candidato nasce:**
  - o mapa de tipos de chão tirado da foto (4c), lido exatamente como o material o lê: quanto mais verde, mais chance;
  - a altura acima do mar e a inclinação do chão;
  - o pátio da plataforma, que fica livre;
  - para as árvores, um ruído de manchas de uns 150 m, que faz os bosques e as clareiras.
- **O bioma sai do mapa e da altura.** A foto só sabe mato, areia e terra:

  | Bioma | Onde | O quê |
  |---|---|---|
  | Comum | mato | gramado e touceiras |
  | Babaçual | mato, acima de 4 m do mar | babaçus em manchas |
  | Manguezal | mato, de 0,4 a 4 m acima do mar | mangue-vermelho, siriúba (com as raízes) e mangue-branco |
  | Restinga | areia, até 15 m acima do mar | salsa-da-praia e tiririca rentes à água; cajueiro, murici, mandacaru e carnaúba em grupos |

- **A grama só existe perto da câmera.** Cobrir 25 km² de grama daria dezenas de milhões de touceiras, e a 300 m uma touceira cabe em um ou dois pixels. O chão é dividido em blocos de 100 m, e só os blocos a menos de 300 m da câmera têm grama: são gerados em segundo plano quando entram no alcance e descartados quando saem. A primeira versão acabava de uma vez na borda, que aparecia como uma escada de blocos. Agora as plantas de cada bloco são divididas em quatro grupos sorteados, que somem a 150, 200, 250 e 300 m: a grama rareia aos poucos, planta a planta, medida pela placa de vídeo.
- **As árvores ficam no mapa inteiro.** São 88 mil, sorteadas em uns 7 a 11 s em segundo plano ao abrir o jogo, e aparecem até no modo mapa. O Nanite descarta na placa de vídeo as que não estão na tela.
- **O chão sem a grade:** as texturas de mato, areia e terra são fotos de 3 × 3 m repetidas como azulejos, e cada uma tem um lado um pouco mais claro que o outro. Repetidas lado a lado, desenhavam um xadrez que lembrava, nas palavras do usuário, "o RollerCoaster Tycoon". O material agora usa o **ladrilhamento aleatório em hexágonos** (Mikkelsen, 2022): o chão é coberto por hexágonos de uns 2,5 m, cada um com a textura girada e deslocada por um sorteio próprio, e as bordas misturam os vizinhos. O relevo da textura (o mapa de normais) gira junto, para a luz continuar coerente.

![Quatro vistas da base com a vegetação: a 2 km, a mata de babaçus cobrindo o mapa até a costa; a 500 m, a plataforma no meio dos babaçuais, com clareiras; a 120 m, no estuário, os babaçus ao lado do mangue rente à água; e a 150 m, a plataforma com a areia em volta sem a grade dos ladrilhos](img/cenario/vegetacao/m25-passo4d-vegetacao.jpg)

*Em cima, à esquerda, a 2 km: as árvores continuam no mapa de longe, e as clareiras mostram onde a foto tem campo e estrada. À direita, a 500 m: a plataforma no meio dos babaçuais. Embaixo, à esquerda, a 120 m: no estuário ao sul, o babaçual acima e o mangue rente à água. À direita, a 150 m: a areia em volta do pátio, sem o xadrez dos ladrilhos.*

**Como sabemos que funciona:**

- **Os testes novos conferem:**
  - blocos vizinhos somam exatamente as plantas de um bloco maior, sem costura;
  - a densidade segue o mapa, e os modelos saem na proporção dos pesos;
  - o mapa é lido na mesma orientação do material do chão;
  - nada nasce no mar, nas encostas íngremes nem no pátio;
  - as manchas fazem bosques cheios e clareiras vazias;
  - o mangue fica só na faixa baixa.
- **Os 98 testes passam.**
- **O desempenho fica entre 79 e 90 quadros por segundo** em 1920 × 1080, de 500 m a 40 m, com cerca de 770 mil touceiras em volta da câmera e as 88 mil árvores. Sem nenhuma vegetação, eram 108 a 30 m: a grama custa uns 2 ms de placa de vídeo, e o ladrilhamento aleatório, de 0,3 a 0,8 ms. A memória de vídeo fica em 4,8 GB.
- **O usuário jogou** depois da grama, das árvores e do chão novo e aprovou os três.

**Defeitos achados no caminho:**

- **A grama saía preta.** A importação da arte para a Unreal descartava as cores de vértice, o padrão do importador de FBX. O material da vegetação escurece cada folha pela cor de vértice (a sombra dentro da touceira), e sem ela lia "tudo na sombra". Valia para todo o cenário e também para os foguetes, em que a cor de vértice varia o brilho dos painéis. A correção é da arte, num PR próprio: a importação passou a trazer as cores de vértice, e a verificação confere isso.
- **A escada de blocos na borda da grama:** resolvida pelos grupos que somem a distâncias diferentes.
- **O anel em volta da câmera:** o verde do chão era mais claro e mais saturado que a grama. Ele ficou um pouco mais escuro e mais amarelo, perto do tom médio da grama vista de cima.
- **Milhares de avisos no log:** os blocos de grama são fixos (`Static`), e a Unreal não prende um componente fixo a uma raiz móvel. A raiz do ator agora também é fixa.

**O que fica para depois:**

- **O babaçual tem cara de plantação:** dentro de cada mancha, o espaçamento é muito igual. Dá para variar a densidade dentro das manchas e misturar mais babaçus jovens.
- **Uma mancha escura no mar,** perto da costa e no estuário, que já vinha do 4c2.
- **As pedras, as cercas, os postes, as placas e os contêineres** do bioma Comum ainda não estão no mapa: eles pertencem à base, e entram com os prédios.
- **A grama some no zoom out** a partir de uns 300 m. O usuário considerou aceitável agora que o chão e as árvores melhoraram.

#### 4f · O chão por regras e os rios ✅

**O que entrega:** um chão que não depende de foto, e os rios do sítio correndo no mapa.

- **O chão por regras:** com `-GroundSource=regras`, o tipo de chão de cada ponto (mato, areia ou terra) sai do relevo, e não da foto de satélite. A foto nem é tirada. O padrão continua sendo a foto, para as duas versões serem comparadas.
- **Os rios:** o rio que corre 1,3 km ao sul da plataforma e os córregos em volta, no traçado real, com o leito escavado no relevo, água que corre e encontros sem emenda. O rio deságua no mar pelo estuário.

**Por que agora:** o usuário quis comparar um chão "feito do zero" com um "pincelado em cima de uma foto". E o jogo vai deixar o jogador escolher o lugar da base em qualquer ponto da Terra, como em Surviving Mars. Alcântara é só o sítio de referência. Uma foto não serve a isso: cada sítio teria outra, com outras cores e outras nuvens. Além disso, a foto vem do Bing e não pode ir para o repositório, que é público. As regras precisam só do relevo, que o Cesium tem para o globo inteiro. O rio entrou porque o usuário quis manter "aquele riozinho que passa ali do lado", que só existia na foto.

**A ideia em palavras simples:**

- **Cada tipo de chão tem uma causa física.** `Terrain::BuildRuleGroundMaps`, em C++ puro e com testes, decide o chão de cada ponto pelo relevo, pela inclinação e pela distância até a costa:
  - **praia:** areia até uns 45 m da água, com a borda ondulada;
  - **restinga:** manchas de areia na terra baixa perto da costa, rareando terra adentro;
  - **mangue:** onde é baixo e abrigado, perto de um rio ou estuário, e não de mar aberto;
  - **encostas íngremes:** terra exposta, como as falésias de laterita;
  - **platô:** mato, com clareiras agrupadas em algumas regiões;
  - **construções:** terra batida em volta delas.

  As manchas claras e escuras vêm de ruído, no lugar do brilho da foto. O mapa sai com 2,4 m por pixel, mais fino que os 4,9 m do mapa tirado da foto, em menos de 1 s. O material do chão e a vegetação o leem do mesmo jeito que liam o da foto.
- **O traçado dos rios vem do OpenStreetMap.** `Tools/Terrain/rios.py` baixa os rios e córregos de um quadrado em volta de qualquer sítio e grava `Data/Sites/<sítio>/rios.txt`, já nos metros do jogo. A conversão usa o plano tangente do elipsoide WGS84, o mesmo do Cesium. Desenhado sobre a foto de satélite, o traçado cai em cima do rio real. Os dados do OSM são livres, sob a licença ODbL, e o arquivo traz a atribuição no cabeçalho.
- **O leito é escavado no relevo** (`Terrain::CarveRivers`, em C++ puro e com testes):
  - **traçado:** vira uma curva suave, com um ponto a cada 2,5 m;
  - **nível:** a água segue o fundo do vale, sempre descendo para a foz e nunca abaixo do mar;
  - **largura:** varia ao longo do rio e abre na foz;
  - **pontas:** uma nascente afina até sumir;
  - **encontros:** os rios são tratados do mais largo ao mais estreito, e um afluente chega em rampa ao nível do rio em que deságua;
  - **estuário:** onde o rio já está no nível do mar, o canal conta como mar (`Terrain::MergeEstuaries`), e a foz é água do mar, calma.
- **A água de todos os rios é uma superfície só** (`Terrain::BuildRiverSurface`): uma grade que cobre só onde há rio, na altura da água de cada ponto. Uma textura guarda, em cada ponto, a distância até a beira de qualquer rio, a direção da correnteza e a largura. O material `M_River` recorta a água pela beira, então dois rios que se encontram formam uma água só, e a beira é lisa, como a da praia.
- **O fluxo segue um mapa de direções:** o desenho da água é levado pela correnteza de cada ponto, mais rápida no meio que nas margens, em duas fases que se revezam, para o desenho não esticar sem fim. Nos encontros, a direção desfocada faz as correntezas virarem aos poucos. Perto da foz, o rio vai ficando igual ao mar.
- **O chão acompanha o rio:** as margens são terra molhada escura e mata ciliar, e o mar fica calmo perto dos rios, sem arrebentação no estuário.

![Seis quadros: o mapa a 3 km com o chão guiado pela foto e com o chão por regras, lado a lado; o rio a 300 m entre a mata; a confluência de um córrego com o rio a 40 m; a foz, onde o rio encontra o mar; e o rio inteiro a 1,5 km](img/cenario/terreno/m25-chao-regras-rios.jpg)

*Em cima: o mesmo trecho a 3 km, com o chão guiado pela foto (à esquerda) e por regras (à direita). As regras perdem o desenho real da base de Alcântara, como as estradas e as clareiras de obra, e ganham transições nítidas e uma lógica que serve a qualquer sítio. No meio: o rio a 300 m, com a mata ciliar, e um córrego entrando nele a 40 m, numa água só. Embaixo: a foz, onde o mar sobe pelo estuário, e o rio inteiro a 1,5 km. O vídeo [`m25-rio-fluxo.mp4`](video/m25-rio-fluxo.mp4) mostra a correnteza, já com a correção e o chão do 4g. Na confluência desta imagem, a espuma ainda sai em faixas retas: o defeito, achado depois, está no 4g.*

**Como sabemos que funciona:**

- **Os 119 testes passam,** e 11 deles são novos:
  - **as regras do chão (4 testes):** a praia, o platô e as clareiras; o mangue abrigado; as margens dos rios; as construções e a repetição;
  - **os rios (7 testes):**
    - a leitura do arquivo;
    - o leito que só desce;
    - a nascente e a foz;
    - o encontro em rampa;
    - o estuário;
    - a superfície única;
    - a distância aos rios na textura.

  Os eventos do voo dentro do jogo são iguais aos do `LaunchSim`.
- **Capturas lado a lado,** com a foto e com as regras, nas mesmas posições, de 3 km a 25 m.
- **Uma partida longa simulada:** com `-SeaTimeStart=3000`, o relógio da água começa adiantado, e o rio fica igual ao do começo.
- **O desempenho,** em 1920 × 1080 na câmera da base, em tempo de GPU sobre o rio:

  | Altura | Chão pela foto | Chão por regras | Regras sem rios (`-NoRivers`) |
  |---|---|---|---|
  | 400 m | 10,1 ms | 9,9 ms | 10,0 ms |
  | 60 m | 11,2 ms | 11,2 ms | 10,3 ms |

  As regras custam o mesmo que a foto. Os rios só pesam de perto, quando a água ocupa boa parte da tela: 0,9 ms. Os tempos de CPU dessas medidas não valem, porque um navegador aberto usava até 73% do processador.
- **O usuário jogou** a cada versão e aprovou o rio.

**Defeitos achados no caminho:**

- **As clareiras pareciam artificiais.** Na primeira versão, eram manchas redondas de areia por todo o platô. Depois ficaram alongadas, mas todas na mesma direção, como uma estampa de camuflagem. Agora são irregulares e agrupadas em algumas regiões.
- **O rio parecia uma estrada visto do alto:** água cinza-escura, largura constante e uma orla clara dos dois lados. A orla vinha do brilho da areia molhada, que só faz sentido na praia, e de uma faixa de lama.
- **Os encontros tinham emenda.** A primeira versão desenhava cada rio como uma faixa de água separada, recortada na própria beira. Nos encontros sempre sobrava uma borda: a ponta do córrego por cima do rio, uma laje inclinada num braço, uma linha entre as duas águas. Ajustar as pontas só mudava onde a emenda aparecia, e a água virou uma superfície só.
- **A foz tinha dois sistemas de água um sobre o outro.** O mar, desenhado antes de o rio ser escavado, não sabia do canal, e a arrebentação entrava no rio. Agora o mar sobe pelo estuário.
- **O fluxo desenhava barras, curvas de nível e pulsos:**
  - **barras:** um ruído de uma oitava só, com limiar alto, desenhava barras regulares, como trilhos de trem;
  - **curvas de nível:** girar a posição inteira do mundo pela direção de cada ponto desenhava linhas onduladas;
  - **pulsos:** o desenho se repetia a cada ciclo de 8 s.

  O pior apareceu só jogando. O salto que evita a repetição se acumulava com o tempo de partida e, depois de alguns minutos, passava de quilômetros. Com a direção variando, isso virava linhas. As capturas não o mostravam porque o jogo tinha só alguns segundos. A opção `-SeaTimeStart` foi criada para isso.

**O que fica para depois:**

- **O chão por regras ainda não é o padrão.** A superfície do chão (as texturas e a mistura delas) veio no 4g; escolher entre as regras e a foto continua em aberto.
- **Rios que cruzam a borda do mapa** podem dar um pequeno degrau ali, porque a grade do entorno é mais grossa (25 m).
- **De perto, os flocos da correnteza** tinham um ar desenhado, em faixas retas com zigue-zague. Era um defeito, corrigido no 4g.

#### 4g · A superfície do chão ✅

**O que entrega:** o chão da base com a cara de Alcântara, de perto e de longe.

- **Quatro chãos, no lugar de três:**
  - **mato verde;**
  - **capim seco,** o do platô na estiagem;
  - **areia;**
  - **laterita,** a terra vermelha das falésias de Alcântara, no lugar de um barro bege genérico.
- **Bordas naturais:** onde dois chãos se encontram, a areia e a terra aparecem entre os tufos do mato, e não num degradê borrado.
- **Desenho em todas as distâncias:** a 250 m, o chão era uma cor lisa. Agora tem manchas claras e escuras, moitas de capim seco e textura.
- **O fluxo do rio sem faixas:** a espuma da correnteza saía em faixas retas, com um zigue-zague, a oeste da plataforma.

**Por que agora:** o usuário achava o chão com cara de "jogo de 2001", com os modelos 3D parecendo "um objeto em cima de um png". O 4f tirou a foto de satélite e deixou o chão inteiro nas nossas mãos. Faltava a superfície: o que se vê em cada ponto.

**A ideia em palavras simples:**

- **O verdor é uma regra, como o tipo de chão.** `Terrain::BuildRuleGroundMaps` calcula, além do tipo, o quanto o mato de cada ponto está verde, e o guarda num quarto canal do mapa. A regra é a da estiagem do Maranhão:
  - **verde:** nos vales, onde a água do chão se junta, perto dos rios e no mangue;
  - **seco:** nos altos e na terra arenosa da restinga.

  Um vale é medido comparando a altura do ponto com a média de um anel de 200 m em volta. Manchas de ruído, de 30 a 350 m, quebram o que nenhuma regra explica. Do mapa tirado da foto, o verdor sai sempre cheio, e o modo foto fica todo verde.
- **Texturas mais próximas do lugar.** São quatro da Poly Haven, todas de domínio público (CC0): `leafy_grass` (mato), `withered_grass` (capim), `coast_sand_01` (areia) e `red_laterite_soil_stones` (laterita). De cada uma vêm a cor, o relevo e a altura. O `Tools/Effects/baixar_texturas.sh` junta a altura à cor, no canal alfa, para o material ler as duas numa leitura só.
- **A mistura pela altura.** Cada chão ganha uma nota em cada ponto: o peso dele no mapa mais a altura da textura ali. Só os chãos com nota perto da maior se misturam. No meio do mato, o mato ganha sempre. Na beira de uma clareira, onde os pesos se igualam, ganha o mais alto naquele ponto: o tufo de capim ou a pedra da laterita. Antes, a borda era a média dos dois.
- **Manchas que não dependem da distância.** As texturas da Poly Haven só têm detalhe miúdo, que de longe vira uma cor só. Uma textura de ruído nossa (`Tools/Effects/ruido.py`) tem manchas de todos os tamanhos e se repete sem emenda. O material a lê em três escalas, de 14, 61 e 437 m. As manchas fazem três coisas:
  - clareiam e escurecem o chão;
  - entortam a troca entre o verde e o seco, que vira moitas;
  - recortam a borda entre o mato e a terra ou a areia.
- **Três leituras de cada textura:** a de sempre; uma três vezes mais fina, perto da câmera; e uma 14 vezes maior, de 80 m em diante. A leitura grande põe o desenho da textura em tamanho de moita.

![Antes e depois, lado a lado, a 1 km, 250 m e 60 m de altura: antes, um verde liso com manchas de areia borradas; depois, mato verde e capim seco em manchas, clareiras de laterita vermelha com a borda recortada e textura até a 250 m](img/cenario/terreno/m25-superficie-chao.jpg)

*O mesmo lugar antes (à esquerda) e depois (à direita), a 1 km, 250 m e 60 m de altura. A 1 km, o capim seco cobre os altos, e as clareiras são de laterita. A 250 m, onde antes havia uma cor lisa, há moitas de capim e manchas. A 60 m, a diferença é menor: de perto, quem dá vida ao chão continua sendo a grama 3D.*

**O defeito do rio.** No jogo, a espuma da correnteza saía em faixas retas de dezenas de metros, com um zigue-zague, como na imagem do 4f. Um quadro de depuração, que pintava só os flocos, mostrou que até eles saíam em fileiras retas, todas na mesma direção. O ruído não mudava ao longo de um eixo do mundo.

O ruído sorteia um valor para cada canto de uma grade, a partir da posição, com uma conta de inteiros sem sinal. A conversão `uint2(int2(i))` deveria passar a coordenada a inteiro e depois a inteiro sem sinal. O compilador da placa de vídeo juntava as duas conversões numa só, de número quebrado direto para sem sinal, e toda coordenada negativa virava zero. O rio fica a oeste da plataforma, onde o X é negativo.

A correção usa `asuint`, que lê os bits do inteiro sem converter o valor. O mar usa a mesma conta e ficou corrigido junto. A leste da plataforma, com as coordenadas positivas, ele sai idêntico.

**Como sabemos que funciona:**

- **Os 120 testes passam,** e um deles é novo: o verdor é maior na beira de um rio e no fundo de um vale do que no platô.
- **Capturas antes e depois** nas mesmas posições, de 1 km a 15 m, e da praia, da plataforma e do rio.
- **O rio de perto,** num vídeo com a partida adiantada (`-SeaTimeStart=3000`): os flocos espalhados e curtos, levados pela correnteza.
- **O desempenho,** em 1920 × 1080 na câmera da base, no mesmo percurso do 4f:

  | Altura | Antes (4f) | Depois |
  |---|---|---|
  | 400 m | 9,9 ms | 10,4 ms |
  | 60 m | 11,2 ms | 10,9 ms |

  As leituras de chãos com peso zero são puladas, e a maior parte da tela tem só um ou dois chãos. O custo fica em uns 0,5 ms de longe e some de perto.
- **O usuário jogou** e aprovou: "era exatamente isso que eu queria".

**Defeitos achados no caminho:**

- **A laterita saiu rosa.** A exposição automática clareia a cena, e a cor de 0,56 de vermelho virava salmão. Ficou num marrom avermelhado mais escuro.
- **O capim seco virava manchas lisas como camuflagem.** O verdor das regras varia em centenas de metros, e a troca entre o verde e o seco era uma faixa lisa. As manchas de ruído recortam a troca em moitas.
- **A altura da grama não dava manchas.** A primeira ideia foi usar a altura da textura do mato, lida em tamanho grande, como fonte de manchas. Mas ela só tem detalhe miúdo e, de longe, vira um cinza constante. Daí a textura de ruído própria.

**O que fica para depois:**

- **A vegetação ainda é quase toda babaçu.** O interior vai virar um mosaico de ambientes (mata ciliar, babaçual em uns 30%, capoeira e campo sujo), feito por um gerador de biomas que sirva a qualquer sítio. Feito no 4h.
- **O modo foto fica todo verde,** porque a foto não diz o verdor. É mais um motivo para as regras virarem o padrão.
- **A memória de vídeo subiu uns 230 MB,** mais do que as texturas novas explicam. Falta investigar.

#### 4h · O gerador de biomas e as espécies ✅

**O que entrega:** o mapa da base deixa de ser um babaçual contínuo e vira o mosaico que Alcântara é.

- **Os ambientes:**
  - **mata ciliar:** buritis e touceiras de juçara ao longo dos rios;
  - **babaçual:** em manchas, com 30% do interior;
  - **capoeira:** a mata secundária, com embaúba, tucum, arbustos e babaçus jovens;
  - **campo sujo:** nos altos mais secos;
  - **borda das clareiras:** com a vegetação que coloniza a terra aberta;
  - **mangue e restinga:** como antes.
- **Sete espécies novas,** com as fontes no contrato:
  - **mata ciliar:** o buriti e a juçara;
  - **capoeira:** o tucum, a embaúba, o ipê-amarelo (florido e com folhas) e um arbusto;
  - **babaçu:** dois jovens e dois de porte médio, que tiram do babaçual o ar de plantação.
- **Duas correções nos rios:**
  - **um córrego flutuava:** o que sai pela borda norte do mapa tinha a água 10 m acima do vale;
  - **a câmera despencava:** ao cruzar um rio, ela caía até o fundo do leito.

**Por que agora:** com o chão novo do 4g, o babaçu cobrindo o mapa inteiro virou o que mais destoava; o usuário o achou "muito esquisito". E o jogo vai ter a Terra inteira como escolha de sítio. Por isso a vegetação não podia ser escrita à mão para Alcântara: precisava de um gerador que "arborize" qualquer terreno a partir de regras e de dados. A decisão de que o babaçual fica com 30% do interior foi do usuário.

**A ideia em palavras simples:**

- **O código conhece regras; o sítio, os dados.** O arquivo `Data/Sites/Alcantara/biomas.txt` lista os ambientes do sítio, a regra de cada um e as camadas de vegetação de cada ambiente: as espécies, o espaçamento, a densidade, a inclinação máxima e as manchas. Um sítio novo, como Kourou ou Baikonur, pede outro arquivo, e não código novo. `Terrain::LoadBiomeSet` lê o arquivo e aponta o número da linha de qualquer erro.
- **As regras, as mesmas em qualquer lugar.** `Terrain::BuildHabitatMap`, em C++ puro e com testes, decide o ambiente de cada ponto pelo que o terreno já sabe: o mapa de tipos de chão e o verdor do 4g, a altura, a distância à costa e a distância aos rios:
  - **mangue:** mato baixo perto de água abrigada;
  - **restinga:** areia baixa perto da costa;
  - **mata ciliar:** mato até 60 m da beira de um rio;
  - **borda das clareiras:** onde a terra se mistura ao mato.
- **O interior é dividido por frações.** O mato que sobra é repartido entre os ambientes "interior", na ordem do arquivo: o campo sujo pega os 20% mais secos (pelo verdor), o babaçual pega 30% em manchas de um ruído de 450 m, e a capoeira fica com o resto. O limiar de cada um sai da soma ordenada dos pontos, então a fração é exata, e um teste a mede. A troca entre um ambiente e outro é suave, em poucos metros.
- **Onde a vegetação toca:**
  - **construções:** nenhuma árvore a menos de 40 m do pátio;
  - **rios:** nada nasce no leito nem na margem que fica sob a água, até 2 m além da beira;
  - **encostas íngremes:** só arbustos;
  - **clareiras:** a borda tem arbustos e jovens, e o miolo fica aberto.
- **As espécies vêm do mesmo gerador de flora.** O buriti usa a palmeira de leque da carnaúba. A juçara e o tucum usam uma palmeira pinada de touceira nova, com pinas que pendem (a juçara) ou saem em vários planos (o tucum), anéis de espinhos e o cone de raízes. A embaúba ganhou folhas palmadas e uma copa em candelabro. O ipê tem duas formas, a florida, amarela e sem folhas, da estiagem de agosto a outubro, e a com folhas; o clima, no próximo passo, vai escolher entre elas. Hoje o mapa usa a com folhas.

![O mapa de ambientes de Alcântara, com o norte em cima: a costa a leste, o rio ao sul da plataforma com a mata ciliar em azul, manchas de babaçual em verde escuro, a capoeira em verde claro, o campo sujo em amarelo e as clareiras; embaixo, três vistas do jogo a 45 m: a capoeira, o campo sujo e a mata ciliar](img/cenario/vegetacao/m25-biomas.jpg)

*Em cima, o mapa de ambientes que o jogo gera ao abrir, gravado com `-DumpHabitats`: a mata ciliar acompanha os rios, o babaçual forma manchas, e o campo sujo fica nos altos secos. Embaixo, os três ambientes do interior no jogo, a 45 m: a capoeira, com tucuns, embaúbas, arbustos e babaçus jovens; o campo sujo, aberto; e a mata ciliar, com buritis e touceiras de juçara na beira do rio.*

![As espécies novas, renderizadas no Blender para a revisão: buritis, touceiras de juçara, tucuns, embaúbas, ipês floridos e com folhas, os babaçus jovens e de porte médio, e duas vistas de cima, a beira de rio e a capoeira](img/cenario/vegetacao/m25-especies.jpg)

*As espécies novas, nas imagens de revisão do `Tools/Art/import.sh --review`. A pessoa de 1,7 m ao lado dá a escala.*

**Os dois defeitos dos rios:**

- **O córrego que flutuava.** Um córrego nasce dentro do mapa, sai pela borda norte e deságua, fora dele, num rio maior. O relevo do mapa só existe dentro do mapa: fora, a leitura do "fundo do vale" devolvia a altura da borda. O rio de fora ficava com um nível inventado, e a regra de que o nível sempre desce para a foz o empurrava rio acima, para o córrego inteiro: a água ficava 10 m acima do vale real, atravessando as árvores, e o vale aparecia ao lado como uma faixa de terra. Agora, um ponto do rio fora do relevo herda o nível do ponto de dentro mais próximo, e um encontro de rios fora do relevo não vale. O defeito vinha do 4f, mas só apareceu com as árvores do 4h nascendo no vale.

  ![O mesmo córrego, perto da borda norte do mapa, antes e depois: antes, a água corre ao lado do vale, acima do chão, com as árvores atravessando-a; depois, a água fica no fundo do vale](img/cenario/terreno/m25-corrego-borda.jpg)

- **A câmera que despencava nos rios.** A superfície da água não tinha colisão, e o raio que a câmera da base usa para achar o chão parava no fundo do leito, 2 a 4 m abaixo dela. Agora a água do mapa tem uma colisão só de consulta, no canal desse raio: a câmera passa por cima da água.

**Como sabemos que funciona:**

- **Os 125 testes passam,** e 5 deles são novos:
  - **o arquivo:** a leitura do `biomas.txt`, com os erros apontados na linha;
  - **as frações:** o campo sujo, o babaçual e a capoeira com 20%, 30% e 50% do interior, com 2% de tolerância, e o campo sujo nos pontos mais secos;
  - **a mata ciliar:** na beira do rio, e nada no leito;
  - **o arquivo de Alcântara:** válido, com os ambientes combinados e o babaçual com 30%;
  - **o rio que sai do relevo:** com o nível do próprio vale. Este teste falha no código antigo.
- **No jogo,** o babaçual fica com 15,7% do mapa, que são 30% do interior, e o mapa de ambientes sai em 0,2 s.
- **Os modelos** passam na verificação do contrato (`VERIFICACAO: OK`), e as imagens de revisão foram olhadas uma a uma.
- **O desempenho,** em 1920 × 1080 na câmera da base, no percurso do 4f, com 466 mil árvores no mapa (eram 88 mil):

  | Altura | Antes (4g) | Depois |
  |---|---|---|
  | 400 m | 10,4 ms | 11,2 ms |
  | 60 m | 10,9 ms | 11,4 ms |

  A maior parte das árvores novas são arbustos da capoeira, e o Nanite descarta na placa de vídeo os que não aparecem.
- **O usuário jogou,** achou o rio que flutuava e a câmera que caía, e aprovou as correções.

**Defeitos achados no caminho:**

- **A capoeira saiu rala,** quase um pasto. A capoeira de verdade é um matagal fechado de 3 a 10 m; os arbustos passaram de um a cada 7 m para um a cada 4 m.
- **A restinga contava o fundo do mar,** onde também há areia. Agora ela só existe em terra.
- **A embaúba saiu um álamo,** cheia de folhas pequenas ao longo do tronco. Ganhou a copa em candelabro, com os galhos todos saindo do topo do tronco e as folhas em rosetas nas pontas.
- **As copas da embaúba e do buriti saíam esbranquiçadas.** Não era a cor: com o Sol a 81°, as folhas grandes e horizontais refletiam o Sol direto para a câmera da base, que olha de cima. O material da vegetação ganhou um brilho especular por espécie, e essas duas folhas ficaram foscas.

**O que fica para depois:**

- **O clima e o tempo,** num PR próprio: o calendário, as estações (o verdor e o ipê florido na estiagem), o tempo de cada dia e o efeito dele nos lançamentos. Feito no 4i.
- **A embaúba ainda é um pouco mais clara** que o resto da capoeira.
- **A espécie de embaúba de Alcântara** e os arbustos das capoeiras de lá não foram achados nas fontes: as medidas são de *Cecropia pachystachya*, e o arbusto é genérico.

#### 4i · O clima e o tempo ✅

**O que entrega:** o jogo passa a ter uma data, e Alcântara, um clima.

- **O calendário:** a partida começa em 01/01/2026, e um dia dura 30 s na velocidade 1×. A data e o tempo do dia aparecem no alto da tela. P pausa; 1, 2 e 3 escolhem 1×, 2× e 4×. O relógio para na contagem e no voo, que têm o próprio tempo.
- **As estações:** o capim seca na estiagem, de julho a dezembro, e reverdece nas chuvas, de janeiro a junho. Os ipês florescem de agosto a outubro.
- **O tempo de cada dia,** visível: céu limpo com sombras de nuvens correndo pelo chão, céu fechado com a luz difusa e sem sombras, chuva com riscos perto da câmera e o chão molhado, e relâmpagos nos temporais.
- **O tempo decide os lançamentos.** O pré-voo mostra a chance de lançar hoje e nos três dias seguintes. Com o tempo do dia fora dos limites, a confirmação adia o lançamento para o dia seguinte e diz o motivo. O vento do dia entra na simulação do voo.

**Por que agora:** o gerador de biomas (4h) pediu um clima para escolher a vegetação de cada sítio, e o GDD já previa o tempo como a causa natural de uma contagem parada. O usuário quis tudo junto, num PR só, com um dia de 30 s e uma previsão com probabilidades.

**A ideia em palavras simples:**

- **O clima é um dado do sítio.** `Data/Sites/Alcantara/clima.txt` traz as médias de cada mês: a chuva, os dias de chuva, a temperatura, a nebulosidade, os dias de trovoada e o vento na superfície e a 12 km. Os números são as normais do INMET de São Luís (1991–2020), arredondados.
- **O tempo de cada dia é sorteado do clima** (`Weather::FWeatherGenerator`, em C++ puro, no módulo `VehicleSim`). O sorteio é uma cadeia: um dia de chuva puxa outro, e mesmo assim, ao longo dos anos, a fração de dias de chuva de cada mês é a do clima. A mesma semente dá sempre o mesmo tempo, dia a dia.
- **A previsão perde certeza com a antecedência.** No dia, ela quase acerta; a cada 2,5 dias, perde metade da habilidade e pende para a média do mês, e a margem do vento cresce. A chance de lançar junta as regras de tempo do veículo como chances: vento, rajadas, vento em altitude, trovoada, teto e chuva forte.
- **O vento entra no voo.** A velocidade em relação ao ar, que já descontava a rotação da Terra, desconta também o vento do dia na altitude do foguete. Ele vale o da superfície até 1 km, sobe até o de altitude a 12 km e some acima de 25 km. Sem vento, o voo é o mesmo de antes, bit a bit.
- **O tempo na tela vem quase de graça:**
  - **sombras das nuvens:** desenhadas no próprio material do chão, com a textura de ruído das manchas, levada pelo vento;
  - **céu fechado:** a luz direta do Sol cai a 3%, e a do céu sobe na mesma medida, então a cena fica difusa sem escurecer de mais;
  - **chuva:** uma caixa de riscos que segue a câmera e desce com a chuva;
  - **estações:** o verdor do mês soma-se ao do chão, e as camadas do `biomas.txt` ganharam `meses=`, o que troca o ipê com folhas pelo florido.

![Quatro vistas do mesmo trecho em dias diferentes: um céu limpo com sombras de nuvens soltas, um dia nublado de luz difusa, a estiagem com o capim seco e um ipê florido, e um dia de chuva de perto, com o chão molhado](img/cenario/clima/m25-clima-tempo.jpg)

*O mesmo trecho de capoeira em quatro dias da mesma partida: 12 de abril, com o céu limpo e sombras de nuvens soltas; 11 de fevereiro, nublado, com a luz difusa; 9 de outubro, na estiagem, com o capim seco e um ipê florido; 8 de janeiro, com chuva e o chão molhado.*

**Como sabemos que funciona:**

- **Os 134 testes passam,** e 9 deles são novos:
  - **o calendário;**
  - **a leitura do clima;**
  - **o sorteio:** em 30 anos, os dias de chuva de cada mês batem com o clima, e chove mais depois de um dia de chuva;
  - **a previsão:** no dia, acerta mais de 90% das vezes, e de longe fica perto da média do mês;
  - **as regras e a chance de lançar:** maior na estiagem que nas chuvas;
  - **o perfil de vento;**
  - **as estações;**
  - **o painel do pré-voo;**
  - **o voo com vento:** o vento contra aumenta o Max-Q, e o a favor diminui.
- **Os eventos do voo dentro do jogo saem iguais aos do `LaunchSim`** sem vento (`-AutoLaunch`) e com o vento de um dia (`-AutoLaunchWeather`, comparado com `LaunchSim --wind`).
- **O desempenho,** em 1920 × 1080 na câmera da base, no percurso do 4f: 10,5 ms de GPU a 400 m num dia limpo e 10,4 ms num de chuva, contra 11,2 ms antes do tempo. A diferença está dentro do ruído da medida.
- **O usuário jogou** e aprovou o começo. A chuva ainda vai ser refinada.

**Defeitos achados no caminho:**

- **As sombras das nuvens custavam 4,7 ms.** A primeira versão era uma função de luz no Sol, que escurecia também as árvores. A Unreal a desenha como uma passada pela tela inteira; o atlas de funções de luz, que a deixaria barata, só serve às luzes locais. Ela foi para o material do chão.
- **A chuva não aparecia.** As gotas, animadas pelo deslocamento de vértices do material, ficavam paradas no topo da caixa, acima da câmera. O sorteio de cada gota no material (`PerInstanceRandom`, depois `PerInstanceCustomData`) não compilava no material translúcido, e a Unreal o trocava pelo material padrão. A versão final não depende de nenhum dos dois.
- **Um dia de chuva parecia um de sol.** O céu da Unreal é iluminado pelo próprio Sol: com o Sol mais fraco, a luz do céu caía junto, e a exposição automática devolvia o dia claro, com as sombras nítidas. Daí a luz do céu subir quando a do Sol cai.
- **Os riscos de chuva saíam brancos.** A luz própria deles não depende da cena, e a exposição automática, num jogo com o Sol a 10 lux, a amplia muito. O tom foi achado pela imagem.

**O que fica para depois:**

- **Refinar a chuva:** ela ainda parece uma caixa de riscos perto da câmera. Feito no 4j.
- **O dia e a noite:** o Sol continua fixo. Com 30 s por dia, o ciclo seria um piscar; ele precisa de um ritmo próprio.
- **A previsão usa o voo calmo:** o perfil sugerido e a previsão do pré-voo não consideram o vento do dia, só o voo.

#### 4j · A chuva de verdade e o nevoeiro ✅

**O que entrega:** a chuva da vista da base deixa de parecer uma caixa de riscos colada na câmera e o sistema de tempo ganha o nevoeiro.

- **Chuva comum e temporal diferentes:** num temporal cai muito mais água, e a tela mostra isso. A chuva comum é rala e quase reta. O temporal é denso, com gotas mais rápidas e inclinadas pelo vento e pelas rajadas.
- **Gotas finas e azuladas,** do tamanho real, que a perspectiva diminui com a distância. Elas esmaecem ao fundo, e cada uma tem o seu brilho. Ao bater no chão, respingam: um pingo claro que estoura e um anel que se abre, na plataforma e na água dos rios.
- **A chuva no mundo, e não na tela:** ela fica sobre o ponto que a câmera olha, do chão para cima, e cai na diagonal do vento do dia.
- **De longe, neblina:** ao afastar o zoom, os respingos somem primeiro, depois as gotas, e a chuva vira uma neblina cinza sobre o chão, densa no temporal e leve na chuva comum. No modo mapa ela fica como um véu, e o mapa continua legível.
- **O nevoeiro** é mais um céu do sorteio. Cada sítio diz quantos dias de nevoeiro tem por mês; Alcântara tem zero, porque lá o mar é quente e o nevoeiro é raro. Ele fica para os sítios futuros. A neve vem depois, porque pede mudanças no chão.
- **Para testar:** `ov.Weather <céu>` agora vale nos dias seguintes, até `ov.Weather auto`. Antes, o tempo sorteado voltava em 30 s, no meio da análise.

**Por que agora:** o 4i deixou a chuva como uma primeira versão, e o usuário pediu para refiná-la antes de seguir.

**A ideia em palavras simples:**

- **Quanto chove na tela é uma conta testada:** `Weather::RainAtGround`, em C++ puro, dá a intensidade, a velocidade de queda e o vento das gotas. A chuva comum vai de 0,04 (garoa) a 0,6; o temporal, de 0,7 a 1. Antes, 15 mm de chuva davam 0,75 e um temporal, 1: quase a mesma coisa.
- **As gotas são montadas uma vez só,** ao abrir o jogo: até 80 mil riscos finos, com 160 mil números por instância, e nunca refeitos.
  - **Quantidade:** cada gota tem um número de ordem, e o material desenha só as que ficam abaixo da intensidade.
  - **Vento:** a caixa inteira gira para a direção da queda.
  - **Velocidade:** a caixa estica, e os riscos ficam mais longos.
  - Refazer as gotas na troca do tempo travava a tela.
- **A caixa fica assentada no chão,** sob o ponto que a câmera olha. Até 60 m de distância, ela e as gotas têm o tamanho real; além disso, crescem com o zoom e continuam ocupando cerca de um pixel na tela. Entre 150 e 500 m de distância, as gotas somem aos poucos.
- **Os respingos** são quadrados de 50 cm deitados no chão, cada um com um instante, um período e uma semente próprios: o pingo nasce num ponto sorteado a cada ciclo, e juntos fervem sem ritmo visível. Eles pousam no chão pelo mesmo raio da câmera da base, alguns por quadro, e só aparecem de perto.
- **A neblina é a névoa do terreno da base:** com chuva, ela começa junto da câmera, numa camada baixa e cinza, e a densidade cai com a distância. Assim o caminho até o chão atravessa a mesma espessura de neblina em qualquer zoom. O nevoeiro usa a mesma névoa, mais clara e mais densa de perto.
- **O nevoeiro no sorteio:** a chave opcional `nevoeiro=<dias>` no `clima.txt` diz quantos dias de nevoeiro o mês tem. Ele só cai em dia sem chuva, com o teto entre 30 e 200 m e o vento a 40%. A regra de teto já adia o lançamento, e a previsão do pré-voo o considera. O sorteio dele usa números separados: um sítio sem nevoeiro sorteia os mesmos dias de antes.

![Quatro vistas da plataforma: uma chuva comum de perto, com gotas ralas; um temporal de perto, com gotas densas e inclinadas pelo vento; o temporal visto de 1 km, como neblina sobre a mata e a costa; e um dia de nevoeiro visto de 250 m, com o fundo sumindo num véu claro](img/cenario/clima/m25-chuva-nevoeiro.jpg)

*A plataforma em quatro tempos: chuva comum de perto (15 mm, vento de 2 m/s); temporal de perto (40 mm, as gotas inclinadas pela média do vento e das rajadas); o temporal de 1 km, onde as gotas já sumiram e a chuva é neblina; e o nevoeiro, que fica para os sítios que o têm (aqui forçado com `ov.Weather nevoeiro`).*

**Como sabemos que funciona:**

- **Os 136 testes passam,** e 2 deles são novos:
  - **a intensidade da chuva:** o temporal mais fraco fica acima da chuva mais forte sem trovoada, e as gotas do temporal caem mais rápido;
  - **o nevoeiro:** Alcântara não tem nenhum dia dele em dez anos; um sítio com 6 dias por mês tem entre 5 e 7, sempre com o teto baixo, e o lançamento é adiado pelo teto.
- **Os eventos do voo dentro do jogo saem iguais aos do `LaunchSim`.**
- **A troca do tempo não trava:** com o relógio a 4×, em nove dias de temporal, chuva e céu limpo, o pior quadro de cada troca ficou entre 27 e 48 ms. Antes, a chuva era refeita até 16 vezes por segundo na troca.
- **O desempenho,** em 1920 × 1080 na câmera da base, a 400 m e a 40 m, numa medida curta que inclui o carregamento: 15,3 ms de GPU no temporal contra 15,9 ms no céu limpo, e 1,8 ms a mais na thread de desenho (13,6 contra 11,8 ms).
- **O usuário jogou** e aprovou a chuva e o nevoeiro, depois de cinco rodadas.

**Defeitos achados no caminho:**

- **A chuva parecia uma sobreposição da tela.** A caixa de gotas seguia o olho e sumia acima de 250 m. A segunda versão a pôs no chão, mas cresceu as gotas com o zoom até o tamanho de qualquer distância ser o mesmo, e os respingos se viam de longe. A versão final usa o tamanho real de perto, e de longe a neblina.
- **O anti-serrilhado temporal (TSR) apagava os riscos em movimento.** Ele não sabia que as gotas translúcidas se mexem e as misturava aos quadros anteriores. O material ganhou a velocidade do translúcido e o "responsive AA".
- **O brilho das gotas dependia do dia.** Um tom fixo saía branco num dia e escuro sobre a plataforma no outro, por causa da exposição automática. A cor agora é dividida pela exposição da câmera (o nó `EyeAdaptation`).
- **O semicírculo no modo mapa.** A primeira neblina começava a uma distância fixa da câmera, e de longe essa borda virava um arco escuro no chão. A névoa agora começa na câmera.
- **De longe, a tela ficava toda cinza.** Com uma densidade fixa, o caminho até o chão de 2 km atravessava neblina demais. A densidade passou a cair com a distância, e no modo mapa ganhou um valor próprio.
- **O temporal tinha sombras nítidas.** O 4i baixava o Sol a 3% e subia a luz do céu, mas ela é captada do próprio céu, que escurece junto com o Sol, e a proporção entre os dois não caía o bastante. Sob as nuvens, agora a sombra cai a 10% (`ShadowAmount`) e o disco do Sol cresce de 0,5° para 5° (`LightSourceAngle`), o que espalha a borda dela; com poucas nuvens, a sombra continua nítida.
- **A primeira chuva da partida dava um quadro de 82 ms.** Os 6.000 raios contra o chão dos respingos saíam de uma vez. Agora saem 600 por quadro.

**O que fica para depois:**

- **A neve:** pede o chão coberto e a vegetação com neve, além das gotas lentas.
- **A chuva nas outras câmeras:** no voo, as gotas ainda seguem o olho, como antes, e os respingos só existem na vista da base.

### Arte · O galpão de integração ✅ modelo pronto

**O que entrega:** a primeira construção da base, nos três níveis do GDD. É o galpão onde o foguete é montado deitado, como na SpaceX, antes de sair num berço sobre trilhos até a plataforma, onde é erguido. Cada nível é um modelo:

- **nível 1:** um galpão de 42 m, com uma baia para lançadores pequenos, de uns 20 m;
- **nível 2:** soma o galpão principal, de 96 × 44 m, com duas baias para o Kestrel 9 e uma ponte rolante, e um prédio de apoio nos fundos;
- **nível 3:** soma o galpão pesado, de 150 × 54 m e 36 m de altura, para foguetes de três núcleos lado a lado, com uma passarela coberta até o principal.

![O galpão de integração no nível 3: o galpão pequeno na frente, o principal e o pesado atrás, os portões abertos com as folhas na cor da empresa e os trilhos saindo para o pátio](img/base/galpao/m25-galpao-integracao.jpg)

*O nível 3, numa renderização de revisão do Blender: os três galpões, os prédios de apoio e os trilhos que seguem para a plataforma.*

**Por que agora:** o terreno, a vegetação, o mar e o tempo da base estão prontos, e a base ainda não tem nenhuma construção. O galpão de integração vem primeiro porque é o par da plataforma: é dele que o foguete sai para voar.

**A ideia em palavras simples:** o complexo cresce no mesmo terreno, sem demolir nada. Um gerador monta os três níveis com as mesmas funções e o mesmo sorteio, então o galpão pequeno do nível 1 sai idêntico dentro do nível 3: trocar um modelo pelo do nível seguinte só acrescenta peças. As medidas partem do foguete, como na plataforma: o Kestrel 9 deitado, com o casco e o conduíte, define a altura do berço, a largura das baias e o tamanho do portão. As construções têm a cara da empresa do jogador, e não a de um centro real: materiais neutros e três cores que o jogo vai trocar (a primária nas folhas do portão e na faixa sob o beiral, a secundária no rodapé e nos prédios de apoio, a de destaque na ponte rolante e nos guarda-corpos), mais pontos de encaixe para o logotipo na fachada e no telhado. O portão fica sempre aberto, e o interior é modelado no que se vê por ele: os berços, as plataformas de trabalho, os pórticos de aço e a ponte rolante.

**Como sabemos que funciona:**

- **O foguete cabe:** o gerador confere, em cada baia, que o foguete passa pelo portão com folga de 1 m de cada lado e por cima, cabe no comprimento do galpão e não encosta em nada. As selas do berço ficam a 2 cm do casco.
- **A importação na Unreal** confere os limites de cada nível, o fundo da laje, a altura máxima, a posição de cada ponto de encaixe (as baias e os logotipos) e os materiais.
- **As imagens de revisão** mostram os três níveis do mesmo ponto de vista, o interior pelo portão, com o Kestrel 9 deitado numa baia, e a baia do galpão pequeno.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#galpão-de-integração).

**Defeito achado no caminho:** na primeira imagem, as laterais dos galpões pareciam lisas, sem a telha e sem a faixa da empresa. O forro de dentro estava 20 cm para fora da parede, e não para dentro, e cobria tudo.

**Refeito por geração (17/12/2026):** na primeira versão, cada nível era o anterior com mais galpões. Depois da bancada de teste, as construções passaram a mudar de cara a cada nível, e o galpão foi refeito assim:

- **nível 1:** uma tenda de lona apoiada em contêineres empilhados, que também são as oficinas;
- **nível 2:** os galpões de aço, agora com dutos, oficinas, motores à espera e uma cabine de controle suspensa;
- **nível 3:** cascas brancas com arcos de luz, fachada de vidro, robôs em volta do foguete e um átrio com jardim.

![O galpão de nível 1: a tenda em arcos sobre os contêineres, com a boca aberta e os trilhos saindo](img/base/galpao/m25-galpao-n1.jpg)

*O nível 1, onde o primeiro foguete da empresa é montado.*

![O galpão de nível 3 por dentro: o foguete pesado de três núcleos sob os arcos de luz, com os pórticos de inspeção e os robôs](img/base/galpao/m25-galpao-n3-dentro.jpg)

*O nível 3 por dentro, com a maquete do foguete pesado.*

As baias e os trilhos ficam no mesmo lugar nos três níveis, então o foguete não muda de posição quando o galpão sobe de nível. Uma conferência nova garante que nada fica no caminho dele até a ponta do pátio.

**O que fica para depois:** pôr o galpão no mapa da base, perto da plataforma e com os trilhos até ela, e trocar as cores pelas da empresa. Os dois estão pedidos ao código no contrato. As luzes de dentro ficam para quando houver a noite.

### Arte · A fábrica ✅ modelo pronto

**O que entrega:** a segunda construção da base, nos três níveis do GDD. É onde os estágios do foguete são feitos, antes de seguirem para o galpão de integração:

- **nível 1:** uma oficina de 48 m, que monta estágios pequenos com peças compradas, e o pátio onde elas chegam em contêineres;
- **nível 2:** soma a fábrica de tanques, de 120 × 60 m, e uma torre de 46 m onde o tanque do Kestrel 9 é soldado em pé;
- **nível 3:** soma a linha de produção, de 180 × 68 m, com robôs e estações em sequência, uma torre de 68 m para foguetes pesados e um almoxarifado.

![A fábrica no nível 3: a oficina na frente, a fábrica de tanques e a linha de produção com o telhado em dente de serra, e as duas torres de solda](img/base/fabrica/m25-fabrica.jpg)

*O nível 3, numa renderização de revisão do Blender: a oficina na frente, os dois galpões em dente de serra e as torres de solda, com os portões abertos.*

**Por que agora:** é o passo anterior ao galpão de integração na vida do foguete. Com as duas construções, o caminho fica completo no mapa: a fábrica faz os estágios, o galpão os junta, e a plataforma lança.

**A ideia em palavras simples:** um tanque de foguete é uma pilha de anéis de alumínio soldados, com uma tampa abaulada em cada ponta. O modelo mostra esse caminho: as chapas chegam pelo pátio dos fundos, viram anéis, os anéis são soldados uns nos outros, deitados nos galpões ou em pé na torre, e o estágio pronto sai pela frente, sobre trilhos. O telhado em dente de serra é o das fábricas clássicas, com uma fileira de janelas em cada dente para a luz do dia entrar; no jogo, ele e as torres servem para reconhecer a fábrica de longe. Como no galpão, cada nível contém o anterior, e as cores são as da empresa do jogador.

**Como sabemos que funciona:**

- **O estágio cabe:** o gerador confere, em cada linha, que o estágio passa pelo portão com 1 m de folga e não encosta em nada. O tanque da torre do nível 2 tem as medidas do 1º estágio do Kestrel 9.
- **Cada nível contém o anterior:** as peças de um nível foram procuradas, uma a uma, no nível seguinte.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#fábrica).

**Defeito achado no caminho:** nas primeiras imagens, os tanques pareciam uma fila de bolhas, e os anéis abertos, esferas. O sombreamento suave atravessava as soldas e as bordas. Agora cada superfície é uma peça, e as quinas ficam duras.

**Refeita por geração (17/12/2026):** como o galpão de integração, a fábrica deixou de ser só o nível anterior com mais prédios:

- **nível 1:** uma oficina de fundo de quintal, num barracão velho de alvenaria, onde a máquina mais importante é a calandra, que enrola a chapa no anel do tanque;
- **nível 2:** a fábrica industrial, de dente de serra e torre de solda, agora com luzes, dutos e bancadas;
- **nível 3:** tudo branco e automático, com robôs, impressoras 3D de metal que fazem domos e anéis, e torres de vidro com treliça diagonal.

![A oficina de nível 1 por dentro: o pórtico de mão sobre o estágio pequeno, as bancadas e a calandra ao fundo](img/base/fabrica/m25-fabrica-n1.jpg)

*O nível 1: o primeiro estágio da empresa é feito à mão.*

![As impressoras 3D de metal do nível 3, cada uma com um domo ou um anel a meio caminho, sob o teto branco](img/base/fabrica/m25-fabrica-n3-impressoras.jpg)

*O nível 3: as impressoras fazem as peças que antes eram soldadas.*

**O que fica para depois:** pôr a fábrica no mapa da base, já pedido ao código no contrato, e as luzes de dentro, com a noite.

### Arte · A bancada de teste ✅ modelo pronto

**O que entrega:** a terceira construção da base, onde motores e estágios são acesos presos ao chão, antes de voar:

- **nível 1:** um banco ao ar livre para um motor, com um bloco de concreto, um toldo, contêineres e tanques numa carreta;
- **nível 2:** uma torre de aço de 42 m para o 2º estágio do Kestrel 9 em pé, com caixa-d'água, tanques e uma casamata de controle;
- **nível 3:** uma bancada dupla de 100 m para estágios inteiros, com esferas de propelente, um sistema de água de alta vazão e um centro de operações de vidro.

![A bancada de teste nos três níveis: em cima, o nível 3, com a bancada dupla e a torre fechada; embaixo, o nível 1, com o toldo e os contêineres, e o nível 2, com a torre de treliça](img/base/bancada-teste/m25-bancada-teste.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

**Por que agora:** completa o caminho do foguete. A fábrica faz o estágio, a bancada o testa, o galpão monta e a plataforma lança.

**A ideia em palavras simples:** testar no chão é barato perto de perder um foguete. O motor é preso a algo que não se move, aceso, e o jato é desviado para onde não há nada. O que muda entre os níveis é a tecnologia, e não só o tamanho. A empresa começa improvisando; depois constrói uma instalação industrial, e o banco antigo vira uma célula de concreto com silenciador; por fim, chega à ponta, e a torre de aço é fechada e ganha um difusor de vácuo. Um motor feito para o espaço tem um bocal grande demais para o ar do nível do mar; o difusor tira o ar em volta dele e permite testá-lo no chão.

**Como sabemos que funciona:**

- **O foguete cabe:** o gerador confere que nada encosta no motor, nos estágios nem nos bocais, e que a frente de cada posição está livre para o estágio entrar. Nas imagens, os motores e os estágios do Kestrel 9 estão nos lugares deles.
- **Nada se sobrepõe:** as medidas recusam duas coisas no mesmo lugar, e nada fica em cima das pistas: na revisão, um poste e a marquise de um prédio estavam.
- **Nada no ar, e nada atravessado:** o gerador para se uma parte ficar solta ou se um cabo acabar no nada, e uma busca corre por dentro de cada cano e aponta o que ele fura.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#bancada-de-teste).

**Defeito achado no caminho:** nas primeiras imagens, o toldo e os contêineres do nível 1 apareciam nos níveis 2 e 3. O modelo estava certo: a cena de revisão deixava uma cópia de cada nível por cima do seguinte.

**Refeita no repasse dos prédios (25/12/2026).** Os três níveis foram remodelados, com o mesmo tamanho, os mesmos lugares e os mesmos pontos de encaixe. O defeito mais curioso: no nível 1, o motor nunca encostou no banco. Ele parava 50 cm antes, e a própria conferência de folga escondia isso.

- **nível 1:** o motor é aparafusado num quadro de tubos, com a célula que mede a força, e as mangueiras saem dos tanques e chegam à bomba dele; a rampa é blindada, e o controle virou dois contêineres empilhados, com portas, janelas e passarela;
- **nível 2:** a torre tem pisos de grade, escada que entra em cada andar e um anel com garras para o estágio; o jato cai num balde forrado de aço; cada cano sai do fundo de um tanque e chega ao estágio ou ao motor do banco;
- **nível 3:** fachadas de placas e vidro, braços que ligam o propelente ao estágio, elevadores, ponte rolante e guindaste; o difusor de vácuo, a usina de vapor, o dilúvio e as esferas estão ligados entre si.

![Quatro closes: o motor preso ao quadro de empuxo e a sala de controle do nível 1; a torre e o anel com garras do nível 2](img/base/bancada-teste/m6-bancada-n1-n2.jpg)

*Em cima, o nível 1: o motor no quadro de empuxo e o controle em contêineres. Embaixo, o nível 2: a torre com a caixa-d'água, e o anel que segura o estágio.*

![Quatro closes do nível 3: o 1º estágio no vão da bancada dupla, o difusor de vácuo, a escada da esfera e o alto da bancada](img/base/bancada-teste/m6-bancada-n3.jpg)

*O nível 3: o 1º estágio no vão, o difusor que imita o vácuo, a escada da esfera, com patamar e corrimão inteiro, e o alto da bancada, com o guindaste.*

**O que fica para depois:** pôr a bancada no mapa, já pedido ao código no contrato, e acender os motores nela, quando houver o teste estático.

### Arte · O depósito de propelente ✅ modelo pronto

**O que entrega:** a quarta construção da base, onde o combustível e o oxigênio do foguete chegam, são guardados e seguem para a plataforma:

- **nível 1:** um caminhão-tanque, tanques em armação de contêiner e mangueiras pelo chão;
- **nível 2:** um parque de tanques, com posto de descarga, oxigênio em vasos de 15 m, querosene, hélio e nitrogênio, e uma tubulação elevada que segue para a plataforma;
- **nível 3:** uma planta que tira o oxigênio do ar, com uma torre de 54 m, e tanques de cúpula para oxigênio e metano.

![O depósito de propelente nos três níveis: em cima, o nível 3, com a torre que separa o ar e os tanques de cúpula; embaixo, o nível 1, com o caminhão, e o nível 2, com o parque de tanques](img/base/deposito/m25-deposito.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

**Por que agora:** a maior parte do peso de um foguete na decolagem é propelente. A bancada e a plataforma precisam dele, e a distância até o depósito é uma das regras do terreno: perto é eficiente, e longe é seguro.

**A ideia em palavras simples:** a evolução é a da logística. Uma empresa pequena compra o oxigênio líquido e o recebe de caminhão. Uma média constrói tanques e canos. Uma grande faz o próprio oxigênio: puxa o ar, comprime e esfria até ele virar líquido, e separa o oxigênio do nitrogênio na torre fria, porque cada um ferve numa temperatura. Ela ainda esfria o propelente abaixo do normal, porque mais frio ele encolhe, e cabe mais no mesmo tanque do foguete.

**Como sabemos que funciona:**

- **O caminhão cabe:** o gerador confere cada vaga e o caminho dela até a borda do terreno.
- **Nada se sobrepõe:** as medidas recusam duas coisas no mesmo lugar e um mastro encostado em alguma coisa.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#depósito-de-propelente).

**Defeitos achados no caminho:** o primeiro caminhão era feito só de caixas e destoava de tudo. Um prédio aceita formas simples, mas todo mundo sabe como é um caminhão, e ele foi refeito com cabine arredondada, rodas de verdade e o gabinete de válvulas aberto. E um poste de luz do nível 1 ficava em cima da mureta dos tanques do nível 2. Estava bem na borda, e a conferência só olhava dentro. Agora ela exige 1 m de folga.

**O que fica para depois:** pôr o depósito no mapa e levar a tubulação até a plataforma, já pedidos ao código no contrato.

### Arte · O controle de missão ✅ modelo pronto

**O que entrega:** a quinta construção da base, de onde os lançamentos são acompanhados:

- **nível 1:** um contêiner com a lateral aberta, quatro postos com monitores, a van de telemetria, antenas em tripés e um toldo com café;
- **nível 2:** um prédio de concreto dos anos da corrida espacial, com uma sala de 32 consoles diante de três telões, atrás de uma janela de dois andares;
- **nível 3:** três salas, para três missões ao mesmo tempo, duas delas redondas e com telão curvo, um edifício em arco, uma torre de observação e um campo de antenas.

![O controle de missão nos três níveis: em cima, o nível 3, com as salas redondas, o edifício em arco e a torre; embaixo, o nível 1, com o contêiner e o toldo, e o nível 2, com o prédio de concreto](img/base/controle/m25-controle.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

![Uma das salas redondas do nível 3: o telão curvo com o foguete, o mapa-múndi e a órbita, e três fileiras de consoles em arco](img/base/controle/m25-controle-sala.jpg)

*Dentro de uma das salas redondas. As telas são modeladas e acesas; a exposição foi aumentada na renderização.*

**Por que agora:** é o coração de um jogo de empresa espacial, e o prédio em que mais vale a pena aproximar a câmera.

**A ideia em palavras simples:** de longe, é um prédio. De perto, dá para ver a sala pela janela: cada operador tem três monitores, teclado e cadeira, e alguns têm uma caneca. Os telões mostram o mapa-múndi com a trajetória, a curva de subida e a órbita. A câmera do jogador fica do lado da janela, atrás dos operadores, e por isso as telas estão sempre viradas para ela. Os objetos foram feitos como uma biblioteca, e os carros, as telas e as árvores vão aparecer também nas próximas construções.

**Como sabemos que funciona:**

- **A sala é visível:** o gerador traça uma linha do ponto de vista de cada sala até o telão e confere que nada atrapalha.
- **Nada se sobrepõe:** nem com o edifício em arco, que não é um retângulo e tem conta própria.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#controle-de-missão).

**Defeitos achados no caminho:** o primeiro mapa-múndi saiu espelhado, com as Américas à direita, porque o mundo da Unreal é de mão esquerda. Os relógios da sala marcavam horas como 82:08. E os primeiros carros pareciam de massinha: faltavam os vincos, as frestas entre as peças e o brilho da pintura, e foram refeitos.

**O que fica para depois:** pôr o controle no mapa, conferir no jogo o brilho das telas e mostrar nelas a telemetria do voo de verdade. Os pedidos estão no contrato.

### Arte · O centro de P&D ✅ modelo pronto

**O que entrega:** a sexta construção da base, onde a empresa inventa o que vai voar:

- **nível 1:** a garagem do inventor, com um motor desmontado na bancada, uma impressora 3D, um foguetinho no trilho e um túnel de vento de compensado;
- **nível 2:** um bloco com cinco laboratórios à vista, um túnel de vento em circuito fechado e uma câmara de vácuo de 15 m;
- **nível 3:** um campus, com uma torre de três volumes de vidro girados, um pátio de Marte com jipes-robôs, uma cúpula com um habitat e um protótipo que pousa em pé.

![O centro de P&D nos três níveis: em cima, o campus do nível 3; embaixo, a garagem do nível 1 e os laboratórios do nível 2](img/base/ped/m25-ped.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

![O pátio de Marte: dois jipes-robôs no solo vermelho, a cratera e a passarela dos visitantes, com a garagem e a cúpula ao fundo](img/base/ped/m25-ped-marte.jpg)

*O pátio de Marte, onde os jipes-robôs são testados. Ao fundo, a garagem original, sob o abrigo de vidro.*

**Por que agora:** pesquisar é o que destrava os próximos motores, materiais e foguetes. Este é o prédio que conta essa história.

**A ideia em palavras simples:** muitas empresas de tecnologia gostam de lembrar que nasceram numa garagem, e esta também. A garagem do nível 1 nunca é demolida: no nível 2, vira memorial; no 3, fica sob um abrigo de vidro, ao lado do campus. O que muda é o que cresce em volta. O túnel de vento é um tubo fechado em que o ar dá voltas, para gastar menos energia, e sopra sobre uma maquete do Kestrel 9. A câmara de vácuo é uma esfera de onde se tira o ar, para testar as peças como no espaço; é redonda porque a pressão de fora empurra por igual.

**Como sabemos que funciona:**

- **O interior é visível:** o gerador olha de cada ponto de vista e confere que há pelo menos 2 m de sala à frente.
- **Nada se sobrepõe:** a mesma conferência de planta das outras construções.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#centro-de-pd).

**Defeitos achados no caminho:** a cratera do pátio de Marte era tão funda que o concreto aparecia no fundo, e a porta da câmara de vácuo estava enfiada na parede da esfera.

**O que fica para depois:** pôr o P&D no mapa e medir o desempenho com todas as construções juntas. Os pedidos estão no contrato.

### Arte · A preparação de cargas ✅ modelo pronto

**O que entrega:** a sétima construção da base, onde o satélite é testado e fechado na carenagem antes de voar:

- **nível 1:** um barracão de chapa em arco, com uma tenda limpa inflável dentro;
- **nível 2:** uma sala limpa de 22 m de altura, com ponte rolante e as duas metades da carenagem prontas para fechar;
- **nível 3:** duas linhas robotizadas sob um teto em ondas, uma galeria de visitantes entre elas e um bloco de testes.

![A preparação de cargas nos três níveis: em cima, o nível 3, com o teto em ondas e o transportador; embaixo, o barracão do nível 1 e a sala limpa do nível 2](img/base/cargas/m25-cargas.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

![A sala limpa do nível 2: o Mirante-1 com uma asa solar aberta em teste, técnicos de macacão em volta e, ao fundo, uma metade da carenagem](img/base/cargas/m25-cargas-satelite.jpg)

*O Mirante-1 em teste na sala limpa. É o mesmo modelo que o Kestrel 9 leva para a órbita. Os técnicos são um estudo: saíram do modelo até terem movimento.*

**Por que agora:** com ela, o caminho da carga fica completo: o satélite é preparado aqui, encontra o foguete no galpão de integração e voa.

**A ideia em palavras simples:** um grão de poeira pode estragar um telescópio espacial, e ninguém conserta nada em órbita. Por isso o satélite é montado numa sala em que o ar é filtrado o tempo todo e as pessoas usam macacão, capuz e luvas: não para se proteger, e sim para proteger o satélite delas. Na hora de voar, as duas metades da carenagem, o nariz do foguete, se fecham em volta dele. Antes, ele passa por dois castigos. Na câmara acústica, cornetas enormes fazem o barulho de um lançamento. No cilindro de vácuo, lâmpadas imitam o Sol sem ar em volta.

**Como sabemos que funciona:**

- **As peças são as de voo:** o satélite e a carenagem vêm dos mesmos geradores que fazem os do jogo.
- **A carenagem cabe:** as medidas conferem que ela, em pé, passa sob a ponte rolante.
- **O interior é visível:** o gerador olha de cada ponto de vista e confere que há sala à frente.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#preparação-de-cargas).

**Defeito achado no caminho:** os telões grandes saíam pretos. A moldura e a tela estavam exatamente no mesmo plano, e a moldura ganhava.

**Corrigido na revisão:**

- **Os fundos da sala limpa eram uma parede lisa.** A câmera da base gira em volta dos prédios, então não existe lado de trás. Agora há uma comporta de carga de 9 m, uma escada de emergência e as máquinas do ar.
- **Os técnicos pareciam de plástico.** O macacão usava a mesma pintura brilhante dos carros. Ele ficou fosco e ganhou dobras, costuras e luvas com dedos.
- **Havia gente de macacão limpo no pátio,** o que desfaz a razão do macacão. Lá fora, agora trabalham operários de capacete e colete.

**O que fica para depois:**

- **Pôr a preparação de cargas no mapa,** já pedido ao código no contrato.
- **Dar movimento às pessoas.** Os técnicos e os operários das imagens são um estudo, e por enquanto ficam fora dos prédios: paradas, as pessoas seriam estátuas. Para andar, cada uma precisa virar um modelo separado, com esqueleto. Será um pacote próprio, depois dos prédios no mapa, porque as mesmas pessoas vão servir à base inteira. O plano está no [contrato](Arte/ContratoDeModelagem.md#pessoas-plano).

### Arte · A estação de rastreamento ✅ modelo pronto

**O que entrega:** a oitava construção da base, de onde a empresa ouve e enxerga o foguete:

- **nível 1:** uma antena de 7 m num reboque, uma cabine de equipamentos e uma luneta com assento;
- **nível 2:** um prédio de concreto com a torre do radar, uma antena de 18 m, um radar dentro de uma esfera e uma cúpula. A primeira antena vira monumento no jardim;
- **nível 3:** três antenas de 34 m sobre trilhos, uma pirâmide que é um radar, três cúpulas e uma sala de operações sob um teto de madeira.

![A estação de rastreamento nos três níveis: em cima, o nível 3, com as três antenas gigantes ao fundo e a pirâmide do radar; embaixo, o acampamento do nível 1 e o prédio do nível 2](img/base/rastreio/m25-rastreio.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

![As três antenas de 34 m apontadas para o mesmo ponto do céu, com a mais próxima sobre o trilho circular](img/base/rastreio/m25-rastreio-antenas.jpg)

*As antenas de 34 m giram sobre um trilho circular, em quatro carros com rodas, e o prato sobe e desce por uma roda dentada.*

**Por que agora:** o controle de missão já tem as telas, e faltava de onde vêm os dados que aparecem nelas. Com o rastreamento, a base tem o caminho inteiro: o foguete transmite, a antena escuta e a sala mostra.

**A ideia em palavras simples:** um foguete em voo fala por rádio o tempo todo, mas fala baixo, e cada vez mais longe. Uma antena parabólica funciona como a mão em concha atrás da orelha: quanto maior o prato, mais fraco o som que ela consegue ouvir. O preço é que ela só ouve na direção para onde aponta, e por isso precisa seguir o foguete pelo céu. O radar faz o contrário: em vez de escutar, ele grita e mede o eco, e assim sabe onde o foguete está mesmo que o rádio dele se cale. Na pirâmide do nível 3, centenas de pequenas antenas fixas gritam com pequenos atrasos entre si, e o feixe muda de direção sem nada se mexer.

**Como sabemos que funciona:**

- **As antenas se movem de verdade:** cada uma são duas peças, uma que gira e outra que sobe e desce. O gerador leva cada prato do horizonte até o alto e confere que ele não bate na própria base.
- **Nada no caminho:** o giro de cada antena é conferido contra o prédio, e duas antenas não se alcançam em nenhuma posição.
- **O interior é visível:** o gerador olha de cada ponto de vista e confere que há sala à frente.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe, os materiais e o eixo de cada antena.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#estação-de-rastreamento).

**Defeito achado no caminho:** a conferência do movimento pagou o próprio custo na primeira execução. O contrapeso da antena pequena atravessava o quadro de comando, e o prato do radar raspava na passarela. Parado, o modelo parecia perfeito.

![O globo de luz da sala de operações, com os continentes em pontos e três órbitas em volta](img/base/rastreio/m25-rastreio-globo.jpg)

*O globo da sala de operações. Ele e os arcos são peças soltas, para girarem no jogo, com os satélites correndo pelas órbitas.*

**O que fica para depois**, já pedido ao código no contrato:

- pôr a estação no mapa;
- fazer as antenas seguirem o foguete durante o voo;
- girar o globo e os arcos e, mais adiante, mostrar neles as órbitas dos satélites que o jogador lançou.

### Arte · A administração ✅ modelo pronto

**O que entrega:** a nona construção da base, a cara da empresa para quem chega:

- **nível 1:** um escritório de dois módulos pré-fabricados, com um deque de madeira;
- **nível 2:** a sede de concreto, com um saguão alto, a sala do conselho avançando da fachada e um auditório. O módulo vira o café do jardim;
- **nível 3:** uma torre que torce até 122 m de altura, com jardins suspensos, e um centro de visitantes com planetário, parquinho e uma arquibancada para ver os lançamentos.

![A administração nos três níveis: em cima, o nível 3, com a torre, o museu do foguete e o planetário; embaixo, o escritório modular do nível 1 e a sede de concreto do nível 2](img/base/administracao/m25-administracao.jpg)

*Em cima, o nível 3; embaixo, os níveis 1 e 2, em renderizações de revisão do Blender.*

![Dentro do museu, visto do mezanino: o Kestrel 9 deitado e aberto em partes, com o satélite dourado entre as metades da carenagem](img/base/administracao/m25-administracao-museu.jpg)

*O Kestrel 9 do museu, em tamanho real e aberto em partes. São as mesmas malhas que voam no jogo.*

**Por que agora:** é a última das construções de três níveis fora a plataforma, e a que mais mostra a empresa crescendo. Quem começa num escritório alugado termina recebendo visitantes.

**A ideia em palavras simples:** uma empresa espacial não vive só de foguetes. Ela precisa de gente que acredite nela: clientes, investidores e o público. Por isso os grandes centros espaciais têm museus, com foguetes de verdade deitados em salões enormes. No nosso, o visitante anda ao lado do foguete inteiro, 67 m de comprimento, e vê o que fica escondido durante o voo: os nove motores, o motor do segundo estágio e o satélite dentro da carenagem.

**Como sabemos que funciona:**

- **O foguete é o de voo:** as peças vêm dos mesmos geradores que fazem as do jogo, e as medidas conferem que ele cabe no salão.
- **O interior é visível:** o gerador olha de cinco pontos de vista e confere que há sala à frente.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#administração).

**Defeito achado no caminho:** as árvores dos jardins suspensos atravessavam as lajes dos andares de cima. As lajes passaram a recuar, e cada jardim ganhou três andares de altura livre.

**O que fica para depois:** pôr a administração no mapa, medir o desempenho do nível 3, que é a maior malha das construções, e girar o móbile dos planetas do saguão.

### Arte · Portaria, subestação e bombeiros ✅ modelo pronto

**O que entrega:** as três construções de apoio, de nível único, que fazem a base parecer um lugar que funciona:

- **portaria:** quatro faixas sob uma cobertura em asa, com uma guarita e um arco que desenha a subida de um foguete. Ao lado, uma via larga só para as cargas grandes;
- **subestação:** a torre da linha, o pátio de alta tensão, os transformadores e a casa de controle;
- **bombeiros:** o quartel de quatro baias, a torre de treinamento, o pátio de treino e três tipos de viatura.

![A portaria: a cobertura em asa com o nome da empresa, o arco com um foguete no alto e, à direita, a via das cargas especiais](img/base/apoio/m25-portaria.jpg)

*A portaria, a primeira coisa que se vê ao chegar. O arco é a trajetória de um lançamento: sobe reto e se deita no alto.*

![O quartel dos bombeiros, com os caminhões nas baias e no pátio, e a subestação elétrica](img/base/apoio/m25-apoio.jpg)

*Em cima, os bombeiros; embaixo, a subestação. Renderizações de revisão do Blender.*

**Por que agora:** com as construções principais prontas, faltava o que as liga: por onde se entra, de onde vem a energia e quem aparece quando algo dá errado.

**A ideia em palavras simples:** a energia chega de longe em tensão altíssima, porque assim se perde menos no caminho. A subestação é a porta de entrada dela: os transformadores a baixam para o que as máquinas usam, e os disjuntores a desligam em um instante se algo der errado. Os isoladores marrons, cheios de saias, existem para a eletricidade não escorrer pela superfície quando chove. Já os bombeiros de uma base de lançamento se parecem com os de um aeroporto: seus caminhões atiram espuma com canhões, porque combustível em chamas não se apaga só com água.

**Como sabemos que funciona:**

- **As cancelas abrem:** o gerador ergue cada uma até o alto e confere que ela não bate em nada.
- **Os caminhões saem:** o gerador confere o caminho de cada viatura, da vaga até a rua.
- **O interior é visível** de cinco pontos de vista, da guarita à sala de alarme.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe, os materiais e o tamanho das viaturas.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#construções-de-apoio).

**Defeito achado no caminho:** o portão das cargas especiais não levava a lugar nenhum. A base do arco, um jardim e o estacionamento fechavam o caminho, e um estágio de foguete não passaria. Ele ganhou uma via própria, que atravessa a portaria de ponta a ponta.

**O que fica para depois:** pôr as três no mapa, abrir as cancelas e mandar os caminhões ao local de um acidente. Esse último combina com o [M2.6](#m26--falhas-visíveis), em que as falhas passam a aparecer na tela.

### Arte · A plataforma nos três níveis ✅ modelo pronto

**O que entrega:** a plataforma de lançamento para cada classe de foguete. A do Kestrel 9, que já estava no jogo, virou o nível 2 e ganhou detalhes; as outras duas são novas:

- **nível 1, improvisada:** uma mesa de aço sobre um rasgo raso no chão. Tudo o mais tem rodas: a carreta de oxigênio, os tanques em contêiner, as torres de luz. Um mastro ergue o foguete e se deita antes do voo;
- **nível 2, industrial:** a torre de treliça, agora com elevador, escadas, cabos e guarda-corpos, e a água que protege a mesa do jato;
- **nível 3, de ponta:** uma torre de 128 m fechada por duas cascas brancas, com elevadores de vidro, passarela para a tripulação e guindaste. O jato se divide em duas valas, e a água vem de um reservatório de 72 m.

![A plataforma de nível 3: o foguete pesado de três núcleos junto da torre branca, com o reservatório de água à esquerda](img/base/plataforma/m25-plataforma-n3.jpg)

*O nível 3, com uma maquete do foguete pesado. Renderização de revisão do Blender.*

![A plataforma de nível 1: um foguete pequeno ao lado do mastro de treliça, cercado pela carreta e pelos tanques](img/base/plataforma/m25-plataforma-n1.jpg)

*O nível 1, onde quase tudo chegou de caminhão.*

![A plataforma de nível 2 dentro do jogo, na contagem final, com o Kestrel 9 e o mar ao fundo](img/base/plataforma/m25-plataforma-n2-jogo.jpg)

*O nível 2 dentro do jogo, na contagem final.*

**Por que agora:** era a última construção da lista sem os três níveis, e é a que o jogador mais vai olhar.

**A ideia em palavras simples:** uma plataforma resolve três problemas. O primeiro é **segurar** o foguete em pé e soltá-lo no instante certo: é o trabalho das garras. O segundo é **alimentá-lo** até o fim, porque o oxigênio líquido ferve e precisa ser reposto: por isso há braços ligados a ele, que se afastam pouco antes da decolagem. O terceiro é **sobreviver** ao jato. Um defletor curvo o desvia para uma vala, e uma enxurrada de água absorve o calor e, principalmente, o som, que sem ela voltaria do chão e poderia danificar a carga. Quanto maior o foguete, maior cada uma dessas respostas.

**Como sabemos que funciona:**

- **O foguete cabe:** o gerador confere que nada invade o casco nem o espaço dos bocais.
- **As peças se movem:** o mastro deita, os braços recolhem e o guindaste dá a volta inteira sem bater em nada.
- **O voo não mudou:** com a plataforma detalhada, os eventos do voo dentro da Unreal são iguais aos do `LaunchSim`.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe e os materiais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#níveis-1-e-3-da-plataforma).

**Defeito achado no caminho:** os braços da plataforma antiga raspavam na torre no fim do giro, uns 10 cm, desde que entraram no jogo. Ninguém tinha visto. A conferência nova, que gira cada peça e procura o ponto exato em que duas superfícies se cruzam, mostrou o contato, e as vigas recuaram.

**O que fica para depois:** escolher o nível da plataforma dentro do jogo, que vem com a construção da base no [M4](#m4--base-rts-e-economia), e os foguetes pequeno e pesado, que ainda são só maquetes.

### Arte · A identidade visual ✅ preparada

**O que entrega:** o logotipo animado do jogo, feito pelo dono do projeto com o ChatGPT: o globo de pixels da estação de rastreamento, com as três órbitas, sobre um céu estrelado com o nome do jogo. Ele entra no projeto como vídeo de abertura de 60 s, um ciclo que emenda quando se repete, como a cena original do Blender e como peças prontas na Unreal: o fundo, a fonte de mídia do vídeo e os materiais de holograma do globo.

![O logotipo do jogo: o globo de pixels azul com uma órbita âmbar e duas ciano, sobre o céu estrelado, com o nome Orbital Ventures embaixo](img/identidade/identidade-logotipo.jpg)

*Um quadro do vídeo de abertura.*

**Por que agora:** o jogo ganhou uma cara, e ela precisa estar no projeto, num lugar e num formato que o menu e a abertura possam usar sem refazer nada.

**A ideia em palavras simples:** o logotipo reaproveita o globo de luz da sala de operações da estação de rastreamento, só trocando as cores por um brilho de holograma. As cores e a velocidade de cada órbita foram lidas da cena original e guardadas num arquivo só, para que o globo possa ser montado ao vivo no jogo, igual ao vídeo, ou mudado num lugar só.

**Como sabemos que funciona:** a preparação confere o tamanho da imagem, o caminho do vídeo e os modelos do globo, e falha se algum material não compilar na placa de vídeo. Ela pegou um erro assim no primeiro material do oceano, que passaria em silêncio numa preparação sem a placa.

**Ajustes:** no vídeo original, de 8 s, o globo girava só 60° e saltava ao se repetir. Ele virou um ciclo de 60 s no ritmo do globo da estação: uma volta do globo e 5, 4 e 3 voltas dos arcos. E os dois satélites de cada arco ficaram em lados opostos, como numa constelação, na estação e no vídeo.

**O que fica para depois:** tocar o vídeo na abertura e montar o menu com o globo. Para tocar mp4 no Linux, a Unreal precisa do plugin Electra Player, e isso está pedido ao código no [contrato](Arte/ContratoDeModelagem.md#pedidos).

### Arte · A fazenda solar e o parque eólico ✅ modelo pronto

**O que entrega:** duas fontes de energia próprias, cada uma em três níveis, para a base não depender só da linha que chega à subestação:

- **fazenda solar:** das mesas fixas sobre a grama às fileiras que seguem o Sol, e destas às placas de dupla face, com baterias e flores solares;
- **parque eólico:** de três turbinas pequenas em torres de treliça a gigantes de 198 m de altura, com pás de 77 m, mais compridas que um Kestrel 9 inteiro.

![A fazenda solar de nível 3: as fileiras sobre a pedra branca, as flores solares e o pavilhão de controle](img/base/energia/m25-solar.jpg)

*A fazenda solar no nível 3. Renderização de revisão do Blender.*

![Um campo de flores solares, cada uma com doze pétalas de placas](img/base/energia/m25-solar-flores.jpg)

*As flores solares do nível 3, que se viram e se inclinam para o Sol.*

![O parque eólico de nível 3, com uma turbina no centro e outras no terreno](img/base/energia/m25-eolica.jpg)

*O parque eólico no nível 3. As turbinas de longe são as mesmas peças, postas no terreno.*

![O alto da turbina gigante: a nacele com a plataforma amarela de helicóptero, o anel do gerador e a raiz das pás](img/base/energia/m25-eolica-nacele.jpg)

*O alto da turbina gigante. O anel largo é o gerador, que gira junto com as pás, sem caixa de engrenagens.*

**Os dois crescem aos poucos, como num jogo de cidade.** O jogador constrói o centro e depois puxa campos de placas e turbinas, um a um, pagando por cada um. Subir o centro de nível libera os modelos novos sem apagar os antigos: no nível 3, dá para misturar todos, conforme o terreno e o dinheiro.

![A mesma fazenda vista de cima, com os quatro modelos de campo encaixados lado a lado](img/base/energia/m25-solar-expansao.jpg)

*A expansão: campos dos três níveis e um jardim de flores solares, encaixados na mesma fazenda.*

**Por que agora:** o museu, o primeiro da fila, espera a definição dos próximos foguetes. A energia não depende deles nem da economia.

**A ideia em palavras simples:** uma placa solar rende mais quando olha de frente para o Sol. Por isso, as fileiras giram devagar, de leste a oeste, como um girassol. No nível 3, as placas também geram pelas costas, com a luz que a pedra branca do chão devolve. Já uma turbina ganha com o tamanho: com o dobro do diâmetro, ela varre quatro vezes mais vento, e mais alto o vento é mais forte. O preço é girar devagar, porque a ponta da pá não pode correr demais: a gigante dá umas dez voltas por minuto.

**Como sabemos que funciona:**

- **O que gira não bate em nada:** o gerador leva as fileiras e as flores pelo curso inteiro e confere que as pás passam longe da torre.
- **Os campos encaixam:** nada passa da borda de um módulo, e cada centro cabe no do nível seguinte, sem tocar nos campos já comprados.
- **As salas de controle são visíveis** por dentro, nos três níveis.
- **A importação na Unreal** confere os limites, a altura, os pontos de encaixe, os materiais e as peças soltas.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#fazenda-solar).

**O que fica para depois:** pôr as duas no mapa, deixar o jogador puxar e pagar cada campo (M4), girar as fileiras com o Sol e as turbinas com o vento do dia, que o jogo já sorteia, e contar a energia que elas produzem (M4).

### Arte · As peças do foguete pequeno ✅ modelo pronto

**O que entrega:** as primeiras peças com que o jogador vai montar o próprio foguete: motores, tanques de três tamanhos, interestágio, computadores e carenagem. São 11 peças em quatro qualidades, todas com 1,2 m de diâmetro. Com elas vem o primeiro foguete pré-definido da classe, o **Swift**, em quatro versões: **Swift 1**, **Swift 5**, **Swift 9** e **Swift 7M**.

![As quatro versões do Swift lado a lado, montados com as peças de cada qualidade](img/foguetes/pecas/m3-foguetes-pequenos.jpg)

*As quatro versões do Swift. Da direita para a esquerda: Swift 1 (básico), Swift 5 (padrão), Swift 9 (avançado) e Swift 7M (de ponta). O número no nome é a quantidade de motores, e o M, o metano.*

![As peças do foguete de ponta, separadas na ordem em que encaixam](img/foguetes/pecas/m3-pecas-explodidas.jpg)

*O Swift 7M desmontado. Cada peça encaixa na seguinte por pontos definidos.*

![Os motores das quatro qualidades](img/foguetes/pecas/m3-motores-pequenos.jpg)

*Os motores: dos bocais de tubos às bombas elétricas e ao bocal impresso em metal.*

**Por que agora:** criar o foguete é o centro do jogo, e o editor (M3) precisa de peças para montar. O foguete pequeno também é o primeiro da empresa, o que cabe na plataforma e no galpão de nível 1.

**A ideia em palavras simples:** funciona como um brinquedo de montar. Toda peça tem um encaixe embaixo e outro em cima, sempre do mesmo tamanho, e por isso qualquer tanque serve sobre qualquer outro da mesma classe. Dá para misturar gerações: um motor moderno, um tanque barato. Os pré-definidos são receitas prontas, para quem quer voar antes de aprender a projetar.

**Como sabemos que funciona:**

- **Eles voam:** com as massas e os motores propostos, os quatro chegam a 200 km no simulador do jogo, levando 120, 280, 450 e 520 kg.
- **As peças encaixam:** o gerador e a importação conferem cada encaixe, e o motor de cima balança sem tocar na parede.
- **Cabem nos prédios:** montados, têm 19,35 m, menos que os 20 m da plataforma e do galpão.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#peças-de-foguete).

**O que fica para depois:** pôr tudo nos dados do jogo, para o editor do M3.

### Arte · As peças do foguete médio ✅ modelo pronto

**O que entrega:** o Kestrel 9 em peças, e mais três versões dele: **Kestrel 5** (básico), **Kestrel 7** (avançado) e **Kestrel 9M** (de ponta). São 12 peças em quatro qualidades, com 3,66 m de diâmetro, e um adaptador para pôr peças pequenas em cima das médias.

![As quatro versões do Kestrel lado a lado](img/foguetes/pecas/m3-foguetes-medios.jpg)

*Da direita para a esquerda: Kestrel 5, Kestrel 9, Kestrel 7 e Kestrel 9M. Cada um tem 66,9 m.*

![As peças do Kestrel 9, separadas na ordem em que encaixam](img/foguetes/kestrel9/m3-kestrel9-desmontado.jpg)

*O Kestrel 9 desmontado. No editor, qualquer foguete poderá ser visto assim.*

![O adaptador entre a classe média e a pequena](img/foguetes/pecas/m3-adaptador.jpg)

*O adaptador: embaixo, o encaixe de 3,66 m; em cima, o de 1,2 m.*

**Por que agora:** o Kestrel 9 é o foguete que o jogo já voa. Dividi-lo em peças prova que o sistema de montar chega a um foguete de verdade, e não só a modelos novos.

**A ideia em palavras simples:** é a receita escrita depois do prato pronto. O foguete já existia, com peso e tamanho conhecidos; agora ele é uma lista de peças que, somadas, dão exatamente os mesmos números. A partir daí, trocar um item da lista já é criar um foguete novo.

**Como sabemos que funciona:**

- **A soma bate:** as peças do Kestrel 9 dão as mesmas massas, o mesmo propelente e os mesmos comprimentos que o jogo usa no voo. Se alguém mudar um número, o arquivo de medidas acusa.
- **Eles voam:** no simulador do jogo, os quatro chegam a 200 km, levando 14,5, 24, 31,5 e 34 toneladas.
- **As peças encaixam,** o que o gerador e a importação conferem como na classe pequena.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#classe-média).

**O que fica para depois:** o Kestrel 9 que voa no jogo continua com os modelos de antes até as peças entrarem nos dados.

### Arte · As peças do foguete pesado ✅ modelo pronto

**O que entrega:** as peças dos maiores foguetes do jogo, de 110 m, e o **encaixe lateral**, que prende dois núcleos ao lado do principal. O pré-definido é o **Harpia**, em quatro versões: **Harpia 5**, **Harpia 9**, **Harpia 7** e **Harpia 19M**, e cada um pode voar com um núcleo ou com três.

![As quatro versões do Harpia com três núcleos](img/foguetes/pecas/m3-foguetes-pesados.jpg)

*Da direita para a esquerda: Harpia 5, Harpia 9, Harpia 7 e Harpia 19M, com os núcleos laterais.*

![A base do Harpia 19M com três núcleos, vista de baixo](img/foguetes/pecas/m3-harpia-base.jpg)

*Os 57 motores do Harpia 19M com três núcleos.*

![O suporte que prende o núcleo lateral ao central](img/foguetes/pecas/m3-suporte-lateral.jpg)

*O suporte entre os núcleos. Na separação, o empurrador do meio afasta o lateral.*

**Por que agora:** é a última classe. Com ela, há peças para todos os tamanhos de plataforma, e o museu de foguetes pode voltar a andar.

**A ideia em palavras simples:** para levar mais peso, não é preciso inventar um foguete maior: dá para amarrar três do mesmo. Os de fora gastam o combustível primeiro e vão embora, e o do meio, que economizou o dele, segue mais leve. Por isso três núcleos levam mais que o dobro de um, e não exatamente o triplo: o estágio de cima é o mesmo.

**Como sabemos que funciona:**

- **Com um núcleo, eles voam** no simulador do jogo e chegam a 200 km, levando 49, 73, 96 e 99 toneladas.
- **Com três, há uma aproximação:** 105, 160, 208 e 228 toneladas, numa conta equivalente. O simulador ainda não sabe queimar núcleos lado a lado.
- **As peças encaixam,** de cima e de lado, o que o gerador e a importação conferem. As classes pequena e média, geradas de novo, saíram iguais.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#classe-pesada).

**O que fica para depois:** ensinar o simulador a voar com foguetes laterais, e pôr as peças das três classes nos dados, para o editor do M3.

### Arte · Os foguetes novos, e o Carcará em peças ✅ modelo pronto

**O que entrega:** o desenho de nove foguetes pré-definidos novos, três por classe, e as peças do primeiro deles, o **Carcará**, em duas versões: de aço e de fibra de carbono.

![Os foguetes pequenos: Swift, Carcará, Colibri e Quero-quero](img/conceitos/foguetes/m3-conceito-pequenos.jpg)

![Os foguetes médios: Kestrel, Tucano, Gavião e Jaburu](img/conceitos/foguetes/m3-conceito-medios.jpg)

![Os foguetes pesados: Harpia, Albatroz, Guará e Sucuri](img/conceitos/foguetes/m3-conceito-pesados.jpg)

*O estudo de volumes, anterior às peças. Alguns mudaram depois: o Guará, por exemplo, ficou todo escarlate.*

![O Carcará na plataforma de nível 1](img/foguetes/carcara/m3-carcara.jpg)

*O Carcará na mesa e no mastro da plataforma de nível 1.*

**Por que agora:** os modelos que existiam eram um foguete por classe, em quatro versões. Quem joga precisa olhar a lista e ver foguetes diferentes, cada um com um jeito de resolver o problema.

**A ideia em palavras simples:** o Carcará funciona como um fogo de artifício muito bem feito. O combustível é uma borracha sólida, colada por dentro do tubo: não há tanque, bomba nem torneira. Ele é barato e pode ficar guardado por anos, pronto para voar. O preço é que, depois de aceso, queima até acabar. Por isso, quem dá o último empurrão é um estágio líquido pequeno, que sabe a hora de parar.

**Como sabemos que funciona:**

- **Ele voa:** no simulador do jogo, as duas versões chegam a 200 km, com 75 e 230 kg.
- **Ele cabe:** o gerador monta o foguete na plataforma de nível 1 e deita o mastro, conferindo que nada encosta.
- **A importação na Unreal** confere os encaixes, as aletas e a altura.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#carcará).

**O que fica para depois:** as peças dos outros oito, a começar pelo [Tucano](#arte--o-tucano-em-peças--modelo-pronto) e pelo Albatroz.

### Arte · O Tucano em peças ✅ modelo pronto

**O que entrega:** o segundo dos foguetes novos, o **Tucano**: um tanque laranja de hidrogênio com dois foguetes sólidos ao lado, em duas versões. Com ele vem a plataforma de nível 2 adaptada.

![O Tucano na plataforma de nível 2](img/foguetes/tucano/m3-tucano.jpg)

*O Tucano pronto para voar. O nome vem da ponta preta com o bico laranja.*

![A mesa do Tucano: as garras seguram os dois sólidos](img/foguetes/tucano/m3-tucano-mesa.jpg)

*A mesa própria. Quem apoia nela são os sólidos; o tanque fica pendurado entre eles.*

![As peças do Tucano, separadas](img/foguetes/tucano/m3-tucano-desmontado.jpg)

*O Tucano desmontado, com os sólidos dos dois lados.*

**Por que agora:** é o primeiro modelo da classe média que não se parece com o Kestrel, nem por fora nem no jeito de jogar.

**A ideia em palavras simples:** o hidrogênio é o combustível mais leve que existe, e empurra mais por quilo do que qualquer outro. O problema é que ele ocupa muito espaço e só fica líquido a 253 graus abaixo de zero. Daí o tanque enorme, e daí a espuma laranja: é um isopor, para ele não ferver. O motor dele é econômico, mas fraco na saída. Os dois sólidos, baratos e brutos, dão o empurrão dos primeiros minutos e vão embora.

**Como sabemos que funciona:**

- **Ele voa:** numa conta equivalente no simulador do jogo, leva 10 e 17,3 toneladas a 200 km. A 800 km, ainda leva 7,4 e 12, e é aí que o hidrogênio compensa.
- **Ele cabe:** o gerador monta o foguete na plataforma e recolhe os braços da torre, conferindo que nada encosta.
- **A plataforma que o jogo usa hoje não mudou:** a do Tucano é outra, feita com as mesmas partes.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#tucano).

**O que fica para depois:** os outros modelos, a começar pelo [Albatroz](#arte--o-albatroz-e-a-captura-na-torre--modelo-pronto). O simulador ainda precisa aprender a queimar foguetes lado a lado.

### Arte · O Albatroz e a captura na torre ✅ modelo pronto

**O que entrega:** o foguete mais avançado do jogo, o **Albatroz**, de aço polido e 107 m, em peças, e a plataforma que o pega no ar. Os dois estágios dele voltam.

![O Albatroz na plataforma de nível 3](img/foguetes/albatroz/m3-albatroz.jpg)

*O Albatroz na plataforma, com os braços de captura abertos. O lado preto é o escudo térmico.*

![O 1º estágio preso pelos dois braços da torre](img/foguetes/albatroz/m3-albatroz-captura.jpg)

*A captura: os braços fecham em volta do 1º estágio, e ele fica apoiado em dois pinos.*

![O Albatroz desmontado](img/foguetes/albatroz/m3-albatroz-desmontado.jpg)

*Desmontado: o 1º estágio, o anel vazado e a nave, com as asas e as grades soltas.*

**Por que agora:** completa o primeiro trio, um foguete novo de cada classe, e é o mais diferente de todos. Ele também define um jeito próprio de jogar o fim da campanha: voar, voltar e voar de novo.

**A ideia em palavras simples:** um foguete comum é jogado fora a cada viagem, como um avião que fosse ao lixo depois do pouso. O Albatroz guarda um pouco de combustível para voltar. Na chegada, em vez de pernas, que pesam e vão passear no espaço à toa, quem tem os braços é a torre. O preço aparece na conta: voltando, ele leva 38 toneladas; sem voltar, levaria 88. O jogador escolhe.

**Como sabemos que funciona:**

- **A subida foi voada** no simulador do jogo, com a reserva de combustível a bordo.
- **A captura foi ensaiada peça por peça:** o gerador abre e fecha os braços em volta dos dois estágios, sobe e desce o carro e recolhe os outros braços, conferindo que nada encosta.
- **As plataformas antigas não mudaram.**

**O que ainda não sabemos:** se o combustível guardado basta para voltar. O simulador ainda não faz a descida.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#albatroz).

**O que fica para depois:** ensinar o simulador a descer e pousar, animar a captura, e os outros seis foguetes.

### Arte · O Quero-quero e a Sonda do tutorial ✅ modelo pronto

**O que entrega:** o foguete mais barato do jogo, o **Quero-quero**, e o primeiro que o jogador vai ver: a **Sonda** do tutorial. Os dois nascem do mesmo desenho.

![O Quero-quero e, ao lado, a Sonda](img/foguetes/quero-quero/m3-quero-quero.jpg)

*O lançador, de chapa rebitada com janelas, e a Sonda, aberta.*

![As janelas do Quero-quero, com os tanques esféricos por dentro](img/foguetes/quero-quero/m3-quero-janelas.jpg)

*Pelas janelas se veem os tanques, os canos e as luzes entre eles.*

![A Sonda de perto](img/foguetes/quero-quero/m3-sonda.jpg)

*A Sonda: tudo parafusado, nada escondido.*

**Por que agora:** é o começo da história da empresa, e o começo do jogo.

**A ideia em palavras simples:** quase todo foguete tem bombas que sugam o combustível, e são a peça mais difícil de fazer. O Quero-quero não tem: um gás sob pressão empurra tudo, como a água numa garrafa de spray. Para aguentar a pressão, o tanque precisa ser forte, e a forma mais forte é a bola. Sai barato e simples, mas pesado, e por isso ele tem 18 toneladas e leva só 190 quilos.

A Sonda é a mesma ideia sem a casca. Ela não chega à órbita: sobe alguns quilômetros, mede o ar e volta. Anos depois, o mesmo desenho aberto pousa na Lua, onde não há ar para atrapalhar.

**Como sabemos que funciona:**

- **O lançador voa:** no simulador do jogo, chega a 200 km com a carga prometida.
- **A Sonda é uma estimativa:** uns 9 km de altura, numa conta à parte.
- **Ele cabe:** o gerador o monta na plataforma de nível 1 adaptada e deita o mastro, sem nada encostar.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#quero-quero).

**O que fica para depois:** o voo da Sonda no tutorial, o módulo lunar e os outros foguetes, a começar pelo [Colibri](#arte--o-colibri-que-volta-e-pousa-em-pernas--modelo-pronto).

### Arte · O Colibri, que volta e pousa em pernas ✅ modelo pronto

**O que entrega:** o **Colibri**, o foguete pequeno que voa de novo, e a **área de pouso** da empresa.

![O 1º estágio do Colibri pousado, de pernas abertas](img/foguetes/colibri/m3-colibri-pouso.jpg)

*O 1º estágio na área de pouso, com a marca do beija-flor no alvo.*

![O Colibri inteiro e, ao lado, o 1º estágio de pernas abertas](img/foguetes/colibri/m3-colibri.jpg)

*O foguete pronto para subir e a parte dele que volta.*

![O motor em anel do Colibri](img/foguetes/colibri/m3-colibri-motor.jpg)

*O motor: 16 câmaras pequenas em volta de um tampão de cobre.*

**Por que agora:** o Albatroz volta e pousa nos braços da torre, mas é o maior foguete do jogo. O Colibri traz a mesma ideia para quem está começando, num tamanho que a empresa pequena pode pagar.

**A ideia em palavras simples:** jogar um foguete fora a cada voo é como jogar fora o avião a cada viagem. O Colibri guarda um pouco de combustível, vira, freia e pousa em pé. Isso tem um preço: o combustível da volta ocupa o lugar da carga. Voltando, ele leva 300 quilos; sem voltar, 590. Cabe ao jogador escolher.

O motor também é diferente. Um bocal comum, em forma de sino, só é ideal numa altitude. Aqui, o fogo escorre por fora de um tampão, e o próprio ar em volta dá a forma certa ao jato, do chão até o alto.

**Como sabemos que funciona:**

- **A subida voa:** no simulador do jogo, ele chega a 200 km com a carga prometida, com e sem o combustível da volta.
- **A descida ainda é uma estimativa:** o simulador não sabe pousar.
- **As pernas abrem sem bater:** o gerador as gira pelo curso e confere que não encostam no casco, e que o motor fica acima do chão.
- **Ele cabe na plataforma:** o mastro deita sem encostar no foguete.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#colibri).

**O que fica para depois:** o voo de descida, o lugar da área de pouso no mapa e os outros foguetes, a começar pelo [Gavião](#arte--o-gavião-o-robusto--modelo-pronto).

### Arte · O Gavião, o robusto ✅ modelo pronto

**O que entrega:** o **Gavião**, o foguete médio de quatro laterais, e a plataforma de nível 2 preparada para ele.

![O Gavião na plataforma](img/foguetes/gaviao/m3-gaviao.jpg)

*O Gavião na plataforma de nível 2, entre os braços da torre.*

![A base do Gavião, com os quatro laterais](img/foguetes/gaviao/m3-gaviao-base.jpg)

*Treze motores acesos no chão: três em cada lateral e um no núcleo.*

![Os laterais se soltando](img/foguetes/gaviao/m3-gaviao-separacao.jpg)

*Os laterais vazios se afastam do núcleo, que segue voando.*

**Por que agora:** a classe média tinha o Kestrel, equilibrado, e o Tucano, de hidrogênio, bom para órbitas altas. Faltava o burro de carga: simples e forte na saída.

**A ideia em palavras simples:** o momento mais difícil de um voo é o começo, quando o foguete está cheio e pesado. O Gavião acende tudo de uma vez, cinco foguetes lado a lado. Dois minutos depois, os quatro de fora estão vazios e caem, e o do meio continua, agora leve. Eles têm forma de cone porque o tanque de cima pode ser menor, e assim a ponta encosta no núcleo e o empurra.

**Como sabemos que funciona:**

- **Ele voa, por aproximação:** 10,4 toneladas a 200 km. O simulador do jogo ainda não queima foguetes lado a lado, e os cinco contam como um só enquanto queimam juntos.
- **Os laterais se soltam sem bater:** o gerador afasta um deles passo a passo e confere que não toca em nada.
- **Ele cabe na plataforma:** nada encosta no foguete, e os braços da torre recolhem livres.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#gavião).

**O que fica para depois:** a queima de foguetes lado a lado no simulador e os outros modelos, a começar pelo [Jaburu](#arte--o-jaburu-das-cargas-volumosas--modelo-pronto).

### Arte · O Jaburu, das cargas volumosas ✅ modelo pronto

**O que entrega:** o **Jaburu**, o último foguete médio, e a plataforma de nível 2 preparada para ele. Com ele, a classe média fica completa: Kestrel, Tucano, Gavião e Jaburu.

![O Jaburu na plataforma](img/foguetes/jaburu/m3-jaburu.jpg)

*O Jaburu na plataforma, com um braço para o corpo fino e outro para a carenagem.*

![A carenagem do Jaburu](img/foguetes/jaburu/m3-jaburu-cabeca.jpg)

*A cabeça preta e o colar vermelho, como os da ave.*

![A carenagem se abrindo](img/foguetes/jaburu/m3-jaburu-abrindo.jpg)

*No espaço, as duas metades se abrem e soltam a carga.*

**Por que agora:** nem toda carga difícil é pesada. Um telescópio ou um módulo de estação pode pesar pouco e, mesmo assim, não caber na ponta de um foguete comum.

**A ideia em palavras simples:** é a diferença entre mudar uma geladeira e mudar um sofá. O sofá pesa menos, mas não passa na porta. O Jaburu tem a porta larga: cabem nele 188 metros cúbicos, quase quatro vezes o Kestrel. O preço é o ar, que empurra contra uma cabeça maior, e por isso ele leva só 7 toneladas.

**Como sabemos que funciona:**

- **Ele voa:** no simulador do jogo, chega a 200 km com a carga prometida, já com o arrasto da carenagem larga.
- **Ele cabe na plataforma:** nada encosta no foguete, e os dois braços recolhem livres.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#jaburu).

**O que fica para depois:** os dois modelos pesados, [Guará](#arte--o-guará-o-foguete-da-lua--modelo-pronto) e Sucuri, e depois deles as **naves**.

### Arte · O Guará, o foguete da Lua ✅ modelo pronto

**O que entrega:** o **Guará**, o foguete pesado de três estágios, com duas pontas à escolha, e a plataforma de nível 3 preparada para ele.

![O Guará na plataforma](img/foguetes/guara/m3-guara.jpg)

*O Guará na plataforma de nível 3: 108 metros, escarlate com as pontas pretas, como a ave.*

![A passarela da tripulação](img/foguetes/guara/m3-guara-passarela.jpg)

*A passarela encosta na escotilha. A torre no alto puxa a nave para longe se algo der errado.*

![O 2º estágio se separando](img/foguetes/guara/m3-guara-separacao.jpg)

*O 2º estágio se solta do 1º e mostra os cinco motores a hidrogênio.*

**Por que agora:** os outros foguetes levam carga para perto da Terra. A empresa do jogo vai crescer até ter bases na Lua, e para isso precisa de um foguete que chegue lá.

**A ideia em palavras simples:** numa viagem longa a pé, ninguém carrega as garrafas vazias. O Guará também não: quando um estágio acaba, ele é largado, e o que sobra fica muito mais leve. Por isso o foguete tem forma de escada, com cada degrau menor que o de baixo. Os dois primeiros fazem quase toda a subida. O terceiro completa a órbita e ainda guarda o bastante para o empurrão final, até a Lua.

**Como sabemos que funciona:**

- **Ele chega à órbita:** no simulador do jogo, com 45 toneladas, sobra combustível para mais 3.430 m/s. A ida à Lua pede 3.131. Essa segunda parte é uma conta: o simulador ainda não reacende um motor em órbita.
- **Ele aguenta um susto:** perdendo um motor na decolagem, ainda chega à órbita.
- **Ele cabe na plataforma:** com qualquer das duas pontas, nada encosta no foguete, e os braços recolhem livres.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#guará).

**O que fica para depois:** a nave que vai dentro da ponta, o [Jabuti](#arte--as-naves-e-o-jabuti-em-peças--modelo-pronto), o voo até a Lua no simulador e o último modelo pesado, o [Sucuri](#arte--o-sucuri-a-maior-carga-de-todas--modelo-pronto).

### Arte · O Sucuri, a maior carga de todas ✅ modelo pronto

**O que entrega:** o **Sucuri**, o último dos nove foguetes novos, e a plataforma de nível 3 preparada para ele. Com ele, a frota planejada fica completa.

![O Sucuri na plataforma](img/foguetes/sucuri/m3-sucuri.jpg)

*O Sucuri na plataforma de nível 3, com os quatro foguetes sólidos em volta.*

![As manchas da cobra](img/foguetes/sucuri/m3-sucuri-pele.jpg)

*O casco leva as manchas da cobra que dá nome a ele.*

![Os sólidos se soltando](img/foguetes/sucuri/m3-sucuri-separacao.jpg)

*Vazios, os quatro sólidos se afastam, e o núcleo segue viagem.*

**Por que agora:** uma estação ou uma base na Lua não sobe inteira. Quanto maior o foguete, menos viagens e menos peças para juntar lá em cima. Faltava na frota um foguete feito só para isso.

**A ideia em palavras simples:** para arrancar um caminhão atolado, chama-se um guincho. Ele é caro e só ajuda no começo, mas sem ele o caminhão nem sai do lugar. Os quatro sólidos são o guincho: fazem mais de dois terços da força na decolagem, acabam em menos de dois minutos e vão embora. O núcleo, que já vinha aceso, continua sozinho.

**Como sabemos que funciona:**

- **Ele voa, por aproximação:** 240 toneladas a 200 km, o peso de uns 160 carros. É o recorde da frota. O simulador do jogo ainda não queima foguetes lado a lado, e os cinco contam como um só enquanto queimam juntos.
- **Os sólidos se soltam sem bater:** o gerador afasta um deles passo a passo e confere que não toca em nada.
- **Ele cabe na plataforma:** nada encosta no foguete, e os braços recolhem livres.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#sucuri).

**O que fica para depois:** a queima de foguetes lado a lado no simulador e as **naves**, que são o próximo pacote de modelos.

### Arte · As naves, e o Jabuti em peças ✅ modelo pronto

**O que entrega:** o desenho de sete naves, e as peças da primeira, o **Jabuti**, a cápsula que leva quatro astronautas à órbita da Lua.

![O estudo das naves da Lua](img/conceitos/naves/m6-naves-lua.jpg)

*Da esquerda para a direita: Caranguejeira, Quero-quero Lunar, Jabuti e Tatu. A barra vermelha tem o tamanho de uma pessoa.*

![O estudo do cargueiro e do avião espacial](img/conceitos/naves/m6-naves-orbita.jpg)

*A Arraia, que pousa em pista, e a Saúva, que carrega contêineres.*

![O Jabuti com os painéis abertos](img/naves/jabuti/m6-jabuti.jpg)

*O Jabuti em peças, com os painéis abertos.*

![O Jabuti dentro da ponta do Guará](img/naves/jabuti/m6-jabuti-guara.jpg)

*Dobrado, ele cabe na ponta do Guará. A capa aparece levantada, para mostrar a nave.*

**Por que agora:** o Guará já tinha o lugar da nave, mas ele estava vazio. O foguete é como se sai da Terra; a nave é onde os astronautas vivem depois.

**A ideia em palavras simples:** o Jabuti é como um carro com reboque. O reboque, o módulo de serviço, leva o combustível, a energia e o ar. Na volta, ele é deixado para trás, e só a cabine enfrenta a chegada à Terra. O fundo dela tem um escudo que aguenta o calor. Os painéis solares abrem como um leque, porque abertos eles têm 14 metros de ponta a ponta, e na viagem de ida precisam caber num vão de poucos centímetros.

**Como sabemos que funciona:**

- **Ele cabe no Guará:** o gerador põe a nave dobrada na ponta do foguete e mede a folga, de pelo menos 5 cm.
- **Os painéis abrem sem bater:** o braço e o leque são conferidos passo a passo.
- **O peso fecha a conta:** são 27 toneladas, e o Guará leva 45. Sobra lugar para um módulo de pouso. O voo até a Lua ainda não existe no simulador.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#jabuti).

**O que fica para depois:** as outras seis naves, na ordem [Tatu](#arte--o-tatu-a-primeira-cápsula-da-empresa--modelo-pronto), [Quero-quero Lunar](#arte--o-quero-quero-lunar-que-pousa-na-lua--modelo-pronto), [Caranguejeira](#arte--a-caranguejeira-que-pousa-a-carga-pesada-na-lua--modelo-pronto), [Saúva](#arte--a-saúva-o-cargueiro-de-contêineres--modelo-pronto), a [nave do Albatroz](#arte--a-nave-nova-do-albatroz--modelo-pronto) e a [Arraia](#arte--a-arraia-o-avião-espacial-do-turismo--modelo-pronto), que precisa de uma pista de pouso na base.

### Arte · O Tatu, a primeira cápsula da empresa ✅ modelo pronto

**O que entrega:** o **Tatu**, a cápsula pequena, para dois astronautas. É a nave com que a empresa começa a levar gente ao espaço.

![O Tatu com os painéis abertos](img/naves/tatu/m6-tatu.jpg)

*O Tatu em órbita. As cintas laranja e pretas são a carapaça, como a do tatu-bola.*

![O Tatu no topo do Kestrel 9](img/naves/tatu/m6-tatu-kestrel.jpg)

*Com os painéis dobrados, ele cabe na carenagem do Kestrel 9. Metade dela foi tirada, para mostrar a nave.*

![Os painéis abrindo](img/naves/tatu/m6-tatu-abrindo.jpg)

*Os painéis abrem em sanfona, três folhas de cada lado.*

**Por que agora:** o Jabuti é para a Lua, e ninguém começa por lá. Antes, a empresa precisa aprender a levar e a trazer duas pessoas de perto da Terra, com um foguete que ela já tem.

**A ideia em palavras simples:** o Tatu é um táxi pequeno. Não tem espaço para morar nem combustível para ir longe, mas é leve, barato e cabe num foguete médio. Leva dois passageiros até a órbita, encosta numa estação e os traz de volta. Na volta, o módulo de baixo é largado, e o fundo da cápsula, com o escudo, enfrenta o calor.

**Como sabemos que funciona:**

- **Ele cabe no Kestrel 9:** o gerador põe a nave dobrada no espaço da carenagem e mede a folga, de 15 cm até a parede.
- **Os painéis abrem sem bater:** as folhas são conferidas passo a passo, uma contra a outra e contra a nave.
- **O peso fecha a conta:** são 4,3 toneladas, e o foguete leva 10.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#tatu).

**O que fica para depois:** como a tripulação escapa se o foguete falhar na subida, que ainda precisa ser decidido, e as próximas naves, a começar pelo Quero-quero Lunar.

### Arte · O Quero-quero Lunar, que pousa na Lua ✅ modelo pronto

**O que entrega:** o **Quero-quero Lunar**, o módulo que leva dois astronautas ao chão da Lua e os traz de volta à órbita.

![O Quero-quero Lunar pousado](img/naves/quero-quero-lunar/m6-quero-lunar.jpg)

*Pousado, com a escada para o chão e os painéis abertos.*

![A perna de perto](img/naves/quero-quero-lunar/m6-quero-lunar-perna.jpg)

*A perna e o braço que a trava aberta.*

![Dobrado na carenagem do Guará](img/naves/quero-quero-lunar/m6-quero-lunar-guara.jpg)

*Com as pernas e os painéis dobrados, ele cabe na carenagem do Guará. Metade dela foi tirada, para mostrar a nave.*

**Por que agora:** o Jabuti leva a tripulação até a órbita da Lua, mas não pousa. Faltava o último trecho.

**A ideia em palavras simples:** é a terceira vez que o Quero-quero aparece na história da empresa. A Sonda do tutorial já era assim: aberta, com os tanques redondos à mostra. Na Terra, esse desenho não chega longe, porque o ar segura. Na Lua não há ar, e a nave não precisa ser lisa nem pontuda. Só precisa ser leve e ficar de pé. O Jabuti espera em órbita, como um navio ao largo, e o Quero-quero é o bote que vai à praia e volta.

**Como sabemos que funciona:**

- **As pernas abrem e travam:** o gerador abre cada uma em onze passos e confere que o braço acerta o pino, que nada se toca e que as sapatas chegam ao chão.
- **Ele cabe no Guará,** dobrado, com folga em toda a volta.
- **O combustível fecha a conta** para descer e subir. O voo até a Lua ainda não existe no simulador.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#quero-quero-lunar).

**O que fica para depois:** o que freia o módulo na chegada à Lua, e a Caranguejeira, que leva a carga pesada ao chão. Os dois vieram no [passo seguinte](#arte--a-caranguejeira-que-pousa-a-carga-pesada-na-lua--modelo-pronto).

### Arte · A Caranguejeira, que pousa a carga pesada na Lua ✅ modelo pronto

**O que entrega:** a **Caranguejeira**, o módulo que leva ao chão da Lua um pedaço inteiro da base, e o **estágio de frenagem**, que a põe na órbita da Lua.

![A Caranguejeira pousada, com a carga no chão](img/naves/caranguejeira/m6-caranguejeira.jpg)

*Pousada, com a carga já no chão: um módulo de habitação de exemplo, de 20 toneladas.*

![Os guinchos baixando a carga](img/naves/caranguejeira/m6-caranguejeira-guinchos.jpg)

*De baixo: os seis motores, inclinados para fora, e os cabos dos guinchos presos no topo da carga.*

![A pilha dobrada na Sucuri](img/naves/caranguejeira/m6-caranguejeira-sucuri.jpg)

*Na viagem, tudo vai dobrado na ponta da Sucuri: o estágio de frenagem embaixo, o berço em volta da carga, e a nave com as patas recolhidas. Metade da carenagem foi tirada, para mostrar a pilha.*

**Por que agora:** o Jabuti e o Quero-quero Lunar levam gente à Lua, mas uma base precisa de módulos grandes, onde morar e trabalhar. Eles não cabem num módulo que leva dois astronautas.

**A ideia em palavras simples:** pense num guindaste que voa. Uma nave comum pousa com a carga em cima, e depois alguém precisa descê-la de lá. A Caranguejeira pousa por cima da carga, como uma aranha sobre a presa: o corpo fica no alto, as seis patas abertas em volta, e a carga pendurada embaixo, a pouco mais de um metro do chão. Seis guinchos a baixam até o chão, e pronto. Os motores apontam um pouco para fora, para o jato não bater na carga.

Ela não freia sozinha na chegada. Um **estágio de frenagem**, por baixo, faz isso e é jogado fora antes da descida. Assim, a nave pousa mais leve, e o mesmo estágio serve ao Quero-quero Lunar.

**Como sabemos que funciona:**

- **As patas abrem sem bater em nada:** o gerador abre cada uma em onze passos e confere a coxa, a canela e o pé contra o corpo, contra os motores e entre si. As sapatas chegam ao chão.
- **A carga não toca em nada,** presa ou no chão.
- **A pilha cabe na Sucuri,** dobrada, com 19 cm de folga até a carenagem.
- **O peso fecha a conta:** são 75 toneladas a caminho da Lua, e o simulador do jogo mostrou que a Sucuri leva 80. O voo até a Lua em si ainda não existe no simulador.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#caranguejeira).

**O que fica para depois:** a ligação do estágio de frenagem com o Guará, para o Quero-quero Lunar; o código que acerta as patas no terreno e estica os cabos; e as próximas naves, a [Saúva](#arte--a-saúva-o-cargueiro-de-contêineres--modelo-pronto), a do Albatroz e a Arraia.

### Arte · A Saúva, o cargueiro de contêineres ✅ modelo pronto

**O que entrega:** a **Saúva**, a nave sem tripulação que leva mantimentos, água e experimentos a uma estação em órbita baixa, e os **quatro tipos de contêiner** que ela carrega.

![A Saúva com os painéis abertos](img/naves/sauva/m6-sauva.jpg)

*A Saúva com os seis contêineres. Em cima, o da cor da empresa e um branco; embaixo, outro branco e o aberto, verde, com os experimentos. O tanque e o segundo aberto ficam do outro lado. Os painéis em forma de folha saem do anel dos jatos.*

![Um contêiner saindo da espinha](img/naves/sauva/m6-sauva-troca.jpg)

*Um contêiner saindo do lugar, como o braço da estação o tira. Atrás dele, a espinha de treliça e as garras que o prendiam. Embaixo, à esquerda, o tanque amarelo.*

![A Saúva dobrada no Jaburu](img/naves/sauva/m6-sauva-jaburu.jpg)

*Na subida, ela vai dobrada na carenagem do Jaburu, presa ao colar vermelho. As folhas ficam em pé, coladas aos contêineres. Metade da carenagem foi tirada, para mostrar a nave.*

**Por que agora:** uma estação precisa de abastecimento sempre, e é a primeira coisa que a empresa vende a quem tem gente em órbita. A Saúva também dá função ao Jaburu: ele tem uma carenagem enorme e leva pouco peso, e uma carga de contêineres ocupa muito espaço e pesa pouco.

**A ideia em palavras simples:** pense num caminhão de entregas que leva caçambas. A Saúva é uma espinha fina, com o motor embaixo e a cabeça com o encaixe em cima, e os contêineres vão presos em volta dela, como as folhas que a formiga carrega. Na estação, o braço robótico tira os cheios e põe no lugar os vazios, com o lixo. Na volta, ela queima na atmosfera com eles.

Os contêineres são trocáveis e têm a mesma medida por fora. A cor diz o que levam:

| Cor | Contêiner | Leva |
|---|---|---|
| Branco | Pressurizado, com porta | mantimentos e peças, para dentro da estação |
| Cor da empresa | O mesmo, pintado | o mesmo |
| Amarelo | Tanque | água ou propelente, com os engates na face de fora |
| Verde | Aberto | experimentos e carga que ficam do lado de fora |

**Como sabemos que funciona:**

- **Os contêineres não tocam em nada:** o gerador põe os quatro tipos em cada um dos seis lugares e confere cada um contra a espinha, as garras e os vizinhos.
- **Os painéis abrem sem bater:** o gerador abre cada folha em doze passos e a gira para o Sol, conferindo contra a nave carregada.
- **Ela cabe no Jaburu,** dobrada, com 8 cm de folga até a carenagem. A folha dobrada passa a 6 cm dos contêineres.
- **O peso fecha a conta:** são 7 t, o que o Jaburu leva a 200 km. Daí ela sobe sozinha até a estação, perto de 400 km, com 536 m/s no tanque, e sobra para o encontro e a volta.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#saúva).

**O que fica para depois:** a estação onde ela encaixa, que entra com os módulos da empresa "dona dos destinos"; o código que solta os contêineres e abre os painéis; e as próximas naves, a [do Albatroz](#arte--a-nave-nova-do-albatroz--modelo-pronto) e a Arraia.

### Arte · A nave nova do Albatroz ✅ modelo pronto

**O que entrega:** a nave do Albatroz redesenhada, com as asas, o bico e a cauda da ave. A de antes, de aço com quatro abas, ficou perto demais de uma nave real que existe hoje. O contrato do jogo proíbe copiar um veículo real.

![As costas da nave nova](img/foguetes/albatroz/m6-albatroz-nave.jpg)

*As costas: brancas, cobertas de mantas, com a faixa da empresa, a porta do porão e a cabine com as janelas. O bico amarelo se curva para a barriga.*

![A barriga, de telhas pretas](img/foguetes/albatroz/m6-albatroz-nave-barriga.jpg)

*A barriga, que enfrenta o calor da volta, coberta de telhas pretas, também por baixo das asas.*

![A ponta da asa dobrada](img/foguetes/albatroz/m6-albatroz-nave-dobra.jpg)

*A ponta da asa dobrada para as costas, como a do albatroz no chão. Embaixo, a cauda em V, com o leme azul.*

![A nave no foguete, na torre](img/foguetes/albatroz/m6-albatroz-nave-torre.jpg)

*No foguete, na plataforma: nada mais mudou no 1º estágio, na torre ou na captura.*

**Por que agora:** as naves do jogo estão sendo feitas uma a uma, e esta era a última que ainda lembrava um veículo de verdade.

**A ideia em palavras simples:** o albatroz é a ave que voa mais longe planando, com asas compridas e finas, e que no chão as dobra. A nave faz o mesmo:

- **Na volta,** ela desce de barriga, e as asas freiam e dão sustentação. É isso que deixa a nave escolher onde descer. Os elevons, na borda de trás das asas, e os lemes, na cauda, a manobram.
- **Perto do chão,** ela vira e é pega pelos pinos na torre, como antes.
- **No chão,** as pontas das asas dobram, e a nave ocupa menos lugar.
- **O bico:** as narinas de tubo da ave viram os jatos de manobra.

**Como sabemos que funciona:**

- **Nada encosta:** o gerador confere a nave na torre, com os três braços recolhendo, com as pontas das asas abertas e dobradas. Também confere a captura segurando a nave pelos pinos, as pontas dobrando e os elevons e os lemes indo de −25° a 25°.
- **O peso fecha a conta:** as asas pesam mais que as quatro abas de antes. A nave ficou 4 t mais pesada, e a subida, voada de novo no simulador do jogo, leva 34 t voltando (eram 38) e 84 t sem voltar (eram 88).

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#albatroz).

**O que fica para depois:** o código que dobra as asas e move os elevons e os lemes; a volta e o pouso no simulador; e a última nave do plano, a [Arraia](#arte--a-arraia-o-avião-espacial-do-turismo--modelo-pronto), com a pista de pouso.

### Arte · A Arraia, o avião espacial do turismo ✅ modelo pronto

**O que entrega:** a **Arraia**, que leva 6 turistas e 2 pilotos à órbita baixa e volta planando até uma pista, e o braço da torre por onde eles embarcam.

![A Arraia na pista](img/naves/arraia/m6-arraia.jpg)

*Na pista: as costas brancas com a faixa da empresa, as seis janelas grandes de cada lado, o encaixe para as estações atrás da cabine, e as derivas.*

![O pouso, com o paraquedas de frenagem](img/naves/arraia/m6-arraia-pouso.jpg)

*Depois do toque, o paraquedas de frenagem ajuda a parar. O pequeno, atrás dele, é o que o puxou para fora. Os elevons, na borda de trás das asas, estão baixados. Veja [a abertura em vídeo](video/m6-arraia-paraquedas.mp4).*

![A Arraia no Tucano 2, na plataforma](img/naves/arraia/m6-arraia-tucano.jpg)

*Na subida, ela vai à mostra na ponta do Tucano 2, sem carenagem, com a barriga para longe da torre.*

![O embarque pela passarela da torre](img/naves/arraia/m6-arraia-embarque.jpg)

*Os passageiros entram pela passarela de vidro, que chega à porta nas costas.*

**Por que agora:** o turismo é uma das primeiras rendas que a empresa consegue com gente a bordo, e as cápsulas descem de paraquedas, onde o vento deixar. A Arraia volta para a própria base, numa pista, como um avião.

**A ideia em palavras simples:** a arraia é um peixe chato, em que o corpo e as asas são uma coisa só. A nave é assim: o corpo inteiro sustenta o voo na volta, e ela plana até a pista, sem motor.
- **Na subida,** ela vai em pé, na ponta do Tucano. Se algo der errado, os dois motores dela a empurram para longe do foguete. Por isso não precisa de torre de escape.
- **Na órbita,** os turistas ficam um a três dias olhando a Terra pelas janelas.
- **Na volta,** a barriga de telhas pretas aguenta o calor. Os elevons a manobram, o trem baixa, e um paraquedas ajuda a frear na pista.

**Como sabemos que funciona:**

- **As peças que se movem não batem em nada:** os elevons, o trem, as portas dele e a porta dos passageiros são conferidos em todo o curso. O trem recolhido fica inteiro dentro do corpo, e as rodas baixadas chegam ao chão.
- **Ela cabe na plataforma do Tucano:** o gerador a monta no foguete e recolhe os braços da torre, sem nada encostar. A passarela chega a 37 cm da porta.
- **O peso fecha a conta:** são 15,8 t com o adaptador, e o Tucano 2 leva 17,3 t. Esta conta ainda não foi voada: o simulador ainda não voa foguetes com sólidos ao lado.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#arraia).

**O que fica para depois:** a [pista de pouso](#arte--a-pista-de-pouso-da-arraia--modelo-pronto), o próximo passo; o código que move as peças e troca o braço da torre; e as naves grandes novas, a [Capivara](#arte--a-capivara-o-rebocador-da-lua--modelo-pronto), o Jacaré-açu e o Teiú.

### Arte · A pista de pouso da Arraia ✅ modelo pronto

**O que entrega:** a **pista de pouso**, a construção que a Arraia precisa para voltar à base: a pista de 3 km, a pista de taxiamento, o pátio, o hangar da Arraia, a torre de controle e o prédio dos passageiros.

![O pátio, o hangar e a torre](img/base/pista/m6-pista.jpg)

*O pátio, com a Arraia na vaga; atrás, o hangar, com a porta aberta e outra Arraia dentro, o prédio dos passageiros e a torre. À direita, a pista de taxiamento, que leva à pista.*

![O hangar aberto](img/base/pista/m6-pista-hangar.jpg)

*O hangar: as duas folhas da porta correm para os lados, e a linha amarela guia o reboque até a vaga, entre as plataformas de manutenção.*

![A cabeceira e as luzes de aproximação](img/base/pista/m6-pista-cabeceira.jpg)

*Uma cabeceira: a área de escape, com as divisas amarelas, as faixas brancas e, ao fundo, as barras das luzes de aproximação.*

![A zona de toque](img/base/pista/m6-pista-toque.jpg)

*A zona de toque: as faixas brancas, as barras de luz embutidas dos dois lados do eixo e as marcas escuras dos pneus. À direita, o mastro da rampa de planeio, que guia a descida.*

![A faixa de espera do taxiamento](img/base/pista/m6-pista-espera.jpg)

*Onde o taxiamento encontra a pista: a faixa de espera amarela, a barra de parada vermelha embutida, as luzes de guarda, que piscam, e as placas.*

![Onde ela cabe em Alcântara](img/base/pista/m6-pista-alcantara.jpg)

*No mapa de Alcântara, com o norte em cima: a pista cabe paralela à costa, a 1,5 km a oeste da plataforma (o círculo vermelho).*

**Por que agora:** a Arraia volta planando, sem motor, e não tem onde pousar sem ela. É a última peça do plano das naves.

**A ideia em palavras simples:** é um aeroporto pequeno, de uma pista só. A Arraia chega planando, sem poder arremeter, e por isso a pista é comprida e cheia de luzes que a guiam:
- **As barras de aproximação** apontam o caminho até a pista.
- **As luzes de rampa** mostram se ela está alta ou baixa.
- **As faixas brancas e as barras de luz da zona de toque** dizem onde tocar o chão, e o **ILS** (o localizador, além da cabeceira, e a rampa de planeio, ao lado) guia a descida mesmo sem ver a pista.
- **No taxiamento,** as luzes verdes levam ao pátio, e a barra vermelha e as luzes de guarda mandam esperar antes de entrar na pista.

Depois, ela é rebocada pelo taxiamento até o pátio, onde os turistas descem, e de lá para o hangar.

**Como sabemos que funciona:**

- **A Arraia cabe:** o gerador a reboca da vaga do pátio até a do hangar, passando pela porta aberta, sem tocar em nada.
- **A porta abre:** as duas folhas correm de fechadas a abertas sem bater no hangar.
- **Nada no ar:** a conferência de encaixe passa por todas as partes.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#pista-de-pouso).

**Decisão pendente: o tamanho dela no cenário.** Com as luzes de aproximação, a pista tem 3,8 km, num mapa de 5 km: ela cabe, mas ocupa quase toda a faixa a oeste da plataforma, num chão que varia 50 m de altura. Se ficar apertado, dá para encurtá-la (uns 2 km devem bastar para a Arraia), tirar as luzes de uma ponta ou aumentar o mapa. Fica para decidir quando o jogo posicionar os prédios e der para vê-la no terreno; as opções estão nos [Pedidos do contrato](Arte/ContratoDeModelagem.md#pedidos).

**O que fica para depois:** o código que aplaina o chão onde o jogador puser a pista, abre a porta e traz a Arraia; os números de cabeceira, como decalque, calculados pela direção da pista; e as naves grandes novas, a [Capivara](#arte--a-capivara-o-rebocador-da-lua--modelo-pronto), o Jacaré-açu e o Teiú.

### Arte · A Capivara, o rebocador da Lua ✅ modelo pronto

**O que entrega:** a **Capivara**, uma nave grande, sem tripulação, que mora no espaço e leva as outras naves da órbita da Terra até a da Lua, presas nas costas dela.

![A Capivara com tudo aberto](img/naves/capivara/m6-capivara.jpg)

*A Capivara em órbita. No dorso, os três berços com o encaixe de acoplamento; dos lados, os radiadores em sanfona, abertos; atrás, os dois painéis em leque. No focinho preto, o encaixe principal; acima dele, os olhos (as câmeras) e as orelhas (as antenas).*

![A Capivara levando um Quero-quero Lunar e um Jabuti](img/naves/capivara/m6-capivara-carga.jpg)

*Uma viagem à Lua: o Quero-quero Lunar no berço da frente e o Jabuti no de trás, cada um preso pelo próprio encaixe. O gerador confere cada nave em cada berço e as duplas que cabem juntas.*

![A Capivara dobrada na carenagem da Sucuri](img/naves/capivara/m6-capivara-sucuri.jpg)

*Na subida, ela vai inteira na carenagem da Sucuri, sobre um adaptador que fica no foguete. Os radiadores dobram por cima da barriga, e os leques deitam no casco. Metade da carenagem foi tirada, para mostrar a nave.*

**Por que agora:** até aqui, cada nave da Lua precisava de um foguete inteiro para chegar lá. Com um rebocador que fica no espaço, o foguete só precisa pôr a nave em órbita baixa, que é o trecho mais barato; o resto da viagem é da Capivara, que volta e é usada de novo. É o tipo de coisa que faz uma empresa espacial ficar autossuficiente.

**A ideia em palavras simples:** pense num rebocador de porto, que não leva carga própria e serve para puxar os navios. A Capivara é basicamente um tanque enorme com motores: as naves se prendem no dorso dela, como os passarinhos nas costas da capivara, e ela as leva. Quando o propelente acaba, um tanque em órbita a reabastece pelo engate da barriga.

Duas coisas tiveram de mudar em relação ao estudo para ela caber na Sucuri. O casco afinou de 6,8 m para 6 m, e os radiadores, que no estudo eram chapas de 5,4 m, viraram **sanfonas** de duas folhas, que dobram uma sobre a outra por cima da barriga.

**Como sabemos que funciona:**

- **Nada no ar:** a conferência de encaixe passa por todas as peças. Os closes das dobradiças, dos garfos dos leques, das antenas e dos pés dos berços mostram cada parte encostada onde deve, sem atravessar nada.
- **Tudo se move sem bater:** o gerador abre as duas folhas de cada radiador em doze passos, levanta, abre e gira os leques, e gira as antenas, conferindo contra o casco e contra as outras peças.
- **As naves cabem no dorso:** o Jabuti e o Quero-quero Lunar, com os painéis abertos, em cada berço e aos pares. Dois Jabutis só cabem nos berços 1 e 3; vizinhos, eles se tocam.
- **Ela cabe na Sucuri:** dobrada, com 14 cm de folga até a carenagem, e os bocais a 25 cm do adaptador.
- **O peso fecha a conta:** são 142 t cheia, e a Sucuri leva 240 t a 200 km. Com um Jabuti preso, ela muda a velocidade em 4,5 km/s, e a ida até a órbita da Lua pede uns 4 km/s.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#capivara).

**O que fica para depois:** o código que abre os radiadores e os leques e prende as naves nos berços; o tanque em órbita que a reabastece; e as próximas naves grandes, o [Jacaré-açu](#arte--o-jacaré-açu-a-nave-de-marte--modelo-pronto), que viaja até Marte, e o [Teiú](#arte--o-teiú-a-nave-que-desce-em-marte--modelo-pronto), que desce lá.

### Arte · O Jacaré-açu, a nave de Marte ✅ modelo pronto

**O que entrega:** o **Jacaré-açu**, a nave que leva seis astronautas até Marte e os traz de volta. Tem 42 m, fica sempre no espaço e é montada em órbita, com três módulos.

![O Jacaré-açu montado, com os painéis abertos](img/naves/jacare-acu/m6-jacare-acu.jpg)

*O Jacaré-açu em órbita. Na cabeça, os olhos (as cúpulas de observação), as janelas da cabine e o porto por onde a tripulação chega. No meio do dorso, a sela onde o Teiú, a nave de pouso, viaja preso. As patas são os quatro painéis solares.*

![A Capivara levando a cabeça até os outros dois módulos](img/naves/jacare-acu/m6-jacare-acu-montagem.jpg)

*A montagem: a Capivara leva a cabeça até a cauda e o meio, já juntos. A cabeça vai nas costas dela, de barriga para baixo, presa num dos berços.*

![O encaixe da barriga: fechado, abrindo e estendido](img/naves/jacare-acu/m6-jacare-acu-barriga.jpg)

*O encaixe da barriga, com o módulo virado para cima. Fechadas, as duas portas de telhas somem no escudo; elas recuam, correm por baixo do casco, e o anel sai para se prender na Capivara.*

![Os três módulos na carenagem da Sucuri](img/naves/jacare-acu/m6-jacare-acu-sucuri.jpg)

*Os três lançamentos: a cauda, o meio e a cabeça, cada um numa Sucuri, com os painéis dobrados do lado do casco. Metade da carenagem foi tirada, para mostrar os módulos.*

**Por que agora:** a Capivara abriu o caminho das naves que moram no espaço, e é ela que monta esta. Marte é o destino mais distante planejado para a empresa, e a viagem, de uns sete meses em cada perna, pede uma nave muito maior que uma cápsula.

**A ideia em palavras simples:** uma nave de 42 m não cabe em foguete nenhum, então ela sobe em pedaços, como um navio feito em blocos no estaleiro. Cada parte do jacaré tem uma função:

- **A couraça protege da radiação.** Nas placas do meio vai a água da viagem, e água é um bom escudo. As placas da cauda, longe da tripulação, jogam fora o calor da nave.
- **A barriga serve de freio.** Na chegada, a nave passa de raspão pela atmosfera de Marte, com os painéis dobrados, e o ar a freia. O propelente que isso economiza é o que permite a volta.
- **O escudo tem uma portinha.** Para a Capivara levar cada módulo nas costas, é preciso um encaixe bem no meio das telhas. Ele fica escondido atrás de duas portas, também de telhas, que só abrem na montagem, perto da Terra. O ônibus espacial fazia igual, onde se prendia ao tanque laranja.
- **O dorso leva o Teiú.** Ele desce em Marte com a tripulação e volta ao Jacaré-açu, que espera em órbita.

**Como sabemos que funciona:**

- **Nada no ar:** a conferência de encaixe passa por todas as peças. Os closes acharam o que ela não pega, como a moldura da porta dentro das travas da junção, e isso foi corrigido.
- **Os módulos se juntam:** as bordas, os encaixes e as linhas de propelente se tocam nas duas junções, sem nada se atravessar.
- **Tudo se move sem bater:** os painéis abrem em doze passos e giram a volta toda; os motores inclinam 6°; as travas da sela, a porta e a antena passam por todo o curso.
- **A Capivara leva os módulos nas costas:** o gerador põe cada módulo em cada um dos três berços da nave de verdade, e confere de novo com ele já encostado nos outros. O anel da barriga assenta na junta do berço, a 1 mm, sem atravessar nada. O Jabuti chega ao porto da cabeça sem invadir o espaço do Teiú.
- **Cada módulo cabe na Sucuri,** com 13 cm de folga ou mais até a carenagem.
- **O peso fecha a conta:** cheio, com o Teiú, ele gasta 3,6 km/s na ida e guarda 66 t de propelente, que dão 1,9 km/s para a volta. É conta, e não voo: o simulador ainda não vai a Marte.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#jacaré-açu).

**O que fica para depois:** o código que junta os módulos, abre os painéis e prende o Teiú; o voo até Marte e a freada na atmosfera, no simulador; e o próximo modelo, o [Teiú](#arte--o-teiú-a-nave-que-desce-em-marte--modelo-pronto).

### Arte · O Teiú, a nave que desce em Marte ✅ modelo pronto

**O que entrega:** o **Teiú**, a nave que leva os seis astronautas do Jacaré-açu até o chão de Marte e os traz de volta à órbita.

![O Teiú pousado em Marte, com a porta e a escada abertas](img/naves/teiu/m6-teiu-marte.jpg)

*O Teiú pousado, de pé nas quatro patas, com a porta aberta como plataforma e a escada até o chão. O bloco vermelho tem a altura de uma pessoa. Nos ombros, as naceles com os motores de pouso.*

![O Teiú de carona no Jacaré-açu](img/naves/teiu/m6-teiu-sela.jpg)

*Na viagem de sete meses, ele vai nas costas do Jacaré-açu, preso pela barriga, com as patas dobradas.*

![O Teiú em voo, com as patas dobradas](img/naves/teiu/m6-teiu-voo.jpg)

*Pronto para entrar na atmosfera: as patas em pé ao lado do casco e a barriga de telhas para baixo.*

**Por que agora:** o Jacaré-açu nunca pousa. Sem o Teiú, a tripulação chegaria a Marte só para olhar.

**A ideia em palavras simples:** é o bote do navio. O navio grande fica em alto-mar, em órbita, e o bote leva as pessoas até a praia.

- **A descida:** a barriga de telhas freia no ar fino de Marte. Perto do chão, os motores dos ombros seguram a nave, e as patas abrem.
- **A volta usa combustível de lá.** Subir de Marte gasta umas 37 toneladas de propelente, quase tudo o que o Jacaré-açu consegue levar de carona. Por isso o jogador manda antes, sem ninguém, uma **usina que faz combustível com o ar e o gelo de Marte**. Quando os tanques estiverem garantidos, os astronautas vão. É a ideia dos planos reais para Marte, e dá um bom motivo para começar uma base lá.

**Como sabemos que funciona:**

- **As patas abrem sem bater em nada,** em doze passos, e as quatro solas ficam planas no chão, com a barriga a 1,19 m dele.
- **Ele encaixa no Jacaré-açu:** o anel fica a 1 mm da junta, e as almofadas da sela e o apoio de trás, a 4 mm das telhas ou menos. Os painéis solares do Jacaré giram a volta toda sem tocar nele, e o Jabuti ainda chega ao porto da cabeça.
- **Cabe na Sucuri,** com 11 cm de folga.
- **O peso fecha a conta:** ele chega com 40 t, das quais quase 16 t são carga para a superfície, e o propelente da subida ocupa metade dos tanques. É conta, e não voo: o simulador ainda não vai a Marte.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#teiú).

**O que fica para depois:** as regras da usina de propelente no jogo (o modelo é o [Tamanduá](#arte--o-tamanduá-a-usina-de-marte--modelo-pronto)); o código que abre as patas e solta o Teiú da sela; e a descida em Marte no simulador.

### Arte · O Tamanduá, a usina de Marte ✅ modelo pronto

**O que entrega:** o **Tamanduá**, a usina que faz em Marte o combustível para o Teiú voltar. É a primeira construção da base de lá.

![O Tamanduá trabalhando em Marte](img/naves/tamandua/m6-tamandua.jpg)

*O Tamanduá no chão. Na frente, o focinho com a broca; no peito, a listra e as entradas de ar; atrás, os tanques e a cauda, com os radiadores e o reator na ponta. O bloco vermelho tem a altura de uma pessoa.*

![O Tamanduá abastecendo o Teiú](img/naves/tamandua/m6-tamandua-teiu.jpg)

*As duas mangueiras levam o oxigênio e o metano até o Teiú.*

![O casulo se abrindo, com o Tamanduá encolhido dentro](img/naves/tamandua/m6-tamandua-casulo.jpg)

*Ele viaja encolhido dentro de um casulo de telhas, que o protege na chegada e se abre em duas metades antes do pouso.*

**Por que agora:** o Teiú gasta umas 37 t de propelente para subir de Marte, e não dá para levar tudo isso de carona. Sem a usina, a tripulação não volta.

**A ideia em palavras simples:** é uma cozinha que trabalha sozinha, e a receita só leva coisas de Marte.

- **O focinho busca a água.** Ele fura o chão, derrete o gelo que está embaixo e puxa a água por uma mangueira.
- **O peito cozinha.** Ele puxa o ar de Marte, que é quase todo gás carbônico, e o mistura com a água. O que sai é metano, o combustível, e oxigênio.
- **A cauda dá a energia.** Um reator nuclear pequeno fica longe, na ponta, atrás de um escudo. O "pelo" são as placas que jogam fora o calor dele.

Encher os tanques leva **uns 275 dias**. Por isso a usina vai antes, sem ninguém: a tripulação só sai da Terra quando a volta está garantida.

**Como sabemos que funciona:**

- **Tudo se move sem bater:** as patas, o focinho, a broca, a cauda, os radiadores, o cavalete do reator e a antena passam por todo o curso. As sapatas ficam no chão.
- **Cabe no casulo:** encolhido, com a cauda guardada dentro do quadro. O casulo cabe em qualquer berço da Capivara e na carenagem da Sucuri.
- **A receita fecha:** 18 t de gelo e 22 t de ar dão as 37 t de propelente, com sobra de oxigênio, e os tanques têm espaço para elas. É conta, e não simulação.

Os detalhes estão no [contrato](Arte/ContratoDeModelagem.md#tamanduá).

**O que fica para depois:** as regras no jogo (onde há gelo, quanto falta para encher e a trava da viagem da tripulação) e o código que pousa a usina e estende as mangueiras.

### Arte · Revisão de encaixe em todos os modelos (obrigatória, a fazer)

**O que vai entregar:** todos os modelos já feitos sem nenhuma parte no ar e sem nenhuma parte atravessando outra. Pedido do dono do projeto em 21/12/2026, como obrigatório.

**Por que é preciso:** os modelos são gerados por código, peça por peça, e cada corrimão, cano ou caixa é uma parte solta que só parece presa porque encosta nas outras. Quando uma conta erra por alguns centímetros, a parte fica flutuando, e isso só aparece num close. O dono do projeto achou casos assim na Arraia, na Caranguejeira e "em outros cantos".

**A ideia em palavras simples:** é como conferir se cada parafuso de uma estante está mesmo encostado na madeira. Uma conferência automática, `Tools/Art/encaixe.py`, separa cada peça nas partes soltas e mede a distância de cada uma até as outras; a que fica a mais de 2 cm de tudo é apontada. Ela já roda na Arraia e na Caranguejeira, onde achou e ajudou a corrigir os canos da coxa, as caixas dos quadris, as escoras do estágio de frenagem e os corrimãos da porta.

**O defeito ao contrário:** uma parte que invade a outra e a atravessa, como a antena da Caranguejeira, cortada pelo guarda-corpo do convés (já corrigida). Encostar é certo; atravessar, não. Esse a conferência automática não separa de um encaixe certo, porque um tubo que entra num tambor também cruza as faces dele, e por isso pede olho, com muita cautela, em cada cruzamento.

**A conferência melhorou em 21/12/2026:** a primeira versão só exigia que cada parte encostasse em alguma outra, e um grupo de partes presas entre si, mas longe do corpo, passava. Agora ela junta as partes em grupos ligados e aponta todo grupo que não chega ao corpo. A Arraia, a Caranguejeira e a pista passaram pela versão antiga e precisam passar de novo.

**Uma ferramenta nova para o defeito ao contrário (22/12/2026):** `encaixe.crossings` lista todos os pares de partes que se cruzam numa peça, com o tamanho e o lugar. Ela não decide sozinha o que é certo, mas dá a lista para conferir. No Tamanduá, achou oito casos que os closes não mostravam. O Jacaré-açu, o Teiú e a Capivara ainda não passaram por ela.

**O que falta:** ligar a conferência no gerador de cada modelo antigo (foguetes, prédios, plataformas, naves e cenário), corrigir o que ela achar e olhar os closes de cada um com zoom, porque a conferência não pega um vão menor que 2 cm, uma peça encostada no lugar errado nem uma peça atravessando outra. Desde já, todo modelo novo ou alterado passa por ela (regra no `CLAUDE.md`).

### Arte · Repasse de detalhes nos foguetes (em andamento)

**O que vai entregar:** os foguetes que já existem com o mesmo acabamento das naves, por pedido do dono do projeto em 20/12/2026. As formas, as medidas e os encaixes não mudam.

**Por que agora:** as naves, que faltavam para as missões, ficaram prontas. Os foguetes passam um de cada vez, e cada um aproveita para passar também pela [revisão de encaixe](#arte--revisão-de-encaixe-em-todos-os-modelos-obrigatória-a-fazer).

**O que entra em cada foguete:**

- **Respiros e válvulas de alívio dos tanques.** Hoje quase nenhum tem. Nos foguetes reais, o propelente gelado ferve um pouco o tempo todo, e o gás precisa sair: é dali que vem a fumacinha branca antes do lançamento. Cada saída ganha um socket `Vent_*`, para o código soltar o vapor.
- **Tubos de enchimento e dreno,** com as tampas e as placas de ligação com a torre.
- **Jatos de manobra** nos estágios de cima, que precisam se apontar entre uma queima e outra. São necessários, e não enfeite, por decisão do dono do projeto. Cada grupo ganha um socket `Rcs_*`, para o código soltar o sopro de gás quando o estágio gira.
- **Mantas térmicas,** radiadores e garrafas de gás, onde fazem sentido.
- **Escotilhas de verdade,** com moldura, dobradiça e trava, no lugar das chapas lisas, e corrimãos para os técnicos.
- **Emendas e rebites** mais finos, cabos, antenas e câmeras de bordo.

**Como sabemos que funciona:** closes de cada detalhe; as conferências de encaixe e de folga com a plataforma; e, no fim, o desempenho medido com o foguete mais detalhado na tela.

**O primeiro: o Kestrel 9 (23/12/2026).** É o foguete que voa no jogo, e era o mais liso de todos.

![A base do Kestrel 9: os motores saem de poços na placa térmica, com as bombas, os canos e os escapes à mostra](img/foguetes/kestrel9/m3-kestrel9-motores.jpg)

*Cada motor sai do seu próprio poço, com a bomba, os canos e o escape à mostra.*

![Um grupo de quatro jatos de manobra e uma antena no segundo estágio do Kestrel 9](img/foguetes/kestrel9/m3-kestrel9-jatos.jpg)

*Os quatro bocais pequenos giram o segundo estágio no espaço, onde não há ar para as aletas empurrarem.*

![A traseira do segundo estágio, com as garrafas de hélio e o cone que passa a força do motor para o foguete](img/foguetes/kestrel9/m3-kestrel9-traseira.jpg)

*Por trás do segundo estágio, que só aparece na separação: as bolas pretas são garrafas de hélio, que mantêm os tanques cheios de pressão.*

As mangueiras da torre agora têm onde se ligar: há uma placa com engates em frente a cada mastro e a cada braço da plataforma.

**O segundo: o Albatroz (23/12/2026).** Era o que tinha mais partes soltas, e o primeiro estágio dele era um cano liso.

![O fundo do Albatroz: os motores saem de poços na placa térmica](img/foguetes/albatroz/m3-albatroz-motores.jpg)

*Os dezenove motores do primeiro estágio, cada um no seu poço.*

![O topo do primeiro estágio do Albatroz, com a escotilha, uma grade aberta, um pino de captura e os jatos de manobra](img/foguetes/albatroz/m3-albatroz-topo.jpg)

*O topo do primeiro estágio: a escotilha dos técnicos, as grades que o guiam na volta e o pino por onde a torre o segura.*

Quase todas as partes soltas eram as telhas pretas da nave, finas como papel e pairando a 2 cm do casco. Agora elas têm corpo e encostam. A varredura também achou uma antena montada ao contrário, virada para dentro da nave.

**O terceiro: a Sucuri (23/12/2026).** As manchas da pele dela pairavam a mais de 2 cm do casco, e agora são uma camada de tinta grossa, presa nele.

![A base da Sucuri: a saia verde com portas e ferragens, entre dois foguetes sólidos](img/foguetes/sucuri/m3-sucuri-saia.jpg)

*A saia do núcleo: as portas dos técnicos e, embaixo, as ferragens por onde a plataforma segura o foguete.*

![A escotilha do interestágio da Sucuri, entre as carenagens amarelas dos motores de separação](img/foguetes/sucuri/m3-sucuri-escotilha.jpg)

*A escotilha entre os dois estágios. As carenagens amarelas guardam os motores pequenos que afastam um estágio do outro.*

**O quarto: o Guará (23/12/2026).** O foguete da Lua divide muitas peças com a Sucuri, e parte do trabalho já veio pronta.

![O interestágio do Guará, com a escotilha dos técnicos e as carenagens vermelhas dos motores de separação](img/foguetes/guara/m3-guara-escotilha.jpg)

*A escotilha por onde os técnicos entram entre os estágios.*

![A traseira do terceiro estágio do Guará, com as garrafas de gás em volta do motor](img/foguetes/guara/m3-guara-traseira.jpg)

*O motor que leva a nave à Lua, com as garrafas de gás presas em volta. Antes, elas ficavam 6 cm no ar.*

**O quinto: o Tucano (23/12/2026).** Um foguete central cercado por dois sólidos, e nele a varredura achou os defeitos mais graves até aqui: o motor do meio atravessava o fundo, e os bocais dos sólidos estavam soltos no ar.

![A base do Tucano: o núcleo branco e laranja entre os dois foguetes sólidos, com portas e ferragens](img/foguetes/tucano/m3-tucano-saia.jpg)

*A base: o núcleo fica pendurado entre os dois sólidos, que são quem apoia na plataforma. O cano branco leva o oxigênio até o motor.*

![O anel entre os tanques do Tucano, com o respiro e a chegada do cano de oxigênio](img/foguetes/tucano/m3-tucano-anel.jpg)

*O anel entre os tanques: a peça em gota é o respiro, por onde sai o gás que ferve lá dentro.*

**O sexto: o Jaburu (23/12/2026).** Corpo fino de aço e cabeça larga, como a ave. Os cinco motores dele também atravessavam o fundo, e agora cada um sai do seu poço.

![O fundo do Jaburu: os motores saem de poços na placa térmica, entre as aletas](img/foguetes/jaburu/m3-jaburu-motores.jpg)

*Os motores nos poços e, na faixa preta, as portas dos técnicos e uma das ferragens por onde a plataforma segura o foguete.*

![O interestágio preto do Jaburu, com a escotilha e os corrimãos](img/foguetes/jaburu/m3-jaburu-escotilha.jpg)

*A escotilha entre os estágios. As peças redondas embaixo são os motores que freiam o primeiro estágio na separação.*

**O sétimo: o Gavião (23/12/2026).** Um núcleo e quatro laterais em cone, que se inclinam para ele. Essa inclinação escondia um defeito: a base de cada aleta era reta, e o alto dela ficava a 4 cm do casco. Os treze motores do chão também ganharam poços.

![A base do Gavião: as placas das mangueiras, as portas e as ferragens nos laterais](img/foguetes/gaviao/m3-gaviao-mangueiras.jpg)

*Entre dois laterais, de frente para um mastro da plataforma: cada placa de borda amarela recebe uma mangueira de combustível e uma de oxigênio.*

![O fundo do Gavião: os motores saem de poços nas placas térmicas](img/foguetes/gaviao/m3-gaviao-fundo.jpg)

*O fundo, com três motores em cada lateral e um no núcleo, cada um no seu poço.*

**O oitavo: o Colibri (23/12/2026).** O foguete pequeno que volta e pousa em pernas. As peças novas entraram em tamanho menor, porque ele tem só 1,1 m de largura em cima. Ganhou o que um foguete que pousa precisa: trincos para segurar as pernas na subida, radares que medem a altura e câmeras viradas para o chão.

![A dobradiça da perna do Colibri, aberta, com o pino que atravessa as duas orelhas](img/foguetes/colibri/m3-colibri-dobradica.jpg)

*A dobradiça de uma perna aberta. Antes, a casca da perna passava por dentro das duas orelhas de metal; agora há folga, e um pino as atravessa.*

![A ligação do Colibri com a mesa de lançamento, o radar de pouso e uma perna dobrada](img/foguetes/colibri/m3-colibri-ligacao.jpg)

*Embaixo, a placa por onde ele é abastecido. O quadrado claro é um radar de pouso, ao lado da perna dobrada.*

**O nono: o Quero-quero, com a Sonda (23/12/2026).** Os dois mostram os tanques redondos, e era neles que estava o defeito: canos e barras passavam por dentro das esferas. Na Sonda, a treliça tinha quatro lados, e o meio de cada um entrava nos tanques. Com oito lados, ela dá a volta por fora.

![A treliça da Sonda, com os canos e os fios por fora dos tanques](img/foguetes/quero-quero/m3-quero-sonda-tanques.jpg)

*A treliça de oito lados. A caixa branca é o controle, e os fios dela descem até o motor sem encostar nos tanques.*

![O 2º motor do Quero-quero, preso ao casco por seis vigas](img/foguetes/quero-quero/m3-quero-motor2.jpg)

*O 2º estágio visto por baixo. Antes, o motor não se prendia em nada; as seis vigas levam a força dele ao casco.*

**As peças avulsas (23/12/2026).** São as que o jogador vai usar para montar os próprios foguetes: três tamanhos, com quatro gerações de tecnologia em cada um. Em todas as doze combinações, os motores atravessavam o fundo do foguete, e agora saem de poços. Os detalhes novos ficam no mesmo lugar em qualquer geração, para as peças combinarem quando o jogador misturar.

![O fundo da base pesada de última geração, com os 19 motores nos poços](img/foguetes/pecas/m3-pecas-fundo.jpg)

*A base da classe pesada, com 19 motores. Cada um tem o seu poço, na medida da bomba que o alimenta.*

![As peças médias da primeira geração, de chapa rebitada](img/foguetes/pecas/m3-pecas-rebitadas.jpg)

*As peças médias da primeira geração. Os reforços verticais do casco param em volta das portas, como numa construção de verdade.*

**O último: o Carcará (23/12/2026).** O foguete pequeno de combustível sólido, e o mais fino de todos. Os três bocais não estavam presos nos motores, e o motorzinho de cima flutuava entre os tanques. Agora cada um tem a sua fixação.

![O bocal do Carcará, com a flange aparafusada e o atuador que o inclina](img/foguetes/carcara/m3-carcara-bocal.jpg)

*O bocal do 1º motor. O braço ao lado é o atuador, que inclina o bocal para guiar o foguete: antes, a ponta de cima dele acabava no ar.*

![As saias do Carcará, com as portas e o conduíte dos cabos](img/foguetes/carcara/m3-carcara-saias.jpg)

*As saias entre os motores, na versão de carbono e na de aço. A faixa vertical é o conduíte dos cabos, que agora vai de uma ponta à outra do foguete.*

**A plataforma de nível 1 (23/12/2026).** É a improvisada, com tudo sobre rodas, e o defeito estava nos objetos: o tanque da carreta não se apoiava nos eixos, os refletores flutuavam e os cilindros de gás não tinham fundo no cesto. Como o caminhão e os refletores aparecem em outros prédios, o conserto na origem vale para todos.

![A traseira da carreta de oxigênio, com as válvulas e a mangueira ligada](img/base/plataforma/m2-plataforma-n1-carreta.jpg)

*A carreta de oxigênio. As portas abertas mostram as válvulas, e a mangueira leva o oxigênio até a mesa de lançamento.*

![O contêiner que virou sala de instrumentos, com a porta, a janela e o quadro elétrico](img/base/plataforma/m2-plataforma-n1-sala.jpg)

*A sala de instrumentos, montada num contêiner. Ela foi refeita, porque a primeira versão tinha a porta e a janela coladas por fora da parede.*

**A plataforma de nível 2 (24/12/2026).** É a industrial, a que o jogo usa com o Kestrel 9, e as do Tucano, do Gavião e do Jaburu dividem com ela a torre e o pátio. Um conserto só resolveu as quatro. A pergunta que guiou o trabalho foi: uma pessoa conseguiria trabalhar aqui? A resposta era não. O elevador atravessava os pisos, a escada da esfera de oxigênio começava a 3,4 metros do chão, e os canos passavam por dentro das vigas.

![A escada da torre, com as passarelas que levam a cada piso e a porta do elevador](img/base/plataforma/m2-plataforma-n2-torre.jpg)

*Agora dá para subir a pé do chão ao teto. Cada patamar tem uma passarela até o piso, por onde as vigas cruzadas deixam passagem.*

![A saída da esfera de oxigênio, com a curva, as flanges e a válvula na linha](img/base/plataforma/m2-plataforma-n2-canos.jpg)

*A linha de oxigênio saindo da esfera. Antes, os canos se encontravam em quina ou numa bola. Agora cada linha é um cano só, com curvas, flanges parafusadas e a válvula no meio do caminho.*

![A casa elétrica, com o telhado de duas águas, as portas e as escadas de grade](img/base/plataforma/m2-plataforma-n2-casa.jpg)

*A casa elétrica foi refeita. Os cabos entram por uma abertura na parede, e um transformador ao lado a alimenta.*

![A plataforma de nível 2 dentro do jogo, na contagem, com os tanques, a casa elétrica e a esfera de oxigênio](img/base/plataforma/m2-plataforma-n2-no-jogo.jpg)

*A plataforma dentro do jogo, a 9 segundos da partida.*

**Como sabemos que funciona:** os geradores param se alguma parte ficar solta ou se um cabo terminar no ar, os braços giram o curso inteiro sem bater, e nada entra no foguete montado. A importação na Unreal confere que as medidas e os encaixes são os de antes.

**A plataforma de nível 3 (24/12/2026).** É a de ponta, com a torre de 128 metros, e as do Guará, do Sucuri e do Albatroz são cópias dela. Era a mais bonita das três e a que tinha mais defeitos: 534 grupos de partes soltas. A pergunta foi a mesma da de nível 2: uma pessoa conseguiria trabalhar aqui? O elevador parava a 85 centímetros de cada piso, e a passarela da tripulação terminava no vazio.

![A plataforma de nível 3 inteira, com a torre branca, o reservatório de água e as esferas](img/base/plataforma/m2-plataforma-n3-inteira.jpg)

*A plataforma inteira, com o foguete pesado de projeto.*

![A passarela da tripulação, de vidro, chegando a um piso da torre com guarda-corpo](img/base/plataforma/m2-plataforma-n3-tripulacao.jpg)

*A passarela da tripulação agora chega a um piso, ligado aos elevadores e às cestas de fuga.*

![A casa de válvulas, com a fachada de vidro, os canos entrando na parede e os painéis solares](img/base/plataforma/m2-plataforma-n3-valvulas.jpg)

*A casa de válvulas, refeita com janelas de verdade, porta automática e passagens para os canos.*

![A vala de chamas vista de cima, com o concreto queimado que clareia aos poucos](img/base/plataforma/m2-plataforma-n3-fuligem.jpg)

*A vala de chamas. A marca do fogo escurece o concreto aos poucos, em três tons. Antes, era uma mancha recortada, que no jogo parecia uma sombra quebrada. A marca nova vale para os três níveis.*

**Como sabemos que funciona:** a conferência de encaixe passa nas quatro plataformas e nas peças móveis, os braços e a passarela giram o curso inteiro sem bater, e o guindaste dá a volta completa. Alguns erros só apareceram no zoom, como canos que se atravessavam: por isso cada imagem é olhada de perto antes da aprovação.

**As dez naves (24/12/2026).** Foi a segunda passada nelas. Uma regra guiou o trabalho: nada pode parecer pendurado, colado ou improvisado, nem de perto. A conferência automática olhava cada peça sozinha, e por isso deixava passar o pior defeito de todos: na Caranguejeira, os motores de pouso flutuavam 13 centímetros abaixo do suporte.

![Um motor de pouso da Caranguejeira, com a nacele, as escoras e os canos](img/naves/caranguejeira/m6-caranguejeira-motor.jpg)

*Um dos seis motores de pouso da Caranguejeira. A caixa branca nasce do corpo, a placa embaixo dela recebe a força, e a junta amarela deixa o motor inclinar.*

![A pata da Caranguejeira, com a garrafa de nitrogênio e os canos presos](img/naves/caranguejeira/m6-caranguejeira-pata.jpg)

*A pata. O tubo azul começava e acabava no meio do nada. Agora é uma garrafa de nitrogênio, com o cano que alimenta o amortecedor.*

![O piso do Quero-quero Lunar, em painéis de grade](img/naves/quero-quero-lunar/m6-quero-lunar-conves.jpg)

*O piso do Quero-quero Lunar era de ripas soltas. Agora são oito painéis de grade, da borda até a cabine.*

![Um motor de pouso do Tamanduá, preso numa placa entre as vigas](img/naves/tamandua/m6-tamandua-motor.jpg)

*O quadro do Tamanduá. As vigas se encontram em blocos parafusados, e o motor sai de uma placa entre elas.*

![A placa solar da Saúva, em forma de folha](img/naves/sauva/m6-sauva-folha.jpg)

*A placa solar da Saúva. Cada célula é cortada na medida, para acompanhar a curva da folha.*

![A cauda da Arraia, com os dois motores e a tampa do paraquedas numa carenagem só](img/naves/arraia/m6-arraia-cauda.jpg)

*A cauda da Arraia foi refeita: uma carenagem só envolve os motores e o tubo do paraquedas.*

**O paraquedas da Arraia agora abre.** Antes, ele só existia aberto, com os cabos saindo de uma tampa fechada. A ideia do dono do projeto foi fazer como num avião de verdade: a tampa salta, um paraquedas pequeno puxa a bolsa, e só então o grande abre. Ele para meio aberto por um instante, para não dar um tranco, e depois enche. **Em vídeo:** [a abertura inteira](video/m6-arraia-paraquedas.mp4).

![O paraquedas pequeno da Arraia puxando a bolsa para fora do tubo](img/naves/arraia/m6-arraia-paraquedas.jpg)

*O paraquedas pequeno puxa a bolsa. Dentro dela estão os cabos e o paraquedas grande, dobrados.*

As formas do pano ficam gravadas na própria peça, e dois números dizem quanto ele já saiu da bolsa e quanto já encheu. O jogo vai usar esses dois números quando a Arraia pousar.

![Seis momentos da abertura do paraquedas, lado a lado, dentro da Unreal](img/naves/arraia/m6-arraia-paraquedas-unreal.jpg)

*O teste dentro da Unreal, com seis momentos da abertura lado a lado: o pano sai esticado da bolsa, para meio aberto e enche.*

**Como sabemos que funciona:** há três conferências novas. Uma monta a nave e procura peças que não encostam em nenhuma outra. Outra lista os tubos que terminam no ar. A terceira segue a abertura do paraquedas à procura de panos sobrepostos, que faziam as cores piscarem. As dez naves passam, e continuam cabendo nos seus foguetes. Mesmo assim, boa parte dos defeitos foi achada pelo dono do projeto, olhando as imagens de perto.

**O que falta:** com o Carcará, todos os foguetes estão prontos. A varredura feita antes do repasse contou 5.249 grupos de partes soltas, a mais de 2 cm do corpo. Os 2.671 dos foguetes estão corrigidos, e também os 4 dos mastros pequenos. Os outros 2.574, das plataformas e das torres, também: os três níveis estão prontos, com as cópias e a área de pouso. As naves e a bancada de teste também. Faltam os outros prédios da base e, por último, a medição de desempenho.

**Revisão dos objetos improvisados (obrigatória, pedida pelo dono do projeto em 25/12/2026).** Olhando os prédios com zoom, ele achou objetos com cara de "maquete de ensino fundamental": grama feita de pontinhas afiadas, árvores que parecem peças de montar, um canhão de espuma que ninguém reconhecia. A regra agora é que nada disso fica: todo objeto precisa ser reconhecido sem explicação e aguentar a câmera de perto, mesmo o que é só enfeite. Ela está no `CLAUDE.md` e vale para todo modelo novo.

*A ideia em palavras simples:* um prédio caprichado com uma árvore de brinquedo na porta parece inteiro de brinquedo. Como muitos objetos saem da mesma peça comum, consertar a peça uma vez conserta todos os prédios que a usam. A lista abaixo é a primeira passada; cada prédio a completa quando chegar a vez dele.

| Objeto | O defeito | Onde aparece | Quando |
|---|---|---|---|
| Canhão de incêndio | Um tubo vermelho com outro em cima | Bancada, plataformas, área de pouso | ✅ Refeito em 25/12/2026; falta o depósito |
| Motobomba e mangueiras | A mangueira entrava no motor elétrico, ou acabava na beira de um cano | Bancada, plataforma de nível 1 | ✅ Refeitas em 25/12/2026; falta o depósito |
| Grama dos jardins | Um tapete verde liso com pontas espetadas e espaçadas | Administração, controle, P&D, cargas, rastreio, portaria, bombeiros, solar, eólica, galpão de nível 3 | ✅ Refeita em 25/12/2026 |
| Árvores dos jardins | Copa em bola, de losangos grandes, todas iguais | Os mesmos | ✅ Refeitas em 25/12/2026 |
| Arbustos e cercas-vivas | Um bloco verde com folhas espetadas | Os mesmos | ✅ Refeitos em 25/12/2026 |
| Cobertura do posto, batentes e bomba do depósito | Uma laje sobre postes quadrados, caixas amarelas soltas no chão | Depósito | No depósito |
| Estantes de peças | Caixas lisas sem nada escrito, no lugar de peças | Fábrica, galpão | Na fábrica |
| Janelas | Um retângulo preto colado na parede | Fábrica de nível 1, contêineres do depósito e do galpão | Em cada um |
| Escadas dos tanques | Acabavam no nada: sem patamar no fim, e com o corrimão sumindo no meio | Esferas e reservatórios da bancada e das plataformas | ✅ Refeitas em 25/12/2026; faltam os tanques grandes do depósito e a caixa-d'água dos bombeiros |
| Pátio de treino dos bombeiros | Caçambas, tapume e contêineres de formas simples | Bombeiros | No apoio |

**Os jardins (25/12/2026).** Dez construções têm jardim, e todas usavam a mesma grama espetada e a mesma árvore de brinquedo. Agora são plantas que qualquer brasileiro conhece da rua: o oiti, que dá sombra nas praças do Nordeste, o ipê-amarelo florido, a palmeira-imperial, a ixora vermelha, a cerca-viva aparada e, dentro dos prédios, o lírio-da-paz.

![Um jardim com oitis, um ipê-amarelo, palmeiras-imperiais, ixoras e gramado, visto do caminho](img/cenario/vegetacao/m2-jardim-plantas.jpg)

*As plantas novas, numa cena de teste. Renderização de revisão do Blender.*

![O jardim da administração de nível 2, com a fonte e as palmeiras](img/cenario/vegetacao/m2-jardim-administracao.jpg)

*Na sede da administração, palmeiras-imperiais em volta da fonte.*

![As plantas novas dentro do jogo: oitis, ipês floridos, ixoras e blocos de cerca-viva sobre a grama](img/cenario/vegetacao/m2-jardim-na-unreal.jpg)

*Um teste dentro do jogo, com as plantas espalhadas ao acaso, só para conferir as cores e as sombras.*

*A ideia em palavras simples:* um metro quadrado de gramado de verdade tem milhares de folhas. Desenhar cada uma dentro do modelo do prédio seria impossível: só a sede de nível 3 tem mais de 9 mil m² de grama. A saída é a dos carimbos: desenha-se um quadrado de grama muito bem, e o prédio só guarda onde carimbá-lo. O mesmo vale para as árvores.

*Como sabemos que funciona:* a importação na Unreal confere a altura e a copa de cada planta, e que todas as citadas nos jardins existem. As imagens dos dez prédios foram olhadas de perto, e isso mostrou outros defeitos, já corrigidos: árvores que nasciam direto do concreto, vasos sem terra e um meio-fio que fechava a passagem dos caminhos.

*O que falta:* o jogo ainda não planta as cópias, porque os prédios também ainda não estão no mapa. O peso delas vai ser medido quando isso acontecer.

**A ordem dos prédios (aprovada em 24/12/2026).** Antes de mexer no primeiro, todos foram olhados e conferidos. Os quatro mais antigos são os mais fracos, e muitos defeitos se repetem: uma cobertura solar consertada na origem resolve em vários prédios. Vai um pacote por prédio, nesta ordem:

| # | Prédio | Partes soltas | Pontas no ar | O que mais pesa |
|---|---|---|---|---|
| 0 | ✅ Objetos comuns, junto com a bancada | – | – | Bombas, mangueiras, canhões de incêndio, escadas de tanque e fachadas, que aparecem em vários prédios |
| 1 | ✅ Bancada de teste | 0 (eram 225) | 0 (eram 2) | O motor mal preso, o duto que entrava por um buraco irregular, muitas caixas lisas |
| – | ✅ Grama e árvores dos jardins | – | – | Pontas espetadas e copas de peças grandes, em dez construções |
| 2 | Depósito de propelente | 587 | 37 | Os canos que se encontram em bolas, e a ponte de tubos que acaba no ar |
| 3 | Galpão de integração | 2.964 | 569 | A passarela que termina no vazio, e as cabines em contêineres improvisados |
| 4 | Fábrica | 8.765 | 424 | As manchas da parede, que parecem espinhos, e as estantes com caixas lisas |
| 5 | Preparação de cargas | 1.273 | 318 | O chuveiro de ar, que é uma parede sem porta nem bicos |
| 6 | Rastreio | 3.202 | 536 | As muretas ocas; metade dos soltos são os pontos do globo |
| 7 | Controle de missão | 1.032 | 406 | Acabamento |
| 8 | P&D | 822 | 1.047 | Os cabos e canos sem ligação |
| 9 | Administração | 1.857 | 1.169 | Reparo; a ala do museu passa a se chamar área de visitas, sem redesenho |
| 10 | Apoio: portaria, bombeiros e subestação | 328 | 255 | A fiação da subestação e os bombeiros |
| 11 | Energia: solar e eólica | 703 | 210 | Pequenos consertos |
| 12 | Pista de pouso | 11 | 0 | Quase pronta |

As folhas e a grama ficam fora da conta. **O museu fica para depois:** ele vai ser refeito por inteiro quando houver os novos satélites e as bases espaciais, para mostrar o acervo de verdade. A medição de desempenho vem depois de todos os prédios.

| Foguete | Grupos soltos |
|---|---|
| Kestrel 9 | 0 |
| Peças pequenas | 0 (eram 8) |
| Carcará | 0 (eram 16) |
| Peças médias | 0 (eram 16) |
| Peças pesadas | 0 (eram 45) |
| Quero-quero e Sonda | 117: os 8 do foguete estão corrigidos, e os 109 da plataforma e do mastro também |
| Colibri | 125: os 4 do foguete estão corrigidos, e os 121 da plataforma, do mastro e da área de pouso também |
| Gavião | 239: os 90 do foguete estão corrigidos, e os 149 da plataforma também |
| Jaburu | 327: os 174 do foguete estão corrigidos, e os 153 da plataforma também |
| Tucano | 424: os 274 do foguete estão corrigidos, e os 150 da plataforma também |
| Guará | 887: os 240 do foguete estão corrigidos, e os 647 da torre também |
| Sucuri | 982: os 351 do foguete estão corrigidos, e os 631 da torre também |
| Albatroz | 2.063: os 1.445 do foguete estão corrigidos, e os 618 da torre também |

### Arte · A fila dos próximos prédios

Com a meta de a empresa se tornar completa (veja o GDD, "Da prestadora à empresa completa"), a base vai ganhar prédios que não servem para lançar, mas rendem e contam a história da empresa. Esta é a fila, combinada em 17/12/2026. Cada prédio vai sair nos três níveis, como os outros, e o que destrava cada um vai ser definido com a economia do M4.

**Prédios de renda:**

| Prédio | Como rende |
|---|---|
| Museu de foguetes e satélites | Ingressos; o acervo cresce com os marcos da empresa. **Estacionado (24/12/2026):** será refeito por inteiro depois dos novos satélites e das bases espaciais. As peças dos foguetes já existem nas três classes (o primeiro modelo está no branch `arte/museu`) |
| Arquibancada de lançamento | Ingressos para ver os voos, com mais público nos lançamentos marcantes |
| Hotel e resort | Turistas, imprensa e equipes de clientes; depois, os turistas espaciais |
| Loja da empresa | Vendas para os visitantes |
| Centro de dados de satélites | Venda das imagens e dos dados dos satélites da própria empresa |
| Aluguel de bancada e laboratório | Outras empresas pagam para testar motores e cargas |
| Centro de treinamento de astronautas | Treina as tripulações de clientes |
| Fábrica de satélites | Satélites prontos, vendidos ou lançados pela própria empresa |
| Recuperação de estágios | Barateia cada voo e vende peças revisadas |
| Universidade | Mensalidades e contratos de pesquisa; acelera o P&D |
| Centro de controle para clientes | Opera satélites de terceiros por contrato |
| Porto espacial comercial | Voos de passageiros, no fim do jogo |

**Energia:** a fazenda solar e o parque eólico [já estão modelados](#arte--a-fazenda-solar-e-o-parque-eólico--modelo-pronto).

## M2.6 · Falhas visíveis

**O que entrega:** as falhas que a simulação já calcula passam a aparecer na tela. Hoje, quando a estrutura cede, o propelente acaba, um motor se perde ou o foguete cai, o voo só para, e o foguete fica congelado no céu. Depois deste passo:

- **Falha estrutural:** o foguete se desfaz, com explosão, fogo e destroços que caem pela gravidade da simulação, como os estágios separados.
- **Perda de motor:** a pluma daquele motor apaga, e o motor pode pegar fogo. O console já fica âmbar.
- **Falta de propelente:** os motores se apagam, e o estágio segue sem empuxo até cair.
- **Impacto:** a explosão no chão ou no mar.
- **Segurança de voo:** o botão que destrói um foguete fora de controle, previsto no GDD. É a primeira decisão de aborto do jogador.
- **Câmeras e consoles reagem:** o diretor mostra a falha, e os consoles registram o que aconteceu e quando.

**Por que agora, e não no M5:** o sorteio das falhas depende da confiabilidade de cada peça. A peça vem com o editor (M3), e a confiabilidade, com a P&D (M5). Já a imagem da falha não depende de nada disso. Feita antes, ela fica pronta e testada, e quando o sorteio chegar, já haverá o que mostrar.

**A ideia em palavras simples:** a simulação decide, e a Unreal desenha, como em todo o resto. Uma falha é um evento da simulação, com instante e estágio, e os efeitos só reagem a ele. Para testar sem esperar um sorteio, as falhas podem ser forçadas pelo console (`ov.Fail motor 3`, `ov.Fail estrutura`) e pela linha de comando, como as falhas de motor já são no `LaunchSim`.

**O que pede da arte:** pouco. Destroços genéricos (pedaços de casco e de tanque) e os efeitos de fogo e fumaça. Os pedidos entram no contrato de modelagem quando o passo começar.

**Como vamos saber que funciona:** os eventos das falhas forçadas saem iguais no jogo e no `LaunchSim`, e capturas de cada falha, de uma única execução, mostram o efeito no instante certo.

## M3 · Editor de foguetes

Peças livres, com encaixe por pontos definidos, números de desempenho ao vivo e lançar o próprio projeto. O jogador cria o foguete com peças compradas ou feitas na fábrica dele, e pode partir de um modelo pré-definido. Cada classe terá 3 ou 4 modelos diferentes; o primeiro de cada uma (Swift, Kestrel e Harpia) já existe, em quatro versões, uma por qualidade. [As peças da classe pequena](#arte--as-peças-do-foguete-pequeno--modelo-pronto), [as da média](#arte--as-peças-do-foguete-médio--modelo-pronto) e [as da pesada](#arte--as-peças-do-foguete-pesado--modelo-pronto) já estão modeladas. Qualquer foguete também pode ser desmontado no ar, para aprender, modificar ou investigar uma falha. O contrato de modelagem já prepara esse passo: os motores são peças separadas, presas por sockets, e as cores vêm por função (slots de material) para a pintura da empresa.

## M4 · Base RTS e economia

Plataforma, fábrica, bancada de teste, dinheiro e os primeiros contratos.

## M5 · Pesquisa e desenvolvimento e campanha inicial

Árvore tecnológica, reputação, falhas e seguros.

## M6+ · Lua, Marte e concorrência

Esferas de influência e pouso, empresas concorrentes controladas por IA, estações e missões tripuladas. O multiplayer vem por último.

---

## Glossário

| Termo | Significado |
|---|---|
| **Apogeu / perigeu** | O ponto mais alto e o mais baixo da órbita. |
| **Max-Q** | O momento de maior pressão dinâmica, quando o ar mais força a estrutura do foguete. |
| **Δv (delta-v)** | Quanto o foguete ainda consegue mudar a própria velocidade com o propelente que tem. O Δv que sobra na órbita é a folga do voo. |
| **Inclinação** | O ângulo entre o plano da órbita e o equador. De um sítio, o lançamento mais barato vai para leste, com inclinação igual à latitude. |
| **Tombo (pitchover)** | A inclinação inicial que o controle dá ao foguete logo acima da torre, para a gravidade continuar a curva. |
| **Giro gravitacional** | Inclinar o foguete aos poucos e deixar a gravidade curvar a trajetória, em vez de forçar a curva com os motores. |
| **Guiagem em malha fechada** | O computador de bordo mede onde está e corrige o rumo continuamente até a órbita desejada. |
| **Time warp** | Acelerar o tempo do jogo. Aqui, ele não muda o resultado do voo. |
| **Elipsoide (WGS84)** | O formato matemático da Terra, um pouco achatada nos polos, usado pelo GPS e pelo Cesium. |
| **Tile** | Um pedaço do terreno ou da imagem de satélite, carregado só quando a câmera precisa dele. |
| **Socket** | Um ponto de encaixe nomeado num modelo 3D, onde outra peça ou um efeito se prende. |
| **Pluma** | O jato de gás quente que sai do bocal de um motor. Ela se abre conforme o ar em volta rarefaz. |
| **Diamantes de choque** | Os discos claros e periódicos dentro do jato de um motor ao nível do mar: ondas de choque que se formam quando a pressão do jato e a do ar em volta não batem. Somem quando o ar rarefaz. |
| **Carenagem** | A capa que protege o satélite durante a subida e é ejetada quando o ar já não oferece risco. |
| **Nanite** | O sistema da Unreal que desenha modelos muito detalhados sem precisar de versões simplificadas (LODs). |
