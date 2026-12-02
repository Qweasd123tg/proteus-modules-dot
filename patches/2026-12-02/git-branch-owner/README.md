# Git: one owner of branch switcher selection

Apply extensions.patch with git am to Extensions
becff33c60ad87421f096020b7a6b0d5584a9b46.
Verified result tree: 94eac2a08d1e4f25b215255c6da70ab04a37ac3d.

The panel menu used the branch from the detailed status reply, but its
choices and the popup came from the branch catalogue. If the replies
disagreed, the two switchers selected different branches. Both now read
current and names from the catalogue; the separate names-only method and
the panel-to-footer branch-label parameter are gone. Worktree statistics
and detached commit information still come from the detailed status.
The older reply fallback when current is absent is unchanged. An explicit
null selects no branch, and never shows a stale symbolic branch label.

64 Git tests passed. All 73 ordinary process wire frames matched exactly.
A separate process probe reproduced the mismatch and checked a changed
branch, explicit detached HEAD, and an older response without current.
No network calls, permissions, or wire meanings changed beyond the
corrected menu label and selection. Neither FPS nor RAM was measured.
