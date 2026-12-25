# Keep the package manager from downloading

`pnpm` and `yarn` are often started by Corepack, which downloads the version that `packageManager` names. Set
`COREPACK_ENABLE_NETWORK=0` on every command, in the form of the shell in use:

- Bash: `COREPACK_ENABLE_NETWORK=0 yarn test`
- PowerShell: `$env:COREPACK_ENABLE_NETWORK = '0'; yarn test`

## pnpm

That is not enough for pnpm (its documentation, 2026-12-24). It can download the version the project declares by
itself, and it installs dependencies before `pnpm test` or `pnpm run` when `node_modules` is out of date. Set these
too:

| Variable | What it stops |
|---|---|
| `pnpm_config_pm_on_fail=error` | downloading the declared pnpm version |
| `npm_config_manage_package_manager_versions=false` | the same, in pnpm 10 |
| `pnpm_config_verify_deps_before_run=false` | the install before the script |

Bash:

```bash
COREPACK_ENABLE_NETWORK=0 pnpm_config_pm_on_fail=error pnpm_config_verify_deps_before_run=false npm_config_manage_package_manager_versions=false pnpm test
```

PowerShell:

```powershell
$env:COREPACK_ENABLE_NETWORK = '0'; $env:pnpm_config_pm_on_fail = 'error'; $env:pnpm_config_verify_deps_before_run = 'false'; $env:npm_config_manage_package_manager_versions = 'false'; pnpm test
```

## When it fails

If the command now fails because a version or a dependency is missing, say which one and ask before downloading it.
Do not take the variables off to get past the error.
