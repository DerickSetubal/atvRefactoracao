# Relatório de manutenção — POLIGLOTA / Robin Remy

## Resumo executivo

Foi executada a Fase 2 aprovada nos três domínios: separação de responsabilidades em simulação, renderização e Studio; replay determinístico com deduplicação de comandos, checksums por tick e snapshots restauráveis; e correções de idempotência e compatibilidade Windows/POSIX. O contrato C/Rust `EntitySnapshot` (32 bytes) e as funções `SimInit`/`SimStep` foram mantidos. A certificação por build/teste Go e Rust ainda está pendente por indisponibilidade das toolchains.

O código do Studio e seus testes puderam ser exercitados no Windows. A validação Go e Rust permanece pendente porque `go`, `gofmt`, `cargo` e `rustc` não estão instalados; nenhuma alteração dessas ferramentas foi autorizada. Portanto, as mudanças nesses domínios não devem ser consideradas build-certificadas.

## Diagnóstico técnico

### O que existia antes da intervenção

- **Jogo e simulação:** motor 2.5D com mundo de 6400 px, plataformas, guardiões, NPCs, combate, progressão, história e snapshot binário de 32 bytes. O núcleo Go era ligado ao host nativo pela interface C usada pelo Rust.
- **Renderer:** aplicação Rust baseada em `winit`/`wgpu`, com shaders WGSL, céu, sprites AVIS, instrumentação Argus e uma integração opcional da simulação. A função principal concentrava a criação dos recursos de céu e o loop de eventos/renderização.
- **Studio:** aplicação desktop Python/PySide6 com navegação de projeto, console, execução de comandos, preview, validação e promoção explícita. O baker JavaScript/Three.js gerava passes de atlas albedo e normal a partir de GLB; ferramentas Python validavam, promoviam, exportavam e arquivavam os assets.
- **Assets e contratos preservados:** atlas ativos AVIS, GLBs, shaders e a estrutura da FFI já existiam. A intervenção não regenerou o atlas original nem alterou o conteúdo dos assets/shaders ativos.

### Objeto Deus e acoplamento

- **Simulação:** `simcore/sim_core.go` concentrava transição do mundo e dependia de estado global. Combate, movimento e história estavam fortemente coordenados no mesmo ciclo.
- **Renderer:** `host_renderer/src/main.rs` acumulava configuração de GPU, pipeline do céu, loop de eventos, inputs, renderização, integração da simulação e instrumentação.
- **Studio:** `tools/studio/ui/main_window.py` combinava construção da UI, navegação de arquivos, configuração de comandos, processos e fluxo de bake/validação/promoção.
- **Efeitos colaterais:** submissões duplicadas podiam não ter identidade explícita no motor; o baker escrevia os arquivos diretamente no estágio; promoção repetida criava novos backups; snapshots repetidos criavam arquivos ZIP redundantes. O controle de processos assumia APIs POSIX durante importação e cancelamento, impedindo execução no Windows.

### Estado após a intervenção

| Área | Antes | Depois / evidência |
|---|---|---|
| Simulação | Estado mutável global e regras coordenadas no núcleo | `Engine` possui estado por instância; movimento, combate e história são sistemas injetados. Criada API para comandos, replay, checksum e restauração de snapshots. Testes focados adicionados, mas ainda sem execução Go. |
| Renderização | Criação do pipeline e atualização da câmera dentro do `main` | `SkyRenderer` em `host_renderer/src/sky.rs` possui pipeline, buffer e bind group por ciclo de vida; `main.rs` atualiza e desenha o recurso existente. FFI não alterada; build Rust pendente. |
| Studio UI | `MainWindow` construía também a árvore de arquivos | Navegação extraída para `ui/project_tree.py`; emite caminhos para a janela sem controlar ações de workflow. |
| Bake | Arquivos do estágio eram gravados diretamente; saída existente era sempre recusada | Escrita por temporário + `os.replace`; commit no mesmo destino é no-op apenas se os quatro arquivos forem idênticos, caso contrário recusa sem sobrescrever. Repetição exercitada pelo teste HTTP. |
| Promoção | Repetir promoção gerava outro backup | Par idêntico já ativo retorna `PROMOTE_UNCHANGED`; promoção alterada mantém o backup anterior. Teste cobre ambos os casos. |
| Release | Diretório existente sempre falhava | Saída idêntica é reutilizada; saída diferente ou inválida não é sobrescrita. Teste de allowlist cobre a repetição. |
| Backup | Nome timestamped produzia ZIP repetido para o mesmo conteúdo | Nome derivado do hash dos caminhos/conteúdos; a repetição valida e reutiliza o ZIP existente. Escrita temporária, CRC e hashes permanecem verificados. |
| Processos | `setsid`, `getpgid` e `killpg` presumidos disponíveis | POSIX mantém isolamento por grupo; Windows inicia o processo configurado diretamente e usa `terminate()`/`kill()` no processo principal. O preview permanece X11-only. |

