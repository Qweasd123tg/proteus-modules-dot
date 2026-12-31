# Exact published evidence — #1419

Concatenate `primary/results.part1.jsonl`, `primary/results.part2.jsonl`, `primary/results.part3.jsonl` in that order (no added separators) to reproduce the original 166,917 B primary results.jsonl SHA256 `5ca28bccfbef56500d80538dbaf5f45e5d0ee1e26d8bbd0d1661e219e01a6bd3`. No raw rows altered. Native full synthetic stdout contains ~2MB and is not duplicated; `native/complete.json` records exact output hashes and the independent audit records all 201 exact names/results and hashes. Fixtures are the original source-extracted phase code plus exact derivative pinned lock (native used workspace lock). No ELF or private local paths published.

- `candidate.patch`: 12833 B, SHA256 `7db909dad8f05d279e601647deaf1538db3a545b70131d12f4347c7807237e39`
- `primary/summary.json`: 21084 B, SHA256 `ca4dbe4d1c89711504b3d573a016af3fba151ef6211a11d59f5b370f1f22572e`
- `primary/complete.json`: 1351 B, SHA256 `6e5bafa8b4027f79ec09d8f07c9578c5e63d2a2f90371a0d3f2691418a6990a4`
- `primary/results.part1.jsonl`: 59783 B, SHA256 `3042c6f5a2dad0d3e2d91a20351d1731878ee2b98c6ea7eb7a0ee1838a15bc9c`
- `primary/results.part2.jsonl`: 59757 B, SHA256 `30d86ca499c1d0b0ca6d0dba80ca70f66f21012484e650e721fe49dfd95212f1`
- `primary/results.part3.jsonl`: 47377 B, SHA256 `0d09800fba88b4d25f0cdc4163266201cbe18e90891a50e591c107fa40e54096`
- `repeat/summary.json`: 8016 B, SHA256 `87c4fe38d60be88580f43fa0ca592aa25075fdc607c0f32e15ef65de6a094def`
- `repeat/complete.json`: 874 B, SHA256 `1de59e8ea608d677d4fcf532cc72bf9807086195ec2b93e4ed4fee459bec6b42`
- `repeat/results.jsonl`: 31362 B, SHA256 `ae2b3d5a1a74a083b520302516185f54a3cfd86cf6fb4069ed9eac68e102066a`
- `fixture/fixture.rs`: 6854 B, SHA256 `b98e7cd855f788c94187e1782b93caf26648fc1124219fa839fe07b18e157f4c`
- `fixture/model.rs`: 16797 B, SHA256 `4593d29fbc0d28acaac5e22ea27129879d3f3b8055468f82bbdd9a25f829ad8e`
- `fixture/value.rs`: 2371 B, SHA256 `69a1bb5ce4881c0f77862de7ea92dbe18909d331d03f623ed2857d7a5dc77bd8`
- `fixture/ui.rs`: 1657 B, SHA256 `1283df35c7c14f7711ba7e8d9c2a4351b4321242264be6946c68c85a1597609c`
- `fixture/widgets.rs`: 1483 B, SHA256 `3887bf5f2a4b5d90019152091b4e044e29203d9ec1483fb0c4a6b3ceb533aff4`
- `fixture/tabbed_tree.rs`: 4685 B, SHA256 `e86ca8ac1115d8754e29dc2b00ed3287723f2232aeeb0fae4e121c441370e60a`
- `fixture/frame.rs`: 1693 B, SHA256 `f06c2424082dfce55db2eb548c024065cd5e4101c091a50454e01908fd96db8a`
- `fixture/common.rs`: 90 B, SHA256 `296c90b31e3f494026d5efa6fa1e989a1b3af225bbb1a60db59e2e1883e8eb2a`
- `fixture/old.rs`: 12627 B, SHA256 `16aea962b70429c4dab7b13edcc50956f24c84f0d560fdd6f3b1e49264f85562`
- `fixture/new.rs`: 15345 B, SHA256 `86aeb8c74282eba3ebfe02e78a742d128d515aefea483d4377a54b3c944ac526`
- `fixture/core_fixture.rs`: 984 B, SHA256 `9c70b8c8768cc65ecd4d89f12d508b4de8a9c37f7c31193f0bffe72b8a8c18d7`
- `fixture/Cargo.toml`: 492 B, SHA256 `f462a4b0507abf3e7710b82e3f5dde3f84a257b4f1f2aa8fac58714b1627da85`
- `fixture/Cargo.lock`: 4872 B, SHA256 `45d23e01f5a6cdbfcc0db03efdadff00b63723e1041886ca449dc536bbe2cfd1`
- `native/complete.json`: 6315 B, SHA256 `12ca1f112f519d2aab6692db614263ec47e3bcd6870196572f03b77cd37d0181`
