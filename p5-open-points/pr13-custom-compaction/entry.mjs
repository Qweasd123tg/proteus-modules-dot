import { randomUUID } from "node:crypto";

export default function setup(hooks) {
  hooks.on("before_context", (ev) => {
    if (ev.input.reason !== "fixture_summary") return;
    const messages = ev.output.messages;
    const source = messages.at(-1);
    if (messages.length !== 5 || source.role !== "User") throw Error("unexpected fixture history");
    const sourceText = source.parts[0].payload.Text.text;
    if (sourceText !== "compact request first; compact request second") throw Error("unexpected source");
    const text = "summary(" + sourceText.split(";").map((s) => s.trim().split(" ").at(-1)).join(",") + ")";
    const target = {
      ...source, id: randomUUID(), parts: [{part_id: randomUUID(), provenance: "compactor",
        scope: "conversation", payload: {Text: {text}}}],
    };
    const invalid = hooks.config.mode === "old_identity";
    if (invalid) {
      target.id = source.id;
      target.parts[0].part_id = source.parts[0].part_id;
    }
    const output = {
      ...ev.output, messages: [...messages.slice(2, -1), target], changed: true, summary: text,
      summary_source: "fixture_extract_labels",
      user_message_replacements: invalid ? [] : [{source_message_id: source.id, replacement_message_id: target.id}],
    };
    return {action: "context_preparation", output};
  });
}
