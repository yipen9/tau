# anthropic.py源码解析

> 目标读者：想读懂 Tau 的 Anthropic provider，但不想被 Python 异步、类型注解和回调对象绕晕的人。
>
> 本文对应文件：`src/tau_ai/anthropic.py`（约 799 行）。文中行号以当前版本为准，代码只截取关键片段。

---

## 1. 这个文件到底干什么

`tau_ai/anthropic.py` 是 Tau 的 **Anthropic Messages API provider 适配器**。它负责四件事：

1. 把 Tau 内部的 `AgentMessage` 转成 Anthropic 能理解的 JSON；
2. 用 `httpx` 发流式 HTTP 请求；
3. 解析 Anthropic 的 SSE（Server-Sent Events）事件；
4. 把解析结果转成 Tau 内部的 provider 事件，最后交给上层的 agent loop / UI。

用一张图表示：

```text
AgentHarness / 上层代码
        │
        │  model, system, messages, tools
        ▼
AnthropicProvider.stream_response(...)
        │
        ├─ _build_messages_payload(...)        # Tau 消息 -> Anthropic JSON
        ├─ httpx.AsyncClient.stream(...)       # POST /v1/messages，读 SSE
        ├─ _parse_sse_line / _loads_object     # 拆出每一行 data:
        ├─ 处理 message_start / content_block_* / message_delta
        └─ ProviderEvent
                │
                ▼
canonicalize_provider_stream(...)
                │
                ▼
AssistantMessageEvent（Pi 风格事件，给 agent loop 和 UI 用）
```

注意这个文件**不依赖** Textual、Rich、CLI 或会话存储。它只依赖 `tau_agent` 的消息/工具模型和 `tau_ai` 内部的事件、HTTP、重试模块。这符合 Tau 的分层原则：

```text
tau_ai      provider/model streaming 层
tau_agent   portable agent harness
tau_coding  CLI、资源、技能、TUI
```

---

## 2. 文件地图


| 行号范围  | 内容                                                  | 先看什么       |
| ----------- | ------------------------------------------------------- | ---------------- |
| 1 ~ 15    | 模块说明和 import                                     | 先知道它依赖谁 |
| 17 ~ 50   | 常量：版本、最大 token、缓存断点预算                  | 看缓存和默认值 |
| 67 ~ 104  | `AnthropicProvider` 类、`__init__`、`stream_response` | 入口           |
| 105 ~ 375 | `_stream_provider_events`：核心请求/SSE 循环          | 最重要         |
| 377 ~ 385 | 懒加载 HTTP client、重试判断                          | 辅助           |
| 388 ~ 427 | 流式错误分类、`_AnthropicToolBuilder`                 | 工具调用解析   |
| 430 ~ 486 | `_build_messages_payload`：构造请求体                 | 重点           |
| 489 ~ 612 | `cache_control` 相关                                  | 重点           |
| 615 ~ 678 | `_anthropic_message`：三种消息的转换                  | 重点           |
| 681 ~ 704 | 图片、工具 schema 转换                                | 辅助           |
| 707 ~ 788 | SSE 行解析、用量合并                                  | 辅助           |

建议阅读顺序：

1. 先看 `__init__` 和 `stream_response`，知道入口在哪里；
2. 再看 `_build_messages_payload` 和 `_anthropic_message`，知道发出去的是什么；
3. 再看 `_stream_provider_events`，知道怎么收和怎么解析；
4. 最后看缓存、usage、重试这些细节。

---

## 3. 先补一点 Python 语法

这一节不是 Python 教程全文，只解释本文件里反复出现、容易卡住的语法。

### 3.1 `from __future__ import annotations`

文件第一行有效代码是：

```python
from __future__ import annotations
```

它的作用是：**把类型注解延迟成字符串**。比如：

```python
def f(x: list[AgentTool]) -> dict[str, JSONValue]:
    ...
```

在旧 Python 里，写 `list[AgentTool]` 可能要求 `AgentTool` 已经定义；开启这个 future 后，注解不会在运行时求值，只作为类型信息保存。好处是：

- 可以写前向引用，类还没定义也能注解；
- 减少运行时 import 和求值；
- 类型检查器（mypy/pyright）仍然能读懂。

注意：**它不会在运行时检查类型**。你传错类型，Python 不会因为注解而报错，除非代码自己用 `isinstance` 检查。

### 3.2 联合类型 `str | None`

`str | None` 表示“字符串，或者 None”。等价于旧写法 `Optional[str]`。

本文件里到处都是：

```python
api_key: str
base_url: str | None = None
tool_call_id: str
usage: Usage | None = None
```

`list[AgentTool]` 表示“元素是 AgentTool 的列表”，`dict[int, _AnthropicToolBuilder]` 表示“键是 int、值是工具构建器的字典”。这些只是类型说明，运行时仍然是普通的 list/dict。

### 3.3 `Literal` 和类型别名

在 `tau_ai/env.py` 里有：

```python
type CacheRetention = Literal["none", "short", "long"]

CACHE_RETENTION_NONE: CacheRetention = "none"
CACHE_RETENTION_SHORT: CacheRetention = "short"
CACHE_RETENTION_LONG: CacheRetention = "long"
```

- `Literal["none", "short", "long"]` 表示“值只能是这三个字符串之一”；
- `type CacheRetention = ...` 是 Python 3.12 的新语法（项目 `pyproject.toml` 要求 Python >= 3.12），用于定义**类型别名**，不是运行时类；
- 后面写 `cache_retention: CacheRetention = CACHE_RETENTION_SHORT`，就是让类型检查器知道这个字段只能取三个值。

### 3.4 `dataclass(frozen=True, slots=True)`

Tau 大量使用：

```python
@dataclass(frozen=True, slots=True)
class RuntimeProviderAuth:
    api_key: str
    base_url: str | None = None
    headers: Mapping[str, str] | None = None
```

`@dataclass` 会自动生成 `__init__`、`__repr__`、`__eq__`。

- `frozen=True`：创建后不能改字段，相当于只读对象；
- `slots=True`：对象不能随意添加新属性，内存更省，也能提前发现拼错的字段名；
- 默认值写在字段后面，例如 `base_url: str | None = None`。

