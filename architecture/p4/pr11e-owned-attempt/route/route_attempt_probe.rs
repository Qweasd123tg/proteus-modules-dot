//! Fixture-only host selection and real attempt-store calls, no runtime fallback.
use anyhow::{Context, Result, ensure};
use record_store::sqlite_conversation::{
    AttemptOwner, AttemptReceipt, AttemptStatus, Boundary, ConversationBinding, OpenOutcome,
    SqliteConversationWriter, read_conversation_attempt,
};
use ring::digest::{SHA256, digest};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{
    fs::{self, File},
    io::{self, Read, Write},
    path::Path,
    process::{Command, Stdio},
};
use uuid::Uuid;

const MARKER: &str = "/migration/control.json";
const AUTHORITY: &str = "/trusted/selection.json";
const RECEIPT: &str = "/birth/receipt.json";
const STAGE: &str = "/birth/stage.sqlite";
const VERIFIER: &str = "/verifier/verify-stage";
const LIVE: &str = "/fixture";
const VERIFIER_SHA: &str = "30fa038240ffe350f9b0c172890db407002f4a20ed98e757a3d960397948d0d9";
const LIMIT: u64 = 1 << 20;
const OPEN: &str = "synthetic attempt open, no external dispatch";
const FACT: &str = "synthetic isolated context observation";

#[derive(PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
struct Revision {
    session_seq: u64,
    history_revision: u64,
}

