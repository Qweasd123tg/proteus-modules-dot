let count = 0;

export default function setup(hooks) {
  hooks.on("turn_started", () => { count++; });
}

export function observedTurns() {
  return count;
}