配置类 `AnthropicConfig` 也是这种写法。它有一个小细节：`api_key` 在 `OpenAICompatibleConfig` 里用了 `field(repr=False)`，避免调试打印对象时把密钥打出来。`AnthropicConfig` 当前没有加，但阅读时要意识到“配置对象里可能有敏感信息”。

### 3.5 关键字参数分隔符 `*`

```python
def __init__(
    self,
    config: AnthropicConfig,
    *,
    client: httpx.AsyncClient | None = None,
) -> None:
    ...
```

`*` 后面的参数叫 **keyword-only arguments**：调用时必须写成 `client=...`，不能按位置传。这样写的好处：

- 防止调用者把 `True`、`None` 这类值传错位置；
- 增加可读性，看到 `client=...` 就知道这个参数是什么。

本文件里 `_build_messages_payload`、`_anthropic_message`、`_mark_cache_breakpoint` 都用了这个技巧。

### 3.6 `async` / `await` / `async with`

Anthropic 是流式 HTTP，所以整个请求是异步的。

```python
async def main() -> None:
    async with client.stream("POST", url, json=payload, headers=headers) as response:
        async for line in response.aiter_lines():
            ...
```

- `async def` 定义协程函数；调用它不会立刻执行，而是返回一个 coroutine；
- `await` 表示“这里可能等待 I/O，把控制权让给 event loop”；
- `async with` 是异步上下文管理器，退出时保证关闭响应/连接；
- `async for` 逐行读取流，每来一行就处理一行。

本文件里 `stream_response` 返回的是 `AsyncIterator[AssistantMessageEvent]`，也就是“异步迭代器”：上层用 `async for event in provider.stream_response(...)` 消费。

### 3.7 异步生成器里的 `yield` 和 `return`

`_stream_provider_events` 里面有一个内部函数：

```python
async def iterator() -> AsyncIterator[ProviderEvent]:
    ...
    yield ProviderTextDeltaEvent(delta=text)
    ...
    return

return iterator()
```

这里有两个容易混的点：

1. 内部 `iterator()` 是**异步生成器**：函数体里有 `yield`，所以调用它返回一个异步迭代器，而不是立刻执行；
2. 外层 `_stream_provider_events` 直接 `return iterator()`，把这个迭代器交给调用者。

为什么不在外层直接写 `yield`？因为外层需要先做一些同步准备（比如返回对象），再决定迭代逻辑。写成内部生成器，结构更清楚，也方便把整个流当作一个对象传递。

生成器里的 `return` 不是“返回一个值”，而是“结束这个流”。例如取消、错误、正常结束后都 `return`。

### 3.8 闭包：内部函数能用外层的变量

```python
def _stream_provider_events(...):
    async def iterator():
        client = self._get_client()
        api_key = self._config.api_key
        ...
    return iterator()
```

`iterator` 定义在 `_stream_provider_events` 里面，所以它能直接访问外层参数 `model`、`system`、`messages`、`tools`，也能访问 `self`。这就是闭包。

### 3.9 `Mapping` 和 `dict`

代码里经常写：

```python
if isinstance(message, Mapping):
    ...
```

`Mapping` 是“只读映射接口”，`dict` 是它的常见实现。用 `Mapping` 做运行时判断，意思是“只要你能按 key 取值就行”，不要求一定是 dict。SSE 解析出来的 JSON 对象是 dict，但类型上用 Mapping 更宽松。

### 3.10 海象运算符 `:=`

```python
if (value := _nonnegative_int_or_none(raw.get("input_tokens"))) is not None:
    usage.input = value
```

`:=` 叫海象运算符：**一边赋值，一边把赋值结果拿去做条件判断**。上面这行等价于：

```python
value = _nonnegative_int_or_none(raw.get("input_tokens"))
if value is not None:
    usage.input = value
```

### 3.11 f-string、`removeprefix`、`setdefault`

```python
url = f"{base_url.rstrip('/')}/messages"
data = line.removeprefix("data:").strip()
builder = tool_builders.setdefault(index, _AnthropicToolBuilder())
```

- `f"..."` 把表达式嵌进字符串；
- `removeprefix("data:")` 只在开头匹配时删除，不会误删中间的内容；
- `setdefault(key, default)` 表示“如果 key 不存在就放默认值，然后返回这个 key 对应的值”，常用于“取或创建”。

### 3.12 字典解包 `**` 和 `cast`

```python
headers = {
    "anthropic-version": ANTHROPIC_VERSION,
    "content-type": "application/json",
    **(dict(self._config.headers or {})),
    **auth_headers,
}
```

`**dict` 把字典里的键值展开到新字典里。后面的同名 key 会覆盖前面的。

`cast("JSONValue", payload_messages)` 只是给类型检查器看的，运行时什么都不做，相当于“我保证这个值符合 JSONValue”。

### 3.13 `frozenset`、`del`、`assert`

```python
CACHEABLE_BLOCK_TYPES = frozenset({"text", "image", "tool_result"})
del session_id
assert isinstance(block, TextContent)
```

- `frozenset` 是不可变集合，适合做“允许的类型集合”；
- `del session_id` 表示“这个参数我故意不用”，避免 linter 报未使用；
- `assert` 是运行时检查，失败会抛 `AssertionError`；生产代码里一般只用于“绝不应该发生”的内部不变量。

### 3.14 `Callable[[], Awaitable[T]]` 是什么

这是理解 `credential_resolver` 的关键：

```python
type RuntimeProviderAuthResolver = Callable[[], Awaitable[RuntimeProviderAuth]]
```

拆开看：

- `Callable[[], T]`：一个“不接受参数、返回 T”的可调用对象；
- `Awaitable[T]`：一个“可以 await、await 后得到 T”的对象；
- 合起来：**一个无参可调用对象，调用后得到一个可以 await 的东西，await 后得到 `RuntimeProviderAuth`**。

它不一定是普通函数，也可以是：

- `async def resolver() -> RuntimeProviderAuth: ...`；
- 一个类实例，类里定义了 `async def __call__(self) -> RuntimeProviderAuth: ...`；
- 一个实现了 `__call__` 的对象。

