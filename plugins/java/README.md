# java

The Java hat. Claude tests a change with the project's own Maven or Gradle, offline first, and asks before anything
is downloaded.

## Install

```
/plugin install java@working-bee
```

It depends on `core`, which is installed with it.

## What it does

| Part | What it does |
|---|---|
| `/java:test [target]` | Uses the project's own test command if its instructions name one. Otherwise the build file nearest to the change decides between Maven and Gradle, and the project's wrapper goes before an installed `mvn` or `gradle`. It runs the narrow test, the whole suite and, if the project declares Spotless, its check. Never weakens a test to make it pass, and never lets Spotless rewrite files unless you ask. |

## Downloads

Every command runs offline (`-o` in Maven, `--offline` in Gradle). If a dependency is not on your machine, Claude
names it and asks before going online.

Those options do not cover the wrapper: `./mvnw -o` and `./gradlew --offline` still download Maven or Gradle itself
when that version is not there. So Claude looks for it first, and asks with the URL if it would, or might, be
downloaded. The project's own test command follows the same rules: Claude reads what it runs before using it.

## What runs without asking you

Nothing. The plugin has no hook, and the skill does not approve its own commands: a build runs the project's code, so
every command goes through the normal permission prompt.

## Why there is no format-on-edit hook

- Spotless uses the project's own rules, but it would start Maven or Gradle on every edit.
- google-java-format runs on one file, but it imposes its own style and needs a jar.

So formatting is only checked, once, after the tests.

## Limits

- Maven and Gradle only. For another build tool, name the test command in the project's `AGENTS.md`: the skill uses
  it.
- The commands were tried on Linux. The PowerShell ones have not been run.
- Gradle does not record which URL a cached distribution came from, so the skill cannot see it. A Gradle cached from a
  mirror can still be downloaded again from services.gradle.org without a question.
- Gradle does not run tests again when nothing changed since they last passed. The report says so when it happens.
