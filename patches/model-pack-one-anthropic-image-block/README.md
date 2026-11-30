# Model Pack: one Anthropic image block, with no second encoded attachment

Base: `Proteus-harness/Proteus-modules@b476a8cca8f0906455753014622d8fbdc08e7899`.

**Remove:** separate definitions of the Anthropic base64 image block for local attachments and tool results. The shared builder takes an owned encoded string. Previously the local encoder produced a string which was immediately copied by `json!`; the same allocation now becomes the final wire value. Tool results still need one owned copy from the borrowed canonical result, as before.

**Keep:** the shared file reader and validation, the provider-specific wire shape, the tool result text/error priority and attachment order, and the caller's own canonical data. No changes to file or request admission, interfaces, other providers, or transport.

**Verify:** locked offline Model Pack tests including a native fixture for the local image path and both tool result roles. A 512 KiB encoded string checks that the old JSON construction used a different allocation while the new one preserves the input pointer, and that the serialized images are byte-identical. No claim about total process RSS or transport performance.
