# 0216: Files — one Git status decoder

Base Extensions `90fc23065090f5ea37b470ed5c297fdafce16cf5`. −21 production lines and +13 test lines. The stock runtime always consumes shared SDK responses. This removes the unused JSON extraction path which assumed unique ownership. The same status parsing, colors/actions, and exact 404 fallback from paths to the legacy endpoint remain. Other failures still do not trigger fallback. Independent of #0214 and also tested in combination.

All four source combinations ran 52 selected stock tests and one local cache fixture. 44 panel projections with five rows each matched byte for byte (296,586 bytes) including menus, file indicators and error behavior; five additional failure inputs did not trigger the legacy fallback. The fixture injects completions via the actual SDK without TCP or Desktop. No PSS or time measurements. See [native run](native58.log) and [source checks](preflight.log).
