"""P4 neutral workspace HTTP oracle. No process launch and no real user data."""
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode
from uuid import UUID


def require(ok, message):
    if not ok:
        raise AssertionError(message)


@dataclass(frozen=True)
class Target:
    path: str
    uuid: str

    def __post_init__(self):
        require(Path(self.path).is_absolute() and str(UUID(self.uuid)) == self.uuid
                and UUID(self.uuid).int > 0, "use exact absolute path and saved nonnil UUID")


def identities(summary):
    rows = [(row["session_dir"], row["session_id"]) for row in summary]
    require(len(set(rows)) == len(rows), "duplicate catalog identity")
    return set(rows)


def probe(request, snapshot, workspace, ordinary, transferred, restored_order, *, ordinary_only=False):
    """
    request(route, data=None, *, authenticated=True, status=200) -> JSON.
    snapshot() -> caller's independent immutable logs/metadata/catalog/last-use receipt.
    A fresh disposable listener per permutation, no inherited active registry.
    An HTTP-only workspace candidate is allowed to refuse transferred attachments.
    """
    require(ordinary.path != transferred.path and ordinary.uuid != transferred.uuid,
            "the two controls must be distinct")
    # The neutral candidate still exposes only the stock catalog. A physically
    # present transferred slot may be invisible without changing that state.
    expect = {(t.path, t.uuid) for t in ((ordinary,) if ordinary_only else (ordinary, transferred))}
    require(len(restored_order) == 2 and set(restored_order) == {ordinary, transferred},
            "run one of the two layout permutations")
    before = snapshot()
    request("/bootstrap", authenticated=False, status=401)
    require(request("/bootstrap") == {"session_dir": None, "cwd": workspace},
            "ready must not imply an initial chat selection")
    require(identities(request("/sessions")) == expect, "neutral ready changed saved inventory")
    require(snapshot() == before, "readiness changed storage or persisted selection")

    def resume(target, expected, label):
        data = {"id": label, "session_dir": target.path}
        if expected is not None:
            data["expected_session_id"] = expected
        return request("/resume", data)

    # Explicitly use the actual existing ordinary path with the other saved UUID.
    # Its rejection distinguishes checked ownership from simply opening latest.
    require(resume(ordinary, transferred.uuid, "stale-identity").get("ok") is False,
            "ordinary path accepted a foreign saved UUID")
    require(resume(ordinary, None, "unstamped").get("ok") is False,
            "neutral restore unexpectedly allowed an unstamped attachment")
    require(snapshot() == before, "an invalid attach changed persisted state")

    ordinary_reply = None
    for target in restored_order:
        reply = resume(target, target.uuid, "restore-one")
        if target == transferred:
            require(reply.get("ok") is False, "scope A must not silently attach a transferred slot")
            require(snapshot() == before, "refused migrated attach changed persisted state")
        else:
            require(reply.get("ok") is True, "the checked ordinary sibling failed to resume")
            ordinary_reply = reply.get("output")
            require(isinstance(ordinary_reply, dict)
                    and ordinary_reply.get("session_dir") == ordinary.path
                    and ordinary_reply.get("workspace_path") == workspace,
                    "ordinary resume selected an unrelated alias or workspace")
            view = request("/conversation?" + urlencode({"session_dir": ordinary.path}))
            require(view["source"]["session_id"] == ordinary.uuid,
                    "live ordinary UUID differs from expected saved UUID")
    require(ordinary_reply is not None
            and request("/bootstrap") == {"session_dir": None, "cwd": workspace}
            and identities(request("/sessions")) == expect and snapshot() == before,
            "restoration rewrote bootstrap, saved inventory or durable metadata")
    return {"retained_slots": 2, "ordinary_exact_uuid": True,
            "transferred_refused": True, "neutral_bootstrap": True,
            "persisted_state_unchanged": True, "stock_catalog_one_ordinary": ordinary_only}
