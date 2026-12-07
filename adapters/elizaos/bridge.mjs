// Room Benchmark bridge to elizaOS shouldRespond (@elizaos/core 1.7.2 + @elizaos/plugin-bootstrap 1.7.2).
// One JSON request per stdin line, one "@@ELIZA@@ {json}" line per answer on stdout.
// Each AI member gets a real AgentRuntime over an in-memory stub database (only the reads the providers make);
// the state, bypass rules, template, prompt composition and parser are elizaOS's own exports.
import {
  AgentRuntime, ChannelType, DefaultMessageService, ModelType, composePromptFromState, parseKeyValueXml,
  shouldRespondTemplate, stringToUuid,
} from "@elizaos/core";
import { bootstrapPlugin } from "@elizaos/plugin-bootstrap";
import Anthropic from "@anthropic-ai/sdk";
import readline from "node:readline";

const TAG = "@@ELIZA@@ ";
const ROOM_ID = stringToUuid("room-benchmark-room");
const idOf = (name, isAi) => stringToUuid(`${isAi ? "agent" : "person"}:${name}`);

function stubAdapter(req) {
  const entities = [
    ...req.room.people.map((n) => ({ id: idOf(n, false), names: [n], metadata: {}, components: [] })),
    ...req.room.ai.map((m) => ({ id: idOf(m.name, true), names: [...new Set([m.name, m.handle])], metadata: {}, components: [] })),
  ];
  const memories = req.messages.map((m) => ({
    id: stringToUuid(`msg:${m.id}`), entityId: idOf(m.sender, m.is_ai), roomId: ROOM_ID,
    createdAt: new Date(m.ts).getTime(),
    content: { text: m.text, source: "room-benchmark", channelType: ChannelType.GROUP,
      attachments: (m.attachments || []).map((f) => ({ id: f, url: f, title: f, source: "room-benchmark" })) },
  }));
  const room = { id: ROOM_ID, name: "room", type: ChannelType.GROUP, source: "room-benchmark" };
  const known = {
    getRoomsByIds: async () => [room],
    getEntitiesForRoom: async () => entities,
    getEntitiesByIds: async (ids) => entities.filter((e) => ids.includes(e.id)),
    getMemories: async ({ count }) => memories.slice().reverse().slice(0, count), // newest first, like the SQL adapter
    getRoomsForParticipants: async () => [], getMemoriesByRoomIds: async () => [], getTasks: async () => [],
    getRelationships: async () => [], getComponents: async () => [], getParticipantUserState: async () => null,
  };
  // Anything else the providers or action validators read: nothing stored.
  return { memories, room, adapter: new Proxy(known, { get: (t, k) => t[k] ?? (async () => null) }) };
}

