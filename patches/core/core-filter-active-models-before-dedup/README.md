# B82 Core: index only active-provider model names on catalog fallback

Base 5f47abc619b0086c0a09ab52d82eb2e65f59977a. When discovery returns no catalog, active-model settings previously deduplicated every configured provider/model route and then discarded unrelated providers. All callers now use the same selected-alias-first candidate stream, but this narrow fallback filters the provider before indexing only its distinct names. All-provider local/inactive consumers keep the same pairs and order. Discovered catalog DTO and errors, configuration snapshot, live-name insertion, selected alias, hidden/description fields and reasoning-effort choices remain unchanged. No capability, policy, request, validation or protocol changes.

./run.sh compiles exact before/after selection and alias helpers, warmed Contracts, inert inputs spanning configured absence, discovered metadata, discovery error, active/missing models, ambiguous aliases and mostly duplicate routes. Two focused tests pass; 1,500 exact paired selection/effort/error wire outputs and 100 all-provider ordered pair checks. No live provider/HTTP/full Core run.

Local complete fallback projection over already supplied configuration, 29 interleaved sample pairs: 4,096 unrelated unique routes and 5 aliases reduced 648→15 allocation requests, 242,518→950 B gross, 242,506→938 B peak and 732→29 μs median. Mixed 4,096 route fixture 838→141 μs with 56,288 fewer requested bytes. For 4,096 unique same-provider names the output is necessarily still large; measured local 1.73→1.48 ms, −112,288 B gross and identical retained reply. Short 32-route case 2.284→0.734 μs. These are focused synthetic configuration folds, not wall-clock provider latency or whole-app memory.

./coapply.sh checks exact standalone and B54/B82 both orders, plus the b82start projected queue. No publication from this lane.

Применение: git am 0001-core-filter-active-models-before-dedup.patch
База: 5f47abc619b0086c0a09ab52d82eb2e65f59977a
Коммит: cc022c139fd063ffc0cfeb37df948db33e6763eb
Дерево: b2191200c5a6b5201a0ac5df247f6bc51278b00c
