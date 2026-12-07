// External entry for the stock Proteus hook-process SDK. No host calls or actions.
export default function setup(hooks) {
  hooks.on("turn_settled", ({ status }) => {
    process.stderr.write(`settled-observer: ${status}\n`);
  });
}