本文件里的 `OAuthRuntimeCredentialResolver` 就是第三种：类实例，但它实现了 `async def __call__`，所以可以写成 `await resolver()`。

---

## 4. `AnthropicProvider` 的生命周期

### 4.1 构造

```python
class AnthropicProvider:
    def __init__(
        self,
        config: AnthropicConfig,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._client = client
        self._owns_client = client is None
```

关键点：

- 构造函数**不解析密钥、不刷新 token、不发请求**，只是保存配置；
- `client` 可以由外部注入（测试时很方便），也可以不传；
- `_owns_client = client is None`：如果 client 是外面传的，provider 不负责关闭；如果是自己创建的，`aclose` 时负责关闭。

### 4.2 关闭

```python
async def aclose(self) -> None:
    if self._client is not None and self._owns_client:
        await self._client.aclose()
        self._client = None
```

这是很常见的“资源所有权”写法：谁创建，谁关闭。

### 4.3 公开入口 `stream_response`

```python
def stream_response(
    self,
    *,
    model: str,
    system: str,
    messages: list[AgentMessage],
    tools: list[AgentTool],
    signal: CancellationToken | None = None,
    session_id: str | None = None,
) -> AsyncIterator[AssistantMessageEvent]:
    del session_id
    raw = self._stream_provider_events(
        model=model, system=system, messages=messages, tools=tools, signal=signal
    )
    return canonicalize_provider_stream(
        raw, api="anthropic-messages", provider="anthropic", model=model
    )
```

这里做了三件事：

1. 忽略 `session_id`：这是上层接口统一带上的参数，Anthropic provider 当前不需要；
2. 调用内部 `_stream_provider_events` 得到“provider 事件”；
3. 用 `canonicalize_provider_stream` 把“provider 事件”翻译成 Pi 风格的 `AssistantMessageEvent`。

为什么要中间多一层事件？因为 Tau 内部不同 provider 的解析器历史不一样，`canonicalize_provider_stream` 是一个过渡桥：provider 内部可以先产出比较原始的事件，桥再接成上层统一的 Pi 事件。

### 4.4 HTTP client 懒加载

```python
def _get_client(self) -> httpx.AsyncClient:
    if self._client is None:
        self._client = create_async_client(timeout=self._config.timeout_seconds)
    return self._client
```

第一次请求时才创建 client，叫“懒加载”。好处是构造 provider 时不会产生网络资源；测试时可以注入 fake client。

### 4.5 重试判断

```python
def _should_retry(self, attempt: int, *, status_code: int | None = None) -> bool:
    if attempt >= self._config.max_retries:
        return False
    return status_code is None or status_code in {408, 409, 425, 429} or status_code >= 500
```

- 达到最大重试次数就不重试；
- 没有状态码时（例如网络异常）默认允许重试；
- HTTP 408/409/425/429 和 5xx 允许重试；
- 其他 4xx（比如 401、403、404）不重试，直接报错。

---

## 5. 重点：`credential_resolver` 是怎么初始化的

这是最容易看不懂的地方。先给结论：

> `credential_resolver` **不是 `anthropic.py` 里初始化的**。`anthropic.py` 只是“使用”它：配置里有就每请求调用一次，没有就直接用 `config.api_key`。真正的初始化发生在 `tau_coding/provider_runtime.py` 创建 provider 的时候。

### 5.1 它是什么

在 `tau_ai/env.py` 中：

```python
@dataclass(frozen=True, slots=True)
class RuntimeProviderAuth:
    api_key: str
    base_url: str | None = None
    headers: Mapping[str, str] | None = None

type RuntimeProviderAuthResolver = Callable[[], Awaitable[RuntimeProviderAuth]]
```

在 `AnthropicConfig` 中：

```python
@dataclass(frozen=True, slots=True)
class AnthropicConfig:
    api_key: str
    bearer_auth: bool = False
    base_url: str = DEFAULT_ANTHROPIC_BASE_URL
    headers: Mapping[str, str] | None = None
    ...
    oauth_system_prompt: str | None = None
    cache_retention: CacheRetention = CACHE_RETENTION_SHORT
    cache_control_on_tools: bool = True
    credential_resolver: RuntimeProviderAuthResolver | None = None
```

所以 `credential_resolver` 有两种状态：

- `None`：静态密钥模式。`anthropic.py` 直接用 `config.api_key`；
- 非 `None`：每次请求前调用它，拿到最新的 `RuntimeProviderAuth`，覆盖 api_key / base_url / headers。

它**不是字符串密钥**，也不是 provider 的方法，而是一个“可调用对象”。

这也体现了分层：`tau_ai` 只定义通用的 `RuntimeProviderAuthResolver` 类型，不 import `tau_coding`；具体的 OAuth 实现由应用层创建并注入。

### 5.2 初始化路径 A：普通 API Key

调用链大致是：

```text
create_model_provider(provider, credential_store=...)
  └─ _oauth_credential(...) 返回 None
  └─ anthropic_config_from_provider(...)
        └─ _api_key_from_provider(...)
              ├─ 先查 credential store 里的 API key
              ├─ 再查 credential store 里的 OAuth access（如果有）
              └─ 再查环境变量 provider.api_key_env
  └─ AnthropicProvider(config)
```

此时 `credential_resolver` 保持默认值 `None`。`anthropic.py` 走这条分支：

```python
api_key = self._config.api_key
base_url = self._config.base_url
auth_headers: dict[str, str] = {}
```

请求头最后是：

```python
headers["x-api-key"] = api_key
```

所以 API key 模式不需要 resolver。

### 5.3 初始化路径 B：Anthropic 订阅 OAuth

`create_model_provider` 在 `provider_runtime.py` 里先检查有没有存好的 OAuth credential：

