# Anthropic Messages 协议全流程拆解：从 0 到一次工具调用完成

本文用一个完整的例子，把 Tau 与 Anthropic Messages API 之间的 **每一个 HTTP 请求、每一条 SSE 事件** 按时间顺序展开，并逐字段解释协议含义，以及 Tau 在 `src/tau_ai/anthropic.py` 中是如何处理它们的。

> 阅读约定
>
> - 代码块标为 `jsonc` 的地方，`//` 注释 **只是讲解用的**，真实的 JSON 里不能有注释。
> - 示例中的 id、签名、token 数都是示意值，真实值以服务端返回为准。
> - 示例开启了 adaptive thinking，这样能完整看到 `thinking` 块在工具循环中如何回传；不开 thinking 时，去掉相关块即可，其余流程完全相同。
>
> 源码解析：[anthropic-py-source-walkthrough.md](anthropic-py-source-walkthrough.md) 详细讲解 `src/tau_ai/anthropic.py` 的结构、`credential_resolver` 初始化、请求构造与 SSE 解析。
>
> 想看真实抓包？[anthropic-image-trace.md](anthropic-image-trace.md) 用 Ark 的 Anthropic 兼容接口和 `glm-5.3-flash`，逐步展示了一次"读取图片 → 描述内容"的完整交互；原始逐行数据见 [anthropic-image-trace-raw.md](anthropic-image-trace-raw.md)。
>
> 另有一次 `deepseek-v4.1-flash-economy` 的对照抓包，见 [anthropic-image-trace.md](anthropic-image-trace.md) 第 10 节，原始数据见 [anthropic-image-trace-deepseek-raw.md](anthropic-image-trace-deepseek-raw.md)。

---

## 0. 场景与全局时序

**场景**：用户在 Tau 里输入「帮我看看 `README.md` 的第一行是什么」。模型需要调用一次 `read` 工具，拿到文件内容后再回答。

整个过程只有 **两次** HTTP 请求：

```text
 Tau (客户端)                                         Anthropic API
     │                                                      │
     │ ① POST /v1/messages   (system + tools + user 消息)    │
     │ ───────────────────────────────────────────────────▶ │
     │                                                      │
     │ ② SSE 流：thinking → text → tool_use                  │
     │    stop_reason = "tool_use"                          │
     │ ◀─────────────────────────────────────────────────── │
     │                                                      │
     │ ③ 本地执行 read(path="README.md")                    │
     │    （API 完全不参与，工具永远在客户端执行）           │
     │                                                      │
     │ ④ POST /v1/messages   (完整历史 + tool_result)        │
     │ ───────────────────────────────────────────────────▶ │
     │                                                      │
     │ ⑤ SSE 流：thinking → text                             │
     │    stop_reason = "end_turn"                          │
     │ ◀─────────────────────────────────────────────────── │
     │                                                      │
     │ ⑥ 循环结束，向 UI 发出最终消息                        │
```

需要先记住三个核心事实：

1. **API 是无状态的**。服务端不记得上一次请求，所以第二次请求必须把完整历史（包括模型上一轮的输出）全部重新发一遍。
2. **工具在客户端执行**。模型只"提议"调用（`tool_use` 块），真正执行的是 Tau；执行结果以 `tool_result` 块放进下一条 `user` 消息里送回去。
3. **循环由 `stop_reason` 驱动**。`"tool_use"` 表示"我要用工具，请执行后再叫我"；`"end_turn"` 表示"我说完了"。

---

## 1. 连接准备：端点与请求头

```http
POST https://api.anthropic.com/v1/messages
anthropic-version: 2023-06-01
content-type: application/json
x-api-key: sk-ant-...
```


| 头                          | 含义                                                                                                                    |
| ----------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `anthropic-version`         | 协议版本号。决定请求/响应的 JSON 形状。Tau 固定为 `2023-06-01`（见 `ANTHROPIC_VERSION`）。                              |
| `content-type`              | 请求体是 JSON。                                                                                                         |
| `x-api-key`                 | API Key 鉴权。                                                                                                          |
| `Authorization: Bearer ...` | 另一种鉴权方式：OAuth token 或某些网关（如 GitHub Copilot）使用。Tau 由 `config.bearer_auth` 决定用哪一种，**二选一**。 |
| `anthropic-beta`            | （可选）开启 beta 功能，逗号分隔。本例不需要。                                                                          |

对应代码（`AnthropicProvider._stream_provider_events`）：

```python
headers = {
    "anthropic-version": ANTHROPIC_VERSION,
    "content-type": "application/json",
    **(dict(self._config.headers or {})),   # 用户自定义头
    **auth_headers,                         # credential_resolver 返回的头（OAuth 等）
}
if self._config.bearer_auth:
    headers.setdefault("Authorization", f"Bearer {api_key}")
else:
    headers["x-api-key"] = api_key
url = f"{base_url.rstrip('/')}/messages"     # base_url 已包含 /v1
```

---

## 2. 第一次请求：把问题和工具交给模型

### 2.1 完整请求体

