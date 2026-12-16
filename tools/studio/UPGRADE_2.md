# POLIGLOTA Studio — CHRONOS II

## Instalação (Linux Mint x86-64)
Extraia o ZIP em pasta separada, feche o Studio anterior, execute `python3 instalar_studio.py --project /caminho/matriz` a partir da pasta extraída. O instalador só grava `tools/studio/`, guarda a versão anterior em `backups/studio_v1_*`, preserva `studio_config.json`, `.venv` e `vendor`. Não instala dependências globalmente. Na matriz, `cd tools/studio; bash instalar_dependencias.sh; ./POLIGLOTA-STUDIO`. O ELF estático é um launcher, não uma distribuição congelada de Qt; a venv local é necessária. A instalação também registra um atalho de menu desktop. Requer Python 3, venv, npm na instalação de Three.js; wmctrl é opcional para preview X11 (`sudo apt install wmctrl` se desejar). Não é necessário para o jogo.

## Scene / GLB
Cook / Bake GLB abre o baker embutido (Qt WebEngine). Se o contexto WebGL não funcionar, use “Abrir no navegador externo”. Modelo e câmera são independentes. Yaw Y, pitch X, roll Z: -180 a 180 graus, ordem YXZ. A rotação ocorre no centro dos bounds combinados das animações, sem gravar o GLB. Arraste em modo Rotacionar modelo: 0,5 grau/pixel; Orbitar câmera: 0,5 grau/pixel azimute, 0,4 elevação. Elevação da câmera -30..30; zoom 0,5..1,4. “Cena iluminada” é exclusivamente preview, não modifica o albedo produzido. Frame slider e pausa; ferramenta ROI para microreparo. A mudança de câmera/rotação/zoom limpa a ROI para evitar aplicação em coordenadas antigas. O relatório do candidato registra Euler e zoom. A grade AVIS continua 32 frames, 6x6, célula 512, ciclo 1s, PNG RGBA e normais view_xyz. Aprovação visual e promoção explícita são obrigatórias. Não há conversão Blender.

## Game / Native
Play abre o executável nativo via comando configurado. Game View encontra janelas X11 via `wmctrl -lp` restringindo ao grupo de processos privado do Play. Marque Monitor 8 FPS (125 ms) para espelhar passivamente via QScreen.grabWindow; mantenha a janela de jogo visível, não minimizada e, idealmente, lado a lado. O foco e o teclado permanecem na janela do jogo. Stop encerra o grupo SIGTERM; timeout 2500 ms, SIGKILL. Não há embedding Vulkan, input forwarding nem editor de terreno. Em Wayland ou com captura incompatível, use a janela nativa e o console. O monitor fica desligado por padrão para não contaminar benchmarks.

## GitHub
Não há remote nem credencial no arquivo fonte recebido. Na sua matriz versionada, confira `git status --short` e `git remote -v`. Revise `git diff -- tools/studio`; crie uma branch, faça `git add -- tools/studio` e confirme `git diff --cached --name-only` antes de commit/push. Não inclua segredos em studio_config.json; .venv/vendor estão ignorados. Faça PR pela interface GitHub. A ferramenta não executa push automaticamente.

## Testes
`bash testar.sh /caminho/matriz` (com venv instalada). Valide a janela Qt, WebGL com GLB real, perfil/ROI, atlas canônico e jogo nativo na MX450. O ambiente de produção deste pacote não tem PySide6 nem GPU alvo: esses gates permanecem pendentes. O backup, promoção, exportação, servidor de staging, validator e parser de janelas foram testados.