```python
credentials = credential_store or FileCredentialStore()

if isinstance(provider, AnthropicProviderConfig):
    credential = _oauth_credential(provider, credentials)
    config = anthropic_config_from_provider(
        provider,
        credential_reader=credentials,
        model=model,
        thinking_level=thinking_level,
    )
    if credential is not None:
        runtime_auth = _required_oauth_provider(provider.name).runtime_auth(credential)
        oauth_retention, _ = anthropic_cache_settings(provider, model, oauth=True)
        config = replace(
            config,
            api_key=runtime_auth.api_key,
            bearer_auth=True,
            headers={**dict(config.headers or {}), **dict(runtime_auth.headers or {})},
            oauth_system_prompt="You are Claude Code, Anthropic's official CLI for Claude.",
            cache_retention=oauth_retention,
            credential_resolver=OAuthRuntimeCredentialResolver(
                provider,
                credential_store=credentials,
            ),
        )
    return AnthropicProvider(config)
```

这段代码是理解初始化的核心：

1. `_oauth_credential` 从 `FileCredentialStore` 读取名为 `anthropic` 的 OAuth 凭据；
2. 如果读到了，`OAuthRuntimeCredentialResolver(provider, credential_store=credentials)` 被创建；
3. 用 `dataclasses.replace` 生成一份新配置，把 resolver 塞进 `credential_resolver`；
4. 同时设置：
   - `bearer_auth=True`；
   - `oauth_system_prompt`（OAuth 模式需要带上 Claude Code 身份提示）；
   - `cache_retention=oauth_retention`（订阅 OAuth 通常用 1 小时缓存 TTL）；
   - 初始 `api_key` 和 `headers`（方便第一次请求前就有东西可用）。

注意：`dataclasses.replace` 不会修改原对象（`frozen=True`），而是创建一个新对象。这是“不可变配置”的常见写法。

### 5.4 初始化路径 C：OpenAI-compatible 网关上的 Anthropic 协议

有些 provider（例如 Copilot 网关、某些代理）类型是 `openai-compatible`，但模型 API 选的是 `anthropic-messages`。`provider_runtime.py` 会先按 OpenAI-compatible 配置处理，如果发现是 OAuth，就创建 resolver：

```python
if credential is not None:
    runtime_auth = _required_oauth_provider(provider.name).runtime_auth(credential)
    compatible_config = replace(
        compatible_config,
        api_key=runtime_auth.api_key,
        base_url=runtime_auth.base_url or compatible_config.base_url,
        headers={
            **dict(compatible_config.headers or {}),
            **dict(runtime_auth.headers or {}),
        },
        credential_resolver=OAuthRuntimeCredentialResolver(
            provider,
            credential_store=credentials,
        ),
    )

if selected_api == "anthropic-messages":
    anthropic_config = AnthropicConfig(
        ...
        bearer_auth=True,
        credential_resolver=compatible_config.credential_resolver,
        ...
    )
    return AnthropicProvider(anthropic_config)
```

也就是说：resolver 在 OpenAI-compatible 分支里先建好，然后在切换到 Anthropic 协议时**原样复制**过去。

如果网关的 `selected_api == "anthropic-messages"` 但没有 OAuth 凭据，代码会抛出 `ProviderConfigError`，提示这类模型需要 OAuth，不会静默退回 API key。

### 5.5 `OAuthRuntimeCredentialResolver` 内部做了什么

看 `provider_runtime.py`：

```python
class OAuthRuntimeCredentialResolver:
    """Refresh provider-neutral OAuth credentials immediately before a request."""

    def __init__(
        self,
        provider: ProviderConfig,
        *,
        credential_store: FileCredentialStore,
    ) -> None:
        self._provider = provider
        self._credential_store = credential_store

    async def __call__(self) -> RuntimeProviderAuth:
        credential_name = self._provider.credential_name
        if credential_name is None:
            raise RuntimeError(...)
        oauth_provider = _required_oauth_provider(self._provider.name)
        async with _refresh_lock(credential_name):
            credential = self._credential_store.get_oauth(credential_name)
            if credential is None:
                raise RuntimeError(...)
            refreshed = await oauth_provider.refresh(credential)
            if refreshed != credential:
                self._credential_store.set_oauth(credential_name, refreshed)
        auth = oauth_provider.runtime_auth(refreshed)
        return RuntimeProviderAuth(
            api_key=auth.api_key,
            base_url=auth.base_url,
            headers=auth.headers,
        )
```

逐步解释：

1. `__init__` 只保存 provider 和 credential store，不刷新、不联网；
2. `__call__` 是 `async` 的，所以可以被 `await resolver()`；
3. 先用 `_refresh_lock(credential_name)` 加锁；
4. **在锁内重新读 store**：如果另一个并发请求刚刚刷新完，这里会读到新 token，避免重复刷新；
5. `oauth_provider.refresh(credential)`：如果没过期就原样返回，过期才刷新；
6. 如果刷新后的对象和原来不同，写回 store；
7. `oauth_provider.runtime_auth(refreshed)` 生成请求需要的 api_key / base_url / headers；
8. 最后包装成 Tau 通用的 `RuntimeProviderAuth`。

### 5.6 为什么需要锁

OAuth 的 refresh token 经常是“一次性”的：刷新成功后旧 refresh token 就失效。如果两个并发请求同时发现 access token 过期，它们会同时拿同一个 refresh token 去刷新，结果一个成功、一个失败，甚至把磁盘上的凭据写坏。

所以代码用了一个按“凭据名”区分的锁：

```python
_REFRESH_LOCKS: MutableMapping[AbstractEventLoop, dict[str, asyncio.Lock]] = WeakKeyDictionary()

def _refresh_lock(credential_name: str) -> asyncio.Lock:
    locks = _REFRESH_LOCKS.setdefault(get_running_loop(), {})
    lock = locks.get(credential_name)
    if lock is None:
        lock = asyncio.Lock()
        locks[credential_name] = lock
    return lock
```

另外注意锁是按 event loop 缓存的，因为 `asyncio.Lock` 绑定到创建它的 event loop；跨 loop 复用会出问题。

### 5.7 Anthropic OAuth 的 `runtime_auth` 返回什么

`oauth_anthropic.py` 里：

```python
def runtime_auth(self, credential: OAuthCredential) -> OAuthRuntimeAuth:
    return OAuthRuntimeAuth(
        api_key=credential.access,
        headers={
            "Authorization": f"Bearer {credential.access}",
            "anthropic-beta": "claude-code-20250219,oauth-2025-04-20",
            "user-agent": "claude-cli/tau",
            "x-app": "cli",
        },
    )
```

