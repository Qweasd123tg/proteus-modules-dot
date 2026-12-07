use anyhow::{Result, bail, ensure};
use proteus_module_sdk::{
    contracts::{
        contracts::{
            ProcessComponentExportInitialize, ProcessToolDefinition, ProcessToolInvokeInput,
        },
        domain::{ToolResult, ToolSafety, ToolSpec},
        process_module::ToolModuleHost,
    },
    tool::{ToolExport, ToolModule},
};
use rusqlite::{Connection, OpenFlags, OptionalExtension, TransactionBehavior, params};
use serde::Deserialize;
use serde_json::{Value, json};
use std::{path::Path, time::Duration};

const DB: &str = "counter-v1.sqlite";
const APP_ID: i64 = 0x50435431;
const MAX_RECEIPTS: i64 = 64;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Config {
    owner: String,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Bump {
    operation: String,
    expected: i64,
    delta: i64,
}

struct Counter(Config);

impl Counter {
    fn check_header(&self, db: &Connection) -> Result<()> {
        let id: i64 = db.pragma_query_value(None, "application_id", |row| row.get(0))?;
        let version: i64 = db.pragma_query_value(None, "user_version", |row| row.get(0))?;
        ensure!(id == APP_ID && version == 1, "unsupported state format");
        let owner: String = db.query_row("SELECT owner FROM state WHERE singleton=1", [], |r| {
            r.get(0)
        })?;
        ensure!(owner == self.0.owner, "wrong state owner");
        Ok(())
    }
    fn read(&self) -> Result<Value> {
        if !Path::new(DB).try_exists()? {
            return Ok(json!({"revision":0,"value":0}));
        }
        let db = Connection::open_with_flags(DB, OpenFlags::SQLITE_OPEN_READ_ONLY)?;
        db.busy_timeout(Duration::from_secs(2))?;
        self.check_header(&db)?;
        let (rev, val): (i64, i64) = db.query_row(
            "SELECT revision,val FROM state WHERE singleton=1",
            [],
            |r| Ok((r.get(0)?, r.get(1)?)),
        )?;
        Ok(json!({"revision":rev,"value":val}))
    }
    fn bump(&self, b: Bump) -> Result<Value> {
        ensure!(
            b.operation.len() == 32
                && b.operation
                    .bytes()
                    .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)),
            "invalid operation"
        );
        ensure!(
            (0..=MAX_RECEIPTS).contains(&b.expected) && (-1024..=1024).contains(&b.delta),
            "out of range"
        );
        let mut db = Connection::open(DB)?;
        db.busy_timeout(Duration::from_secs(2))?;
        let tx = db.transaction_with_behavior(TransactionBehavior::Immediate)?;
        let id: i64 = tx.pragma_query_value(None, "application_id", |r| r.get(0))?;
        if id == 0 {
            let version: i64 = tx.pragma_query_value(None, "user_version", |r| r.get(0))?;
            let in_use: bool =
                tx.query_row("SELECT EXISTS(SELECT 1 FROM sqlite_schema)", [], |r| {
                    r.get(0)
                })?;
            ensure!(version == 0 && !in_use, "unrecognized state database");
            ensure!(b.expected == 0, "revision conflict");
            tx.execute_batch("CREATE TABLE state(singleton INTEGER PRIMARY KEY CHECK(singleton=1), owner TEXT NOT NULL, revision INTEGER NOT NULL,val INTEGER NOT NULL);
                CREATE TABLE receipts(op TEXT PRIMARY KEY NOT NULL, expected INTEGER NOT NULL,delta INTEGER NOT NULL, value INTEGER NOT NULL);")?;
            tx.execute("INSERT INTO state VALUES(1,?1,0,0)", [&self.0.owner])?;
            tx.pragma_update(None, "application_id", APP_ID)?;
            tx.pragma_update(None, "user_version", 1)?;
        }
        self.check_header(&tx)?;
        let old: Option<(i64, i64, i64)> = tx
            .query_row(
                "SELECT expected,delta,value FROM receipts WHERE op=?1",
                [&b.operation],
                |r| Ok((r.get(0)?, r.get(1)?, r.get(2)?)),
            )
            .optional()?;
        let val = if let Some((exp, delta, val)) = old {
            ensure!(exp == b.expected && delta == b.delta, "operation conflict");
            val
        } else {
            let (rev, val): (i64, i64) = tx.query_row(
                "SELECT revision,val FROM state WHERE singleton=1",
                [],
                |r| Ok((r.get(0)?, r.get(1)?)),
            )?;
            ensure!(rev == b.expected, "revision conflict");
            ensure!(rev < MAX_RECEIPTS, "receipt quota exceeded");
            let next = val
                .checked_add(b.delta)
                .ok_or_else(|| anyhow::anyhow!("counter overflow"))?;
            tx.execute(
                "INSERT INTO receipts VALUES(?1,?2,?3,?4)",
                params![b.operation, rev, b.delta, next],
            )?;
            tx.execute(
                "UPDATE state SET revision=revision+1,val=?1 WHERE singleton=1",
                [next],
            )?;
            next
        };
        tx.commit()?;
        Ok(json!({"revision":b.expected+1,"value":val}))
    }
}

impl ToolModule for Counter {
    fn definitions(&self) -> Vec<ProcessToolDefinition> {
        [
            ("counter_read","Read this installation's synthetic counter",ToolSafety::ReadOnly,
             json!({"type":"object","properties":{},"additionalProperties":false})),
            ("counter_bump","Apply one bounded change to this installation's counter",ToolSafety::WritesFiles,
             json!({"type":"object","properties":{"operation":{"type":"string"},"expected":{"type":"integer"},"delta":{"type":"integer"}},
                    "required":["operation","expected","delta"],"additionalProperties":false})),
        ].into_iter().map(|(name,desc,safety,schema)|ProcessToolDefinition{spec:ToolSpec::new(name,desc,schema,safety),model_visible:true,user_command:None}).collect()
    }
    fn invoke(
        &self,
        input: ProcessToolInvokeInput,
        host: &mut dyn ToolModuleHost,
    ) -> Result<ToolResult> {
        if host.is_cancelled()? {
            bail!("canceled");
        }
        let v = match input.call.name.as_str() {
            "counter_read" => self.read(),
            "counter_bump" => self.bump(serde_json::from_value(input.call.args)?),
            _ => bail!("unsupported counter tool"),
        };
        Ok(match v {
            Ok(value) => ToolResult::ok(input.call.id, value.to_string()),
            Err(err) => ToolResult::error(input.call.id, err.to_string()),
        })
    }
}

fn load(binding: ProcessComponentExportInitialize) -> Result<Box<dyn proteus_module_sdk::Export>> {
    ensure!(
        binding.slot == "tool" && binding.module_id == "example.counter",
        "unsupported export"
    );
    let cfg: Config = serde_json::from_value(binding.module_config.clone())?;
    ensure!(
        matches!(cfg.owner.as_str(), "alpha" | "beta"),
        "unknown synthetic owner"
    );
    Ok(Box::new(ToolExport::new(binding, Counter(cfg))?))
}
fn main() {
    if let Err(e) = proteus_module_sdk::run(load) {
        eprintln!("counter: {e:#}");
        std::process::exit(1)
    }
}
