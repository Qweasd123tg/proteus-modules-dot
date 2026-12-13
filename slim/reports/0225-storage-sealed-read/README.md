# 0225 — One retirement rule for failed sealed JSONL reads

Modules `cf544e6063cd434ccb28e4e56748aee6d0e74078`; SHA-256 `c96527a6873620290c406934894d7c35f97437f06d47d9dcc42c2a4e0743456d`. There is one private owner of the rule that a failed read invalidates its handle. The three read paths still perform the same verification and callbacks in the same order. A missing key is a successful read; appending has a separate boundary. No file format change. Product +32 / −38.

Exact apply/reverse and identical source trees with #0223 in either order. Native Record Store: 26/26 each side. Ten full synthetic JSONL images matched independent references, and 108 visitor failures, 108 decoder failures and 10 failed refreshes per side matched including the subsequent invalid handle behavior. This is the private operations layer, not installed worker or Portable chat continuity.
