# Desktop: do not discover model catalogs during plugin ZIP import

Base: Proteus-desktop `59b0a7d7521104f83038d99b46d8a9c2cfae42b8`.

When a connected package uses a relative path, import needs the addressed session's working directory to locate that package. Previously it asked for `/config`, whose unrelated model catalog discovery could delay this filesystem operation. It now reads the same directory from the existing `/config/local`, already used by this Desktop and supported by its pinned Core `58ccd1f`. Absolute-only bindings still make no workspace request. The ZIP parser, package identity, path resolution, confirmation and publication behavior are unchanged.

Apply with `git am /path/to/desktop.patch` in Proteus-desktop. A clean apply reproduced tree `8af47880682d33beed8ed4fad2e796459eb05fff`. Regression uses a loopback HTTP fixture and checks the local endpoint, exact session query routing, matching workspace, and path branches without a profile. Extracted production resolver and HTTP methods gave a red/green result under the same fixture. No ZIP extraction benchmark or remote provider calls were performed.

Native Desktop verification: all 68 catalog-related tests passed, including the loopback regression.
