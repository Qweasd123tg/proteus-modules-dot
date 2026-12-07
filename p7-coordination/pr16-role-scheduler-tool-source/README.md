# P7 / PR16: built-in Task role scheduling uses the registry source

Only the host registration with the built-in agent-control-task source
gets the existing role-parallel scheduling. A package tool with the same
name remains on the existing serial path. No new API, tool or permission,
and this is not a proof of complete external AgentControl replacement.

Four targeted native Core checks passed: source classification, two workflow
batch grouping cases, and the existing role-eligibility rule. The same test
binary includes the independently verified P5 compatibility patch. See the
exact source tree and test binary hashes in inputs.json. No GUI or Portable.
