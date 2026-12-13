# 0231 — Plan relies on fresh instance creation

Extensions `90fc23065090f5ea37b470ed5c297fdafce16cf5`, SHA-256 `71af84651fe603ce702402fe46c240f35494b5bbd10a581602ec1633654883be`. Remove Plan's private reset of four fields when the SDK constructs a brand-new default Plan for a conversation. Previous instances are still retained or removed by the SDK according to the existing rules. The public session_changed callback, the SDK and unrelated clear/close behavior are unchanged. Product −7 lines.

Four variants (stock, candidate, #0219, and #0219 + candidate) passed 36/36 selected Plan tests each. Real Plan stdio binaries: 128 cases per variant, 3,904 inputs and 2,304 replies with 616,040 identical bytes. A separate instance observer verified 448 fresh callbacks on newly created instances, preserving old state on return and creating a new instance after closure. No real HTTP or Desktop UI was used.
