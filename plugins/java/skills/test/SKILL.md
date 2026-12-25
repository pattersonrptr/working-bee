---
name: test
description: Runs the Java tests with the project's own Maven or Gradle (the wrapper first), the narrowest relevant test first, then the whole suite, then the Spotless check if the project has one, offline unless the user agrees to a download, and reports failures briefly with their cause. Use when Java code changed and needs checking, before a commit or a pull request, when the user asks to run the Java tests, or when the user runs /java:test.
argument-hint: "[test class, Class#method or module; empty for the tests related to the change]"
allowed-tools: Read, Grep, Glob
---

# Run the Java tests

Input: `$ARGUMENTS`. If empty, start from the tests related to what changed in this conversation (or in `git diff`).

## 1. Find the build

The project's own instructions win: if `AGENTS.md`, `CLAUDE.md` or a `Makefile` target names a test command, read
what it runs, then use it. The rules below hold for it too, the wrapper check included: if it cannot run offline, say
what it may download and ask first.

Otherwise, go up from the changed file to the repository root, never past it. The nearest `pom.xml` or `build.gradle`
(`.kts`) says whether it is Maven or Gradle; with both in one folder, the table's order decides. Then use that tool's
wrapper if any folder on that way up has one, and the installed tool if none has.

| Found | Command |
|---|---|
| `mvnw` | `./mvnw` (Windows: `.\mvnw.cmd`) |
| `gradlew` | `./gradlew` (Windows: `.\gradlew.bat`) |
| `pom.xml` | `mvn` |
| `build.gradle` or `build.gradle.kts` | `gradle` |

Run Maven from the topmost folder on that way up with a `pom.xml`, and Gradle from the folder with `settings.gradle`
(`.kts`), or else the one with the build file. If the wrapper is in another folder, call it by its path (`../mvnw`).

**Before the first wrapper command**, check that the build tool is there: `-o` and `--offline` do not stop a wrapper
from downloading it. Read `distributionUrl` in `.mvn/wrapper/maven-wrapper.properties` or
`gradle/wrapper/gradle-wrapper.properties`. The tool is in `<name>/<hash of the whole URL>` under
`~/.m2/wrapper/dists` or `~/.gradle/wrapper/dists` (`wrapper/dists` under `MAVEN_USER_HOME` or `GRADLE_USER_HOME` when
set), so the same version from another URL does not count. Maven: the hash folder must have an `mvnw.url` with the same
URL. With a `wrapperUrl` in the properties there is no `mvnw.url`, and `.mvn/wrapper/maven-wrapper.jar` is downloaded
too if the project does not have it. Gradle: the folder named like the zip must have a hash folder with
`<zip name>.ok` in it; a URL outside services.gradle.org, or more than one hash folder, leaves a doubt. Not there or in
doubt: say what may be downloaded, from which URL, and ask. Never switch to an installed `mvn` or `gradle` on your own:
it may be another version.

## 2. Narrow, then everything, then Spotless

Use the three lines of the build tool found, one at a time, and stop at the first failure. With no wrapper, put `mvn`
or `gradle` in its place.

```bash
# Maven: <module> is the module's folder, relative to where you run
./mvnw -B -o test -pl <module> -am '-Dtest=<TestClass>#<method>' '-Dsurefire.failIfNoSpecifiedTests=false'
./mvnw -B -o test
./mvnw -B -o spotless:check
# Gradle: <module> is the project path, a:b for a nested one
./gradlew --offline --console=plain :<module>:test --tests '<package.TestClass.method>'
./gradlew --offline --console=plain test
./gradlew --offline --console=plain spotlessCheck
```

```powershell
# Maven: keep the quotes, PowerShell splits an unquoted -Da.b=c at the dot
.\mvnw.cmd -B -o test -pl <module> -am '-Dtest=<TestClass>#<method>' '-Dsurefire.failIfNoSpecifiedTests=false'
.\mvnw.cmd -B -o test
.\mvnw.cmd -B -o spotless:check
# Gradle
.\gradlew.bat --offline --console=plain :<module>:test --tests '<package.TestClass.method>'
.\gradlew.bat --offline --console=plain test
.\gradlew.bat --offline --console=plain spotlessCheck
```

- In a project with one module, leave out `-pl <module> -am` (Maven) and `:<module>:` (Gradle, plain `test`).
- `-am` also builds the modules this one needs, instead of taking old ones from `~/.m2`. They have no such test, so
  the `surefire` property keeps them from failing the build.
- With that property, a wrong test name still ends in `BUILD SUCCESS`, with `Tests run: 0` or no `Tests run:` line: fix
  the name, it is not a pass. Only a count above 0 for the named class in the target module is one: with `-am`, another
  module may have a class of the same name. Gradle fails by itself with "No tests found for given includes".
- Gradle prints only failures; the counts are in `<module>/build/test-results/test/*.xml`. A test task marked
  `UP-TO-DATE` or `FROM-CACHE` did not run again (same inputs as an earlier pass): say so in the report.
- Run the Spotless line only when the build declares it: `spotless-maven-plugin` in a `pom.xml`, or
  `com.diffplug.spotless` in a Gradle build file or version catalog. If only one Maven module declares it, add
  `-pl <module>`; from the root alone it fails with "No plugin found for prefix 'spotless'".
- Report Spotless violations. Never run `spotless:apply` or `spotlessApply` unless the user asks: they rewrite files,
  also ones this change did not touch.

If something is missing offline, Maven says "Cannot access ... in offline mode" and Gradle says "No cached version of
... available for offline mode". Name what is missing and ask. After a yes, run the same command once without `-o` or
`--offline`; never drop them before that. `--offline` also stops Gradle from downloading a JDK.

## 3. Rules

- A failure: read the output, find the cause, and say which side is wrong: the code or the test.
- Never weaken, skip or delete a test to make it pass. A test that is truly wrong is changed only after saying why.
- A flaky test (passes on a rerun with no change) is reported as flaky, not as fixed.
- Report in a few lines: the commands, passed or failed for each, the test counts, and for each failure the test name
  and its cause.
