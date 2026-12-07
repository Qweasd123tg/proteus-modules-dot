use anyhow::{Result, anyhow, ensure};
use proteus_module_sdk::{
    Export,
    contracts::{
        contracts::{
            ProcessComponentExportInitialize, ProcessToolDefinition, ProcessToolInvokeInput,
        },
        domain::{ToolResult, ToolSafety, ToolSpec},
        process_module::ToolModuleHost,
    },
    tool::{ToolExport, ToolModule},
};
use serde_json::json;

const MODULE_ID: &str = "example.geometry";
const TOOL_NAME: &str = "rectangle_area";
const MAX_MM: u64 = 10_000;

struct RectangleArea;

impl ToolModule for RectangleArea {
    fn definitions(&self) -> Vec<ProcessToolDefinition> {
        let dimension = json!({"type": "integer", "minimum": 1, "maximum": MAX_MM});
        vec![ProcessToolDefinition {
            spec: ToolSpec::new(
                TOOL_NAME,
                "Calculate the area of a rectangle with integer sides measured in millimeters",
                json!({
                    "type": "object",
                    "properties": {"width_mm": dimension, "height_mm": dimension},
                    "required": ["width_mm", "height_mm"],
                    "additionalProperties": false,
                }),
                ToolSafety::ReadOnly,
            ),
            model_visible: true,
            user_command: None,
        }]
    }

    fn invoke(
        &self,
        input: ProcessToolInvokeInput,
        _: &mut dyn ToolModuleHost,
    ) -> Result<ToolResult> {
        // ToolExport validates these args before invocation. Arithmetic within
        // the advertised bound is constant-time and uses no host callbacks.
        let args = &input.call.args;
        let dimension = |name: &str| {
            args[name]
                .as_f64()
                .filter(|n| (1.0..=MAX_MM as f64).contains(n) && n.fract() == 0.0)
                .map(|n| n as u64)
                .ok_or_else(|| anyhow!("{name} must be an integer in 1..={MAX_MM}"))
        };
        let area_mm2 = dimension("width_mm")? * dimension("height_mm")?;
        let output = json!({"area_mm2": area_mm2}).to_string();
        Ok(ToolResult::ok(input.call.id, output))
    }
}

fn bind(request: ProcessComponentExportInitialize) -> Result<Box<dyn Export>> {
    ensure!(
        request.slot == "tool" && request.module_id == MODULE_ID,
        "unsupported export {}/{}",
        request.slot,
        request.module_id
    );
    ensure!(
        request
            .module_config
            .as_object()
            .is_some_and(|c| c.is_empty()),
        "{MODULE_ID} does not accept configuration"
    );
    Ok(Box::new(ToolExport::new(request, RectangleArea)?))
}

fn main() {
    if let Err(error) = proteus_module_sdk::run(bind) {
        eprintln!("proteus-rectangle-area: {error:#}");
        std::process::exit(1);
    }
}
