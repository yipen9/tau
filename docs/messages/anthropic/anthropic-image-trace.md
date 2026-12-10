# Anthropic 协议实战抓包：让模型"看图"的完整一次工具调用

[anthropic.md](anthropic.md) 用示意数据讲解了协议。本文换成 **真实抓包**：用火山方舟（Ark）提供的 Anthropic 兼容接口，让 `glm-5.3-flash` 读取一张本地 PNG 并描述内容。下面逐步展示从第一个字节到循环结束的全部协议交互，并解释每一步。

- 逐行未删减的原始内容（两次请求体、两条完整 SSE 流）见附录：[anthropic-image-trace-raw.md](anthropic-image-trace-raw.md)
- 同一套请求构造逻辑换用 `deepseek-v4.1-flash-economy` 的对照抓包见第 10 节，原始数据见 [anthropic-image-trace-deepseek-raw.md](anthropic-image-trace-deepseek-raw.md)。
- 本文中的事件均摘自该附录。为了可读性，连续的同类 delta 事件做了折叠，折叠处都有说明。

---

## 0. 实验环境


| 项       | 值                                                                    |
| ---------- | ----------------------------------------------------------------------- |
| 接口     | `POST https://ark.cn-beijing.volces.com/api/coding/v1/messages`       |
| 协议     | Anthropic Messages（`anthropic-version: 2023-06-01`），流式 SSE       |
| 模型     | `glm-5.3-flash`（上下文 1049K，最大输出 128K，支持图片/视频输入）     |
| 用户提示 | `帮忙查看下这个图片的内容 C:\Users\54995\Desktop\f42d4ed9-e8ea-4.png` |
| 图片     | PNG，1500×664，106,160 字节                                          |
| 抓包时间 | 2026-12-08 14:50:16 ~ 14:50:20 (GMT)                                  |

**抓包方式**：脚本直接调用 Tau 自己的 `_build_messages_payload`（`src/tau_ai/anthropic.py`）构造请求体，用 Tau 的 `read` 工具（`src/tau_coding/tools.py`）在本地执行工具。因此请求体的形状、缓存断点位置、`tool_result` 的组装方式都与该 builder 的输出一致。

需要说明的是：`_build_messages_payload` 默认 `cache_retention="short"`，所以抓包里会出现 `cache_control`；但 Tau 的 `AnthropicProvider` 对非官方 Anthropic 网关默认关闭缓存断点（`provider_config.py` 中 `supportsCacheControl` 只对官方 `api.anthropic.com` 默认为 `True`）。如果要在 Tau 里对 Ark 发 `cache_control`，需要给 provider 配置 `compat = { supportsCacheControl = true }`。为了让抓包内容短一些，做了两处简化：

- system prompt 用了一句短提示，Tau 实际运行时是一段完整的编码助手提示；
- 只注册了 `read` 一个工具，Tau 实际运行时会同时注册 `read` / `write` / `edit` / `bash`。

这两处简化只影响请求体里的内容长短，不影响协议流程。

**脱敏说明**：API Key 记为 `<API_KEY>`；图片 base64 只保留开头；图片水印上的人名和编号记为 `*`。

---

## 1. 全流程总览

```text
时间(GMT)  方向            内容                                              关键结果
─────────────────────────────────────────────────────────────────────────────────────────
14:50:16   Tau → Ark       ① 请求 1：system + tools[read] + 用户文字
14:50:16   Ark → Tau       ② SSE 流 1（216 行）
                               thinking(38 个 delta) + signature
                               tool_use: read(path="C:\...\f42d4ed9-e8ea-4.png")
                               stop_reason = "tool_use"
           Tau 本地        ③ 执行 read → 得到 [文字说明, PNG 图片]
14:50:18   Tau → Ark       ④ 请求 2：完整历史 + tool_result(文字 + base64 图片)
14:50:20   Ark → Tau       ⑤ SSE 流 2（2136 行）
                               thinking(191 个 delta) + signature
                               text(512 个 delta)：中文描述图片内容
                               stop_reason = "end_turn"
           Tau 本地        ⑥ 没有新的工具调用 → 循环结束
```

