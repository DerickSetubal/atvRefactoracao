# POLIGLOTA STUDIO / CHRONOS — MVP 1.0

Ferramenta de produção **externa**, Linux Mint x64. Nenhum arquivo do motor é incluído ou modificado na instalação. O jogo nativo segue independente. A única ação que altera os assets ativos é **Promover atlas aprovado**, explicitamente confirmada. Build chama os comandos de build existentes, que escrevem seus artefatos habituais.

## 1. Instalar e iniciar

Extraia o ZIP na raiz da matriz (`tools/studio/`). Se já existir `tools/studio`, renomeie a versão anterior primeiro; não misture versões. Exemplo para PRIMA_CAUSA_I:

```bash
PROJ="$HOME/Downloads/PRIMA_CAUSA_I"
cd "$PROJ"
test ! -e tools/studio && unzip "$HOME/Downloads/POLIGLOTA_STUDIO_MVP.zip" -d "$PROJ"
cd tools/studio
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm install --prefix vendor --no-audit --no-fund --save-exact three@0.170.0
bash iniciar.sh --project "$PROJ"
```

Se `venv` não estiver disponível, instale o pacote `python3-venv` correspondente ao Python do Mint. Se Qt falhar com mensagem de `xcb`, verifique as bibliotecas Qt/X11 do sistema (por exemplo `libxcb-cursor0`); não instale indiscriminadamente. Three.js é usado **somente** durante bake. O npm é opcional caso já exista uma distribuição local de Three.js r170: aponte `three_vendor` no JSON para a pasta `node_modules/three` existente. A instalação inicial pode precisar de internet; depois disso o bake e o Studio operam localmente, sem CDN. O parâmetro `--allow-cdn` existe para consentimento explícito; não é o padrão. Se optar por ele, código de terceiros é carregado no navegador. O GLB fica no serviço localhost temporário. O serviço não expõe o repositório inteiro.

Para a matriz original que não contém `Jogar_Robin.sh`, abra Projeto > Configurar comandos e substitua `Jogar_Robin.sh` por `Jogar.sh`, removendo `--offline` se o launcher não o aceitar. O Studio não adivinha seu fluxo.

## 2. Operação CHRONOS sem Blender

1. Encerre o jogo. Clique Cook / Bake GLB; selecione `CHRONOS_ROBIN/robin.glb`.
2. Mantenha o clipe `Bird|air_fly_A0`, 32 quadros, 6×6, 512 px. O contrato AVIS existente exige `atlas.png`, `normal.png`, `manifest.json` v2, 3072×3072 e duração 1 s; outros formatos podem ser inspecionados, mas não promovidos ao AVIS atual.
3. Abre-se a página local de bake. Confira perfil lateral (azimute 0 = câmera +X) e costas; pause e altere o frame manual. Compare albedo/normal e ajuste azimute/elevação somente se necessário.
4. O GLB declara `feather` como MASK, cutoff 0,2253456. O baker antigo desativava o alphaTest e não usava máscara de penas no passe de normal. O novo baker respeita a máscara, com ajuste explícito do cutoff de penas e aplicação da mesma cobertura nos dois passes; corpo/olhos OPAQUE permanecem opacos. Não force penas opacas, pois isso destrói as texturas recortadas. Experimente reduzir moderadamente o cutoff (ex. 0,15) somente se o defeito for do material de penas. A textura do corpo original é totalmente opaca: um buraco pode ser malha/interseção, não opacidade.
5. Se persistir uma lacuna **pequena, fechada e localizada**, pause num quadro, arraste sobre a região afetada (costas) para marcar a ROI e ajuste Área máxima (comece por 16–36 pixels em uma célula de 512). Padrão 0 = desativado. O reparo usa componentes conectados de alfa zero e copia cor e normal do pixel de fronteira mais próximo. Preserva aberturas conectadas ao exterior da ROI, não modifica a malha e não é um tratamento anatômico. A ROI vale para todos os quadros, por isso confira todos. Se a lacuna for aberta, grande ou mover-se para fora da ROI, o algoritmo não a fecha de propósito; será necessário corrigir a malha/rig de origem, não ampliar a máscara indiscriminadamente.
6. Clique Gerar candidato + validar. O navegador produz os dois PNG, manifesto e `report.json`; o servidor grava cada arquivo em temporário e publica por replace atômico, confere dimensões, cobertura, integridade, quadros e grade e fecha ao concluir. Repetir o commit no mesmo destino só retorna sucesso se os quatro arquivos forem idênticos; saídas divergentes são recusadas sem sobrescrita. O Studio dispara o comando `validate` automaticamente e carrega o candidato em `.studio/candidates/cook_*`. Se o navegador for fechado antes de concluir, clique Stop no Studio. Se a página não abrir automaticamente, copie a URL CHRONOS_URL do console para o navegador. Não divulgue a URL (token temporário).
7. Inspecione lado a lado, pause e percorra todos os frames. O player usa duração e grade do manifesto. Após aprovação visual e validação, Pipeline > Promover atlas aprovado. Confirme que todos os processos do motor foram encerrados, inclusive externos ao Studio. O par anterior será guardado em `.studio/atlas-backups/avis_*`; uma repetição com o mesmo par já ativo é no-op e não cria outro backup. Para retornar: abra o manifesto do backup, valide e promova explicitamente. Não apague o backup antes da homologação. Se ocorrer interrupção abrupta entre renames e `assets/avis` sumir, restaure a pasta anterior de `.studio/atlas-backups` com o jogo fechado.

