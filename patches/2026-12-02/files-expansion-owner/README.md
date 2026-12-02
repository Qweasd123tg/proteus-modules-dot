# Files: one owner for expanded subtree state

Apply extensions.patch to Proteus Desktop Extensions
becff33c60ad87421f096020b7a6b0d5584a9b46 using git am.
Verified result tree: a19fe9d21ecb66d550399782dce4fd3a1132f7b3.

Collapse-all and successful removal previously called separate Project
methods that did the same filtering. Both now use one operation to clear
the affected subtree's expanded state. It leaves the project root alone.
The delete handler still sends the same addressed Core request, clears
selection only after success and keeps its existing refresh and error
behavior. No protocol, settings, or module boundaries change.

48 Files tests passed. The selected Files package built and produced
22 identical messages with the stock wire harness. An additional
loopback fixture verified the same rows after collapse and a mocked
delete: only delete sent an HTTP request, and its addressed body matched.
No Desktop performance or memory claim.