```jsonc
{
  // ── 顶层参数 ─────────────────────────────────────────────
  "model": "claude-opus-5-5",       // 要使用的模型 id
  "max_tokens": 4096,               // 本次"输出"的硬上限（含 thinking）。到达上限时 stop_reason = "max_tokens"
  "stream": true,                   // 使用 SSE 流式返回。Tau 永远是 true

  // ── system：系统提示词 ────────────────────────────────────
  // 可以是字符串，也可以是 text 块数组。
  // Tau 在开启缓存时使用数组形式，这样才能在最后一块上挂 cache_control。
  "system": [
    {
      "type": "text",
      "text": "You are an expert coding assistant operating inside tau...",
      "cache_control": { "type": "ephemeral" }   // 缓存断点 #1：缓存 tools + system 前缀
    }
  ],

  // ── messages：对话历史 ────────────────────────────────────
  // 必须以 user 开头；role 只有 user / assistant（部分新模型支持中途 system）。
  "messages": [
    {
      "role": "user",
      // content 可以是纯字符串；但因为这里要挂缓存断点，Tau 会把它改写成 text 块数组
      "content": [
        {
          "type": "text",
          "text": "帮我看看 README.md 的第一行是什么",
          "cache_control": { "type": "ephemeral" }   // 缓存断点 #2：本次请求的尾部
        }
      ]
    }
  ],

  // ── thinking：推理配置 ────────────────────────────────────
  // adaptive = 由模型自己决定想多久；display=summarized 表示返回可读的推理摘要
  "thinking": { "type": "adaptive", "display": "summarized" },
  "output_config": { "effort": "high" },     // 推理/输出的投入程度：low | medium | high | xhigh | max

  // ── tools：可用工具列表 ───────────────────────────────────
  "tools": [
    {
      "name": "read",                          // 工具名，模型在 tool_use 中引用它
      "description": "Read the contents of a file. Supports text files and images ...",
      "input_schema": {                        // JSON Schema，描述参数结构
        "type": "object",
        "properties": {
          "path":   { "type": "string",  "description": "Path to the file to read" },
          "offset": { "type": "integer", "description": "Line number to start reading from" },
          "limit":  { "type": "integer", "description": "Maximum number of lines to read" }
        },
        "required": ["path"]
      }
    },
    // ... bash / edit / write 等其他工具 ...
    {
      "name": "write",
      "description": "...",
      "input_schema": { "...": "..." },
      "cache_control": { "type": "ephemeral" } // 缓存断点 #3：挂在最后一个工具上
    }
  ]
}
```

### 2.2 字段讲解

**`max_tokens` 与 thinking**

- `max_tokens` 限制的是"模型输出"的 token 总数，thinking 也算在内。
- Tau 默认 `DEFAULT_MAX_TOKENS = 4096`。旧式 `budget_tokens` 模式下，Tau 会保证 `max_tokens >= budget_tokens + 1024`，否则 API 会因为预算大于上限而拒绝。

**`thinking` 的三种模式（Tau 的 `thinking_mode`）**


| Tau 配置                                   | 发出的字段                                                                                    | 说明                         |
| -------------------------------------------- | ----------------------------------------------------------------------------------------------- | ------------------------------ |
| `adaptive` + `thinking_effort`             | `"thinking": {"type": "adaptive", "display": "summarized"}``"output_config": {"effort": ...}` | 新模型推荐方式               |
| `budget`（默认）+ `thinking_budget_tokens` | `"thinking": {"type": "enabled", "budget_tokens": N}`                                         | 老模型方式；新模型会返回 400 |
| `disabled`                                 | `"thinking": {"type": "disabled"}`                                                            | 关闭推理（部分新模型不允许） |
| 都没配置                                   | 不发 `thinking`                                                                               | 使用模型默认行为             |

**`tools` 的结构**

一个工具只有三个必需字段：`name`、`description`、`input_schema`。模型完全依赖 `description` 和 schema 里的描述来决定何时、如何调用，所以描述写得好坏直接影响工具使用质量。

**`cache_control`（提示词缓存）**

`cache_control` 是 Anthropic 提示词缓存的断点标记：它告诉服务端"从请求开头到这一个内容块为止的前缀，可以缓存下来供后续请求复用"。这是长会话里最值得理解的字段之一，下面单独展开。

### 2.3 深入理解 `cache_control`：提示词缓存

#### 2.3.1 它有什么用

Anthropic Messages API 是 **无状态** 的。每一轮工具循环，Tau 都要重新发送：

- 全部工具定义（`tools`）；
- 完整 system prompt；
- 到目前为止的全部对话历史（包括上一轮 assistant 的 thinking / text / tool_use，以及工具结果）。

coding agent 的这三部分很容易达到几万 token。没有缓存时，这些 token 每一轮都要重新传输、重新 prefill、重新计费。`cache_control` 让服务端把已经算过的前缀 KV cache 存下来：

| 收益 | 说明 |
| --- | --- |
| 省钱 | 缓存读取约按基础输入价的 1/10 计费；写入另按 1.25x（5 分钟）或 2x（1 小时）计费 |
| 提速 | 命中缓存后跳过前缀的 prefill，长上下文的首 token 延迟明显降低 |
| 稳定 | 同一会话里 tools / system 不变，天然适合前缀缓存 |

要强调：**缓存的是输入前缀，不是模型输出**。输出 token、thinking token 仍然按正常价格计费，缓存不会让长回答变便宜。

#### 2.3.2 前缀匹配：什么时候命中，什么时候失效