O modo de preview é não destrutivo e não embute Vulkan. A saída normal usa espaço de vista, sem conversão sRGB; albedo usa sRGB. O shader do baker é fixado em Three.js r170. O MVP suporta materiais OPAQUE e MASK com baseColor UV0, sem alpha de vértice no MASK; BLEND visível é recusado. O plano auxiliar do Robin é ocultado. GLBs com texturas externas, compressão especial ou outras convenções podem exigir um adaptador específico. Candidatos com diferenças de alfa entre os passes são bloqueados, não "corrigidos" silenciosamente.

## 3. Configuração dos comandos

`studio_config.json` contém exclusivamente `program`, `args` (lista argv) e `cwd` para `play`, `bake`, `validate`, `backup`, `build`, `export`, `promote`. Edite no menu Projeto > Configurar comandos ou em um editor. Não existe shell implícito: espaços e acentos em caminhos são preservados, cada argumento em sua própria string. Comandos são confiáveis por configuração e executados com seu usuário; o Studio não oferece sandbox para scripts arbitrários. Não conecte scripts destrutivos. Comando de execução deve ficar em foreground ou usar `exec` (não faça daemon/fork que escape da sessão).

Exemplos:

```json
"play": {"program": "bash", "args": ["{project}/Jogar.sh"], "cwd": "{project}"},
"build": {"program": "make", "args": ["build-rust"], "cwd": "{project}"},
"validate": {"program": "{python}", "args": ["{studio}/core/atlas_inspector.py", "{manifest}", "--strict-avis"], "cwd": "{project}"}
```

Placeholders: `{project}`, `{studio}`, `{python}`, `{glb}`, `{output}` (diretório candidato ainda inexistente), `{manifest}` (caminho de saída ou manifesto escolhido), `{cell}`, `{cols}`, `{rows}`, `{frames}`, `{clip}`, `{vendor}`, `{backup_dir}`, `{release_dir}`. Configuração padrão conectada aos nomes reais da matriz PRIMA_CAUSA_I. Para baker personalizado, seu comando deve retornar exit 0 somente após gravar o par completo no diretório `{output}` e gerar `{manifest}`. Para exportação personalizada, escreva somente na nova pasta `{release_dir}`; o guard final bloqueia extensões brutas e links, mas não desfaz efeitos de scripts externos. A validação padrão é genérica; promoção e exportação padrão sempre verificam o contrato AVIS estrito. Um comando com `program` vazio fica desabilitado na execução.

