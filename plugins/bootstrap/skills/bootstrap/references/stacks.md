# Stack signals

Look at the tracked files (`git ls-files`), not only at the root: a monorepo can have several stacks. A signal
suggests a hat and, only when the command is confirmed by the repository itself, permissions to allow.

| Signal | Stack | Hat | Allow (only if used) |
|---|---|---|---|
| `pyproject.toml`, `requirements*.txt`, `setup.py`, `uv.lock`, `poetry.lock` | Python | `python-backend` | `uv.lock`: `Bash(uv run --no-sync --no-python-downloads python -m pytest:*)`, `Bash(uv run --no-sync --no-python-downloads ruff check:*)` (a bare `uv run` syncs first: it downloads packages and can rewrite `uv.lock`). `poetry.lock`: `Bash(poetry run python -m pytest:*)`, `Bash(poetry run ruff check:*)`. Otherwise: `Bash(python -m pytest:*)`, `Bash(ruff check:*)` |
| `package.json` with `.ts`, `.tsx`, `.js` or `.jsx` files | TypeScript, JavaScript | `typescript` | with `package-lock.json`, the `test` and `lint` scripts it defines: `Bash(npm test:*)`, `Bash(npm run lint:*)`. Nothing for `pnpm` or `yarn`: they may download by themselves |
| `go.mod` | Go | `go` | nothing (see below) |
| `Cargo.toml` | Rust | `rust` | nothing (see below) |
| `pom.xml`, `build.gradle`, `build.gradle.kts` with `.java` files | Java | `java` | nothing (see below) |
| `*.sln`, `*.slnx`, `*.csproj` | C# | `csharp` | nothing (see below) |
| `*.sh`, `*.bash` | shell scripts | `shell` | nothing: the hat is only a hook |
| `*.tf` | Terraform | none yet (`infra-gcp` is planned) | `Bash(terraform fmt:*)`, `Bash(terraform validate:*)`. Never `plan` with real credentials, `apply` or `destroy` |
| `Makefile` | any | none | `Bash(make test:*)`, `Bash(make lint:*)` if those targets exist |

**Go, Rust, Java and C#: no allow rule for their test commands.** `go test`, `cargo test`, Maven, Gradle and
`dotnet test` can download packages or a toolchain. The `/test` skill of each hat runs them so that they do not, and
asks before a download; an allow rule for the bare command would skip that question.

**Say what runs without a prompt.** Next to a hat in the question, name the hook's tool: ruff (`python-backend`),
the project's own ESLint, Prettier or Biome (`typescript`), gofmt (`go`), rustfmt (`rust`), CSharpier (`csharp`),
shellcheck and shfmt (`shell`). `java` has no hook. For `typescript` and `csharp`, add that the tool or its
configuration comes from the project, so they are for repositories the user trusts.

`privacy` fits any stack: suggest it when the project handles data about real people or belongs to an employer
or client.

Always fine to allow, read-only: `Bash(git status:*)`, `Bash(git diff:*)`, `Bash(git log:*)`.