Anthropic 会把一次请求按固定顺序渲染成一条 token 序列：

```text
tools → system → messages[0] → messages[1] → ...
```

`cache_control` 挂在某个块上，含义是 **"缓存到此处为止（包含这个块）"**，不是"只缓存这一个块"。所以：

- 挂在最后一个 tool 上 → 缓存全部 tools；
- 挂在 system 最后一块上 → 缓存 tools + system；
- 挂在某条 user 消息的最后一块上 → 缓存 tools + system + 到这里为止的全部消息。

命中要求 **断点之前的 token 序列逐字节一致**。以下变化都会让缓存从变化点开始失效：

- 工具增删、改描述、改 schema、调整顺序；
- system prompt 改字，或混入时间戳、随机 ID、当前目录等动态内容；
- 编辑、删除、压缩、重排更早的历史消息；
- 图片内容变化（图片也参与前缀）；
- 切换模型或 provider（缓存不跨模型/账号移植）；
- 超过 TTL。

反过来，**断点之后追加的新内容不会让旧缓存失效**。这正是多轮对话能持续命中的原因：旧前缀不动，新回合只在后面追加。

#### 2.3.3 TTL 与价格

| 写法 | TTL | 写入成本 | 读取成本 | Tau 何时使用 |
| --- | --- | --- | --- | --- |
| `{"type": "ephemeral"}` | 5 分钟（每次命中会刷新） | 基础输入价 ×1.25 | ×0.1 | API Key |
| `{"type": "ephemeral", "ttl": "1h"}` | 1 小时 | ×2 | ×0.1 | OAuth 订阅（不按 token 计费） |

注意：

- 目前 `type` 只有 `ephemeral` 一种；`ttl` 可选 `"1h"`，不写就是默认 5 分钟。
- 存在 **最小可缓存长度**（常见为 1024 token，部分小模型为 2048 token）。前缀太短时请求照常成功，但不会产生缓存，`cache_creation_input_tokens` 会是 0。
- 缓存写入不是免费的。只有同一前缀至少再读一次，缓存才开始划算；agent loop 会反复复用同一 tools/system 前缀，所以收益通常很大。
- 具体倍率、最小长度和支持的模型以 Anthropic 官方文档/价格页为准；通过网关时还可能完全不同。

#### 2.3.4 断点预算：为什么最多 4 个，Tau 怎么分配

Anthropic 限制每个请求 **最多 4 个 `cache_control` 断点**。Tau 把这 4 个花在收益最高的位置：

| 位置 | 数量 | 挂在哪 | 覆盖的前缀 |
| --- | --- | --- | --- |
| tools | 1 | 最后一个 tool 定义对象的顶层 `cache_control` | 全部工具 schema |
| system | 1 | 最后一个 system `text` 块 | tools + system |
| messages | 2 | 本次请求最后一条 user 消息的最后一个可缓存块；上一次请求结尾的 user 消息 | 截至该处的完整历史 |

几个容易疑惑的点：

- **tools 和 system 的断点有重叠，为什么都要？** system 断点覆盖 tools + system；但如果某次 system 变了、tools 没变，tools 断点仍能单独命中。两者不是简单重复。
- **为什么 messages 要两个断点？** Anthropic 从一个断点向前最多只回看约 20 个块。一次包含 N 个工具调用的回合会追加约 `2N + 2` 个块；并行工具很多时，只标记当前尾部可能"回看"不到上一次写入的缓存。Tau 在上一次请求的结尾再标一个断点，相当于多开一个回看窗口。
- **断点标记本身不单独计费**，费用只体现在缓存写入/读取的 token 上。
- Tau 不保证一定发满 4 个断点：没有 tools、没有 system、尾部块不可缓存时，会少发几个。

对应代码：`_apply_message_cache_breakpoints`、`_previous_request_boundary`、`_mark_cache_breakpoint`。

#### 2.3.5 能挂在哪里，Tau 做了哪些防护

- 对 `tools`：`cache_control` 是 **tool 对象自己的顶层字段**，不是放进 `input_schema`。
- 对 `system`：字符串形式无法挂断点，所以开启缓存时 Tau 会把 system 改写成 `text` 块数组，只给最后一块挂标记。OAuth 的身份提示块不会单独挂，否则会浪费一个断点。
- 对 `messages`：Tau 只给 **user 消息的最后一个块** 挂断点，允许的块类型是 `text`、`image`、`tool_result`（`CACHEABLE_BLOCK_TYPES`）。
- 空 `text` 块会被 API 直接拒绝；空 `tool_result` 也可能触发同样问题，Tau 会一并跳过。
- 如果消息内容原本是纯字符串，Tau 会先改写成 `[{"type": "text", ...}]`，再挂 `cache_control`。

#### 2.3.6 从 usage 看缓存是否生效

| 字段 | 含义 | 计费 |
| --- | --- | --- |
| `input_tokens` | 本次未命中缓存的输入 token | 1x |
| `cache_creation_input_tokens` | 本次写入缓存的 token | 1.25x / 2x |
| `cache_read_input_tokens` | 本次从缓存读取的 token | 0.1x |
| `output_tokens` | 输出 token（含 thinking） | 正常输出价 |

