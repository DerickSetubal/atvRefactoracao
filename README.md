# REMY · Caelum / Ilha do Último Sol

Linux x86-64. Execute `./Jogar.sh` no pacote extraído. O binário usa libSDL2-2.0.so.0, libsimcore.so incluída e GPU compatível com wgpu. Para recompilar, use Go 1.22+, GCC, Cargo e libsdl2-dev com `make all && make run`. Para regenerar os mapas e GLBs, use `make art` com Python 3, libcairo e Lato instalado.

## Relatório de manutenção

Consulte o [relatório técnico do projeto](./RELATORIO_MANUTENCAO.md) para ver como a base estava antes da intervenção, o que foi refatorado, a nova funcionalidade, as evidências de teste e as validações ainda pendentes.

| Entrada | Ação |
|---|---|
| A D / setas | Deslocamento |
| Espaço | Salto |
| W / cima | Ascender sob uma plataforma |
| J | Segure para combinar três ataques |
| K | Defesa perfeita por 183 ms |
| E | Conversar e fechar diálogo |
| I ou Tab | Inventário, atributos e pausa |
| H | Consumir elixir e recuperar até 45 HP |
| C | Iniciar ou interromper a sequência de 18 s |
| M | Ativar ou silenciar áudio |
| R | Reiniciar após derrota ou vitória |
| Esc | Encerrar |

Siga para leste. As marcas vermelhas no mapa indicam guardiões vivos. Os losangos verdes acima das plataformas dão elixires. Caelum e Ilha oferecem um elixir na primeira conversa. Derrote os oito guardiões e atravesse o portal em x > 6150. A progressão dura uma sessão.

## Contrato

- Go em 60 Hz, 6400 px, 17 superfícies, oito guardiões, dois aliados. AABB 28×48 e 34×54. Combo de 300 ms por golpe, janela ativa de 75 a 240 ms, hitstop de 50 ms e 100 ms no golpe final. +40 XP por selo, +1 nível por 80 XP, +15 HP máximos e +5 de ataque por nível.
- Snapshot 32 bytes. Índice 16 para Remy. Índices 23 e 24 para NPCs. Índice 25 reservado para a interface, sem envio direto à GPU. Estados da interface 0 jogo, 1 inventário, 2 e 3 conversas, 4 derrota, 5 vitória, 6 cinema.
- Renderer lógico 1280×720, duas chamadas de desenho, parallax 1/(1+0,008z), ciclo de cor por posição, sombras e partículas instanciadas. Áudio procedural a 48 kHz mono. Os quatro GLBs contêm cartões de sprites com chaves STEP. No Blender, use a vista frontal e o editor de ações. A execução do jogo usa PNGs diretamente.
- Para repetir medições de 1200 ticks, execute `REMY_DEMO=cine ./Jogar.sh`, `REMY_DEMO=battle ./Jogar.sh` ou `REMY_DEMO=menu ./Jogar.sh`. Os FPS incluem a inicialização do processo gráfico. A média não mede os piores tempos de quadro.
- Referência técnica de linguagem visual híbrida [Acquire e Square Enix com Unreal Engine](https://www.unrealengine.com/spotlights/octopath-traveler-s-hd-2d-art-style-and-story-make-for-a-jrpg-dream-come-true). Os recursos deste pacote são procedurais. O plano frontal limita a rotação da câmera em torno dos personagens.
