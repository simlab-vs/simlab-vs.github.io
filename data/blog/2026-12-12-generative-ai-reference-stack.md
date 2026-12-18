## Generative AI on your own terms: a reference stack for mid-sized institutions

author:  Francesco Rubbo, Grégory Mermoud
tags:    Language models & agents, Digital sovereignty
summary: Mid-sized organizations no longer need to rely on the offering of frontier labs for their AI needs. Open-weight models and open-source tools are maturing to the point where they provide excellent performance, more predictable costs, and greater independence. This piece describes these.

Frontier labs still lead on the most difficult tasks, but there are plenty of common use
cases that can be supported through a fully open stack: scripting, prototyping, document
and data processing, and even coding to a large extent. Furthermore, the engineering effort
to deploy, operate and maintain such stacks is now well understood, which limits the risks.
This article describes the typical stack *we* would run in 2026.

## Why not simply use frontier models?

There are multiple reasons, which might apply differently depending on your institution:

- **Operational continuity.** Access to a commercial model can be removed overnight for
  reasons outside your control. For example, in June 2026, access to two frontier models
  was suspended for almost three weeks to comply with US export controls
  ([Anthropic](https://www.anthropic.com/news/fable-mythos-access)).
- **Data protection.** Personal data, unpublished research and industry-partner material
  often cannot leave the institution, the country, or the continent. In other cases,
  they must be stored in a sovereign platform to avoid being subject to the [Cloud Act](https://en.wikipedia.org/wiki/CLOUD_Act).
- **Cost.** Per-seat subscriptions scale with each user, and agentic workflows require
  ever higher tiers. Instead, a shared infrastructure scales with use.
- **Dependency.** Building on top of a vendor's product introduces a long-term
  dependency that is difficult to break from, similarly to what happened with software
  vendors in the past.

Of course, moving away from the offering of frontier labs has a cost. First, open-weight models
generally lag a few months behind proprietary ones. On the [Artificial Analysis Intelligence Index](https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index)
v5.0.2, the best proprietary model scores 59 and the best open-weight model 47
([Pinggy](https://pinggy.io/blog/best_open_source_self_hosted_llms_for_coding/), November
2026). Our recommendation is therefore not to replace frontier models everywhere, but to
make the open stack the default and keep frontier access as a deliberate, budgeted
exception.

## The stack at a glance

<figure>
  <img src="assets/blog/genai-stack.svg" alt="Diagram in three layers. Client side, on users' machines: chat and document assistants, IDE agents and terminal agents; the harnesses run local tools in a sandbox. All their model calls and tool calls go to one institutional gateway, which handles single sign-on, personal keys, routing with a decision model, data checks, priority classes, tool allowlists and usage logs. Behind it, the backend: an inference engine (vLLM or SGLang) on rented or owned GPUs serving a small catalogue of models, the institution's tool servers (MCP) for data, Git and wiki, and, for non-sensitive work only, an external frontier API." />
  <figcaption>The reference stack in three layers. Everything users run sits on the client side; everything that holds models or data sits in the backend; the gateway is the only path between them.</figcaption>
</figure>

The stack has three layers:

- **The client side** is what people use on their own machines: a chat assistant, agents in
  their code editor, agents in the terminal. Each of these is a *harness*, a program that
  talks to a model and runs tools on the user's behalf.
- **The backend** is where the models run, on rented or owned GPUs, next to the
  institution's own tool servers for data, code and documents.
- **The gateway** sits between the two and is run by the institution. Every request from a
  client goes through it: calls to a model and calls to a tool alike. It decides who may do
  what, where each request goes and in which order, and keeps a record.

In this setup users have no subscription, and the institution sees and governs how
generative AI is used. Only non-sensitive work may overflow to an external API. The
sections below follow the layers from the bottom up, with the choices each one involves.

## The backend: models and the hardware to run them

### Buy tokens, rent GPUs, or run your own hardware

Start by paying per token, and move to rented GPUs once usage is steady enough to keep them
busy. Owning hardware only makes sense where an operations team already runs GPU clusters
in a suitable data centre.

- **Pay per token, sovereign provider.** European providers now serve open models through
  OpenAI-compatible APIs. Infomaniak, for instance, states that queries are neither stored
  nor used for training, and lists Kimi K2.6, Qwen3.8-27B and Apertus v1.5 70B among its
  models ([Infomaniak](https://www.infomaniak.com/en/hosting/llm-api),
  [models](https://www.infomaniak.com/en/hosting/ai-tools/open-source-models)). Exoscale
  has a pay-per-token service in public preview, for now hosted in Vienna, with Qwen3.8-27B
  at CHF 0.40 per million input tokens and CHF 2.40 per million output tokens
  ([Exoscale](https://www.exoscale.com/ai-cloud-infrastructure/inference/on-demand/),
  [prices](https://community.exoscale.com/product/concrete-ai/on-demand-inference/service-boundaries/limits-and-quotas/)).
  There is no fixed cost, so it is the right way to learn what your users actually do.
- **Rented GPUs.** Exoscale also rents RTX PRO 6000 Blackwell GPUs (96 GB each) in
  Zurich, Frankfurt and Zagreb
  ([changelog](https://changelog.exoscale.com/gpu-nvidia-rtx-pro-6000-now-available-a40-gpu3-price-reduction/)),
  from CHF 2.15 an hour for one GPU to CHF 15.97 an hour for eight
  ([Exoscale](https://www.exoscale.com/gpu/rtx6000/)). An 8-GPU instance therefore costs
  about CHF 11,700 a month before discounts, whether it is busy or not.
- **Owned hardware.** An 8-GPU RTX PRO 6000 server costs around CHF 193,000 before VAT
  ([Scan](https://www.scan.co.uk/3xs/enterprise/ai/rtx-pro-servers), listed at £174,163).
  Spread over four years and running around the clock at a Swiss business electricity
  price of about CHF 0.24 per kWh, it comes to roughly CHF 5,600–6,400 a month, about half
  the price of renting the same eight GPUs. That saving only holds if the server stays
  busy, and it leaves out staff, networking, cooling and the room itself, which is where most institutions hit a
  wall. Such a server draws about 9 kW at full load
  ([Supermicro](https://www.supermicro.com/en/products/supercluster/srs-48uac-rtxpro)) and
  an NVIDIA DGX B200 14.3 kW
  ([NVIDIA](https://docs.nvidia.com/dgx/dgxb200-user-guide/introduction-to-dgxb200.html)),
  while the average data-centre rack is provisioned for about 8 kW
  ([Uptime Institute survey, via Data Center Knowledge](https://www.datacenterknowledge.com/ai-data-centers/ai-drives-data-center-uncertainty-in-uptime-s-2026-survey)).
  Larger systems need a different class of building altogether: a GB300 NVL72 rack draws
  around 135 kW and is liquid-cooled ([Lenovo](https://lenovopress.lenovo.com/lp2357)).
  Few organisations have high-density data centres of this kind.

Because all options sit behind the same gateway, moving from one to the other is
invisible to users.

### What fits on what

Two terms come up whenever models meet hardware:

- A **GPU** is one accelerator card with its own memory. The RTX PRO 6000 that providers
  rent has 96 GB.
- A **node** is one server holding several GPUs, typically four or eight, which a model can
  be split across ([Mila](https://docs.mila.quebec/technical_reference/clusters/mila/nodes/)).
  An 8-GPU node of RTX PRO 6000 cards has 768 GB in total.

A model fits if its weights fit in GPU memory with room to spare for the *KV cache*, the
working memory that grows with the length of conversations and the number of users served
at once. The size of the weights depends on the number of parameters and on the precision
at which they are stored: about one byte per parameter at 8-bit precision (FP8), half that
at 4-bit. Mixture-of-experts (MoE) models only use a fraction of their parameters for each
token, which makes them fast, but all parameters still have to sit in memory.

In practice, mid-sized open models (around 30 billion parameters) run on a single GPU,
while the largest open models need a full 8-GPU node, often at 4-bit precision.

### A small model catalogue, not "the best model"

Offer four to six models, each chosen for a job, and review the list every quarter. A single
"most powerful" model is either too large to serve affordably or too weak for half the
tasks.

| Role | Candidate (December 2026) | Parameters (total / active) | Weights | Fits on | Licence |
| --- | --- | --- | --- | --- | --- |
| Agentic coding (flagship) | [GLM-5.3](https://build.nvidia.com/z-ai/glm-5-3/modelcard) | 753B / ~40B, MoE | 756 GB at FP8, ~465 GB at 4-bit | 8-GPU node at 4-bit | Custom |
| | [DeepSeek V4.1 Flash](https://sebastianraschka.com/llm-architecture-gallery/models/deepseek-v4-1-flash/) | ~760B, MoE | 510 GB | 8-GPU node | MIT |
| | [Inkling 2 Small](https://huggingface.co/thinkingmachines/Inkling-2-Small) | 594B / 17B, MoE | 394 GB at 4-bit | 8-GPU node | Apache 2.0 |
| General workhorse | [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B-FP8) | 27B, dense | ~31 GB at FP8 | 1 GPU | Apache 2.0 |
| | [Gemma 4 31B](https://ai.google.dev/gemma/docs/core) | 31B, dense | ~35 GB at 8-bit | 1 GPU | Apache 2.0 |
| | [gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b) | 117B / 5B, MoE | 65 GB at 4-bit | 1 GPU | Apache 2.0 |
| Fast coding | [Qwen3-Coder-Next](https://huggingface.co/Qwen/Qwen3-Coder-Next-FP8) | 80B / 3B, MoE | 80 GB at FP8 | 1 GPU at 4-bit, 2 at FP8 | Apache 2.0 |
| Multilingual, fully open | [Apertus v1.5 70B](https://huggingface.co/swiss-ai/Apertus-v1.5-70B) (Swiss AI Initiative) | 72B, dense | 145 GB at 16-bit | 2 GPUs | Apache 2.0 |
| Decision model | [Clef-flash or Clef](https://github.com/acoyfellow/clef-lab) (see the gateway) | 9B or 27B, dense | | 1 GPU | Apache 2.0 |
| Embeddings | One model for retrieval | | Small | Shares a GPU | Varies |

<p class="note">Sizes from the models' cards on Hugging Face and their publishers' pages,
December 2026. "Fits on" assumes 96 GB GPUs and leaves room for the KV cache.</p>

A rented 8-GPU node can thus hold either one flagship model, or a mix of the smaller ones,
each on its own GPU or pair of GPUs. Three aspects should be considered in your decision,
as they often have very big practical impacts:

- **Licence.** Several flagship models carry custom licences with revenue thresholds or
  attribution conditions
  ([Thunder Compute](https://www.thundercompute.com/blog/best-open-source-llms)).
- **Tool calling.** Some models need their own chat template or encoder, and a generic
  template quietly breaks the tool calls that coding agents depend on
  ([Agentpedia](https://agentpedia.codes/blog/qwen-vs-deepseek-vs-kimi-vs-glm-vs-minimax-agents-2026)).
- **Origin.** Most top open models come from Chinese labs. Running the weights yourself
  removes the data-flow question, but many institutions will still want a US or European
  flagship option; Inkling 2 Small and Gemma 4, both Apache 2.0, now provide one.

### Two inference engines worth considering

Moving away from token-as-a-service requires running your own inference engines. Here we
suggest two popular solutions that are worth considering for your stack:

- [vLLM](https://docs.vllm.ai/en/latest/serving/integrations/claude_code/) has the broadest
  model support, speaks both the OpenAI and Anthropic APIs, schedules requests by priority,
  and serves many LoRA adapters on one base model
  ([vLLM](https://vllm.ai/blog/2026-02-26-multi-lora)).
- [SGLang](https://github.com/sgl-project/sglang) has a prefix cache that suits multi-turn
  agent traffic. Benchmark it against vLLM on your own traffic
  ([comparison](https://dev.to/jaipalsingh/vllm-vs-sglang-vs-lmdeploy-fastest-llm-inference-engine-in-2026-5h04)).

Laptop runtimes such as llama.cpp and Ollama are excellent options for individual offline
use, but not suitable for a shared service.

## The gateway: one front door for models and tools

Put a single gateway such as [LiteLLM](https://docs.litellm.ai/docs/simple_proxy/) between
every client and everything it uses: models, self-hosted or external, and the
institution's tools. The gateway:

- signs users in through the institutional identity provider, so nobody holds a provider
  API key;
- issues personal, revocable keys with allowed models, rate limits and budgets;
- routes each request to the right model, and overflows to an external API only for
  non-sensitive data;
- passes tool calls on to the institution's tool servers, and only for approved clients;
- logs model and tool use alike, which is also how you measure how much the institution
  relies on generative AI.

A gateway only governs the traffic that reaches it. Making sure that all traffic does is a
job for the client side, as we will see below.

### Decision models as the gateway's brain

A new class of model, decision or "System One" models, returns a probability for each
allowed answer to typed questions in a single forward pass, instead of generating text. The
category opened with TypeSafe AI's commercial Jev in September 2026, and Cloudflare's
open-weight Clef (27B) and Clef-flash (9B) followed under Apache 2.0
([Better Stack](https://betterstack.com/community/guides/ai/jev-vs-clef-decision-model/),
[clef-lab](https://github.com/acoyfellow/clef-lab)).

They can provide the gateway with routing capabilities: choosing which model should answer
a request, deciding whether a prompt contains personal data before it may leave the
institution, and flagging agents that might be stuck in a loop.

### Quotas by priority, not by token

With rented GPUs, unused capacity saves nothing, so selling it by the token makes little
sense. Share it by priority class instead:

- **Interactive** (chat, IDE help): a guaranteed share for everyone.
- **Projects**: reserved capacity for specific projects, reviewed quarterly.
- **Agents**: best effort on the remaining capacity, with a hard cap on parallel requests per
  user.
- **Batch**: queued for nights and weekends.

The gateway reserves capacity per priority level
([LiteLLM](https://docs.litellm.ai/release_notes/v1.77.3-stable/v1-77-3)), and vLLM started
with `--scheduling-policy priority` lets interactive requests overtake queued agent work
([NVIDIA Dynamo docs](https://docs.nvidia.com/dynamo/latest/agents/priority-scheduling)).
Token budgets remain useful for traffic sent to paid external APIs.

## The client side: harnesses and their tools

### What a harness does

A language model does not do anything by itself: it turns text into text. When an
"agent" reads a file, runs a command or searches the web, it is the *harness* that does
it: the program around the model that holds the conversation, sends the model a prompt
together with the list of tools it may use, and receives either an answer or a request to
use a tool. The harness then decides whether to run that tool, possibly after asking the
user, runs it, and feeds the result back to the model, until the task is done.

<figure>
  <img src="assets/blog/harness.svg" alt="Diagram: the user sends a request to the harness. The harness sends a prompt and the list of available tools to the language model, which only returns text or a request to use a tool. The harness runs that tool call against data, code execution, the command line or search, gets the result back, and finally answers the user." />
  <figcaption>The model does not act on its own: it only produces text, including requests to use a tool. The harness decides whether to act on them, runs the tools and feeds the results back. Adapted from a slide by Grégory Mermoud.</figcaption>
</figure>

Agency, and therefore risk, lives in the harness. Which tools an agent can reach, which
actions need approval and what runs in a sandbox are all decided there, not in the model.

### Choosing harnesses for safety and efficiency

Most open harnesses accept any model provider, so the choice comes down to how they contain
risk and how many tokens they spend.

| Harness | Licence | Permissions | OS sandbox | Fixed overhead per request |
| --- | --- | --- | --- | --- |
| [OpenCode](https://contenox.com/compare/ai-coding-harness-comparison/) | MIT | Allow / ask / deny per action | None; use a container | ~7,000 tokens |
| [Pi](https://flaviocopes.com/pi/) | MIT | None by default | None; use a container | Under 1,000 tokens |
| [Codex CLI](https://contenox.com/compare/ai-coding-harness-comparison/) | Apache 2.0 | Sandbox plus approval policy | macOS, Linux, Windows | ~11,400 tokens |
| [Cline](https://contenox.com/compare/ai-coding-harness-comparison/), [Kilo Code](https://contenox.com/compare/ai-coding-harness-comparison/) | Apache 2.0, MIT | Ask by default | None / macOS, Linux | Not measured |
| [Claude Code](https://code.claude.com/docs/en/features-overview) | Proprietary | Allow / ask / deny | macOS, Linux, WSL2 | ~13,000–33,000 tokens |

<p class="note">Overheads from <a href="https://composio.dev/content/pi-vs-opencode">Composio</a>,
<a href="https://www.tensorlake.ai/blog/best-ai-coding-agents-2026">Tensorlake</a> and
<a href="https://arxiv.org/pdf/2611.12122">arXiv 2611.12122</a>.</p>

The last column is each harness's fixed overhead: its own system prompt and the
descriptions of its tools, which it sends before the user has typed a word. Because the
harness re-sends them with every request, on a shared server that overhead is a capacity
cost ([imec](https://aistack.imec-int.com/blog/harness-cost)).

Does the harness also change the results? The evidence is mixed. Across 8 models, 3
harnesses and 4 benchmarks, the Arena team found that success rates rarely differ
significantly between harnesses, while costs differed by up to two to three times
([HarnessTax](https://arxiv.org/abs/2612.05657)). On hard terminal tasks, the same model's
score varied by 13.7 to 18.8 points across harnesses on Terminal-Bench 2.0
([Keyhole](https://keyholesoftware.com/?p=161184)). And Freehand, a minimal open-source
harness from Microsoft Research that gives the model only a shell, its own memory and a
cost meter, beat the first-party harnesses of Codex, Claude Code and Gemini CLI in all 11
settings tested, by 5.1 points on average and at about 45% lower cost, although the
first-party harnesses won again with lower-tier models
([Freehand](https://arxiv.org/abs/2612.02442)). As with models, the advantage claimed for
proprietary products is not a given in practice. Pick two or three harnesses, ship them
pre-configured to the gateway, and measure tokens per resolved task on your own work.

### Keeping agents within bounds

Tools are where the risk lies. The Model Context Protocol (MCP) lets agents read files,
query Git or search a wiki, and these are exactly the tools that can expose sensitive data.
A web page, an email or a document returned by a tool can carry instructions that the
model then follows (*prompt injection*), turning any write or shell access into an
unwanted action; and a model holding both sensitive data and an outbound tool can leak
it. Since the model only proposes and the harness acts, the defences belong in the
harness and the gateway:

- Follow the July 2026 MCP specification for remote servers: OAuth 2.1 with PKCE, resource
  indicators and audience-checked tokens, and no passing of user tokens to upstream
  services ([Maxim](https://www.getmaxim.ai/articles/mcp-authorization-explained/),
  [Descope](https://www.descope.com/blog/post/mcp-server-security-best-practices)).
- Allow read-only tools by default, require approval for writes, and run agents inside
  containers.
- Never combine sensitive-data tools with outbound tools in one session.

All of this assumes that model calls and tool calls actually go through the gateway, from
harnesses the institution has configured. The gateway cannot enforce that on its own: it
only sees the traffic that reaches it, and cannot reliably tell which program sent a
request. Keeping traffic on that path takes several layers, from weakest to strongest:

1. **Client headers: a label, not a lock.** LiteLLM can route or reject requests by
   User-Agent, but the header is client-supplied and any
   caller can spoof it ([LiteLLM](https://docs.litellm.ai/docs/proxy/tag_routing)). Use it
   to label traffic and spot unapproved clients in the logs.
2. **Credentials tied to the approved setup.** Issue gateway keys only through the
   institution's onboarding, which writes them into the pre-configured harness or
   dev-container image, and revoke keys that show up from elsewhere. Keys stay personal, so
   misuse is traceable to a person.
3. **Authenticated tool access.** For the institution's tool servers, control can be more
   stringent: LiteLLM's gateway checks the client ID inside the OAuth token against an
   allowlist and refuses others with HTTP 403
   ([LiteLLM](https://docs.litellm.ai/docs/mcp_client_allowlist)). An unapproved harness may
   still reach a model, but not the institution's data and tools.
4. **Managed harness settings.** On managed machines, the harnesses' own admin controls
   apply: OpenCode, Codex CLI and Cline accept centrally managed settings that can deny
   providers, tool servers or individual tools
   ([Maxim](https://www.getmaxim.ai/articles/open-source-ai-coding-agents/)).
5. **Devices and network.** Software allowlisting on managed devices, and blocking direct
   access to external AI APIs from the institutional network, keep traffic flowing through
   the gateway.

On personal or unmanaged laptops, layers 4 and 5 do not apply, so the policy has to rest on
layers 2 and 3. How harnesses and institutional policy fit together deserves an article
of its own, and we will come back to it.

## What is still hard

- **The frontier gap on the hardest work.** Open models trail most on long agentic and
  research tasks. On AstaBench, a 2,400-problem benchmark spanning literature, code, data
  analysis and discovery, the best open-weight setup scored 11.1% overall against 53.0% for
  a multi-model system ([MuninAI](https://arxiv.org/pdf/2610.23480)). Keep a budgeted path
  to frontier models for that work.
- **Capacity has to be measured.** Model size tells you whether weights fit, not how many
  people a server can support: the KV cache grows with context length and concurrent users,
  and the RTX PRO 6000 cards most providers rent connect over PCIe without NVLink
  ([NVIDIA](https://www.nvidia.com/en-us/products/workstations/professional-desktop-gpus/rtx-pro-6000-family/)),
  which slows models split across many cards.
- **The landscape moves monthly.** Between September and early December 2026 alone,
  decision models appeared as a category, Inkling 2 Small's weights were opened and Qwen4
  shipped ([Digital Applied](https://www.digitalapplied.com/blog/best-open-weight-coding-models-self-host-hardware-match-2026)).
  Pin versions, review the catalogue quarterly, and design so that swapping a model is a
  configuration change.
- **People and governance.** Someone has to own the catalogue, the gateway and the
  rules for tools and agents, and decide how capacity is shared between units.

## About this piece

This article grew out of a review of generative-AI options carried out at the Institute of
Informatics of HES-SO Valais-Wallis, adapted for any organisation facing the same choice. It
complements Nathan Schneider's case for shared, cooperative inference in academia
([An inference cooperative for academic AI](https://nathanschneider.info/2026/06/an-inference-cooperative-for-academic-ai/))
with the practical stack such a service needs. Facts and prices are as of December 2026,
and the vendor benchmark figures are the vendors' own. Prices are in Swiss francs: Exoscale
lists its prices in CHF, and the server price is converted from pounds at the European
Central Bank's reference rates of 17 December 2026 (£1 = CHF 1.11). The monthly cost of
owning assumes a 50% cooling and power overhead and an average draw between 6 and 9 kW.

SIMLab works on language models and agents for industry and research partners. If your
organisation is weighing a similar strategy, we would be glad to compare notes: see
[Work with us](index.html#work-with-us).