总输入 = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`。

典型模式：

- 第一次请求：`cache_creation_input_tokens > 0`，`cache_read_input_tokens = 0`；
- 第二次请求：`cache_read_input_tokens` 应该明显大于 0，只有新增内容进入 `cache_creation_input_tokens`。

如果第二次 `cache_read_input_tokens` 仍然是 0，优先排查：

1. tools 顺序/描述/schema 是否每次都在变；
2. system 里是否混入了时间、随机值、动态路径；
3. 历史消息是否被编辑或重排；
4. 是否切换了模型/provider；
5. 前缀是否低于最小可缓存长度；
6. 网关是否只是"接受字段"但并没有真正实现缓存（用量会一直为 0）。

#### 2.3.7 Tau 的配置入口

Tau 不会让用户手写 `cache_control`，而是根据认证方式和模型兼容性自动决定：

| 条件 | 结果 |
| --- | --- |
| Anthropic API Key | 默认 5 分钟 TTL |
| Anthropic OAuth 订阅 | 默认 1 小时 TTL（订阅不按 token 计费） |
| `compat.supportsLongCacheRetention = false` | 把 1 小时压回 5 分钟 |
| `compat.supportsCacheControl = false` | 完全不发 `cache_control`，请求与未开启缓存时一致 |
| `compat.supportsCacheControlOnTools = false` | 只去掉 tools 断点，保留 system/messages 断点 |

`cache_control` 默认只对官方 Anthropic 端点开启；通过 Anthropic 兼容网关访问时，需要显式在 provider/model 的 `compat` 里声明支持。策略解析在 `src/tau_coding/provider_config.py` 的 `anthropic_cache_settings`，断点构造在 `src/tau_ai/anthropic.py` 的 `_cache_control`、`_anthropic_system`、`_apply_message_cache_breakpoints`、`_anthropic_tool`。

---

## 3. 第一次响应：SSE 事件流逐条解析

请求发出后，服务端返回 `HTTP 200` 和 `content-type: text/event-stream`，然后一条一条地推送事件。SSE 的线上格式是：

```text
event: <事件名>
data: <一行 JSON>
                       ← 空行表示一个事件结束
```

`data` 里的 JSON 自带 `"type"` 字段，和 `event:` 行的事件名相同，所以 **Tau 只解析 `data:` 行**（`_parse_sse_line`），根据 `chunk["type"]` 分发。

### 3.1 完整原始事件流

下面是第一次请求的完整原始流（为了可读性，长内容做了截断）：

```text
event: message_start
data: {"type":"message_start","message":{"id":"msg_01AbC...","type":"message","role":"assistant","model":"claude-opus-5-5","content":[],"stop_reason":null,"stop_sequence":null,"usage":{"input_tokens":12,"cache_creation_input_tokens":3180,"cache_read_input_tokens":0,"output_tokens":1}}}

event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"","signature":""}}

event: ping
data: {"type":"ping"}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"用户想知道 README.md 的第一行，"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"我应该用 read 工具读取，limit=1 即可。"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"EqQBCkYIBxgCKkB...Zg=="}}

event: content_block_stop
data: {"type":"content_block_stop","index":0}

event: content_block_start
data: {"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"我来读取一下这个文件。"}}

event: content_block_stop
data: {"type":"content_block_stop","index":1}

event: content_block_start
data: {"type":"content_block_start","index":2,"content_block":{"type":"tool_use","id":"toolu_01XyZ...","name":"read","input":{}}}

event: content_block_delta
data: {"type":"content_block_delta","index":2,"delta":{"type":"input_json_delta","partial_json":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":2,"delta":{"type":"input_json_delta","partial_json":"{\"path\": \"READ"}}

event: content_block_delta
data: {"type":"content_block_delta","index":2,"delta":{"type":"input_json_delta","partial_json":"ME.md\", \"limit\": 1}"}}

event: content_block_stop
data: {"type":"content_block_stop","index":2}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"tool_use","stop_sequence":null},"usage":{"output_tokens":96}}

event: message_stop
data: {"type":"message_stop"}
```

### 3.2 事件结构总览

一次流式响应的事件 **嵌套结构** 固定如下：

```text
message_start                       ← 1 次：消息开始，携带初始 usage
├── content_block_start  (index 0)  ← 每个内容块：开始
│   ├── content_block_delta × N     ←            增量
│   └── content_block_stop          ←            结束
├── content_block_start  (index 1)
│   └── ...
├── ...                             ← （中间可能夹杂 ping 心跳）
message_delta                       ← 1 次：stop_reason + 最终 output usage
message_stop                        ← 1 次：流结束
```

`index` 是内容块在最终 `content` 数组中的下标，**所有 delta 都靠 `index` 归属到对应的块**。

### 3.3 逐事件讲解

#### ① `message_start` —— 消息骨架

```jsonc
{
  "type": "message_start",
  "message": {
    "id": "msg_01AbC...",          // 本条回复的唯一 id（排查问题时有用）
    "type": "message",
    "role": "assistant",           // 回复永远是 assistant
    "model": "claude-opus-5-5",
    "content": [],                 // 此刻还是空的，内容通过后续 delta 填充
    "stop_reason": null,           // 还不知道为什么停，要等 message_delta
    "usage": {
      "input_tokens": 12,                  // 未命中缓存、也未写入缓存的输入 token
      "cache_creation_input_tokens": 3180, // 本次写入缓存的 token（首次请求：tools+system 被写入）
      "cache_read_input_tokens": 0,        // 从缓存读取的 token（首次为 0）
      "output_tokens": 1                   // 占位值，最终值在 message_delta 里
    }
  }
}
```

> 注意：Anthropic 的 `input_tokens` **不包含** 缓存读写的部分。总输入 = `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`。

**Tau 处理**：`_usage_from_message_start` 把它转成 `Usage(input, output, cache_read, cache_write, cache_write_1h)`。

#### ② `content_block_start` (index 0, `thinking`)

模型开始推理。块类型为 `thinking`，`thinking` 文本和 `signature` 都先给空串。

**Tau 处理**：不需要做事；thinking 内容靠后续 delta 累积。

#### ③ `ping` —— 心跳

用于保持连接不被中间代理断开，**没有任何业务含义**，直接忽略。Tau 的分发逻辑里没有 `ping` 分支，自然被跳过。

#### ④ `thinking_delta` × N —— 推理文本增量

```jsonc
{"type": "content_block_delta", "index": 0,
 "delta": {"type": "thinking_delta", "thinking": "用户想知道 README.md 的第一行，"}}