## Funcionalidade implementada em `simcore`

- `SubmitCommand` deduplica por `(CommandID, TickTarget)`; payload conflitante retorna erro.
- `Advance` exige ticks sequenciais e trata repetição de tick como no-op idempotente.
- `Replay` valida o lote antes de enfileirar, executa ticks e retorna checksum SHA-256 por tick.
- Snapshots carregam o estado, sistemas temporais, comandos pendentes/processados e checksums; a restauração valida versão e integridade.
- Cada instância usa sistemas injetados; o singleton foi mantido somente no adaptador C legado, sincronizado por mutex.
- O `seed` é preservado em checksums/snapshots, mas não altera o mundo porque a simulação atual não usa aleatoriedade.

## Validação executada

No diretório `tools/studio`:

```powershell
python -m unittest discover -v -s .\tests -p 'test_*.py'
```

Resultado: **13 testes, 11 aprovados, 2 ignorados**. Ignorados: teste Qt por ausência de PySide6; fixture original por ausência de `STUDIO_TEST_PROJECT`. Inclui testes de fallback sem `os.getpgid`, bake HTTP repetido, promoção idempotente, release idempotente e backup por conteúdo.

No diretório do projeto:

```powershell
node .\tools\studio\tests\repair_test.mjs
```

Resultado: `REPAIR_OK`. Os arquivos Python alterados também passaram por `ast.parse`.

## Validação pendente — bloqueio de toolchain

Executar quando Go 1.22+ e Rust/Cargo estiverem disponíveis:

```powershell
Set-Location .\simcore
Get-ChildItem -Filter *.go | ForEach-Object { gofmt -w $_.FullName }
go test ./...
go test -bench=BenchmarkSimStep60Hz -benchmem
Set-Location ..\host_renderer
cargo fmt -- --check
cargo test
cargo check --release
```

`cargo test` deve incluir `tests/ffi_contract.rs`; também confirmar o build integrado com o alvo do projeto (`make build-rust`) no ambiente Linux compatível. PySide6 deve ser instalado no ambiente suportado para executar `test_qt.py` e testar QProcess; a UI passiva requer X11/`wmctrl`.

## Evidência comparativa e limites

Não há metadados Git no diretório recebido (`git rev-parse` falha: não é um repositório); assim, não foi possível gerar diff, commit ou métricas de LOC antes/depois. Como evidência funcional, os testes do Studio verificaram que repetir bake/promoção/release/backup não duplica nem substitui silenciosamente os resultados; o teste JS de reparo continuou passando. Não foi possível medir o benchmark de simulação nem certificar layouts/compilação FFI antes/depois sem as toolchains.

Achados da auditoria `audit.py` registrados na Fase 1 continuam como itens de manutenção não tratados por esta entrega: controles descritos no README não correspondem integralmente ao renderer, o alvo `make art` não existe e SDL2 é citada sem constar nos manifests Cargo. O fallback Windows de QProcess encerra apenas o processo direto, não seus descendentes; build e preview completos continuam Linux/X11-oriented.

## Registro de alterações

- Simcore: `engine_state.go`, `movement.go`, `replay.go`, `replay_test.go`; adaptação de `sim_core.go`, `combat.go`, `story.go`, `sim_cgo.go` e testes existentes; documentação em `simcore/README.md`.
- Renderer: novo `host_renderer/src/sky.rs`; `host_renderer/src/main.rs` delega inicialização/atualização/desenho do céu.
- Studio: novo `ui/project_tree.py`; mudanças no runner POSIX/Windows, backup, promoção, release e servidor de bake; testes de regressão ampliados; README atualizado.
