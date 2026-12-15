# ARCH169 Core: one managed TOML table-shape rule

The configuration writer had three copies of the same preparation rule:
if a managed `permissions`, `agent_control` or `tools` section was missing
or not table-like, first give it an empty ordinary TOML table. One private
`ensure_table_shape` now owns that rule. Existing normal, dotted and inline
tables and their authored siblings stay in place. The caller still assigns
the same fields at the same points and still converts the MCP list only
when its tools section is inline. No change to permissions or permission
admission, agent behavior, authored hook filters, profile ownership,
validation, startup, save/transaction order or schema. This deliberately
does not unify distinct table validation in component or catalogue writes.
Two product files, +10/-15.

## Git proof

Dot `1b482f10dd562dbeb49dda4a6156c4366dc1f321` (#0798). The adjacent
tools-array write belongs to #0687; use this patch after #0687, already
integrated into current main. No unsupported bare historical stock claim.

| Exact base | Before tree | After tree |
|---|---|---|
| Current Core `b00b00efedafc216cdb7c4b710fc97f735f66b6b` | `6c42113b99c2c32771814ccf1cfa6a7585bc8db5` | `7a261cd2b6db72e043055a4c2662bf0d826e28bc` |
| Current with #0786, #0790 and #0793 | `7489a8bad52b7887004e4c92a7afb2b820489c97` | `bad7eb10a423139319e47097e7f8cbe6806b6a5f` |
| Historical `ef797c48ce4b10e39b821d90f50b45593b26ff4d`, compatible full 64-change series through #0798 | `8baca55d11a71224593a3c40fc7e9472321e3567` | `466d7c2a0f4aabea789e2f93e96738cd33e261d3` |

13 reversible Git matrix pairs: historical after #0687, intermediates,
full and optional fixes, plus both current routes. Every series was
reversed to its original tree on isolated Git objects and indices.
No #0631. Both current routes also received independent root-checker
receipts (`latest-check.log`, `current-plus-check.log`). Exact source
excerpts and whole helper source match across the tested source trees;
`verify.py` checks that identity, path and file modes. Production scope
is limited to those two files.

## Native proof

Rust 1.100.1 with `-D warnings`, real pinned `toml_edit` 0.22.27 dependency,
the complete corresponding `toml_fields.rs` and exact source snippets
for the three writes in order plus the immediately related addon/MCP
projection. Both variants run on identical fixture config inputs and
independently parsed TOML, in both run orders. No Cargo build.

2,048 documents per variant and two sequential edits to each. Cases include
missing slots and explicit `Item::None` placeholders, scalars, arrays, arrays
of tables, normal tables, inline tables and dotted tables. The checks cover
authored comments and formatting in exact rendered bytes, sibling values
and table shape, unchanged include and hook filter text, 320 inline MCP
conversions, and parse/render round trips. A mutation replacing
`is_table_like` with `is_table` was caught by a lost inline sibling.
Framed TOML bytes were identical throughout:

`fb051d6a58db30fe149257b22125dddc72ffc21d3253c9925415ce1bfdd326e7`.

Reproduce with `python3 -B verify.py`, then
`./run.sh current-stock current-chosen` and
`./run.sh current-chosen current-stock negative` on the pinned workspace.
This is native verification of the source write seam, not a real disk save,
config validation run, role/policy authorization test or portable build.
No timing or RAM claim. No remote writes; only scoped temporary files were
removed.