```

把所有 `thinking` 片段按顺序拼起来，就是完整的推理摘要。

**Tau 处理**：追加到 `thinking_parts`，并实时发出 `ProviderThinkingDeltaEvent`，UI 可以边收边显示。

#### ⑤ `signature_delta` —— 推理签名

```jsonc
{"type": "content_block_delta", "index": 0,
 "delta": {"type": "signature_delta", "signature": "EqQBCkYIBxgCKkB...Zg=="}}
```

这是服务端对这段 thinking 的 **不透明加密签名**。它是协议里最容易出错的一环：

- 客户端 **不能解析、不能修改** 它；
- 在工具循环的下一次请求中，必须把 `thinking` 块连同 `signature` **原样回传**，否则服务端无法校验推理的连续性，会报错或丢弃推理；
- 签名只对产生它的 provider / 模型有意义。

**Tau 处理**：拼接到 `thinking_signature`，最终存进 `ThinkingContent.thinking_signature`。

#### ⑥ `content_block_stop` (index 0)

thinking 块结束。**Tau 不依赖这个事件**，因为它是在整条流结束后统一组装消息的。

#### ⑦ index 1：`text` 块

```jsonc
{"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}}
{"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "我来读取一下这个文件。"}}
{"type": "content_block_stop",  "index": 1}
```

这是模型在调用工具前说的"开场白"，是普通可见文本。模型也可能完全不输出这一块，直接调用工具。

**Tau 处理**：`text_delta` 追加到 `content_parts`，并发出 `ProviderTextDeltaEvent`。

#### ⑧ index 2：`tool_use` 块 —— 工具调用请求（本文重点）

```jsonc
// 1) 块开始：此时就已经知道工具 id 和工具名
{"type": "content_block_start", "index": 2,
 "content_block": {
   "type": "tool_use",
   "id": "toolu_01XyZ...",   // 本次调用的唯一 id，之后的 tool_result 必须引用它
   "name": "read",           // 要调用的工具名，对应请求 tools[].name
   "input": {}               // 流式模式下这里永远是空对象，真正的参数在后面的 delta 里
 }}

// 2) 参数以"JSON 字符串片段"的形式分多次到达
{"type": "content_block_delta", "index": 2, "delta": {"type": "input_json_delta", "partial_json": ""}}
{"type": "content_block_delta", "index": 2, "delta": {"type": "input_json_delta", "partial_json": "{\"path\": \"READ"}}
{"type": "content_block_delta", "index": 2, "delta": {"type": "input_json_delta", "partial_json": "ME.md\", \"limit\": 1}"}}

// 3) 块结束
{"type": "content_block_stop", "index": 2}
```

关键点：

- `partial_json` 是 **原始 JSON 文本的碎片**，切分位置是任意的（可能切在字符串中间，如上面的 `"READ` + `ME.md"`）。单个碎片一般不是合法 JSON。
- 正确做法：把同一 `index` 的所有碎片 **按顺序拼接**，等块结束后再整体 `json.loads`。
- 拼接结果：`{"path": "README.md", "limit": 1}`。
- 一次回复中可以有 **多个** `tool_use` 块（并行工具调用），它们靠不同的 `index` 区分，所以必须按 `index` 分别累积。

**Tau 处理**：

```python
elif event_type == "content_block_start":
    if block.get("type") == "tool_use":
        builder = tool_builders.setdefault(index, _AnthropicToolBuilder())
        builder.id = block.get("id")        # toolu_01XyZ...
        builder.name = block.get("name")    # read
elif delta_type == "input_json_delta":
    builder = tool_builders.setdefault(index, _AnthropicToolBuilder())
    builder.arguments_parts.append(delta.get("partial_json"))
```

流结束后 `_AnthropicToolBuilder.build()` 把碎片拼起来解析成 `ToolCall(id, name, arguments)`。如果拼出来的 JSON 不合法（例如被 `max_tokens` 截断），Tau 不会崩溃，而是保存为 `{"_raw_arguments": "<原文>"}`，交给后续的参数校验报错。

#### ⑨ `message_delta` —— 停止原因与最终用量

```jsonc
{
  "type": "message_delta",
  "delta": {
    "stop_reason": "tool_use",   // ★ 最关键的字段：模型因为要调用工具而停下
    "stop_sequence": null
  },
  "usage": {
    "output_tokens": 96          // 累计输出 token（包含 thinking），这是最终值
  }
}
```

**Tau 处理**：记录 `finish_reason`；`_apply_message_delta_usage` 用这里出现的非空字段覆盖 `Usage`。

#### ⑩ `message_stop` —— 流结束

之后连接关闭。Tau 不专门处理它，`aiter_lines()` 迭代结束就进入收尾逻辑。

### 3.4 Tau 把这条流组装成什么

流结束后，Tau 依次发出：

1. 每个工具调用一个 `ProviderToolCallEvent`；
2. 一个 `ProviderResponseEndEvent`，携带组装好的 `AssistantMessage`：

```python
AssistantMessage(
    content=[
        ThinkingContent(thinking="用户想知道 README.md 的第一行，我应该用 read 工具读取，limit=1 即可。",
                        thinking_signature="EqQBCkYIBxgCKkB...Zg=="),   # 总是插在最前面
        TextContent(text="我来读取一下这个文件。"),
        ToolCall(id="toolu_01XyZ...", name="read",
                 arguments={"path": "README.md", "limit": 1}),
    ],
    usage=Usage(input=12, output=96, cache_read=0, cache_write=3180, ...),
)
# finish_reason = "tool_use"
```

这些 provider 事件随后经过 `canonicalize_provider_stream` 转成 Pi 兼容的 `AssistantMessageEvent`，供 agent loop 和 UI 消费。

---

## 4. 客户端执行工具（协议之外）

这一步完全在 Tau 本地进行，**没有任何网络请求发往 Anthropic**：

1. agent loop 看到 `stop_reason == "tool_use"`，并且消息里有 `ToolCall`；
2. 按 `name` 找到 `read` 工具，校验 `arguments` 是否符合 `input_schema`；
3. 执行 `read(path="README.md", limit=1)`；
4. 得到结果，包装成 `ToolResultMessage`：

```python
ToolResultMessage(
    tool_call_id="toolu_01XyZ...",                       # 必须与 tool_use.id 一一对应
    content=[TextContent(text="# Tau\n\n[2 more lines in file. Use offset=2 to continue.]")],
    is_error=False,
)
```

如果工具执行失败（文件不存在、参数不合法、被用户拒绝等），**不要丢弃这次调用**，而是返回 `is_error=True` 和错误说明，模型会据此调整策略。

---

## 5. 第二次请求：带上工具结果

### 5.1 完整请求体

`model / max_tokens / stream / system / thinking / output_config / tools` 与第一次 **完全相同**（这也是缓存能命中的前提），只有 `messages` 变长了：

```jsonc
{
  "model": "claude-opus-5-5",
  "max_tokens": 4096,
  "stream": true,
  "system": [ /* 与第一次逐字节相同，带 cache_control */ ],
  "thinking": { "type": "adaptive", "display": "summarized" },
  "output_config": { "effort": "high" },
  "tools": [ /* 与第一次逐字节相同，最后一个带 cache_control */ ],

  "messages": [
    // ── [0] 原始用户问题 ────────────────────────────────────
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "帮我看看 README.md 的第一行是什么",
          // 缓存断点：上一次请求的尾部（"previous request boundary"）
          // 它让服务端能找到上一次请求写入的缓存条目
          "cache_control": { "type": "ephemeral" }
        }
      ]
    },

    // ── [1] 模型上一轮的完整输出，原样回放 ─────────────────
    {
      "role": "assistant",
      "content": [
        {
          "type": "thinking",
          "thinking": "用户想知道 README.md 的第一行，我应该用 read 工具读取，limit=1 即可。",
          "signature": "EqQBCkYIBxgCKkB...Zg=="     // ★ 必须原样带回
        },
        {
          "type": "text",
          "text": "我来读取一下这个文件。"
        },
        {
          "type": "tool_use",
          "id": "toolu_01XyZ...",                  // ★ 与上一轮返回的 id 完全一致
          "name": "read",
          "input": { "path": "README.md", "limit": 1 }   // 注意这里是解析后的对象，不是字符串
        }
      ]
    },

    // ── [2] 工具结果：放在 user 消息里 ──────────────────────
    {
      "role": "user",
      "content": [
        {
          "type": "tool_result",
          "tool_use_id": "toolu_01XyZ...",         // ★ 指向对应的 tool_use.id
          "content": [
            { "type": "text", "text": "# Tau\n\n[2 more lines in file. Use offset=2 to continue.]" }
          ],
          "is_error": false,                       // 工具失败时为 true
          "cache_control": { "type": "ephemeral" } // 缓存断点：本次请求的尾部
        }
      ]
    }
  ]
}
```

### 5.2 协议规则讲解

**为什么 `tool_result` 放在 `user` 消息里？**
Anthropic 协议只有 `user` 和 `assistant` 两种对话角色。工具结果属于"外部世界返回给模型的信息"，所以归入 `user` 角色，用 `tool_result` 块类型来区分它与普通用户文本。

**`tool_use` ↔ `tool_result` 的配对规则**

- assistant 消息中的 **每一个** `tool_use`，都必须在 **紧随其后的下一条 user 消息** 中有一个 `tool_use_id` 相同的 `tool_result`。缺失或 id 对不上，API 直接返回 400。
- 如果有多个并行工具调用，所有 `tool_result` 应该放在 **同一条** user 消息里，不要拆成多条。
- 在同一条 user 消息里，`tool_result` 块要排在任何普通 `text` 块之前。

**为什么 assistant 消息要原样回放？**
因为 API 无状态。模型需要看到自己上一轮"想了什么、说了什么、调用了什么"，才能把工具结果和自己的意图对上。回放时：

- `thinking` 块 + `signature` 必须原封不动；
- `tool_use.input` 要用 **解析后的 JSON 对象**（不是流式时的字符串碎片）。

**Tau 的跨 provider 细节**（`_anthropic_message`）：

- `ThinkingContent` 只有在该消息来自 `anthropic-messages` API 时才会回放。如果会话中途从 OpenAI/Google 切换过来，那些 provider 的推理签名对 Anthropic 无效，强行回放会导致校验失败，所以直接跳过。
- 如果跳过 thinking 后 assistant 消息变成空的，整条消息也会被省略，因为 Anthropic 拒绝空 content 的 assistant 消息。
- `portable_tool_call_id` 会把其他 provider 生成的工具 id 规范化成 Anthropic 接受的格式，保证 `tool_use.id` 与 `tool_result.tool_use_id` 一致。

**缓存断点为什么是两个 messages 断点？**
本次请求共 4 个断点：tools、system、`messages[0]`（上一次请求的尾部）、`messages[2]`（本次请求的尾部）。服务端从断点向前最多只查找约 20 个块来寻找可复用前缀，当一轮里有很多并行工具调用时，单靠尾部断点可能"够不着"上一次写入的缓存。在上一次请求的结尾处再标一个断点，就能稳定命中。详见 `_apply_message_cache_breakpoints` 与 `_previous_request_boundary` 的注释。

---

## 6. 第二次响应：模型给出最终答案

```text
event: message_start
data: {"type":"message_start","message":{"id":"msg_01DeF...","type":"message","role":"assistant","model":"claude-opus-5-5","content":[],"stop_reason":null,"stop_sequence":null,"usage":{"input_tokens":5,"cache_creation_input_tokens":160,"cache_read_input_tokens":3192,"output_tokens":1}}}

