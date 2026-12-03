# Render only the chosen OpenCode Go budget label

An informational set-level budget used to collect model and vendor labels into a temporary Vec and join them into a second temporary String before choosing whether names were needed. Full coverage displays a fixed phrase regardless of names; now it does not join anything. Selected coverage keeps model-before-vendor order and writes into the final label. It reserves the suffix length from borrowed strings with no intermediate joined data. Empty selection fallback, separator, optional price, zero-limit percentage, IDs, output fields, validation of all underlying model/vendor metadata and actual quota behavior are unchanged.

Verified on Modules f7e3f0b3b656a3a70816d06605504eb021b2f8bd: exact source quota helper compiled with existing warmed Cargo model-pack dependency fingerprints, clean apply, scoped rustfmt. Existing quota/reset/per-model amount test plus independent twelve-case A/B fixture passed on both variants. Fixture outputs and errors are byte-identical across the whole matrix, including invalid vendor data even when names are hidden, duplicate rule ID, invalid scope/timestamp, missing per-model spend, ordered multilingual labels and optional price. No API requests, full model-pack suite, Portable or app memory test.

On 96 synthetic models and 32 vendors with long UTF-8 labels, the isolated whole budget parsing/projection call requested 301,026 -> 165,112 allocator bytes for all-coverage (386 -> 384 operations) and 434,830 -> 299,986 for selected coverage (386 -> 385, counting reallocations and requested resize sizes). On the small priced fixture, 2,603 -> 2,440 bytes and 31 -> 29 operations. These are per-call allocator requests, not live heap, RSS or latency; actual validation work is retained. Running run.sh reproduces the A/B fixture. Only production.patch is proposed, not diagnostic harness.

Применение: git am 0001-go-build-budget-coverage-label-directly.patch
База: f7e3f0b3b656a3a70816d06605504eb021b2f8bd
Коммит: 9ee0c4cc3560ad6f05f747f7cd85c9efeed306cb
Дерево: 6d5baabc314f8465c295069439b082b2bf1f1e7a
