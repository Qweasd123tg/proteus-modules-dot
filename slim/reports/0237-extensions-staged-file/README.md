# 0237 — One temporary-file publishing transaction in Extensions packaging

Extensions `90fc23065090f5ea37b470ed5c297fdafce16cf5`; SHA-256 `61247bd16c74ab6a28a2ca3106680a2171763a30cad4dd4f9f7c84dd99c47135`. The selected development copy and ZIP publisher share one directory/create/write-and-validate/replace/cleanup boundary. The file's platform and checking behavior stays as before, including symlink guard, ZIP validation and the established failure boundaries at close/replace/cleanup. No whole-directory operations were changed. Build code +8/−11.

52/52 ordinary Python tests per side, 304 exact A/B cases (278 injected failures and 26 successes) yielding 67,844 normalized identical bytes. Pre-replace failures preserve the specified previous file just as before; a failure after successful replace does not roll back the write. No external installation, cargo build, or network.