整个过程共 **2 次 HTTP 请求**。图片 **不在** 第一次请求里，而是由模型主动调用 `read` 工具、Tau 读出文件后，放进第二次请求的 `tool_result` 中交给模型。

---

## 2. 第 ① 步：第一次请求

### 2.1 请求行与请求头

```http
POST https://ark.cn-beijing.volces.com/api/coding/v1/messages
anthropic-version: 2023-06-01
content-type: application/json
x-api-key: <API_KEY>
```

- URL 是 **兼容网关的 base_url + `/v1/messages`**。Ark 的 Anthropic 兼容 base_url 是 `https://ark.cn-beijing.volces.com/api/coding`；Tau 要求 base_url 带 `/v1`，再在代码里拼接 `/messages`。
- 鉴权方式是 `x-api-key`，与官方 Anthropic 相同。

### 2.2 请求体（真实内容 + 注释）

```jsonc
{
  "model": "glm-5.3-flash",     // 请求时的模型名
  "max_tokens": 8192,           // 输出上限（含 thinking）
  "stream": true,               // 要求 SSE 流式返回

  // system 以块数组形式发送，最后一块带缓存断点（builder 默认带断点；Tau 连非官方网关时默认关闭，见上文）
  "system": [
    {
      "type": "text",
      "text": "You are tau, a coding assistant. Use the provided tools to inspect files when needed.",
      "cache_control": { "type": "ephemeral" }
    }
  ],

  "messages": [
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          // 用户原话。注意：此时只是一段"路径文字"，图片本身并没有发出去
          "text": "帮忙查看下这个图片的内容 C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png",
          // Tau 把字符串 content 改写成块数组，以便挂"本次请求尾部"缓存断点
          "cache_control": { "type": "ephemeral" }
        }
      ]
    }
  ],

  // 没有发送 thinking 字段：Tau 没有配置 thinking 时不发送。
  // 但下面会看到，这个模型默认仍然会返回 thinking 块。

  "tools": [
    {
      "name": "read",
      // 描述中明确写了支持图片，模型据此判断可以用 read 来"看"图片
      "description": "Read the contents of a file. Supports text files and images (jpg, png, gif, webp, bmp). Images are sent to vision-capable models as attachments. For text files, output is truncated to 2000 lines or 50KB (whichever is hit first). Use offset/limit for large files. When you need the full file, continue with offset until complete.",
      "input_schema": {
        "type": "object",
        "properties": {
          "path":   { "type": "string",  "description": "Path to the file to read" },
          "offset": { "type": "integer", "description": "Line number to start reading from" },
          "limit":  { "type": "integer", "description": "Maximum number of lines to read" }
        },
        "required": ["path"]
      },
      // 最后一个工具带缓存断点：缓存 tools 前缀
      "cache_control": { "type": "ephemeral" }
    }
  ]
}
```

**讲解**

- 模型有图片输入能力，但它 **无法自己访问用户的硬盘**。它只能看到一段路径文字，以及一个声称"能读取图片"的 `read` 工具。所以合理的行为是：先调用工具。
- 本次请求共 3 个 `cache_control` 断点（tools、system、messages 尾部），不超过 Anthropic 规定的 4 个上限。

---

## 3. 第 ② 步：第一次响应（SSE 流）

### 3.1 响应头

```http
HTTP/1.1 200
server: istio-envoy
date: Tue, 08 Dec 2026 14:50:16 GMT
content-type: text/event-stream          ← SSE 流
cache-control: no-cache
x-client-request-id: unknown-20261208225016-DBcIiLHs
x-envoy-upstream-service-time: 1107      ← 网关到上游模型约 1.1 秒
x-request-id: 0217967414161278d3e4b01d6ad52cd92e5ce15c47624601535c0
transfer-encoding: chunked               ← 分块传输，边生成边推送
```

`x-request-id` 是这次请求的追踪 id，出问题时把它提供给平台方排查。

### 3.2 事件流（按顺序）

**事件 1：`message_start`：消息骨架**

