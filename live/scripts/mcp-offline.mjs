// MCP over stdio. A message is one UTF-8 JSON object followed by LF.
import { createSession, rpcError } from "../src/mcp-offline.js";

const dispatch = createSession();
const decoder = new TextDecoder("utf-8", { fatal: true });

function handle(line) {
  let message;
  try {
    message = JSON.parse(decoder.decode(line));
  } catch {
    return rpcError(null, -32700, "Parse error");
  }
  return dispatch(message);
}

async function serve() {
  // Bound memory even when an input never sends LF. Skip the rest of an
  // oversized record, then resume at the next newline without closing stdio.
  const line = Buffer.alloc(64 * 1024);
  let size = 0;
  let overflow = false;
  async function finish() {
    const reply = overflow
      ? rpcError(null, -32600, "Message exceeds 65536 bytes")
      : handle(line.subarray(0, size));
    size = 0;
    overflow = false;
    if (reply === null) return;
    // Process one request at a time so a slow client cannot queue an
    // unbounded amount of (potentially large) historical data in stdout.
    await new Promise((resolve, reject) => {
      process.stdout.write(JSON.stringify(reply) + "\n", (error) =>
        error ? reject(error) : resolve(),
      );
    });
  }

  for await (const chunk of process.stdin) {
    let offset = 0;
    while (offset < chunk.length) {
      const lf = chunk.indexOf(10, offset);
      const end = lf < 0 ? chunk.length : lf;
      if (size + end - offset > line.length) overflow = true;
      if (!overflow) size += chunk.copy(line, size, offset, end);
      if (lf < 0) break;
      await finish();
      offset = lf + 1;
    }
  }
  if (size || overflow) await finish();
}

// A host is free to close its read end while a reply is in flight.
process.stdout.on("error", (error) => {
  if (error.code !== "EPIPE") process.exitCode = 1;
  process.stdin.destroy();
});
try {
  await serve();
} catch (error) {
  if (error.code !== "EPIPE") process.exitCode = 1;
}