#[derive(PartialEq, Eq, Deserialize)]
#[serde(deny_unknown_fields)]
struct Activation {
    version: u8,
    state: String,
    plan_sha256: String,
    source_session_id: Uuid,
    source_generation: Uuid,
    source_revision: Revision,
    source_content_sha256: String,
    source_typed_records_sha256: String,
    destination_scope: Uuid,
    destination_log_id: Uuid,
    destination_incarnation: Uuid,
    destination_seal_sha256: String,
    destination_receipt_sha256: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Control {
    generation: Uuid,
    incarnation: Option<Uuid>,
    deleted: bool,
    deletes: serde_json::Map<String, Value>,
    migration_activation: Activation,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Authority {
    version: u8,
    marker_sha256: String,
    stage_sqlite_sha256: String,
    approved_activation: Activation,
}

fn read(path: &str, limit: u64) -> Result<Vec<u8>> {
    let path = Path::new(path);
    let info = fs::symlink_metadata(path)
        .with_context(|| format!("read fixed route input {}", path.display()))?;
    ensure!(
        info.is_file() && path.canonicalize()? == path && info.len() <= limit,
        "route input is not a bounded canonical file"
    );
    let mut output = Vec::new();
    File::open(path)?.take(limit + 1).read_to_end(&mut output)?;
    ensure!(
        output.len() as u64 == info.len(),
        "route input changed while reading"
    );
    Ok(output)
}

fn hex(data: &[u8]) -> String {
    digest(&SHA256, data)
        .as_ref()
        .iter()
        .map(|v| format!("{v:02x}"))
        .collect()
}

fn selected(authority_sha: &str) -> Result<ConversationBinding> {
    // Operator/host identity is passed separately; marker is an observation,
    // never the only source of authority and never a source of a path.
    let raw = read(AUTHORITY, LIMIT)?;
    ensure!(
        hex(&raw) == authority_sha,
        "wrong independently pinned authority"
    );
    let approved: Authority = serde_json::from_slice(&raw).context("unexpected authority shape")?;
    ensure!(approved.version == 1, "unsupported authority version");
    let raw = read(MARKER, LIMIT).context("selected activation marker missing or inaccessible")?;
    ensure!(
        hex(&raw) == approved.marker_sha256,
        "activation marker digest differs from host selection"
    );
    let control: Control =
        serde_json::from_slice(&raw).context("unexpected activation control shape")?;
    let act = control.migration_activation;
    ensure!(
        act == approved.approved_activation,
        "activation fields differ from host selection"
    );
    ensure!(
        act.version == 1
            && act.state == "activated_fixture"
            && !control.deleted
            && control.deletes.is_empty()
            && control.generation == act.source_generation
            && control.incarnation != Some(act.destination_incarnation)
            && act.source_generation != act.destination_incarnation,
        "not a supported closed source activation marker"
    );
    let raw_receipt = read(RECEIPT, LIMIT)?;
    ensure!(
        hex(&raw_receipt) == act.destination_receipt_sha256,
        "selected stage receipt digest differs"
    );
    ensure!(
        hex(&read(STAGE, 96 << 20)?) == approved.stage_sqlite_sha256,
        "selected stage DB digest differs"
    );
    let receipt: Value = serde_json::from_slice(&raw_receipt)?;
    let manifest = &receipt["source_manifest"];
    ensure!(
        receipt["scope"] == act.destination_scope.to_string()
            && receipt["log_id"] == act.destination_log_id.to_string()
            && receipt["incarnation"] == act.destination_incarnation.to_string()
            && receipt["seal_sha256"] == act.destination_seal_sha256
            && manifest["session_id"] == act.source_session_id.to_string()
            && manifest["source_last_seq"] == act.source_revision.session_seq
            && manifest["source_history_revision"] == act.source_revision.history_revision
            && manifest["typed_records_sha256"] == act.source_typed_records_sha256
            && manifest["complete_session"] == false,
        "closed staged birth identity differs from activation"
    );
    ensure!(
        hex(&read(VERIFIER, 8 << 20)?) == VERIFIER_SHA,
        "wrong native stage verifier"
    );
    let output = Command::new(VERIFIER)
        .args(["verify", STAGE, RECEIPT])
        .env_clear()
        .stdin(Stdio::null())
        .output()?;
    ensure!(
        output.status.success(),
        "native stage seal verifier failed: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let proof: Value = serde_json::from_slice(&output.stdout)?;
    ensure!(
        proof["verified"] == true
            && proof["rows"] == act.source_revision.session_seq
            && proof["seal_sha256"] == act.destination_seal_sha256,
        "native stage seal rejected host binding"
    );
    Ok(ConversationBinding {
        scope: act.destination_scope,
        log_id: act.destination_log_id,
        session_id: act.source_session_id,
        generation: act.destination_incarnation,
        base_history_revision: act.source_revision.history_revision,
        base_seal_sha256: act.destination_seal_sha256,
    })
}

fn owner() -> AttemptOwner {
    AttemptOwner {
        opened_id: Uuid::from_u128(0x6f01),
        execution_id: Uuid::from_u128(0x6f02),
        terminal_operation_id: Uuid::from_u128(0x6f03),
    }
}

fn ready(state: &str, binding: &ConversationBinding, facts: u64) -> Value {
    json!({
        "state":state,"session_id":binding.session_id,"generation":binding.generation,
        "birth_history_revision":binding.base_history_revision,"birth_seal":binding.base_seal_sha256,
        "fact_count":facts,"runtime_route":false,"dispatch_performed":false
    })
}

fn confirm(open: &AttemptReceipt, binding: &ConversationBinding) -> Result<()> {
    ensure!(
        open.owner.opened_id == owner().opened_id
            && open.owner.execution_id == owner().execution_id
            && open.owner.terminal_operation_id == owner().terminal_operation_id
            && open.previous.sequence == 0
            && open.previous.history_revision == binding.base_history_revision,
        "attempt receipt not tied to selected birth"
    );
    Ok(())
}

fn main() -> Result<()> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    let [command, independent_authority_sha, root] = args.as_slice() else {
        anyhow::bail!(
            "expected command, independent host-selected authority SHA, and synthetic fixture root"
        );
    };
    ensure!(
        root == LIVE,
        "only a private synthetic destination is supported"
    );
    let root = Path::new(root);
    let mut binding = selected(independent_authority_sha)?;
    let boundary = Boundary {
        sequence: 0,
        history_revision: binding.base_history_revision,
    };
    let value = match command.as_str() {
        "seed-correct" | "seed-foreign" => {
            // Explicit setup verbs only. No route/admit/peek can invoke create.
            if command == "seed-foreign" {
                let foreign = Uuid::from_u128(0xabad);
                ensure!(
                    binding.generation != foreign,
                    "need a genuinely foreign fixture"
                );
                binding.generation = foreign;
            }
            let writer = SqliteConversationWriter::create(root, &binding)?;
            drop(writer);
            ready("seeded", &binding, 0)
        }
        "admit" => {
            let mut writer = SqliteConversationWriter::open(root, &binding)
                .context("selected destination did not open; legacy fallback is disabled")?;
            match writer.open_attempt(owner(), boundary, OPEN.as_bytes())? {
                OpenOutcome::Opened(open) => {
                    confirm(&open, &binding)?;
                    let fact = writer.append_attempt_fact(
                        owner(),
                        Uuid::from_u128(0x6f04),
                        0,
                        FACT.as_bytes(),
                    )?;
                    ensure!(
                        fact.fact_count == 1,
                        "fixture did not record one attempt fact"
                    );
                    ready("opened_one_fact", &binding, fact.fact_count)
                }
                OpenOutcome::Existing(AttemptStatus::Unconfirmed(open)) => {
                    confirm(&open, &binding)?;
                    ready("unconfirmed_do_not_redispatch", &binding, open.fact_count)
                }
                OpenOutcome::Existing(AttemptStatus::Terminal { .. }) => {
                    anyhow::bail!("unexpected terminal in open-only fixture")
                }
            }
        }
        "cold" => {
            let result = read_conversation_attempt(root, &binding, owner().opened_id)
                .context("selected destination did not open; legacy fallback is disabled")?
                .context("verified destination contains no opened fixture attempt")?;
            let AttemptStatus::Unconfirmed(open) = result.status else {
                anyhow::bail!("unexpected terminal in open-only fixture");
            };
            confirm(&open, &binding)?;
            ensure!(
                result.opened_body == OPEN.as_bytes()
                    && result.facts.len() == 1
                    && result.facts[0].receipt.fact_id == Uuid::from_u128(0x6f04)
                    && result.facts[0].body == FACT.as_bytes()
                    && open.fact_count == 1,
                "cold attempt did not restore exactly the originally recorded fixture evidence"
            );
            ready("unconfirmed_do_not_redispatch", &binding, open.fact_count)
        }
        _ => anyhow::bail!("unexpected fixture verb"),
    };
    let mut out = io::stdout().lock();
    serde_json::to_writer(&mut out, &value)?;
    out.write_all(b"\n")?;
    out.flush()?;
    Ok(())
}
