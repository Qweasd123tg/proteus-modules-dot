# Desktop: resolve document renderers in one pass

Desktop base: `9bcadaea6d3b9572d790a5421522bf942f9dce99`. Expected clean applied tree: `0855b0407f1906b7f2a0a5ba8fa7bfdaaf6f0309`.

Previously a declarative nested document first scanned the ordered enabled catalog for a media type. In the absence of a match, it rebuilt and scanned that catalog again for the fallback language. The content routing owner now scans once, retaining the first language candidate but still preferring the first media-type match anywhere in the ordered catalog. The standalone document view still requires a media-type match; chat routing, disabled extensions, scope, content payload, and public protocol are unchanged.

Verified with 11 targeted native-client tests, including GPUI rich-text preparation. A source-extracted parity check over 12,288 catalog/query combinations also matched the former algorithm. Clean `git am desktop.patch` produces the tree above. No live GPU or FPS claim.