```text
event: message_start
data: {"type":"message_start","message":{"type":"message","id":"0217967414161278d3e4b01d6ad52cd92e5ce15c47624601535c0","role":"assistant","content":[],"model":"glm-5-3-flash","stop_reason":null,"stop_sequence":null,"usage":{"input_tokens":0,"output_tokens":0,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}}
```

```jsonc
{
  "type": "message_start",
  "message": {
    "id": "0217967414161278d3e4...",   // 消息 id。Ark 直接使用了 x-request-id（官方是 msg_ 开头）
    "role": "assistant",
    "content": [],                     // 空的，内容通过后面的 delta 填充
    "model": "glm-5-3-flash",          // 注意：返回的是 glm-5-3-flash（短横线），请求时是 glm-5.3-flash（点）
    "stop_reason": null,               // 停止原因要等 message_delta
    "usage": {                         // Ark 在这里全部给 0，真实用量在 message_delta 中
      "input_tokens": 0, "output_tokens": 0,
      "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0
    }
  }
}
```

**事件 2：`ping`：心跳**

```text
event: ping
data: {"type":"ping"}
```

只用于保持连接，没有业务含义，直接忽略即可。

**事件 3：`content_block_start` (index 0)：开始推理块**

```text
event: content_block_start
data: {"type":"content_block_start","index":0,"content_block":{"signature":"","type":"thinking","thinking":""}}
```

虽然请求里没有 `thinking` 参数，这个模型仍然默认开启了推理，返回了 `thinking` 块。

**事件 4 ~ 41：`thinking_delta` × 38：推理文本逐 token 到达**

```text
event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":"The"}}

event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"thinking_delta","thinking":" user"}}

…（共 38 个 thinking_delta，此处折叠，完整内容见附录）…
```

把 38 个片段按顺序拼起来，就是完整的推理内容：

```text
The user wants me to view the content of an image at C:\Users\54995\Desktop\f42d4ed9-e8ea-4.png. Let me read it.
```

推理的意思是："用户想看这张图，我去读取它。"这里的 delta 粒度很细，基本是一个 token 一个事件。

**事件 42：`signature_delta`：推理签名**

```text
event: content_block_delta
data: {"type":"content_block_delta","index":0,"delta":{"type":"signature_delta","signature":"5cacc884-8a78-4408-9ec6-f44ad47a1310"}}
```

官方 Anthropic 的签名是一长串加密数据，Ark 返回的是一个 UUID。不管格式如何，客户端都应当把它看作 **不透明值**，下一轮原样带回（见第 ④ 步）。

**事件 43：`content_block_stop` (index 0)**

```text
event: content_block_stop
data: {"type": "content_block_stop", "index": 0}
```

注意这一行 JSON 带有空格（`"type": "content_block_stop"`），和其他事件的紧凑格式不同，说明这类事件由另一段代码序列化。**客户端必须真正解析 JSON，不能按固定字符串匹配**。Tau 用的是 `json.loads`，不受影响。

**事件 44：`content_block_start` (index 1)：工具调用开始**

```text
event: content_block_start
data: {"type":"content_block_start","index":1,"content_block":{"type":"tool_use","id":"call_e817ad4bb00a4b38a9768552","name":"read","input":{}}}
```

```jsonc
{
  "type": "content_block_start",
  "index": 1,                                  // 这是 content 数组中的第 2 块
  "content_block": {
    "type": "tool_use",                        // 工具调用块
    "id": "call_e817ad4bb00a4b38a9768552",     // 调用 id。Ark 用 call_ 前缀（官方是 toolu_）
    "name": "read",                            // 调用哪个工具
    "input": {}                                // 流式时永远为空，参数在后续 delta 中
  }
}
```

这一轮模型 **没有** 在调用工具前输出可见文字（没有 `text` 块），推理完就直接调用工具。这是允许的。

**事件 45 ~ 69：`input_json_delta` × 25：工具参数以 JSON 文本碎片形式到达**

这是全过程中最值得细看的部分，25 个碎片完整列出如下：