event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"type":"thinking","thinking":"","signature":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"第一行是一个 Markdown 标题。"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"ErUBCkYIBxgC...Qg=="}}

event: content_block_stop
data: {"type":"content_block_stop","index":0}

event: content_block_start
data: {"type":"content_block_start","index":1,"content_block":{"type":"text","text":""}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"`README.md` 的第一行是：\n\n"}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"```\n# Tau\n```\n\n这是一个一级 Markdown 标题。"}}

event: content_block_stop
data: {"type":"content_block_stop","index":1}

event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},"usage":{"output_tokens":58}}

event: message_stop
data: {"type":"message_stop"}
```

和第一次相比，有两处值得注意：

**1. `usage` 显示缓存命中了**

```jsonc
"usage": {
  "input_tokens": 5,                    // 断点之后的少量新内容
  "cache_creation_input_tokens": 160,   // 新增的 assistant + tool_result 部分写入缓存
  "cache_read_input_tokens": 3192       // ★ tools + system + 第一条 user 从缓存读取
}
```

如果第二次请求的 `cache_read_input_tokens` 是 0，说明前缀有字节变化（例如 system 里放了时间戳、工具顺序不稳定），需要排查。

**2. `stop_reason` 变成了 `end_turn`**

这次没有 `tool_use` 块，模型认为任务已完成。

**Tau 处理**：组装出只含 `ThinkingContent + TextContent` 的 `AssistantMessage`，`finish_reason = "end_turn"`。agent loop 发现没有工具调用，**循环结束**，UI 显示最终答案。

---

## 7. 循环何时结束：`stop_reason` 一览


| `stop_reason`   | 含义                                  | 客户端应该做什么                                           |
| ----------------- | --------------------------------------- | ------------------------------------------------------------ |
| `tool_use`      | 模型要调用工具                        | 执行全部 `tool_use`，把 `tool_result` 发回，继续循环       |
| `end_turn`      | 模型自然说完                          | 结束本轮，等待用户新输入                                   |
| `max_tokens`    | 撞到 `max_tokens` 上限被截断          | 输出不完整；`tool_use` 的参数可能是半截 JSON，不应直接执行 |
| `stop_sequence` | 命中了请求里的 `stop_sequences`       | 按业务处理（Tau 不使用）                                   |
| `pause_turn`    | 服务端工具（如 web search）长任务暂停 | 原样把回复追加进历史再发一次即可继续                       |
| `refusal`       | 安全策略拒绝                          | 读取 `stop_details` 向用户说明，不要当作正常回复           |

用伪代码表示整个 agent loop：

```python
messages = [UserMessage("帮我看看 README.md 的第一行是什么")]
while True:
    assistant = await provider.stream_response(model=..., system=..., messages=messages, tools=tools)
    messages.append(assistant)                       # 1. 原样记录模型输出
    tool_calls = [b for b in assistant.content if isinstance(b, ToolCall)]
    if not tool_calls:                               # 2. 没有工具调用 → 结束
        break
    for call in tool_calls:                          # 3. 本地执行每个工具
        result = await run_tool(call)
        messages.append(ToolResultMessage(tool_call_id=call.id, content=result.content,
                                          is_error=result.is_error))
    # 4. 回到循环顶部，带着完整历史再次请求
