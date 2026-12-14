# 0289: One canonical UUID decoder for SQLite Conversation keys

Base Modules `62165750859f43c98e03f29c62f084814589ee6b`. [Patch](../../ready/0289-storage-share-sqlite-conversation-uuid-validation.patch). Production +15/−26 (−11). Reuse a single decoder for the seven key reads. The same TEXT, parse, non-nil and canonical spelling checks run at every original site, before the same payload handling; context-specific errors stay unchanged. No schema, query, retention or writer change.

Eight exact hunks. Focused native SQLite in-memory gate compared 2,240 pairs (112 successes and 2,128 expected errors) with real row types and hashes. Included malformed types/UTF-8, wrong ordinals/owners, stale terminal and damaged payload. Values, error kinds/text and callbacks matched. Reading fixture rows only, not a whole worker, write path or Portable run.