```text
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"{\""}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"path"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"\":\""}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"C"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":":\\\\"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"Users"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"\\\\"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"5"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"49"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"95"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"\\\\Desktop"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"\\\\f"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"42"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"d"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"4"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"ed"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"9"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"-e"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"8"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"ea"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"-"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"4"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":".png"}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"\""}}
data: {..."index":1,"delta":{"type":"input_json_delta","partial_json":"}"}}
```

（`{...}` 省略的是 `"type":"content_block_delta"`，每行前还有一行 `event: content_block_delta` 和一个空行。）

**理解 Windows 路径里的反斜杠，要剥开两层 JSON 编码：**


| 层次                                    | 一个路径分隔符的写法 | 说明                                       |
| ----------------------------------------- | ---------------------- | -------------------------------------------- |
| SSE `data:` 行（外层 JSON）             | `\\\\`               | 外层 JSON 字符串里，每个 `\` 被转义成 `\\` |
| `partial_json` 解码后（内层 JSON 文本） | `\\`                 | 这是工具参数 JSON 的源文本                 |
| 工具参数解析后（Python 字符串）         | `\`                  | 真正的路径分隔符                           |

所以，先对每行 `data:` 做 `json.loads`，取出 `partial_json`；把 25 段 **原样拼接** 起来，得到内层 JSON 文本：

```json
{"path":"C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png"}
```

再 `json.loads` 一次，才得到参数对象 `{"path": "C:\Users\54995\Desktop\f42d4ed9-e8ea-4.png"}`。

单个碎片（例如 `":\\"`、`"-e"`）本身都不是合法 JSON，**只有拼完再解析才是正确的**。这正是 Tau 用 `_AnthropicToolBuilder.arguments_parts` 先累积、最后在 `build()` 中统一解析的原因。

**事件 70：`content_block_stop` (index 1)**

```text
event: content_block_stop
data: {"type": "content_block_stop", "index": 1}
```

**事件 71：`message_delta`：停止原因 + 真实用量**

```text
event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"tool_use","stop_sequence":null},"usage":{"input_tokens":321,"output_tokens":68,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}
```

```jsonc
{
  "type": "message_delta",
  "delta": {
    "stop_reason": "tool_use",   // ★ 模型因为要调用工具而停下 → 客户端要执行工具并继续
    "stop_sequence": null
  },
  "usage": {
    "input_tokens": 321,         // ★ Ark 把真实输入用量放在这里（message_start 里是 0）
    "output_tokens": 68,         // thinking + 工具调用参数共 68 个 token
    "cache_creation_input_tokens": 0,  // 请求里有 cache_control，但没有缓存写入记录
    "cache_read_input_tokens": 0
  }
}
```

Tau 的 `_apply_message_delta_usage` 会用这里 **所有非空字段** 覆盖 `message_start` 的值，所以即使网关把输入用量放在 `message_delta` 里，统计结果也是正确的。

**事件 72：`message_stop`：流结束**

```text
event: message_stop
data: {"type":"message_stop"}
```

### 3.3 Tau 组装出的 assistant 消息

```python
AssistantMessage(
    content=[
        ThinkingContent(
            thinking="The user wants me to view the content of an image at C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png. Let me read it.",
            thinking_signature="5cacc884-8a78-4408-9ec6-f44ad47a1310",
        ),
        ToolCall(
            id="call_e817ad4bb00a4b38a9768552",
            name="read",
            arguments={"path": "C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png"},
        ),
    ],
    usage=Usage(input=321, output=68, cache_read=0, cache_write=0),
)
# finish_reason = "tool_use"
```

---

## 4. 第 ③ 步：本地执行 `read` 工具（不经过网络）

agent loop 看到 `stop_reason == "tool_use"`，于是执行 `read(path="C:\Users\54995\Desktop\f42d4ed9-e8ea-4.png")`。`read` 工具通过 **文件内容**（而不是扩展名）识别出这是 PNG 图片，返回结果如下：

```jsonc
{
  "content": [
    { "type": "text",  "text": "Read image file [image/png]" },   // 给模型的文字说明
    { "type": "image", "mimeType": "image/png",
      "data": "iVBORw0KGgoAAAANSUhEUgAABdwAAAKYCAIAAADmOa3H...<base64 共 141548 字符>" }
  ],
  "details": {                       // 只给 UI/日志用的元数据，不会发给模型
    "path": "C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png",
    "source_mime_type": "image/png",
    "bytes": 106160,                 // 原始文件大小
    "processed_bytes": 106160,       // 处理后大小（没有超出内联限制，所以没有压缩）
    "width": 1500,
    "height": 664
  }
}
```

base64 编码会让体积增大约 4/3：106,160 字节 → 141,548 个字符。如果图片过大，`read` 会先缩放或转码，以满足内联大小限制。

Tau 把它包装成 `ToolResultMessage(tool_call_id="call_e817ad4bb00a4b38a9768552", content=[文字, 图片], is_error=False)`，追加到历史中。

---

## 5. 第 ④ 步：第二次请求（带图片的工具结果）

`model / max_tokens / stream / system / tools` 与第一次 **逐字节相同**，只有 `messages` 增加了两条：

```jsonc
{
  "model": "glm-5.3-flash",
  "max_tokens": 8192,
  "stream": true,
  "system": [ /* 同第一次 */ ],
  "tools":  [ /* 同第一次 */ ],

  "messages": [
    // ── [0] 用户原话，与第一次相同 ─────────────────────────────
    {
      "role": "user",
      "content": [
        {
          "type": "text",
          "text": "帮忙查看下这个图片的内容 C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png",
          // 缓存断点：标记"上一次请求的结尾"，方便命中上一次写入的缓存
          "cache_control": { "type": "ephemeral" }
        }
      ]
    },

    // ── [1] 模型上一轮的输出，原样回放 ───────────────────────────
    {
      "role": "assistant",
      "content": [
        {
          "type": "thinking",
          "thinking": "The user wants me to view the content of an image at C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png. Let me read it.",
          "signature": "5cacc884-8a78-4408-9ec6-f44ad47a1310"   // ★ 签名原样带回
        },
        {
          "type": "tool_use",
          "id": "call_e817ad4bb00a4b38a9768552",                // ★ 与上一轮返回的 id 一致
          "name": "read",
          "input": {                                             // ★ 这里是解析后的 JSON 对象，不是碎片字符串
            "path": "C:\\Users\\54995\\Desktop\\f42d4ed9-e8ea-4.png"
          }
        }
      ]
    },

    // ── [2] 工具结果：图片就在这里交给模型 ───────────────────────
    {
      "role": "user",                                            // 工具结果属于 user 角色
      "content": [
        {
          "type": "tool_result",
          "tool_use_id": "call_e817ad4bb00a4b38a9768552",        // ★ 指向对应的 tool_use.id
          "content": [                                           // tool_result 的 content 可以包含多个块
            {
              "type": "text",
              "text": "Read image file [image/png]"
            },
            {
              "type": "image",                                   // ★ 图片块：嵌套在 tool_result 内部
              "source": {
                "type": "base64",                                // 内联 base64（另一种是 "url"）
                "media_type": "image/png",                       // 必须与真实格式一致
                "data": "iVBORw0KGgoAAAANSUhEUgAABdwAAAKYCAIAAADmOa3HAAAQAElEQVR4AeydCaBUZd3/z8zcufu9rPcC...<base64 共 141548 字符>"
              }
            }
          ],
          "is_error": false,                                     // 工具执行成功
          "cache_control": { "type": "ephemeral" }               // 缓存断点：本次请求的尾部
        }
      ]
    }
  ]
}
```

**讲解**

1. **图片的两种走法**：用户直接贴图时，`image` 块放在 user 消息的 `content` 中；通过工具读取时，`image` 块嵌在 `tool_result.content` 中，也就是本例的做法。两种写法的 `image` 块结构相同。
2. **Tau 的转换**：`ToolResultMessage` 中的 `ImageContent(mime_type, data)` 由 `_anthropic_image` 转换为 `{"type":"image","source":{"type":"base64",...}}`。只有当 provider 配置为 `supports_images=True` 时才会这样做；否则 `text_and_images` 会把图片替换成一段占位文字，避免不支持视觉的模型报错。
3. **配对规则**：`tool_use.id` 与 `tool_result.tool_use_id` 必须一致，并且 `tool_result` 必须出现在紧随该 assistant 消息之后的 user 消息里。
4. **thinking 回放**：因为这条 assistant 消息的 `api` 是 `anthropic-messages`，Tau 会回放 `thinking` 块和签名。如果它来自别的协议（例如 OpenAI），Tau 会跳过这个块。
5. **为什么第一次请求没有直接附带图片**：Tau 不会根据用户文字里的路径自动附加文件，读不读、什么时候读，都由模型通过工具决定。

---

## 6. 第 ⑤ 步：第二次响应（模型描述图片）

### 6.1 响应头

```http
HTTP/1.1 200
date: Tue, 08 Dec 2026 14:50:20 GMT
content-type: text/event-stream
x-envoy-upstream-service-time: 1418
x-request-id: 0217967414184938d3e4b01d6ad52cd92e5ce15c4762460a8c615
transfer-encoding: chunked
```

### 6.2 事件流结构

```text
message_start                         usage 全 0，model = glm-5-3-flash
ping
content_block_start  index=0 thinking
  thinking_delta × 191                推理：识别出图片是 Excel 截图……
  signature_delta × 1                 b640890a-3fe1-485b-91b9-cc385d86dd3a