所以 OAuth 模式下：

- `api_key` 是 access token；
- 请求头用 `Authorization: Bearer ...`，不是 `x-api-key`；
- 还会带上 Anthropic 的 beta 头和 Claude CLI 身份头。

### 5.8 `anthropic.py` 里怎么使用 resolver

核心就这几行（约 132 ~ 150 行）：

```python
client = self._get_client()
api_key = self._config.api_key
base_url = self._config.base_url
auth_headers: dict[str, str] = {}

if self._config.credential_resolver is not None:
    auth = await self._config.credential_resolver()
    api_key = auth.api_key
    if auth.base_url is not None:
        base_url = auth.base_url.rstrip("/")
        if not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"
    auth_headers.update(auth.headers or {})

payload = _build_messages_payload(...)

headers = {
    "anthropic-version": ANTHROPIC_VERSION,
    "content-type": "application/json",
    **(dict(self._config.headers or {})),
    **auth_headers,
}

if self._config.bearer_auth:
    headers.setdefault("Authorization", f"Bearer {api_key}")
else:
    headers["x-api-key"] = api_key

url = f"{base_url.rstrip('/')}/messages"
```

关键细节：

- resolver 是**请求前**调用的，不是构造时；
- `auth.base_url` 如果存在，会覆盖配置里的 base_url；如果它不以 `/v1` 结尾，就补上 `/v1`；
- `auth.headers` 合并进最终 headers，且优先级高于 `config.headers`；
- `bearer_auth=True` 时用 `Authorization: Bearer ...`；否则用 `x-api-key`；
- 最终 URL 是 `base_url + /messages`，所以 base_url 应该是 `.../v1`。

### 5.9 一张时序图

```text
创建阶段（tau_coding/provider_runtime.py）
────────────────────────────────────────────
create_model_provider()
  ├─ 没有 OAuth 凭据
  │    └─ AnthropicConfig(credential_resolver=None)
  │         └─ anthropic.py 直接用 config.api_key + x-api-key
  │
  └─ 有 OAuth 凭据
       ├─ OAuthRuntimeCredentialResolver(provider, credential_store)
       │    （只保存两个引用，不做 I/O）
       └─ replace(config, credential_resolver=resolver, bearer_auth=True, ...)
            └─ AnthropicProvider(config)

请求阶段（tau_ai/anthropic.py）
────────────────────────────────────────────
provider.stream_response(...)
  └─ _stream_provider_events(...)
       └─ await config.credential_resolver()
            ├─ 加刷新锁
            ├─ 读 FileCredentialStore
            ├─ refresh OAuth token（必要时）
            ├─ 写回 store
            └─ runtime_auth -> RuntimeProviderAuth(api_key, base_url, headers)
       └─ 用新 auth 覆盖请求参数并发 HTTP
```

### 5.10 一个最小示例：手动注入 resolver

如果测试或自定义场景不想用 `create_model_provider`，也可以自己写一个 resolver：

```python
from tau_ai.env import AnthropicConfig, RuntimeProviderAuth
from tau_ai.anthropic import AnthropicProvider

async def my_resolver() -> RuntimeProviderAuth:
    return RuntimeProviderAuth(
        api_key="sk-test",
        base_url="https://api.anthropic.com/v1",
        headers={"x-custom": "1"},
    )

config = AnthropicConfig(
    api_key="placeholder",          # 字段仍必填；请求时会被 resolver 覆盖
    credential_resolver=my_resolver,
)
provider = AnthropicProvider(config)
```

注意：

- `api_key` 字段是必填的，即使 resolver 会覆盖它，也要给一个占位值；
- 也可以是实现了 `async def __call__` 的类实例；
- resolver 抛异常时，请求失败，不会自动回退到 `config.api_key`。

### 5.11 常见误解


| 误解                                                | 实际                                                                  |
| ----------------------------------------------------- | ----------------------------------------------------------------------- |
| `credential_resolver` 是 `AnthropicProvider` 的方法 | 不是，它是 `AnthropicConfig` 的字段，类型是可调用对象                 |
| resolver 在构造 provider 时就把 token 解析好        | 不是，它在每次请求前才 `await`，为了拿到最新 token                    |
| resolver 就是 API key 字符串                        | 不是，它返回 `RuntimeProviderAuth` 对象                               |
| 设置了 resolver 后 `config.api_key` 就完全没意义    | 不完全对：字段仍必填；resolver 返回的 key 会覆盖它，但它是兜底/占位   |
| OAuth 也发 `x-api-key`                              | 不，OAuth 走 `bearer_auth=True`，发 `Authorization: Bearer ...`       |
| resolver 只刷新一次                                 | 不是，每次请求都调用；是否真正刷新由 `OAuthProvider.refresh` 判断过期 |

---

## 6. 请求体是怎么构造的

### 6.1 `_build_messages_payload`

签名：

```python
def _build_messages_payload(
    *,
    model: str,
    system: str,
    messages: list[AgentMessage],
    oauth_system_prompt: str | None = None,
    tools: list[AgentTool],
    max_tokens: int | None = None,
    thinking_budget_tokens: int | None = None,
    thinking_effort: str | None = None,
    thinking_mode: str = "budget",
    supports_images: bool = False,
    cache_retention: CacheRetention = CACHE_RETENTION_SHORT,
    cache_control_on_tools: bool = True,
) -> dict[str, JSONValue]:
```

它做的事：

1. `max_tokens = max_tokens or DEFAULT_MAX_TOKENS`；
2. 如果启用了 thinking budget，保证 `max_tokens` 至少比 thinking budget 多 1024；
3. 把每条 Tau 消息转成 Anthropic 消息；
4. 丢弃“assistant 但内容为空”的轮次（Anthropic 不接受空 assistant content）；
5. 加缓存断点；
6. 组装 `model/max_tokens/stream/system/messages`；
7. 根据 `thinking_mode` 加 `thinking` / `output_config`；
8. 有工具时加 `tools`，只在最后一个工具上挂 `cache_control`。