```

> Tau 内部把多个连续的 `ToolResultMessage` 各自转成一条 `user` 消息；Anthropic 会把相邻的同角色消息合并为一个回合，因此线上效果等价于"一条 user 消息包含多个 `tool_result`"。

---

## 8. 出错时的协议行为

错误有两种到达方式，Tau 分别处理：

### 8.1 HTTP 层错误（流开始之前）

服务端直接返回非 2xx 状态码和一个 JSON 错误体：

```http
HTTP/1.1 529
content-type: application/json

{"type":"error","error":{"type":"overloaded_error","message":"Overloaded"}}
```


| 状态码                   | 常见原因                                              | Tau 是否重试 |
| -------------------------- | ------------------------------------------------------- | -------------- |
| 400                      | 请求格式错误（如 `tool_result` 配对缺失、空 content） | 否           |
| 401 / 403                | Key 无效 / 无权限                                     | 否           |
| 404                      | 模型 id 错误                                          | 否           |
| 408 / 409 / 425 / 429    | 超时 / 冲突 / 限流                                    | 是           |
| 5xx（含 529 overloaded） | 服务端问题                                            | 是           |

见 `AnthropicProvider._should_retry`。重试时 Tau 会发出 `provider_retry_event`，按退避延迟等待后重新发送 **同一个请求**。

### 8.2 流内错误（HTTP 200 之后）

流已经开始后出了问题，服务端会在 SSE 中推送一个 `error` 事件：

```text
event: error
data: {"type":"error","error":{"type":"overloaded_error","message":"Overloaded"}}
```

Tau 的策略：如果是暂时性错误（`api_error` / `overloaded_error` / `rate_limit_error`），**并且还没有向上游输出过任何内容**，就整体重试；一旦已经输出了文本或工具调用，就不再重试（否则 UI 会看到重复内容），直接报告 `ProviderErrorEvent`。

网络层异常（连接断开、超时等，见 `RETRYABLE_TRANSPORT_ERRORS`）也遵循同样的"尚未输出内容才重试"规则。

---

## 9. 协议要点速查

1. **无状态**：每次请求都发送完整历史。
2. **请求形状**：`model`、`max_tokens`、`messages` 必填；`system` 是顶层字段，不在 `messages` 里。
3. **消息角色**：只有 `user` / `assistant`；第一条必须是 `user`。
4. **内容块类型**：`text`、`image`、`thinking`、`tool_use`（assistant 发出）、`tool_result`（user 发回）。
5. **工具调用闭环**：`tool_use.id` ⇄ `tool_result.tool_use_id`，每个调用都必须有结果，失败也要用 `is_error: true` 返回。
6. **流式工具参数**：按 `index` 累积 `input_json_delta.partial_json`，块结束后整体解析。
7. **thinking 签名**：`signature` 是不透明数据，工具循环中必须原样回传。
8. **循环驱动**：看 `message_delta.delta.stop_reason`，`tool_use` 继续，`end_turn` 结束。
9. **用量统计**：`message_start` 给出输入与缓存用量，`message_delta` 给出最终输出用量；`input_tokens` 不含缓存部分。
10. **缓存**：`cache_control` 标记的是"从头到此处"的输入前缀；最多 4 个断点，Tau 用在 tools、system、当前尾部、上一轮尾部。首次写入（1.25x / 2x）、后续读取（约 0.1x）；保持 tools / system / 历史前缀稳定才能命中。

---

## 10. 与 Tau 代码的对照表


| 协议环节                                                          | 代码位置（`src/tau_ai/anthropic.py`）                                                      |
| ------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| 请求头与鉴权                                                      | `AnthropicProvider._stream_provider_events`                                                |
| 请求体构建                                                        | `_build_messages_payload`                                                                  |
| system 与缓存断点                                                 | `_anthropic_system`、`_cache_control`                                                      |
| messages 缓存断点                                                 | `_apply_message_cache_breakpoints`、`_previous_request_boundary`、`_mark_cache_breakpoint` |
| 内部消息 → 协议消息（含 tool_use / tool_result / thinking 回放） | `_anthropic_message`                                                                       |
| 工具定义转换                                                      | `_anthropic_tool`                                                                          |
| SSE 行解析                                                        | `_parse_sse_line`、`_loads_object`                                                         |
| 工具参数碎片拼装                                                  | `_AnthropicToolBuilder`                                                                    |
| 用量解析                                                          | `_usage_from_message_start`、`_apply_message_delta_usage`                                  |
| 重试判断                                                          | `_should_retry`、`_retryable_anthropic_stream_error`                                       |
| 缓存策略（TTL / 开关 / tools 断点）                               | `anthropic_cache_settings`（`src/tau_coding/provider_config.py`）                          |
| 转为统一事件流                                                    | `canonicalize_provider_stream`（`src/tau_ai/stream.py`）                                   |
| `read` 工具定义                                                   | `src/tau_coding/tools.py`                                                                  |
