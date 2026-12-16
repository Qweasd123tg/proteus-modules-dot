# Android package target matrix

Baseline: Proteus-android `5edd027852c5c4b4d620db7cbd5159cfa3df75e2`.
Patch: `0071-android-one-abi-table.patch`.

Android packaging had independent lists for Gradle's ABI filter, Rust target
installation, Cargo JNI builds and the CI APK verification. Those now read
`native/android-targets.tsv`. The same two ABI/target pairs are shipped, with
the same Android API level, NDK version, Cargo flags, ELF page alignment, JVM
fixture, release certificate/application ID/version rules, two native-library
checks, and APK checksum. The ABI table is tracked by the JNI tasks, not the
independent JVM fixture task. README points to the common Rust setup command.
This reduces independent configuration, not total source lines (+43/−10
including docs and data); a single small parser now handles the native side.

Checks against both sides of the exact tree:

- CPython 3.12.16/3.13.5 each ran the CI setup and APK-content step text with
  Bash. Native build CLI ran in between. The Rustup/Cargo/signature tools
  were argument-recording stand-ins; ZIP creation, repository paths, `unzip`
  entry tests and `sha256sum` were real. Debug, selected release, missing one
  library, simulated macOS path and unsupported host all had identical
  outcomes. Valid library fixtures, invocations and checksums also matched.
- Reordering the same existing rows propagated to Rustup, JNI generation
  and APK verification. Seven malformed or incomplete table states were
  refused before execution/output in each of three entry modes.
- Executed the exact Gradle ABI projection via Kotlin/JVM 2.2.10 with
  type-compatible provider wrappers in both stock and reordered cases. It
  matched `native/build.sh android-abis` exactly. The
  [Gradle file provider](https://docs.gradle.org/current/javadoc/org/gradle/api/provider/ProviderFactory.html)
  and [AGP 9.2 ABI filter API](https://developer.android.com/reference/tools/gradle-api/9.2/com/android/build/api/dsl/Ndk)
  support the unchanged typed integration.
- Full Git index apply/reverse succeeded on the original commit and after
  branding, palette, directory admission, polling and chat rejection
  candidates. Result trees: `881965760d804b99b89cb78fdf25c028978fde79`
  standalone and `f4f4c052cce7bb6525b7ccbcfcde5faf93ed44bf` stacked.

No full Gradle/AGP/NDK/APK build, device launch, actual signing, CI dispatch
or publication. No transport, Desktop pairing, theme or chat edits.