### 6.2 thinking 的三种模式

```python
if thinking_mode == "disabled":
    payload["thinking"] = {"type": "disabled"}
elif thinking_mode == "adaptive" and thinking_effort is not None:
    payload["thinking"] = {"type": "adaptive", "display": "summarized"}
    payload["output_config"] = {"effort": thinking_effort}
elif thinking_budget_tokens is not None:
    payload["thinking"] = {
        "type": "enabled",
        "budget_tokens": thinking_budget_tokens,
    }
```

- `disabled`：明确告诉模型不要 thinking；
- `adaptive`：让模型自适应，并给出 effort；
- `budget`：给一个明确的 thinking token 预算。

注意 `max_tokens` 和 `thinking budget` 的关系：thinking 也消耗输出 token，所以代码会把 `max_tokens` 抬高到至少 `budget + 1024`，避免预算被挤爆。

### 6.3 `_anthropic_message`：三种 Tau 消息

```python
def _anthropic_message(message: AgentMessage, *, supports_images: bool):
```

它按类型分支：

#### UserMessage

```python
if isinstance(message, UserMessage):
    text, images = text_and_images(
        message.content,
        supports_images=supports_images,
        image_placeholder=NON_VISION_USER_IMAGE_PLACEHOLDER,
    )
    if not images:
        return {"role": "user", "content": text}
    user_content = []
    if text:
        user_content.append({"type": "text", "text": text})
    user_content.extend(_anthropic_image(image) for image in images)
    return {"role": "user", "content": user_content}
```

- 没有图片时，content 直接是字符串，更短；
- 有图片时，content 变成 block 数组：一个 text block + 多个 image block；
- 如果模型不支持图片，`text_and_images` 会把图片换成占位文字。

#### AssistantMessage

```python
if isinstance(message, AssistantMessage):
    content = []
    for block in message.content:
        if isinstance(block, TextContent):
            content.append({"type": "text", "text": block.text})
        elif isinstance(block, ThinkingContent):
            if message.api != "anthropic-messages":
                continue
            thinking = {"type": "thinking", "thinking": block.thinking}
            if block.thinking_signature is not None:
                thinking["signature"] = block.thinking_signature
            content.append(thinking)
        elif isinstance(block, ToolCall):
            content.append({
                "type": "tool_use",
                "id": portable_tool_call_id(block.id),
                "name": block.name,
                "input": block.arguments,
            })
    return {"role": "assistant", "content": content}
```

要点：

- `message.api != "anthropic-messages"` 时不回放 thinking。因为 OpenAI/Google 的 thinking 签名对 Anthropic 无意义，回放会导致校验失败；
- `portable_tool_call_id` 把 provider 原生 id 规范成安全格式，避免不同 provider 的字符集/长度限制；
- `tool_use` 的 `input` 是工具参数对象。

#### ToolResultMessage

```python
if isinstance(message, ToolResultMessage):
    text, images = text_and_images(...)
    result_content = []
    if text:
        result_content.append({"type": "text", "text": text})
    result_content.extend(_anthropic_image(image) for image in images)
    return {
        "role": "user",
        "content": [{
            "type": "tool_result",
            "tool_use_id": portable_tool_call_id(message.tool_call_id),
            "content": result_content,
            "is_error": bool(message.is_error),
        }],
    }
```

工具结果在 Anthropic 协议里是 **user 消息里的 tool_result block**，不是单独的 role。图片也放在 tool_result 的 content 里。

### 6.4 图片和工具 schema

```python
def _anthropic_image(image: ImageContent) -> dict[str, JSONValue]:
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": image.mime_type,
            "data": image.data,
        },
    }
```

Anthropic 的图片格式就是 base64 + media_type。

```python
def _anthropic_tool(tool: AgentTool, *, cache_control=None):
    payload = {
        "name": tool.name,
        "description": tool.description,
        "input_schema": dict(tool.input_schema),
    }
    if cache_control is not None:
        payload["cache_control"] = dict(cache_control)
    return payload
```

工具 schema 直接来自 `AgentTool.input_schema`。

---

## 7. 缓存断点：cache_control 是怎么加的

### 7.1 Anthropic 的预算

Anthropic 一个请求最多 4 个缓存断点。代码这样分配：

```python
MAX_CACHE_BREAKPOINTS = 4
SYSTEM_CACHE_BREAKPOINTS = 1
TOOLS_CACHE_BREAKPOINTS = 1
MESSAGE_CACHE_BREAKPOINTS = (
    MAX_CACHE_BREAKPOINTS - SYSTEM_CACHE_BREAKPOINTS - TOOLS_CACHE_BREAKPOINTS
)
```

也就是：

- system 1 个；
- tools 1 个；
- messages 2 个（本次请求尾部 + 上一次请求边界）。

### 7.2 `_cache_control`：none / short / long

```python
def _cache_control(cache_retention: CacheRetention):
    if cache_retention == CACHE_RETENTION_NONE:
        return None
    if cache_retention == CACHE_RETENTION_LONG:
        return {"type": "ephemeral", "ttl": CACHE_TTL_LONG}
    return {"type": "ephemeral"}
```

- `none`：完全不发 `cache_control`；
- `short`：发 `{"type": "ephemeral"}`，用 provider 默认 TTL；
- `long`：发 `{"type": "ephemeral", "ttl": "1h"}`，请求 1 小时 TTL。

注意：`cache_control` 是**请求侧**字段。响应里不会出现 `cache_control`，只会通过 usage 里的 `cache_creation_input_tokens` / `cache_read_input_tokens` 告诉你缓存读写量。

### 7.3 system 的断点

```python
def _anthropic_system(system, oauth_system_prompt, cache_control):
    ...
    blocks = []
    if oauth_system_prompt:
        blocks.append({"type": "text", "text": oauth_system_prompt})
    if system:
        blocks.append({"type": "text", "text": system})
    if not blocks:
        return system
    blocks[-1]["cache_control"] = dict(cache_control)
    return blocks
```

只给**最后一块**挂断点。因为缓存是前缀缓存，给前一块挂断点会浪费一个名额，而且后一块已经覆盖了它。

