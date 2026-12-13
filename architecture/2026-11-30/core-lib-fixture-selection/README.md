# Core tests: prepare only the fixtures a library run uses

Base: Core `550603155239238fdf73777d53d77f327d1e7a71`.
Apply `core.patch` in that checkout.

For an explicitly library-only `-p proteus-core --lib`, the test runner no
longer builds the complete production module inventory. The library still uses
the real reference and session-storage fixtures. It builds those specifically,
or uses the caller's explicit executable paths as before. Core integration
targets, default and full runs keep their previous setup. Flags after the
Cargo `--` delimiter cannot select the reduced preparation.

The Python regression checks that the narrow path requests only
`package.py --package session-storage` plus the reference fixture, and that
mixed/default/full selections retain inventory preparation. Actual Core library
tests were run through the changed Python runner with prebuilt executable
fixtures and no inventory map. No runtime/production configuration changed.
No estimate or benchmark of build latency was made.
