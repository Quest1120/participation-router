# How it differs from other routers

Model routers (vLLM Semantic Router, RouteLLM, Arch-Router) choose a *model* for one request. Agent group-chat frameworks (AutoGen, Microsoft Agent Framework, CrewAI) choose which *agent* speaks next in a conversation the framework drives. Self-gating agents (elizaOS `shouldRespond`) let each agent decide for itself whether to reply: a platform @-mention, a reply to the agent or a direct message answers at once, and anything else goes to an LLM. ([Group Sense](https://github.com/gradion-ai/group-sense) is close too: an LLM gate in front of one assistant that ignores a batch of messages or hands it on as a rewritten query.) This router makes one decision for the whole room, for the normal case of a team product: several people and several agents talk freely, and most messages need **no** AI reply at all.

|  | Model routers | Agent group chats | Self-gating agents | Participation Router |
|---|---|---|---|---|
| Question | Which model serves this request? | Which agent speaks next? | Should *I* reply to this? | Should anyone act on this message, and who? |
| Can choose | Models | Agents (a person joins as a stand-in agent) | Itself, yes or no; each agent decides on its own | Agents, people, several at once, or nobody |
| Main evidence | The request text | The transcript, read by an LLM each turn | A platform mention, reply or DM; otherwise the transcript, read by an LLM | Interaction structure; a model only when unclear |
| Cost per decision | A classifier or router-model call | Usually one LLM call | None on a mention, reply or DM; otherwise one LLM call per agent | None when structure settles it; one small model call otherwise |
| Silence | Not a goal | A run ends on a stop condition | Each agent's own choice; nothing stops two agents answering the same message | A recorded outcome with a reason |
