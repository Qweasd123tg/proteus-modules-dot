# History benchmark: validate the snapshot window consistently

This is a test-harness integrity fixup. It does not change the Core API,
session storage, displayed history, or release performance.

## Observed failure

The seed checker, post-active checker, and private-clone report each
decoded the transcript and its preceding row count separately. In a
synthetic snapshot with 51 visible rows, a malformed cursor before=-1
canceled out the extra row numerically. All three readers reported 50
rows. The seed checker also accepted the unchanged last 50 rows. The
runtime contract, however, describes an array of transcript rows and
an optional cursor with a nonnegative integer offset.

## Change

The three readers use snapshot_rows in
examples/performance/history-scale/fixtures.py to obtain the transcript
and offset. The seeded check still verifies identity, exact total, tail
text and IDs, and the optional compaction notice. The post-active check
still verifies only the lower bound at this stage; its later page check
is unchanged. The private-clone report still checks the same session and
no active execution and computes the exact same redacted digests.

The common reader treats an absent, null, or empty legacy cursor as a
full snapshot with offset zero. If supplied, the cursor must be an
object and its offset must be a nonnegative integer. A boolean or float
is not an integer offset. The transcript must be an array. No history
is rewritten, reordered, or projected differently.

## Validation

- Tested with Python 3.12.16 and 3.13.5. The relevant existing suites
  were 30/30 and became 31/31 with the regression. The new test is red
  against the old reader paths and also against a refactor-only variant
  retaining the old malformed-input behavior.
- Separately compared the old code, refactor-only code, and strict code
  on 568 synthetic cases each, covering 2,272 result or exception
  outcomes per variant/interpreter. All comparison streams were
  byte-identical (SHA-256
  `760199f4cb9433878ac068c8c96780cb3cd2a07b2c7743cb5f9e4f72f4a2e450`).
  Intentional malformed-cursor differences are covered by the separate
  regression, not included in the parity claim.
- Strict application and reversal through the #0258 Core sequence on
  both bases restored all 1,209 index entries. Candidate trees:
  clean `fec8c364bb75f9ff1a370e3051bbbeb033ba1202`, stack
  `10eb73809ccb6bde7633153d55c36dcdaf52e1fd`.
- No live Core, SDK, real sessions, network/model requests or application
  performance benchmark were run; the test inputs were synthetic.

Refactor-only removes independent field resolution in three callers
(+11/−7 lines). The intentional validation adds another +12/−1 lines
against that variant, plus regression coverage. This is not a net
product LOC reduction and is not counted as a numbered product patch.
