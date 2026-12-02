# Portable: resolve component sources once per wrapped build

Apply `desktop.patch` to Proteus Desktop
`9bcadaea6d3b9572d790a5421522bf942f9dce99` with git am.
The resulting tree is `8e8c9083d90bc2f859f48bf6b13220aeb34301ab`.

The local build limiter can re-execute Portable under a resource scope.
Previously the outer invocation could already clone, fetch and check out a
component before the scoped invocation resolved the same source again.
Now the limiter runs before source resolution, after validating the ready
base if one is required. The relaunched invocation still takes the same lock
and validates the base again; that is necessary because another update
could have published in between. Do not move that check before the lock or
remove it. Protocol validation and publish semantics are unchanged.
Plan-only and reuse-only calls still do not enter the limiter.

Evidence: regression reproduced on the original source and passes on the
candidate; all 196 Desktop Python tests passed
(`python3 -m unittest discover -s scripts -p 'test_*.py'`). No runtime or
whole-build timing claims. No changes to Bubblewrap or runtime isolation.