### 7.4 messages 的断点

```python
def _apply_message_cache_breakpoints(messages, cache_control):
    if cache_control is None or not messages:
        return
    indexes = {len(messages) - 1}
    boundary = _previous_request_boundary(messages)
    if boundary is not None:
        indexes.add(boundary)
    for index in indexes:
        _mark_cache_breakpoint(messages[index], cache_control)
```

它标记两个位置：

1. 当前消息列表的最后一条；
2. 上一次请求结束的位置（由 `_previous_request_boundary` 找出）。

为什么要两个？因为 Anthropic 在某个断点向后回溯最多 20 个 block。一轮工具调用会追加很多 block；如果只标最后一条，可能回溯不到上一次请求的缓存前缀，导致缓存读不中。多标一个上一次的边界，相当于多开一个回溯窗口。

### 7.5 `_mark_cache_breakpoint` 的细节

```python
def _mark_cache_breakpoint(message, cache_control):
    if message.get("role") != "user":
        return
    content = message.get("content")
    if isinstance(content, str):
        if not content:
            return
        message["content"] = [
            {"type": "text", "text": content, "cache_control": dict(cache_control)}
        ]
        return
    ...
    last_block = content[-1]
    if last_block.get("type") not in CACHEABLE_BLOCK_TYPES:
        return
    if last_block.get("type") == "tool_result":
        inner = last_block.get("content")
        if isinstance(inner, list) and not inner:
            return
    last_block["cache_control"] = dict(cache_control)
```

要点：

- 只给 user 消息挂断点（Anthropic 的缓存断点通常放在 user 内容尾部）；
- 字符串 content 会改写成 block 数组，才能挂字段；
- 空 text / 空 tool_result 不挂，避免 API 拒绝；
- `dict(cache_control)` 每次都复制一份，避免多个位置共享同一个 dict 对象，后续修改互相影响。

---

## 8. SSE 流式解析

### 8.1 先拆行

```python
def _parse_sse_line(line: str) -> str | None:
    line = line.strip()
    if not line or not line.startswith("data:"):
        return None
    data = line.removeprefix("data:").strip()
    return data or None
```

Anthropic 的 SSE 一行可能是：

```text
event: content_block_delta
data: {"type":"content_block_delta",...}
```

这个函数只看 `data:` 行，忽略 `event:`、`ping` 和空行。因为 JSON 里自带 `"type"`，所以不需要依赖 `event:` 行。

### 8.2 把 JSON 变成 dict

```python
def _loads_object(text: str) -> dict[str, Any] | None:
    try:
        value = loads(text)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None
```

解析失败或不是对象时返回 `None`，调用方会把它当作“无效 chunk”。

### 8.3 主循环处理的事件

在 `_stream_provider_events` 里：

```python
event_type = chunk.get("type")
```

然后按类型分支：


| Anthropic 事件        | 代码做什么                                         |
| ----------------------- | ---------------------------------------------------- |
| `message_start`       | 从 `message.usage` 初始化 `Usage`                  |
| `content_block_start` | 如果是 `tool_use`，创建工具构建器，记录 id/name    |
| `content_block_delta` | 处理 text/thinking/signature/input_json 四种 delta |
| `message_delta`       | 记录 stop_reason，合并最终 usage                   |
| `error`               | 判断是否可重试；不可重试就发 `ProviderErrorEvent`  |
| `ping`                | 忽略                                               |
| `content_block_stop`  | 目前不需要额外处理                                 |

### 8.4 四种 delta

```python
if delta_type == "text_delta":
    text = _string_or_empty(delta.get("text"))
    if text:
        emitted_content = True
        content_parts.append(text)
        yield ProviderTextDeltaEvent(delta=text)
elif delta_type == "thinking_delta":
    thinking = _string_or_empty(delta.get("thinking"))
    if thinking:
        emitted_content = True
        thinking_parts.append(thinking)
        yield ProviderThinkingDeltaEvent(delta=thinking)
elif delta_type == "signature_delta":
    signature = _string_or_empty(delta.get("signature"))
    if signature:
        thinking_signature = f"{thinking_signature or ''}{signature}"
elif delta_type == "input_json_delta":
    index = int(chunk.get("index", 0))
    builder = tool_builders.setdefault(index, _AnthropicToolBuilder())
    builder.arguments_parts.append(_string_or_empty(delta.get("partial_json")))
    emitted_content = True
```

- text delta 直接 yield 给上层，同时累积到 `content_parts`；
- thinking delta 同理，累积到 `thinking_parts`；
- signature delta 可能分多段到达，所以字符串拼接；
- tool 参数是**流式 JSON 片段**，先存到 `arguments_parts`，最后一次性解析。

### 8.5 `_AnthropicToolBuilder`

```python
class _AnthropicToolBuilder:
    def __init__(self):
        self.id = ""
        self.name = ""
        self.arguments_parts = []

    def build(self, index: int) -> ToolCall:
        arguments_text = "".join(self.arguments_parts)
        arguments = _loads_object(arguments_text) if arguments_text else {}
        if arguments is None:
            arguments = {"_raw_arguments": arguments_text}
        return ToolCall(
            id=self.id or f"tool-call-{index}",
            name=self.name,
            arguments=arguments,
        )
```

为什么参数要拼起来再解析？因为 Anthropic 的 `input_json_delta` 是分段发送的，比如：

```text
partial_json: {"path"
partial_json: ": "C:\\..."
partial_json: "}
```

一次性 `json.loads` 会失败，所以先累积，最后再解析。如果最后仍然不是合法 JSON，就保留成 `{"_raw_arguments": ...}`，让上层能看到原始文本，而不是直接丢失。

### 8.6 组装最终 AssistantMessage

```python
tool_calls = [
    builder.build(index) for index, builder in sorted(tool_builders.items())
]
for tool_call in tool_calls:
    yield ProviderToolCallEvent(tool_call=tool_call)

content = assistant_content("".join(content_parts), tool_calls)
if thinking_parts:
    content.insert(
        0,
        ThinkingContent(
            thinking="".join(thinking_parts),
            thinking_signature=thinking_signature,
        ),
    )
yield ProviderResponseEndEvent(
    message=AssistantMessage(content=content, usage=usage or Usage()),
    finish_reason=finish_reason,
)
```

