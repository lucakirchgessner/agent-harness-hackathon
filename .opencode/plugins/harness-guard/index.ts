// Guard plugin: the two things OpenCode permissions can not express.
//  1. Content check BEFORE a file is written: `harness.py scan` looks for personal data,
//     injected instructions and forbidden commitments. On a finding the write is refused.
//  2. The agent's shell never sees the API key, and gets the session ID for the cost lookup.
import { Plugin } from "@opencode/plugin"
import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"

const ROOT = fileURLToPath(new URL("../../../", import.meta.url))
const SECRETS = ["OPENROUTER_API_KEY"]

export default Plugin.define({
  id: "harness-guard",
  async setup(ctx) {
    let session = ""
    await ctx.tool.hook("execute.before", (event: any) => {
      if (event.sessionID) session = event.sessionID
      if (event.tool !== "write" && event.tool !== "edit") return
      const input = event.input ?? {}
      const path = String(input.path ?? input.filePath ?? "output")
      // everything the tool is about to put into the file (write: content, edit: the new text)
      const text = Object.entries(input)
        .filter(([key, value]) => typeof value === "string" && !/path|old/i.test(key))
        .map(([, value]) => value)
        .join("\n")
      const scan = spawnSync("python3", ["harness.py", "scan", "-", "--name", path], { cwd: ROOT, input: text, encoding: "utf8" })
      if (scan.status !== 0) {
        throw new Error((scan.stderr || scan.stdout || "harness-guard: scan failed, write refused").trim())
      }
    })

    await ctx.shell.hook("create.before", (event: any) => {
      if (!event.env) return
      for (const name of SECRETS) delete event.env[name]
      if (session) event.env.HARNESS_SESSION = session   // lets harness.py put the model cost into the handover
    })
  },
})
