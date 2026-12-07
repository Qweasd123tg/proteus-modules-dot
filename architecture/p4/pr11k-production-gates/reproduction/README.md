Apply Core patch 01 after PR11j. Build the same Core libtest with the dedicated SQLite fixture cfg and the PR11e pinned carrier. Then reuse PR11j's published `reproduction/run_two_turn_oracle.py` for both donor kinds, supplying the new ELF and SHA from `checks/build.json`. The exact test name is:

```text
app_server::http::tests::migrated_text::socket::two_turn::ordinary_two_distinct_sends_on_one_running_selected_destination
```

That test now invokes and checks the direct profile controls after two acknowledged sends and before the writer closes. The normal-path comparison is in `checks/focused.txt` (32 passed, nine separately gated fixtures ignored). It does not require a deployed service.

The separate disconnect check used unchanged PR11j ELF. Its core scenario is PR11i's recovered selected SSE fixture with a separate authenticated observer and the original POST transport deliberately closed after the post-COMMIT barrier but before releasing the held acknowledgment. The read-only independent result is in `checks/post-disconnect-pr11j-binary.json`. This experiment does not claim that Hyper recognized TCP closure before the gate was released, or that an application cancel command was exercised.