function modelHandler(req, mock) {
  // Mirrors @elizaos/plugin-openai 1.6.0 text defaults (temperature 0.7, 8192 tokens, penalties 0.7, system = character.system).
  return async (runtime, params) => {
    if (mock) {
      if (mock[runtime.character.name] instanceof Object) throw new Error(mock[runtime.character.name].error);
      return mock[runtime.character.name] ?? "";
    }
    if (req.model.provider === "anthropic") {
      // Strong-model ceiling run: the official SDK with the same settings as our Opus judge (llm.anthropic_side_call):
      // effort low, max_tokens >= 4000 (thinking counts against it), no sampling params (Opus 5.5 rejects them),
      // no server-side fallback (a run never mixes two models).
      // A missing key must be an error: the SDK would otherwise fall back to other credentials (and base URL).
      const key = (process.env.ANTHROPIC_API_KEY ?? "").trim();
      if (!key) throw new Error("missing_env:ANTHROPIC_API_KEY");
      const client = new Anthropic({ apiKey: key, maxRetries: 2, timeout: 60000 });
      const response = await client.messages.create({
        model: req.model.name, max_tokens: Math.max(params.maxTokens ?? 8192, req.model.min_max_tokens ?? 4000),
        ...(runtime.character.system ? { system: runtime.character.system } : {}),
        messages: [{ role: "user", content: params.prompt }], output_config: { effort: req.model.effort ?? "low" },
      });
      if (response.stop_reason === "refusal") throw new Error(`refusal:${response.stop_details?.category ?? "none"}`);
      const text = response.content.filter((b) => b.type === "text").map((b) => b.text).join("");
      if (!text && response.stop_reason === "max_tokens") throw new Error("max_tokens");   // starved: an error
      return text;
    }
    const messages = [...(runtime.character.system ? [{ role: "system", content: runtime.character.system }] : []),
      { role: "user", content: params.prompt }];
    const res = await fetch(`${req.model.base_url}/chat/completions`, {
      method: "POST", signal: AbortSignal.timeout(60000),
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${process.env.SILICONFLOW_API_KEY ?? ""}` },
      body: JSON.stringify({ model: req.model.name, messages, temperature: params.temperature ?? 0.7,
        max_tokens: params.maxTokens ?? 8192, frequency_penalty: params.frequencyPenalty ?? 0.7,
        presence_penalty: params.presencePenalty ?? 0.7, ...(req.model.extra_body || {}) }),
    });
    if (!res.ok) throw new Error(`http_${res.status}`);
    return (await res.json()).choices[0].message.content ?? "";
  };
}

async function decideFor(req, agent) {
  const member = req.room.ai.find((m) => m.name === agent.name);
  const { memories, room, adapter } = stubAdapter(req);
  const runtime = new AgentRuntime({ character: { id: idOf(member.name, true), name: member.name, bio: member.description },
    adapter, settings: {} });
  for (const p of bootstrapPlugin.providers) runtime.registerProvider(p);
  for (const a of bootstrapPlugin.actions) runtime.registerAction(a);
  runtime.registerModel(ModelType.TEXT_SMALL, modelHandler(req, req.mock_replies), "room-benchmark");
  const message = { ...memories[memories.length - 1], agentId: runtime.agentId };
  message.content.mentionContext = { isMention: agent.mention, isReply: agent.reply, isThread: false };

  // Verbatim from DefaultMessageService.processMessage (@elizaos/core 1.7.2, dist/node/index.node.js; not exported).
  const state = await runtime.composeState(message, ["ANXIETY", "ENTITIES", "CHARACTER", "RECENT_MESSAGES", "ACTIONS"], true);
  const decision = new DefaultMessageService().shouldRespond(runtime, message, room, message.content.mentionContext);
  if (decision.skipEvaluation) {
    return { name: agent.name, respond: decision.shouldRespond, decision: "bypass", reason: decision.reason, called_model: false };
  }
  const prompt = composePromptFromState({ state, template: runtime.character.templates?.shouldRespondTemplate || shouldRespondTemplate });
  const response = await runtime.useModel(ModelType.TEXT_SMALL, { prompt });
  const responseObject = parseKeyValueXml(response);
  const actionValue = responseObject?.action;
  const action = typeof actionValue === "string" ? actionValue.trim().toUpperCase() : "UNPARSED";
  // Verbatim decision from DefaultMessageService.processMessage (@elizaos/core 1.7.2, index.node.js 47024-47026):
  // only IGNORE / NONE stay silent; any other string (RESPOND, and STOP too) goes on to a reply; unparsed stays silent.
  const nonResponseActions = ["IGNORE", "NONE"];
  const respond = typeof actionValue === "string" && !nonResponseActions.includes(actionValue.toUpperCase());
  return { name: agent.name, respond, decision: action, reason: decision.reason, called_model: true,
    ...(req.debug ? { prompt, response } : {}) };
}

async function handle(line) {
  const req = JSON.parse(line);
  const results = await Promise.all(req.agents.map((a) => decideFor(req, a).catch((e) => (
    { name: a.name, respond: false, decision: "ERROR", error: String(e?.message ?? e), called_model: true }))));
  return { results };
}

const rl = readline.createInterface({ input: process.stdin });
for await (const line of rl) {
  if (!line.trim()) continue;
  let out;
  try { out = await handle(line); } catch (e) { out = { error: String(e?.message ?? e) }; }
  process.stdout.write(TAG + JSON.stringify(out) + "\n");
}
