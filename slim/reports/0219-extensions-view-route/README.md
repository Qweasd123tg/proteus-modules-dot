# 0219 — One state record per extension view route

Extensions `90fc23065090f5ea37b470ed5c297fdafce16cf5`, SHA-256 `4a2861adb029fcb5c36b87e7860670bc79bf6529f07c5f23b83527f676fb1e28`.

The private SDK Host maintains one record for destination context, hidden status and last action sequence instead of three separate collections keyed by view ID. Rehosting retains sequence and visibility; close removes the record, ordered surfaces still use the existing BTreeMap. No wire or external API change. Product +7 lines, tests +2, two separate tables removed. No RAM savings claim.

Apply and reverse on exact base; also tested source application beside #0214 and #0216 in both orders. Scoped native SDK tests passed on both sides: 125 with the HTTP feature (five TCP tests excluded), 112 without. In addition, 48 cases generated 760 outgoing messages and 107,420 identical normalized bytes on each of the four variants. The probe uses the test host outbox, not actual TCP, desktop UI or an extension package release.

See the adjacent source manifest, checks, native output and synthetic probe.