content_block_stop   index=0
content_block_start  index=1 text     ★ 这次是 text 块，不再是 tool_use
  text_delta × 512                    中文回答，逐 token 推送
content_block_stop   index=1
message_delta        stop_reason = "end_turn"
message_stop
```

第一条 delta 的原始形式：

```text
event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"这是一"}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":"张"}}

event: content_block_delta
data: {"type":"content_block_delta","index":1,"delta":{"type":"text_delta","text":" Excel"}}
```

### 6.3 拼接后的推理（index 0）

```text
The user asked me to look at the image content. Let me describe it in Chinese since the user wrote in Chinese.

The image appears to be an Excel spreadsheet screenshot. It shows:
- A yellow tooltip/comment box with text "Could be used in Sales Ratio allocation / ADCS Ratio allocation. Validate whether the code exists" with a red underline
- Column R header shows "[[referenceArticleCode]]Reference Article Code"
- A table below with columns including: 校验code是否存在, 下拉框 Yes/No, 下拉框 Inventory unit / Order Unit, 下拉框, then Hover descriptions for various fields
- One cell highlighted with red box containing "校验code是否存在"
- Text about Sales Reference Date validation rules (start date and end date requirements)
- ADCS reference date validation
- Bottom row shows Y/N values
- Watermarks "***-****" visible

