"""Read-only check of the explicit synthetic Desktop attach pair. No filesystem access."""
from loopback_probe import must

FORMAT = "pr11q-selected-attach/v1"
WORKSPACE = "/artifacts/workspace"


def validate_reads(bootstrap, resume, *, request_id, alias):
    must(isinstance(bootstrap, dict) and set(bootstrap) == {"session_dir", "cwd"}
         and bootstrap["session_dir"] == alias and bootstrap["cwd"] == WORKSPACE,
         "bootstrap did not select the exact fixture alias and workspace")
    must(isinstance(resume, dict) and resume.get("type") == "response"
         and resume.get("id") == request_id and resume.get("ok") is True and resume.get("error") is None,
         "resume did not acknowledge the exact correlated request")
    opened = resume.get("output")
    must(isinstance(opened, dict) and set(opened) == {"session_dir", "workspace_path", "activity"}
         and opened["session_dir"] == alias and opened["workspace_path"] == bootstrap["cwd"],
         "resume did not identify the same ordinary SessionOpened")
    activity = opened["activity"]
    must(isinstance(activity, dict) and activity.get("status") == "idle" and activity.get("running_run_ids") == []
         and all(type(activity.get(k)) is int and activity[k] == 0
                 for k in ("running_runs", "pending_approvals", "pending_user_inputs")),
         "resume activity is not idle at a settled revision")


class AttachReads:
    def __init__(self, alias):
        self.alias = alias
        self.revisions = []
        self.ids = set()

    def read(self, peer, revision):
        request_id = f"pr11q-selected-attach-{revision}"
        must(request_id not in self.ids, "duplicate resume request id")
        bootstrap = peer.json("GET", "/bootstrap")
        resume = peer.json("POST", "/resume", dict(id=request_id, session_dir=self.alias))
        validate_reads(bootstrap, resume, request_id=request_id, alias=self.alias)
        self.ids.add(request_id)
        self.revisions.append(revision)

    def receipt(self):
        must(self.revisions == [2,3,4] and len(self.ids) == 3, "missing settled attach observation")
        return dict(format=FORMAT,session_dir=self.alias,workspace_path=WORKSPACE,
                    revisions=self.revisions,bootstrap_reads=len(self.revisions),resume_reads=len(self.ids),
                    idle_after_each=True,distinct_resume_ids=True)