顺序是：

1. thinking 放在最前面；
2. 然后是 text；
3. 然后是 tool_use。

`assistant_content` 会处理 text 和 tool_calls 的组装；thinking 单独 insert 到最前面。

---

## 9. usage 统计

Anthropic 流式响应里 usage 可能分两处出现：

- `message_start.message.usage`：输入侧统计；
- `message_delta.usage`：结束时统计。

代码先构造：

```python
def _usage_from_message_start(raw):
    ...
    usage = Usage(
        input=input_tokens,
        output=...,
        cache_read=cache_read,
        cache_write=cache_write,
        cache_write_1h=cache_write_1h,
    )
    usage.total_tokens = usage.input + usage.output + usage.cache_read + usage.cache_write
    return usage
```

再用：

```python
def _apply_message_delta_usage(usage, raw):
    ...
    if (value := _nonnegative_int_or_none(raw.get("input_tokens"))) is not None:
        usage.input = value
    if (value := _nonnegative_int_or_none(raw.get("output_tokens"))) is not None:
        usage.output = value
    if (value := _nonnegative_int_or_none(raw.get("cache_read_input_tokens"))) is not None:
        usage.cache_read = value
    if (value := _nonnegative_int_or_none(raw.get("cache_creation_input_tokens"))) is not None:
        usage.cache_write = value
    ...
    usage.total_tokens = ...
    return usage
```

关键规则：

- **只覆盖 provider 真正报告的字段**（非 None、非负数）；
- `input_tokens` 不包含缓存读写，缓存是单独字段；
- `total_tokens = input + output + cache_read + cache_write`；
- 有些网关 `message_start` 全是 0，最终以 `message_delta` 为准；有些网关两处都有真实值。

---

## 10. 错误与重试

### 10.1 HTTP 错误

当 `response.status_code >= 400`：

- 读取响应体；
- 如果 `_should_retry` 返回 true，yield 一个 `ProviderRetryEvent`，等待后继续；
- 否则 yield `ProviderErrorEvent` 并结束。

### 10.2 流内 error 事件

Anthropic 可能在 SSE 里发：

```json
{"type":"error","error":{"type":"overloaded_error","message":"..."}}
```

代码只把这三类当可重试：

```python
_TRANSIENT_ANTHROPIC_STREAM_ERROR_TYPES = frozenset({
    "api_error",
    "overloaded_error",
    "rate_limit_error",
})
```

而且只有在 `not emitted_content` 时才重试。因为已经开始输出内容后重试，会导致上层看到重复文本。这个判断很重要：

```python
if (
    not emitted_content
    and self._should_retry(attempt)
    and _retryable_anthropic_stream_error(error_type)
):
    stream_error = chunk
    break
```

### 10.3 网络异常

```python
except RETRYABLE_TRANSPORT_ERRORS as exc:
    if not emitted_content and self._should_retry(attempt):
        ...
        yield provider_retry_event(...)
        attempt += 1
        if not await wait_for_retry(delay, signal=signal):
            return
        continue
    yield ProviderErrorEvent(message=str(exc), ...)
    return
```

同样：

- 只有没输出内容才重试；
- `wait_for_retry` 如果因为取消返回 false，就直接结束；
- 不能重试时，把异常转成 `ProviderErrorEvent`。

---

## 11. 和上层的关系

`stream_response` 返回的是 `AssistantMessageEvent`，上层 agent loop 消费这些事件：

- `AssistantStartEvent`
- `TextStartEvent` / `TextDeltaEvent` / `TextEndEvent`
- `ThinkingStartEvent` / `ThinkingDeltaEvent` / `ThinkingEndEvent`
- `ToolCallStartEvent` / `ToolCallEndEvent`
- `AssistantDoneEvent` / `AssistantErrorEvent`

`canonicalize_provider_stream` 做的是“内部 provider 事件 → Pi 风格事件”的翻译。这样：

- `anthropic.py` 不需要知道 UI；
- agent harness 只依赖稳定的 Pi 事件；
- 未来换 provider 或改解析器时，上层不用跟着改。

---

## 12. 建议的阅读顺序

如果你是第一次读，建议这样：

1. `AnthropicConfig` 和 `RuntimeProviderAuth`（在 `tau_ai/env.py`）；
2. `AnthropicProvider.__init__` / `stream_response`；
3. `_build_messages_payload` + `_anthropic_message`；
4. `_stream_provider_events` 的 SSE 主循环；
5. `_usage_from_message_start` / `_apply_message_delta_usage`；
6. `_cache_control` / `_apply_message_cache_breakpoints`；
7. 最后回到 `tau_coding/provider_runtime.py` 看 `OAuthRuntimeCredentialResolver`。

---

## 13. 怎么验证

相关测试：

```bash
uv run pytest tests/test_provider_runtime.py tests/test_prompt_caching.py tests/test_anthropic_usage.py -q
```

重点测试：

- `test_create_model_provider_uses_anthropic_oauth_runtime_auth`：确认 OAuth 模式下 resolver 不为 None、`bearer_auth=True`、headers 里有 Authorization；
- `test_anthropic_api_key_auth_keeps_the_default_cache_retention`：确认 API key 模式默认 short cache；
- `test_provider_compat_can_re_enable_cache_breakpoints_on_a_gateway`：确认网关可以显式打开 cache_control；
- `test_anthropic_usage.py`：确认 message_start / message_delta 的 usage 合并逻辑。

---

## 14. 一句话总结

`anthropic.py` 本身不负责“密钥从哪里来”，它只负责：

> 如果 config 里给了 `credential_resolver`，就在每次请求前 `await` 它拿最新 auth；否则直接用 `config.api_key`。

resolver 的创建在 `tau_coding/provider_runtime.py`：API key 模式不创建；OAuth 模式创建 `OAuthRuntimeCredentialResolver`，把它塞进 `AnthropicConfig`。它内部用锁 + 刷新 + `runtime_auth` 保证每次请求拿到的是可用的 token 和正确的请求头。