## 4. Snapshot, release e testes

Snapshot ZIP identificado pelo hash dos arquivos e caminhos copiados, criado temporariamente, CRC e hashes verificados antes da publicação. Repetir com conteúdo idêntico valida e reutiliza o mesmo ZIP; alterações geram outra versão sem sobrescrever backups prévios. Ignora `.git`, `target`, `backups`, `dist`, `node_modules`, `build`, `.studio`, `vendor`, `.venv`, caches, links. Inclui masters existentes no código-fonte (backup, não distribuição). Não é snapshot atômico do filesystem: feche ferramentas que alteram arquivos durante a operação. Falhas não sobrescrevem backups anteriores. SIGKILL pode deixar `.partial` não publicado.

Build/Export chama primeiro `make build-rust`; se passar, exporta **somente** o binário `host_renderer`, `build/libsimcore.so`, par AVIS, manifesto, `Jogar.sh`, atribuição declarada e hashes. A repetição para o mesmo diretório existente só é aceita quando todos os arquivos são idênticos; saídas diferentes nunca são sobrescritas. Não copia GLB, Blender, fontes, IDE ou servidor. O usuário escolhe uma pasta pai e nome novo. É um empacotador para a matriz enviada, não um instalador universal. Drivers e bibliotecas de sistema continuam necessários. Verifique licença/atribuição antes de distribuir. O exportador não compila por conta própria e não certifica ABI/runtime em outra máquina.

```bash
bash testar.sh "$PROJ"
```

A execução via QProcess usa grupo POSIX próprio, stdout/stderr separados e cancelamento TERM seguido de KILL se necessário. No Windows inicia o processo configurado diretamente e usa `terminate()`/`kill()` para esse processo, pois `getpgid`, `killpg` e sessões POSIX não existem ali; não promete encerrar descendentes nesse fallback. O preview passivo continua restrito a X11/`wmctrl` e fica indisponível em Windows. Não usa `subprocess.run` na UI. Log retém as últimas 20 mil linhas; Copiar e Salvar abrangem o texto visível. Preview usa QImage e QTimer; não executa lógica do motor.

## 5. Árvore

```
tools/studio/
  studio.py  studio_config.json  requirements.txt  iniciar.sh  testar.sh
  core/
    config.py  process_runner.py  exec_group.py
    backup.py  atlas_inspector.py  promote.py  release.py
  ui/
    main_window.py  project_tree.py  atlas_view.py
  baker/
    server.py  index.html  baker.mjs  repair.mjs
  tests/
    test_core.py  test_qt.py  repair_test.mjs
  README.md  VALIDACAO.txt  AUDITORIA_ROBIN.json
```

## Limites da entrega

Validação atual no Windows: a suíte Python do Studio executou 13 testes (11 aprovados, 2 ignorados: PySide6 ausente e `STUDIO_TEST_PROJECT` não configurado); `repair_test.mjs` passou e os arquivos Python alterados passaram na análise de sintaxe. A suíte cobre bake HTTP com repetição, promoção, release e backup idempotentes, além do fallback sem `os.getpgid`. A interface Qt/QProcess real, atlas original e exportação nativa continuam sem validação. Go/gofmt e Rust/Cargo não estão disponíveis neste ambiente; os testes Go, o contrato FFI Rust e o build gráfico permanecem pendentes. Não foi gerado um novo atlas de Robin neste ambiente. Os atlas ativos, GLB e shaders WGSL não foram alterados.

Referências técnicas: glTF 2.0 (Alpha Coverage): https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html ; Three.js r170 https://github.com/mrdoob/three.js/tree/r170 ; Qt for Python QProcess https://doc.qt.io/qtforpython-6/PySide6/QtCore/QProcess.html .
