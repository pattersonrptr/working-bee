<p align="center">
  <img src="docs/media/working-bee.png" alt="Mascote do working-bee: uma abelha sorridente de capacete, segurando uma chave de boca" width="240">
</p>

# working-bee

[English](README.md) · **Português**

> Abelhas trabalham duro e se ajudam. Estes plugins fazem o mesmo: um planeja, outro bloqueia, outro lembra. Juntos,
> eles formam uma caixa de ferramentas.

Plugins do Claude Code para quem desenvolve sozinho, mas quer os hábitos de uma equipe: proteções que barram os
erros caros, memória de projeto que transforma erro em regra, configuração de um repositório com um comando,
subagentes revisores e trabalho em paralelo. Configure uma vez e use em todos os repositórios. Também serve para
equipes de verdade: a configuração pode ir junto com o repositório.

![O Claude Code roda git push origin main; o plugin core bloqueia porque a main é protegida, e o Claude sugere uma feature branch e um pull request](docs/media/guard-push.gif)

*O `core` barrando um push na `main`. O bloqueio é real; só pedimos ao Claude uma resposta curta.*

## Instalação

Dentro do Claude Code:

```
/plugin marketplace add pattersonrptr/working-bee
/plugin install core@working-bee
```

Comece pelo `core`: as proteções funcionam a partir da próxima sessão, sem configurar nada. Instale os outros do
mesmo jeito, quando precisar, e rode `/core:help` para ver o que você tem. Os hooks precisam de Python 3.10 ou mais
novo.

Pelo terminal, use `claude plugin install core@working-bee`, com `--scope project` para ativar para todo mundo que
abrir o repositório ou `--scope local` para ativar ali só para você. As regras de cada projeto (branches protegidas,
arquivos congelados, o que ler primeiro) ficam em `.claude/working-bee.json`; veja o
[README do core](plugins/core/README.md).

**Situação:** versão 0.x, usada pelo autor em projetos reais. As fases 0 a 6 do [roadmap](docs/roadmap.md) estão
prontas; a fase 7 é opcional.

## Plugins

| Plugin | O que ele faz | Situação |
|---|---|---|
| [`core`](plugins/core/) | Proteções para git, terminal e arquivos com segredos; um resumo no início da sessão; o estado do git preservado na compactação; `/core:audit-settings`; `/core:help` explica o que cada plugin faz | ✅ 0.2.3 |
| [`memory`](plugins/memory/) | `/memory:learn` (um erro vira uma regra de uma linha), `/memory:gotcha`, `/memory:agents-md init\|audit\|update`, `/memory:session-handoff` (salva onde a sessão parou e retoma dali) | ✅ 0.2.0 |
| [`bootstrap`](plugins/bootstrap/) | `/bootstrap`: um repositório novo configurado em minutos, com os plugins das linguagens dele | ✅ 0.2.1 |
| [`dev-workflow`](plugins/dev-workflow/) | subagentes de planejamento, implementação, QA e revisão; `/plan`, `/slice`, `/review`, `/quiz`, `/dependabot-triage`; `/deliver` toca várias fatias em sessões paralelas em segundo plano | ✅ 0.3.0 |
| [`python-backend`](plugins/python-backend/) | para projetos Python: ruff depois de cada edição e uma skill de testes | ✅ 0.1.3 |
| [`shell`](plugins/shell/) | para scripts de shell: shellcheck depois de cada edição e shfmt onde o projeto o declara | ✅ 0.1.0 |
| [`typescript`](plugins/typescript/) | para projetos TypeScript e JavaScript: o ESLint, o Prettier ou o Biome do próprio projeto depois de cada edição e uma skill de testes | ✅ 0.1.0 |
| [`go`](plugins/go/) | para projetos Go: gofmt depois de cada edição e uma skill de testes que nunca baixa módulos sem perguntar | ✅ 0.1.0 |
| [`rust`](plugins/rust/) | para projetos Rust: rustfmt depois de cada edição e uma skill de testes que nunca baixa crates sem perguntar | ✅ 0.1.0 |
| [`java`](plugins/java/) | para projetos Java: uma skill de testes para Maven e Gradle que trabalha offline e pergunta antes de baixar qualquer coisa | ✅ 0.1.0 |
| [`csharp`](plugins/csharp/) | para projetos C#: CSharpier depois de cada edição, quando o projeto o declara, e uma skill de testes que nunca restaura pacotes sem perguntar | ✅ 0.1.0 |
| [`privacy`](plugins/privacy/) | pergunta antes que termos sensíveis, dados pessoais ou chaves de acesso saiam em arquivos, commits, pushes ou pelo `gh` | ✅ 0.3.2 |
| [`fluency`](plugins/fluency/) | `/fluency:session-coach`: como você trabalhou com o Claude na sessão, pelos 4Ds do AI Fluency, com citações e uma coisa para mudar | ✅ 0.1.1 |

