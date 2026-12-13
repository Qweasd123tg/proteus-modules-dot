# Desktop: discover provider choices directly from module locations

Provider discovery used to open and parse bundled module manifests to build an
inventory, discard the version and health result, then open them again for its
own provider checks. Both callers now share directory enumeration only. The
provider parser, executable SHA-256, optional icon, receipt precedence, and
stable choice ordering remain unchanged. Catalog inventory retains its own
different validation and presence semantics.

Apply `source.patch` in Desktop at
`70300f9db00670580e8d1f206ed2b4693500143a`. If Desktop already has Dot #989
(module manifest ownership), use `source-after-989.patch` instead. These are
alternative variants of one change.

Native test fixtures use synthetic local manifests. They cover a duplicate
provider command and template, selection despite a folder/manifest ID mismatch
and empty version, and the existing error for a slug that is a file rather
than a directory. No provider requests or executable launches.
