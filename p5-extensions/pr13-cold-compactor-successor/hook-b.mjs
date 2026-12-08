export default function registerSuccessor(hooks) {
  hooks.on("before_context", ({input, output}) => {
    if (input.reason !== "cold_context_probe") return;
    const messages = output.messages;
    const retained = messages[2];
    if (messages.length !== 5 || retained?.role !== "User" ||
        retained.parts[0].provenance !== "compactor" ||
        retained.parts[0].payload.Text.text !== "summary(first,second)") {
      throw Error("expected the recovered working view");
    }
    return {action: "context_preparation", output: {
      ...output, skipped_reason: "successor_checkpoint:" + retained.id + ":" + retained.parts[0].part_id,
    }};
  });
}
