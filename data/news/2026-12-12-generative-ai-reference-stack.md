## Generative AI on your own terms: a reference stack for mid-sized institutions

author:  Francesco Rubbo, Grégory Mermoud
tags:    Language models & agents, Digital sovereignty
summary: Mid-sized organizations no longer need to rely on the offering of frontier labs for their AI needs. Open-weight models and open-source tools are maturing to the point where they provide excellent performance, more predictable costs, and greater independence. This piece describes these.

Frontier labs still lead on the most difficult tasks, but there are plenty of common use
cases that can be supported through a fully open stack: scripting, prototyping, document
and data processing, and even coding to a large extent. Furthermore, the engineering effort
to deploy, operate and maintain such stacks are now well understood and limit the risks.
This article describes the typical stack *we* would run in 2026.

## Why not simply using frontier models?

They are multiple reasons, which might apply differently depending on your institution:

- **Operational continuity.** Access to a commercial model can be removed overnight for
  reasons outside your control. For example, in June 2026, access to two frontier models
  was suspended for almost three weeks to comply with US export controls
  ([Anthropic](https://www.anthropic.com/news/fable-mythos-access)).
- **Data protection.** Personal data, unpublished research and industry-partner material
  often cannot leave the institution, the country, or the continent. In other cases,
  they must be stored in a sovereign platform to avoid being subject to the [Cloud Act](https://en.wikipedia.org/wiki/CLOUD_Act).
- **Cost.** Per-seat subscriptions scale with each user, and agentic workflows require
  ever higher tiers. Instead, a shared infrastructure scale with use.
- **Dependency.** Building on top of a vendor's product introduces a long-term
  dependency that is difficult to break from, similarly to what happened with software
  vendors in the past.

Of course, moving away from the offering of frontier labs has a cost. First, open-weight models
are generally lagging a few months before proprietary ones. On the [Artificial Analysis Intelligence Index](https://artificialanalysis.ai/evaluations/artificial-analysis-intelligence-index)
v5.0.2, the best proprietary model scores 59 and the best open-weight model 47
([Pinggy](https://pinggy.io/blog/best_open_source_self_hosted_llms_for_coding/), November
2026). Our recommendation is therefore not to replace frontier models everywhere, but to
make the open stack the default and keep frontier access as a deliberate, budgeted
exception.

## The stack at a glance

<figure>
  <img src="assets/news/genai-reference-stack.png" alt="Diagram: chat, IDE and terminal clients reach the models only through one institutional gateway (single sign-on, personal keys, priority classes, routing, data checks, usage logs). The gateway sends priority-scheduled requests to vLLM on rented or owned GPUs serving flagship, workhorse, fast coder, decision and embedding models, and overflows non-sensitive work to an external API. Terminal agents' tool calls go through a tool perimeter of approved MCP servers." />
  <figcaption>Reference stack: clients, gateway, tool perimeter, engine, models.</figcaption>
</figure>

In this setup, users have no subscription. Every chat, IDE or terminal tool goes through a single
gateway managed by the organization, which decides where to route the requests and in which order.
The gateway also provides observability into usage patterns and may include protection against
prompt injection and data leakage: only non-sensitive work may overflow to an external API.

## Eight decisions you will need to make

To deploy the stack, you will need to make eight fundamental decisions, which we explore hereafter.
The goal of this post is to help you make the right decision for your organization and use cases.

### 1. Rent GPUs, buy tokens, or run your own hardware

Start by paying per token, and move to rented GPUs once usage is steady enough to keep them
busy. Owning hardware only makes sense where an operations team already runs GPU clusters.

- **Pay per token, sovereign provider.** Swiss providers now serve open models through
  OpenAI-compatible APIs. Infomaniak, for instance, states that queries are neither stored
  nor used for training, and lists Kimi K2.6, Qwen3.8-27B and Apertus v1.5 70B among its
  models ([Infomaniak](https://www.infomaniak.com/en/hosting/llm-api),
  [models](https://www.infomaniak.com/en/hosting/ai-tools/open-source-models)). There is no
  fixed cost, so it is the right way to learn what your users actually do.
- **Rented GPUs.** Exoscale offers RTX PRO 6000 Blackwell instances (96 GB, 1 to 8 GPUs) in
  Zurich ([Exoscale](https://changelog.exoscale.com/gpu-nvidia-rtx-pro-6000-now-available-a40-gpu3-price-reduction/))
  at about $2 per GPU-hour on demand
  ([getdeploying](https://getdeploying.com/exoscale-vs-lambda-labs)). An 8-GPU node
  therefore costs about $11,700 a month before discounts, regardless of use.
- **Owned hardware.** Lowest cost per token at high load, but hardware renewal every few
  years and the operating effort usually outweigh it for a mid-sized institution.

Because both options sit behind the same gateway (decision 4), moving from one to the other
is invisible to users.

### 2. A small model catalogue, not "the best model"

Offer four to six models, each chosen for a job, and review the list every quarter. A single
"most powerful" model is either too large to serve affordably or too weak for half the
tasks.

| Role | Candidates (December 2026) | Fits on | Licence |
| --- | --- | --- | --- |
| Agentic coding (flagship) | [GLM-5.3](https://agentpedia.codes/blog/qwen-vs-deepseek-vs-kimi-vs-glm-vs-minimax-agents-2026), [DeepSeek V4.1 Flash](https://agentpedia.codes/blog/qwen-vs-deepseek-vs-kimi-vs-glm-vs-minimax-agents-2026), [Inkling 2 Small](https://alphasignal.ai/news/thinking-machines-opens-inkling-2-small-s-594b-weights-to-developers) | One node, 4 to 8 × 96 GB | Custom, MIT, Apache 2.0 |
| General workhorse | [Qwen3.8-27B](https://www.thundercompute.com/blog/best-open-source-llms), [Gemma 4 31B](https://opensource.googleblog.com/2026/03/gemma-4-expanding-the-gemmaverse-with-apache-20.html), [gpt-oss-120b](https://agentpedia.codes/blog/qwen-vs-deepseek-vs-kimi-vs-glm-vs-minimax-agents-2026) | One GPU | Apache 2.0 |
| Fast coding | [Qwen3-Coder-Next](https://www.digitalapplied.com/blog/best-open-weight-coding-models-self-host-hardware-match-2026) | One GPU at 4-bit | Apache 2.0 |
| Multilingual, fully open | [Apertus](https://en.wikipedia.org/wiki/Apertus_(LLM)) (Swiss AI Initiative) | One or two GPUs | Apache 2.0 |
| Decision model | [Clef-flash or Clef](https://github.com/acoyfellow/clef-lab) (decision 5) | One GPU | Apache 2.0 |
| Embeddings | One model for retrieval | Small | Varies |

Three aspects matter more than leaderboards:

- **Licence.** Several flagship models carry custom licences with revenue thresholds or
  attribution conditions
  ([Thunder Compute](https://www.thundercompute.com/blog/best-open-source-llms)).
- **Tool calling.** Some models need their own chat template or encoder, and a generic
  template quietly breaks the tool calls that coding agents depend on
  ([Agentpedia](https://agentpedia.codes/blog/qwen-vs-deepseek-vs-kimi-vs-glm-vs-minimax-agents-2026)).
- **Origin.** Most top open models come from Chinese labs. Running the weights yourself
  removes the data-flow question, but many institutions will still want a US or European
  flagship option; Inkling 2 Small and Gemma 4, both Apache 2.0, now provide one.

### 3. Two engines worth considering

Serve the catalogue with [vLLM](https://docs.vllm.ai/en/latest/serving/integrations/claude_code/),
and benchmark [SGLang](https://dev.to/jaipalsingh/vllm-vs-sglang-vs-lmdeploy-fastest-llm-inference-engine-in-2026-5h04)
against it on your own traffic. vLLM has the broadest model support, speaks both the OpenAI
and Anthropic APIs, schedules requests by priority, and serves many LoRA adapters on one
base model ([vLLM](https://vllm.ai/blog/2026-02-26-multi-lora)). SGLang's prefix cache suits
multi-turn agent traffic. Laptop runtimes such as llama.cpp and Ollama are excellent options
for individual offline use, but not suitable for a shared service.

### 4. One gateway in front of everything

Put a single gateway such as [LiteLLM](https://docs.litellm.ai/docs/simple_proxy/) between
every tool and every model, self-hosted or external. The gateway:

- signs users in through the institutional identity provider, so nobody holds a provider
  API key;
- issues personal, revocable keys with allowed models, rate limits and budgets;
- routes each request to the right model, and overflows to an external API only for
  non-sensitive data;
- logs usage, which is also how you measure how much the institution relies on generative
  AI.

### 5. Decision models as the gateway's brain

A new class of model, decision or "System One" models, returns a probability for each
allowed answer to typed questions in a single forward pass, instead of generating text. The
category opened with TypeSafe AI's commercial Jev in September 2026, and Cloudflare's
open-weight Clef (27B) and Clef-flash (9B) followed under Apache 2.0
([Better Stack](https://betterstack.com/community/guides/ai/jev-vs-clef-decision-model/),
[clef-lab](https://github.com/acoyfellow/clef-lab)).

They can provide the gateway with routing capabilities: choosing which model should answer
a request, deciding whether a prompt contains personal data before it may leave the
institution, and flagging agents that might be stuck in a loop.

### 6. Harnesses chosen for safety and efficiency

The harness is the program around the model: it holds the conversation, calls tools, edits
files and asks for approval. Most open harnesses accept any provider, so the choice comes
down to how they contain risk and how many tokens they spend.

<figure>
  <img src="assets/news/harness.svg" alt="Diagram: the user sends a request to the harness. The harness sends a prompt and the list of available tools to the language model, which only returns text or a request to use a tool. The harness runs that tool call against data, code execution, the command line or search, gets the result back, and finally answers the user." />
  <figcaption>The model does not act on its own: it only produces text, including requests to use a tool. The harness decides whether to act on them, runs the tools and feeds the results back. Adapted from a slide by Grégory Mermoud.</figcaption>
</figure>

| Harness | Licence | Permissions | OS sandbox | Fixed prompt + tools |
| --- | --- | --- | --- | --- |
| [OpenCode](https://contenox.com/compare/ai-coding-harness-comparison/) | MIT | Allow / ask / deny per action | None; use a container | ~7,000 tokens |
| [Pi](https://flaviocopes.com/pi/) | MIT | None by default | None; use a container | Under 1,000 tokens |
| [Codex CLI](https://contenox.com/compare/ai-coding-harness-comparison/) | Apache 2.0 | Sandbox plus approval policy | macOS, Linux, Windows | ~11,400 tokens |
| [Cline](https://contenox.com/compare/ai-coding-harness-comparison/), [Kilo Code](https://contenox.com/compare/ai-coding-harness-comparison/) | Apache 2.0, MIT | Ask by default | None / macOS, Linux | Not measured |
| [Claude Code](https://code.claude.com/docs/en/features-overview) | Proprietary | Allow / ask / deny | macOS, Linux, WSL2 | ~13,000–33,000 tokens |

<p class="note">Overheads from <a href="https://composio.dev/content/pi-vs-opencode">Composio</a>,
<a href="https://www.tensorlake.ai/blog/best-ai-coding-agents-2026">Tensorlake</a> and
<a href="https://arxiv.org/pdf/2611.12122">arXiv 2611.12122</a>.</p>

On a shared server, that overhead is a capacity cost: every request re-sends the system
prompt and tool schemas ([imec](https://aistack.imec-int.com/blog/harness-cost)). Across 21
model–harness pairs, harness choice barely changed success rates but changed cost up to
fivefold ([Arena](https://arena.ai/blog/coding-agents-harness-tax/)). On hard terminal tasks
the harness matters more: the same model's score varied by 13.7 to 18.8 points across
harnesses on Terminal-Bench 2.0 ([Keyhole](https://keyholesoftware.com/?p=161184)). Pick two
or three harnesses, ship them pre-configured to the gateway, and measure tokens per resolved
task on your own work.

**Enforcing the approved set.** A gateway cannot reliably tell which program sent a
request, so limiting harnesses takes several layers, from weakest to strongest:

1. **Client headers: a label, not a lock.** LiteLLM can route or reject requests by
   User-Agent, but the header is client-supplied and any
   caller can spoof it ([LiteLLM](https://docs.litellm.ai/docs/proxy/tag_routing)). Use it
   to label traffic and spot unapproved clients in the logs.
2. **Credentials tied to the approved setup.** Issue gateway keys only through the
   institution's onboarding, which writes them into the pre-configured harness or
   dev-container image, and revoke keys that show up from elsewhere. Keys stay personal, so
   misuse is traceable to a person.
3. **Authenticated tool access.** For the servers that connect agents to the institution's
   tools and data (MCP servers, introduced in decision 7), control can be more stringent:
   LiteLLM's gateway checks the client ID inside the OAuth token against an allowlist and
   refuses others with HTTP 403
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
layers 2 and 3.

### 7. A perimeter for tools and agents

The Model Context Protocol (MCP) lets agents read files, query Git or search a wiki. These
are typically the tools that could potentially expose sensitive data or vulnerabilities.
Prompt injection through a tool's output can turn any write or shell access into an action,
and a model holding both sensitive data and an outbound tool can leak it.

- Follow the July 2026 MCP specification for remote servers: OAuth 2.1 with PKCE, resource
  indicators and audience-checked tokens, and no passing of user tokens to upstream
  services ([Maxim](https://www.getmaxim.ai/articles/mcp-authorization-explained/),
  [Descope](https://www.descope.com/blog/post/mcp-server-security-best-practices)).
- Allow read-only tools by default, require approval for writes, and run agents inside
  containers.
- Never combine sensitive-data tools with outbound tools in one session.

### 8. Quotas by priority, not by token

With rented GPUs, unused capacity saves nothing, so selling it by the token makes little
sense. Share it by priority class instead:

- **Interactive** (chat, IDE help): a guaranteed share for everyone.
- **Projects**: reserved capacity for registered research or teaching projects, reviewed
  each semester.
- **Agents**: best effort on whatever is free, with a hard cap on parallel requests per
  user.
- **Batch**: queued for nights and weekends.

The gateway reserves capacity per priority level
([LiteLLM](https://docs.litellm.ai/release_notes/v1.77.3-stable/v1-77-3)), and vLLM started
with `--scheduling-policy priority` lets interactive requests overtake queued agent work
([NVIDIA Dynamo docs](https://docs.nvidia.com/dynamo/latest/agents/priority-scheduling)).
Token budgets remain useful for traffic sent to paid external APIs.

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
  perimeter rules, and decide how capacity is shared between units.

## About this piece

This article grew out of a review of generative-AI options carried out at the Institute of
Informatics of HES-SO Valais-Wallis, adapted for any organisation facing the same choice. It
complements Nathan Schneider's case for shared, cooperative inference in academia
([An inference cooperative for academic AI](https://nathanschneider.info/2026/06/an-inference-cooperative-for-academic-ai/))
with the practical stack such a service needs. Facts and prices are as of 12 December 2026,
and the vendor benchmark figures are the vendors' own.

SIMLab works on language models and agents for industry and research partners. If your
organisation is weighing a similar strategy, we would be glad to compare notes: see
[Work with us](index.html#work-with-us).