![O Claude Code roda /core:help e mostra uma tabela de tarefas com o comando de cada uma, e depois o que os hooks fazem sozinhos](docs/media/core-help.gif)

*Esqueceu qual comando faz o quê? O `/core:help` responde. Vídeo acelerado 1,4x, com uma resposta mais curta que a normal.*

![O Claude Code roda /memory:learn com uma correção sobre preços, propõe uma regra de uma linha e a adiciona ao AGENTS.md depois do sim](docs/media/memory-learn.gif)

*Uma correção vira uma regra de uma linha no `AGENTS.md`, escrita só depois do seu sim. Vídeo acelerado 1,4x, com respostas curtas a pedido.*

## Funciona mesmo?

As skills que dá para avaliar são testadas com e sem o plugin, três rodadas de cada, no Opus 5.5. São testes
pequenos, um ou dois casos por skill: leia como indício, não como prova. A nota é a parcela de verificações que
passaram.

| Skill | Com | Sem | O que fez a diferença |
|---|---|---|---|
| [`/core:audit-settings`](plugins/core/evals/README.md) | 0,96 | 0,78 | sem ela, nenhuma rodada percebeu uma regra de bloqueio que não bloqueia nada |
| [`/memory:learn`](plugins/memory/evals/README.md) | 1,00 | 0,87 | depois de um erro caro, propõe também uma proteção, não só uma regra |
| [`/memory:gotcha`](plugins/memory/evals/README.md) | 1,00 | 0,71 | atualiza a anotação que já existe em vez de criar outra |
| [`/fluency:session-coach`](plugins/fluency/evals/README.md), sessão com problemas | 0,95 | 0,62 | cita trechos da sessão como evidência |
| [`/fluency:session-coach`](plugins/fluency/evals/README.md), sessão limpa | 0,60 | 0,00 | não vê problema em tudo, mas ainda nunca diz "nada a mudar" |
| [`/dev-workflow:review`](plugins/dev-workflow/evals/README.md) | 1,00 | 1,00 | **nada: empate, custando de 2 a 3 vezes mais** |

O empate é real: em mudanças pequenas, uma revisão simples do Opus já encontra os bugs plantados, e nenhum caso
mostrou até agora onde a equipe de revisores compensa. Os hooks não estão na tabela porque não dependem do modelo:
cada regra tem um teste que precisa bloquear e um que precisa passar. O que ganha avaliação, e por quê:
[ADR 0008](docs/decisions/0008-what-gets-an-eval.md).

## Custo em tokens

Cada plugin ativo coloca as descrições das suas skills e agentes em toda sessão; o texto completo só é carregado
quando uma skill ou um agente roda.

| Plugin | Tokens em toda sessão |
|---|---|
| `core` | ~270 |
| `memory` | ~590 |
| `python-backend` | ~120 |
| `typescript` | ~150 |
| `shell` | 0 |
| `go` | ~120 |
| `rust` | ~140 |
| `java` | ~150 |
| `csharp` | ~130 |
| `privacy` | ~170 |
| `bootstrap` | ~240 |
| `dev-workflow` | ~1,8 mil |
| `fluency` | ~220 |

Um projeto só precisa dos plugins das suas linguagens, e cada um custa no máximo 150 tokens por sessão. Os treze
juntos somam cerca de 4,1 mil, mais uns 100 de texto dos hooks. O `dev-workflow` é a maior parte: ative só onde você
planeja e revisa. O custo de cada execução e como tudo foi medido estão no
[README em inglês](README.md#token-cost).

## Desenvolvimento

```
claude plugin marketplace add .          # usa este clone em vez do GitHub
python -m pytest -q                      # testes dos hooks (subprocesso, JSON de eventos reais)
claude plugin validate . --strict        # catálogo e manifestos
git config core.hooksPath .githooks      # checagem de privacidade antes de cada commit
```

Quer ajudar? Veja o [CONTRIBUTING.md](CONTRIBUTING.md); issues em português são bem-vindas.

Em inglês: como as peças do Claude Code se encaixam, em [docs/concepts.md](docs/concepts.md); surpresas que custaram
tempo, em [docs/gotchas.md](docs/gotchas.md); decisões, em [docs/decisions/](docs/decisions/).

## Licença

[MIT](LICENSE).