Let me describe this in detail.
```

可以看到模型确实"看到"了图片：它识别出了 Excel 结构、批注框、红框标注，甚至读出了水印（已脱敏）。

### 6.4 拼接后的最终回答（index 1）

> 这是一张 Excel 表格的截图，内容看起来是一份**需求字段说明/数据校验规则的文档**。主要内容如下：
>
> **上半部分（批注/提示框）**
>
> - 显示一个黄色批注框，内容为："**Could be used in Sales Ratio allocation / ADCS Ratio allocation. Validate whether the code exists**"（可用于 Sales Ratio 分摊 / ADCS Ratio 分摊。需校验该 code 是否存在），文字下方有红色下划线标注。
> - 左侧可见列头 **R 列**，内容为 `[[referenceArticleCode]]Reference Article Code`（参考物料代码）。
>
> **下半部分（字段规则表格）**：表格中列出了多个字段的校验/下拉规则，包括：
>
> 1. **校验 code 是否存在**
> 2. **下拉框：Yes/No**
> 3. **下拉框：Inventory unit / Order Unit**（库存单位/订单单位）
> 4. **下拉框**（其他选项）
>
> 右侧几列是字段说明（Hover 提示）：
>
> - "**Could be used in Sales Ratio allocation / ADCS Ratio allocation**"：其中"校验code是否存在"这一条被**红框圈出**，是重点标注内容。
> - "**Please input as MM/dd/yyyy. Required when method=Sales Ratio allocation**"，附校验规则：Sales Reference Date 的 start date 和 end date 不能超过当日（且不包含当日），start date 需小于等于 end date；start date 最早不能超过两年。
> - "**Please input as MM/dd/yyyy. Required when method=ADCS Ratio allocation**"，附校验规则：ADCS reference date 最早只能选 T-1，最早到 T-730；ADCS Type 为单选下拉框，选项包括 ADCS / ADCS Promotion / ADCS Normal。
> - "**Required when method=Display Ratio allocation**"，校验输入 ≥0，最多两位小数。
>
> **底部**：表格最后一行是一排 **Y/N** 值（如 Y、N），通常表示各字段是否必填/是否校验。
>
> 总体来看，这是一份关于 **Sales Ratio / ADCS Ratio / Display Ratio 分摊方法配置**的字段需求说明表，重点强调了"**校验 code 是否存在**"这一规则。如果你需要我帮你分析其中某个具体规则或整理成文档，告诉我即可。

（原文为 Markdown 标题和列表格式，这里为了嵌入引用块，对排版做了少量压缩，文字内容未改动。原始逐 token 内容见附录。）

### 6.5 `message_delta`：结束信号

```text
event: message_delta
data: {"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},"usage":{"input_tokens":1698,"output_tokens":708,"cache_creation_input_tokens":0,"cache_read_input_tokens":0}}

event: message_stop
data: {"type":"message_stop"}
```

```jsonc
{
  "delta": { "stop_reason": "end_turn" },  // ★ 模型自然说完 → agent loop 结束
  "usage": {
    "input_tokens": 1698,   // 比第一次多 1377：主要是图片（1500×664），加上回放的 thinking/tool_use
    "output_tokens": 708,   // 推理 + 中文回答
    "cache_creation_input_tokens": 0,
    "cache_read_input_tokens": 0     // 前缀与第一次相同，但该网关/模型没有报告缓存命中（对照抓包见第 10 节）
  }
}
```

---

## 7. 第 ⑥ 步：循环结束

Tau 组装出 `AssistantMessage(content=[ThinkingContent, TextContent])`，`finish_reason = "end_turn"`，其中没有任何 `ToolCall`，agent loop 退出，UI 显示最终回答。

最终的完整对话历史（Tau 内部视角）：

```text
[0] UserMessage          "帮忙查看下这个图片的内容 C:\...\f42d4ed9-e8ea-4.png"
[1] AssistantMessage     thinking + ToolCall(read, call_e817ad4b...)        stop=tool_use
[2] ToolResultMessage    "Read image file [image/png]" + PNG 图片            call_e817ad4b...
[3] AssistantMessage     thinking + 中文图片描述                             stop=end_turn
```

用户下一次提问时，Tau 会把这 4 条历史（包括图片）全部重新发送，然后在末尾追加新的 user 消息。

---

## 8. Ark 兼容接口与官方 Anthropic 的差异（本次抓包观察到的）


| 观察点                            | 官方 Anthropic           | 本次 Ark 抓包                             | 对客户端的影响                                      |
| ----------------------------------- | -------------------------- | ------------------------------------------- | ----------------------------------------------------- |
| `message.id`                      | `msg_...`                | 与 `x-request-id` 相同                    | 无，只当作不透明 id                                 |
| 返回的 `model`                    | 与请求一致               | `glm-5-3-flash`（请求是 `glm-5.3-flash`） | 不要用返回的模型名去比较请求的模型名                |
| `tool_use.id`                     | `toolu_...`              | `call_...`                                | 无，原样回传即可                                    |
| `message_start.usage`             | 有真实输入用量           | `glm-5.3-flash` 全为 0；`deepseek-v4.1-flash-economy` 有真实 usage（见第 10 节） | 不能假设 `message_start` 一定有数据 |
| `message_delta.usage`             | 通常只有 `output_tokens` | 输入、输出、缓存字段都有                  | 同上                                                |
| thinking 默认行为                 | 依模型而定               | 不发 `thinking` 参数也会推理              | thinking 块要能正常处理和回放                       |
| thinking 签名                     | 长串加密数据             | UUID                                      | 当作不透明值原样回传                                |
| `cache_control`                   | 生效，并报告缓存读写用量 | `glm-5.3-flash` 接受但读/写均为 0；`deepseek-v4.1-flash-economy` 第二轮报告 `cache_read=384`（见第 10 节） | 是否生效取决于网关/模型，不能只看单个字段 |
| `content_block_stop` 的 JSON 格式 | 紧凑格式                 | 带空格                                    | 必须真正解析 JSON，不能按字符串匹配                 |
| delta 粒度                        | 较粗                     | 约 1 token/事件（第二次共 704 个 delta）  | 事件很多，渲染层要能承受高频更新                    |

这些差异都落在 Anthropic 协议允许的范围内。对照 `src/tau_ai/anthropic.py` 的流式解析逻辑：用量以 `message_delta` 中的非空字段覆盖、事件按 JSON 解析、id 和签名原样保存，上述差异都能被正确处理。（本次抓包的请求体由 Tau 的代码生成，SSE 解析由抓包脚本按同样的逻辑实现，并没有经过 `AnthropicProvider` 本身。）

---

## 9. 复现方法

抓包脚本的核心逻辑，就是手动展开 Tau 的 agent loop：

```python
tool = create_read_tool(cwd=Path.cwd(), image_support=ImageSupportState(supported=True))
messages = [UserMessage(content=[TextContent(text=PROMPT)])]
while True:
    payload = _build_messages_payload(model="glm-5.3-flash", system=SYSTEM,
                                      messages=messages, tools=[tool],
                                      max_tokens=8192, supports_images=True)
    # POST {base_url}/messages，逐行记录 SSE 原文
    # 解析出 thinking / text / tool_use，组装 AssistantMessage 追加到 messages
    # stop_reason != "tool_use" 时 break
    # 否则执行工具，追加 ToolResultMessage，进入下一轮
```

如果要在 Tau 中正式使用这个接口，就把 provider 配置为 Anthropic Messages 协议，`base_url` 设为 `https://ark.cn-beijing.volces.com/api/coding/v1`，并打开该模型的图片支持（`supports_images`）。否则图片会被替换成占位文字，模型将看不到图片内容。

---

## 10. 补充抓包：deepseek-v4.1-flash-economy（2026-12-09）

为了回答“为什么有了 `cache_control`、缓存用量还是 0”，同一天用同一套 `_build_messages_payload` 逻辑，换用 Ark 的 `deepseek-v4.1-flash-economy`，读取桌面上的 `screenshot-20261209-184239.png`（1594×1126 PNG）。为了让第一轮处于冷缓存，system prompt 末尾加了“请用中文回答。”。

| 项 | 值 |
| --- | --- |
| 接口 | `https://ark.cn-beijing.volces.com/api/coding/v1/messages` |
| 模型 | `deepseek-v4.1-flash-economy`（响应里写成 `deepseek-v4-1-flash-economy`） |
| 图片 | `screenshot-20261209-184239.png`，1594×1126，RGBA PNG |
| 抓包时间 | 2026-12-09 10:51:46 ~ 10:51:49 (GMT) |
| 结果 | 两次请求；第 1 次 `tool_use`，第 2 次 `end_turn` |

关键 usage：

| 请求 | input | output | cache_read | cache_write |
| --- | --- | --- | --- | --- |
| 第 1 次 | 462 | 59 | 0 | 0 |
| 第 2 次 | 1147 | 756 | **384** | 0 |

这说明：

- 该网关/模型确实支持 `cache_control` 的复用：第 2 次请求读到了 384 tokens 的系统 + 工具前缀缓存。
- 但第 1 次没有上报 `cache_creation_input_tokens`，所以不能只看“写入计数”判断缓存是否建立；要看后续请求的 `cache_read_input_tokens`。
- `glm-5.3-flash` 的 `0/0` 不是 Tau 漏发字段，而是那个模型/路由没有报告缓存命中；`cache_control` 始终是请求侧字段，响应里不会出现。

原始逐行数据：[anthropic-image-trace-deepseek-raw.md](anthropic-image-trace-deepseek-raw.md)。
