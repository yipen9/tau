# Tau 源码深度架构与实战学习手册（完整 Markdown + Mermaid 架构图版）

> **源码仓库**：`https://github.com/yipen9/tau`  
> **覆盖范围**：Phase 0 零基础导读 至 Phase 28 Headless JSON-RPC（全 6 篇）  
> **内容特色**：Python 3.12+ 前置速通 · 四步从 0 复刻 Mini-Tau · 184 处核心类/方法中文注释 · **11 张高清 Mermaid 架构与流程图**（支持 GitHub / Obsidian / Typora / VS Code 直接渲染）

## 全书目录与架构图索引

### 核心篇目导航
- **第一篇：核心基础与智能体大脑（Phase 0–4）** — 三层架构、Python 速通、核心类型与事件、Provider 流式抽象、纯净 Agent Loop、`AgentHarness`、四步复刻 Mini-Tau
- **第二篇：编码工具、命令行与树状持久化（Phase 5–8）** — `read`/`write`/`edit`/`bash`、Print Mode CLI、追加写 JSONL 会话树、`CodingSession`
- **第三篇：技能系统、提示词装配与多前端渲染（Phase 9–12）** — Skills 与 Prompt Templates、系统提示词装配、Print/JSON/Transcript 渲染、Textual TUI 适配器边界
- **第四篇：工程化工作区、会话管理与交互体验（Phase 13–17.5）** — `TauPaths` 与 `.agents`、`SessionManager`、斜杠命令注册表、容错资源发现、自动补全
- **第五篇：多模型配置、上下文治理与思考控制（Phase 18–20.4）** — Provider 目录与凭证隔离、`AGENTS.md` 热重载、混合锚定 Token 估算、跨厂商思考控制、单文件 HTML 导出
- **第六篇：扩展生态、上下文压缩、分支与 RPC（Phase 21–28）** — `ExtensionAPI` 插件系统、无损滑动锚点压缩、TUI 性能打磨、`/tree` 分支漫游、Headless JSON-RPC

### 内置 11 张 Mermaid 架构与流程图速查
1. **图 0-1**：Tau 三层单向依赖架构与职责边界
2. **图 1-1**：Phase 1 双层事件体系与一次完整“推理 → 调工具 → 回答”时序流
3. **图 2-1**：Phase 2 多厂商流式适配与 `canonicalize_provider_stream` 稳压管道
4. **图 3-1**：Phase 3 纯净 Agent Loop 双层循环与 Steering / Follow-up 调度状态机
5. **图 4-1**：Phase 4 `AgentHarness` 有状态大脑、控制队列与多播订阅架构
6. **图 7-1**：Phase 7 追加写 JSONL 会话树与 Root-to-Leaf 活跃路径重放
7. **图 8-1**：Phase 8 `CodingSession` 启动装配流水线与推送式实时落盘闭环
8. **图 12-1**：Phase 11 / 12 / 28 多前端解耦架构与 `TuiEventAdapter` 纯状态边界
9. **图 21-1**：Phase 21 扩展系统全生命周期拦截链与事件观察
10. **图 22-1**：Phase 22 无损滑动锚点压缩（First-Kept Anchor）与溢出自愈机制
11. **图 28-1**：Phase 28 Headless JSON-RPC 并发任务组与 `anyio.Lock` 串行输出架构



---

# 第一篇：核心基础与智能体大脑（零基础可复刻版）

> **PART 1 · CORE ENGINE & PORTABLE BRAIN** — Phase 0 – Phase 4：Python 3.12 前置速通、核心类型与事件、Provider 流式抽象、纯净 Agent Loop 与 AgentHarness，附四步「从 0 复刻 Mini-Tau」实战


## 第 0 章 零基础全景导读：Tau 的三层架构与 Python 必备速通

在打开任何一行源码之前，先建立对 **Tau**（`github.com/yipen9/tau`）的全局心智模型至关重要。Tau 是借鉴 Pi（`earendil-works/pi`）极简编码智能体架构的 **Python 原生实现**。它的目标不是机械地逐行翻译 TypeScript，而是用 Python 3.12+、Pydantic v2、AnyIO、HTTPX 与 Textual 忠实保留 Pi 最核心的**分层边界与可移植性**。

很多初学 AI Agent 开发的工程师容易犯一个致命错误：把大模型 HTTP 请求、工具执行、终端彩色打印、历史文件读写全部揉在一个 2000 行的脚本里。一旦想换模型（从 OpenAI 切到 Anthropic 或本地 llama.cpp）、换界面（从命令行切到 TUI 或 JSON-RPC 给 IDE 调用），或者想写无网络单元测试，整个系统就会牵一发而动全身。

Tau 用三条铁律彻底解决了这个问题：

1. **严格的单向三层依赖**：`tau_coding → tau_agent → tau_ai`，绝不允许反向依赖。
2. **核心大脑零 UI / 零文件系统耦合**：`tau_agent` 只认识消息、工具抽象、事件流与纯内存/接口化会话树；它绝不导入 Textual、Rich、Typer，也不关心 `~/.tau` 在哪里。
3. **事件驱动 + 追加写持久化**：模型流式输出、工具执行进度、前端界面刷新全部通过强类型事件流解耦；会话记录采用只追加（append-only）的树状 JSONL，支持任意分支跳转与无损上下文压缩。

```mermaid
flowchart TB
    subgraph L3["tau_coding（编码应用与交互层）"]
        direction LR
        CLI["CLI / Print Mode"]
        TUI["Textual TUI"]
        RPC["Headless JSON-RPC"]
        CTools["内置工具 (read / write / edit / bash)"]
        CSess["CodingSession + Skills + Extensions + Config"]
    end

    subgraph L2["tau_agent（可移植智能体大脑 · 零 UI / 零磁盘路径耦合）"]
        direction LR
        Types["Messages / Tools 协议 / AgentEvent"]
        Loop["Pure Agent Loop (Steering & Follow-up)"]
        Harness["AgentHarness (状态保护 / 订阅 / 取消)"]
        SessTree["Append-Only Session Tree (JSONL 重放)"]
    end

    subgraph L1["tau_ai（大模型流式适配层 · 抹平厂商协议差异）"]
        direction LR
        OAI["OpenAI (Chat & Responses)"]
        ANT["Anthropic (Prompt Caching)"]
        GEM["Google Gemini"]
        LOC["Local (llama.cpp / Ollama) & FakeProvider"]
    end

    L3 -->|"注入工具与配置 · 消费 AgentEvent"| L2
    L2 -->|"调用 ModelProvider · 消费统一流事件"| L1

    style L3 fill:#f0f7f9,stroke:#164e63,stroke-width:2px,color:#0e3a4a
    style L2 fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style L1 fill:#f4f8fa,stroke:#475569,stroke-width:2px,color:#1e293b
```
*图 0-1：Tau 三层单向依赖架构与职责边界（严禁反向依赖）*

### 0.1 源码目录与三大核心隐喻

在 `dev-notes/design/01-architecture.md` 中，作者用三行公式总结了全项目的核心抽象分工：

- `AgentHarness = reusable brain`（可复用的有状态智能体大脑，位于 `tau_agent`）
- `CodingSession = coding-agent environment`（编码智能体运行环境，整合工具、持久化、技能、命令与扩展，位于 `tau_coding`）
- `TUI / Print / RPC = replaceable frontends`（可任意替换的前端，只订阅事件流，不触碰推理循环）

| 包名 | 核心职责 | 严禁引入的依赖 |
| :--- | :--- | :--- |
| `tau_ai` | 抹平各家大模型 HTTP/SSE 协议差异，输出标准流式事件 | 工具执行、会话持久化、CLI/TUI |
| `tau_agent` | 定义消息、工具契约、事件、Agent Loop、Harness 与追加写会话树 | Typer、Rich、Textual、本地 `~/.tau` 路径 |
| `tau_coding` | 实现本地编码工具、配置、技能、扩展、斜杠命令、Print/TUI/RPC | 无（应用顶层） |

> [!NOTE] **为什么吃透 Phase 1–4 就能看懂 80% 的 Tau？**
> `src/` 下虽然有超过 6 万行 Python 代码，但其中近一半是 TUI 界面、厂商目录与 OAuth 适配。真正决定智能体“如何思考、如何调工具、如何流式输出、如何中断恢复”的核心内核（`tau_agent`）总计不到 2500 行！把第一篇的 4 个 Phase 彻底吃透并亲手复刻一遍，后续 24 个 Phase 全都是在这些清晰接缝（seam）上做增量装配。

### 0.2 Python 3.12+ 必备速通：读懂 Tau 源码的 6 把钥匙

很多初学者翻开 Tau 源码会觉得晦涩，往往不是因为 Agent 原理有多难，而是因为源码密集使用了**现代 Python（3.12+）与异步编程特性**。在进入 Phase 1 之前，我们先花 5 分钟用 6 个极短例子把这些语法彻底扫盲。

#### 钥匙 1：Pydantic v2 `BaseModel` —— 带自动安检的结构体

如果用普通 `dict` 表示消息（如 `{"role": "user", "contnet": "hi"}`），拼错一个字母运行时也不会立刻报错。Pydantic 的 `BaseModel` 就像给数据装了**安检门**：字段名、类型不对立刻报错，还能一行转成 JSON。

```python
from pydantic import BaseModel, Field

class Note(BaseModel):
    title: str
    tags: list[str] = Field(default_factory=list)  # 每次实例化都生成新空列表，避免共享可变默认值！

n = Note(title="学习 Tau")
print(n.model_dump())        # {'title': '学习 Tau', 'tags': []}
print(n.model_dump_json())   # '{"title":"学习 Tau","tags":[]}'
```

#### 钥匙 2：判别联合（Discriminated Union）—— 根据 `type` 字段自动认领身份

一条助手消息里可能混着“纯文本”和“工具调用”。Pydantic 收到一段 JSON 时怎么知道该把它解析成哪个类？答案是给每个类加一个固定值的 `Literal` 标签，再用 `Field(discriminator="type")` 告诉 Pydantic：“先看 `type` 字段，再对号入座！”

```python
from typing import Annotated, Literal
from pydantic import BaseModel, Field, TypeAdapter

class TextBlock(BaseModel):
    type: Literal["text"] = "text"
    text: str

class ToolBlock(BaseModel):
    type: Literal["toolCall"] = "toolCall"
    name: str

Block = Annotated[TextBlock | ToolBlock, Field(discriminator="type")]
# 自动根据 "type": "toolCall" 精准还原成 ToolBlock 对象！
parsed = TypeAdapter(Block).validate_python({"type": "toolCall", "name": "read"})
assert isinstance(parsed, ToolBlock)
```

#### 钥匙 3：`typing.Protocol` —— “鸭子类型”接口（无需继承）

传统面向对象语言（如 Java）必须写 `class MyProvider(BaseProvider):` 才能算实现了接口；Python 的 `Protocol` 则信奉“**走起来像鸭子、叫起来像鸭子，它就是鸭子**”。只要你的类实现了 `Protocol` 规定的方法名和参数签名，不需要显式继承，静态检查器和运行时都能认账——这正是 `tau_agent` 不依赖 `tau_ai` 却能调用 `tau_ai` 的秘诀！

```python
from typing import Protocol

class Greeter(Protocol):
    def say_hi(self, name: str) -> str: ...

class FriendlyBot:  # 注意：完全没有继承 Greeter！
    def say_hi(self, name: str) -> str:
        return f"你好，{name}！"

def welcome(g: Greeter) -> None:
    print(g.say_hi("Tau 读者"))

welcome(FriendlyBot())  # 完全合法，零继承耦合！
```

#### 钥匙 4：异步函数 `async/await` 与异步生成器 `yield` —— 打字机流式输出的秘密

普通函数用 `return` 一次性交出全部结果（好比等厨师把 10 道菜全炒完才一起端上桌）；而 `async def` 配合 `yield` 就是**异步生成器（`AsyncIterator`）**——好比**回转寿司**，模型每吐出一个字就立刻 `yield` 一个事件，前端用 `async for` 边收边打印，这就是打字机效果与 `AgentEvent` 事件流的底层原理！

```python
import asyncio
from collections.abc import AsyncIterator

async def typewriter(text: str) -> AsyncIterator[str]:
    for ch in text:
        await asyncio.sleep(0.02)  # 模拟网络流式到达
        yield ch                   # 来一个字就立刻“吐”出去一个

async def main():
    async for ch in typewriter("Tau核心"):
        print(ch, end="", flush=True)  # 逐字打印，不必等整句结束

asyncio.run(main())
```

#### 钥匙 5：函数签名里的单独 `*` —— 强制关键字参数

在 Tau 的工具和循环源码里，你经常会看到 `def run(a, b, *, timeout=30)`。中间那个孤零零的 `*` 并不是乘法，它是一条**分界线**：`*` 后面的参数调用时**必须写参数名**（`run(1, 2, timeout=10)`），不能按位置乱传（`run(1, 2, 10)` 会直接报错）。当一个函数有十几个可选配置时（比如 `run_agent_loop`），强制关键字参数能彻底杜绝传错位置的低级 Bug。

#### 钥匙 6：闭包（Closure）返回“退订钥匙”

在 Phase 4 的 `AgentHarness` 里，订阅事件长这样：`unsubscribe = harness.subscribe(my_fn)`。初学者常困惑“为什么 `subscribe` 返回的还是一个函数？”其实这是经典的**闭包模式**：内部定义一个小函数记住 `my_fn`，外部拿着这把“退订钥匙”，以后调用 `unsubscribe()` 就能精准注销自己，连监听器 ID 都不用记。

```python
listeners = []

def subscribe(fn):
    listeners.append(fn)
    def unsubscribe():           # 内部函数“记住了”外层的 fn
        if fn in listeners:
            listeners.remove(fn)
    return unsubscribe

unsub = subscribe(lambda x: print("收到:", x))
unsub()  # 一键退订，干净利落
```

### 0.3 本篇「从 0 复刻 Mini-Tau」四步实战路线图

光看源码容易“眼睛会了、手没会”。本篇在 Phase 1 到 Phase 4 的每一章末尾，都为你设计了一个**连贯递进的动手实验**。你只需要 Python 3.11+ 和 `pydantic`（`pip install pydantic`），新建一个空目录 `mini_tau/`，跟着四章依次写下 4 个总共不到 220 行的文件，就能亲手跑出一个支持**流式打字机、工具调用、事件订阅、中途纠偏与一键取消**的迷你 Tau 大脑：

| 复刻步骤 | 对应章节 | 你将亲手写出的文件 | 核心掌握能力 |
| :--- | :--- | :--- | :--- |
| 第 1 步 | Phase 1 末尾 | `mini_types.py`（~45 行） | 强类型消息、内容块、工具契约与事件建模 |
| 第 2 步 | Phase 2 末尾 | `mini_provider.py`（~45 行） | 异步流式生成器、模拟打字机与工具调用流 |
| 第 3 步 | Phase 3 末尾 | `mini_loop.py`（~60 行） | “模型思考 → 执行工具 → 喂回结果”完整闭环 |
| 第 4 步 | Phase 4 末尾 | `mini_harness.py`（~55 行） | 对话状态保护、多播订阅、取消令牌与插话队列 |

> [!TIP] **🧪 动手复刻实验：动手准备（30 秒建好实验环境）**
> 在本地终端执行：`mkdir mini_tau && cd mini_tau && pip install pydantic`。每读完一个 Phase，就把该章末尾的 `mini_*.py` 敲进去跑一遍。跑通第 4 步时，你就已经亲手造出了 Tau 的完整内核！

## Phase 1：核心类型与事件协议（Core Types & Events）

### 1.1 设计动机：先统一语言，再搭建引擎

在系统能够调用大模型、执行工具、保存会话或渲染界面之前，所有层级必须先就“系统里流动的数据长什么样”达成共识。

不妨用**「医院看诊与病历本」**来理解 Phase 1 里的全部核心概念：

- **病历本（`messages` 列表）**：记录完整对话历史，由几种固定格式的单据按时间贴在一起：
  - `UserMessage` = **病人主诉**（用户问的话，或附带的图片）。
  - `AssistantMessage` = **医生本轮处理记录**。注意医生一轮里可能同时干三件事：先在心里默想诊断思路（`ThinkingContent`），再开口回复病人一句话（`TextContent`），同时开一张化验单（`ToolCall`）——所以 `content` 必须是一个**内容块列表**，而不能是一个简单字符串！
  - `ToolResultMessage` = **化验室回报单**。它把“给医生看的核心化验结论（`content`）”和“给前台打印机排版用的辅助细节（`details`）”拆开存放，既不浪费模型宝贵的上下文 Token，又能让终端 UI 画出漂亮的 Diff 视图。
- **两套实时通知（双层事件）**：
  - `provider_events.py`（`AssistantMessageEvent`）= **单次化验/单件快递的微观进度**（“开始吐字了”、“新吐了 3 个字”、“工具参数拼接完毕”）。
  - `events.py`（`AgentEvent`）= **整个看诊订单的宏观直播**（“开始接诊 → 第 1 轮问诊 → 医生说话 → 化验室开始化验 → 化验结束 → 第 2 轮问诊 → 接诊完成”）。

Phase 1 在 `src/tau_agent/` 中建立了这套全项目通用的**词汇表（Shared Vocabulary）**：

- `types.py`：JSON 兼容递归类型别名（基于 Python 3.12 PEP 695 `type` 语句）。
- `messages.py`：对话转录（Transcript）消息模型、结构化内容块（文本/思考/图像/工具调用）以及 Token 与费用计量结构。
- `tools.py`：工具声明（`AgentTool`）、执行器协议（`ToolExecutor`）、取消令牌与结构化结果（`AgentToolResult`）。
- `provider_events.py` 与 `events.py`：双层事件模型——底层是模型流式事件（`AssistantMessageEvent`），上层是智能体生命周期事件（`AgentEvent`）。
- `turns.py`：回合结束钩子上下文（`AgentTurnContext`）与宿主调度决策（`AgentTurnDecision`）。

> [!NOTE] **架构演进提示（对照 dev-notes 与现行源码）**
> 早期 `phase-1` / `phase-2` 开发笔记中的事件命名是 `ProviderTextDeltaEvent`、`MessageDeltaEvent`。在后期的 Pi 协议对齐重构（见 `dev-notes/design/pi-event-migration-audit.md`）中，Tau 将事件统一升级为 **Pi 兼容规范**：底层模型流统一为 `TextDeltaEvent` / `ThinkingDeltaEvent` / `ToolCallDeltaEvent`，上层由 `MessageUpdateEvent` 包装并通过 `WireModel` 自动映射 camelCase 字段（如 `assistantMessageEvent`、`toolCallId`）。这种演进让 Tau 的 JSONL 日志与 RPC 输出可以直接兼容 Pi 生态工具。

### 1.2 JSON 递归类型与 WireModel 序列化基类

先看 `src/tau_agent/types.py`：仅有 8 行，却极其讲究。JSON 可以无限嵌套（字典里套列表，列表里套字典）。在旧版 Python 中定义这种“自己引用自己”的类型非常麻烦，容易触发前向引用报错；Python 3.12 引入的 PEP 695 `type` 语句天然支持**惰性求值**，让 `JSONValue` 既能通过静态类型检查，又能直接被 Pydantic v2 校验。

**源码：`src/tau_agent/types.py`（L1–L8 · PEP 695 递归 JSON 类型）**

```python
"""Shared low-level types for Tau's portable agent layer."""

from __future__ import annotations

# Pydantic needs PEP 695 named recursive aliases for JSON-like values.
type JSONPrimitive = str | int | float | bool | None
type JSONValue = JSONPrimitive | list[JSONValue] | dict[str, JSONValue]
type JSONObject = dict[str, JSONValue]
```

接下来看 `src/tau_agent/messages.py` 的前 95 行，定义了 `WireModel`、`Usage` 与 `ResponseTiming`。

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：为什么 `WireModel` 要写 `alias_generator`？**
> Python 社区习惯用下划线命名（`snake_case`，如 `tool_call_id`），而前端 JavaScript/TypeScript 与 Pi 协议规范要求驼峰命名（`camelCase`，如 `toolCallId`）。`WireModel` 在 `model_config` 中同时开启三把开关：
> 1. `alias_generator=_to_camel`：自动把字段名 `tool_call_id` 映射出别名 `toolCallId`。
> 2. `populate_by_name=True`：创建对象时，传 `tool_call_id="c1"` 或 `toolCallId="c1"` 都能识别。
> 3. `serialize_by_alias=True`：调用 `model_dump(mode="json")` 导出时，自动统一输出 `camelCase`！写 Python 代码顺手，写出的 JSON 又 100% 符合 Pi 协议。

**源码：`src/tau_agent/messages.py`（L1–L95 · WireModel 与 Token/费用计量模型）**

```python
"""Pi-compatible provider-neutral content and transcript message models."""

from __future__ import annotations

from collections.abc import Iterable
from time import time
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tau_agent.types import JSONValue


def _to_camel(name: str) -> str:
    parts = name.split("_")
    return parts[0] + "".join(part.title() for part in parts[1:])


def current_timestamp_ms() -> int:
    """Return the current Unix timestamp in milliseconds."""
    return int(time() * 1000)


# [中文注释] 【核心基类】Pi 协议线缆模型：内部 snake_case，序列化自动转 camelCase 并双向兼容
class WireModel(BaseModel):
    """Strict model with Python field names and Pi-compatible JSON aliases."""

    model_config = ConfigDict(
        extra="forbid",
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
        alias_generator=_to_camel,
    )


# [中文注释] 【费用模型】按输入/输出/缓存读写分项记录单次模型请求的美元成本
class UsageCost(WireModel):
    """Billed response cost in USD."""

    input: float = 0.0
    output: float = 0.0
    cache_read: float = 0.0
    cache_write: float = 0.0
    total: float = 0.0


# [中文注释] 【计量模型】统一各厂商 Token 统计（含 Prompt Caching 缓存读写与总成本）
class Usage(WireModel):
    """Provider-reported token usage for one assistant response."""

    input: int = 0
    output: int = 0
    cache_read: int = 0
    cache_write: int = 0
    cache_write_1h: int | None = None
    reasoning: int | None = None
    total_tokens: int = 0
    cost: UsageCost = UsageCost()


# [中文注释] 【核心函数】将多轮请求的 Usage 安全累加，用于会话级统计汇总
def sum_usage(usages: Iterable[Usage]) -> Usage:
    """Return the field-wise total for one or more provider requests."""
    items = tuple(usages)

    def optional_total(field: Literal["cache_write_1h", "reasoning"]) -> int | None:
        values = [getattr(item, field) for item in items]
        return (
            sum(value for value in values if value is not None)
            if any(value is not None for value in values)
            else None
        )

    return Usage(
        input=sum(item.input for item in items),
        output=sum(item.output for item in items),
        cache_read=sum(item.cache_read for item in items),
        cache_write=sum(item.cache_write for item in items),
        cache_write_1h=optional_total("cache_write_1h"),
        reasoning=optional_total("reasoning"),
        total_tokens=sum(item.total_tokens for item in items),
        cost=UsageCost(
            input=sum(item.cost.input for item in items),
            output=sum(item.cost.output for item in items),
            cache_read=sum(item.cost.cache_read for item in items),
            cache_write=sum(item.cost.cache_write for item in items),
            total=sum(item.cost.total for item in items),
        ),
    )


# [中文注释] 【性能计量】记录首字延迟(TTFT)、总耗时与吞吐速度，驱动 TUI 状态栏
class ResponseTiming(WireModel):
    """Monotonic request durations for one assistant response."""

    time_to_first_output_ms: int | None = Field(default=None, ge=0)
    total_duration_ms: int = Field(ge=0)


```

#### 深度解析：结构化内容块（Content Blocks）与四大消息类型

阅读 `messages.py` 中段（L96–225）时，重点留意一个贴心的工程细节：虽然 `UserMessage`、`AssistantMessage`、`ToolResultMessage` 的底层 `content` 支持多模态内容块列表（`TextContent`、`ThinkingContent`、`ImageContent`、`ToolCall`），但它们都额外提供了一个只读 `@property def text(self) -> str`。这样一来，当 UI 或测试只想快速拿到“纯文本内容”时，直接写 `msg.text` 即可，不必每次手写 `for` 循环拼接！

**源码：`src/tau_agent/messages.py`（L96–L225 · 内容块与 User/Assistant 消息模型）**

```python
# [中文注释] 【内容块】纯文本输出块，可与思考块、工具调用块共存于同一条助手消息
class TextContent(WireModel):
    type: Literal["text"] = "text"
    text: str
    text_signature: str | None = None


# [中文注释] 【内容块】推理思考块，保留 signature 以便 Anthropic 等多轮原样回传
class ThinkingContent(WireModel):
    type: Literal["thinking"] = "thinking"
    thinking: str
    thinking_signature: str | None = None
    redacted: bool = False


# [中文注释] 【内容块】Base64 编码的多模态图像块，由 read 工具或用户输入产生
class ImageContent(WireModel):
    type: Literal["image"] = "image"
    data: str
    mime_type: str


# [中文注释] 【内容块】模型发出的结构化工具调用请求（含跨厂商唯一 id 与 JSON 参数）
class ToolCall(WireModel):
    """A tool call content block requested by the assistant."""

    type: Literal["toolCall"] = "toolCall"
    id: str
    name: str
    arguments: dict[str, JSONValue] = Field(default_factory=dict)
    thought_signature: str | None = None


type UserContent = str | list[TextContent | ImageContent]
type AssistantContent = TextContent | ThinkingContent | ToolCall
type ToolResultContent = TextContent | ImageContent


# [中文注释] 【消息类型】用户输入消息，支持纯文本或多模态内容块列表
class UserMessage(WireModel):
    role: Literal["user"] = "user"
    content: UserContent
    timestamp: int = Field(default_factory=current_timestamp_ms)

    @property
    def text(self) -> str:
        return content_text(self.content)


class AssistantDiagnosticError(WireModel):
    name: str | None = None
    message: str
    stack: str | None = None
    code: str | int | None = None


class AssistantMessageDiagnostic(WireModel):
    type: str
    timestamp: int = Field(default_factory=current_timestamp_ms)
    error: AssistantDiagnosticError | None = None
    details: dict[str, JSONValue] | None = None


StopReason = Literal["stop", "length", "toolUse", "error", "aborted"]


# [中文注释] 【消息类型】助手完整回复，自包含 provider/model/stop_reason/usage 元数据
class AssistantMessage(WireModel):
    """A Pi-compatible assistant message with ordered content blocks."""

    role: Literal["assistant"] = "assistant"
    content: list[AssistantContent] = Field(default_factory=list)
    api: str = "unknown"
    provider: str = "unknown"
    model: str = "unknown"
    response_model: str | None = None
    response_provider: str | None = None
    response_id: str | None = None
    diagnostics: list[AssistantMessageDiagnostic] | None = None
    usage: Usage = Usage()
    timing: ResponseTiming | None = None
    stop_reason: StopReason = "stop"
    error_message: str | None = None
    timestamp: int = Field(default_factory=current_timestamp_ms)

    @model_validator(mode="before")
    @classmethod
    def _normalize_convenient_content(cls, value: object) -> object:
        """Accept a string only as a Python construction convenience.

        The stored model and serialized protocol are always block based. This
        keeps provider and test construction concise without creating a second
        message representation.
        """
        if not isinstance(value, dict):
            return value
        data = dict(value)
        content = data.get("content")
        if isinstance(content, str):
            data["content"] = [TextContent(text=content)] if content else []
        usage = data.get("usage")
        if usage is None:
            data["usage"] = Usage()
        return data

    @property
    def text(self) -> str:
        return "".join(block.text for block in self.content if isinstance(block, TextContent))

    @property
    def thinking_text(self) -> str:
        return "".join(
            block.thinking for block in self.content if isinstance(block, ThinkingContent)
        )

    @property
    def tool_calls(self) -> tuple[ToolCall, ...]:
        return tuple(block for block in self.content if isinstance(block, ToolCall))


# [中文注释] 【消息类型】工具执行回填消息：content 给模型看，details 给人类 UI 渲染
class ToolResultMessage(WireModel):
    role: Literal["toolResult"] = "toolResult"
    tool_call_id: str
    tool_name: str
    content: list[ToolResultContent] = Field(default_factory=list)
    details: JSONValue = None
    added_tool_names: list[str] | None = None
    is_error: bool = False
    timestamp: int = Field(default_factory=current_timestamp_ms)

    @model_validator(mode="before")
    @classmethod
    def _normalize_convenient_content(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        data = dict(value)
```

继续看 `messages.py` 后半部分：`ToolResultMessage`、`CustomMessage`（供 Phase 21 扩展系统注入参与上下文的自定义消息）以及核心联合类型 `AgentMessage`。注意 `AssistantMessage` 里的 `api`、`provider`、`model`、`stop_reason`、`error_message`、`usage` 字段——它们让每条助手消息都**自包含**完整的来源元数据，从而支持跨厂商切换模型后的上下文回放（Cross-Provider History）与精确成本统计。

**源码：`src/tau_agent/messages.py`（L226–L317 · ToolResultMessage、CustomMessage 与 AgentMessage）**

```python
        content = data.get("content")
        if isinstance(content, str):
            data["content"] = [TextContent(text=content)] if content else []
        return data

    @property
    def text(self) -> str:
        return content_text(self.content)


class BashExecutionMessage(WireModel):
    role: Literal["bashExecution"] = "bashExecution"
    command: str
    output: str
    exit_code: int | None = None
    cancelled: bool = False
    truncated: bool = False
    full_output_path: str | None = None
    timestamp: int = Field(default_factory=current_timestamp_ms)
    exclude_from_context: bool = False


# [中文注释] 【消息类型】供扩展系统注入、且参与大模型上下文的自定义消息
class CustomMessage(WireModel):
    role: Literal["custom"] = "custom"
    custom_type: str
    content: UserContent
    display: bool = True
    details: JSONValue = None
    timestamp: int = Field(default_factory=current_timestamp_ms)

    @property
    def text(self) -> str:
        return content_text(self.content)


class BranchSummaryMessage(WireModel):
    role: Literal["branchSummary"] = "branchSummary"
    summary: str
    from_id: str
    timestamp: int = Field(default_factory=current_timestamp_ms)


class CompactionSummaryMessage(WireModel):
    role: Literal["compactionSummary"] = "compactionSummary"
    summary: str
    tokens_before: int
    timestamp: int = Field(default_factory=current_timestamp_ms)


type AgentMessage = Annotated[
    UserMessage
    | AssistantMessage
    | ToolResultMessage
    | BashExecutionMessage
    | CustomMessage
    | BranchSummaryMessage
    | CompactionSummaryMessage,
    Field(discriminator="role"),
]


def assistant_content(
    text: str,
    tool_calls: list[ToolCall] | tuple[ToolCall, ...] = (),
) -> list[AssistantContent]:
    """Build canonical ordered assistant blocks from parser accumulators."""
    blocks: list[AssistantContent] = [TextContent(text=text)] if text else []
    blocks.extend(tool_calls)
    return blocks


def content_text(content: str | list[Any]) -> str:
    """Return visible text from string or text/image content."""
    if isinstance(content, str):
        return content
    return "".join(block.text for block in content if isinstance(block, TextContent))


def message_to_user(message: AgentMessage) -> UserMessage:
    """Convert custom/session-only messages to provider-compatible user context."""
    return UserMessage(content=message_text(message), timestamp=message.timestamp)


def message_text(message: AgentMessage) -> str:
    """Return the user-visible text represented by an agent message."""
    if isinstance(message, (UserMessage, AssistantMessage, ToolResultMessage, CustomMessage)):
        return message.text
    if isinstance(message, (BranchSummaryMessage, CompactionSummaryMessage)):
        return message.summary
    if isinstance(message, BashExecutionMessage):
        return message.output
    return ""
```

### 1.3 工具抽象层：`AgentTool` 与 `ToolExecutor`

在 `tau_agent` 中，工具只是一个**“说明书（`name` / `description` / `input_schema`）+ 异步干活函数（`executor`）”**的纯协议对象。它完全不关心具体工具是读文件、跑 Shell 还是查天气。

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：看懂 `ToolExecutor.__call__` 的签名**
> 下面源码里有一行：`async def __call__(self, arguments: JSONObject, *, cancellation_token: ToolCancellationToken | None = None, on_update: ToolUpdateCallback | None = None) -> AgentToolResult:`。
> 拆解开来其实非常简单：
> 1. `__call__` 是 Python 的“可调用协议”：只要一个普通 `async def my_tool(...)` 函数参数长这样，它就自动满足 `ToolExecutor`！
> 2. 中间的 `*` 表示后面的 `cancellation_token` 和 `on_update` 必须用关键字传参。
> 3. `| None = None` 表示这两个参数都是可选的，简单工具可以完全忽略它们。

阅读 `src/tau_agent/tools.py` 时，重点关注三个设计亮点：

1. **`ToolCancellationToken` 协议**：采用 `typing.Protocol` 而非具体类，任何实现了 `is_cancelled` 属性的对象都能作为取消令牌传入，避免循环依赖。
2. **`on_update` 进度回调**：`ToolExecutor` 接受一个可选的 `on_update` 异步回调，供 `bash` 等长耗时工具在执行过程中流式上报部分输出，驱动上层发出 `ToolExecutionUpdateEvent`。
3. **`AgentToolResult.details` 与 `content` 分离**：`content` 是发给大模型看的文本/图片列表；`details` 是给人类 UI（如 TUI 渲染 unified diff 补丁、截断提示、耗时统计）使用的结构化元数据，不会污染模型上下文。

**源码：`src/tau_agent/tools.py`（L1–L119 · 工具契约、执行器协议与结构化结果）**

```python
"""Pi-compatible provider-neutral tool definitions and execution results."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import Field, model_validator

from tau_agent.messages import ImageContent, TextContent, ToolCall, WireModel
from tau_agent.types import JSONValue


# [中文注释] 【取消协议】基于 Protocol 的零耦合取消令牌接口，任意对象实现 is_cancelled 即可
class ToolCancellationToken(Protocol):
    def is_cancelled(self) -> bool:
        """Return whether tool execution should stop."""
        ...


# [中文注释] 【核心结构】工具执行的标准返回值：隔离模型上下文(content)与 UI 元数据(details)
class AgentToolResult(WireModel):
    """Final or partial result produced by a tool."""

    content: list[TextContent | ImageContent] = Field(default_factory=list)
    details: JSONValue = None
    added_tool_names: list[str] | None = None
    # Runtime-only: skip automatic follow-up when every final batch result opts in.
    terminate: bool | None = None

    @model_validator(mode="before")
    @classmethod
    def _normalize_text_content(cls, value: object) -> object:
        if not isinstance(value, dict):
            return value
        data = dict(value)
        content = data.get("content")
        if isinstance(content, str):
            data["content"] = [TextContent(text=content)] if content else []
        return data

    @property
    def text(self) -> str:
        return "".join(block.text for block in self.content if isinstance(block, TextContent))


class ToolCallRenderer(Protocol):
    def __call__(self, arguments: Mapping[str, JSONValue]) -> str | None:
        """Return a frontend-friendly tool invocation, or ``None``."""
        ...


class ToolResultRenderer(Protocol):
    def __call__(self, result: AgentToolResult, *, expanded: bool) -> str | None:
        """Return frontend markup for a tool result, or ``None``."""
        ...


ToolUpdateCallback = Callable[[AgentToolResult], None]


# [中文注释] 【执行协议】异步工具执行器签名：接收参数、可选取消令牌与流式进度回调 on_update
class ToolExecutor(Protocol):
    def __call__(
        self,
        tool_call_id: str,
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
        on_update: ToolUpdateCallback | None = None,
    ) -> Awaitable[AgentToolResult]:
        """Execute one validated tool call."""
        ...


ToolExecutionMode = Literal["sequential", "parallel"]
ToolArgumentPreparer = Callable[[object], Mapping[str, JSONValue]]


@dataclass(frozen=True, slots=True)
# [中文注释] 【核心抽象】可移植工具声明：含名称、描述、JSON Schema 与异步执行器
class AgentTool:
    """A tool exposed to the portable agent loop."""

    name: str
    label: str
    description: str
    parameters: Mapping[str, JSONValue]
    execute_fn: ToolExecutor
    prompt_snippet: str | None = None
    prompt_guidelines: tuple[str, ...] = ()
    prepare_arguments: ToolArgumentPreparer | None = None
    execution_mode: ToolExecutionMode = "parallel"
    render_call: ToolCallRenderer | None = None
    render_result: ToolResultRenderer | None = None

    @property
    def input_schema(self) -> Mapping[str, JSONValue]:
        """Alias used by provider payload builders."""
        return self.parameters

    # [中文注释] 【核心方法】调用底层 executor 执行工具并统一返回 AgentToolResult
    async def execute(
        self,
        tool_call_id: str,
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
        on_update: ToolUpdateCallback | None = None,
    ) -> AgentToolResult:
        """Execute a tool with Pi-compatible call-id and progress semantics."""
        return await self.execute_fn(tool_call_id, arguments, signal, on_update)


__all__ = [
    "AgentTool",
    "AgentToolResult",
    "ToolCall",
    "ToolCallRenderer",
    "ToolCancellationToken",
    "ToolExecutionMode",
    "ToolResultRenderer",
    "ToolExecutor",
    "ToolUpdateCallback",
]
```

### 1.4 双层事件体系与回合决策钩子

初学者看 Tau 最容易迷糊的地方之一，就是 **`provider_events.py` 和 `events.py` 到底有什么区别**？用下面这张表一眼分清：

| 维度 | `provider_events.py`（底层流事件） | `events.py`（上层生命周期事件） |
| :--- | :--- | :--- |
| 谁发出的？ | `tau_ai` 里的大模型适配器 | `tau_agent` 里的 `run_agent_loop` / `AgentHarness` |
| 关心什么？ | **单次模型回复**的逐字增量（文本、思考、工具参数碎片） | **整场多轮对话**（回合起止、消息起止、工具执行起止） |
| 典型事件 | `TextDeltaEvent`、`ToolCallEndEvent`、`AssistantDoneEvent` | `AgentStartEvent`、`TurnStartEvent`、`MessageUpdateEvent`、`ToolExecutionEndEvent` |
| 两者关系 | 底层流事件会被 `loop.py` 打包进 `MessageUpdateEvent(assistant_message_event=...)` 转发给上层！ | 所有前端（Print/TUI/RPC/扩展）只订阅这一层 |

`src/tau_agent/provider_events.py` 定义了所有大模型适配器必须遵守的底层流式事件规范。每一类输出（Text / Thinking / ToolCall）都严格遵循 `Start → Delta* → End` 三段式状态机，并且每个事件都携带 `content_index`（内容块下标，例如第 0 块是思考、第 1 块是文本）与 `partial`（截至当前的半成品 `AssistantMessage` 快照）。

**源码：`src/tau_agent/provider_events.py`（L1–L107 · Provider 规范流式事件）**

```python
"""Pi-compatible assistant stream events owned by the portable agent layer."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from tau_agent.messages import AssistantMessage, ToolCall, WireModel


# [中文注释] 【流式事件】模型响应开始，携带空的初始 partial 快照
class AssistantStartEvent(WireModel):
    type: Literal["start"] = "start"
    partial: AssistantMessage


class TextStartEvent(WireModel):
    type: Literal["text_start"] = "text_start"
    content_index: int
    partial: AssistantMessage


# [中文注释] 【流式事件】增量文本片段，携带内容块下标与当前半成品消息快照
class TextDeltaEvent(WireModel):
    type: Literal["text_delta"] = "text_delta"
    content_index: int
    delta: str
    partial: AssistantMessage


class TextEndEvent(WireModel):
    type: Literal["text_end"] = "text_end"
    content_index: int
    content: str
    partial: AssistantMessage


class ThinkingStartEvent(WireModel):
    type: Literal["thinking_start"] = "thinking_start"
    content_index: int
    partial: AssistantMessage


# [中文注释] 【流式事件】增量思考过程片段，供前端实时折叠或流式展示推理链
class ThinkingDeltaEvent(WireModel):
    type: Literal["thinking_delta"] = "thinking_delta"
    content_index: int
    delta: str
    partial: AssistantMessage


class ThinkingEndEvent(WireModel):
    type: Literal["thinking_end"] = "thinking_end"
    content_index: int
    content: str
    partial: AssistantMessage


class ToolCallStartEvent(WireModel):
    type: Literal["toolcall_start"] = "toolcall_start"
    content_index: int
    partial: AssistantMessage


class ToolCallDeltaEvent(WireModel):
    type: Literal["toolcall_delta"] = "toolcall_delta"
    content_index: int
    delta: str
    partial: AssistantMessage


# [中文注释] 【流式事件】单个工具调用的参数流拼装完毕，产出完整 ToolCall 对象
class ToolCallEndEvent(WireModel):
    type: Literal["toolcall_end"] = "toolcall_end"
    content_index: int
    tool_call: ToolCall
    partial: AssistantMessage


DoneReason = Literal["stop", "length", "toolUse"]
ErrorReason = Literal["aborted", "error"]


# [中文注释] 【流式事件】本轮模型响应正常结束，携带最终完整 AssistantMessage 与停止原因
class AssistantDoneEvent(WireModel):
    type: Literal["done"] = "done"
    reason: DoneReason
    message: AssistantMessage


# [中文注释] 【流式事件】模型请求异常或被中止，携带错误原因与已生成的部分快照
class AssistantErrorEvent(WireModel):
    type: Literal["error"] = "error"
    reason: ErrorReason
    error: AssistantMessage


type AssistantMessageEvent = Annotated[
    AssistantStartEvent
    | TextStartEvent
    | TextDeltaEvent
    | TextEndEvent
    | ThinkingStartEvent
    | ThinkingDeltaEvent
    | ThinkingEndEvent
    | ToolCallStartEvent
    | ToolCallDeltaEvent
    | ToolCallEndEvent
    | AssistantDoneEvent
    | AssistantErrorEvent,
    Field(discriminator="type"),
]
```

```mermaid
sequenceDiagram
    autonumber
    participant User as 用户 / 前端
    participant Harness as AgentHarness (大脑外壳)
    participant Loop as run_agent_loop (引擎)
    participant AI as ModelProvider (tau_ai)
    participant Tool as AgentTool (工具执行器)

    User->>Harness: prompt("6 乘 7 等于多少？")
    Harness-->>User: MessageStart / MessageEnd (UserMessage)
    Harness->>Loop: 启动循环
    Loop-->>User: AgentStartEvent -> TurnStartEvent
    Loop->>AI: stream_response(messages, tools)
    AI-->>Loop: AssistantStart -> TextDelta* -> ToolCallEnd -> AssistantDone
    Loop-->>User: MessageStart -> MessageUpdate* -> MessageEnd (AssistantMessage)
    Loop->>Tool: executor({"expr": "6 * 7"}, on_update=...)
    Loop-->>User: ToolExecutionStartEvent
    Tool-->>Loop: AgentToolResult(content="42", details=...)
    Loop-->>User: ToolExecutionEnd -> MessageEnd (ToolResultMessage)
    Loop-->>User: TurnEndEvent -> TurnStartEvent (第 2 轮)
    Loop->>AI: stream_response(含工具结果的完整历史)
    AI-->>Loop: TextDelta("答案是 42。") -> AssistantDone(stop)
    Loop-->>User: MessageUpdate* -> MessageEnd -> TurnEnd -> AgentEndEvent
```
*图 1-1：Phase 1 双层事件体系与一次完整“推理 → 调工具 → 回答”时序流*

上层的 `src/tau_agent/events.py` 定义了面向所有前端（Print、JSON、TUI、RPC、扩展）的 `AgentEvent` 联合类型。整个一次对话的生命周期嵌套层次清晰无比：

```text
AgentStartEvent
 └── TurnStartEvent                      # 第 1 轮推理
      ├── MessageStartEvent(assistant)
      ├── MessageUpdateEvent(text_delta) # 多次增量推送（里面装着底层 TextDeltaEvent）
      ├── MessageEndEvent(assistant)
      ├── ToolExecutionStartEvent(read)  # 若模型请求了工具调用
      ├── ToolExecutionUpdateEvent(read) # 可选进度（如 bash 实时日志）
      ├── ToolExecutionEndEvent(read)
      ├── MessageStartEvent(toolResult)
      ├── MessageEndEvent(toolResult)
      └── TurnEndEvent(message, tool_results)
 └── TurnStartEvent                      # 第 2 轮推理（模型看到工具结果后继续回答）
      └── ...
AgentEndEvent(messages=[本次新增全部消息])
```

**源码：`src/tau_agent/events.py`（L1–L87 · AgentEvent 生命周期事件定义）**

```python
"""Pi-compatible events emitted by Tau's portable agent layer."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from tau_agent.messages import AgentMessage, ToolResultMessage, WireModel
from tau_agent.provider_events import AssistantMessageEvent
from tau_agent.tools import AgentToolResult
from tau_agent.types import JSONValue


# [中文注释] 【生命周期】整次智能体运行（含多轮工具闭环）开始
class AgentStartEvent(WireModel):
    type: Literal["agent_start"] = "agent_start"


# [中文注释] 【生命周期】整次智能体运行结束，附带本次新增的全部消息列表
class AgentEndEvent(WireModel):
    type: Literal["agent_end"] = "agent_end"
    messages: list[AgentMessage] = Field(default_factory=list)


# [中文注释] 【生命周期】单个推理回合开始（一次模型请求 + 若干工具调用）
class TurnStartEvent(WireModel):
    type: Literal["turn_start"] = "turn_start"


# [中文注释] 【生命周期】单个推理回合结束，附带本轮助手消息与所有工具结果
class TurnEndEvent(WireModel):
    type: Literal["turn_end"] = "turn_end"
    message: AgentMessage
    tool_results: list[ToolResultMessage] = Field(default_factory=list)


class MessageStartEvent(WireModel):
    type: Literal["message_start"] = "message_start"
    message: AgentMessage


# [中文注释] 【核心事件】包装底层 AssistantMessageEvent，桥接模型流到上层 UI
class MessageUpdateEvent(WireModel):
    type: Literal["message_update"] = "message_update"
    message: AgentMessage
    assistant_message_event: AssistantMessageEvent = Field(
        serialization_alias="assistantMessageEvent"
    )


class MessageEndEvent(WireModel):
    type: Literal["message_end"] = "message_end"
    message: AgentMessage


# [中文注释] 【工具事件】开始执行某个工具，供 TUI/日志实时展示活动状态
class ToolExecutionStartEvent(WireModel):
    type: Literal["tool_execution_start"] = "tool_execution_start"
    tool_call_id: str
    tool_name: str
    args: dict[str, JSONValue] = Field(default_factory=dict)


# [中文注释] 【工具事件】长耗时工具（如 bash）运行中上报的局部进度输出
class ToolExecutionUpdateEvent(WireModel):
    type: Literal["tool_execution_update"] = "tool_execution_update"
    tool_call_id: str
    tool_name: str
    args: dict[str, JSONValue] = Field(default_factory=dict)
    partial_result: AgentToolResult


# [中文注释] 【工具事件】工具执行完成，标明是否出错(is_error)并携带完整结果
class ToolExecutionEndEvent(WireModel):
    type: Literal["tool_execution_end"] = "tool_execution_end"
    tool_call_id: str
    tool_name: str
    result: AgentToolResult
    is_error: bool


type AgentEvent = Annotated[
    AgentStartEvent
    | AgentEndEvent
    | TurnStartEvent
    | TurnEndEvent
    | MessageStartEvent
    | MessageUpdateEvent
    | MessageEndEvent
    | ToolExecutionStartEvent
    | ToolExecutionUpdateEvent
    | ToolExecutionEndEvent,
    Field(discriminator="type"),
]
```

`src/tau_agent/turns.py` 则是留给宿主（例如 Phase 21 扩展系统或自定义编排器）的极简决策接口：每当一个回合完成、工具执行结束，宿主可以在 `turn_end` 发出前检查 `AgentTurnContext`，决定提前终止（`action="end"`）还是强制继续下一轮模型请求（`action="continue"`）。

**源码：`src/tau_agent/turns.py`（L1–L33 · 回合上下文与宿主调度决策）**

```python
"""Portable completed-turn context and host scheduling decisions."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal

from tau_agent.messages import AgentMessage, AssistantMessage, ToolResultMessage
from tau_agent.provider import CancellationToken


@dataclass(frozen=True, slots=True)
# [中文注释] 【回合快照】回合结束前传给宿主钩子的只读上下文快照
class AgentTurnContext:
    """Finalized turn with shallow transcript snapshots, before ``turn_end``."""

    message: AssistantMessage
    tool_results: tuple[ToolResultMessage, ...]
    messages: tuple[AgentMessage, ...]
    new_messages: tuple[AgentMessage, ...]


@dataclass(frozen=True, slots=True)
# [中文注释] 【宿主决策】决定提前结束(end)或强制再发一轮模型请求(continue)
class AgentTurnDecision:
    """End before queue polling, or ensure one subsequent provider request."""

    action: Literal["end", "continue"]


type FinishTurn = Callable[
    [AgentTurnContext, CancellationToken | None],
    AgentTurnDecision | None | Awaitable[AgentTurnDecision | None],
]
```

### 1.5 从 0 复刻第 1 步：亲手写出 `mini_types.py` + Tau 真类型验证

> [!TIP] **🧪 动手复刻实验：动手实验 1：用 50 行纯 Python 复刻 Phase 1 核心类型**
> 在你的 `mini_tau/` 目录新建 `mini_types.py`。这份代码**不依赖 Tau 仓库**，只用 `pydantic`，完整复刻了 Tau 的内容块、三大消息、工具契约与事件模型，后面的第 2、3、4 步都会直接 `import` 它！

```python
# mini_tau/mini_types.py —— 第 1 步：核心类型与事件词汇表
from __future__ import annotations
from dataclasses import dataclass
from typing import Annotated, Any, Awaitable, Callable, Literal
from pydantic import BaseModel, Field

# 1. 结构化内容块（用 Literal + discriminator 自动区分身份）
class TextContent(BaseModel):
    type: Literal["text"] = "text"
    text: str

class ToolCall(BaseModel):
    type: Literal["toolCall"] = "toolCall"
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)

ContentBlock = Annotated[TextContent | ToolCall, Field(discriminator="type")]

# 2. 三大对话消息（病历本里的三类单据）
class UserMessage(BaseModel):
    role: Literal["user"] = "user"
    content: str

class AssistantMessage(BaseModel):
    role: Literal["assistant"] = "assistant"
    content: list[ContentBlock] = Field(default_factory=list)

    @property
    def text(self) -> str:
        return "".join(b.text for b in self.content if isinstance(b, TextContent))

    @property
    def tool_calls(self) -> list[ToolCall]:
        return [b for b in self.content if isinstance(b, ToolCall)]

class ToolResultMessage(BaseModel):
    role: Literal["toolResult"] = "toolResult"
    tool_call_id: str
    tool_name: str
    text: str
    is_error: bool = False

Message = UserMessage | AssistantMessage | ToolResultMessage

# 3. 工具契约：说明书 + 异步干活函数
@dataclass
class MiniTool:
    name: str
    description: str
    executor: Callable[[dict[str, Any]], Awaitable[str]]

# 4. 极简事件（用 dataclass 足够直观，跑起来一眼看懂）
@dataclass
class MiniEvent:
    type: str        # 如 "text_delta" / "tool_start" / "tool_end" / "agent_end"
    data: Any = None

if __name__ == "__main__":
    msg = AssistantMessage(content=[
        TextContent(text="我先查一下天气。"),
        ToolCall(id="call_1", name="weather", arguments={"city": "Tokyo"}),
    ])
    print("纯文本:", msg.text)
    print("工具调用:", msg.tool_calls)
    print("JSON:", msg.model_dump_json())
```

运行 `python3 mini_types.py`，你会立刻看到清晰的纯文本、工具调用列表与 JSON 输出。

接下来，如果你已经克隆了 Tau 仓库，还可以用下面这段脚本直接体验**真实 Tau `tau_agent.messages`** 的多模态思考块与自动 camelCase Wire 序列化：

```python
from tau_agent.messages import (
    AssistantMessage, TextContent, ThinkingContent,
    ToolCall, ToolResultMessage, UserMessage,
)

# 1. 构造用户消息
user_msg = UserMessage(content="帮我检查 README.md 的第一行")

# 2. 构造包含思考块、可见文本与工具调用的助手消息
assistant_msg = AssistantMessage(
    content=[
        ThinkingContent(thinking="用户想看 README.md，先调用 read 工具。"),
        TextContent(text="我来读取 README.md。"),
        ToolCall(id="call_01", name="read", arguments={"path": "README.md", "limit": 5}),
    ],
    model="gpt-5.5",
    provider="openai",
    stop_reason="toolUse",
)

# 3. 构造工具返回消息（文本给模型，details 给 UI）
tool_msg = ToolResultMessage(
    tool_call_id="call_01",
    tool_name="read",
    content=[TextContent(text="# Tau\nMinimal coding agent")],
    details={"truncated": False, "lines": 2},
    is_error=False,
)

# 4. 验证自动 camelCase Wire 序列化（Pi 协议兼容）
wire = tool_msg.model_dump(mode="json")
assert wire["toolCallId"] == "call_01"
assert wire["toolName"] == "read"
assert wire["isError"] is False
print("工具结果文本:", tool_msg.text)
```

### 1.6 承上启下：Phase 1 给后续阶段的契约

- **Phase 2（`tau_ai`）**：所有模型适配器只需要把各家私有 SSE 报文翻译成 `AssistantMessageEvent` 并最终产出一个 `AssistantMessage`。
- **Phase 3（`loop.py`）**：直接消费 `ModelProvider` 的事件流，按 `AgentTool` 契约执行工具，产出 `AgentEvent`。
- **Phase 7（`session`）**：直接用 `WireModel` 将 `AgentMessage` 序列化为单行 JSONL，零额外转换代码。

## Phase 2：AI Provider 流式抽象层（`tau_ai`）

### 2.1 设计动机：把协议混乱锁死在边界之内

如果说 Phase 1 是统一“语言”，那么 Phase 2 要解决的就是**“世界各国插座标准不一”**的麻烦。把 `tau_ai` 想象成一套**「万能转换插头 + 稳压器」**：

- **各国墙面插座（厂商原生 SSE 报文）**：各家大模型 API 的流式格式天差地别：
  - **OpenAI Chat Completions**：SSE `data: {...}`，工具参数按字符串片段（`arguments` delta）逐片拼接，结束标志是 `data: [DONE]`。
  - **OpenAI Responses API**：事件驱动（`response.output_text.delta`、`response.reasoning_summary_text.delta`、`response.function_call_arguments.delta`），支持原生推理摘要。
  - **Anthropic Messages API**：显式内容块生命周期（`content_block_start` / `content_block_delta` / `content_block_stop`），支持 `thinking` 块签名（`signature`）与多断点 Prompt Caching（`cache_control: {"type": "ephemeral"}`）。
  - **Google Gemini API**：SSE 块里返回 `candidates[].content.parts`，且必须看到显式 `finishReason` 才能判定流正常结束（见 `dev-notes/google-stream-completion.md`）。
- **万能转换插头（`ModelProvider` 适配器）**：在 `tau_agent/provider.py` 只定义了一个方法 `stream_response(...) -> AsyncIterator[AssistantMessageEvent]`，每家厂商各写一个适配器翻译成同一种电压。
- **稳压器（`canonicalize_provider_stream`）**：套在适配器外面，防止某家厂商突然断流、漏发 `Start` 或 `End` 事件把后面的 Agent Loop 烧坏。

```mermaid
flowchart LR
    subgraph Vendors["各厂商原生异构 SSE 报文"]
        V1["OpenAI Chat / Responses"]
        V2["Anthropic Messages (Caching)"]
        V3["Google Gemini (finishReason)"]
        V4["FakeProvider / Local LLM"]
    end

    subgraph Adapters["tau_ai 厂商适配器 (万能转换插头)"]
        A1["_ChatStreamParser / _ResponsesStreamParser"]
        A2["AnthropicProvider"]
        A3["_GoogleStreamParser"]
        A4["FakeProvider"]
    end

    Fire["canonicalize_provider_stream (流式稳压防火墙)"]
    Out["标准 AssistantMessageEvent 流<br/>(Start -> Delta* -> End -> Done/Error)"]

    V1 --> A1
    V2 --> A2
    V3 --> A3
    V4 --> A4
    A1 --> Fire
    A2 --> Fire
    A3 --> Fire
    A4 --> Fire
    Fire -->|"补齐缺失 Start/End · 浅拷贝隔离 partial"| Out

    style Fire fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style Out fill:#f0f7f9,stroke:#164e63,stroke-width:2px,color:#0e3a4a
```
*图 2-1：Phase 2 多厂商流式适配与 `canonicalize_provider_stream` 稳压管道*

**源码：`src/tau_agent/provider.py`（L1–L37 · ModelProvider 异步流式协议）**

```python
"""Provider contract owned by Tau's portable agent layer."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Protocol

from tau_agent.messages import AgentMessage
from tau_agent.provider_events import AssistantMessageEvent
from tau_agent.tools import AgentTool


class CancellationToken(Protocol):
    def is_cancelled(self) -> bool:
        """Return whether the current stream should stop."""
        ...


# [中文注释] 【核心协议】所有大模型适配器必须实现的唯一流式契约，隔绝厂商差异
class ModelProvider(Protocol):
    """Provider-neutral Pi-compatible model stream interface."""

    # [中文注释] 【核心方法】发起异步流式推理请求，产出规范化的 AssistantMessageEvent 流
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
        """Stream one model response as assistant message events.

        Providers may use ``session_id`` for request routing or prompt-cache
        affinity. Unsupported providers ignore it.
        """
        ...
```

### 2.2 多模态内容工具与确定性 `FakeProvider`

在做真网络请求之前，先看两个体量极小但价值极高的模块：`tau_ai/content.py`（提取纯文本与图片块供不同 Provider 组装 Payload）与 `tau_ai/fake.py`（确定性测试替身）。

> [!NOTE] **新手必学工程习惯：为什么写 Agent 一定要先写 `FakeProvider`？**
> 真实大模型有三大痛点：要花 API 费、每次回答有随机性、调一次等好几秒。`FakeProvider` 就像电影里的“特技替身”——你提前写好剧本（第 1 轮返回什么工具调用、第 2 轮返回什么最终文字），它按顺序原样回放，还顺手把收到的 `messages` 和 `tools` 录下来供断言检查。整个 Tau 仓库上百个测试正是靠它做到**零网络、0.01 秒跑完、100% 确定性**！

**源码：`src/tau_ai/content.py`（L1–L45 · 多模态内容提取辅助函数）**

```python
"""Shared helpers for provider serialization of multimodal message content."""

from __future__ import annotations

from collections.abc import Sequence

from tau_agent.messages import ImageContent, TextContent, ToolResultMessage, UserMessage

NON_VISION_USER_IMAGE_PLACEHOLDER = (
    "(image omitted: current model does not support image input; image contents are "
    "unavailable—do not infer or describe them)"
)
NON_VISION_TOOL_IMAGE_PLACEHOLDER = (
    "(tool image omitted: current model does not support image input; image contents are "
    "unavailable—do not infer or describe them; ask the user to switch to a vision-capable model)"
)


# [中文注释] 【辅助函数】检测转录中是否含图片，用于校验当前模型是否具备视觉能力
def messages_have_images(messages: Sequence[object]) -> bool:
    """Return whether user or tool-result context contains image blocks."""
    return any(
        isinstance(message, (UserMessage, ToolResultMessage))
        and not isinstance(message.content, str)
        and any(isinstance(block, ImageContent) for block in message.content)
        for message in messages
    )


# [中文注释] 【辅助函数】将多模态内容块拆分为纯文本与图片列表，供各厂商适配器序列化
def text_and_images(
    content: str | Sequence[TextContent | ImageContent],
    *,
    supports_images: bool,
    image_placeholder: str,
) -> tuple[str, list[ImageContent]]:
    """Return visible text and sendable images, downgrading unsupported images."""
    if isinstance(content, str):
        return content, []

    text = "".join(block.text for block in content if isinstance(block, TextContent))
    images = [block for block in content if isinstance(block, ImageContent)]
    if supports_images:
        return text, images
    if images:
        text = f"{text}\n{image_placeholder}" if text else image_placeholder
    return text, []
```

**源码：`src/tau_ai/fake.py`（L1–L41 · 确定性测试替身 FakeProvider）**

```python
"""Deterministic Pi-compatible model provider for tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Iterable

from tau_agent.messages import AgentMessage
from tau_agent.tools import AgentTool
from tau_ai.events import AssistantMessageEvent
from tau_ai.provider import CancellationToken


# [中文注释] 【测试替身】按预设脚本回放流式事件并记录入参，支撑全仓库零网络单测
class FakeProvider:
    """A provider that replays predefined assistant event streams."""

    def __init__(self, streams: Iterable[Iterable[AssistantMessageEvent]]) -> None:
        self._streams = [list(stream) for stream in streams]
        self.calls: list[tuple[str, str, list[AgentMessage], list[AgentTool]]] = []
        self.session_ids: list[str | None] = []

    # [中文注释] 【核心方法】弹出下一轮脚本事件并逐条 yield，模拟真实模型流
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
        self.calls.append((model, system, list(messages), list(tools)))
        self.session_ids.append(session_id)
        stream = self._streams.pop(0) if self._streams else []

        async def iterator() -> AsyncIterator[AssistantMessageEvent]:
            for event in stream:
                if signal is not None and signal.is_cancelled():
                    return
                yield event

        return iterator()
```

### 2.3 流式状态机规整器：`canonicalize_provider_stream`

这是 `tau_ai` 中最容易被忽略、却最体现工程功底的文件之一：`src/tau_ai/stream.py`。

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：什么是“异步生成器管道（Pipeline）”？**
> `canonicalize_provider_stream(raw_stream)` 接收一个原始的异步事件流，内部用 `async for event in raw_stream:` 逐条检查，发现漏了前置事件就先补 `yield` 一条，然后再 `yield` 原事件——就像工厂传送带上的**质检员**，下游消费者完全不需要知道上游曾经有多混乱！

看一个具体例子：假设某个简陋的本地模型适配器不守规矩，直接吐出 `TextDelta("你好")`，紧接着突然吐出 `ToolCallStart`，最后连 `AssistantDone` 也没发就结束了。经过 `canonicalize_provider_stream` 稳压后，下游 `tau_agent` 看到的顺序会被自动修补为：

| 步骤 | 上游原始事件（混乱） | `canonicalize_provider_stream` 补发/输出（严格合法） |
| :--- | :--- | :--- |
| 1 | `TextDelta("你好")` | 自动补 `AssistantStart` → 自动补 `TextStart` → 输出 `TextDelta("你好")` |
| 2 | `ToolCallStart` | 检测到切块！自动补 `TextEnd("你好")` → 输出 `ToolCallStart` |
| 3 | 流突然报错或结束 | 自动关闭未完结块，补发唯一的 `AssistantDone` 或 `AssistantError` |

同时，它还保证了每个事件携带的 `partial` 快照都是**浅拷贝隔离**的，防止后续追加新内容时篡改掉已经发给 UI 的历史事件对象。

**源码：`src/tau_ai/stream.py`（L1–L125 · 流式规整器辅助函数与前半段主循环）**

```python
"""Translate Tau's transitional provider parser output into Pi stream events."""

from __future__ import annotations

from collections.abc import AsyncIterator

from tau_agent.messages import (
    AssistantMessage,
    AssistantMessageDiagnostic,
    TextContent,
    ThinkingContent,
    Usage,
)
from tau_ai._provider_events import (
    ProviderErrorEvent,
    ProviderEvent,
    ProviderResponseEndEvent,
    ProviderResponseStartEvent,
    ProviderRetryEvent,
    ProviderTextDeltaEvent,
    ProviderThinkingDeltaEvent,
    ProviderToolCallEvent,
)
from tau_ai.events import (
    AssistantDoneEvent,
    AssistantErrorEvent,
    AssistantMessageEvent,
    AssistantStartEvent,
    TextDeltaEvent,
    TextEndEvent,
    TextStartEvent,
    ThinkingDeltaEvent,
    ThinkingEndEvent,
    ThinkingStartEvent,
    ToolCallEndEvent,
    ToolCallStartEvent,
)


def _snapshot(message: AssistantMessage) -> AssistantMessage:
    return message.model_copy(deep=True)


# [中文注释] 【状态机辅助】切换内容块类型或结束流前，补发缺失的 *_end 闭合事件
async def _end_active_block(
    partial: AssistantMessage,
    index: int | None,
) -> AsyncIterator[AssistantMessageEvent]:
    """End the active text/thinking block before the provider changes channels."""
    if index is None:
        return
    block = partial.content[index]
    if isinstance(block, TextContent):
        yield TextEndEvent(
            content_index=index,
            content=block.text,
            partial=_snapshot(partial),
        )
    elif isinstance(block, ThinkingContent):
        yield ThinkingEndEvent(
            content_index=index,
            content=block.thinking,
            partial=_snapshot(partial),
        )


def _copy_replay_metadata(target: AssistantMessage, source: AssistantMessage) -> None:
    """Copy provider metadata onto streamed blocks without changing their order."""
    source_thinking = [block for block in source.content if isinstance(block, ThinkingContent)]
    target_thinking = [block for block in target.content if isinstance(block, ThinkingContent)]
    for target_block, source_block in zip(target_thinking, source_thinking, strict=False):
        target_block.thinking_signature = source_block.thinking_signature
        target_block.redacted = source_block.redacted

    source_text = [block for block in source.content if isinstance(block, TextContent)]
    target_text = [block for block in target.content if isinstance(block, TextContent)]
    for target_text_block, source_text_block in zip(target_text, source_text, strict=False):
        target_text_block.text_signature = source_text_block.text_signature


def _finish_reason(value: str | None, *, has_tools: bool) -> str:
    if has_tools or value in {"tool_calls", "tool_use", "toolUse"}:
        return "toolUse"
    if value in {"length", "max_tokens", "MAX_TOKENS", "incomplete"}:
        return "length"
    return "stop"


# [中文注释] 【协议防火墙】将任意厂商底层流规整为严格满足 Start→Delta*→End→Done 的合法状态机
async def canonicalize_provider_stream(
    source: AsyncIterator[ProviderEvent],
    *,
    api: str,
    provider: str,
    model: str,
    independent_channels: bool = False,
) -> AsyncIterator[AssistantMessageEvent]:
    """Canonicalize one old internal parser stream.

    Provider parsers remain isolated behind this private bridge while they are
    migrated incrementally. The public provider protocol exposes only Pi events.
    Chat Completions uses independent channels: a channel switch does not end
    either block. Other transports preserve their sequential block ordering.
    """
    partial = AssistantMessage(api=api, provider=provider, model=model)
    active_index: int | None = None
    active_kind: str | None = None
    channel_indices: dict[str, int] = {}
    started = False
    terminal = False

    async for event in source:
        if isinstance(event, ProviderRetryEvent):
            # Retries are provider-internal at the Pi AI boundary.
            continue
        if isinstance(event, ProviderResponseStartEvent):
            if event.response_provider is not None:
                partial.response_provider = event.response_provider
            if not started:
                started = True
                yield AssistantStartEvent(partial=_snapshot(partial))
            continue
        if not started:
            started = True
            yield AssistantStartEvent(partial=_snapshot(partial))

        if isinstance(event, ProviderTextDeltaEvent):
```

**源码：`src/tau_ai/stream.py`（L126–L232 · 流式规整器块切换与终结保障）**

```python
            if independent_channels:
                active_index = channel_indices.get("text")
                active_kind = "text" if active_index is not None else None
            if active_kind != "text":
                if not independent_channels:
                    async for end_event in _end_active_block(partial, active_index):
                        yield end_event
                active_index = len(partial.content)
                active_kind = "text"
                partial.content.append(TextContent(text=""))
                channel_indices["text"] = active_index
                yield TextStartEvent(content_index=active_index, partial=_snapshot(partial))
            assert active_index is not None
            block = partial.content[active_index]
            assert isinstance(block, TextContent)
            block.text += event.delta
            yield TextDeltaEvent(
                content_index=active_index,
                delta=event.delta,
                partial=_snapshot(partial),
            )
        elif isinstance(event, ProviderThinkingDeltaEvent):
            if independent_channels:
                active_index = channel_indices.get("thinking")
                active_kind = "thinking" if active_index is not None else None
            if active_kind != "thinking":
                if not independent_channels:
                    async for end_event in _end_active_block(partial, active_index):
                        yield end_event
                active_index = len(partial.content)
                active_kind = "thinking"
                partial.content.append(ThinkingContent(thinking=""))
                channel_indices["thinking"] = active_index
                yield ThinkingStartEvent(
                    content_index=active_index,
                    partial=_snapshot(partial),
                )
            assert active_index is not None
            block = partial.content[active_index]
            assert isinstance(block, ThinkingContent)
            block.thinking += event.delta
            yield ThinkingDeltaEvent(
                content_index=active_index,
                delta=event.delta,
                partial=_snapshot(partial),
            )
        elif isinstance(event, ProviderToolCallEvent):
            indices = list(channel_indices.values()) if independent_channels else [active_index]
            for index in indices:
                async for end_event in _end_active_block(partial, index):
                    yield end_event
            channel_indices.clear()
            active_index = None
            active_kind = None
            index = len(partial.content)
            partial.content.append(event.tool_call.model_copy(deep=True))
            yield ToolCallStartEvent(content_index=index, partial=_snapshot(partial))
            yield ToolCallEndEvent(
                content_index=index,
                tool_call=event.tool_call,
                partial=_snapshot(partial),
            )
        elif isinstance(event, ProviderResponseEndEvent):
            indices = list(channel_indices.values()) if independent_channels else [active_index]
            for index in indices:
                async for end_event in _end_active_block(partial, index):
                    yield end_event
            channel_indices.clear()
            active_index = None
            active_kind = None

            # Preserve the exact streamed content order. The parser's final
            # message remains authoritative only for response metadata/usage.
            final = event.message.model_copy(deep=True)
            final.api = api
            final.provider = provider
            final.model = model
            final.response_provider = event.message.response_provider or partial.response_provider
            final.content = [block.model_copy(deep=True) for block in partial.content]
            if not final.content and event.message.content:
                final.content = [block.model_copy(deep=True) for block in event.message.content]
            _copy_replay_metadata(final, event.message)
            final.stop_reason = _finish_reason(
                event.finish_reason,
                has_tools=bool(final.tool_calls),
            )  # type: ignore[assignment]
            yield AssistantDoneEvent(reason=final.stop_reason, message=final)  # type: ignore[arg-type]
            terminal = True
        elif isinstance(event, ProviderErrorEvent):
            error = partial.model_copy(deep=True)
            error.response_provider = event.response_provider or partial.response_provider
            error.stop_reason = "error"
            error.error_message = event.message
            error.diagnostics = [
                AssistantMessageDiagnostic(type="provider_error", details=event.data)
            ]
            yield AssistantErrorEvent(reason="error", error=error)
            terminal = True

    if not started:
        yield AssistantStartEvent(partial=_snapshot(partial))
    if not terminal:
        error = partial.model_copy(deep=True)
        error.stop_reason = "error"
        error.error_message = "Provider stream ended without a terminal event"
        error.usage = Usage()
        yield AssistantErrorEvent(reason="error", error=error)
```

### 2.4 重试退避策略与跨厂商核心适配器解析

在网络不稳定或触发速率限制（HTTP 429 / 529 / 5xx）时，`src/tau_ai/retry.py` 提供带指数退避（Exponential Backoff，如等 1s → 2s → 4s）的统一重试机制。

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：为什么不直接写 `await anyio.sleep(10)`？**
> 如果直接死睡 10 秒，用户在第 1 秒按下 `Escape` 想取消，程序会傻等 9 秒才反应过来！看 `retry.py` 里的 `wait_for_retry`：它把漫长的等待切分成 `0.1 秒` 的小碎片循环睡眠，每醒来一次就检查 `cancellation_token.is_cancelled`，实现**毫秒级秒停**！这是写交互式异步程序的黄金技巧。

**源码：`src/tau_ai/retry.py`（L1–L71 · 指数退避与可取消重试等待）**

```python
"""Shared retry helpers for provider adapters."""

from __future__ import annotations

import ssl
from asyncio import sleep

import httpx

from tau_agent.types import JSONValue
from tau_ai._provider_events import ProviderRetryEvent
from tau_ai.provider import CancellationToken

RETRY_POLL_SECONDS = 0.05
RETRY_BASE_DELAY_SECONDS = 0.25

# Transport failures that are safe to retry before any content is emitted.
# httpcore's anyio backend only maps ssl.SSLError during the TLS handshake (to
# ConnectError), so post-handshake record errors such as
# SSLV3_ALERT_BAD_RECORD_MAC escape as raw ssl.SSLError.
RETRYABLE_TRANSPORT_ERRORS: tuple[type[Exception], ...] = (httpx.HTTPError, ssl.SSLError)


# [中文注释] 【退避计算】计算带上限保护的指数退避重试等待时长
def retry_delay_seconds(attempt: int, *, max_delay_seconds: float) -> float:
    """Return an exponential retry delay capped by provider config."""
    if max_delay_seconds <= 0:
        return 0.0
    base_delay = min(RETRY_BASE_DELAY_SECONDS, max_delay_seconds)
    return float(min(max_delay_seconds, base_delay * (2**attempt)))


def provider_retry_event(
    *,
    attempt: int,
    max_retries: int,
    delay_seconds: float,
    reason: str,
    data: dict[str, JSONValue] | None = None,
) -> ProviderRetryEvent:
    """Build a provider-neutral retry progress event."""
    next_attempt = attempt + 2
    max_attempts = max_retries + 1
    delay_suffix = f" in {delay_seconds:g}s" if delay_seconds else ""
    return ProviderRetryEvent(
        attempt=next_attempt,
        max_attempts=max_attempts,
        delay_seconds=delay_seconds,
        message=(
            f"Retrying provider request {next_attempt}/{max_attempts} after {reason}{delay_suffix}."
        ),
        data=data,
    )


# [中文注释] 【可取消等待】分片休眠并轮询 cancellation_token，确保按 Escape 立刻中断重试
async def wait_for_retry(
    delay_seconds: float,
    *,
    signal: CancellationToken | None,
) -> bool:
    """Sleep before a retry while allowing cancellation to interrupt backoff."""
    if delay_seconds <= 0:
        return signal is None or not signal.is_cancelled()

    remaining = delay_seconds
    while remaining > 0:
        if signal is not None and signal.is_cancelled():
            return False
        step = min(RETRY_POLL_SECONDS, remaining)
        await sleep(step)
        remaining -= step
    return signal is None or not signal.is_cancelled()
```

接下来深入观察两个最具代表性的真实厂商适配器：

#### 1. OpenAI 兼容适配器（`src/tau_ai/openai_compatible.py`）

很多初学者第一次看到 `_ChatStreamParser` 会疑惑：“为什么要维护一个 `_tool_builders` 字典？”看看 OpenAI 服务器通过 SSE 真正发过来的 4 条原始网络碎片，你就瞬间明白了：

```text
Chunk 1: data: {"choices":[{"delta":{"tool_calls":[{"index":0,"id":"call_9","function":{"name":"read","arguments":""}}]}}]}
Chunk 2: data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"{\"pa"}}]}}]}
Chunk 3: data: {"choices":[{"delta":{"tool_calls":[{"index":0,"function":{"arguments":"th\":\"README.md\"}"}}]}}]}
Chunk 4: data: {"choices":[{"delta":{},"finish_reason":"tool_calls"}]}
```

注意看 Chunk 2 和 Chunk 3！JSON 字符串 `{"path":"README.md"}` 被生生切成了半截，此时直接 `json.loads` 一定会崩溃！所以 `_ChatStreamParser` 必须按 `index` 把这些字符串碎片存进 `_tool_builders` 缓冲拼接，直到收到 `finish_reason` 才统一 `json.loads` 解析成字典并产出 `ToolCallEndEvent`。此外，它还识别 DeepSeek / Qwen / llama.cpp 常用的 `reasoning_content` 扩展字段，无缝翻译成统一的 `ThinkingDeltaEvent`。

**源码：`src/tau_ai/openai_compatible.py`（L503–L628 · OpenAI Chat Completions 流式解析器）**

```python
# [中文注释] 【解析器抽象】统一 Chat Completions 与 Responses API 两种 SSE 解析接口
class _StreamParser(Protocol):
    """Per-endpoint SSE handler driven by the shared streaming envelope."""

    # True once any model output (text/thinking/tool args) has been emitted;
    # the envelope uses it to decide whether a mid-stream drop is retryable.
    emitted_content: bool
    # True when the parser already emitted a terminal error event and the
    # envelope must not call finalize().
    fatal: bool

    # [中文注释] 【核心方法】吞入单条解码后的 SSE JSON 帧，返回对应标准流式事件列表
    def feed(self, event: str) -> tuple[list[ProviderEvent], bool]:
        """Consume one SSE ``data:`` payload, returning (events, should_stop)."""
        ...

    # [中文注释] 【核心方法】流结束时冲刷未闭合的工具参数缓冲，产出最终 AssistantDoneEvent
    def finalize(self) -> list[ProviderEvent]:
        """Return the trailing tool-call and response-end events."""
        ...


# [中文注释] 【核心解析器】解析 /chat/completions SSE：处理文本、reasoning 推理字段与分片工具参数
class _ChatStreamParser:
    """Parser for OpenAI `/chat/completions` SSE chunks."""

    def __init__(self, *, parse_openrouter_metadata: bool = False) -> None:
        self.emitted_content = False
        self.fatal = False
        self._content_parts: list[str] = []
        self._thinking_parts: list[str] = []
        self._thinking_signature: str | None = None
        self._tool_call_builders: dict[int, _ToolCallBuilder] = {}
        self._finish_reason: str | None = None
        self._usage: Usage | None = None
        self._parse_openrouter_metadata = parse_openrouter_metadata
        self._selected_openrouter_providers: set[str] = set()

    def feed(self, event: str) -> tuple[list[ProviderEvent], bool]:
        if event == "[DONE]":
            return [], True

        chunk = _loads_object(event)
        if chunk is None:
            self.fatal = True
            return [ProviderErrorEvent(message="Provider returned invalid JSON chunk")], True

        if self._parse_openrouter_metadata:
            self._selected_openrouter_providers.update(
                _selected_openrouter_providers(chunk.get("openrouter_metadata"))
            )

        # The final usage chunk (from stream_options) carries usage at the top
        # level and often has empty choices.
        chunk_usage = chunk.get("usage")
        if isinstance(chunk_usage, Mapping):
            self._usage = _parse_chunk_usage(chunk_usage)

        choice = _first_choice(chunk)
        if choice is None:
            return [], False

        # Fallback: some providers (e.g. Moonshot) attach usage to the choice
        # instead of the chunk. Matches Pi's per-chunk `!chunk.usage` guard: the
        # fallback applies whenever this chunk lacks top-level usage.
        choice_usage = choice.get("usage")
        if not isinstance(chunk_usage, Mapping) and isinstance(choice_usage, Mapping):
            self._usage = _parse_chunk_usage(choice_usage)

        self._finish_reason = choice.get("finish_reason") or self._finish_reason
        delta = choice.get("delta")
        if not isinstance(delta, Mapping):
            return [], False

        events: list[ProviderEvent] = []
        content = delta.get("content")
        if isinstance(content, str) and content:
            self.emitted_content = True
            self._content_parts.append(content)
            events.append(ProviderTextDeltaEvent(delta=content))

        thinking = _thinking_delta(delta)
        if thinking is not None:
            field_name, text = thinking
            self.emitted_content = True
            self._thinking_parts.append(text)
            self._thinking_signature = self._thinking_signature or field_name
            events.append(ProviderThinkingDeltaEvent(delta=text))

        for tool_call_delta in _tool_call_deltas(delta):
            self.emitted_content = True
            index = int(tool_call_delta.get("index", 0))
            builder = self._tool_call_builders.setdefault(index, _ToolCallBuilder())
            builder.add_delta(tool_call_delta)

        return events, False

    def finalize(self) -> list[ProviderEvent]:
        tool_calls = [
            builder.build(index) for index, builder in sorted(self._tool_call_builders.items())
        ]
        events: list[ProviderEvent] = [
            ProviderToolCallEvent(tool_call=tool_call) for tool_call in tool_calls
        ]
        content = assistant_content("".join(self._content_parts), tool_calls)
        if self._thinking_parts:
            content.insert(
                0,
                ThinkingContent(
                    thinking="".join(self._thinking_parts),
                    thinking_signature=self._thinking_signature,
                ),
            )
        events.append(
            ProviderResponseEndEvent(
                message=AssistantMessage(
                    content=content,
                    usage=self._usage or Usage(),
                    response_provider=(
                        next(iter(self._selected_openrouter_providers))
                        if len(self._selected_openrouter_providers) == 1
                        else None
                    ),
                ),
                finish_reason=self._finish_reason,
            )
        )
        return events


```

#### 2. Anthropic 适配器与 Prompt Caching（`src/tau_ai/anthropic.py`）

Anthropic 的 Messages API 对长上下文 Coding Agent 有一个杀手级特性——**显式缓存断点（Prompt Caching Breakpoints）**。大白话理解就是：每次跟 Agent 聊到第 20 轮，前面不变的系统提示词、工具说明书和前 19 轮历史加起来可能有 3 万 Token。如果在固定边界贴上 `cache_control: {"type": "ephemeral"}` 缓存标签，服务端就不用重复计算这 3 万 Token，**推理延迟大幅下降、输入费用最高可省 90%**！

**源码：`src/tau_ai/anthropic.py`（L489–L600 · Anthropic Prompt Caching 断点策略）**

```python
# [中文注释] 【缓存标记】生成 Anthropic 临时提示词缓存断点标记(ephemeral)
def _cache_control(cache_retention: CacheRetention) -> dict[str, JSONValue] | None:
    """Return the cache_control marker for a retention preference, if enabled.

    Attach sites copy the result, so no two breakpoints share one dict.
    """
    if cache_retention == CACHE_RETENTION_NONE:
        return None
    if cache_retention == CACHE_RETENTION_LONG:
        return {"type": "ephemeral", "ttl": CACHE_TTL_LONG}
    return {"type": "ephemeral"}


# [中文注释] 【核心函数】将系统提示词转为带缓存断点的 Anthropic 内容块列表
def _anthropic_system(
    system: str,
    oauth_system_prompt: str | None,
    cache_control: dict[str, JSONValue] | None,
) -> JSONValue:
    """Build the system field, marking its tail as a cache breakpoint when enabled.

    Only the final block is marked. A breakpoint on the OAuth identity block would
    cache a prefix already covered by the block after it, wasting one of the four
    breakpoints Anthropic allows.
    """
    if cache_control is None:
        if oauth_system_prompt:
            return [
                {"type": "text", "text": oauth_system_prompt},
                {"type": "text", "text": system},
            ]
        return system
    blocks: list[dict[str, JSONValue]] = []
    if oauth_system_prompt:
        blocks.append({"type": "text", "text": oauth_system_prompt})
    if system:
        blocks.append({"type": "text", "text": system})
    if not blocks:
        # An empty text block carrying cache_control is rejected outright.
        return system
    blocks[-1]["cache_control"] = dict(cache_control)
    return cast("JSONValue", blocks)


# [中文注释] 【核心算法】在历史消息边界动态打上缓存断点，大幅降低长会话重复计费与延迟
def _apply_message_cache_breakpoints(
    messages: list[dict[str, JSONValue]],
    cache_control: dict[str, JSONValue] | None,
) -> None:
    """Mark this request's tail and the previous request's tail, in place.

    Two breakpoints rather than one: Anthropic checks at most 20 block positions
    back from a breakpoint when searching for a reusable prefix, and one tau turn
    appends 2N+2 blocks for N tool calls. Marking where the previous request ended
    opens a second lookback window there, so a wide parallel-tool turn still gets
    a read hit instead of falling out of the window. Either position may be
    ineligible, in which case fewer breakpoints are emitted.
    """
    if cache_control is None or not messages:
        return
    indexes = {len(messages) - 1}
    boundary = _previous_request_boundary(messages)
    if boundary is not None:
        indexes.add(boundary)
    if len(indexes) > MESSAGE_CACHE_BREAKPOINTS:  # pragma: no cover - defensive
        raise AssertionError("message cache breakpoints exceed the Anthropic budget")
    for index in indexes:
        _mark_cache_breakpoint(messages[index], cache_control)


def _previous_request_boundary(messages: list[dict[str, JSONValue]]) -> int | None:
    """Return the index where the previous request's message list ended.

    Tau's transcript is append-only and every request stops immediately before the
    assistant message it produces, so the last user message preceding the final
    assistant turn is where the previous request's tail breakpoint was placed.

    Two cases return an older position than the literal previous request. A turn
    whose assistant message was empty and errored or aborted is filtered out of
    provider context, and consecutive assistant messages (a retained failure
    followed by a continue) leave no user message at the true boundary. Both only
    shorten the prefix this breakpoint can reuse; a marked position that was never
    written simply opens a lookback window that finds an older entry, and
    breakpoints themselves are not billed.
    """
    last_assistant = None
    for index in range(len(messages) - 1, -1, -1):
        if messages[index].get("role") == "assistant":
            last_assistant = index
            break
    if last_assistant is None:
        return None
    for index in range(last_assistant - 1, -1, -1):
        if messages[index].get("role") == "user":
            return index
    return None


def _mark_cache_breakpoint(
    message: dict[str, JSONValue],
    cache_control: dict[str, JSONValue],
) -> None:
    """Attach cache_control to a user message's final content block, if eligible."""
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
    if not isinstance(content, list) or not content:
        return
```

> [!NOTE] **为什么 `tau_ai` 绝不执行工具？**
> 即使模型在流里返回了 `ToolCall(name="bash", arguments={"command": "pytest"})`，`tau_ai` 的职责也到此为止——它只汇报“模型请求了这个工具调用”。真正的工具查找、权限拦截、执行与结果回填全部属于 `tau_agent`（Phase 3）。这条边界让你可以把任何新的大模型接入 Tau，而完全不用操心工具安全或会话状态。

### 2.5 从 0 复刻第 2 步：写出 `mini_provider.py`（模拟打字机与双轮工具流）

> [!TIP] **🧪 动手复刻实验：动手实验 2：用 45 行纯 Python 写出自己的流式 `MiniFakeProvider`**
> 在 `mini_tau/` 目录下新建 `mini_provider.py`。它模仿 `tau_ai.fake.FakeProvider`，用异步生成器逐字吐出打字机文本，并能在第 1 轮发出 `ToolCall`、第 2 轮根据工具结果说出最终答案。

```python
# mini_tau/mini_provider.py —— 第 2 步：流式 Provider 抽象与确定性替身
from __future__ import annotations
import asyncio
from collections.abc import AsyncIterator
from mini_types import AssistantMessage, Message, MiniEvent, TextContent, ToolCall

class MiniFakeProvider:
    """按预设剧本回放的流式模型替身：无需 API Key 即可测试多轮工具调用。"""
    def __init__(self, script: list[AssistantMessage]):
        self._script = list(script)
        self.call_count = 0

    async def stream_response(self, messages: list[Message]) -> AsyncIterator[MiniEvent]:
        # 取出本轮剧本要返回的助手消息
        reply = self._script[self.call_count]
        self.call_count += 1

        # 1. 模拟“打字机”逐字流式吐出文本
        for block in reply.content:
            if isinstance(block, TextContent):
                for ch in block.text:
                    await asyncio.sleep(0.02)
                    yield MiniEvent(type="text_delta", data=ch)

        # 2. 流结束时发出完整的 AssistantMessage（含 text 与 tool_calls）
        yield MiniEvent(type="assistant_done", data=reply)

async def _demo():
    provider = MiniFakeProvider(script=[
        AssistantMessage(content=[
            TextContent(text="让我算一下……"),
            ToolCall(id="c1", name="calc", arguments={"expr": "6 * 7"}),
        ]),
    ])
    async for ev in provider.stream_response(messages=[]):
        if ev.type == "text_delta":
            print(ev.data, end="", flush=True)
        elif ev.type == "assistant_done":
            print("\n[流结束] 工具调用:", ev.data.tool_calls)

if __name__ == "__main__":
    asyncio.run(_demo())
```

运行 `python3 mini_provider.py`，你会亲眼看到终端逐字打印出 `让我算一下……`，随后打印出解析好的 `ToolCall`。

对照真实 Tau 仓库中的 `FakeProvider`，原理完全一致，只是事件颗粒度更细（拆成了 `Start / Delta / End / Done`）：

```python
import asyncio
from tau_agent.messages import AssistantMessage, TextContent, ToolCall
from tau_ai.events import (
    AssistantDoneEvent, AssistantStartEvent,
    TextDeltaEvent, TextEndEvent, TextStartEvent,
    ToolCallEndEvent, ToolCallStartEvent,
)
from tau_ai.fake import FakeProvider

async def demo_fake_provider():
    tc = ToolCall(id="call_1", name="read", arguments={"path": "README.md"})
    partial_1 = AssistantMessage(content=[tc], stop_reason="toolUse")
    partial_2 = AssistantMessage(content=[TextContent(text="README 读取完成！")], stop_reason="stop")

    provider = FakeProvider(responses=[
        # 第 1 轮：模型决定调用 read 工具
        [
            AssistantStartEvent(partial=AssistantMessage()),
            ToolCallStartEvent(content_index=0, partial=partial_1),
            ToolCallEndEvent(content_index=0, tool_call=tc, partial=partial_1),
            AssistantDoneEvent(reason="toolUse", message=partial_1),
        ],
        # 第 2 轮：看到工具结果后给出最终回答
        [
            AssistantStartEvent(partial=AssistantMessage()),
            TextStartEvent(content_index=0, partial=AssistantMessage()),
            TextDeltaEvent(content_index=0, delta="README 读取完成！", partial=partial_2),
            TextEndEvent(content_index=0, content="README 读取完成！", partial=partial_2),
            AssistantDoneEvent(reason="stop", message=partial_2),
        ],
    ])

    async for ev in provider.stream_response(model="fake", system="You are Tau.", messages=[], tools=[]):
        print(ev.type)  # 依次打印: start -> toolcall_start -> toolcall_end -> done

asyncio.run(demo_fake_provider())
```

## Phase 3：纯净智能体循环（Pure Agent Loop）

### 3.1 设计动机：先看 25 行“玩具循环”，再读 523 行真源码

Phase 3 位于 `src/tau_agent/loop.py`（523 行），是整套架构的**心脏**。直接猛看 523 行很容易被绕晕，我们先把它剥离成**最本质的 25 行骨架**——所有 Coding Agent（Claude Code、Pi、Tau）的核心其实都是下面这个 `while True` 循环：

```python
# Agent Loop 最本质的 25 行心智模型（伪代码）
async def toy_agent_loop(provider, messages, tools):
    tool_map = {t.name: t for t in tools}
    while True:
        # 1. 把当前病历本发给大模型，拿到本轮回复
        assistant_msg = await ask_model(provider, messages)
        messages.append(assistant_msg)

        # 2. 如果模型没要求调用工具，说明回答完了，直接下班！
        if not assistant_msg.tool_calls:
            break

        # 3. 否则，逐个执行工具，把结果贴回病历本，进入下一轮循环让模型看结果
        for call in assistant_msg.tool_calls:
            result_text = await tool_map[call.name].executor(call.arguments)
            messages.append(ToolResultMessage(
                tool_call_id=call.id, tool_name=call.name, text=result_text
            ))
```

看懂这 25 行后，你可能会问：**那为什么 Tau 的 `loop.py` 写到了 523 行？多出来的代码到底在干嘛？** 答案非常简单——它只是为了解决真实生产中的 **4 个工程痛点**：

1. **痛点 1（打字机流式推送）**：不能傻等整句话生成完，所以改成异步生成器，一边收模型增量一边 `yield MessageUpdateEvent`。
2. **痛点 2（中途插话 Steering 与后续追问 Follow-up）**：模型连调 3 个工具时，用户在第 1 个工具跑完时喊“停！改用别的方法”，循环必须跳过剩下 2 个工具并把用户新指令塞进下一轮。
3. **痛点 3（工具实时吐进度）**：`bash` 跑测试可能要 15 秒，需要借助 AnyIO 内存通道把实时日志转发成 `ToolExecutionUpdateEvent`。
4. **痛点 4（异常隔离与防崩溃）**：模型编造了不存在的工具名、或者工具抛异常时，不能让程序崩掉，而是打包成 `is_error=True` 的 `ToolResultMessage` 喂回给模型，让它自己纠错！

记住这 4 个痛点，再看图 1-1 的完整状态机，一切都水落石出：

```mermaid
flowchart TD
    Start(["agent_start · 进入外层循环"]) --> TurnStart["1. turn_start · 构造 Provider 上下文 (transform_context)"]
    TurnStart --> StreamAI["流式请求 ModelProvider · 转发 MessageUpdateEvent"]
    StreamAI --> HasTools{"助手消息包含 tool_calls?"}

    HasTools -->|"是"| ExecTool["2. 顺序执行当前 ToolCall (AnyIO 通道推实时进度)"]
    ExecTool --> CheckSteer{"drain_steering() 有用户插话?"}
    CheckSteer -->|"是"| SkipRest["用 _skip_tool_call 为剩余工具补齐 Error 回执<br/>并注入用户纠偏消息"]
    SkipRest --> TurnEndCont["turn_end · 立刻进入下一轮内层循环"]
    CheckSteer -->|"否"| MoreTools{"还有剩余 tool_calls?"}
    MoreTools -->|"是"| ExecTool
    MoreTools -->|"否"| TurnEndCont
    TurnEndCont --> TurnStart

    HasTools -->|"否"| FinishHook["3. turn_end · 询问宿主 finish_turn 决策"]
    FinishHook --> CheckFollow{"drain_follow_up() 有排队追问?"}
    CheckFollow -->|"是"| InjectFU["注入 Follow-up 消息 · 开启新一轮外层循环"]
    InjectFU --> TurnStart
    CheckFollow -->|"否"| End(["agent_end(new_messages) · 结束"])

    style Start fill:#164e63,color:#ffffff,stroke:#0e3a4a
    style End fill:#0e3a4a,color:#ffffff,stroke:#0e3a4a
    style SkipRest fill:#fefce8,stroke:#b45309,color:#92400e
```
*图 3-1：Phase 3 纯净 Agent Loop 双层循环与 Steering / Follow-up 调度状态机*

#### 逐帧剧场：输入 `"6 乘 7 等于多少？"` 时，循环内部发生了什么？

| 步序 | 当前动作 | `messages` 列表变化（条数） | 对外发出的关键 `AgentEvent` |
| :--- | :--- | :--- | :--- |
| 1 | 用户提问入列，启动循环 | `[User("6*7?")]`（1 条） | `AgentStartEvent` → `TurnStartEvent` |
| 2 | 第 1 轮调模型，模型决定调用 `calc` | 追加 `Assistant(ToolCall)`（2 条） | `MessageStart` → `MessageUpdate*` → `MessageEnd` |
| 3 | 执行 `calc(expr="6 * 7")` 得到 `"42"` | 追加 `ToolResult("42")`（3 条） | `ToolExecutionStart` → `ToolExecutionEnd` → `MessageEnd(toolResult)` |
| 4 | 第 1 轮收尾，因为有工具结果，继续内层循环 | 保持 3 条 | `TurnEndEvent` → `TurnStartEvent` |
| 5 | 第 2 轮把全部 3 条发给模型，模型说出答案 | 追加 `Assistant("答案是 42。")`（4 条） | `MessageStart` → `MessageUpdate*` → `MessageEnd` |
| 6 | 无工具调用、无插话、无追问，退出循环 | 最终 4 条 | `TurnEndEvent` → `AgentEndEvent` |

### 3.2 核心源码分段精讲：`src/tau_agent/loop.py`

下面带着上面的 25 行骨架和 6 步时间线，分段精读 `run_agent_loop()` 的真实源码。

#### 第一段：函数签名、初始化与双层循环结构（L54–L170）

记住一句口诀就能看懂双层 `while` 循环：**“内层跑工具与中途纠偏（Steering），外层接续回合后的新追问（Follow-up）”**。

- **内层循环**：模型刚调用完工具、或者用户中途插了话（Steering），必须马不停蹄地把新情况喂回给模型。
- **外层循环**：当内层循环终于没有工具可调、模型准备收尾时，先别急着退出，问一句 `drain_follow_up()`——如果用户在等待期间提前排了下一句追问，直接把追问塞进 `messages` 再开一轮！

**源码：`src/tau_agent/loop.py`（L54–L170 · run_agent_loop 签名与核心流式回合）**

```python
# [中文注释] 【心脏引擎】纯净双层智能体循环：外层调度 Follow-up，内层驱动模型推理与工具执行
async def run_agent_loop(
    *,
    provider: ModelProvider,
    model: str,
    system: str,
    messages: list[AgentMessage],
    tools: list[AgentTool],
    prompts: Sequence[AgentMessage] = (),
    prelude_messages: Sequence[AgentMessage] = (),
    max_turns: int | None = None,
    signal: CancellationToken | None = None,
    session_id: str | None = None,
    get_steering_messages: Callable[[], Sequence[AgentMessage]] | None = None,
    get_follow_up_messages: Callable[[], Sequence[AgentMessage]] | None = None,
    before_tool_call: BeforeToolCall | None = None,
    after_tool_call: AfterToolCall | None = None,
    finish_turn: FinishTurn | None = None,
) -> AsyncIterator[AgentEvent]:
    """Run the provider/tool loop and emit Pi-compatible agent events."""
    new_messages = list(prompts)
    if prompts:
        messages.extend(prompts)

    yield AgentStartEvent()
    yield TurnStartEvent()
    for message in prelude_messages:
        yield MessageStartEvent(message=message)
        yield MessageEndEvent(message=message)
    for prompt in prompts:
        yield MessageStartEvent(message=prompt)
        yield MessageEndEvent(message=prompt)

    if max_turns is not None and max_turns < 1:
        error = _error_message(model, "max_turns must be at least 1")
        messages.append(error)
        new_messages.append(error)
        yield MessageStartEvent(message=error)
        yield MessageEndEvent(message=error)
        await _finish_turn(finish_turn, error, (), messages, new_messages, signal)
        yield TurnEndEvent(message=error)
        yield AgentEndEvent(messages=new_messages)
        return

    tool_by_name = {tool.name: tool for tool in tools}
    turn = 1
    first_turn = True
    pending = tuple(get_steering_messages() if get_steering_messages else ())
    # Error text of the tool call that cancelled the run, e.g. a hook's reason.
    stop_note: str | None = None
    explicit_continuation = False

    while True:
        has_more_tools = True
        while has_more_tools or pending:
            if not first_turn:
                yield TurnStartEvent()
            first_turn = False

            for message in pending:
                messages.append(message)
                new_messages.append(message)
                yield MessageStartEvent(message=message)
                yield MessageEndEvent(message=message)
            pending = ()

            if max_turns is not None and turn > max_turns:
                error = _error_message(model, f"Agent stopped after max_turns={max_turns}")
                messages.append(error)
                new_messages.append(error)
                yield MessageStartEvent(message=error)
                yield MessageEndEvent(message=error)
                await _finish_turn(finish_turn, error, (), messages, new_messages, signal)
                yield TurnEndEvent(message=error)
                yield AgentEndEvent(messages=new_messages)
                return

            if signal is not None and signal.is_cancelled():
                # A request started after a cancel would fail as a provider error.
                aborted = _aborted_message(model, stop_note)
                messages.append(aborted)
                new_messages.append(aborted)
                yield MessageStartEvent(message=aborted)
                yield MessageEndEvent(message=aborted)
                await _finish_turn(finish_turn, aborted, (), messages, new_messages, signal)
                yield TurnEndEvent(message=aborted)
                yield AgentEndEvent(messages=new_messages)
                return

            # Python async generators cannot pass a yielding callback through a
            # normal await cleanly, so consume the assistant sub-generator and
            # retain its final message through the terminal event.
            assistant = None
            async for event in _assistant_events(
                provider=provider,
                model=model,
                system=system,
                messages=_provider_context(messages),
                tools=tools,
                signal=signal,
                session_id=session_id,
            ):
                yield event
                if isinstance(event, MessageEndEvent) and isinstance(
                    event.message, AssistantMessage
                ):
                    assistant = event.message

            if assistant is None:  # defensive: _assistant_events always terminates
                assistant = _error_message(model, "Provider produced no assistant message")
                yield MessageStartEvent(message=assistant)
                yield MessageEndEvent(message=assistant)

            messages.append(assistant)
            new_messages.append(assistant)
            if assistant.stop_reason in {"error", "aborted"}:
                await _finish_turn(finish_turn, assistant, (), messages, new_messages, signal)
                yield TurnEndEvent(message=assistant)
```

#### 第二段：工具顺序执行、Steering 中途纠偏与回合收尾（L171–L278）

仔细看第 171–255 行的 **Steering（中途纠偏）机制**！假设模型一口气开了 3 张工单：`[bash("npm test"), edit("a.py"), edit("b.py")]`。在第 1 个工具跑完的瞬间，用户发现方向错了，在界面里插话：“别改 a.py 和 b.py 了，直接回滚！”。

循环会在**每个工具执行完毕后**调用 `drain_steering()`：一旦拿到插话消息，立刻用 `_skip_tool_call()` 给剩下的 `edit("a.py")` 和 `edit("b.py")` 生成标准的 `"Skipped due to queued user message"` 错误结果。**为什么不能直接把剩下两个工具丢掉不管？** 因为 Anthropic/OpenAI 等主流 API 有一条死规定：历史记录里**每一个 `tool_call_id` 都必须有配对的 `ToolResultMessage`**，少一个就会直接报 HTTP 400 协议错误！

**源码：`src/tau_agent/loop.py`（L171–L278 · 工具循环、Steering 跳工具与 Follow-up 排空）**

```python
                yield AgentEndEvent(messages=new_messages)
                return

            tool_results: list[ToolResultMessage] = []
            calls = list(assistant.tool_calls)
            all_tools_terminate = True
            steering_after_tool: tuple[AgentMessage, ...] = ()
            for index, call in enumerate(calls):
                cancelled_before = signal is not None and signal.is_cancelled()
                call_events = (
                    _skip_tool_call(
                        call,
                        reason="Skipped due to queued user message.",
                        after_tool_call=after_tool_call,
                    )
                    if steering_after_tool
                    else _execute_tool_call(
                        call,
                        tool_by_name,
                        signal,
                        before_tool_call,
                        after_tool_call,
                    )
                )
                async for event in call_events:
                    if isinstance(event, ToolExecutionEndEvent):
                        all_tools_terminate = all_tools_terminate and event.result.terminate is True
                    yield event
                    if isinstance(event, MessageEndEvent) and isinstance(
                        event.message, ToolResultMessage
                    ):
                        tool_results.append(event.message)
                        messages.append(event.message)
                        new_messages.append(event.message)
                        if (
                            stop_note is None
                            and not cancelled_before
                            and signal is not None
                            and signal.is_cancelled()
                            and event.message.is_error
                        ):
                            stop_note = event.message.text or None
                if (
                    not steering_after_tool
                    and index < len(calls) - 1
                    and get_steering_messages is not None
                    and not (signal is not None and signal.is_cancelled())
                ):
                    steering_after_tool = tuple(get_steering_messages())

            # Termination is a batch scheduling hint, not an interruption of
            # sibling tools or cancellation. Only final, post-hook results count.
            has_more_tools = bool(calls) and (
                not all_tools_terminate or (signal is not None and signal.is_cancelled())
            )
            decision = await _finish_turn(
                finish_turn, assistant, tool_results, messages, new_messages, signal
            )
            yield TurnEndEvent(message=assistant, tool_results=tool_results)
            if decision is not None and decision.action == "end":
                yield AgentEndEvent(messages=new_messages)
                return

            turn += 1
            explicit_continuation = decision is not None and decision.action == "continue"
            pending = (
                steering_after_tool
                if steering_after_tool
                else tuple(get_steering_messages() if get_steering_messages else ())
            )
            if has_more_tools or pending:
                explicit_continuation = False

        follow_ups = tuple(get_follow_up_messages() if get_follow_up_messages else ())
        if follow_ups:
            pending = follow_ups
            explicit_continuation = False
            continue
        if explicit_continuation:
            explicit_continuation = False
            continue
        break

    yield AgentEndEvent(messages=new_messages)


# [中文注释] 【回合收尾】发出 TurnEndEvent 前调用宿主 finish_turn 钩子，决定继续或结束
async def _finish_turn(
    callback: FinishTurn | None,
    message: AssistantMessage,
    tool_results: Sequence[ToolResultMessage],
    messages: Sequence[AgentMessage],
    new_messages: Sequence[AgentMessage],
    signal: CancellationToken | None,
) -> AgentTurnDecision | None:
    if callback is None:
        return None
    decision = callback(
        AgentTurnContext(
            message=message,
            tool_results=tuple(tool_results),
            messages=tuple(messages),
            new_messages=tuple(new_messages),
        ),
        signal,
    )
    return await decision if isawaitable(decision) else decision


```

#### 第三段：助手流式事件转发、计时统计与工具安全执行器（L279–L432）

这一段展示了三个关键细节：
1. **`_provider_context()`**：如果注入了 `transform_context` 钩子（例如 Phase 22 的自动压缩或 Phase 21 扩展），就在发给 Provider 前动态变换消息列表，而不破坏原始转录。
2. **`_assistant_events()`**：消费 `provider.stream_response()`，将每个流式增量包装成 `MessageUpdateEvent` 发给上层，并在结束时附加精确的 `ResponseTiming`（首字延迟 TTFT、总耗时、生成速度）。
3. **`_skip_tool_call()` & `_emit_tool_result_events()`**：无论工具是正常执行、被插话跳过、还是被用户取消，都严格遵守 `ToolExecutionStart → ToolExecutionEnd → MessageStart(toolResult) → MessageEnd(toolResult)` 的事件顺序。

**源码：`src/tau_agent/loop.py`（L279–L432 · 事件转发、首字延迟统计与跳过工具处理）**

```python
# [中文注释] 【上下文变换】请求前执行可选 transform_context 钩子（用于压缩或扩展改写）
def _provider_context(messages: list[AgentMessage]) -> list[AgentMessage]:
    """Return replayable messages while retaining failures in durable history.

    Providers cannot consistently accept an assistant turn with no content. Tau
    persists terminal failures for diagnostics, but an empty failed or aborted
    turn is not model context and must not poison the next request.
    """
    replayable = tuple(
        message
        for message in messages
        if not (
            isinstance(message, AssistantMessage)
            and message.stop_reason in {"error", "aborted"}
            and not message.content
        )
    )
    return list(repair_tool_history(replayable).messages)


# [中文注释] 【流式桥接】消费 Provider 事件并包装为 MessageUpdateEvent，同时计算首字延迟
async def _assistant_events(
    *,
    provider: ModelProvider,
    model: str,
    system: str,
    messages: list[AgentMessage],
    tools: list[AgentTool],
    signal: CancellationToken | None,
    session_id: str | None,
) -> AsyncIterator[AgentEvent]:
    source: AsyncIterator[AssistantMessageEvent] = provider.stream_response(
        model=model,
        system=system,
        messages=messages,
        tools=tools,
        signal=signal,
        session_id=session_id,
    )
    started = False
    provider_elapsed_ns = 0
    first_output_elapsed_ns: int | None = None
    source_iterator = source.__aiter__()
    while True:
        wait_started_ns = monotonic_ns()
        try:
            event = await anext(source_iterator)
        except StopAsyncIteration:
            break
        provider_elapsed_ns += max(0, monotonic_ns() - wait_started_ns)
        if first_output_elapsed_ns is None and isinstance(
            event,
            (
                TextDeltaEvent,
                ThinkingDeltaEvent,
                ToolCallStartEvent,
                ToolCallDeltaEvent,
                ToolCallEndEvent,
            ),
        ):
            first_output_elapsed_ns = provider_elapsed_ns
        if isinstance(event, AssistantStartEvent):
            started = True
            yield MessageStartEvent(message=event.partial)
        elif isinstance(event, AssistantDoneEvent):
            event.message.timing = _response_timing(
                first_output_elapsed_ns,
                provider_elapsed_ns,
            )
            if not started:
                yield MessageStartEvent(message=event.message)
            yield MessageEndEvent(message=event.message)
        elif isinstance(event, AssistantErrorEvent):
            event.error.timing = _response_timing(
                first_output_elapsed_ns,
                provider_elapsed_ns,
            )
            if not started:
                yield MessageStartEvent(message=event.error)
            yield MessageEndEvent(message=event.error)
        else:
            yield MessageUpdateEvent(
                message=event.partial,
                assistant_message_event=event,
            )


def _response_timing(
    first_output_elapsed_ns: int | None,
    total_elapsed_ns: int,
) -> ResponseTiming:
    """Build persistable durations from time spent awaiting provider events."""
    return ResponseTiming(
        time_to_first_output_ms=(
            first_output_elapsed_ns // 1_000_000 if first_output_elapsed_ns is not None else None
        ),
        total_duration_ms=total_elapsed_ns // 1_000_000,
    )


# [中文注释] 【纠偏保护】收到 Steering 插话或取消时，为剩余工具补发跳过结果保持协议配对
async def _skip_tool_call(
    call: ToolCall,
    *,
    reason: str,
    after_tool_call: AfterToolCall | None,
) -> AsyncIterator[AgentEvent]:
    """Emit standard skipped tool events when mid-batch steering interrupts.

    The tool never runs, so ``before_tool_call`` is intentionally not invoked
    (there is nothing to approve or block). ``after_tool_call`` still sees the
    synthetic error result so result-shaping hooks observe every tool call that
    produces a ``ToolResultMessage``.
    """
    yield ToolExecutionStartEvent(
        tool_call_id=call.id,
        tool_name=call.name,
        args=call.arguments,
    )
    async for event in _emit_tool_result_events(
        call,
        _error_result(reason),
        is_error=True,
        after_tool_call=after_tool_call,
    ):
        yield event


async def _emit_tool_result_events(
    call: ToolCall,
    result: AgentToolResult,
    *,
    is_error: bool,
    after_tool_call: AfterToolCall | None,
) -> AsyncIterator[AgentEvent]:
    """Run after-tool hooks and emit end + message events for one tool call."""
    if after_tool_call is not None:
        result, is_error = await after_tool_call(call, result, is_error)

    yield ToolExecutionEndEvent(
        tool_call_id=call.id,
        tool_name=call.name,
        result=result,
        is_error=is_error,
    )
    message = ToolResultMessage(
        tool_call_id=call.id,
        tool_name=call.name,
        content=result.content,
        details=result.details,
        added_tool_names=result.added_tool_names,
        is_error=is_error,
    )
    yield MessageStartEvent(message=message)
    yield MessageEndEvent(message=message)


```

#### 第四段：单次工具调用的异常隔离与实时进度推送（L433–L523）

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：为什么这里要用 `anyio.create_memory_object_stream`？**
> 初学者看到 L460 附近的 `create_memory_object_stream` 和 `create_task_group` 往往一头雾水。其实原因特别直观：Python 语法规定，**普通回调函数（`on_update`）里面不能直接替外层生成器执行 `yield`！**
> Tau 的解法就像**「餐厅厨房的传菜口」**：
> 1. 用 `anyio.create_memory_object_stream()` 开一个内存传菜口，拿到“递菜口（`send_stream`）”和“端菜口（`receive_stream`）”。
> 2. 在 `anyio.create_task_group()` 里启动一个后台任务跑工具：工具每触发一次 `on_update`，就把进度塞进 `send_stream`；工具跑完就把最终结果也塞进去，然后关闭 `send_stream`。
> 3. 主协程这边悠闲地 `async for item in receive_stream:`，拿到一条就 `yield` 一条给前端！既不丢进度，又能把工具异常捕获后变成 `is_error=True` 的消息喂回给模型自愈。

**源码：`src/tau_agent/loop.py`（L433–L523 · AnyIO 内存通道驱动的工具进度与异常隔离）**

```python
# [中文注释] 【核心方法】通过 AnyIO 内存通道并发执行工具并实时转发进度，异常自动转错误结果
async def _execute_tool_call(
    call: ToolCall,
    tools: Mapping[str, AgentTool],
    signal: CancellationToken | None,
    before_tool_call: BeforeToolCall | None,
    after_tool_call: AfterToolCall | None,
) -> AsyncIterator[AgentEvent]:
    yield ToolExecutionStartEvent(
        tool_call_id=call.id,
        tool_name=call.name,
        args=call.arguments,
    )

    blocked = False
    block_reason: str | None = None
    if before_tool_call is not None:
        blocked, block_reason = await before_tool_call(call)

    if blocked:
        result = _error_result(block_reason or "Tool execution was blocked")
        is_error = True
    elif signal is not None and signal.is_cancelled():
        result = _error_result("Operation aborted")
        is_error = True
    else:
        tool = tools.get(call.name)
        if tool is None:
            result = _error_result(f"Tool {call.name} not found")
            is_error = True
        else:
            result, is_error, updates = await _run_tool(tool, call, signal)
            for update in updates:
                yield ToolExecutionUpdateEvent(
                    tool_call_id=call.id,
                    tool_name=call.name,
                    args=call.arguments,
                    partial_result=update,
                )

    async for event in _emit_tool_result_events(
        call,
        result,
        is_error=is_error,
        after_tool_call=after_tool_call,
    ):
        yield event


# [中文注释] 【异常隔离】查找并执行单个 AgentTool，捕获未预期异常防止整轮对话崩溃
async def _run_tool(
    tool: AgentTool,
    call: ToolCall,
    signal: CancellationToken | None,
) -> tuple[AgentToolResult, bool, list[AgentToolResult]]:
    updates: list[AgentToolResult] = []
    accepting = True

    def on_update(partial: AgentToolResult) -> None:
        if accepting:
            updates.append(partial.model_copy(deep=True))

    try:
        result = await tool.execute(call.id, call.arguments, signal, on_update)
        return result, False, updates
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - tools are an isolation boundary
        return _error_result(str(exc)), True, updates
    finally:
        accepting = False


def _error_result(message: str) -> AgentToolResult:
    return AgentToolResult(content=[TextContent(text=message)], details={})


def _error_message(model: str, message: str) -> AssistantMessage:
    return AssistantMessage(
        model=model,
        content=[],
        stop_reason="error",
        error_message=message,
    )


def _aborted_message(model: str, reason: str | None) -> AssistantMessage:
    return AssistantMessage(
        model=model,
        content=[],
        stop_reason="aborted",
        error_message=reason or "Operation aborted",
    )
```

### 3.3 工具历史自愈：`src/tau_agent/tool_history.py`

在真实工程中，进程崩溃、用户强行 `Ctrl+C` 或网络超时，都可能导致病历本里出现“悬空的工具调用”（有 `AssistantMessage(tool_calls=[...])`，却缺少对应的 `ToolResultMessage`）。正如前面说的，少一张回执单就会让后续 API 请求全部报 400 错误。

`src/tau_agent/tool_history.py` 在恢复会话或发起新请求前自动扫描并修补这些孤儿调用，插入合成的中断结果，保证对话永远不会因为一次崩溃而彻底“变砖”。

**源码：`src/tau_agent/tool_history.py`（L1–L115 · 悬空工具调用检测与自动修复）**

```python
"""Provider-safe repair of malformed tool-call message history."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from tau_agent.messages import (
    AgentMessage,
    AssistantMessage,
    TextContent,
    ToolCall,
    ToolResultMessage,
)

_INTERRUPTED_TOOL_RESULT = "Tool call interrupted by user"


@dataclass(frozen=True, slots=True)
class ToolHistoryRepair:
    """A provider-safe transcript plus a summary of deterministic repairs."""

    messages: tuple[AgentMessage, ...]
    changed: bool = False
    synthesized_results: int = 0
    dropped_orphan_results: int = 0
    dropped_duplicate_results: int = 0
    reordered_results: int = 0

    def diagnostic_data(self) -> dict[str, int]:
        """Return JSON-safe counters for durable session diagnostics."""
        return {
            "synthesizedResults": self.synthesized_results,
            "droppedOrphanResults": self.dropped_orphan_results,
            "droppedDuplicateResults": self.dropped_duplicate_results,
            "reorderedResults": self.reordered_results,
        }


# [中文注释] 【历史自愈】扫描悬空未闭合的 tool_call，自动补插合成中断结果防 API 报错
def repair_tool_history(messages: tuple[AgentMessage, ...]) -> ToolHistoryRepair:
    """Return history where every tool call has exactly one adjacent result.

    Existing result messages are moved beside their calls. Missing results get a
    deterministic interruption error. Results with no call are omitted because
    a missing call's arguments cannot be reconstructed safely. When duplicate
    results exist, a real result is preferred over Tau's synthetic interruption.
    """
    call_occurrences: list[tuple[tuple[int, int], ToolCall, int]] = []
    for message_index, message in enumerate(messages):
        if not isinstance(message, AssistantMessage):
            continue
        for call_offset, call in enumerate(message.tool_calls, start=1):
            call_occurrences.append(
                ((message_index, call_offset), call, message_index + call_offset)
            )

    results_by_id: dict[str, list[tuple[int, ToolResultMessage]]] = defaultdict(list)
    for message_index, message in enumerate(messages):
        if isinstance(message, ToolResultMessage):
            results_by_id[message.tool_call_id].append((message_index, message))

    selected_results: dict[tuple[int, int], tuple[int | None, ToolResultMessage]] = {}
    used_result_positions: set[int] = set()

    # Reserve already-adjacent pairs first. This keeps valid repeated IDs paired
    # with their own turn rather than letting an earlier occurrence consume them.
    for occurrence, call, expected_position in call_occurrences:
        if expected_position >= len(messages):
            continue
        candidate = messages[expected_position]
        if (
            isinstance(candidate, ToolResultMessage)
            and candidate.tool_call_id == call.id
            and expected_position not in used_result_positions
        ):
            selected_results[occurrence] = (expected_position, candidate)
            used_result_positions.add(expected_position)

    synthesized_results = 0
    for occurrence, call, _expected_position in call_occurrences:
        if occurrence in selected_results:
            continue
        candidates = [
            candidate
            for candidate in results_by_id.get(call.id, [])
            if candidate[0] not in used_result_positions
        ]
        if candidates:
            after_call = [candidate for candidate in candidates if candidate[0] > occurrence[0]]
            candidate_pool = after_call or candidates
            selected = next(
                (
                    candidate
                    for candidate in candidate_pool
                    if not _is_interruption_result(candidate[1])
                ),
                candidate_pool[0],
            )
            selected_results[occurrence] = selected
            used_result_positions.add(selected[0])
            continue
        selected_results[occurrence] = (
            None,
            ToolResultMessage(
                tool_call_id=call.id,
                tool_name=call.name,
                content=[TextContent(text=_INTERRUPTED_TOOL_RESULT)],
                is_error=True,
            ),
        )
        synthesized_results += 1

    # If every call occurrence is already paired and a real extra result remains,
    # prefer it over a selected synthetic interruption for the same ID.
    for occurrence, call, _expected_position in call_occurrences:
```

### 3.4 从 0 复刻第 3 步：写出 60 行 `mini_loop.py`（跑通完整工具闭环！）

> [!TIP] **🧪 动手复刻实验：动手实验 3：把 `mini_types`、`mini_provider` 和一个自定义 `calc` 工具串成真正的 Agent Loop！**
> 在 `mini_tau/` 目录下新建 `mini_loop.py`。这段代码完整实现了“流式输出 + 自动查工具执行 + 异常隔离 + Steering 插话跳过剩余工具”，直接运行即可亲眼见证双轮推理闭环！

```python
# mini_tau/mini_loop.py —— 第 3 步：纯净 Agent Loop（推理 → 行动 → 观察）
from __future__ import annotations
import asyncio
from collections.abc import AsyncIterator, Callable
from mini_types import (
    AssistantMessage, Message, MiniEvent, MiniTool,
    TextContent, ToolCall, ToolResultMessage, UserMessage,
)
from mini_provider import MiniFakeProvider

async def run_mini_loop(
    provider: MiniFakeProvider,
    messages: list[Message],
    tools: list[MiniTool],
    *,
    is_cancelled: Callable[[], bool] = lambda: False,
    drain_steering: Callable[[], list[Message]] = lambda: [],
) -> AsyncIterator[MiniEvent]:
    tool_map = {t.name: t for t in tools}
    yield MiniEvent("agent_start")

    while not is_cancelled():
        yield MiniEvent("turn_start")
        assistant_msg: AssistantMessage | None = None

        # 1. 消费模型流，边收边转发给外层
        async for ev in provider.stream_response(messages):
            if is_cancelled():
                yield MiniEvent("agent_end", data="cancelled")
                return
            if ev.type == "text_delta":
                yield ev
            elif ev.type == "assistant_done":
                assistant_msg = ev.data

        assert assistant_msg is not None
        messages.append(assistant_msg)

        # 2. 没有工具调用？本场对话圆满结束！
        if not assistant_msg.tool_calls:
            yield MiniEvent("turn_end")
            break

        # 3. 顺序执行工具，并在每个工具后检查 Steering 插话
        steering_msgs: list[Message] = []
        for idx, call in enumerate(assistant_msg.tool_calls):
            yield MiniEvent("tool_start", data=call)
            tool = tool_map.get(call.name)
            try:
                if tool is None:
                    raise ValueError(f"未知工具: {call.name}")
                out = await tool.executor(call.arguments)
                res = ToolResultMessage(tool_call_id=call.id, tool_name=call.name, text=out)
            except Exception as exc:
                # 异常隔离：不崩溃，而是把报错喂回给模型自愈！
                res = ToolResultMessage(
                    tool_call_id=call.id, tool_name=call.name, text=f"Error: {exc}", is_error=True
                )
            messages.append(res)
            yield MiniEvent("tool_end", data=res)

            # 检查用户是否中途插话（Steering）
            steering_msgs = drain_steering()
            if steering_msgs:
                # 给剩余未执行的工具补齐“已跳过”回执，满足 API 配对铁律
                for skipped in assistant_msg.tool_calls[idx + 1:]:
                    messages.append(ToolResultMessage(
                        tool_call_id=skipped.id, tool_name=skipped.name,
                        text="Skipped due to steering", is_error=True,
                    ))
                messages.extend(steering_msgs)
                break

        yield MiniEvent("turn_end")

    yield MiniEvent("agent_end", data=len(messages))

async def _demo():
    async def calc_exec(args: dict) -> str:
        return str(eval(args["expr"], {"__builtins__": {}}))

    calc = MiniTool(name="calc", description="计算数学表达式", executor=calc_exec)
    provider = MiniFakeProvider(script=[
        AssistantMessage(content=[
            TextContent(text="我调用计算器算一下："),
            ToolCall(id="c1", name="calc", arguments={"expr": "6 * 7"}),
        ]),
        AssistantMessage(content=[TextContent(text="算出来了，6 乘 7 等于 42！")]),
    ])
    history: list[Message] = [UserMessage(content="6 乘 7 等于多少？")]

    async for ev in run_mini_loop(provider, history, [calc]):
        if ev.type == "text_delta":
            print(ev.data, end="", flush=True)
        elif ev.type == "tool_end":
            print(f"\n[工具返回] {ev.data.tool_name} => {ev.data.text}")
        elif ev.type == "agent_end":
            print(f"\n[结束] 对话历史共 {ev.data} 条消息")

if __name__ == "__main__":
    asyncio.run(_demo())
```

运行 `python3 mini_loop.py`，你会看到：
```text
我调用计算器算一下：
[工具返回] calc => 42
算出来了，6 乘 7 等于 42！
[结束] 对话历史共 4 条消息
```
恭喜！你刚刚亲手跑通了现代 AI Coding Agent 最核心的推理-工具闭环！

## Phase 4：可复用有状态大脑（`AgentHarness`）

### 4.1 设计动机：从“裸发动机”到“带方向盘和急停按钮的整车”

很多初学者会问：“Phase 3 的 `run_agent_loop()` 已经能跑通多轮对话和工具调用了，为什么 Phase 4 还要再套一层 `AgentHarness`？”

用**汽车**来类比一眼就能明白：

| 维度 | Phase 3：`run_agent_loop()`（裸发动机） | Phase 4：`AgentHarness`（整车底盘） |
| :--- | :--- | :--- |
| 状态保存 | **无状态**：调用方得自己托管 `messages` 列表 | **独占保护**：内部封装 `self._messages`，对外只暴露只读 `tuple` |
| 并发保护 | 不管防重入，同时调两次会把历史写乱 | `_running` 标志锁：同一时刻只允许跑一个 `prompt()` |
| 事件消费 | 只有 `async for` 那一个调用者能收到事件 | **多播订阅 `subscribe()`**：TUI、日志、计费器、扩展同时收事件 |
| 中断与插话 | 调用方得自己造取消令牌和队列 | 内置 **`cancel()` 急停按钮**、**`steer()` 变道插话**、**`follow_up()` 排队追问** |

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：为什么 `harness.messages` 返回 `tuple` 而不是 `list`？**
> 在 Python 里，`list` 是可变的。如果 `AgentHarness` 直接 `return self._messages`，外部代码不小心写了一句 `harness.messages.clear()` 或 `append(...)`，就会在神不知鬼不觉中把核心对话历史改坏！返回 `tuple(self._messages)` 是一种**防御性编程（Defensive Copy）**：外部随便读、随便遍历，但绝对改不动内核数据。

Phase 4 的 `src/tau_agent/harness.py` 是整个 `tau_agent` 层的最高抽象，负责：

1. **独占并保护对话转录（Transcript）**：内部持有 `self._messages: list[AgentMessage]`，对外通过 `harness.messages` 仅暴露不可变 `tuple` 快照。
2. **并发运行保护与消息排队**：同一时刻只允许一个 `prompt()` / `continue_()` 运行；若正在运行时收到新的用户输入，可通过 `steer()`（中途纠偏）或 `follow_up()`（回合后追问）安全入队。
3. **多播事件订阅（`subscribe`）**：除了 `async for event in harness.prompt(...)` 主动迭代外，任意数量的旁路观察者（持久化钩子、Token 统计、扩展钩子）都可以通过 `unsubscribe = harness.subscribe(listener)` 零侵入地收到同样的事件流。
4. **一键取消（`cancel()`）**：管理当前轮次的 `SimpleCancellationToken`，供 TUI 的 `Escape` 键或 RPC 的 `abort` 命令随时触发。

```mermaid
flowchart LR
    subgraph Inputs["外部控制指令"]
        I1["prompt() / continue_()"]
        I2["steer() 中途纠偏"]
        I3["follow_up() 排队追问"]
        I4["cancel() 急停按钮"]
    end

    subgraph Brain["AgentHarness (可复用有状态大脑)"]
        Lock["_running 并发保护锁"]
        Hist["_messages 私有历史<br/>(对外仅暴露只读 tuple)"]
        Token["SimpleCancellationToken"]
        Core["run_agent_loop()"]
        Pub["subscribe() 多播广播器"]
    end

    subgraph Subs["旁路订阅者 (零侵入扩展)"]
        S1["TUI / Print / RPC 前端"]
        S2["CodingSession 实时落盘"]
        S3["Token 与费用统计"]
        S4["Phase 21 扩展监听器"]
    end

    I1 --> Lock --> Core
    I2 --> Core
    I3 --> Core
    I4 --> Token --> Core
    Core <--> Hist
    Core --> Pub
    Pub --> S1
    Pub --> S2
    Pub --> S3
    Pub --> S4

    style Brain fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style Subs fill:#f0f7f9,stroke:#164e63,stroke-width:1.5px,color:#0e3a4a
```
*图 4-1：Phase 4 `AgentHarness` 有状态大脑、控制队列与多播订阅架构*

### 4.2 核心源码全量精讲：`src/tau_agent/harness.py`

`harness.py` 全文仅 262 行，每一行都极其精炼，值得对照上面的概念通篇精读：

**源码：`src/tau_agent/harness.py`（L1–L145 · AgentHarnessConfig、取消令牌与初始化）**

```python
"""Stateful reusable agent harness built on the Pi-compatible loop."""

from __future__ import annotations

from collections import deque
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from inspect import isawaitable
from typing import Literal

from tau_agent.events import AgentEvent, MessageEndEvent, MessageStartEvent
from tau_agent.loop import AfterToolCall, BeforeToolCall, run_agent_loop
from tau_agent.messages import (
    AgentMessage,
    AssistantMessage,
    TextContent,
    ToolResultMessage,
    UserMessage,
)
from tau_agent.provider import ModelProvider
from tau_agent.tools import AgentTool
from tau_agent.turns import FinishTurn

EventListener = Callable[[AgentEvent], Awaitable[None] | None]
QueueMode = Literal["one_at_a_time", "all"]


@dataclass(frozen=True, slots=True)
# [中文注释] 【队列快照】只读展示当前排队的 Steering（插话）与 Follow-up（追问）消息
class QueuedMessages:
    steering: tuple[AgentMessage, ...] = ()
    follow_up: tuple[AgentMessage, ...] = ()

    @property
    def count(self) -> int:
        return len(self.steering) + len(self.follow_up)


@dataclass(slots=True)
# [中文注释] 【引擎配置】封装 Provider、模型名、系统提示词、工具集与最大回合数等稳定参数
class AgentHarnessConfig:
    provider: ModelProvider
    model: str
    system: str
    tools: list[AgentTool] = field(default_factory=list)
    max_turns: int | None = None
    queue_mode: QueueMode = "one_at_a_time"
    session_id: str | None = None
    before_tool_call: BeforeToolCall | None = None
    after_tool_call: AfterToolCall | None = None
    finish_turn: FinishTurn | None = None


# [中文注释] 【取消实现】轻量级内存取消令牌，由 harness.cancel() 触发
class SimpleCancellationToken:
    def __init__(self) -> None:
        self._cancelled = False

    # [中文注释] 【实时中止】向当前运行中的流式请求与工具发出取消信号
    def cancel(self) -> None:
        self._cancelled = True

    def is_cancelled(self) -> bool:
        return self._cancelled


# [中文注释] 【核心大脑】可复用有状态智能体封装：独占转录、管理并发锁、事件多播与队列
class AgentHarness:
    """Reusable stateful agent brain independent of coding/UI policy."""

    def __init__(
        self,
        config: AgentHarnessConfig,
        *,
        messages: Sequence[AgentMessage] = (),
    ) -> None:
        self._config = config
        self._messages = list(messages)
        self._listeners: list[EventListener] = []
        self._current_signal: SimpleCancellationToken | None = None
        self._running = False
        self._steering_queue: deque[AgentMessage] = deque()
        self._follow_up_queue: deque[AgentMessage] = deque()

    @property
    def messages(self) -> tuple[AgentMessage, ...]:
        return tuple(self._messages)

    @property
    def config(self) -> AgentHarnessConfig:
        return self._config

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def queued_messages(self) -> QueuedMessages:
        return QueuedMessages(tuple(self._steering_queue), tuple(self._follow_up_queue))

    @property
    def pending_message_count(self) -> int:
        return self.queued_messages.count

    def has_queued_messages(self) -> bool:
        return bool(self._steering_queue or self._follow_up_queue)

    def append_message(self, message: AgentMessage) -> None:
        self._messages.append(message)

    def replace_messages(self, messages: Sequence[AgentMessage]) -> None:
        self._messages = list(messages)

    # [中文注释] 【事件多播】注册旁路监听器观察所有 AgentEvent，返回幂等的取消订阅函数
    def subscribe(self, listener: EventListener) -> Callable[[], None]:
        self._listeners.append(listener)

        def unsubscribe() -> None:
            with suppress(ValueError):
                self._listeners.remove(listener)

        return unsubscribe

    def cancel(self) -> None:
        if self._current_signal is not None:
            self._current_signal.cancel()

    def steer(self, content: str) -> QueuedMessages:
        return self.steer_message(UserMessage(content=content))

    def steer_message(self, message: AgentMessage) -> QueuedMessages:
        self._steering_queue.append(message)
        return self.queued_messages

    def follow_up(self, content: str) -> QueuedMessages:
        return self.follow_up_message(UserMessage(content=content))

    def follow_up_message(self, message: AgentMessage) -> QueuedMessages:
        self._follow_up_queue.append(message)
        return self.queued_messages

    def clear_queues(self) -> QueuedMessages:
        snapshot = self.queued_messages
        self._steering_queue.clear()
        self._follow_up_queue.clear()
        return snapshot

    def pop_latest_follow_up(self) -> AgentMessage | None:
        return self._follow_up_queue.pop() if self._follow_up_queue else None

```

**源码：`src/tau_agent/harness.py`（L146–L262 · prompt/continue_ 运行主干、订阅广播与队列控制）**

```python
    def pop_latest_steering(self) -> AgentMessage | None:
        return self._steering_queue.pop() if self._steering_queue else None

    def prompt_message(self, message: AgentMessage) -> AsyncIterator[AgentEvent]:
        self._ensure_not_running()
        self._running = True
        return self._run(prompts=(message,))

    # [中文注释] 【核心入口】追加用户消息并通过事件流广播，随后启动 run_agent_loop 推理闭环
    def prompt(self, content: str) -> AsyncIterator[AgentEvent]:
        return self.prompt_message(UserMessage(content=content))

    # [中文注释] 【续跑入口】不追加新用户消息，直接基于当前转录继续驱动模型回合（用于恢复会话）
    def continue_(self) -> AsyncIterator[AgentEvent]:
        self._ensure_not_running()
        self._running = True
        return self._run()

    async def _run(
        self,
        *,
        prompts: Sequence[AgentMessage] = (),
    ) -> AsyncIterator[AgentEvent]:
        signal = SimpleCancellationToken()
        self._current_signal = signal
        try:
            # Repair dangling tool calls here, not in prompt()/continue_(),
            # so the synthetic results flow through events and reach push
            # subscribers (persistence) as well as the consumer.
            repaired_from = len(self._messages)
            self._append_interrupted_tool_results()
            repairs = self._messages[repaired_from:]
            async for event in run_agent_loop(
                provider=self._config.provider,
                model=self._config.model,
                system=self._config.system,
                messages=self._messages,
                prompts=prompts,
                prelude_messages=repairs,
                tools=self._config.tools,
                max_turns=self._config.max_turns,
                signal=signal,
                session_id=self._config.session_id,
                get_steering_messages=self._drain_steering_messages,
                get_follow_up_messages=self._drain_follow_up_messages,
                before_tool_call=self._config.before_tool_call,
                after_tool_call=self._config.after_tool_call,
                finish_turn=self._config.finish_turn,
            ):
                await self._notify(event)
                yield event
        finally:
            if signal.is_cancelled():
                repaired_from = len(self._messages)
                self._append_interrupted_tool_results()
                # The consumer is usually gone here; push the repairs to
                # subscribers. Listener errors are suppressed; cancellation
                # itself is not.
                for message in self._messages[repaired_from:]:
                    with suppress(Exception):
                        await self._notify(MessageStartEvent(message=message))
                        await self._notify(MessageEndEvent(message=message))
            if self._current_signal is signal:
                self._current_signal = None
            self._running = False

    async def _notify(self, event: AgentEvent) -> None:
        for listener in list(self._listeners):
            result = listener(event)
            if isawaitable(result):
                await result

    def _ensure_not_running(self) -> None:
        if self._running:
            raise RuntimeError(
                "AgentHarness is already running; use steer() or follow_up() to queue messages."
            )

    def _drain_steering_messages(self) -> tuple[AgentMessage, ...]:
        return self._drain_queue(self._steering_queue)

    def _drain_follow_up_messages(self) -> tuple[AgentMessage, ...]:
        return self._drain_queue(self._follow_up_queue)

    def _drain_queue(self, queue: deque[AgentMessage]) -> tuple[AgentMessage, ...]:
        if not queue:
            return ()
        if self._config.queue_mode == "all":
            messages = tuple(queue)
            queue.clear()
            return messages
        return (queue.popleft(),)

    def append_interrupted_tool_results(self) -> int:
        before = len(self._messages)
        self._append_interrupted_tool_results()
        return len(self._messages) - before

    def _append_interrupted_tool_results(self) -> None:
        returned_ids = {
            message.tool_call_id
            for message in self._messages
            if isinstance(message, ToolResultMessage)
        }
        for message in tuple(self._messages):
            if not isinstance(message, AssistantMessage):
                continue
            for call in message.tool_calls:
                if call.id in returned_ids:
                    continue
                returned_ids.add(call.id)
                self._messages.append(
                    ToolResultMessage(
                        tool_call_id=call.id,
                        tool_name=call.name,
                        content=[TextContent(text="Tool call interrupted by user")],
                        is_error=True,
                    )
                )
```

#### 关键设计细节拆解

- **为什么 `prompt()` 会先补发用户消息的 `MessageStartEvent` / `MessageEndEvent`？**（见 Phase 20.1 笔记）早期版本是前端自己把用户消息画到屏幕上，结果导致 TUI 侧边栏的 Token 统计和真实上下文不同步。重构后，`AgentHarness.prompt()` 将用户消息先写入 `_messages`，紧接着通过事件流广播出去，于是所有前端（TUI、JSON 渲染器、扩展）只需监听**唯一数据源（Event Stream）**即可保证界面与上下文 100% 同步。
- **快照隔离原则**：注意 `subscribe()` 遍历时使用 `list(self._listeners)`，避免某个监听器在回调中调用 `unsubscribe()` 引发遍历期间修改列表的异常。

### 4.3 从 0 复刻第 4 步：给你的大脑装上 `MiniHarness` + 对照真实 Tau 运行

> [!TIP] **🧪 动手复刻实验：动手实验 4：用 55 行纯 Python 完成 `mini_harness.py`，正式通关 Mini-Tau！**
> 在 `mini_tau/` 目录下新建 `mini_harness.py`，把前 3 步的成果装配成完整的有状态大脑（带历史保护、事件多播订阅、急停取消与 Steering 插话）。

```python
# mini_tau/mini_harness.py —— 第 4 步：可复用有状态大脑 MiniHarness
from __future__ import annotations
import asyncio
from collections.abc import AsyncIterator, Callable
from mini_types import AssistantMessage, Message, MiniEvent, MiniTool, TextContent, ToolCall, UserMessage
from mini_provider import MiniFakeProvider
from mini_loop import run_mini_loop

class MiniHarness:
    def __init__(self, provider: MiniFakeProvider, tools: list[MiniTool]):
        self._provider = provider
        self._tools = tools
        self._messages: list[Message] = []          # 内部私有历史，禁止外部直接篡改
        self._listeners: list[Callable[[MiniEvent], None]] = []
        self._steering: list[Message] = []          # 中途插话队列
        self._cancelled = False
        self._running = False

    @property
    def messages(self) -> tuple[Message, ...]:
        return tuple(self._messages)                # 防御性只读快照

    def subscribe(self, fn: Callable[[MiniEvent], None]) -> Callable[[], None]:
        self._listeners.append(fn)
        def unsubscribe() -> None:                  # 闭包返回“退订钥匙”
            if fn in self._listeners:
                self._listeners.remove(fn)
        return unsubscribe

    def steer(self, text: str) -> None:             # 运行中途插话纠偏
        self._steering.append(UserMessage(content=text))

    def cancel(self) -> None:                       # 红色急停按钮
        self._cancelled = True

    def _broadcast(self, ev: MiniEvent) -> None:
        for fn in list(self._listeners):            # 快照遍历，防止回调里退订报错
            fn(ev)

    async def prompt(self, text: str) -> AsyncIterator[MiniEvent]:
        if self._running:
            raise RuntimeError("智能体正在思考中，请用 steer() 插话！")
        self._running = True
        self._cancelled = False
        self._messages.append(UserMessage(content=text))
        try:
            def _drain() -> list[Message]:
                queued, self._steering = self._steering, []
                return queued

            async for ev in run_mini_loop(
                self._provider, self._messages, self._tools,
                is_cancelled=lambda: self._cancelled,
                drain_steering=_drain,
            ):
                self._broadcast(ev)                 # 同步广播给所有旁路监听器
                yield ev
        finally:
            self._running = False

async def _demo():
    async def calc_exec(args: dict) -> str:
        return str(eval(args["expr"], {"__builtins__": {}}))

    provider = MiniFakeProvider(script=[
        AssistantMessage(content=[ToolCall(id="c1", name="calc", arguments={"expr": "6 * 7"})]),
        AssistantMessage(content=[TextContent(text="答案是 42。")]),
    ])
    harness = MiniHarness(provider, [MiniTool("calc", "算术", calc_exec)])

    # 旁路监听器（模拟未来的 JSONL 持久化或 TUI 状态栏）
    unsub = harness.subscribe(lambda ev: print(f"[Listener] {ev.type}") if ev.type != "text_delta" else None)

    async for ev in harness.prompt("6 乘 7 等于多少？"):
        if ev.type == "text_delta":
            print(ev.data, end="", flush=True)
    print("\n历史消息数:", len(harness.messages))
    unsub()

if __name__ == "__main__":
    asyncio.run(_demo())
```

现在再回头对照**真实 Tau `AgentHarness`** 的端到端实战代码，你会惊奇地发现：除了类型更丰富外，它的结构、API 与你刚刚亲手写出的 `MiniHarness` 几乎一模一样！

```python
import asyncio
from tau_agent import (
    AgentHarness, AgentHarnessConfig, AgentTool, AgentToolResult,
    AssistantMessage, TextContent, ToolCall,
)
from tau_ai.events import (
    AssistantDoneEvent, AssistantStartEvent,
    TextDeltaEvent, TextEndEvent, TextStartEvent,
    ToolCallEndEvent, ToolCallStartEvent,
)
from tau_ai.fake import FakeProvider

async def calc_exec(args, *, cancellation_token=None, on_update=None):
    expr = str(args.get("expr", "0"))
    val = eval(expr, {"__builtins__": {}})  # 示例用简化求值
    return AgentToolResult(content=[TextContent(text=str(val))], details={"expr": expr})

async def main():
    calc_tool = AgentTool(
        name="calc",
        description="Evaluate a simple arithmetic expression.",
        input_schema={"type": "object", "properties": {"expr": {"type": "string"}}, "required": ["expr"]},
        executor=calc_exec,
    )
    tc = ToolCall(id="c1", name="calc", arguments={"expr": "6 * 7"})
    m1 = AssistantMessage(content=[tc], stop_reason="toolUse")
    m2 = AssistantMessage(content=[TextContent(text="答案是 42。")], stop_reason="stop")

    provider = FakeProvider(responses=[
        [AssistantStartEvent(partial=AssistantMessage()), ToolCallStartEvent(content_index=0, partial=m1),
         ToolCallEndEvent(content_index=0, tool_call=tc, partial=m1), AssistantDoneEvent(reason="toolUse", message=m1)],
        [AssistantStartEvent(partial=AssistantMessage()), TextStartEvent(content_index=0, partial=AssistantMessage()),
         TextDeltaEvent(content_index=0, delta="答案是 42。", partial=m2), TextEndEvent(content_index=0, content="答案是 42。", partial=m2),
         AssistantDoneEvent(reason="stop", message=m2)],
    ])

    harness = AgentHarness(AgentHarnessConfig(
        provider=provider, model="fake-1", system="You are a math helper.", tools=[calc_tool],
    ))
    unsub = harness.subscribe(lambda ev: print(f"[Listener] {ev.type}"))

    async for ev in harness.prompt("6 乘 7 等于多少？"):
        if ev.type == "tool_execution_end":
            print(f"[Tool] {ev.tool_name} -> {ev.result.text}")

    unsub()
    print("最终转录消息数:", len(harness.messages))  # User + Assistant(tool) + ToolResult + Assistant(final) = 4

asyncio.run(main())
```

### 4.4 Phase 1–4 通关地图：后续 24 个 Phase 全是插在哪些接缝上？

至此，你已经完全掌握了整个**可移植智能体大脑（`tau_agent` + `tau_ai`）**。后续第二篇到第六篇的 24 个 Phase 看起来很多，其实**全都是插在 Phase 1–4 留好的标准插槽上**：

| 后续模块（Phase） | 它到底挂在 Phase 1–4 的哪个接口上？ |
| :--- | :--- |
| 内置编码工具（Phase 5：`read/write/edit/bash`） | 实现 Phase 1 的 `AgentTool`，传给 `AgentHarnessConfig.tools` |
| 树状持久化与断点续跑（Phase 7 / 8 / 14） | 调用 Phase 4 的 `harness.subscribe()` 监听 `MessageEndEvent`，用 `WireModel` 写入 JSONL |
| 技能、提示词与项目上下文（Phase 9 / 10 / 19） | 拼装出一段长文本，传给 `AgentHarnessConfig.system` |
| Print / Textual TUI / JSON-RPC（Phase 11 / 12 / 28） | 消费 `harness.prompt()` 吐出的 `AgentEvent`，并在用户按 `Esc` 时调 `harness.cancel()` |
| 上下文自动压缩（Phase 22） | 挂在 Phase 3 的 `transform_context` 钩子上，发给模型前把旧历史压成摘要 |
| 扩展插件生态（Phase 21） | 同时利用 `tools` 注册、`subscribe()` 监听、`turns.py` 回合决策与 `CustomMessage` 注入 |

带着这张地图进入第二篇，你读每一章都会有“原来它就是插在这里的！”的通透感。

## Phase 2 深入专题：Google Gemini 流式完成协议、OpenAI Responses API 与跨厂商工具 ID 规范化

> [!NOTE] **进阶选读提示**
> 本节深入 `tau_ai` 的 3 个真实生产级多厂商适配细节。如果你刚跑通上面的 Mini-Tau，可以先略读建立印象，也可以直接进入第二篇学习内置编码工具与 CLI，等需要对接真实 Gemini / OpenAI Responses API 时再回来看源码细节。

### 2.6 为什么 Google Gemini 流必须检查显式 `finishReason`？

在 `dev-notes/google-stream-completion.md` 中，作者记录了一个真实生产踩坑：某些网络代理或服务端异常中断会导致 Gemini SSE 流静默结束（EOF），此时最后几个 chunk 没有任何 `finishReason`。如果解析器盲目把 EOF 当作正常完成，模型截断的半截工具调用或半句话就会被当作成功回复落盘！

因此 `src/tau_ai/google.py` 的 `_GoogleStreamParser` 强制要求必须收到显式 `finishReason` 才产出 `AssistantDoneEvent`，同时处理 Gemini 3 / Gemma 4 不同的 `thinkingConfig` 映射：

**源码：`src/tau_ai/google.py`（L225–L399 · Google Gemini 流式解析器与思考配置映射）**

```python
# [中文注释] 【核心解析器】解析 Gemini SSE 块，强制要求显式 finishReason 防止静默截断
class _GoogleStreamParser:
    def __init__(self) -> None:
        self.emitted_content = False
        self.fatal = False
        self._content_parts: list[str] = []
        self._thinking_parts: list[str] = []
        self._tool_calls: list[ToolCall] = []
        self._finish_reason: str | None = None

    @property
    def has_finish_reason(self) -> bool:
        return self._finish_reason is not None

    def feed(self, event: str) -> list[ProviderEvent]:
        chunk = _loads_object(event)
        if chunk is None:
            self.fatal = True
            return [ProviderErrorEvent(message="Google returned an invalid JSON stream chunk")]
        events: list[ProviderEvent] = []
        candidates = chunk.get("candidates")
        if not isinstance(candidates, list) or not candidates:
            return []
        candidate = candidates[0]
        if not isinstance(candidate, Mapping):
            return []
        finish_reason = candidate.get("finishReason")
        if isinstance(finish_reason, str):
            self._finish_reason = finish_reason
        content = candidate.get("content")
        if not isinstance(content, Mapping):
            return events
        parts = content.get("parts")
        if not isinstance(parts, list):
            return events
        for part in parts:
            if not isinstance(part, Mapping):
                continue
            text = part.get("text")
            if isinstance(text, str) and text:
                self.emitted_content = True
                if part.get("thought") is True:
                    self._thinking_parts.append(text)
                    events.append(ProviderThinkingDeltaEvent(delta=text))
                else:
                    self._content_parts.append(text)
                    events.append(ProviderTextDeltaEvent(delta=text))
            function_call = part.get("functionCall")
            if isinstance(function_call, Mapping):
                self.emitted_content = True
                default_id = f"tool-call-{len(self._tool_calls)}"
                thought_signature = part.get("thoughtSignature")
                tool_call = ToolCall(
                    id=_string_or_default(function_call.get("id"), default_id),
                    name=_string_or_default(function_call.get("name"), ""),
                    arguments=_object_or_empty(function_call.get("args")),
                    thought_signature=thought_signature
                    if isinstance(thought_signature, str)
                    else None,
                )
                self._tool_calls.append(tool_call)
                events.append(ProviderToolCallEvent(tool_call=tool_call))
        return events

    def finalize(self) -> list[ProviderEvent]:
        if self._finish_reason is None:
            return [ProviderErrorEvent(message="Google stream ended without finishReason")]
        content = assistant_content("".join(self._content_parts), self._tool_calls)
        if self._thinking_parts:
            content.insert(0, ThinkingContent(thinking="".join(self._thinking_parts)))
        return [
            ProviderResponseEndEvent(
                message=AssistantMessage(content=content),
                finish_reason=_normalize_finish_reason(
                    self._finish_reason, has_tool_calls=bool(self._tool_calls)
                ),
            )
        ]


# [中文注释] 【核心函数】将 Tau 通用消息与工具定义翻译为 Gemini REST 请求体
def _build_google_payload(
    *,
    model: str,
    system: str,
    messages: list[AgentMessage],
    tools: list[AgentTool],
    reasoning_effort: str | None,
    max_tokens: int | None,
    supports_images: bool = False,
) -> dict[str, JSONValue]:
    config: dict[str, JSONValue] = {}
    payload: dict[str, JSONValue] = {
        "contents": [
            item
            for message in messages
            for item in _messages_to_google(message, model=model, supports_images=supports_images)
        ],
    }
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    if max_tokens is not None:
        config["maxOutputTokens"] = max_tokens
    thinking_config = _google_thinking_config(model, reasoning_effort)
    if thinking_config is not None:
        config["thinkingConfig"] = thinking_config
    if config:
        payload["generationConfig"] = config
    if tools:
        payload["tools"] = [{"functionDeclarations": [_tool_to_google(tool) for tool in tools]}]
    return payload


# [中文注释] 【思考适配】针对 Gemini 3 Pro/Flash 与 Gemma 4 映射不同的 thinkingConfig 参数
def _google_thinking_config(
    model: str, reasoning_effort: str | None
) -> dict[str, JSONValue] | None:
    if reasoning_effort is None:
        return None
    if reasoning_effort == "none":
        if _is_gemini3_pro_model(model):
            return {"thinkingLevel": "LOW"}
        if _is_gemini3_flash_model(model) or _is_gemma4_model(model):
            return {"thinkingLevel": "MINIMAL"}
        return {"thinkingBudget": 0}
    if reasoning_effort in {"MINIMAL", "LOW", "MEDIUM", "HIGH"}:
        return {"includeThoughts": True, "thinkingLevel": reasoning_effort}
    budget = _google_budget(model, reasoning_effort)
    if budget is None:
        return {"includeThoughts": True, "thinkingLevel": _google_level(model, reasoning_effort)}
    return {"includeThoughts": True, "thinkingBudget": budget}


def _google_budget(model: str, effort: str) -> int | None:
    normalized = effort.lower()
    if normalized == "xhigh":
        normalized = "high"
    if normalized not in {"minimal", "low", "medium", "high"}:
        return None
    if _is_gemini3_pro_model(model) or _is_gemini3_flash_model(model) or _is_gemma4_model(model):
        return None
    if "2.5-pro" in model:
        return {"minimal": 128, "low": 2048, "medium": 8192, "high": 32768}[normalized]
    if "2.5-flash-lite" in model:
        return {"minimal": 512, "low": 2048, "medium": 8192, "high": 24576}[normalized]
    if "2.5-flash" in model:
        return {"minimal": 128, "low": 2048, "medium": 8192, "high": 24576}[normalized]
    return -1


def _google_level(model: str, effort: str) -> str:
    normalized = effort.lower()
    if normalized == "xhigh":
        normalized = "high"
    if _is_gemini3_pro_model(model):
        return "LOW" if normalized in {"minimal", "low"} else "HIGH"
    if _is_gemma4_model(model):
        return "MINIMAL" if normalized in {"minimal", "low"} else "HIGH"
    return {
        "minimal": "MINIMAL",
        "low": "LOW",
        "medium": "MEDIUM",
        "high": "HIGH",
    }.get(normalized, "HIGH")


def _is_gemini3_pro_model(model: str) -> bool:
    return "gemini-3" in model.lower() and "pro" in model.lower()


def _is_gemini3_flash_model(model: str) -> bool:
    return "gemini-3" in model.lower() and "flash" in model.lower()


def _is_gemma4_model(model: str) -> bool:
    return "gemma-4" in model.lower() or "gemma4" in model.lower()


```

### 2.7 OpenAI Responses API 流式解析与推理摘要边界

新一代 OpenAI Responses API 与旧版 Chat Completions 完全不同：它通过细粒度事件（`response.output_text.delta`、`response.reasoning_summary_text.delta`、`response.function_call_arguments.delta`）驱动流式状态。精读 `src/tau_ai/openai_compatible.py` 中的 `_ResponsesStreamParser`（含推理摘要分段边界处理）：

**源码：`src/tau_ai/openai_compatible.py`（L629–L785 · OpenAI Responses API 流式事件与推理摘要解析）**

```python
# [中文注释] 【核心解析器】解析 OpenAI /responses 事件流，精确切分推理摘要边界与函数调用
class _ResponsesStreamParser:
    """Parser for OpenAI `/v1/responses` SSE events."""

    def __init__(self) -> None:
        self.emitted_content = False
        self.fatal = False
        self._content_parts: list[str] = []
        self._thinking_parts: list[str] = []
        self._reasoning_items: dict[str, dict[str, JSONValue]] = {}
        self._tool_call_builders: dict[str, _ResponsesToolCallBuilder] = {}
        self._status: str | None = None
        self._usage: Usage | None = None

    # [中文注释] 【核心方法】吞入单条解码后的 SSE JSON 帧，返回对应标准流式事件列表
    def feed(self, event: str) -> tuple[list[ProviderEvent], bool]:
        # The Responses API has no [DONE] sentinel; it ends with a terminal
        # event (completed/incomplete/failed) handled below.
        if event == "[DONE]":
            return [], False

        chunk = _loads_object(event)
        if chunk is None:
            return [], False

        chunk_type = chunk.get("type")
        if not isinstance(chunk_type, str):
            return [], False

        if chunk_type in ("response.output_text.delta", "response.refusal.delta"):
            delta = chunk.get("delta")
            if isinstance(delta, str) and delta:
                self.emitted_content = True
                self._content_parts.append(delta)
                return [ProviderTextDeltaEvent(delta=delta)], False

        elif chunk_type in (
            "response.reasoning_summary_text.delta",
            "response.reasoning_text.delta",
        ):
            delta = chunk.get("delta")
            if isinstance(delta, str) and delta:
                self.emitted_content = True
                self._thinking_parts.append(delta)
                return [ProviderThinkingDeltaEvent(delta=delta)], False

        elif chunk_type == "response.reasoning_summary_part.done":
            if self._thinking_parts:
                separator = "\n\n"
                self._thinking_parts.append(separator)
                return [ProviderThinkingDeltaEvent(delta=separator)], False

        elif chunk_type == "response.output_item.added":
            item = chunk.get("item")
            _register_reasoning_item(self._reasoning_items, item)
            _register_responses_item(
                self._tool_call_builders,
                item,
                output_index=chunk.get("output_index"),
            )

        elif chunk_type == "response.function_call_arguments.delta":
            item_id = chunk.get("item_id")
            if isinstance(item_id, str):
                builder = self._tool_call_builders.setdefault(item_id, _ResponsesToolCallBuilder())
                builder.add_arguments_delta(chunk.get("delta"))
                self.emitted_content = True

        elif chunk_type == "response.function_call_arguments.done":
            item_id = chunk.get("item_id")
            if isinstance(item_id, str):
                builder = self._tool_call_builders.setdefault(item_id, _ResponsesToolCallBuilder())
                builder.set_final(arguments=chunk.get("arguments"))

        elif chunk_type == "response.output_item.done":
            item = chunk.get("item")
            _register_reasoning_item(self._reasoning_items, item)
            _finalize_responses_item(
                self._tool_call_builders,
                item,
                output_index=chunk.get("output_index"),
            )

        elif chunk_type in ("response.completed", "response.incomplete"):
            self._status = _responses_finish_reason(chunk)
            self._usage = _usage_from_responses_event(chunk) or self._usage
            return [], True

        elif chunk_type == "response.failed":
            self.fatal = True
            return [_responses_failure_event(chunk)], True

        elif chunk_type == "error":
            self.fatal = True
            return [
                ProviderErrorEvent(message=_responses_error_message(chunk), data={"event": chunk})
            ], True

        return [], False

    # [中文注释] 【核心方法】流结束时冲刷未闭合的工具参数缓冲，产出最终 AssistantDoneEvent
    def finalize(self) -> list[ProviderEvent]:
        tool_calls = [
            builder.build(index)
            for index, builder in enumerate(_ordered_builders(self._tool_call_builders))
        ]
        events: list[ProviderEvent] = [
            ProviderToolCallEvent(tool_call=tool_call) for tool_call in tool_calls
        ]
        finish_reason = _normalize_finish_reason(self._status, has_tool_calls=bool(tool_calls))
        content = assistant_content("".join(self._content_parts), tool_calls)
        if self._thinking_parts:
            content.insert(
                0,
                ThinkingContent(
                    thinking="".join(self._thinking_parts),
                    thinking_signature=(
                        dumps(next(iter(self._reasoning_items.values())))
                        if self._reasoning_items
                        else None
                    ),
                ),
            )
        events.append(
            ProviderResponseEndEvent(
                message=AssistantMessage(
                    content=content,
                    usage=self._usage or Usage(),
                ),
                finish_reason=finish_reason,
            )
        )
        return events


class _ToolCallBuilder:
    def __init__(self) -> None:
        self.id = ""
        self.name = ""
        self.arguments_parts: list[str] = []

    def add_delta(self, delta: Mapping[str, Any]) -> None:
        call_id = delta.get("id")
        if isinstance(call_id, str):
            self.id = call_id

        function = delta.get("function")
        if not isinstance(function, Mapping):
            return

        name = function.get("name")
        if isinstance(name, str):
            self.name = name

        arguments = function.get("arguments")
        if isinstance(arguments, str):
            self.arguments_parts.append(arguments)

    def build(self, index: int) -> ToolCall:
        arguments_text = "".join(self.arguments_parts)
```

### 2.8 跨厂商可移植工具调用 ID 与 HTTP 错误安全提取

当用户在同一个会话里先用 OpenAI 调了工具，中途通过 `/model` 切到 Anthropic 或 Google 时，不同厂商对 `tool_call_id` 的字符集和长度限制完全不同（例如 Anthropic 严格要求匹配 `^[a-zA-Z0-9_-]+$` 且有长度上限）。`tau_ai/tool_call_ids.py` 提供确定性哈希归一化，而 `tau_ai/http_errors.py` 则在不泄露敏感请求头的前提下，从各家嵌套错误 JSON 中安全提取人类可读的报错详情：

**源码：`src/tau_ai/tool_call_ids.py`（L1–L24 · 跨厂商可移植 Tool Call ID 归一化）**

```python
"""Portable tool-call identifiers for cross-provider history replay."""

from __future__ import annotations

import re
from hashlib import sha256

# Anthropic has the strictest documented identifier alphabet among Tau's
# providers. Keeping translated IDs within this common subset also avoids
# provider-specific punctuation and length constraints elsewhere.
_PORTABLE_TOOL_CALL_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


# [中文注释] 【跨厂商规范】将不合规或超长的 tool_call_id 确定性归一化，确保切模型不报 400
def portable_tool_call_id(value: str) -> str:
    """Return a deterministic provider-safe correlation ID.

    Provider-native IDs that already fit the common format remain unchanged,
    preserving same-provider cache/replay behavior. Other IDs are hashed rather
    than character-replaced so distinct native IDs cannot collapse together.
    """
    if _PORTABLE_TOOL_CALL_ID.fullmatch(value):
        return value
    digest = sha256(value.encode("utf-8")).hexdigest()
    return f"tc_{digest[:40]}"
```

**源码：`src/tau_ai/http_errors.py`（L1–L65 · 厂商 HTTP 错误安全详情提取）**

```python
"""Helpers for surfacing safe provider HTTP error details."""

from __future__ import annotations

from collections.abc import Mapping
from json import JSONDecodeError, loads
from typing import Any

_MAX_ERROR_DETAIL_LENGTH = 1000


# [中文注释] 【安全提取】从厂商嵌套报错 JSON 中提取人类可读信息，绝不泄露敏感请求头
def provider_http_error_message(
    *,
    provider_name: str,
    status_code: int,
    body: str,
    model: str | None = None,
) -> str:
    """Return an actionable, secret-free HTTP error message for a provider response."""
    prefix = f"{provider_name} request failed with status {status_code}"
    if model:
        prefix = f"{prefix} for model {model}"
    detail = provider_http_error_detail(body)
    if detail:
        return f"{prefix}: {detail}"
    return prefix


def provider_http_error_detail(body: str) -> str:
    """Extract a concise provider-supplied error detail from an HTTP body."""
    parsed = _loads_object(body)
    if parsed is not None:
        detail = provider_error_detail_from_mapping(parsed)
        if detail:
            return detail
    return body.strip()[:_MAX_ERROR_DETAIL_LENGTH]


def provider_error_detail_from_mapping(value: Mapping[str, Any]) -> str:
    """Return the most useful message/code from a provider error object."""
    error = value.get("error")
    if isinstance(error, Mapping):
        message = error.get("message")
        if isinstance(message, str) and message:
            return message
        code = error.get("code")
        if isinstance(code, str) and code:
            return code
    for key in ("message", "detail", "error"):
        detail = value.get(key)
        if isinstance(detail, str) and detail:
            return detail
        if isinstance(detail, Mapping):
            nested = provider_error_detail_from_mapping(detail)
            if nested:
                return nested
    return ""


def _loads_object(value: str) -> Mapping[str, Any] | None:
    try:
        parsed = loads(value)
    except JSONDecodeError:
        return None
    return parsed if isinstance(parsed, Mapping) else None
```


---

# 第二篇：编码工具、命令行与树状持久化

> **PART 2 · TOOLS, CLI & APPEND-ONLY SESSION TREE** — Phase 5 – Phase 8：内置读写编辑与 Bash 工具、Print Mode CLI 与本地推理契约、JSONL 追加写会话树、CodingSession 包装器


## Phase 5：内置编码工具集（Built-in Coding Tools）

> [!NOTE] **衔接第一篇：这一章插在 Phase 1–4 的哪个接口上？**
> 在第一篇里，我们只给大脑接了一个玩具 `calc` 工具（通过 `AgentHarnessConfig.tools` 注入）。从 Phase 5 开始，我们跨过依赖边界来到 **`tau_coding`**，给大脑装上真正能操作磁盘、改代码、跑终端命令的四只“工业级铁手”：`read`、`write`、`edit`、`bash`。

### 5.1 设计动机：为什么“工具实现”住在 `tau_coding` 而非 `tau_agent`？

很多初学者会问：“读写文件和跑 bash 这么基础，为什么不直接写进 `tau_agent`？”

打个比方：`tau_agent` 是**通用外科手术机器人手臂的控制器**，它只规定“机械手必须有名称、说明书和异步执行接口（`AgentTool`）”；至于末端到底装的是手术刀（Coding 工具）、SQL 查询器（数据库 Agent）还是浏览器点击器（Web Agent），那是上层应用 `tau_coding` 的事。这样拆分后：

- `tau_agent` 永远干净，零文件系统假设，可以原封不动复用到任何非编程 Agent 项目；
- `tau_coding` 专注解决编程场景最棘手的工程脏活：相对路径解析、UTF-8 BOM 与 Windows `\r\n` 换行符保护、超大文件截断防爆上下文、并发写锁、以及图片魔数检测与压缩。

### 5.2 工具定义结构与工厂总入口

看 `src/tau_coding/tools.py` 前，先理解一个很妙的设计思想——**“说明书跟着工具走（Co-located Prompt Guidelines）”**。

传统 Agent 往往把工具代码写在 `tools.py`，却把“用 `edit` 之前必须先 `read`”这类使用守则硬编码在另一个文件 `system_prompt.py` 里。时间一长，工具改了名或者禁用了某个工具，提示词却忘了改，模型就会产生幻觉。Tau 的 `ToolDefinition` 把 **`prompt_snippet`** 和 **`prompt_guidelines`** 直接绑在工具定义上：Phase 10 装配系统提示词时自动从“当前已启用的工具列表”里收集这些守则，从根源上杜绝“代码与提示词漂移”！

**读下面源码时重点盯紧 3 处：**
1. `TruncationResult`：统一记录“原本多少行/字节、截断后保留多少、是否触发截断”，供 `read` 和 `bash` 共用。
2. `ToolDefinition.to_agent_tool()`：如何把带提示词元数据的编码工具，降维转换回 Phase 1 的纯净 `AgentTool` 喂给大脑。
3. `create_coding_tools()`：一次打包返回默认 4 件套的工厂入口。

**源码：`src/tau_coding/tools.py`（L89–L211 · TruncationResult、ToolDefinition 与 create_coding_tools 工厂）**

```python
# [中文注释] 【截断结构】记录工具输出是否被裁剪、原始行数/字节数与完整临时文件路径
class TruncationResult:
    """Metadata describing how a tool output was shortened.

    `content` contains the returned slice. The remaining fields record whether
    truncation happened, whether the line or byte limit was responsible, the
    total size of the original output, the size of the returned output, and
    edge cases such as partial-line output or a first line that is too large to
    display safely.
    """

    content: str
    truncated: bool
    truncated_by: str | None
    total_lines: int
    total_bytes: int
    output_lines: int
    output_bytes: int
    last_line_partial: bool
    first_line_exceeds_limit: bool
    max_lines: int
    max_bytes: int

    def to_json(self) -> dict[str, JSONValue]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
# [中文注释] 【工具模板】在 AgentTool 基础上附带 prompt_snippet 与 guidelines，供系统提示词自动收集
class ToolDefinition:
    """Complete definition for a coding tool before provider conversion.

    A definition contains the tool name, user-facing description, prompt
    metadata, JSON input schema, and async executor. `to_agent_tool()` converts
    it into the smaller `AgentTool` type consumed by the provider-neutral agent
    loop while preserving prompt metadata for clients that render tool guidance.
    """

    name: str
    description: str
    prompt_snippet: str
    prompt_guidelines: tuple[str, ...]
    input_schema: Mapping[str, JSONValue]
    executor: Callable[
        [Mapping[str, JSONValue], ToolCancellationToken | None], Awaitable[AgentToolResult]
    ]

    def to_agent_tool(self) -> AgentTool:
        """Convert the coding definition to the Pi-compatible core tool."""

        async def execute(
            tool_call_id: str,
            arguments: Mapping[str, JSONValue],
            signal: ToolCancellationToken | None = None,
            on_update: ToolUpdateCallback | None = None,
        ) -> AgentToolResult:
            del tool_call_id, on_update
            if set(arguments) == {"_raw_arguments"}:
                raise ToolInputError(
                    _cut_off_arguments_error(self.name, str(arguments["_raw_arguments"]))
                )
            return await self.executor(arguments, signal)

        return AgentTool(
            name=self.name,
            label=self.name,
            description=self.description,
            parameters=self.input_schema,
            execute_fn=execute,
            prompt_snippet=self.prompt_snippet,
            prompt_guidelines=self.prompt_guidelines,
        )


_file_locks: dict[Path, asyncio.Lock] = {}


def _validate_local_read_path(path: Path) -> None:
    if not path.exists():
        raise ToolInputError(f"File not found: {path}")
    if path.is_dir():
        raise ToolInputError(f"Path is a directory: {path}")


def _local_file_size(path: Path) -> int:
    return path.stat().st_size


def _local_read_prefix(path: Path, limit: int) -> bytes:
    with path.open("rb") as file:
        return file.read(limit)


DEFAULT_READ_OPERATIONS = ReadOperations(
    validate_path=_validate_local_read_path,
    read_bytes=Path.read_bytes,
    size_bytes=_local_file_size,
    read_prefix=_local_read_prefix,
)


# [中文注释] 【工具工厂】一次性构建默认编码工具集（read / write / edit / bash）
def create_coding_tools(
    *,
    cwd: str | Path | None = None,
    shell_command_prefix: str | None = None,
    image_support: ImageSupportState | None = None,
) -> list[AgentTool]:
    """Create the default coding-tool set for a local project.

    The returned tools are ordered as `read`, `write`, `edit`, and `bash`.
    Relative paths used with those tools are resolved against `cwd`; when `cwd`
    is omitted, the process current working directory at factory-call time is
    used. The tools share per-path write/edit locks within this process so
    concurrent mutations of the same file do not interleave. When configured,
    `shell_command_prefix` is prepended to every bash tool command.
    """
    root = Path.cwd() if cwd is None else Path(cwd)
    return [
        create_read_tool(cwd=root, image_support=image_support),
        create_write_tool(cwd=root),
        create_edit_tool(cwd=root),
        create_bash_tool(cwd=root, shell_command_prefix=shell_command_prefix),
    ]


```

### 5.3 `read` 工具：行切片、Pi 风格截断与多模态图像读取

初学者写 `read` 工具，第一反应往往是 `return Path(path).read_text()`。但在真实代码库里，这行代码分分钟把 Agent 搞崩：如果模型不小心读了一个 2 万行的 `package-lock.json` 或者一张 15MB 的 PNG 截图，单次调用就会把整个上下文窗口瞬间撑爆，或者直接触发 UTF-8 解码崩溃！

Tau 的 `read` 工具为此筑起了**四道防线**：
1. **像翻书一样的分页参数（`offset` + `limit`）**：行号从 1 开始（人类和编辑器习惯，同时宽容处理模型偶尔传的 `0`），让模型能“先看前 200 行，再从第 201 行继续翻”。
2. **智能截断 + 明确续读路标**：一旦超过行数或字节上限，自动裁剪并在末尾追加一句给模型看的路标（如 `Use offset=201 to continue`），同时把截断元信息放进 `details` 给 UI 显示。
3. **文件头魔数分流图片**：先看文件前几个字节的二进制签名（Magic Bytes），发现是 PNG/JPEG/GIF/WebP 就立刻走图像通道，绝不拿 UTF-8 去硬解二进制图片。
4. **可注入的 `ReadOperations` 钩子**：把真正碰磁盘的 I/O 抽成协议参数，单元测试或未来接入远程 SSH/Docker 沙箱时，换个实现就能复用全部截断和分页逻辑！

**源码：`src/tau_coding/tools.py`（L212–L345 · read 工具前半段——路径校验、图像分流与文本读取）**

```python
# [中文注释] 【核心工具】构建 read 工具：支持 1-indexed 行切片、超大输出截断续读与图像多模态分流
def create_read_tool_definition(
    *,
    cwd: str | Path | None = None,
    operations: ReadOperations | None = None,
    image_support: ImageSupportState | None = None,
) -> ToolDefinition:
    """Create a definition for the `read` tool.

    The tool reads a file resolved relative to `cwd` unless an absolute path is
    supplied. Text files are decoded as UTF-8 and may be sliced with optional
    1-indexed `offset` and positive integer `limit` arguments. Returned text is
    truncated to `DEFAULT_MAX_OUTPUT_LINES` lines or `DEFAULT_MAX_OUTPUT_BYTES`
    bytes, whichever comes first, and continuation hints are appended when more
    lines remain. Supported images (`jpg`, `png`, `gif`, `webp`, and `bmp`) are
    detected from file content and returned as provider-neutral image blocks.
    Images are validated and resized or converted when needed to fit inline limits.

    The executor raises `ToolInputError` for invalid arguments, missing files,
    directories, and offsets beyond the end of the file. Successful results
    include the resolved path and truncation metadata in `data`.
    """
    root = Path.cwd() if cwd is None else Path(cwd)
    read_operations = operations or DEFAULT_READ_OPERATIONS

    async def execute(
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
    ) -> AgentToolResult:
        del signal
        raw_path = _str_arg(arguments, "path")
        path = _path_arg(arguments, "path", cwd=root)
        offset = _optional_int_arg(arguments, "offset")
        limit = _optional_int_arg(arguments, "limit")

        if offset is not None and offset < 0:
            raise ToolInputError("offset must be at least 0")
        if limit is not None and limit < 1:
            raise ToolInputError("limit must be at least 1")
        read_operations.validate_path(path)
        if read_operations.size_bytes is not None and read_operations.read_prefix is not None:
            source_size = read_operations.size_bytes(path)
            if source_size > DEFAULT_MAX_SOURCE_IMAGE_BYTES:
                prefix = read_operations.read_prefix(path, IMAGE_SNIFF_BYTES)
                image_family = detect_image_family_mime_type(prefix)
                if image_family is not None:
                    reason = unsupported_image_reason(prefix) or (
                        f"source is {format_size(source_size)}, exceeding the "
                        f"{format_size(DEFAULT_MAX_SOURCE_IMAGE_BYTES)} processing limit"
                    )
                    return _omitted_image_result(
                        path=path,
                        source_mime_type=image_family,
                        source_bytes=source_size,
                        reason=reason,
                    )

        data = read_operations.read_bytes(path)
        unsupported_reason = unsupported_image_reason(data)
        if unsupported_reason is not None:
            image_family = detect_image_family_mime_type(data)
            assert image_family is not None
            return _omitted_image_result(
                path=path,
                source_mime_type=image_family,
                source_bytes=len(data),
                reason=unsupported_reason,
            )

        source_mime_type = detect_supported_image_mime_type(data)
        if source_mime_type is not None:
            if image_support is not None and image_support.supported is False:
                return _omitted_image_result(
                    path=path,
                    source_mime_type=source_mime_type,
                    source_bytes=len(data),
                    reason=(
                        "current model does not support image input. Image contents are "
                        "unavailable; do not infer or describe them. Ask the user to switch "
                        "to a vision-capable model"
                    ),
                )
            processed = await asyncio.to_thread(process_image, data, source_mime_type)
            image_details: dict[str, JSONValue] = {
                "path": str(path),
                "source_mime_type": source_mime_type,
                "bytes": len(data),
            }
            if isinstance(processed, ImageProcessingFailure):
                return AgentToolResult(
                    content=[
                        TextContent(
                            text=(
                                f"Read image file [{source_mime_type}]\n"
                                f"[Image omitted: {processed.message}.]"
                            )
                        )
                    ],
                    details=image_details,
                )

            image_details.update(
                {
                    "mime_type": processed.mime_type,
                    "processed_bytes": len(processed.data),
                    "width": processed.width,
                    "height": processed.height,
                }
            )
            note_lines = "".join(f"\n[{note}]" for note in processed.notes)
            return AgentToolResult(
                content=[
                    TextContent(text=f"Read image file [{processed.mime_type}]{note_lines}"),
                    ImageContent(data=_base64_text(processed.data), mime_type=processed.mime_type),
                ],
                details=image_details,
            )

        text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        all_lines = text.split("\n")
        start_line = 0 if offset is None or offset == 0 else offset - 1
        if start_line >= len(all_lines):
            raise ToolInputError(
                f"Offset {offset} is beyond end of file ({len(all_lines)} lines total)"
            )

        user_limited_lines: int | None = None
        if limit is not None:
            end_line = min(start_line + limit, len(all_lines))
            selected = "\n".join(all_lines[start_line:end_line])
            user_limited_lines = end_line - start_line
        else:
            selected = "\n".join(all_lines[start_line:])

        truncation = truncate_head(selected)
```

**源码：`src/tau_coding/tools.py`（L346–L444 · read 工具后半段——截断续读提示与 create_read_tool）**

```python
        start_display = start_line + 1
        details: dict[str, JSONValue] = {"path": str(path), "truncation": truncation.to_json()}

        if truncation.first_line_exceeds_limit:
            first_line_size = format_size(len(all_lines[start_line].encode()))
            output = (
                f"[Line {start_display} is {first_line_size}, exceeds "
                f"{format_size(DEFAULT_MAX_OUTPUT_BYTES)} limit. Use bash: sed -n "
                f"'{start_display}p' {raw_path} | head -c {DEFAULT_MAX_OUTPUT_BYTES}]"
            )
        elif truncation.truncated:
            end_display = start_display + truncation.output_lines - 1
            next_offset = end_display + 1
            output = truncation.content
            if truncation.truncated_by == "lines":
                output += (
                    f"\n\n[Showing lines {start_display}-{end_display} of {len(all_lines)}. "
                    f"Use offset={next_offset} to continue.]"
                )
            else:
                output += (
                    f"\n\n[Showing lines {start_display}-{end_display} of {len(all_lines)} "
                    f"({format_size(DEFAULT_MAX_OUTPUT_BYTES)} limit). "
                    f"Use offset={next_offset} to continue.]"
                )
        elif user_limited_lines is not None and start_line + user_limited_lines < len(all_lines):
            remaining = len(all_lines) - (start_line + user_limited_lines)
            next_offset = start_line + user_limited_lines + 1
            output = (
                f"{truncation.content}\n\n[{remaining} more lines in file. "
                f"Use offset={next_offset} to continue.]"
            )
        else:
            output = truncation.content

        return AgentToolResult(
            content=[TextContent(text=output)],
            details=details,
        )

    return ToolDefinition(
        name="read",
        description=(
            "Read the contents of a file. Supports text files and images "
            "(jpg, png, gif, webp, bmp). "
            "Images are sent to vision-capable models as attachments. For text files, output is "
            "truncated to "
            f"{DEFAULT_MAX_OUTPUT_LINES} lines or {DEFAULT_MAX_OUTPUT_BYTES // 1024}KB "
            "(whichever is hit first). Use offset/limit for large files. When you need the "
            "full file, continue with offset until complete."
        ),
        prompt_snippet="Read file contents",
        prompt_guidelines=("Use read to examine files instead of cat or sed.",),
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to read"},
                "offset": {"type": "integer", "description": "Line number to start reading from"},
                "limit": {"type": "integer", "description": "Maximum number of lines to read"},
            },
            "required": ["path"],
        },
        executor=execute,
    )


def _omitted_image_result(
    *,
    path: Path,
    source_mime_type: str,
    source_bytes: int,
    reason: str,
) -> AgentToolResult:
    return AgentToolResult(
        content=[
            TextContent(text=f"Read image file [{source_mime_type}]\n[Image omitted: {reason}.]")
        ],
        details={
            "path": str(path),
            "source_mime_type": source_mime_type,
            "bytes": source_bytes,
        },
    )


def create_read_tool(
    *,
    cwd: str | Path | None = None,
    operations: ReadOperations | None = None,
    image_support: ImageSupportState | None = None,
) -> AgentTool:
    """Create an `AgentTool` for reading UTF-8 text files and supported images."""
    return create_read_tool_definition(
        cwd=cwd,
        operations=operations,
        image_support=image_support,
    ).to_agent_tool()


```

#### 多模态图像安全边界：`src/tau_coding/image_processing.py`

> [!TIP] **🐍 Python / 工程加油站：Python / 工程加油站：为什么检测图片要看“魔数（Magic Bytes）”而不是后缀名？**
> 文件名 `.png` 可以随便改（比如有人把一个 WebP 或损坏的文本文件改名成 `a.png`）。真正的图像格式在文件头几个字节有全球统一的“身份证号”：PNG 永远以 `\x89PNG\r\n\x1a\n` 开头，JPEG 永远以 `\xff\xd8\xff` 开头。`image_processing.py` 先验魔数，再用 Pillow 按安全分辨率和字节上限缩放压缩，最后转成 base64 喂给大模型，确保绝不会因为一张 4K 原图把 API 搞超时。

**源码：`src/tau_coding/image_processing.py`（L39–L179 · 魔数检测与有界图像压缩处理）**

```python
# [中文注释] 【魔数识别】读取文件头字节识别真实图像格式，不盲信扩展名
def detect_image_family_mime_type(data: bytes) -> str | None:
    """Identify a known image family from the minimum available magic bytes."""
    if data.startswith(b"\xff\xd8\xff\xf7"):
        return "image/jxl"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(PNG_SIGNATURE):
        return "image/png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"RIFF") and len(data) >= 12 and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"BM"):
        return "image/bmp"
    return None


def unsupported_image_reason(data: bytes) -> str | None:
    """Explain recognized image variants that Tau intentionally cannot attach."""
    if data.startswith(b"\xff\xd8\xff\xf7"):
        return "JPEG XL images are not supported"
    if data.startswith(PNG_SIGNATURE) and _classify_png(data) == "animated":
        return "animated PNG images are not supported"
    return None


def detect_supported_image_mime_type(data: bytes) -> str | None:
    """Detect a supported image from its bytes while rejecting unsafe variants."""
    if data.startswith(b"\xff\xd8\xff"):
        return None if data.startswith(b"\xff\xd8\xff\xf7") else "image/jpeg"
    if data.startswith(PNG_SIGNATURE):
        return "image/png" if _classify_png(data) == "static" else None
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if (
        data.startswith(b"RIFF")
        and len(data) >= 16
        and data[8:12] == b"WEBP"
        and data[12:16] in {b"VP8 ", b"VP8L", b"VP8X"}
    ):
        return "image/webp"
    if data.startswith(b"BM") and _is_valid_bmp_header(data):
        return "image/bmp"
    return None


# [中文注释] 【核心函数】校验并按最大尺寸与体积上限有界压缩图片，安全转为模型可读载荷
def process_image(
    data: bytes,
    mime_type: str,
    *,
    max_bytes: int = DEFAULT_MAX_IMAGE_BYTES,
    max_dimension: int = DEFAULT_MAX_IMAGE_DIMENSION,
    max_source_bytes: int = DEFAULT_MAX_SOURCE_IMAGE_BYTES,
    max_source_pixels: int = DEFAULT_MAX_SOURCE_PIXELS,
) -> ProcessedImage | ImageProcessingFailure:
    """Validate and, when needed, normalize an image within deterministic limits."""
    if len(data) > max_source_bytes:
        return ImageProcessingFailure(
            f"source is {_format_size(len(data))}, exceeding the "
            f"{_format_size(max_source_bytes)} processing limit"
        )

    try:
        width, height, animated = _validated_image_metadata(data)
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as error:
        return ImageProcessingFailure(f"could not decode a valid image ({error})")

    if width * height > max_source_pixels:
        return ImageProcessingFailure(
            f"image has {width * height:,} pixels, exceeding the {max_source_pixels:,}-pixel "
            "processing limit"
        )

    requires_conversion = mime_type == "image/bmp"
    requires_resize = width > max_dimension or height > max_dimension or len(data) > max_bytes
    if not requires_conversion and not requires_resize:
        return ProcessedImage(data=data, mime_type=mime_type, width=width, height=height)

    if animated:
        return ImageProcessingFailure(
            "animated image exceeds inline limits and cannot be resized without losing animation"
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as opened:
                opened.load()
                image = opened.copy()
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        OSError,
        ValueError,
    ) as error:
        return ImageProcessingFailure(f"could not decode image pixels ({error})")

    output_mime = "image/png" if requires_conversion else mime_type
    notes: list[str] = []
    if output_mime != mime_type:
        notes.append(f"Image converted from {mime_type} to {output_mime}.")

    target_width, target_height = _bounded_dimensions(width, height, max_dimension)
    if (target_width, target_height) != (width, height):
        image.thumbnail((target_width, target_height), Image.Resampling.LANCZOS)

    for attempt in range(MAX_RESIZE_ATTEMPTS):
        try:
            encoded = _encode_image(image, output_mime, attempt)
        except Exception as error:
            return ImageProcessingFailure(f"could not encode processed image ({error})")
        if len(encoded) <= max_bytes:
            final_width, final_height = image.size
            if (final_width, final_height) != (width, height):
                notes.append(
                    f"Image resized from {width}x{height} to {final_width}x{final_height}."
                )
            return ProcessedImage(
                data=encoded,
                mime_type=output_mime,
                width=final_width,
                height=final_height,
                notes=tuple(notes),
            )

        next_width = max(1, int(image.width * 0.8))
        next_height = max(1, int(image.height * 0.8))
        if (next_width, next_height) == image.size:
            break
        image = image.resize((next_width, next_height), Image.Resampling.LANCZOS)

    return ImageProcessingFailure(
        f"could not resize image below the {_format_size(max_bytes)} attachment limit"
    )

```

### 5.4 `write` 与 `edit` 工具：并发串行化、原子替换与 Diff 生成

让大模型改代码，最大的噩梦不是“写不出来”，而是**“改错位置、改丢缩进、把 Windows 换行符全弄乱、或者并发写花同一个文件”**。

Tau 的 `edit` 工具没有采用容易错位的“按行号覆盖”，而是采用 Pi 风格的**精确文本锚定替换（Exact Match Replacement）**，背后藏着四条极其讲究的设计思想：

1. **严格唯一匹配（绝不盲猜）**：每个 `oldText` 在文件里必须**恰好出现 1 次**。出现 0 次（找不到）报错；出现 2 次以上（歧义）也直接报错，逼着模型多带两行上下文重新定位——宁可让模型重试一次，也绝不替用户瞎改错函数！
2. **全有或全无的原子性（All-or-Nothing）**：一次 `edit` 可以传多个替换块 `edits: [...]`。所有块先在内存里检查是否互相重叠、全部应用成功后，才一次性落盘；只要其中第 3 块失败，磁盘上的原文件连一个字节都不会动。
3. **无损格式记忆**：读取文件时先悄悄记下它有没有 UTF-8 BOM 头、用的是 `\r\n`（Windows）还是 `\n`（Unix），写回时原样还原——避免改了一行代码却在 `git diff` 里炸出几百行换行符变动！
4. **结构化 Diff 进 `details`**：正文 `content` 只给模型回一句简短的“成功替换了 N 处”（省 Token！），而把完整的 `unified_patch` 塞进 `details` 供终端 UI 画彩色补丁。

**源码：`src/tau_coding/tools.py`（L445–L611 · write 与 edit 工具完整核心实现）**

```python
# [中文注释] 【核心工具】构建 write 工具：自动建父目录并通过按路径写队列防止并发交错
def create_write_tool_definition(*, cwd: str | Path | None = None) -> ToolDefinition:
    """Create a definition for the `write` tool.

    The tool writes the supplied string `content` to `path`, resolving relative
    paths against `cwd`. Parent directories are created automatically and any
    existing file is overwritten. Writes use UTF-8 text encoding and are guarded
    by a per-path async lock so multiple writes/edits to the same resolved file
    are serialized within this process.

    The executor raises `ToolInputError` when `path` or `content` has the wrong
    type. Successful results include the resolved path and number of characters
    written in `data`.
    """
    root = Path.cwd() if cwd is None else Path(cwd)

    async def execute(
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
    ) -> AgentToolResult:
        del signal
        path = _path_arg(arguments, "path", cwd=root)
        content = _str_arg(arguments, "content")

        async with _file_lock(path):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

        return AgentToolResult(
            content=[TextContent(text=f"Successfully wrote to {path}.")],
            details={"path": str(path), "characters": len(content)},
        )

    return ToolDefinition(
        name="write",
        description=(
            "Write content to a file. Creates the file if it doesn't exist, overwrites if it does. "
            "Automatically creates parent directories."
        ),
        prompt_snippet="Create or overwrite files",
        prompt_guidelines=("Use write only for new files or complete rewrites.",),
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to write"},
                "content": {"type": "string", "description": "Content to write to the file"},
            },
            "required": ["path", "content"],
        },
        executor=execute,
    )


def create_write_tool(*, cwd: str | Path | None = None) -> AgentTool:
    """Create an `AgentTool` for creating or overwriting UTF-8 text files."""
    return create_write_tool_definition(cwd=cwd).to_agent_tool()


# [中文注释] 【核心工具】构建 edit 工具：严格唯一匹配、先验后写原子替换、保留 BOM/换行并生成 Diff
def create_edit_tool_definition(*, cwd: str | Path | None = None) -> ToolDefinition:
    """Create a definition for the `edit` tool.

    The tool applies one or more exact text replacements to a single UTF-8 file
    resolved relative to `cwd`. Each edit item contains `oldText` and `newText`.
    Every `oldText` must be non-empty, must occur exactly once in the original
    file, and must not overlap another edit span. All replacements are validated
    before writing, so the file is left unchanged if any edit fails.

    File content and edit text are normalized to LF for matching, then the
    original file's dominant line ending is restored after replacement. UTF-8
    byte-order marks are preserved. The executor also accepts legacy top-level
    `oldText`/`newText` arguments and JSON-string `edits` values by normalizing
    them into the canonical edits list.

    Successful results include the resolved path, edit count, an ndiff-style
    diff, a unified patch, and the first changed line in `data`.
    """
    root = Path.cwd() if cwd is None else Path(cwd)

    async def execute(
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
    ) -> AgentToolResult:
        del signal
        prepared = _prepare_edit_arguments(arguments)
        path = _path_arg(prepared, "path", cwd=root)
        edits = _edits_arg(prepared)

        if not path.exists():
            raise ToolInputError(f"Could not edit file: {path}. File not found.")
        if path.is_dir():
            raise ToolInputError(f"Could not edit file: {path}. Path is a directory.")

        async with _file_lock(path):
            raw_content = path.read_text(encoding="utf-8")
            bom, content = _strip_bom(raw_content)
            original_ending = detect_line_ending(content)
            normalized = normalize_to_lf(content)
            base_content, new_content = apply_edits_to_normalized_content(
                normalized, edits, str(path)
            )
            final_content = bom + restore_line_endings(new_content, original_ending)
            path.write_text(final_content, encoding="utf-8")

        diff_text, first_changed_line = generate_diff_string(base_content, new_content)
        patch = generate_unified_patch(str(path), base_content, new_content)
        return AgentToolResult(
            content=[TextContent(text=f"Successfully replaced {len(edits)} block(s) in {path}.")],
            details={
                "path": str(path),
                "edits": len(edits),
                "diff": diff_text,
                "patch": patch,
                "first_changed_line": first_changed_line,
            },
        )

    return ToolDefinition(
        name="edit",
        description=(
            "Edit a single file using exact text replacement. Every edits[].oldText must match "
            "a unique, non-overlapping region of the original file. If two changes affect the "
            "same block or nearby lines, merge them into one edit instead of emitting overlapping "
            "edits. Do not include large unchanged regions just to connect distant changes."
        ),
        prompt_snippet=(
            "Make precise file edits with exact text replacement, including multiple disjoint "
            "edits in one call"
        ),
        prompt_guidelines=(
            "Use edit for precise changes (edits[].oldText must match exactly)",
            "When changing multiple separate locations in one file, use one edit call with "
            "multiple entries in edits[] instead of multiple edit calls",
            "Each edits[].oldText is matched against the original file, not after earlier "
            "edits are applied. Do not emit overlapping or nested edits. Merge nearby "
            "changes into one edit.",
            "Keep edits[].oldText as small as possible while still being unique in the file. "
            "Do not pad with large unchanged regions.",
        ),
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file to edit"},
                "edits": {
                    "type": "array",
                    "description": "One or more targeted replacements.",
                    "items": {
                        "type": "object",
                        "properties": {
                            "oldText": {"type": "string"},
                            "newText": {"type": "string"},
                        },
                        "required": ["oldText", "newText"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["path", "edits"],
            "additionalProperties": False,
        },
        executor=execute,
    )


def create_edit_tool(*, cwd: str | Path | None = None) -> AgentTool:
    """Create an `AgentTool` for exact, validated text replacement in one file."""
    return create_edit_tool_definition(cwd=cwd).to_agent_tool()


```

### 5.5 `bash` 工具：进程组超时清理与超大输出临时文件转储

让 Agent 跑命令行有两个经典生产坑：
- **坑 1（僵尸孙进程）**：Agent 执行 `npm test` 或启动了一个测试服务器，超时后如果你只杀掉外层 `sh` 进程，它生出来的孙进程（比如 `node` / `pytest`）还会继续在后台偷偷吃满 CPU！
- **坑 2（日志海啸）**：一条 `pytest` 或 `find` 吐出 5 万行日志，直接塞回上下文立刻超限；但如果简单只保留前 200 行，真正有用的报错堆栈往往都在**最后 50 行**！

> [!TIP] **🐍 Python / 工程加油站：Python / 系统加油站：`start_new_session=True` 与进程组灭杀**
> 在 Linux/macOS 下，启动子进程时传入 `start_new_session=True`，操作系统会让这个子进程独立当一个新“帮派”的帮主（进程组长 PGID）。以后一旦超时或用户按 `Escape` 取消，只要对整个进程组发终止信号（`os.killpg`），帮主连带它生出的所有子孙进程会被一锅端，绝不留任何后台孤儿！

看下面 `bash` 工具源码时，留意它如何同时解决上面两个坑：① 独立进程组管理 + 取消监听；② 通过 `on_update` 回调实时把日志吐给 TUI；③ 超长输出采用**保尾截断（Tail Truncation）**，并把完整原始日志转存到系统临时文件、把临时路径告诉模型——模型如果真想看中间某段，自己用 `read` 去翻就行！

**源码：`src/tau_coding/tools.py`（L612–L768 · bash 工具——子进程管理、取消信号、流式输出与截断转储）**

```python
# [中文注释] 【核心工具】构建 bash 工具：独立进程组防孤儿进程、流式进度回调与尾部截断转储
def create_bash_tool_definition(
    *,
    cwd: str | Path | None = None,
    shell_command_prefix: str | None = None,
) -> ToolDefinition:
    """Create a definition for the `bash` tool.

    The tool runs a shell command with `cwd` as the subprocess working
    directory, disconnects stdin, and combines stdout and stderr into one UTF-8
    decoded output stream. Disconnecting stdin keeps interactive programs from
    competing with Tau for terminal input. The optional `timeout` argument must
    be positive when supplied. On timeout, POSIX commands are started in a new
    session and the entire process group is killed so shell children from
    pipelines or compound commands do not continue running; non-POSIX platforms
    fall back to killing the direct subprocess.

    Output is tail-truncated to `DEFAULT_MAX_OUTPUT_LINES` lines or
    `DEFAULT_MAX_OUTPUT_BYTES` bytes. When truncation occurs, the full output is
    written to a temporary log file and that path is reported in `data`.
    Successful and failed command results both include exit code, timeout state,
    duration, truncation metadata, and full-output path metadata.
    """
    root = Path.cwd() if cwd is None else Path(cwd)
    prefix = shell_command_prefix.strip() if shell_command_prefix else None

    async def execute(
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
    ) -> AgentToolResult:
        command = _str_arg(arguments, "command")
        shell_command = _prefixed_shell_command(command, prefix)
        timeout = _optional_float_arg(arguments, "timeout")
        if timeout is not None and timeout <= 0:
            raise ToolInputError("timeout must be greater than 0")
        if signal is not None and signal.is_cancelled():
            raise ToolInputError("Command cancelled")

        start = monotonic()
        if os.name == "posix":
            process = await asyncio.create_subprocess_shell(
                shell_command,
                cwd=root,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                start_new_session=True,
                executable="bash" if prefix else None,
            )
        else:
            process = await asyncio.create_subprocess_shell(
                shell_command,
                cwd=root,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
            )
        output_bytes, _stderr, timed_out, cancelled = await _communicate_with_cancellation(
            process,
            timeout=timeout,
            signal=signal,
        )

        output = output_bytes.decode(errors="replace")
        truncation = truncate_tail(output)
        full_output_path: str | None = None
        output_text = truncation.content or "(no output)"
        if truncation.truncated:
            full_output_path = _write_temp_output(output)
            start_line = truncation.total_lines - truncation.output_lines + 1
            end_line = truncation.total_lines
            if truncation.last_line_partial:
                output_text += (
                    f"\n\n[Showing last {format_size(truncation.output_bytes)} of line {end_line}. "
                    f"Full output: {full_output_path}]"
                )
            elif truncation.truncated_by == "lines":
                output_text += (
                    f"\n\n[Showing lines {start_line}-{end_line} of {truncation.total_lines}. "
                    f"Full output: {full_output_path}]"
                )
            else:
                output_text += (
                    f"\n\n[Showing lines {start_line}-{end_line} of {truncation.total_lines} "
                    f"({format_size(DEFAULT_MAX_OUTPUT_BYTES)} limit). "
                    f"Full output: {full_output_path}]"
                )

        exit_code = process.returncode
        status: str | None = None
        if timed_out:
            status = (
                f"Command timed out after {timeout:g} seconds" if timeout else "Command timed out"
            )
        elif cancelled:
            status = "Command cancelled"
        elif exit_code not in (0, None):
            status = f"Command exited with code {exit_code}"
        if status:
            output_text = append_status_block(output_text, status)

        return AgentToolResult(
            content=[TextContent(text=output_text)],
            details={
                "command": command,
                "exit_code": exit_code,
                "timed_out": timed_out,
                "cancelled": cancelled,
                "duration_seconds": round(monotonic() - start, 3),
                "truncation": truncation.to_json(),
                "full_output_path": full_output_path,
                "shell_command_prefix_applied": prefix is not None,
            },
        )

    return ToolDefinition(
        name="bash",
        description=(
            "Execute a bash command in the current working directory. Returns stdout and stderr. "
            f"Output is truncated to last {DEFAULT_MAX_OUTPUT_LINES} lines or "
            f"{DEFAULT_MAX_OUTPUT_BYTES // 1024}KB (whichever is hit first). If truncated, "
            "full output is saved to a temp file. Optionally provide a timeout in seconds."
        ),
        prompt_snippet="Execute bash commands (ls, grep, find, etc.)",
        prompt_guidelines=(
            "When using bash, include a brief present-participle description of the "
            "command's purpose (for example, 'Running tests').",
        ),
        input_schema={
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "Bash command to execute"},
                "description": {
                    "type": "string",
                    "description": (
                        "Brief present-participle summary of the command's purpose, such as "
                        "'Running tests' or 'Validating and committing changes'"
                    ),
                },
                "timeout": {
                    "type": "number",
                    "description": "Timeout in seconds (optional, no default timeout)",
                },
            },
            "required": ["command", "description"],
        },
        executor=execute,
    )


def create_bash_tool(
    *,
    cwd: str | Path | None = None,
    shell_command_prefix: str | None = None,
) -> AgentTool:
    """Create an `AgentTool` for executing shell commands with captured output."""
    return create_bash_tool_definition(
        cwd=cwd,
```

### 5.6 实战示例：直接调用内置编码工具验证原子编辑

下面这段 20 行脚本不涉及任何大模型，直接把 Phase 5 的三个核心工具拎出来单独跑一遍，你可以直观看到 `write` 自动建目录、`edit` 返回 `details["diff"]` 以及 `bash` 验证执行结果的配合：

```python
import asyncio
from pathlib import Path
from tau_coding.tools import create_coding_tools

async def demo_tools(tmp_dir: Path):
    tools = {t.name: t for t in create_coding_tools(cwd=tmp_dir)}

    # 1. 使用 write 创建文件（自动创建父目录 app/）
    res_w = await tools["write"].executor({"path": "app/hello.py", "content": "def greet():\n    return 'hi'\n"})
    print("write:", res_w.text)

    # 2. 使用 edit 精确替换（注意 diff 放在 details 里，不污染模型正文）
    res_e = await tools["edit"].executor({
        "path": "app/hello.py",
        "edits": [{"oldText": "return 'hi'", "newText": "return 'hello tau'"}],
    })
    print("edit diff:\n", res_e.details.get("diff", ""))

    # 3. 使用 bash 运行验证
    res_b = await tools["bash"].executor({"command": "python3 -c \"import app.hello as h; print(h.greet())\""})
    print("bash output:", res_b.text)

asyncio.run(demo_tools(Path("/tmp/tau_demo_ws")))
```

## Phase 6：非交互式 Print Mode CLI 与本地推理加固

### 6.1 Print Mode CLI 的定位与演进

在给 Tau 做花哨的交互界面之前，Phase 6 先打通了最朴素、也最适合自动化的入口——**非交互式命令行（Print Mode）**：

```bash
tau -p "总结 README.md 的核心架构"
tau --cwd /path/to/repo --output json -p "检查所有测试"
```

用完即走、把结果直接打印到 `stdout`，这让 Tau 天生就能嵌入 CI/CD 流水线、Git Hook 或 Shell 管道（比如 `summary=$(tau -p "总结最近 3 次提交")`）。

注意一个很重要的架构演进：**绝不要为 CLI 和 TUI 写两套重复的启动逻辑！** 现在的 `run_print_mode()` 统一复用 Phase 8 的 `CodingSession`，只负责三件极薄的事：解析命令行参数 → 把 `CodingSession` 的事件流喂给 Phase 11 的渲染器 → 根据退出状态返回标准进程退出码。

**源码：`src/tau_coding/cli.py`（L1332–L1478 · run_print_mode 非交互式执行主干）**

```python
# [中文注释] 【CLI 主干】非交互式 Print Mode 入口：复用 CodingSession 与所选渲染器完成单次任务
async def run_print_mode(
    *,
    prompt: str,
    model: str,
    cwd: Path,
    provider: ModelProvider | None,
    output: PrintOutputMode = PrintOutputMode.text,
    resource_paths: TauResourcePaths | None = None,
    storage: SessionStorage | None = None,
    session_id: str | None = None,
    session_manager: SessionManager | None = None,
    provider_name: str = DEFAULT_PROVIDER_NAME,
    inference_provider: str | None = None,
    inference_provider_mode: Literal["automatic", "fixed"] | None = None,
    provider_settings: ProviderSettings | None = None,
    runtime_provider_config: ProviderConfig | None = None,
    requested_provider: str | None = None,
    requested_model: str | None = None,
    session_provider_name: str | None = None,
    shell_command_prefix: str | None = None,
    extension_paths: tuple[Path, ...] = (),
    extensions_enabled: bool = True,
    project_extensions_enabled: bool = False,
    custom_system_prompt: str | None = None,
    append_system_prompt: str | None = None,
    trust_override: TrustOverride | None = None,
    trust_default: TrustDefault = "ask",
    startup_model_override: bool = False,
    thinking_level_override: ThinkingLevel | None = None,
) -> bool:
    """Run one non-interactive prompt and print streamed events.

    Returns False when the agent emits a non-recoverable error so CLI callers
    can fail non-interactive runs while still rendering the error message.
    """
    prepared = await prepare_coding_session(
        CodingSessionConfig(
            provider=provider,
            model=model,
            thinking_level_override=thinking_level_override,
            cwd=cwd,
            storage=storage or _MemorySessionStorage(),
            resource_paths=resource_paths,
            session_id=session_id,
            session_manager=session_manager,
            provider_name=provider_name,
            inference_provider=inference_provider,
            inference_provider_mode=inference_provider_mode,
            provider_settings=provider_settings,
            runtime_provider_config=runtime_provider_config,
            requested_provider=requested_provider,
            requested_model=requested_model,
            session_provider_name=session_provider_name,
            shell_command_prefix=shell_command_prefix,
            extension_paths=extension_paths,
            extensions_enabled=extensions_enabled,
            project_extensions_enabled=project_extensions_enabled,
            custom_system_prompt=custom_system_prompt,
            append_system_prompt=append_system_prompt,
            trust_override=trust_override,
            trust_default=trust_default,
        ),
        session_loader=CodingSession,
    )
    # Informational print commands must not publish the staged initial
    # transcript; /system explicitly promises not to save anything.
    if (stripped_prompt := prompt.strip()) == "/system" or stripped_prompt.startswith("/system "):
        command = prepared.session.handle_command(prompt)
        await prepared.abort()
        if command.message:
            typer.echo(command.message)
        return True
    session = await prepared.adopt()
    if startup_model_override:
        await session.apply_startup_model_override(model)
    session.extension_runtime.set_ui_bridge(StderrUiBridge())
    for diagnostic in session.resource_diagnostics:
        if diagnostic.kind == "project-trust":
            typer.echo(diagnostic.format(), err=True)
    await session.emit_pending_session_start()
    renderer = create_event_renderer(
        output,
        custom_message_renderer=session.extension_runtime.render_custom_message,
        cwd=session.cwd,
    )
    try:
        terminal_command = parse_terminal_command(prompt)
        if terminal_command is not None:
            result = await session.run_terminal_command(
                terminal_command.command,
                add_to_context=terminal_command.add_to_context,
            )
            typer.echo(_format_terminal_command_result(result))
            return result.ok
        command = session.handle_command(prompt)
        if command.handled:
            message = command.message
            if command.local_requested:
                message = (
                    "The /local command is interactive-only. In print mode, configure a "
                    "backend in the TUI, then use --provider and --model."
                )
            if command.sidebar_toggle_requested:
                message = "The /sidebar command is interactive-only."
            if command.reload_requested:
                try:
                    summary = await session.reload()
                except ValueError as exc:
                    message = f"Could not reload: {exc}"
                else:
                    message = format_reload_summary(summary)
            if command.session_name is not None:
                try:
                    renamed = await session.set_session_name(command.session_name)
                except ValueError as exc:
                    message = f"Could not rename session: {exc}"
                else:
                    message = f"Session renamed: {renamed}"
            if message:
                typer.echo(message)
            return True
        async for event in session.prompt(prompt):
            renderer.render(event)
        return renderer.finish()
    finally:
        await session.aclose()


class _MemorySessionStorage:
    """Append-only in-memory storage for direct print-mode tests."""

    def __init__(self) -> None:
        self.entries: list[SessionEntry] = []

    async def append(self, entry: SessionEntry) -> None:
        self.entries.append(entry)

    async def append_batch(self, entries: Sequence[SessionEntry]) -> None:
        self.entries.extend(entries)

    async def read_all(self) -> list[SessionEntry]:
        return list(self.entries)


def _format_terminal_command_result(result: TerminalCommandResult) -> str:
    context_status = "added to context" if result.added_to_context else "not added to context"
    return f"$ {result.command}\n[{context_status}]\n{result.output}"
```

### 6.2 本地推理后端契约与加固（Phase 6 Local Inference Hardening）

如果你在自己的电脑上用 **llama.cpp** 或 **Ollama** 跑本地模型，一定会遇到和云端 API 截然不同的工程问题：本地服务通常不需要 API Key、随时可能重启换模型、并且用户可能在界面里疯狂点刷新。

`src/tau_coding/local_backends.py` 用四条极其克制的设计原则把本地推理治得服服帖帖：

1. **模型列表与运行状态分离**：OpenAI 标准的 `/v1/models` 只能告诉你“有哪些模型”，却不知道“哪个正加载在显存里”。契约允许本地后端额外上报运行态（如 Ollama 的 `/api/ps`），但又绝不把架构绑死在某一家本地引擎上。
2. **`NoAuth` 是一等公民**：本地服务不需要密钥，绝不强行填一个假 `sk-xxx` 糊弄请求头。
3. **代际令牌隔离（Generation Token）**：假设用户第 1 秒点刷新（第 1 代请求，网络卡了 3 秒），第 2 秒用户切了另一个本地地址（第 2 代请求，0.1 秒就返回了）。如果没有代际编号，第 1 代迟到的回调会把第 2 代的新结果覆盖掉！代际隔离直接丢弃过期的旧回调，根治异步竞态 Bug。
4. **最小化脱敏存储**：状态文件只存 URL、模型 ID 和时间戳，绝不混入任何凭证。

**源码：`src/tau_coding/local_backends.py`（L53–L186 · 本地推理后端错误、配置字段与模型状态契约）**

```python
class LocalBackendError(ValueError):
    """Raised when a backend contract or registration is invalid."""


class LocalOperationError(RuntimeError):
    """Raised for host-owned local operation failures."""


@dataclass(frozen=True, slots=True)
# [中文注释] 【配置契约】声明本地后端所需配置项（普通/密钥/枚举），由宿主统一渲染表单
class LocalConfigField:
    """One host-rendered configuration field.

    ``secret`` values are accepted only through :class:`LocalConfigValues` and
    are deliberately excluded from reprs and diagnostics by the host.
    """

    key: str
    label: str
    kind: LocalFieldKind
    required: bool = False
    placeholder: str | None = None
    choices: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _non_empty(self.key, "Configuration field key")
        _non_empty(self.label, "Configuration field label")
        if self.kind not in {"text", "secret", "choice"}:
            raise LocalBackendError("Configuration field kind is unsupported")
        if not isinstance(self.required, bool):
            raise LocalBackendError("Configuration field required flag must be boolean")
        if self.placeholder is not None and not isinstance(self.placeholder, str):
            raise LocalBackendError("Configuration field placeholder must be a string or None")
        if not isinstance(self.choices, tuple) or any(
            not isinstance(choice, str) or not choice for choice in self.choices
        ):
            raise LocalBackendError("Configuration choices must be non-empty strings")
        if self.kind == "choice" and not self.choices:
            raise LocalBackendError("Choice configuration fields must define choices")
        if self.key != self.key.strip():
            raise LocalBackendError("Configuration field key must not have surrounding whitespace")
        if self.kind != "choice" and self.choices:
            raise LocalBackendError("Only choice configuration fields may define choices")
        if len(set(self.choices)) != len(self.choices):
            raise LocalBackendError("Configuration choices must be unique")


@dataclass(frozen=True, slots=True)
class LocalConfigureSpec:
    """Complete configuration schema rendered by the host."""

    fields: tuple[LocalConfigField, ...] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.fields, tuple) or any(
            not isinstance(field, LocalConfigField) for field in self.fields
        ):
            raise LocalBackendError("Configuration fields must be LocalConfigField values")
        keys = [field.key for field in self.fields]
        if len(keys) != len(set(keys)):
            raise LocalBackendError("Configuration field keys must be unique")


ReadConfigureSpec = LocalConfigureSpec | Callable[[], LocalConfigureSpec]


@dataclass(frozen=True, slots=True)
class LocalConfigValues(Mapping[str, str]):
    """Ephemeral submitted configuration values.

    The mapping remains usable by backend code, but its values never appear in
    reprs.  Backends should not retain it after their transactional configure
    callback returns.
    """

    _values: Mapping[str, str] = field(repr=False)
    secret_keys: frozenset[str] = field(default_factory=frozenset, repr=False)

    def __post_init__(self) -> None:
        copied: dict[str, str] = {}
        for key, value in self._values.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise LocalBackendError("Configuration values must map strings to strings")
            copied[key] = value
        if not self.secret_keys.issubset(copied):
            raise LocalBackendError("Secret configuration keys must be submitted values")
        object.__setattr__(self, "_values", MappingProxyType(copied))
        object.__setattr__(self, "secret_keys", frozenset(self.secret_keys))

    def __getitem__(self, key: str) -> str:
        return self._values[key]

    def __iter__(self):  # type: ignore[no-untyped-def]
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __repr__(self) -> str:
        return f"LocalConfigValues(keys={tuple(self._values)!r})"


@dataclass(frozen=True, slots=True)
# [中文注释] 【模型状态】以开放式 state 字段描述本地已安装或运行中的模型状态
class LocalModel:
    """Safe model information returned by a local backend."""

    id: str
    display_name: str | None = None
    state: str | None = None

    def __post_init__(self) -> None:
        _identifier(self.id, "Local model id")
        if self.display_name is not None:
            _non_empty(self.display_name, "Local model display name")
        if self.state is not None:
            _non_empty(self.state, "Local model state")


@dataclass(frozen=True, slots=True)
class LocalDiagnostic:
    """Secret-free diagnostic suitable for host rendering."""

    message: str
    severity: LocalDiagnosticSeverity = "info"
    stage: str | None = None

    def __post_init__(self) -> None:
        _non_empty(self.message, "Diagnostic message")
        if self.severity not in {"info", "warning", "error"}:
            raise LocalBackendError("Diagnostic severity is unsupported")
        if self.stage is not None:
            _non_empty(self.stage, "Diagnostic stage")


@dataclass(frozen=True, slots=True)
```

## Phase 7：追加写会话树与 JSONL 持久化（Session Tree）

> [!NOTE] **衔接第一篇：这一章如何与 Phase 1 & Phase 4 配合？**
> Phase 1 的 `WireModel` 让每条消息天生就能一键导出标准 JSON；Phase 4 的 `AgentHarness.subscribe()` 能把每条完成的 `MessageEndEvent` 广播出来。Phase 7 的会话树就挂在这个订阅口后面，把记忆安全落盘！

### 7.1 设计动机：为什么会话必须是“追加写树”，而不是“覆盖写数组”？

新手做聊天记忆，99% 会写一个 `history.json`，每说一句话就把整个 `messages` 列表重新 `json.dump()` 覆盖写一遍。这种看似简单的方案在工程上有**四个致命伤**：

| 痛点 | 覆盖写 `history.json` 的下场 | Tau 追加写树状 `.jsonl` 的解法 |
| :--- | :--- | :--- |
| 写半截断电/崩溃 | 整个历史文件变成残缺 JSON，全盘报废 | 只在文件末尾追加 1 行 + 文件锁 + `fsync`，前面的历史纹丝不动 |
| 上下文太长要压缩 | 删掉旧消息换成摘要后，原始对话永久丢失 | 追加一条 `CompactionEntry` 指向锚点，**磁盘全量留存，重放时动态瘦身** |
| 想回退 5 轮换思路 | 只能把后面 5 轮彻底删掉，没法对比两条路 | 就像 Git 分支！把 `parent_id` 指回 5 轮前的节点，原分支毫发无损 |
| 记录换模型/打标签 | 没地方塞进 `messages` 数组 | 每行都是统一 `SessionEntry`，模型切换、思考等级、标签全是一等节点 |

记住 Tau 会话树最核心的一句话：**磁盘上的 `.jsonl` 是一本永远只往后追加的“Git 提交日志”；当前对话历史不是直接读数组，而是从“当前叶节点（Active Leaf）”一路顺着 `parent_id` 往回找根节点，再正序重放（Replay）算出来的！**

```mermaid
flowchart LR
    E1["E1: session<br/>(parent=None)"] --> E2["E2: User<br/>(parent=E1)"]
    E2 --> E3["E3: Assistant<br/>(parent=E2)"]
    E3 --> E4["E4: 旧探索分支<br/>(已隔离 · 磁盘仍完整保留)"]

    E2 -->|"从 E2 分叉 (/tree)"| E5["E5: branch_summary<br/>(parent=E2 · 浓缩 E3-E4 经验)"]
    E5 --> E6["E6: User ★ Active Leaf<br/>(parent=E5)"]

    Replay["SessionState.from_entries(leaf_id=E6)<br/>重放活跃路径: E1 -> E2 -> E5 -> E6"]
    E6 -.->|"逆向回溯 parent_id 并反转"| Replay

    style E4 fill:#e2e8f0,stroke:#64748b,color:#475569
    style E5 fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style E6 fill:#164e63,stroke:#0e3a4a,color:#ffffff
    style Replay fill:#f0f7f9,stroke:#164e63,stroke-width:1.5px,color:#0e3a4a
```
*图 7-1：Phase 7 追加写 JSONL 会话树与 Root-to-Leaf 活跃路径重放*

### 7.2 不可变 Entry 家族与树路径算法

`src/tau_agent/session/entries.py` 用我们在第一篇学过的 **Pydantic 判别联合**定义了全部 10 种树节点：`message`（对话消息）、`custom_message`（扩展注入消息）、`model_change`（中途换模型）、`thinking_level_change`（调思考深度）、`compaction`（压缩锚点）、`branch_summary`（分支摘要）、`label`（节点书签）、`leaf`（旧版兼容）、`session_info`（标题等元信息）、`custom`（扩展私有状态）。

**源码：`src/tau_agent/session/entries.py`（L1–L144 · 十类不可变会话树 Entry 定义）**

```python
"""Append-only session entry models."""

from __future__ import annotations

from time import time
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from tau_agent.messages import AgentMessage, Usage, UserContent
from tau_agent.types import JSONValue


def new_entry_id() -> str:
    """Return a unique session entry id."""
    return uuid4().hex


def current_timestamp() -> float:
    """Return the current Unix timestamp."""
    return time()


# [中文注释] 【树节点基类】所有持久化记录均含唯一 id、parent_id 与时间戳，构成只追加树
class BaseSessionEntry(BaseModel):
    """Common fields shared by all append-only session entries."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(default_factory=new_entry_id)
    parent_id: str | None = None
    timestamp: float = Field(default_factory=current_timestamp)


# [中文注释] 【树节点】持久化单条对话消息（User / Assistant / ToolResult）
class MessageEntry(BaseSessionEntry):
    """A transcript message entry."""

    type: Literal["message"] = "message"
    message: AgentMessage


class CustomMessageEntry(BaseSessionEntry):
    """An extension-injected message that participates in model context."""

    type: Literal["custom_message"] = "custom_message"
    custom_type: str
    content: UserContent
    display: bool = True
    details: JSONValue = None


class ModelChangeEntry(BaseSessionEntry):
    """A model selection change entry.

    ``provider`` was added after Tau's first session format.  It remains
    optional so older transcripts continue to load; new entries always carry
    the provider selected by the host.
    """

    type: Literal["model_change"] = "model_change"
    model: str
    provider: str | None = None


class ThinkingLevelChangeEntry(BaseSessionEntry):
    """A thinking/reasoning level change entry."""

    type: Literal["thinking_level_change"] = "thinking_level_change"
    thinking_level: str | None = None


# [中文注释] 【树节点】记录上下文压缩摘要与 first_kept_entry_id 保留边界，不删旧历史
class CompactionEntry(BaseSessionEntry):
    """A context summary that replaces older message entries during replay."""

    type: Literal["compaction"] = "compaction"
    summary: str
    # Legacy Tau sessions stored every replaced id. Keep accepting and replaying
    # that shape, but omit the empty compatibility field from new JSONL records.
    replaces_entry_ids: list[str] = Field(default_factory=list, exclude_if=lambda ids: not ids)
    first_kept_entry_id: str | None = None
    tokens_before: int | None = None
    usage: Usage | None = None
    provider: str | None = None
    model: str | None = None
    response_provider: str | None = None


# [中文注释] 【树节点】记录切换分支时对旧分支提炼的结构化摘要，衔接上下文
class BranchSummaryEntry(BaseSessionEntry):
    """A future branch summary entry."""

    type: Literal["branch_summary"] = "branch_summary"
    summary: str
    branch_root_id: str | None = None
    usage: Usage | None = None
    provider: str | None = None
    model: str | None = None
    response_provider: str | None = None


class LabelEntry(BaseSessionEntry):
    """A bookmark change attached to one session entry."""

    type: Literal["label"] = "label"
    target_id: str
    label: str | None = None


class LeafEntry(BaseSessionEntry):
    """A legacy active-tip pointer retained only for deserialization."""

    type: Literal["leaf"] = "leaf"
    entry_id: str | None = None


class SessionInfoEntry(BaseSessionEntry):
    """Basic session metadata entry."""

    type: Literal["session_info"] = "session_info"
    created_at: float = Field(default_factory=current_timestamp)
    cwd: str | None = None
    title: str | None = None


class CustomEntry(BaseSessionEntry):
    """Extension/application-owned session data."""

    type: Literal["custom"] = "custom"
    namespace: str
    data: dict[str, JSONValue] = Field(default_factory=dict)


type SessionEntry = Annotated[
    MessageEntry
    | CustomMessageEntry
    | ModelChangeEntry
    | ThinkingLevelChangeEntry
    | CompactionEntry
    | BranchSummaryEntry
    | LabelEntry
    | LeafEntry
    | SessionInfoEntry
    | CustomEntry,
    Field(discriminator="type"),
]
```

再看 `src/tau_agent/session/tree.py`——只有短短 40 行，算法极其清晰：把所有节点放进 `{id: entry}` 字典后，从目标叶节点 `leaf_id` 一路顺着 `parent_id` 往父节点爬，顺手用 `seen` 集合防环（防止损坏文件导致死循环），爬到头后 `reversed()` 反转，就得到了干净的“根 → 叶”正序路径！

**源码：`src/tau_agent/session/tree.py`（L1–L40 · 树索引与 Root-to-Leaf 路径回溯）**

```python
"""Session tree traversal helpers."""

from __future__ import annotations

from tau_agent.session.entries import SessionEntry


class SessionTreeError(ValueError):
    """Raised when session entries do not form a valid traversable tree."""


# [中文注释] 【树索引】构建 entry_id → entry 映射并检测重复 ID 损坏
def entries_by_id(entries: list[SessionEntry]) -> dict[str, SessionEntry]:
    """Return entries keyed by id, rejecting duplicates."""
    result: dict[str, SessionEntry] = {}
    for entry in entries:
        if entry.id in result:
            raise SessionTreeError(f"Duplicate session entry id: {entry.id}")
        result[entry.id] = entry
    return result


# [中文注释] 【核心算法】从指定叶节点沿 parent_id 回溯至根，检测环路并返回纯净活跃路径
def path_to_entry(entries: list[SessionEntry], leaf_id: str) -> list[SessionEntry]:
    """Return the root-to-leaf path for `leaf_id`."""
    by_id = entries_by_id(entries)
    path: list[SessionEntry] = []
    seen: set[str] = set()
    current_id: str | None = leaf_id

    while current_id is not None:
        if current_id in seen:
            raise SessionTreeError(f"Cycle detected at session entry: {current_id}")
        seen.add(current_id)
        entry = by_id.get(current_id)
        if entry is None:
            raise SessionTreeError(f"Missing session entry: {current_id}")
        path.append(entry)
        current_id = entry.parent_id

    path.reverse()
    return path
```

### 7.3 JSONL 序列化、向后迁移与并发安全落盘

`src/tau_agent/session/jsonl.py` 负责把每条 Entry 编成单行 JSON（JSON Lines 格式：一行一条记录，天然适合 `append`）。它还藏着一个成熟的工程习惯——**静默向后兼容（Schema Migration）**：当老版本保存的 `.jsonl` 里缺少新字段（比如早期 `label` 没写 `target_id`），读取时在内存里自动补全转换，确保软件升级后用户的老历史永远不会打不开。

**源码：`src/tau_agent/session/jsonl.py`（L1–L118 · JSONL 编解码与历史格式兼容迁移）**

```python
"""JSONL serialization and Tau-v1 persisted-session migration."""

from __future__ import annotations

import json
from typing import Any

from pydantic import TypeAdapter, ValidationError

from tau_agent.session.entries import SessionEntry

_SESSION_ENTRY_ADAPTER: TypeAdapter[SessionEntry] = TypeAdapter(SessionEntry)


class SessionJsonlError(ValueError):
    """Raised when a session JSONL line cannot be decoded."""


# [中文注释] 【序列化】将单条 SessionEntry 编码为紧凑的单行 JSON 字符串
def entry_to_json_line(entry: SessionEntry) -> str:
    """Serialize one entry in Tau's canonical persisted shape."""
    return _SESSION_ENTRY_ADAPTER.dump_json(entry, exclude_none=True).decode() + "\n"


def entry_from_json_line(line: str, *, line_number: int | None = None) -> SessionEntry:
    """Deserialize one entry, migrating persisted Tau-v1 messages first."""
    location = f" on line {line_number}" if line_number is not None else ""
    try:
        payload = json.loads(line)
        migrated = _migrate_session_entry(payload, legacy_label_target_id=None)
        return _SESSION_ENTRY_ADAPTER.validate_python(migrated)
    except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
        raise SessionJsonlError(f"Invalid session entry{location}: {exc}") from exc


# [中文注释] 【反序列化】逐行解析 JSONL 并静默执行历史版本格式向后迁移
def entries_from_json_lines(lines: list[str]) -> list[SessionEntry]:
    """Deserialize non-empty JSONL lines in order.

    Legacy session-level labels had no target. They deterministically become a
    bookmark on the earliest branchable entry, preserving the old value without
    conflating bookmarks with ``SessionInfoEntry.title``. If the transcript has
    no branchable entry, the earliest ordinary entry is used instead.
    """
    decoded: list[tuple[int, Any]] = []
    for index, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            decoded.append((index, json.loads(line)))
        except json.JSONDecodeError as exc:
            raise SessionJsonlError(f"Invalid session entry on line {index}: {exc}") from exc

    legacy_target_id = _legacy_label_target_id([value for _line, value in decoded])
    entries: list[SessionEntry] = []
    for line_number, value in decoded:
        try:
            migrated = _migrate_session_entry(value, legacy_label_target_id=legacy_target_id)
            entries.append(_SESSION_ENTRY_ADAPTER.validate_python(migrated))
        except (ValidationError, TypeError, ValueError) as exc:
            raise SessionJsonlError(f"Invalid session entry on line {line_number}: {exc}") from exc
    return entries


def _migrate_session_entry(value: Any, *, legacy_label_target_id: str | None) -> Any:
    """Return a canonical copy of one decoded persisted entry.

    The extension API may break in lockstep, but user session history must not.
    Migration is intentionally confined to this persistence boundary so runtime
    models and extension-facing constructors retain one strict protocol.
    """
    if not isinstance(value, dict):
        return value
    if value.get("type") == "label" and "target_id" not in value:
        migrated = dict(value)
        migrated["target_id"] = legacy_label_target_id or value.get("parent_id") or value.get("id")
        return migrated
    if value.get("type") == "custom_message":
        migrated = dict(value)
        if "customType" in migrated:
            migrated.setdefault("custom_type", migrated["customType"])
            migrated.pop("customType")
        return migrated
    if value.get("type") != "message":
        return value

    migrated = dict(value)
    message = _migrate_message(value.get("message"))
    if isinstance(message, dict) and message.get("role") == "custom":
        message_timestamp = message.get("timestamp")
        if isinstance(message_timestamp, int | float) and not isinstance(message_timestamp, bool):
            migrated["timestamp"] = message_timestamp / 1000
        migrated["type"] = "custom_message"
        migrated["custom_type"] = message.get("customType", message.get("custom_type"))
        migrated["content"] = message.get("content")
        migrated["display"] = message.get("display", True)
        migrated["details"] = message.get("details")
        migrated.pop("message", None)
        return migrated

    migrated["message"] = message
    return migrated


def _legacy_label_target_id(values: list[Any]) -> str | None:
    """Choose one stable target for target-less pre-bookmark label records."""
    branchable_types = {"message", "compaction", "branch_summary"}
    for value in values:
        if isinstance(value, dict) and value.get("type") in branchable_types:
            entry_id = value.get("id")
            if isinstance(entry_id, str):
                return entry_id
    for value in values:
        if isinstance(value, dict) and value.get("type") not in {"label", "leaf"}:
            entry_id = value.get("id")
            if isinstance(entry_id, str):
                return entry_id
    return None


```

> [!TIP] **🐍 Python / 工程加油站：Python / 系统加油站：为什么写盘除了 `flush()` 还要调 `os.fsync()` 和文件锁？**
> 很多人以为 `f.write(line); f.flush()` 数据就安全进硬盘了——其实 `flush()` 只是把数据从 Python 内存推给了操作系统缓存，此时如果突然断电，数据依然可能丢！`os.fsync(f.fileno())` 才是命令操作系统“立刻刷进物理磁盘”；而配合文件锁（`_lock_file`），即使两个终端窗口不小心同时操作同一个会话文件，追加的两行 JSON 也绝不会互相交叉写乱。

阅读 `src/tau_agent/session/storage.py` 时，留意它同时提供了磁盘实现 `JsonlSessionStorage` 和纯内存实现 `InMemorySessionStorage`（专门给高速单元测试用），二者共享同一个 `SessionStorage` 协议：

**源码：`src/tau_agent/session/storage.py`（L24–L195 · SessionStorage 协议与带锁防损的 JsonlSessionStorage）**

```python
# [中文注释] 【存储协议】抽象追加写会话存储接口，隔离磁盘 JSONL 与纯内存测试实现
class SessionStorage(Protocol):
    """Append-only session storage interface.

    ``append_batch`` is the durable transaction boundary used by startup,
    replacement, and model selection. Implementations must make the complete
    batch visible or leave the previous transcript untouched.
    """

    # [中文注释] 【核心方法】加文件锁追加单条 JSONL 并刷盘，确保并发与断电不损文件
    async def append(self, entry: SessionEntry) -> None:
        """Append one entry to storage."""
        ...

    async def append_batch(self, entries: Sequence[SessionEntry]) -> None:
        """Atomically append a complete batch of entries."""
        ...

    # [中文注释] 【核心方法】基于文件时间戳增量读取全部条目，避免重复全量解析
    async def read_all(self) -> list[SessionEntry]:
        """Read all entries in storage order."""
        ...


@dataclass(frozen=True, slots=True)
class _ParsedTranscript:
    """Entries parsed from a transcript file plus the file stamp they match."""

    stamp: tuple[int, int, int]
    entries: tuple[SessionEntry, ...]


# [中文注释] 【持久化实现】带文件锁与目录 fsync 保障的本地 JSONL 追加写存储
class JsonlSessionStorage:
    """Local JSONL storage with a per-session cross-process lock.

    The lock is deliberately separate from the transcript. Readers use a
    shared lock when the platform provides one; every write uses an exclusive
    lock and re-reads the current file before changing it. Batch writes use a
    same-directory temporary file, fsync, replace, and directory fsync.

    Parsed entries are kept between reads. Sessions persist after every
    message and then read the transcript back, and parsing a long transcript
    takes far longer than appending to it. A read reuses the parsed entries
    while the file's (mtime, size, inode) stamp is unchanged, and this
    storage's own appends extend them in place; any other change to the file
    triggers a full re-read.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.lock_path = self.path.with_name(f".{self.path.name}.lock")
        self.temp_path = self.path.with_name(f".{self.path.name}.tmp")
        self._parsed: _ParsedTranscript | None = None

    async def append(self, entry: SessionEntry) -> None:
        """Append one entry under the session's exclusive cross-process lock."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        line = entry_to_json_line(entry)
        with self._locked(exclusive=True):
            self._remove_incomplete_temp()
            previous_stamp = self._file_stamp()
            try:
                with self.path.open("ab") as file:
                    file.write(line.encode("utf-8"))
                    file.flush()
                    os.fsync(file.fileno())
            except BaseException:
                self._parsed = None
                raise
            self._extend_parsed(previous_stamp, (line,))

    async def append_batch(self, entries: Sequence[SessionEntry]) -> None:
        """Atomically append all entries, preserving the old file on failure."""
        batch = tuple(entries)
        if not batch:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = tuple(entry_to_json_line(entry) for entry in batch)
        encoded = "".join(lines).encode("utf-8")
        with self._locked(exclusive=True):
            self._remove_incomplete_temp()
            previous_stamp = self._file_stamp()
            previous = self.path.read_bytes() if previous_stamp is not None else b""
            data = previous + encoded
            try:
                self._atomic_replace(data)
            except BaseException:
                self._parsed = None
                raise
            self._extend_parsed(previous_stamp, lines)

    async def read_all(self) -> list[SessionEntry]:
        """Read all entries in file order; missing files are empty sessions."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        # A fixed temp name makes crash recovery deterministic. If it exists,
        # take an exclusive lock and discard it; it was never the commit file.
        if self.temp_path.exists():
            with self._locked(exclusive=True):
                self._remove_incomplete_temp()
                return self._read_unlocked()
        with self._locked(exclusive=False):
            return self._read_unlocked()

    def _read_unlocked(self) -> list[SessionEntry]:
        stamp = self._file_stamp()
        if stamp is None:
            self._parsed = None
            return []
        parsed = self._parsed
        if parsed is not None and parsed.stamp == stamp:
            return _isolated_entries(parsed.entries)
        entries = entries_from_json_lines(self.path.read_text(encoding="utf-8").split("\n"))
        self._parsed = _ParsedTranscript(stamp=stamp, entries=tuple(entries))
        return _isolated_entries(entries)

    def _extend_parsed(
        self, previous_stamp: tuple[int, int, int] | None, lines: Sequence[str]
    ) -> None:
        """Record lines this storage just appended, if the cache saw the file before."""
        parsed = self._parsed
        previous: tuple[SessionEntry, ...]
        if previous_stamp is None:
            previous = ()
        elif parsed is not None and parsed.stamp == previous_stamp:
            previous = parsed.entries
        else:
            self._parsed = None
            return
        if not _appending_preserves_legacy_labels(previous):
            self._parsed = None
            return
        stamp = self._file_stamp()
        if stamp is None:
            self._parsed = None
            return
        # Parse the written lines back instead of caching the caller's objects,
        # so cached reads match a full re-read and never alias live models.
        appended = tuple(entry_from_json_line(line) for line in lines)
        self._parsed = _ParsedTranscript(stamp=stamp, entries=(*previous, *appended))

    def _file_stamp(self) -> tuple[int, int, int] | None:
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            return None
        return (stat.st_mtime_ns, stat.st_size, stat.st_ino)

    def _atomic_replace(self, data: bytes) -> None:
        descriptor, temporary = tempfile.mkstemp(
            prefix=f".{self.path.name}.",
            suffix=".tmp",
            dir=self.path.parent,
        )
        # Keep the stable recovery marker in addition to the unique temp. A
        # crash between writes leaves a safely removable artifact.
        try:
            os.close(descriptor)
            temporary_path = Path(temporary)
            with temporary_path.open("wb") as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary_path, self.path)
            _fsync_directory(self.path.parent)
        except BaseException:
            with _suppress_os_error():
                Path(temporary).unlink()
            raise

    def _remove_incomplete_temp(self) -> None:
        with _suppress_os_error():
            self.temp_path.unlink()
        # Also clean unique temp files left by a process killed during a
        # replacement. They are never authoritative because replace is atomic.
        prefix = f".{self.path.name}."
```

### 7.4 会话重放引擎：`SessionState.from_entries()`

`src/tau_agent/session/memory.py` 是整套持久化层的“投影仪”——它把一堆静态的树节点，还原成此刻大脑可以直接使用的活状态（`SessionState`）。读下面代码时按这 5 步对照看，极其清晰：

1. **找叶尖**：如果调用者没指定 `leaf_id`，自动挑文件末尾最后一个有效节点作为当前活跃叶尖；
2. **切路径**：调用 `path_to_entry()` 只拿“根 → 活跃叶”这一条线，兄弟分支彻底隐身；
3. **顺序重放**：依次更新当前的 `model`、`provider`、`thinking_level`、标题与标签；
4. **遇到 `CompactionEntry` 瘦身**：调用 `_apply_compaction()`，把锚点 `first_kept_entry_id` 之前的漫长历史折叠成一条精炼摘要消息，锚点之后的近期对话原样保留（为 Phase 22 埋好伏笔！）；
5. **遇到 `BranchSummaryEntry` 衔接**：把它转成一条带说明的消息，让切分支后的模型瞬间明白“刚才在另一条死胡同里试过什么”。

**源码：`src/tau_agent/session/memory.py`（L1–L208 · SessionState 完整重放引擎与压缩/分支摘要处理）**

```python
"""In-memory session state reconstruction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, cast

from tau_agent.messages import AgentMessage, CustomMessage, UserMessage
from tau_agent.session.entries import (
    BranchSummaryEntry,
    CompactionEntry,
    CustomEntry,
    SessionEntry,
    SessionInfoEntry,
)
from tau_agent.session.tree import path_to_entry

_UNSET_LEAF_ID: Final[object] = object()


@dataclass(frozen=True, slots=True)
# [中文注释] 【重放状态】由追加写树按根到叶路径重放出的内存活跃上下文视图
class SessionState:
    """Current session state derived from append-only entries."""

    messages: tuple[AgentMessage, ...]
    model: str | None
    provider: str | None
    thinking_level: str | None
    labels_by_id: dict[str, str]
    label_timestamps_by_id: dict[str, float]
    active_leaf_id: str | None
    session_info: SessionInfoEntry | None
    custom_entries: tuple[CustomEntry, ...]
    compaction_entries: tuple[CompactionEntry, ...]
    context_entry_ids: tuple[str, ...]
    entries: tuple[SessionEntry, ...]

    @classmethod
    # [中文注释] 【核心引擎】定位活跃叶节点、提取主路径、应用压缩与分支摘要还原完整状态
    def from_entries(
        cls,
        entries: list[SessionEntry],
        *,
        leaf_id: str | None | object = _UNSET_LEAF_ID,
    ) -> SessionState:
        """Replay the branch ending at the active entry.

        By default the active entry is the last non-leaf entry in file order.
        Historical ``leaf`` records remain readable but never select the tip.
        An explicit `leaf_id` supports in-memory tree navigation; passing
        ``None`` selects the empty path before the first root entry.
        """
        resolved_leaf_id = (
            _last_non_leaf_id(entries) if leaf_id is _UNSET_LEAF_ID else cast(str | None, leaf_id)
        )
        replay_entries = (
            path_to_entry(entries, resolved_leaf_id) if resolved_leaf_id is not None else []
        )

        message_rows: list[tuple[str, AgentMessage]] = []
        model: str | None = None
        provider: str | None = None
        thinking_level: str | None = None
        labels_by_id, label_timestamps_by_id = _resolve_labels(entries)
        active_leaf_id: str | None = resolved_leaf_id
        session_info: SessionInfoEntry | None = None
        custom_entries: list[CustomEntry] = []
        compaction_entries: list[CompactionEntry] = []

        for entry_index, entry in enumerate(replay_entries):
            match entry.type:
                case "message":
                    message_rows.append((entry.id, entry.message))
                case "custom_message":
                    message_rows.append(
                        (
                            entry.id,
                            CustomMessage(
                                custom_type=entry.custom_type,
                                content=entry.content,
                                display=entry.display,
                                details=entry.details,
                                timestamp=round(entry.timestamp * 1000),
                            ),
                        )
                    )
                case "model_change":
                    model = entry.model
                    if entry.provider is not None:
                        provider = entry.provider
                case "thinking_level_change":
                    thinking_level = entry.thinking_level
                case "label":
                    pass  # Resolved globally above so off-path bookmarks remain visible.
                case "leaf":
                    pass  # Backward-compatible historical record; never selects the tip.
                case "session_info":
                    session_info = entry
                case "custom":
                    custom_entries.append(entry)
                case "compaction":
                    compaction_entries.append(entry)
                    message_rows = _apply_compaction(
                        message_rows,
                        entry,
                        path_before=replay_entries[:entry_index],
                    )
                case "branch_summary":
                    message_rows.append(
                        (entry.id, UserMessage(content=_format_branch_summary(entry)))
                    )

        return cls(
            messages=tuple(message for _entry_id, message in message_rows),
            model=model,
            provider=provider,
            thinking_level=thinking_level,
            labels_by_id=labels_by_id,
            label_timestamps_by_id=label_timestamps_by_id,
            active_leaf_id=active_leaf_id,
            session_info=session_info,
            custom_entries=tuple(custom_entries),
            compaction_entries=tuple(compaction_entries),
            context_entry_ids=tuple(entry_id for entry_id, _message in message_rows),
            entries=tuple(replay_entries),
        )


def _resolve_labels(entries: list[SessionEntry]) -> tuple[dict[str, str], dict[str, float]]:
    labels: dict[str, str] = {}
    timestamps: dict[str, float] = {}
    for entry in entries:
        if entry.type != "label":
            continue
        label = entry.label.strip() if entry.label is not None else ""
        if label:
            labels[entry.target_id] = label
            timestamps[entry.target_id] = entry.timestamp
        else:
            labels.pop(entry.target_id, None)
            timestamps.pop(entry.target_id, None)
    return labels, timestamps


def _last_non_leaf_id(entries: list[SessionEntry]) -> str | None:
    for entry in reversed(entries):
        if entry.type != "leaf":
            return entry.id
    return None


# [中文注释] 【核心算法】执行 Pi 风格 first_kept 锚点替换：摘要替代旧史，保留锚点及之后消息
def _apply_compaction(
    message_rows: list[tuple[str, AgentMessage]],
    entry: CompactionEntry,
    *,
    path_before: list[SessionEntry],
) -> list[tuple[str, AgentMessage]]:
    summary_row = (entry.id, UserMessage(content=_format_compaction_summary(entry.summary)))

    # Tau originally persisted arbitrary replacement-id sets. Explicit legacy
    # fields take precedence, including an empty list, so old sessions retain
    # their exact replay behavior.
    if "replaces_entry_ids" in entry.model_fields_set:
        replaced_ids = set(entry.replaces_entry_ids)
        retained: list[tuple[str, AgentMessage]] = []
        inserted_summary = False
        for entry_id, message in message_rows:
            if entry_id not in replaced_ids:
                retained.append((entry_id, message))
                continue
            if not inserted_summary:
                retained.append(summary_row)
                inserted_summary = True
        if not inserted_summary:
            retained.append(summary_row)
        return retained

    # Pi resolves the boundary against the complete active path, not only
    # message-producing entries. Reorder retained context by that path as well:
    # a previous compaction can itself occur after the kept boundary.
    first_kept_index = next(
        (
            index
            for index, path_entry in enumerate(path_before)
            if path_entry.id == entry.first_kept_entry_id
        ),
        None,
    )
    if first_kept_index is None:
        return [summary_row]

    retained_by_id = dict(message_rows)
    retained = [
        (path_entry.id, retained_by_id[path_entry.id])
        for path_entry in path_before[first_kept_index:]
        if path_entry.id in retained_by_id
    ]
    return [summary_row, *retained]


def _format_compaction_summary(summary: str) -> str:
    return f"Previous conversation summary:\n{summary}"


def _format_branch_summary(entry: BranchSummaryEntry) -> str:
    return (
        "The following is a summary of a branch that this conversation came back from:\n"
        f"<summary>\n{entry.summary}\n</summary>"
    )
```

## Phase 8：编码会话包装器（`CodingSession`）

### 8.1 设计动机：把所有积木组装成“可运行的编码环境”

到现在为止，我们已经造好了所有核心积木：`AgentHarness`（第一篇的大脑）、`create_coding_tools`（Phase 5 的双手）、`JsonlSessionStorage` + `SessionState`（Phase 7 的树状记忆）。Phase 8 的 `src/tau_coding/session.py` 就是**总装配车间**——`CodingSession`。

它的设计遵循两条核心铁律：
1. **推送式实时落盘（Push-based Persistence）**：不要等到模型跑完 10 轮工具调用才一次性存盘！`CodingSession` 在启动时直接订阅 `harness.subscribe(...)`，**每当一条消息触发 `message_end`，立刻把它以当前 `active_leaf_id` 为父节点追加写进 JSONL**。哪怕第 8 轮工具把电脑跑蓝屏了，前 7 轮记录也一颗不丢！
2. **所有前端的唯一对话窗口**：无论后面做 Print Mode、Textual TUI 还是 Headless JSON-RPC，全部只跟 `CodingSession` 打交道，绝不绕过它直接操作底层 `AgentHarness` 或 JSONL 文件。

```mermaid
flowchart TB
    subgraph Load["CodingSession.load() 七步启动流水线"]
        direction LR
        L1["1. 读取 JSONL"] --> L2["2. SessionState 重放"]
        L2 --> L3["3. 修补中断 ToolCall"]
        L3 --> L4["4. 发现上下文/技能/扩展"]
        L4 --> L5["5. 装配系统提示词"]
        L5 --> L6["6. 实例化 AgentHarness"]
        L6 --> L7["7. 订阅 message_end 落盘"]
    end

    subgraph Runtime["CodingSession.prompt() 运行期数据流"]
        direction LR
        R1["用户输入"] --> R2["扩展 input 钩子"]
        R2 --> R3["/skill: 与模板展开"]
        R3 --> R4["AgentHarness.prompt()"]
        R4 -->|"每条 message_end"| R5["追加 MessageEntry 到 JSONL<br/>并前移 active_leaf_id"]
    end

    Load --> Runtime

    style Load fill:#f0f7f9,stroke:#164e63,stroke-width:1.5px,color:#0e3a4a
    style Runtime fill:#fefce8,stroke:#b45309,stroke-width:1.5px,color:#92400e
```
*图 8-1：Phase 8 `CodingSession` 启动装配流水线与推送式实时落盘闭环*

### 8.2 核心源码精讲：`CodingSessionConfig` 与 `CodingSession.load()`

先看配置数据类 `CodingSessionConfig`（一目了然看到一个完整编码环境需要哪些配件），再看 `CodingSession.load()` 的**七步启动流水线**：读 JSONL → 重放 `SessionState` → 修补上次崩溃留下的悬空工具调用 → 发现项目上下文/技能/模板/扩展 → 装配系统提示词 → 创建 `AgentHarness` → 挂载实时落盘监听器。

**源码：`src/tau_coding/session.py`（L340–L418 · CodingSessionConfig 会话配置数据类）**

```python
# [中文注释] 【会话配置】汇总 Provider、模型、存储、工作目录、资源与扩展等会话启动参数
class CodingSessionConfig:
    """Configuration for a persistent coding session."""

    provider: ModelProvider | None
    model: str
    storage: SessionStorage
    cwd: Path
    system: str | None = None
    custom_system_prompt: str | None = None
    append_system_prompt: str | None = None
    context_files: tuple[ProjectContextFile, ...] = ()
    tools: list[AgentTool] | None = None
    resource_paths: TauResourcePaths | None = None
    session_id: str | None = None
    session_manager: SessionManager | None = None
    command_registry: CommandRegistry | None = None
    provider_name: str = "openai"
    inference_provider: str | None = None
    inference_provider_mode: InferenceProviderMode | None = None
    requested_provider: str | None = None
    requested_model: str | None = None
    session_provider_name: str | None = None
    provider_settings: ProviderSettings | None = None
    runtime_model_catalogs: Mapping[str, RuntimeModelCatalog] = field(default_factory=dict)
    runtime_provider_config: ProviderConfig | None = None
    dynamic_provider: DynamicProvider | None = None
    owns_initial_provider: bool = False
    auto_compact_token_threshold: int | None = None
    auto_compact_enabled: bool = True
    thinking_level: ThinkingLevel = DEFAULT_THINKING_LEVEL
    thinking_level_override: ThinkingLevel | None = None
    """One-shot startup override (e.g. ``--thinking``) for the session's level.

    Takes precedence over remembered per-model defaults and replayed session
    state, is validated strictly against the active model's available levels
    when the provider configuration is known, and is never persisted as a new
    remembered default.
    """
    index_on_first_persist: bool = False
    shell_command_prefix: str | None = None
    skills_enabled: bool = True
    """Whether skill discovery is enabled for this session.

    When ``True`` (the default), skills are discovered from the resource paths
    and their index is injected into the system prompt as ``<available_skills>``,
    and ``/skill:`` commands expand against them. When ``False``, skill discovery
    is suppressed for the whole session: no skills load, the ``<available_skills>``
    index is omitted, and ``/skill:`` commands find nothing to expand. This mirrors
    Pi's loader-level ``noSkills`` flag, which suppresses only skill discovery and
    leaves prompt templates and project context files (AGENTS.md) unaffected. It is
    the seam hosts use to construct skill-less sessions (e.g. a subagent type that
    gets no skills).
    """
    allowed_tool_names: frozenset[str] | None = None
    """Optional allow-list applied to the session's final tool set.

    ``tools`` only replaces the built-in tool set; extension-registered tools are
    composed on top of it afterwards. This filter is applied *after* that
    composition (on initial load and again on every reload), so it caps the
    complete tool list by name regardless of where a tool came from. An
    extension tool that overrides a built-in of the same name is subject to the
    list like any other. ``None`` (the default) disables filtering; names that
    match no tool are ignored. It is the seam hosts use to construct sessions
    with a restricted tool set (e.g. a subagent type limited to ``read``/``bash``).
    """
    extension_paths: tuple[Path, ...] = ()
    extensions_enabled: bool = True
    project_extensions_enabled: bool = False
    extension_runtime: ExtensionRuntime | None = None
    project_trust_coordinator: ProjectTrustCoordinator | None = None
    trust_override: TrustOverride | None = None
    trust_default: TrustDefault = "ask"
    trust_interactive: bool = False
    trust_prompt: TrustPrompt | None = None
    # Shared preparation keeps transcript/trust/index writes staged until
    # PreparedCodingSession.adopt() reaches its durable commit point.
    defer_authoritative_writes: bool = False


```

**源码：`src/tau_coding/session.py`（L518–L635 · CodingSession.load() 启动与重放流水线）**

```python
    # [中文注释] 【核心入口】异步加载会话：读树重放 → 修补中断工具 → 发现资源与扩展 → 装配大脑
    async def load(cls, config: CodingSessionConfig) -> CodingSession:
        """Load a coding session from append-only storage."""
        entries = await config.storage.read_all()
        pending_initial_entries: tuple[SessionEntry, ...] = ()
        if not entries:
            info = SessionInfoEntry(cwd=str(config.cwd))
            initial_model = _initial_model_for_config(config)
            model = ModelChangeEntry(
                parent_id=info.id,
                model=initial_model,
                provider=config.requested_provider or config.provider_name,
            )
            thinking = ThinkingLevelChangeEntry(
                parent_id=model.id,
                thinking_level=_initial_thinking_level_for_config(config, model=initial_model),
            )
            entries = [info, model, thinking]
            pending_initial_entries = (info, model, thinking)
        else:
            entries = _detach_missing_parents(entries)

        state = SessionState.from_entries(entries)
        unfiltered_resource_paths = resource_paths_with_cwd(config.resource_paths, config.cwd)

        # A runtime is cwd-bound because it may contain project registrations.
        # Always stage a fresh eligible-only runtime for a destination snapshot;
        # never reuse source-project code across replacement trust boundaries.
        previous_runtime = config.extension_runtime
        runtime_paths = unfiltered_resource_paths.paths or TauPaths(
            home=unfiltered_resource_paths.root,
            agents_home=unfiltered_resource_paths.agents_root or Path.home() / ".agents",
        )
        credential_store = FileCredentialStore(credentials_path(runtime_paths))
        injected_credentials = (
            previous_runtime.provider_credentials if previous_runtime is not None else None
        )
        extension_runtime = ExtensionRuntime(
            paths=runtime_paths,
            credentials=injected_credentials or credential_store,
            environment=(
                previous_runtime.provider_environment if previous_runtime is not None else None
            ),
            built_in_credentials=(
                previous_runtime.built_in_credentials if previous_runtime is not None else None
            ),
            built_in_http_client=(
                previous_runtime.built_in_http_client if previous_runtime is not None else None
            ),
            durable_providers=(
                config.provider_settings.providers if config.provider_settings else ()
            ),
        )
        extension_runtime.load(
            unfiltered_resource_paths,
            extra_paths=config.extension_paths,
            include_resource_dirs=config.extensions_enabled,
            include_project_dir=False,
        )

        coordinator = config.project_trust_coordinator or ProjectTrustCoordinator(
            ProjectTrustStore(
                unfiltered_resource_paths.paths or TauPaths(home=unfiltered_resource_paths.root)
            )
        )
        summary, trust_resolution = await coordinator.resolve(
            config.cwd,
            override=config.trust_override,
            default=config.trust_default,
            interactive=config.trust_interactive,
            prompt=config.trust_prompt,
            extension_deciders=(extension_runtime.decide_project_trust,),
            cache_result=False,
            persist=not config.defer_authoritative_writes,
        )
        canonical_cwd = summary.cwd.value
        resource_paths = resource_paths_with_project_trust(
            resource_paths_with_cwd(config.resource_paths, canonical_cwd),
            trusted=trust_resolution.trusted,
        )
        config = replace(
            config,
            cwd=canonical_cwd,
            resource_paths=resource_paths,
            project_trust_coordinator=coordinator,
            extension_runtime=extension_runtime,
        )
        resources = _load_session_resources(
            resource_paths,
            config.context_files,
            skills_enabled=config.skills_enabled,
            system_prompt_enabled=config.system is None,
            custom_system_prompt_explicit=config.custom_system_prompt is not None,
        )
        if summary.categories:
            resources = replace(
                resources,
                diagnostics=(
                    *resources.diagnostics,
                    ResourceDiagnostic(
                        kind="project-trust",
                        message=format_trust_diagnostic(summary, trust_resolution),
                        severity="info" if trust_resolution.trusted else "warning",
                    ),
                ),
            )

        if trust_resolution.trusted and config.project_extensions_enabled:
            extension_runtime.load(
                resource_paths,
                include_resource_dirs=True,
                include_project_dir=True,
                include_user_dir=False,
            )

        runtime_model_catalogs = dict(config.runtime_model_catalogs)
        if config.provider_settings is not None and "openai-codex" not in runtime_model_catalogs:
            codex_config = _provider_config_or_none(config.provider_settings, "openai-codex")
            if isinstance(codex_config, OpenAICodexProviderConfig):
```

### 8.3 核心源码精讲：`prompt()` 编排与推送式落盘

读 `CodingSession.prompt()` 时，把目光放在“发给大脑之前的两道预处理”和“大脑吐出事件后的一道实时落盘”：
1. 先走扩展系统的 `input` 钩子（允许插件改写或直接拦截用户输入）；
2. 再展开 `/skill:` 技能命令和提示词模板；
3. 喂给 `self._harness.prompt(...)`，同时 `_persist_on_message_end` 在旁路悄悄把每一条完成的消息追加落盘并前移 `active_leaf_id`。

**源码：`src/tau_coding/session.py`（L3396–L3505 · CodingSession.prompt() 执行流）**

```python
    # [中文注释] 【核心方法】执行扩展 input 钩子、展开技能/模板，驱动 AgentHarness 并实时落盘
    async def prompt(
        self,
        content: str,
        *,
        streaming_behavior: StreamingBehavior | None = None,
        source: Literal["interactive", "extension"] = "interactive",
        custom_type: str | None = None,
        details: dict[str, JSONValue] | None = None,
    ) -> AsyncIterator[CodingSessionEvent]:
        """Append a user prompt, run the agent, and persist new messages.

        ``custom_type``/``details`` attach custom-message render metadata to the
        appended ``UserMessage`` (used when an extension delivers a custom
        message that starts an idle session's turn). ``source`` marks who
        initiated the turn for the `input` hook (``"extension"`` when an
        extension started it, ``"interactive"`` otherwise).
        """
        context = self._diagnostic_context()
        input_outcome = await self._extension_runtime.run_input_hooks(
            content, source=source, streaming_behavior=streaming_behavior
        )
        if input_outcome.handled:
            if input_outcome.message:
                self._extension_runtime.ui.notify(input_outcome.message)
            return
        content = input_outcome.text
        try:
            expanded_content = self.expand_prompt_text(content)
        except ResourceError:
            raise
        except Exception as exc:
            self._last_diagnostic_log_path = self._diagnostic_logger.log_exception(
                context=context,
                phase="expand_prompt",
                exc=exc,
            )
            raise

        if self._harness.is_running:
            if streaming_behavior == "steer":
                self._harness.steer(expanded_content)
                session_event_0 = self.queue_update_event()
                await self._extension_runtime.emit_event(session_event_0)
                yield session_event_0
                return
            if streaming_behavior == "follow_up":
                self._harness.follow_up(expanded_content)
                session_event_0 = self.queue_update_event()
                await self._extension_runtime.emit_event(session_event_0)
                yield session_event_0
                return
            raise RuntimeError(
                "CodingSession is already running; pass streaming_behavior to queue a message."
            )

        await self._flush_pending_message_writes(context=context)
        await self._commit_preview()
        await self._refresh_runtime_model_limits()
        await self._try_auto_compact(context=context, phase="auto_compact_before_prompt")
        # id() values can be reused once earlier message objects are freed.
        self._ended_message_ids.clear()
        self._persisted_message_ids.clear()
        events: AsyncIterator[AgentEvent] | None = None
        settled_event: AgentSettledEvent | None = None
        auto_name_attempted = False
        auto_name_task: asyncio.Task[None] | None = None
        overflow_message: AssistantMessage | None = None
        route_failure_message: AssistantMessage | None = None
        try:
            prompt_message: AgentMessage
            if custom_type is not None:
                prompt_message = CustomMessage(
                    custom_type=custom_type,
                    content=expanded_content,
                    display=True,
                    details=details,
                )
            else:
                prompt_message = UserMessage(content=expanded_content)
            events = self._harness.prompt_message(prompt_message)
            self._invalidate_context_usage_cache()
            async for event in events:
                auto_name_message: str | None = None
                if (
                    isinstance(event, MessageEndEvent)
                    and not auto_name_attempted
                    and isinstance(event.message, UserMessage)
                ):
                    auto_name_attempted = True
                    auto_name_message = event.message.text
                if isinstance(event, ToolExecutionEndEvent):
                    self._invalidate_context_usage_cache()
                if (
                    isinstance(event, MessageEndEvent)
                    and isinstance(event.message, AssistantMessage)
                    and event.message.stop_reason == "error"
                ):
                    self._last_diagnostic_log_path = self._diagnostic_logger.log_assistant_error(
                        context=context,
                        phase="agent_loop",
                        message=event.message,
                    )
                    if is_context_overflow_error(event.message):
                        overflow_message = event.message
                    elif self._should_auto_failover_huggingface_route(event.message):
                        route_failure_message = event.message
                if isinstance(event, AgentEndEvent):
                    yield SessionAgentEndEvent(
                        messages=event.messages,
                        will_retry=(
```

**源码：`src/tau_coding/session.py`（L3755–L3810 · 基于 message_end 事件的推送式实时落盘）**

```python
            self._persistence_unsubscribe = None
        # Command-only tests construct sessions with stub harnesses.
        subscribe = getattr(self._harness, "subscribe", None)
        if subscribe is not None:
            self._persistence_unsubscribe = subscribe(self._persist_on_message_end)

    # [中文注释] 【推送落盘】监听 message_end 事件即时将已完成消息追加到 JSONL，防中途崩溃丢数据
    async def _persist_on_message_end(self, event: AgentEvent) -> None:
        if isinstance(event, MessageEndEvent):
            self._ended_message_ids.add(id(event.message))
            await self._persist_message(event.message)

    async def _persist_message(self, message: AgentMessage) -> None:
        """Persist one completed message at the active branch tip, idempotently.

        Message lifecycle events are the durable-message boundary. A stable entry
        id lets a retry recognize an append that reached disk before raising.
        Only retries pay for a full-file read.
        """
        message_id = id(message)
        pending = self._pending_message_writes.get(message_id)
        is_retry = pending is not None
        if pending is None:
            entry = _session_entry_for_message(parent_id=self._last_parent_id, message=message)
            pending = _PendingMessageWrite(message=message, entry=entry)
            self._pending_message_writes[message_id] = pending

        durable_ids = (
            {entry.id for entry in await self._read_session_entries()} if is_retry else frozenset()
        )
        if pending.entry.id not in durable_ids:
            await self._append_session_entry(pending.entry)
        self._last_parent_id = pending.entry.id

        await self._refresh_persisted_state(leaf_id=self._last_parent_id)
        self._persisted_message_ids.add(message_id)
        self._pending_message_writes.pop(message_id, None)
        self._invalidate_context_usage_cache()

    async def _reconcile_run_persistence(
        self,
        events: AsyncIterator[AgentEvent] | None,
        *,
        context: AgentCallDiagnosticContext,
    ) -> None:
        """Close a run and retry failed persists still present in the transcript.

        Keyed on message identity, not counts: the loop emits an assistant's
        ``message_end`` before appending it to the transcript. A message whose
        persist and append both failed cannot be retried here; the repair at
        the next run start re-synthesizes and persists its tool result.
        """
        if events is not None:
            aclose = getattr(events, "aclose", None)
            if aclose is not None:
                with suppress(Exception):
                    await aclose()
```

### 8.4 实战示例：编程方式驱动 `CodingSession` 并验证断点重放

下面这段脚本完整演示了“第一次对话自动写盘 → 模拟进程重启 → 从同一个 `.jsonl` 文件无损恢复历史与活跃叶节点”的全过程：

```python
import asyncio
from pathlib import Path
from tau_agent.messages import AssistantMessage, TextContent
from tau_agent.session import JsonlSessionStorage
from tau_ai.events import AssistantDoneEvent, AssistantStartEvent, TextDeltaEvent, TextEndEvent, TextStartEvent
from tau_ai.fake import FakeProvider
from tau_coding.session import CodingSession, CodingSessionConfig

async def demo_coding_session():
    session_file = Path("/tmp/tau_phase8_demo.jsonl")
    session_file.unlink(missing_ok=True)

    m1 = AssistantMessage(content=[TextContent(text="已收到你的第一条消息。")], stop_reason="stop")
    provider = FakeProvider(responses=[[
        AssistantStartEvent(partial=AssistantMessage()),
        TextStartEvent(content_index=0, partial=AssistantMessage()),
        TextDeltaEvent(content_index=0, delta="已收到你的第一条消息。", partial=m1),
        TextEndEvent(content_index=0, content="已收到你的第一条消息。", partial=m1),
        AssistantDoneEvent(reason="stop", message=m1),
    ]])

    # 第一次启动并对话（自动触发推送式落盘）
    session = await CodingSession.load(CodingSessionConfig(
        provider=provider, model="fake-1", storage=JsonlSessionStorage(session_file), cwd=Path.cwd(),
    ))
    async for ev in session.prompt("你好 Tau！"):
        if ev.type == "message_end":
            print("完成消息:", ev.message.role, "->", ev.message.text)

    # 模拟进程重启后重新加载同一 JSONL 文件
    reloaded = await CodingSession.load(CodingSessionConfig(
        provider=FakeProvider(responses=[]), model="fake-1", storage=JsonlSessionStorage(session_file), cwd=Path.cwd(),
    ))
    print("重启恢复的消息条数:", len(reloaded.messages))  # 2 条（User + Assistant）
    print("当前活跃叶节点 ID:", reloaded.active_leaf_id)

asyncio.run(demo_coding_session())
```

至此，第二篇打通了“工具操作 + CLI 入口 + 树状记忆 + 会话中枢”的完整闭环。第三篇将深入提示词工程、技能系统、系统提示词装配与多前端渲染（Print / JSON / Textual TUI）。

## Phase 5 & 8 深入专题：文件并发互斥队列、Edit Diff 引擎与会话恢复自愈

> [!NOTE] **进阶选读提示**
> 本节揭秘 `tools.py` 与 `session.py` 最硬核的三套底层原语：按文件路径分桶的异步写锁、精确 Edit Diff 引擎、以及崩溃恢复时的持久化自愈逻辑。

### 5.7 深入 `tools.py` 内部：并发写队列与精确 Edit 校验引擎

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：什么是“按路径粒度的异步互斥队列”？**
> 如果只用一把全局大锁，改 `a.py` 和改 `b.py` 也要互相排队，太慢；如果完全不加锁，并发改同一个 `a.py` 会把文件写花。Tau 维护了一个 `dict[Path, anyio.Lock]`：对**同一个路径**的写/改操作自动排队，对**不同路径**的操作依然可以并发飞奔！

下面两段源码分别展示了：① 文件并发写队列与行/字节双向截断引擎；② `edit` 工具的文本规范化、唯一匹配校验、防区间重叠检查与 `difflib` Unified Diff 生成：

**源码：`src/tau_coding/tools.py`（L769–L960 · 参数截断诊断、文件并发写队列与截断裁剪引擎）**

```python
        shell_command_prefix=shell_command_prefix,
    ).to_agent_tool()


def _prefixed_shell_command(command: str, prefix: str | None) -> str:
    """Return a shell command with an opt-in setup prefix applied."""
    if prefix is None:
        return command
    return f"{prefix}\n{command}"


def format_size(bytes_count: int) -> str:
    if bytes_count < 1024:
        return f"{bytes_count}B"
    if bytes_count < 1024 * 1024:
        return f"{bytes_count / 1024:.1f}KB"
    return f"{bytes_count / (1024 * 1024):.1f}MB"


def append_status_block(text: str, status: str) -> str:
    """Append command status text after a blank line when output already exists."""
    return f"{text}\n\n{status}" if text else status


async def _communicate_with_cancellation(
    process: asyncio.subprocess.Process,
    *,
    timeout: float | None,
    signal: ToolCancellationToken | None,
) -> tuple[bytes, bytes | None, bool, bool]:
    communicate = asyncio.create_task(process.communicate())
    cancel_watch: asyncio.Task[None] | None = None
    try:
        wait_for: set[asyncio.Task[Any]] = {communicate}
        if signal is not None:
            cancel_watch = asyncio.create_task(_wait_for_cancel(signal))
            wait_for.add(cancel_watch)

        done, _pending = await asyncio.wait(
            wait_for,
            timeout=timeout,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if communicate in done:
            output_bytes, stderr = communicate.result()
            return output_bytes, stderr, False, False

        cancelled = cancel_watch is not None and cancel_watch in done
        _kill_process_tree(process)
        try:
            output_bytes, stderr = await communicate
        except asyncio.CancelledError:
            output_bytes = b""
            stderr_result: bytes | None = None
        else:
            stderr_result = stderr
        return output_bytes, stderr_result, not cancelled, cancelled
    except asyncio.CancelledError:
        _kill_process_tree(process)
        if not communicate.done():
            communicate.cancel()
        raise
    finally:
        if cancel_watch is not None:
            cancel_watch.cancel()


async def _wait_for_cancel(signal: ToolCancellationToken) -> None:
    while not signal.is_cancelled():
        await asyncio.sleep(0.05)


def truncate_head(
    content: str,
    *,
    max_lines: int = DEFAULT_MAX_OUTPUT_LINES,
    max_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
) -> TruncationResult:
    lines = _split_lines_for_counting(content)
    total_lines = len(lines)
    total_bytes = len(content.encode())
    if total_lines <= max_lines and total_bytes <= max_bytes:
        return _truncation_result(
            content, False, None, total_lines, total_bytes, total_lines, total_bytes
        )

    first_line_bytes = len(lines[0].encode()) if lines else 0
    if first_line_bytes > max_bytes:
        return _truncation_result(
            "", True, "bytes", total_lines, total_bytes, 0, 0, first_line=True
        )

    output_lines: list[str] = []
    output_bytes = 0
    truncated_by = "lines"
    for index, line in enumerate(lines[:max_lines]):
        line_bytes = len(line.encode()) + (1 if index > 0 else 0)
        if output_bytes + line_bytes > max_bytes:
            truncated_by = "bytes"
            break
        output_lines.append(line)
        output_bytes += line_bytes

    output = "\n".join(output_lines)
    return _truncation_result(
        output,
        True,
        truncated_by,
        total_lines,
        total_bytes,
        len(output_lines),
        len(output.encode()),
    )


def truncate_tail(
    content: str,
    *,
    max_lines: int = DEFAULT_MAX_OUTPUT_LINES,
    max_bytes: int = DEFAULT_MAX_OUTPUT_BYTES,
) -> TruncationResult:
    lines = _split_lines_for_counting(content)
    total_lines = len(lines)
    total_bytes = len(content.encode())
    if total_lines <= max_lines and total_bytes <= max_bytes:
        return _truncation_result(
            content, False, None, total_lines, total_bytes, total_lines, total_bytes
        )

    output_lines: list[str] = []
    output_bytes = 0
    truncated_by = "lines"
    last_line_partial = False
    for line in reversed(lines):
        line_bytes = len(line.encode()) + (1 if output_lines else 0)
        if len(output_lines) >= max_lines:
            truncated_by = "lines"
            break
        if output_bytes + line_bytes > max_bytes:
            truncated_by = "bytes"
            if not output_lines:
                clipped = _truncate_string_to_bytes_from_end(line, max_bytes)
                output_lines.insert(0, clipped)
                output_bytes = len(clipped.encode())
                last_line_partial = True
            break
        output_lines.insert(0, line)
        output_bytes += line_bytes

    output = "\n".join(output_lines)
    return _truncation_result(
        output,
        True,
        truncated_by,
        total_lines,
        total_bytes,
        len(output_lines),
        len(output.encode()),
        last_line_partial=last_line_partial,
    )


def detect_line_ending(content: str) -> str:
    crlf_index = content.find("\r\n")
    lf_index = content.find("\n")
    if lf_index == -1 or crlf_index == -1:
        return "\n"
    return "\r\n" if crlf_index < lf_index else "\n"


def normalize_to_lf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def restore_line_endings(text: str, ending: str) -> str:
    return text.replace("\n", "\r\n") if ending == "\r\n" else text


def apply_edits_to_normalized_content(
    normalized_content: str,
    edits: list[dict[str, str]],
    path: str,
) -> tuple[str, str]:
    normalized_edits = [
        {"oldText": normalize_to_lf(edit["oldText"]), "newText": normalize_to_lf(edit["newText"])}
        for edit in edits
    ]
    for index, edit in enumerate(normalized_edits):
        if not edit["oldText"]:
            raise ToolInputError(_empty_old_text_error(path, index, len(normalized_edits)))

    matches: list[tuple[int, int, str]] = []
```

**源码：`src/tau_coding/tools.py`（L961–L1145 · Edit 规范化、唯一匹配校验、原子应用与 Unified Diff 生成）**

```python
    for index, edit in enumerate(normalized_edits):
        old_text = edit["oldText"]
        occurrences = _count_occurrences(normalized_content, old_text)
        if occurrences == 0:
            raise ToolInputError(_not_found_error(path, index, len(normalized_edits)))
        if occurrences > 1:
            raise ToolInputError(_duplicate_error(path, index, len(normalized_edits), occurrences))
        start = normalized_content.index(old_text)
        matches.append((start, start + len(old_text), edit["newText"]))

    _validate_non_overlapping(matches)
    new_content = normalized_content
    for start, end, new_text in sorted(matches, reverse=True):
        new_content = f"{new_content[:start]}{new_text}{new_content[end:]}"
    if new_content == normalized_content:
        raise ToolInputError(_no_change_error(path, len(normalized_edits)))
    return normalized_content, new_content


def generate_diff_string(old: str, new: str) -> tuple[str, int | None]:
    old_lines = old.splitlines()
    new_lines = new.splitlines()
    diff = "\n".join(difflib.ndiff(old_lines, new_lines))
    first_changed_line: int | None = None
    new_line_number = 0
    for line in difflib.ndiff(old_lines, new_lines):
        if line.startswith("  "):
            new_line_number += 1
        elif line.startswith("+"):
            new_line_number += 1
            if first_changed_line is None:
                first_changed_line = new_line_number
        elif line.startswith("-") and first_changed_line is None:
            first_changed_line = max(new_line_number + 1, 1)
    return diff, first_changed_line


def generate_unified_patch(path: str, old: str, new: str) -> str:
    return "".join(
        difflib.unified_diff(
            old.splitlines(keepends=True),
            new.splitlines(keepends=True),
            fromfile=path,
            tofile=path,
        )
    )


def _truncation_result(
    content: str,
    truncated: bool,
    truncated_by: str | None,
    total_lines: int,
    total_bytes: int,
    output_lines: int,
    output_bytes: int,
    *,
    last_line_partial: bool = False,
    first_line: bool = False,
) -> TruncationResult:
    return TruncationResult(
        content=content,
        truncated=truncated,
        truncated_by=truncated_by,
        total_lines=total_lines,
        total_bytes=total_bytes,
        output_lines=output_lines,
        output_bytes=output_bytes,
        last_line_partial=last_line_partial,
        first_line_exceeds_limit=first_line,
        max_lines=DEFAULT_MAX_OUTPUT_LINES,
        max_bytes=DEFAULT_MAX_OUTPUT_BYTES,
    )


def _split_lines_for_counting(content: str) -> list[str]:
    if not content:
        return []
    lines = content.split("\n")
    if content.endswith("\n"):
        lines.pop()
    return lines


def _truncate_string_to_bytes_from_end(text: str, max_bytes: int) -> str:
    encoded = text.encode()
    if len(encoded) <= max_bytes:
        return text
    clipped = encoded[-max_bytes:]
    return clipped.decode(errors="ignore")


def _str_arg(arguments: Mapping[str, JSONValue], name: str) -> str:
    if name not in arguments:
        sent = ", ".join(f"`{key}`" for key in arguments) or "no arguments"
        raise ToolInputError(
            f"`{name}` is missing (the call sent {sent}); nothing was run. "
            f"Send the call again with `{name}`."
        )
    value = arguments[name]
    if not isinstance(value, str):
        raise ToolInputError(f"{name} must be a string")
    return value


def _path_arg(arguments: Mapping[str, JSONValue], name: str, *, cwd: Path) -> Path:
    value = _str_arg(arguments, name)
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = cwd / path
    return path


def _optional_int_arg(arguments: Mapping[str, JSONValue], name: str) -> int | None:
    value = arguments.get(name)
    if value is None:
        return None
    if not isinstance(value, int):
        raise ToolInputError(f"{name} must be an integer")
    return value


def _optional_float_arg(arguments: Mapping[str, JSONValue], name: str) -> float | None:
    value = arguments.get(name)
    if value is None:
        return None
    if not isinstance(value, int | float):
        raise ToolInputError(f"{name} must be a number")
    return float(value)


def _prepare_edit_arguments(arguments: Mapping[str, JSONValue]) -> Mapping[str, JSONValue]:
    prepared = dict(arguments)
    edits_value = prepared.get("edits")
    if isinstance(edits_value, str):
        try:
            parsed = json.loads(edits_value)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            prepared["edits"] = parsed

    old_text = prepared.get("oldText")
    new_text = prepared.get("newText")
    if isinstance(old_text, str) and isinstance(new_text, str):
        edits = prepared.get("edits")
        edit_list = edits if isinstance(edits, list) else []
        prepared["edits"] = [*edit_list, {"oldText": old_text, "newText": new_text}]
        prepared.pop("oldText", None)
        prepared.pop("newText", None)
    return prepared


def _edits_arg(arguments: Mapping[str, JSONValue]) -> list[dict[str, str]]:
    value = arguments.get("edits")
    if not isinstance(value, list) or not value:
        raise ToolInputError(
            "Edit tool input is invalid. edits must contain at least one replacement."
        )

    edits: list[dict[str, str]] = []
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            raise ToolInputError(f"edits[{index}] must be an object")
        old_text = item.get("oldText")
        new_text = item.get("newText")
        if not isinstance(old_text, str) or not isinstance(new_text, str):
            raise ToolInputError(
                f"edits[{index}].oldText and edits[{index}].newText must be strings"
            )
        edits.append({"oldText": old_text, "newText": new_text})
    return edits


def _validate_non_overlapping(spans: list[tuple[int, int, str]]) -> None:
    previous_end = -1
    for start, end, _new_text in sorted(spans):
        if start < previous_end:
            raise ToolInputError("Edits must not overlap")
        previous_end = end


def _count_occurrences(content: str, text: str) -> int:
    count = 0
    start = 0
```

### 8.5 深入 `session.py`：断点恢复时的中断工具历史自动修补落盘

还记得 Phase 3 的 `repair_tool_history()` 吗？它只在内存里给孤儿 `ToolCall` 补了一张中断回执单。但重启 `CodingSession` 时，如果只修补内存不写盘，下次重启还得再修一遍，而且树拓扑里依然缺少对应节点！下面这段 `_persist_active_tool_history_repairs()` 完美演示了如何把 Phase 3 的纯内存修复器与 Phase 7 的追加写会话树衔接起来——修补一条、落盘一条，永绝后患：

**源码：`src/tau_coding/session.py`（L3677–L3754 · 会话恢复时持久化中断工具调用修补记录）**

```python
    # [中文注释] 【恢复落盘】将重启时修补出的孤儿工具中断结果持久化到会话树
    async def _persist_active_tool_history_repairs(self) -> ToolHistoryRepair | None:
        """Stage or append one complete repair branch for malformed history."""
        plan = _tool_history_repair_plan(
            self._state.messages,
            context_entry_ids=self._state.context_entry_ids,
            entries=self._state.entries,
        )
        if plan is None:
            return None

        parent_id, suffix, repair = plan
        active_model = self._state.model
        active_thinking_level = self._state.thinking_level
        active_entries = self._state.entries
        parent_index = next(
            (index for index, entry in enumerate(active_entries) if entry.id == parent_id),
            -1,
        )
        custom_entries = [
            entry
            for entry in active_entries[parent_index + 1 :]
            if isinstance(entry, CustomEntry) and entry.namespace != "tau.session-history-repair"
        ]
        staged: list[SessionEntry] = [
            CustomEntry(
                parent_id=parent_id,
                namespace="tau.session-history-repair",
                data={"version": 1, **repair.diagnostic_data()},
            )
        ]
        parent_id = staged[-1].id
        for message in suffix:
            entry = _session_entry_for_message(parent_id=parent_id, message=message)
            staged.append(entry)
            parent_id = entry.id
        if active_model is not None:
            model_entry = ModelChangeEntry(
                parent_id=parent_id,
                model=active_model,
                provider=self.provider_name,
            )
            staged.append(model_entry)
            parent_id = model_entry.id
        thinking_entry = ThinkingLevelChangeEntry(
            parent_id=parent_id,
            thinking_level=active_thinking_level,
        )
        staged.append(thinking_entry)
        parent_id = thinking_entry.id
        for custom_entry in custom_entries:
            copied_entry = CustomEntry(
                parent_id=parent_id,
                namespace=custom_entry.namespace,
                data=custom_entry.data,
            )
            staged.append(copied_entry)
            parent_id = copied_entry.id
        if self._config.defer_authoritative_writes:
            self._prepared_entries.extend(staged)
            self._last_parent_id = parent_id
            replay_entries = [*self._state.entries, *staged]
            self._state = SessionState.from_entries(replay_entries, leaf_id=parent_id)
        else:
            await self._append_session_batch(staged)
            self._last_parent_id = parent_id
            await self._refresh_persisted_state(leaf_id=parent_id)
        self._harness.replace_messages(self._state.messages)
        self._invalidate_context_usage_cache()
        return repair

    def _attach_persistence_listener(self) -> None:
        """(Re-)attach push persistence to the current harness.

        Persistence subscribes to harness events rather than running in the
        event consumer, which the TUI tears down on interrupt.
        """
        if self._persistence_unsubscribe is not None:
            self._persistence_unsubscribe()
```


---

# 第三篇：技能系统、提示词装配与多前端渲染

> **PART 3 · SKILLS, SYSTEM PROMPT & FRONTEND RENDERING** — Phase 9 – Phase 12：Markdown 技能与模板引擎、确定性系统提示词装配、Print/JSON/Transcript 渲染器与 Textual TUI 适配器边界


## Phase 9：技能（Skills）与提示词模板（Prompt Templates）

> [!NOTE] **衔接第一篇：这一章插在 Phase 1–4 的哪个接口上？**
> Phase 4 的 `AgentHarnessConfig` 有一个 `system` 字符串，而 `prompt()` 接收用户输入的文本。Phase 9 与 Phase 10 正是用来**把零散的团队经验、项目规范和快捷指令，工程化地装配成高质量的 `system` 提示词与展开后的用户 `prompt`**！

### 9.1 设计动机：别把所有 SOP 全塞进系统提示词，要“按需翻书”！

很多团队用 AI 写代码时，喜欢把“怎么写单测、怎么发版、怎么查数据库、怎么写前端组件”总共 2 万字的文档一股脑全塞进 System Prompt。结果每次只问一句“帮我改个拼写错误”，也要白烧 2 万 Token，模型还会因为注意力分散而忘了重点。

Phase 9（遵循 `dev-notes/adr/0003-unify-skill-discovery-on-agent-skills-spec.md` 的 **Agent Skills 规范**）用**「图书馆目录卡片」**的思路优雅破局：平时只把极短的“书名 + 一句话简介（`<available_skills>`）”放进系统提示词；只有当任务真的匹配某个技能时，模型才自己用 Phase 5 的 `read` 工具去把对应的 `SKILL.md` 翻开细读，或者由用户敲 `/skill:<名称>` 显式一键展开！

| 资源类型 | 目录布局 | 生活类比 | 调用与生效方式 |
| :--- | :--- | :--- | :--- |
| **Skill（技能）** | `skills/<name>/SKILL.md` 或 `skills/<name>.md` | 书架上的专业操作手册 | 1. 极简目录自动进系统提示词，模型按需 `read`；2. 用户输入 `/skill:<name>` 立即展开全文 |
| **Prompt Template（提示词模板）** | `prompts/<name>.md` | 带填空槽的常用快捷表单 | 用户输入 `/<name> arg1 arg2` 触发参数替换，生成完整提问发给模型 |

> [!TIP] **🐍 Python / 工程加油站：Python / 安全加油站：为什么故意不引入 PyYAML 来解析 Frontmatter？**
> Markdown 文件顶部的 `--- ... ---`（Frontmatter）其实只需要极简的 `key: value`（如 `description: ...`）。完整 YAML 解析器不仅增加第三方依赖，而且历史上的 `yaml.load` 曾频繁爆出任意代码执行安全漏洞。Tau 用不到 30 行纯 Python 字符串解析搞定 Frontmatter，既零依赖又 100% 安全！

### 9.2 核心源码全量精讲：`src/tau_coding/skills.py`

读下面两段 `skills.py` 源码时，重点关注 **3 个核心设计点**：
1. **目录与单文件双形态兼容**：既支持简单技能放成单个 `skills/review.md`，也支持带附带脚本/参考文档的复杂技能放成文件夹 `skills/review/SKILL.md`。
2. **`build_skill_index()` 生成的 XML 目录**：为什么用 `<available_skills><skill>...</skill></available_skills>`？因为现代大模型对 XML 标签边界的遵循度极高，不容易和正文指令混在一起。
3. **`format_skill_invocation()` 的相对路径锚点**：自动附带一句 `References are relative to <目录>`，让技能包里的辅助文档和脚本能被模型精准定位！

**源码：`src/tau_coding/skills.py`（L1–L160 · Skill 数据结构、加载与 /skill: 展开和索引构造）**

```python
"""Markdown skill loading and expansion."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from tau_coding.resources import (
    ResourceDiagnostic,
    ResourceError,
    TauResourcePaths,
    derive_description,
    parse_markdown_resource,
)


@dataclass(frozen=True, slots=True)
# [中文注释] 【技能模型】封装 Markdown 技能的名称、描述、正文与文件位置
class Skill:
    """A markdown skill resource."""

    name: str
    path: Path
    content: str
    description: str | None = None
    disable_model_invocation: bool = False


def is_skill_candidate(path: Path) -> bool:
    """Return whether an entry is a loader-eligible ``*/SKILL.md`` candidate."""
    return path.name == "SKILL.md" and (path.is_file() or path.is_symlink())


@dataclass(frozen=True, slots=True)
class SkillInvocation:
    """Parsed expanded skill invocation message."""

    name: str
    location: str
    content: str
    additional_instructions: str | None = None


def load_skills(paths: TauResourcePaths | None = None) -> list[Skill]:
    """Load markdown skills from Tau and `.agents` resource directories.

    Resource directories are loaded in increasing precedence order, so project
    resources override user resources with the same skill name. Duplicate names
    within the same directory remain invalid.
    """
    resource_paths = paths or TauResourcePaths()
    skills_by_name: dict[str, Skill] = {}

    for skills_dir in resource_paths.skills_dirs:
        for skill in _load_skills_from_dir(skills_dir):
            skills_by_name[skill.name] = skill

    return sorted(skills_by_name.values(), key=lambda skill: skill.name)


# [中文注释] 【容错加载】按四级优先级扫描技能目录，覆盖与重名转为诊断记录不中断启动
def load_skills_with_diagnostics(
    paths: TauResourcePaths | None = None,
) -> tuple[list[Skill], list[ResourceDiagnostic]]:
    """Load skills and return non-fatal discovery diagnostics.

    Resource directories are loaded in increasing precedence order. Higher
    precedence resources replace lower precedence resources with the same name,
    and that replacement is reported as a diagnostic.
    """
    resource_paths = paths or TauResourcePaths()
    skills_by_name: dict[str, Skill] = {}
    diagnostics: list[ResourceDiagnostic] = []

    for skills_dir in resource_paths.skills_dirs:
        skills, directory_diagnostics = _load_skills_from_dir_with_diagnostics(skills_dir)
        diagnostics.extend(directory_diagnostics)
        for skill in skills:
            previous = skills_by_name.get(skill.name)
            if previous is not None:
                diagnostics.append(
                    ResourceDiagnostic(
                        kind="skill",
                        name=skill.name,
                        path=skill.path,
                        message=f"overrides lower-precedence resource at {previous.path}",
                    )
                )
            skills_by_name[skill.name] = skill

    return sorted(skills_by_name.values(), key=lambda skill: skill.name), diagnostics


# [中文注释] 【技能展开】识别 /skill:<name> 前缀，将技能正文包入自包含 <skill> XML 块
def expand_skill_command(text: str, skills: Sequence[Skill]) -> str | None:
    """Expand `/skill:name` prompt text, or return None for non-skill text."""
    stripped = text.strip()
    if not stripped.startswith("/skill:"):
        return None

    command_and_request = stripped.split(maxsplit=1)
    command = command_and_request[0]
    request = command_and_request[1] if len(command_and_request) > 1 else None
    name = command.removeprefix("/skill:").strip()
    if not name:
        raise ResourceError("Skill command must include a skill name")

    skill_by_name = {skill.name: skill for skill in skills}
    skill = skill_by_name.get(name)
    if skill is None:
        raise ResourceError(f"Unknown skill: {name}")

    additional_instructions = request.strip() if request is not None else None
    return format_skill_invocation(skill, additional_instructions)


def format_skill_invocation(
    skill: Skill,
    additional_instructions: str | None = None,
) -> str:
    """Format a full skill invocation prompt."""
    skill_block = (
        f'<skill name="{skill.name}" location="{skill.path}">\n'
        f"References are relative to {skill.path.parent}.\n\n"
        f"{skill.content.strip()}\n"
        "</skill>"
    )
    if additional_instructions and additional_instructions.strip():
        return f"{skill_block}\n\n{additional_instructions.strip()}"
    return skill_block


def parse_skill_invocation(text: str) -> SkillInvocation | None:
    """Parse Tau's expanded skill invocation message format."""
    match = re.match(
        r'^<skill name="([^"]+)" location="([^"]+)">\n([\s\S]*?)\n</skill>(?:\n\n([\s\S]+))?$',
        text,
    )
    if match is None:
        return None
    name, location, content, additional_instructions = match.groups()
    return SkillInvocation(
        name=name,
        location=location,
        content=content,
        additional_instructions=additional_instructions,
    )


# [中文注释] 【索引生成】生成 <available_skills> XML 索引注入系统提示词，引导模型按需 read
def build_skill_index(skills: Sequence[Skill]) -> str:
    """Build a concise index of available skills for future system prompt assembly."""
    visible_skills = [skill for skill in skills if not skill.disable_model_invocation]
    if not visible_skills:
        return "Available skills: none"
    lines = ["Available skills:"]
    for skill in sorted(visible_skills, key=lambda item: item.name):
        description = skill.description or "No description"
        lines.append(f"- {skill.name}: {description}")
    return "\n".join(lines)


```

**源码：`src/tau_coding/skills.py`（L161–L255 · 目录扫描、Frontmatter 解析与重名冲突处理）**

```python
def _load_skills_from_dir(skills_dir: Path) -> list[Skill]:
    skills, diagnostics = _load_skills_from_dir_with_diagnostics(skills_dir)
    for diagnostic in diagnostics:
        # Bare-.md migration hints are informational — the file is skipped,
        # but that is not an error. Only fatal problems raise here; the full
        # diagnostic stream is available through ``load_skills_with_diagnostics``.
        if diagnostic.severity == "info":
            continue
        raise ResourceError(diagnostic.message)
    return skills


def _load_skills_from_dir_with_diagnostics(
    skills_dir: Path,
) -> tuple[list[Skill], list[ResourceDiagnostic]]:
    if not skills_dir.exists() or not skills_dir.is_dir():
        return [], []

    # Tau follows the Agent Skills spec everywhere: a skill is a directory
    # containing a ``SKILL.md`` file. Bare ``*.md`` files at the root of a
    # skills directory are not skills and are surfaced as a diagnostic that
    # tells the user how to migrate. This intentionally diverges from Pi,
    # which keeps a permissive "any .md is a skill" path in its own
    # ``.pi/skills/`` and ``~/.pi/agent/skills/`` folders purely for
    # backward compatibility. See ADR 0003.
    skills: list[Skill] = []
    diagnostics: list[ResourceDiagnostic] = []
    seen: set[str] = set()
    for path in sorted(skills_dir.iterdir(), key=lambda item: item.name):
        skill_path: Path | None = None
        name = path.stem
        if path.is_dir():
            skill_path = path / "SKILL.md"
            name = path.name
            if not skill_path.exists():
                continue
        elif path.is_file() and path.suffix.lower() == ".md":
            if path.name.upper() == "AGENTS.MD":
                continue
            diagnostics.append(
                ResourceDiagnostic(
                    kind="skill",
                    name=path.stem,
                    path=path,
                    message=(
                        "bare .md files are no longer treated as skills; "
                        f"move it to {(path.parent / path.stem / 'SKILL.md')}"
                    ),
                    severity="info",
                )
            )
            continue
        else:
            continue

        if name in seen:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="skill",
                    name=name,
                    path=skill_path,
                    message=f"Duplicate skill name ignored in {skills_dir}",
                )
            )
            continue
        seen.add(name)
        try:
            skills.append(_load_skill(name, skill_path))
        except (OSError, UnicodeDecodeError) as exc:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="skill",
                    name=name,
                    path=skill_path,
                    message=f"could not read skill: {exc}",
                    severity="error",
                )
            )
    return skills, diagnostics


def _load_skill(name: str, path: Path) -> Skill:
    raw = path.read_text(encoding="utf-8")
    metadata, content = parse_markdown_resource(raw)
    description = metadata.get("description") or derive_description(content)
    disable_model_invocation = (
        metadata.get("disable-model-invocation", "").strip().lower() == "true"
    )
    return Skill(
        name=name,
        path=path,
        content=content,
        description=description,
        disable_model_invocation=disable_model_invocation,
    )
```

#### 细看技能展开的“双层视图”巧思：`format_skill_invocation`

当用户输入 `/skill:python-testing 给 parser.py 补单测` 时，Tau **不会**把它当作一个终止回合的本地斜杠命令，而是展开成一段自包含的 XML 块发给模型：

```xml
<skill name="python-testing" location="/repo/.agents/skills/python-testing/SKILL.md">
References are relative to /repo/.agents/skills/python-testing.

# Python Testing
Run `uv run pytest -q` ...
</skill>

给 parser.py 补单测
```

奇妙的地方在于：模型收到的是**100% 完整无损的技能全文**，但如果你在 TUI 屏幕上原样把这 200 行 XML 打印出来，界面会乱成一团。于是在 TUI 层，Tau 通过 `parse_skill_invocation()` 把这段 XML 视觉折叠成清爽的一行 `Using skill: python-testing`——真正做到**模型看全量、人类看清爽**！

### 9.3 核心源码精讲：`src/tau_coding/prompt_templates.py`

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：`shlex` 风格引号解析解决了什么问题？**
> 如果用户写了一个 `/fix` 模板，调用时输入 `/fix "login page" 500`。如果傻傻地用 `str.split(" ")` 按空格切分，会把 `"login page"` 切碎成两个参数！`prompt_templates.py` 专门写了引号感知的分词器，既能正确把带引号的短语识别成 `$1`，又能支持 `$@` / `$ARGUMENTS` 拿全部剩余文本以及 `{{ var }}` 命名变量替换。

**源码：`src/tau_coding/prompt_templates.py`（L1–L197 · PromptTemplate 加载、参数解析与模板展开）**

```python
"""Markdown prompt template loading and rendering."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from tau_coding.resources import (
    ResourceDiagnostic,
    ResourceError,
    TauResourcePaths,
    derive_description,
    parse_markdown_resource,
)

_TEMPLATE_VARIABLE_RE = re.compile(r"{{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*}}")
_PROMPT_ARGUMENT_RE = re.compile(
    r"\$\{(\d+|ARGUMENTS|@):-([^}]*)\}|\$\{@:(\d+)(?::(\d+))?\}|\$(ARGUMENTS|@|\d+)"
)
_ARGUMENT_TEMPLATE_VARIABLES = {"arguments", "args"}
_RESERVED_TEMPLATE_NAMES = frozenset({"prompts", "skills", "tools", "reload"})


def is_prompt_template_candidate(path: Path) -> bool:
    """Return whether a directory entry is eligible for prompt loading."""
    return path.suffix.lower() == ".md" and path.stem.casefold() not in _RESERVED_TEMPLATE_NAMES


@dataclass(frozen=True, slots=True)
# [中文注释] 【模板模型】封装可带位置参数($1/$@)或命名变量的提示词模板
class PromptTemplate:
    """A markdown prompt template resource."""

    name: str
    path: Path
    content: str
    description: str | None = None


def load_prompt_templates(paths: TauResourcePaths | None = None) -> list[PromptTemplate]:
    """Load markdown prompt templates from Tau and `.agents` resource directories."""
    resource_paths = paths or TauResourcePaths()
    templates_by_name: dict[str, PromptTemplate] = {}
    for prompts_dir in resource_paths.prompts_dirs:
        for template in _load_prompt_templates_from_dir(prompts_dir):
            templates_by_name[template.name] = template
    return sorted(templates_by_name.values(), key=lambda template: template.name)


def load_prompt_templates_with_diagnostics(
    paths: TauResourcePaths | None = None,
) -> tuple[list[PromptTemplate], list[ResourceDiagnostic]]:
    """Load prompt templates and return non-fatal discovery diagnostics."""
    resource_paths = paths or TauResourcePaths()
    templates_by_name: dict[str, PromptTemplate] = {}
    diagnostics: list[ResourceDiagnostic] = []
    for prompts_dir in resource_paths.prompts_dirs:
        templates, directory_diagnostics = _load_prompt_templates_from_dir_with_diagnostics(
            prompts_dir
        )
        diagnostics.extend(directory_diagnostics)
        for template in templates:
            previous = templates_by_name.get(template.name)
            if previous is not None:
                diagnostics.append(
                    ResourceDiagnostic(
                        kind="prompt",
                        name=template.name,
                        path=template.path,
                        message=f"overrides lower-precedence resource at {previous.path}",
                    )
                )
            templates_by_name[template.name] = template
    return sorted(templates_by_name.values(), key=lambda template: template.name), diagnostics


# [中文注释] 【参数解析】支持引号包裹含空格参数的命令行风格参数切分器
def parse_prompt_template_arguments(text: str) -> list[str]:
    """Parse prompt invocation arguments using Pi's simple quote rules."""
    arguments: list[str] = []
    current: list[str] = []
    quote: str | None = None

    for character in text:
        if quote is not None:
            if character == quote:
                quote = None
            else:
                current.append(character)
        elif character in {"'", '"'}:
            quote = character
        elif character.isspace():
            if current:
                arguments.append("".join(current))
                current = []
        else:
            current.append(character)

    if current:
        arguments.append("".join(current))
    return arguments


def substitute_prompt_template_args(content: str, arguments: Sequence[str]) -> str:
    """Substitute Pi-compatible positional and aggregate prompt arguments."""
    all_arguments = " ".join(arguments)

    def replace(match: re.Match[str]) -> str:
        default_target = match.group(1)
        if default_target is not None:
            default_value = match.group(2) or ""
            if default_target in {"@", "ARGUMENTS"}:
                value = all_arguments
            else:
                index = int(default_target) - 1
                value = arguments[index] if 0 <= index < len(arguments) else ""
            return value or default_value

        slice_start = match.group(3)
        if slice_start is not None:
            start = max(int(slice_start) - 1, 0)
            slice_length = match.group(4)
            if slice_length is None:
                return " ".join(arguments[start:])
            return " ".join(arguments[start : start + int(slice_length)])

        simple = match.group(5) or ""
        if simple in {"@", "ARGUMENTS"}:
            return all_arguments
        index = int(simple) - 1
        return arguments[index] if 0 <= index < len(arguments) else ""

    return _PROMPT_ARGUMENT_RE.sub(replace, content)


def render_prompt_template(
    template: PromptTemplate,
    variables: Mapping[str, str],
    *,
    missing: str | None = None,
) -> str:
    """Render a prompt template using `{{ variable }}` placeholders.

    By default, missing variables raise `ResourceError`. Callers that treat
    templates as user-facing shortcuts can pass `missing` to render absent
    variables as a fallback string instead.
    """

    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        value = variables.get(name)
        if value is None:
            if missing is None:
                raise ResourceError(f"Missing prompt template variable: {name}")
            return missing
        return value

    return _TEMPLATE_VARIABLE_RE.sub(replace, template.content)


# [中文注释] 【模板展开】将 /<template> 输入替换为最终发给模型的完整提示词
def expand_prompt_template_command(
    text: str,
    templates: Sequence[PromptTemplate],
) -> str | None:
    """Expand `/name [arguments]` text with a loaded prompt template.

    Template names are matched by markdown filename stem. Invocation arguments use
    Pi-compatible `$1`, `$2`, `$@`, and `$ARGUMENTS` placeholders, including default
    values and simple slices. Legacy `{{ arguments }}` and `{{ args }}` placeholders
    remain supported. If a template has no argument placeholder, arguments are
    appended after a blank line.
    """
    stripped = text.strip()
    if not stripped.startswith("/") or stripped.startswith("//") or stripped.startswith("/skill:"):
        return None

    name, args = _parse_prompt_template_command(stripped)
    if not name:
        return None

    template = _find_prompt_template(name, templates)
    if template is None:
        return None

    arguments = parse_prompt_template_arguments(args)
    argument_text = " ".join(arguments)
    rendered = substitute_prompt_template_args(template.content, arguments)
    rendered = render_prompt_template(
        PromptTemplate(template.name, template.path, rendered, template.description),
        {"arguments": argument_text, "args": argument_text},
        missing="",
    )
    if arguments and not _template_references_arguments(template.content):
        return f"{rendered.rstrip()}\n\n{args}"
    return rendered


```

### 9.4 实战示例：编写一个项目级技能并验证展开

```python
from pathlib import Path
from tau_coding.resources import TauResourcePaths
from tau_coding.skills import build_skill_index, expand_skill_command, load_skills

# 1. 在临时目录创建一个极简代码审查技能
root = Path("/tmp/tau_skill_demo")
skill_dir = root / "skills" / "code-review"
skill_dir.mkdir(parents=True, exist_ok=True)
(skill_dir / "SKILL.md").write_text(
    "---\ndescription: 对变更做严格代码审查。\n---\n\n# 审查清单\n1. 检查边界条件\n2. 检查异常处理\n",
    encoding="utf-8",
)

# 2. 自动发现并生成给系统提示词用的极简目录索引
skills = load_skills(TauResourcePaths(root=root))
print("系统提示词索引:\n", build_skill_index(skills))

# 3. 模拟用户敲 /skill:code-review，观察自动展开的 XML 块
expanded = expand_skill_command("/skill:code-review 请审查 src/tau_agent/loop.py", skills)
print("\n展开后的 Prompt:\n", expanded)
```

## Phase 10：系统提示词装配器（System Prompt Assembly）

### 10.1 设计动机：单一权威来源 + 确定性顺序（有利于 Prompt Caching！）

很多初学者容易忽略一个隐藏的省钱秘诀：**系统提示词的拼装顺序必须 100% 确定（Deterministic）！** 为什么？还记得 Phase 2 讲过的 Anthropic/OpenAI Prompt Caching 吗？只要系统提示词前面几个字节因为字典乱序变了一下，整段几万 Token 的前缀缓存就会瞬间全部失效！

Phase 10 在 `src/tau_coding/system_prompt.py` 建立了全项目的**唯一权威装配器**，CLI、TUI、RPC 三端共用同一套确定性流水线，严格按以下 6 层从稳定到动态依次拼装：

1. **基础身份 + 工具清单 + 工具指南**（从 Phase 5 的 `ToolDefinition` 自动收集；若用户提供自定义 `SYSTEM.md`，则整体替换此层）；
2. **渐进式自文档指引（Progressive Disclosure）**：只放一张极短的“Tau 自身文档目录”，模型平时不读，只有用户问“Tau 怎么写扩展”时才用 `read` 去翻；
3. **追加系统提示词（`APPEND_SYSTEM.md`）** 与 **扩展注入区块（`extra_sections`）**；
4. **项目上下文文件（`AGENTS.md`）**：按全局到子目录的固定顺序拼接；
5. **可用技能索引（`<available_skills>`）**：注意一个贴心守卫——**只有当 `read` 工具启用时才注入技能目录**！如果用户禁用了 `read` 工具，你告诉模型“去读某个文件”只会逼着它报错；
6. **运行环境锚点**：当前日期与工作目录 `cwd`（放最末尾，防止日期变化破坏前面大片 Prompt Cache！）。

### 10.2 核心源码精讲：`src/tau_coding/system_prompt.py`

读下面源码时，重点体会 `build_system_prompt_inspection()` 的设计巧思：它没有只返回一个冷冰冰的 `str`，而是返回结构化的 `SystemPromptInspection` 对象——清楚记下每一块内容来自哪个文件、属于哪个来源。这让 Phase 25 的 `/system` 诊断命令能直接向用户透明展示“最终发给大模型的完整系统提示词是怎么拼出来的”。

**源码：`src/tau_coding/system_prompt.py`（L22–L188 · SystemPromptInspection 与确定性系统提示词装配引擎）**

```python
class ProjectContextFile:
    """A project instruction file included in the system prompt."""

    path: str
    content: str


@dataclass(frozen=True, slots=True)
class PromptSection:
    """A free-form section appended to the system prompt."""

    title: str | None
    body: str
    source: str | None = None


@dataclass(frozen=True, slots=True)
class SystemPromptSource:
    """One contiguous, attributed section of an effective system prompt."""

    kind: PromptSourceKind
    label: str
    source: str
    content: str


@dataclass(frozen=True, slots=True)
class SystemPromptInspection:
    """An effective system prompt paired with its ordered provenance."""

    text: str
    sources: tuple[SystemPromptSource, ...]


@dataclass(frozen=True, slots=True)
# [中文注释] 【装配参数】集中接收工具、自定义/追加提示词、项目上下文、技能与扩展区块
class BuildSystemPromptOptions:
    """Options used to build Tau's system prompt."""

    cwd: Path
    tools: Sequence[AgentTool] = ()
    skills: Sequence[Skill] = ()
    custom_prompt: str | None = None
    append_system_prompt: str | None = None
    context_files: Sequence[ProjectContextFile] = ()
    current_date: date | None = None
    extra_guidelines: Sequence[str] = field(default_factory=tuple)
    append_sections: Sequence[PromptSection] = field(default_factory=tuple)
    extra_sections: Sequence[PromptSection] = field(default_factory=tuple)
    custom_prompt_source: str | None = None


def build_system_prompt(options: BuildSystemPromptOptions) -> str:
    """Build a deterministic Pi-style system prompt for Tau."""
    return build_system_prompt_inspection(options).text


# [中文注释] 【核心引擎】确定性拼装完整系统提示词，并返回可供 /system 审查的来源明细
def build_system_prompt_inspection(options: BuildSystemPromptOptions) -> SystemPromptInspection:
    """Build Tau's system prompt and attribute every contiguous section."""
    current_date = options.current_date or date.today()
    cwd = _format_path(options.cwd)
    sources: list[SystemPromptSource] = []

    if options.custom_prompt is not None:
        sources.append(
            SystemPromptSource(
                kind="system",
                label="System prompt override",
                source=options.custom_prompt_source or "runtime configuration",
                content=options.custom_prompt,
            )
        )
    else:
        sources.append(
            SystemPromptSource(
                kind="default",
                label="Tau default prompt",
                source="tau_coding.system_prompt",
                content=(
                    "You are an expert coding assistant operating inside Tau, a coding agent "
                    "harness. You help users by reading files, executing commands, editing code, "
                    "and writing new files."
                    f"\n\nAvailable tools:\n{format_available_tools(options.tools)}"
                    "\n\nIn addition to the tools above, you may have access to other custom tools "
                    "depending on the project."
                    f"\n\nGuidelines:\n{format_guidelines(options.tools, options.extra_guidelines)}"
                    f"\n\n{format_tau_documentation()}"
                ),
            )
        )

    append_sections = list(options.append_sections)
    if options.append_system_prompt:
        append_sections.insert(
            0,
            PromptSection(
                title=None,
                body=options.append_system_prompt,
                source="runtime append configuration",
            ),
        )

    def add_sections(sections: Sequence[PromptSection], kind: PromptSourceKind) -> None:
        for section in sections:
            sources.append(
                SystemPromptSource(
                    kind=kind,
                    label=section.title or "Appended system prompt",
                    source=section.source or "runtime configuration",
                    content=f"\n\n{format_prompt_section(section)}",
                )
            )

    add_sections(append_sections, "append")
    add_sections(options.extra_sections, "extension")

    sources.extend(_project_context_sources(options.context_files))
    if _has_tool(options.tools, "read"):
        sources.extend(_skill_sources(options.skills))
    sources.extend(
        (
            SystemPromptSource(
                kind="runtime",
                label="Current date",
                source="Tau runtime",
                content=f"\nCurrent date: {current_date.isoformat()}",
            ),
            SystemPromptSource(
                kind="runtime",
                label="Working directory",
                source=cwd,
                content=f"\nCurrent working directory: {cwd}",
            ),
        )
    )
    text = "".join(source.content for source in sources)
    return SystemPromptInspection(
        text=text, sources=tuple(source for source in sources if source.content)
    )


def format_system_prompt_inspection(inspection: SystemPromptInspection) -> str:
    """Render a Markdown source map for the local ``/system`` command."""
    sections: list[str] = []
    for index, source in enumerate(inspection.sources, start=1):
        origin = "".join(
            " " if ord(character) < 32 or ord(character) == 127 else character
            for character in source.source
        ).strip()
        delimiter = "`"
        while delimiter in origin:
            delimiter += "`"
        content = source.content.lstrip("\n")
        sections.append(
            f"#### {index:02d} · {source.label}\n\n"
            f"**Source:** {delimiter}{origin}{delimiter}\n\n"
            f"{content}"
        )
    return "\n\n---\n\n".join(sections)


def format_prompt_section(section: PromptSection) -> str:
    """Render one optional-title free-form prompt section."""
    if section.title is None:
        return section.body
    return f"## {section.title}\n\n{section.body}"


```

## Phase 11：Print 与事件渲染模式（Rendering Boundary）

> [!NOTE] **衔接第一篇：还记得第一篇里我们用 `async for ev in harness.prompt(...)` 打印输出吗？**
> Phase 11 就是把那段 `if ev.type == ...` 的打印逻辑，正式抽象成一个极其干净的插件协议 `EventRenderer`！

### 11.1 设计动机：把“输出格式”做成可插拔的耳机

把 `CodingSession` 想象成一台音乐播放器，它只管源源不断输出 `AgentEvent` 音频信号；而 Phase 11 的 `EventRenderer` 协议（仅有 `handle_event(event)` 和 `finish()` 两个方法）就是不同用途的“耳机”：

| 模式 (`--output`) | 实现类 | `stdout` 写什么 | `stderr` 写什么 | 最佳适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| `text`（默认） | `FinalTextRenderer` | 仅在最后输出最终答案 | 无 | Shell 管道赋值：`ans=$(tau -p "...")` |
| `json` | `JsonEventRenderer` | 每条 `AgentEvent` 一行 JSONL | 无 | 自动化脚本、监控采集、程序解析 |
| `transcript` | `TranscriptRenderer` | 助手文本实时流式打字机 | Rich 渲染的工具进度、结果与报错 | 人类在终端直接观察完整推理过程 |

> [!TIP] **🐍 Python / 工程加油站：Python / Unix 工程加油站：为什么 `TranscriptRenderer` 把文本写 `stdout`、工具日志写 `stderr`？**
> 这是经典的 Unix 管道哲学！把人类看的“过程状态（工具调用、进度条、警告）”全丢到 `stderr`，把纯净的“模型正文结果”留在 `stdout`。这样即使你在终端里执行 `tau -p "生成 README" > README.md`，重定向进文件里的依然是干干净净的正文，而你同时还能在屏幕上实时看到工具执行进度！

### 11.2 核心源码全量精讲：`src/tau_coding/rendering/`

下面 4 个文件加起来不到 200 行，是学习“接口隔离与单一职责原则”的绝佳教科书范本：

**源码：`src/tau_coding/rendering/base.py`（L1–L27 · PrintOutputMode 与 EventRenderer 协议）**

```python
"""Shared event-rendering primitives for Tau coding modes."""

from __future__ import annotations

from enum import StrEnum
from typing import Protocol

from tau_coding.events import CodingSessionEvent


class PrintOutputMode(StrEnum):
    """Output modes supported by non-interactive print mode."""

    text = "text"
    json = "json"
    transcript = "transcript"
    rpc = "rpc"


# [中文注释] 【渲染协议】非交互式前端统一接口，仅需实现 render(event) 与 finish()
class EventRenderer(Protocol):
    """Consumes agent events and renders them for a frontend or output mode."""

    def render(self, event: CodingSessionEvent) -> None:
        """Render one event."""

    def finish(self) -> bool:
        """Finish rendering and return whether the run succeeded."""
```

**源码：`src/tau_coding/rendering/plain.py`（L1–L38 · FinalTextRenderer——仅输出最终回答）**

```python
"""Pi-style final text renderer for print mode."""

import typer

from tau_agent.events import MessageEndEvent
from tau_agent.messages import AssistantMessage
from tau_coding.events import AutoRetryEndEvent, CodingSessionEvent


# [中文注释] 【纯文本模式】静默消费事件流，仅在结束时将最终助手文本输出到 stdout
class FinalTextRenderer:
    def __init__(self) -> None:
        self._last_assistant_text = ""
        self._failed = False
        self._error_messages: list[str] = []

    def render(self, event: CodingSessionEvent) -> None:
        if isinstance(event, AutoRetryEndEvent) and event.success:
            self._failed = False
            self._error_messages.clear()
            return
        if not isinstance(event, MessageEndEvent) or not isinstance(
            event.message, AssistantMessage
        ):
            return
        self._last_assistant_text = event.message.text
        if event.message.stop_reason in {"error", "aborted"}:
            self._failed = event.message.stop_reason == "error"
            if event.message.error_message:
                self._error_messages.append(event.message.error_message)

    def finish(self) -> bool:
        if self._failed:
            for message in self._error_messages:
                typer.echo(f"Error: {message}", err=True)
            return False
        if self._last_assistant_text:
            typer.echo(self._last_assistant_text)
        return True
```

**源码：`src/tau_coding/rendering/json.py`（L1–L26 · JsonEventRenderer——每行一个 JSON 事件）**

```python
"""Pi-compatible JSON event stream renderer."""

import typer

from tau_agent.events import MessageEndEvent
from tau_agent.messages import AssistantMessage
from tau_coding.events import AutoRetryEndEvent, CodingSessionEvent


# [中文注释] 【JSONL 模式】将每个 AgentEvent 实时序列化为单行 JSON 供脚本管道消费
class JsonEventRenderer:
    def __init__(self) -> None:
        self._failed = False

    def render(self, event: CodingSessionEvent) -> None:
        if isinstance(event, AutoRetryEndEvent) and event.success:
            self._failed = False
        if (
            isinstance(event, MessageEndEvent)
            and isinstance(event.message, AssistantMessage)
            and event.message.stop_reason == "error"
        ):
            self._failed = True
        typer.echo(event.model_dump_json(by_alias=True, exclude_none=True))

    def finish(self) -> bool:
        return not self._failed
```

**源码：`src/tau_coding/rendering/transcript.py`（L1–L106 · TranscriptRenderer——stdout 文本流与 stderr Rich 工具面板分离）**

```python
"""Human-readable Pi-compatible streaming transcript renderer."""

from pathlib import Path

import typer
from rich.console import Console
from rich.text import Text

from tau_agent.events import (
    AgentEndEvent,
    MessageEndEvent,
    MessageUpdateEvent,
    ToolExecutionEndEvent,
    ToolExecutionStartEvent,
    ToolExecutionUpdateEvent,
)
from tau_agent.messages import AssistantMessage, CustomMessage, ToolCall
from tau_ai.events import TextDeltaEvent
from tau_coding.events import AutoRetryEndEvent, AutoRetryStartEvent, CodingSessionEvent
from tau_coding.extensions.api import CustomMessageMarkup
from tau_coding.tui.state import format_tool_call_block


# [中文注释] 【转录模式】助手文本流式写 stdout，工具活动与错误用 Rich 渲染到 stderr
class TranscriptRenderer:
    def __init__(
        self,
        *,
        custom_message_renderer: CustomMessageMarkup | None = None,
        cwd: Path | None = None,
        **_: object,
    ) -> None:
        self._assistant_started = False
        self._assistant_ended = False
        self._failed = False
        self._cwd = cwd
        self._console = Console(stderr=True, highlight=False)
        self._custom_message_renderer = custom_message_renderer

    def render(self, event: CodingSessionEvent) -> None:
        if isinstance(event, MessageUpdateEvent):
            nested = event.assistant_message_event
            if isinstance(nested, TextDeltaEvent):
                self._assistant_started = True
                typer.echo(nested.delta, nl=False)
            return
        if isinstance(event, ToolExecutionStartEvent):
            self._newline()
            call = ToolCall(id=event.tool_call_id, name=event.tool_name, arguments=event.args)
            self._console.print(
                Text(format_tool_call_block(call, compact=False, cwd=self._cwd), style="cyan")
            )
            return
        if isinstance(event, ToolExecutionUpdateEvent):
            self._newline()
            if event.partial_result.text:
                self._console.print(Text(f"… {event.partial_result.text}", style="bright_black"))
            return
        if isinstance(event, AutoRetryStartEvent):
            self._newline()
            self._console.print(Text(f"… {event.error_message}", style="bright_black"))
            return
        if isinstance(event, AutoRetryEndEvent) and event.success:
            self._failed = False
            return
        if isinstance(event, ToolExecutionEndEvent):
            status = "✗" if event.is_error else "✓"
            style = "red" if event.is_error else "green"
            self._console.print(Text(f"{status} {event.tool_name}", style=style))
            if event.result.text:
                for line in event.result.text.splitlines():
                    self._console.print(Text(f"  {line}"))
            return
        if isinstance(event, MessageEndEvent) and isinstance(event.message, CustomMessage):
            if self._custom_message_renderer is None or not event.message.display:
                return
            rendered = self._custom_message_renderer(
                event.message.custom_type,
                event.message.text,
                event.message.details if isinstance(event.message.details, dict) else None,
                False,
            )
            if rendered:
                self._newline()
                self._console.print(rendered)
            return
        if isinstance(event, MessageEndEvent) and isinstance(event.message, AssistantMessage):
            if event.message.stop_reason == "error":
                self._failed = True
                self._newline()
                self._console.print(
                    Text(f"Error: {event.message.error_message or 'Error'}", style="red")
                )
            self._newline(final=True)
            return
        if isinstance(event, AgentEndEvent):
            self._newline(final=True)

    def finish(self) -> bool:
        return not self._failed

    def _newline(self, *, final: bool = False) -> None:
        if self._assistant_started and not self._assistant_ended:
            typer.echo()
            self._assistant_ended = True
        elif final and not self._assistant_started:
            self._assistant_ended = True
```

## Phase 12：Textual TUI 与适配器边界（ADR-0001）

### 12.1 为什么选择 Textual？为什么还要加一层 `TuiEventAdapter`？

写终端交互界面（TUI）最容易犯的错，就是把“判断事件类型、拼接流式文字、合并连续读文件、折叠思考块”的业务状态逻辑，全部揉进 UI 控件（Widget）的回调函数里。一旦写成那样，你想测一个“连续调 3 次 `read` 应该合并成 1 张卡片”的逻辑，都得启动整个终端窗口模拟按键，又慢又脆！

Tau 在 `dev-notes/adr/0001-use-textual-for-tui.md` 中确立了经典的 **MVVM / 纯状态机解耦架构**：在 `CodingSession` 与 Textual 界面之间，硬生生切出一层**零 Textual 依赖的纯 Python 翻译官**——`TuiEventAdapter` + `TuiState`！

```mermaid
flowchart LR
    CS["CodingSession<br/>(统一产出 AgentEvent)"]

    subgraph Print["Phase 11 非交互式渲染器 (EventRenderer)"]
        P1["FinalTextRenderer<br/>(--output text)"]
        P2["JsonEventRenderer<br/>(--output json)"]
        P3["TranscriptRenderer<br/>(--output transcript)"]
    end

    subgraph TUI["Phase 12 交互式终端 (零逻辑耦合边界)"]
        A1["TuiEventAdapter<br/>(纯 Python · 零 Textual 依赖)"]
        A2["TuiState<br/>(流式缓冲 / 工具分组 / 技能折叠)"]
        A3["TauTuiApp<br/>(Textual 视图渲染)"]
        A1 --> A2 --> A3
    end

    subgraph Headless["Phase 28 无头引擎"]
        R1["RpcServer<br/>(stdin/stdout JSONL)"]
    end

    CS --> P1
    CS --> P2
    CS --> P3
    CS --> A1
    CS --> R1

    style A1 fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style CS fill:#164e63,stroke:#0e3a4a,color:#ffffff
```
*图 12-1：Phase 11 / 12 / 28 多前端解耦架构与 `TuiEventAdapter` 纯状态边界*

这个边界带来两个巨大红利：
1. **毫秒级无头测试**：不需要开终端，直接 `adapter.apply(event)` 喂一串事件，断言 `state.items` 里的气泡列表对不对就行；
2. **跨前端可移植**：哪天你想把 Tau 搬到 Web 前端或 Tauri 桌面端，整套 `TuiState` 状态机思想可以直接照搬过去，只换最外层的渲染壳子！

### 12.2 核心源码全量精讲：`src/tau_coding/tui/adapter.py`

看 `adapter.py` 时，留意它的“翻译套路”极其规整：每种 `AgentEvent` 都精准对应 `TuiState` 上的一个语义方法（如 `start_run`、`append_text_delta`、`start_tool`、`finish_tool`），没有任何 UI 样式硬编码。

**源码：`src/tau_coding/tui/adapter.py`（L1–L177 · TuiEventAdapter——将 AgentEvent 映射为纯展示状态）**

```python
"""Translate Pi-compatible session events into Textual display state."""

from tau_agent.events import (
    AgentEndEvent,
    AgentStartEvent,
    MessageEndEvent,
    MessageStartEvent,
    MessageUpdateEvent,
    ToolExecutionEndEvent,
    ToolExecutionStartEvent,
    ToolExecutionUpdateEvent,
)
from tau_agent.messages import AssistantMessage, CustomMessage, ToolCall, UserMessage
from tau_ai.events import TextDeltaEvent, ThinkingDeltaEvent
from tau_coding.events import (
    AutoRetryStartEvent,
    CodingSessionEvent,
    CompactionEndEvent,
    CompactionStartEvent,
    QueueUpdateEvent,
    SessionAgentEndEvent,
)
from tau_coding.session import is_context_overflow_error
from tau_coding.tui.state import (
    TuiState,
    _is_tool_only_message,
    has_visible_assistant_text,
)


# [中文注释] 【解耦适配层】零 Textual 依赖的事件翻译器，把 AgentEvent 转化为纯数据 TuiState
class TuiEventAdapter:
    def __init__(self, state: TuiState) -> None:
        self.state = state
        self._assistant_start_item_index: int | None = None
        self._pending_overflow_error: AssistantMessage | None = None
        self._tool_batch_ids: dict[str, int] = {}
        self._tool_continuation_calls: set[str] = set()

    # [中文注释] 【核心方法】按事件类型增量更新流式草稿、工具分组状态与最终对话项
    def apply(self, event: CodingSessionEvent) -> None:
        if isinstance(event, AgentStartEvent):
            self.state.running = True
            self.state.error = None
            return
        if isinstance(event, AgentEndEvent):
            # A bare harness event is terminal for legacy/direct adapter callers.
            self._flush()
            self._discard_pending_tool_tracking()
            self.state.running = False
            return
        if isinstance(event, SessionAgentEndEvent):
            # Session orchestration may still compact, retry, or drain queued work.
            self._flush()
            self._discard_pending_tool_tracking()
            return
        if event.type == "agent_settled":
            # Terminal for one started run, including runs that raised before
            # AgentEnd, so pending per-call tracking is stale here too.
            self._flush()
            self._discard_pending_tool_tracking()
            if self._pending_overflow_error is not None:
                self.state.add_assistant_error(self._pending_overflow_error)
                self._pending_overflow_error = None
            self.state.running = False
            return
        if isinstance(event, QueueUpdateEvent):
            self.state.update_queue(steering=event.steering, follow_up=event.follow_up)
            return
        if isinstance(event, MessageStartEvent):
            if isinstance(event.message, AssistantMessage):
                self.state.assistant_buffer = event.message.text
                self._assistant_start_item_index = len(self.state.items)
            return
        if isinstance(event, MessageUpdateEvent):
            nested = event.assistant_message_event
            if isinstance(nested, TextDeltaEvent):
                self.state.assistant_buffer += nested.delta
            elif isinstance(nested, ThinkingDeltaEvent):
                self.state.add_thinking_delta(nested.delta)
            return
        if isinstance(event, MessageEndEvent):
            message = event.message
            if isinstance(message, UserMessage):
                self.state.add_user_message(message.text)
            elif isinstance(message, CustomMessage) and message.display:
                self.state.add_user_message(
                    message.text,
                    custom_type=message.custom_type,
                    details=message.details if isinstance(message.details, dict) else None,
                )
            elif isinstance(message, AssistantMessage):
                # Replace provisional delta rows with the final canonical
                # message so persisted block boundaries and ordering win.
                start = self._assistant_start_item_index
                if start is not None:
                    del self.state.items[start:]
                if message.stop_reason in {"error", "aborted"}:
                    if is_context_overflow_error(message):
                        # Keep the provider failure provisional while session-level
                        # overflow compaction and retry are still in progress.
                        self._pending_overflow_error = message
                    else:
                        # Successful overflow compaction makes the retry failure the
                        # only terminal error worth presenting.
                        self._pending_overflow_error = None
                        self.state.add_assistant_error(message)
                        self.state.running = False
                else:
                    self._pending_overflow_error = None
                    self.state.add_assistant_message(message, include_tool_calls=False)
                    previous_was_tool = False
                    batch_id: int | None = None
                    allows_tool_continuation = _is_tool_only_message(message)
                    for block in message.content:
                        if isinstance(block, ToolCall):
                            if not previous_was_tool:
                                batch_id = self.state.new_tool_batch_id()
                            if batch_id is not None:
                                self._tool_batch_ids[block.id] = batch_id
                            if allows_tool_continuation:
                                self._tool_continuation_calls.add(block.id)
                            previous_was_tool = True
                        else:
                            previous_was_tool = False
                self.state.assistant_buffer = ""
                self._assistant_start_item_index = None
            return
        if isinstance(event, ToolExecutionStartEvent):
            self._flush()
            self.state.add_tool_call(
                ToolCall(id=event.tool_call_id, name=event.tool_name, arguments=event.args),
                batch_id=self._tool_batch_ids.pop(event.tool_call_id, None),
                allows_tool_continuation=(event.tool_call_id in self._tool_continuation_calls),
            )
            self._tool_continuation_calls.discard(event.tool_call_id)
            return
        if isinstance(event, ToolExecutionUpdateEvent):
            self.state.record_tool_update(event.tool_call_id, event.partial_result.text)
            return
        if isinstance(event, ToolExecutionEndEvent):
            self.state.record_tool_result(
                event.tool_call_id,
                event.tool_name,
                event.result,
                event.is_error,
            )
            return
        if isinstance(event, CompactionStartEvent) and event.reason == "overflow":
            self.state.add_item("status", "… Context limit reached; compacting and retrying")
            return
        if isinstance(event, CompactionEndEvent) and event.reason == "overflow":
            if (event.aborted or event.error_message) and self._pending_overflow_error is not None:
                self.state.add_assistant_error(self._pending_overflow_error)
                self._pending_overflow_error = None
            return
        if isinstance(event, AutoRetryStartEvent):
            if self.state.items and self.state.items[-1].role == "error":
                self.state.items.pop()
            self.state.error = None
            self.state.add_item("status", f"… {event.error_message}")

    def _discard_pending_tool_tracking(self) -> None:
        """Drop per-call bookkeeping for calls that never started executing.

        A turn that fails between its message end and a call's execution start
        would otherwise leave its batch id and continuation flag behind for the
        lifetime of the session. Tool calls always follow their own message end,
        so nothing pending at a turn end can still apply.
        """
        self._tool_batch_ids.clear()
        self._tool_continuation_calls.clear()

    def _flush(self) -> None:
        # A whitespace-only buffer would project a zero-height item that still
        # carries block margins, so it is dropped rather than rendered.
        if has_visible_assistant_text(self.state.assistant_buffer):
            self.state.add_item("assistant", self.state.assistant_buffer)
        self.state.assistant_buffer = ""
```

### 12.3 展示状态数据模型：`src/tau_coding/tui/state.py`

再看 `TuiState` 的核心数据结构：`GroupedToolCall`（把连续多次 `read` 聚合成一条折叠摘要，防止刷屏）、`ChatItem`（代表对话流里的单条渲染卡片）以及 `TuiState` 自身的状态字段：

**源码：`src/tau_coding/tui/state.py`（L55–L210 · GroupedToolCall、ChatItem 与 TuiState 核心状态结构）**

```python
# [中文注释] 【视觉分组】把连续同类探查工具（如多次 read）聚合为单张紧凑卡片
class GroupedToolCall:
    """One underlying call represented by a grouped transcript row."""

    tool_call_id: str
    tool_name: str
    tool_arguments: dict[str, JSONValue]
    text: str
    tool_result_text: str | None = None
    tool_result: AgentToolResult | None = None
    update_text: str | None = None
    started_at: float | None = None


@dataclass(slots=True)
# [中文注释] 【展示单元】单条无前缀着色对话块的数据模型（区分 role/text/metadata）
class ChatItem:
    """One rendered item in the TUI transcript."""

    role: ChatItemRole
    text: str
    tool_call_id: str | None = None
    tool_result_text: str | None = None
    # The raw result object, kept alongside the formatted text so the tool's
    # `render_result` (resolved lazily, like `render_call`) can format it.
    tool_result: AgentToolResult | None = None
    update_text: str | None = None
    tool_name: str | None = None
    tool_arguments: dict[str, JSONValue] | None = None
    started_at: float | None = None
    tool_batch_id: int | None = None
    grouped_tool_calls: list[GroupedToolCall] | None = None
    tool_batch_items: list[ChatItem] | None = None
    always_show_tool_result: bool = False
    allows_tool_continuation: bool = False
    custom_type: str | None = None
    details: dict[str, JSONValue] | None = None
    system_prompt: bool = False
    system_prompt_sources: tuple[SystemPromptSource, ...] | None = None
    highlight: Literal["alert", "update"] | None = None


@dataclass(slots=True)
# [中文注释] 【纯状态机】持有界面渲染所需的全部展示状态，可在毫秒级无头单测中验证
class TuiState:
    """Mutable display state for the interactive TUI."""

    items: list[ChatItem] = field(default_factory=list)
    assistant_buffer: str = ""
    running: bool = False
    error: str | None = None
    show_tool_results: bool = False
    show_thinking: bool = False
    queued_steering: tuple[str, ...] = ()
    queued_follow_up: tuple[str, ...] = ()
    skills: tuple[Skill, ...] = ()
    # Working directory used to shorten absolute read paths in the transcript.
    cwd: Path | None = None
    custom_renderer: CustomMessageMarkup | None = None
    tool_call_renderer: ToolCallMarkup | None = None
    tool_result_renderer: ToolResultMarkup | None = None
    _tool_items_by_call_id: dict[str, ChatItem] = field(
        default_factory=dict,
        init=False,
        repr=False,
        compare=False,
    )
    _grouped_calls_by_call_id: dict[str, GroupedToolCall] = field(
        default_factory=dict,
        init=False,
        repr=False,
        compare=False,
    )
    _batched_items_by_call_id: dict[str, ChatItem] = field(
        default_factory=dict,
        init=False,
        repr=False,
        compare=False,
    )
    _next_tool_batch_id: int = field(default=0, init=False, repr=False, compare=False)
    _skill_names_by_path: tuple[tuple[Skill, ...], dict[Path, str]] | None = field(
        default=None,
        init=False,
        repr=False,
        compare=False,
    )

    def add_item(
        self,
        role: ChatItemRole,
        text: str,
        *,
        tool_call_id: str | None = None,
        tool_result_text: str | None = None,
        always_show_tool_result: bool = False,
        custom_type: str | None = None,
        details: dict[str, JSONValue] | None = None,
        system_prompt: bool = False,
        system_prompt_sources: tuple[SystemPromptSource, ...] | None = None,
        highlight: Literal["alert", "update"] | None = None,
    ) -> None:
        """Append a transcript item."""
        item = ChatItem(
            role=role,
            text=text,
            tool_call_id=tool_call_id,
            tool_result_text=tool_result_text,
            always_show_tool_result=always_show_tool_result,
            custom_type=custom_type,
            details=details,
            system_prompt=system_prompt,
            system_prompt_sources=system_prompt_sources,
            highlight=highlight,
        )
        self.items.append(item)
        if tool_call_id is not None and role in {"tool", "skill"}:
            self._tool_items_by_call_id[tool_call_id] = item

    def resolve_custom_markup(self, item: ChatItem, *, expanded: bool) -> str | None:
        """Render a custom item's markup via the installed resolver, or ``None``.

        Returns ``None`` when the item is not custom, no resolver is installed,
        or the resolver declines/fails to render (the caller then falls back to
        the raw ``item.text``).
        """
        if item.role != "custom" or item.custom_type is None or self.custom_renderer is None:
            return None
        return self.custom_renderer(item.custom_type, item.text, item.details, expanded)

    def resolve_tool_invocation(self, item: ChatItem, *, expanded: bool = False) -> str | None:
        """Render a tool item's invocation via the installed resolver, or ``None``.

        Resolved lazily at render time (like custom markup) so tool calls
        restored before the extension runtime connects still pick up their
        tool's `render_call` on the next redraw. Expanded built-in bash calls
        recover the exact command from their retained arguments. ``None`` means
        "no renderer" and the caller falls back to the generic ``item.text``.
        """
        if item.role != "tool":
            return None
        if item.tool_batch_items is not None:
            if not expanded:
                return None
            return "\n".join(
                self.resolve_tool_invocation(row, expanded=True) or row.text
                for row in item.tool_batch_items
            )
        if item.grouped_tool_calls is not None:
            if not expanded:
                return None
            blocks: list[str] = []
            for member in item.grouped_tool_calls:
                rendered_line = None
                if self.tool_call_renderer is not None:
                    rendered_line = self.tool_call_renderer(member.tool_name, member.tool_arguments)
                block = rendered_line if rendered_line is not None else member.text
                if (
                    item.tool_name in RESULTFUL_FILE_GROUP_NAMES
                    and member.tool_result_text is not None
```

### 12.4 实战示例：无头驱动 `TuiEventAdapter` 验证流式增量拼接

下面 25 行代码完全不需要启动 Textual 终端，直接验证事件流是如何一步步变成屏幕上最终展示的 `ChatItem` 的：

```python
from tau_agent.events import AgentStartEvent, MessageStartEvent, MessageUpdateEvent, MessageEndEvent, AgentEndEvent
from tau_agent.messages import AssistantMessage, TextContent
from tau_ai.events import TextDeltaEvent
from tau_coding.tui.adapter import TuiEventAdapter
from tau_coding.tui.state import TuiState

state = TuiState()
adapter = TuiEventAdapter(state)

partial = AssistantMessage(content=[TextContent(text="你好")])
final_msg = AssistantMessage(content=[TextContent(text="你好，Tau！")], stop_reason="stop")

for ev in [
    AgentStartEvent(),
    MessageStartEvent(message=AssistantMessage()),
    MessageUpdateEvent(message=partial, assistant_message_event=TextDeltaEvent(content_index=0, delta="你好", partial=partial)),
    MessageUpdateEvent(message=final_msg, assistant_message_event=TextDeltaEvent(content_index=0, delta="，Tau！", partial=final_msg)),
    MessageEndEvent(message=final_msg),
    AgentEndEvent(messages=[final_msg]),
]:
    adapter.apply(ev)

print("是否运行中:", state.running)
print("最终渲染项数:", len(state.items))
for item in state.items:
    print(f"  [{item.role}] {item.text}")
```

第三篇展示了 Tau 如何用极轻的抽象同时支撑起技能、系统提示词、三种 CLI 渲染器以及现代化的 Textual TUI。第四篇将深入工程化工作区：路径规范、会话管理器与断点续跑、斜杠命令注册表、容错资源发现与 TUI 自动补全。

## Phase 10 & 12 深入专题：渐进式自文档披露与 TUI 展示状态机

### 10.3 渐进式自文档披露（Bundled Self-Knowledge）与区块格式化

在 `src/tau_coding/system_prompt.py` 后半段，Tau 演示了一种非常值得借鉴的提示词工程技巧——**自文档渐进披露**：不把几万字的使用手册塞进每次对话，而只在系统提示词里放一张十几行的“包内文档地图”（标出扩展、技能、Provider、命令和 TUI 文档的真实路径）。当用户随口问“Tau 怎么自定义斜杠命令？”时，模型自己调用 `read` 去读对应的包内文档，零幻觉且平时零 Token 浪费！

**源码：`src/tau_coding/system_prompt.py`（L189–L393 · 自文档索引区块、项目上下文与自定义提示词拼装）**

```python
# [中文注释] 【渐进披露】仅注入精简文档路径地图，让模型在被问及 Tau 自身时才按需 read
def format_tau_documentation() -> str:
    """Format Pi-style routing hints to Tau's installed reference material."""
    readme_path = _format_path(tau_readme_path())
    docs_path = _format_path(tau_docs_path())
    examples_path = _format_path(tau_examples_path())
    return (
        "Tau documentation (read only when the user asks about Tau itself, its SDK, "
        "extensions, skills, providers, models, commands, or TUI):\n"
        f"- Main documentation: {readme_path}\n"
        f"- Additional docs: {docs_path}\n"
        f"- Examples: {examples_path} (extensions and custom tools)\n"
        "- When reading Tau docs or examples, resolve docs/... under Additional docs and "
        "examples/... under Examples, not the current working directory\n"
        "- When asked about: creating or modifying extensions (docs/extensions.md, "
        "examples/extensions/), skills and prompt templates (docs/skills.md), custom "
        "providers or adding built-in providers/models (docs/models.md), CLI and slash "
        "commands (docs/cli.md), TUI usage "
        "(docs/tui.md), Tau architecture and packages (docs/architecture.md)\n"
        "- When working on Tau topics, read the docs and examples, and follow .md "
        "cross-references before implementing\n"
        "- Always read relevant Tau .md files completely and follow links to related docs"
    )


def format_available_tools(tools: Sequence[AgentTool]) -> str:
    """Format visible tools using prompt snippets."""
    lines = [f"- {tool.name}: {tool.prompt_snippet}" for tool in tools if tool.prompt_snippet]
    return "\n".join(lines) if lines else "(none)"


# [中文注释] 【指南去重】按确定性顺序聚合已启用工具的使用规范并自动去重
def collect_prompt_guidelines(
    tools: Sequence[AgentTool], extra_guidelines: Sequence[str] = ()
) -> list[str]:
    """Collect and de-duplicate system prompt guidelines."""
    names = {tool.name for tool in tools}
    guidelines: list[str] = []
    seen: set[str] = set()

    def add(value: str) -> None:
        normalized = value.strip()
        if not normalized or normalized in seen:
            return
        seen.add(normalized)
        guidelines.append(normalized)

    has_bash = "bash" in names
    has_exploration_tools = bool({"grep", "find", "ls"} & names)
    if has_bash and not has_exploration_tools:
        add("Use bash for file operations like ls, rg, find")
    elif has_bash and has_exploration_tools:
        add(
            "Prefer grep/find/ls tools over bash for file exploration (faster, respects .gitignore)"
        )

    for tool in tools:
        for guideline in tool.prompt_guidelines:
            add(guideline)
    for guideline in extra_guidelines:
        add(guideline)

    add("Inspect relevant files and project instructions before editing")
    add("Make focused changes that preserve the project's architecture and style")
    add("Do not overwrite or discard unrelated user changes")
    add("Use the project's documented commands and package manager")
    add("Run relevant tests, formatting, linting, and type checks after changes")
    add("Report checks honestly; never claim a command passed unless you ran it")
    add("Ask before destructive operations or materially ambiguous design choices")
    add("Be concise in your responses")
    add("Show file paths clearly when working with files")
    return guidelines


def format_guidelines(tools: Sequence[AgentTool], extra_guidelines: Sequence[str] = ()) -> str:
    """Format prompt guidelines as markdown bullets."""
    return "\n".join(
        f"- {guideline}" for guideline in collect_prompt_guidelines(tools, extra_guidelines)
    )


def format_project_context(context_files: Sequence[ProjectContextFile]) -> str:
    """Format project context files using Pi's XML-like wrapper."""
    if not context_files:
        return ""

    lines = [
        "\n\n<project_context>",
        "",
        "Project-specific instructions and guidelines:",
        "",
    ]
    for context_file in context_files:
        lines.append(f'<project_instructions path="{escape(context_file.path)}">')
        lines.append(context_file.content)
        lines.append("</project_instructions>")
        lines.append("")
    lines.append("</project_context>")
    return "\n".join(lines)


def _project_context_sources(
    context_files: Sequence[ProjectContextFile],
) -> tuple[SystemPromptSource, ...]:
    if not context_files:
        return ()
    sources: list[SystemPromptSource] = []
    for index, context_file in enumerate(context_files):
        prefix = (
            "\n\n<project_context>\n\nProject-specific instructions and guidelines:\n\n"
            if index == 0
            else ""
        )
        suffix = "\n</project_context>" if index == len(context_files) - 1 else "\n"
        sources.append(
            SystemPromptSource(
                kind="context",
                label="Project instructions",
                source=context_file.path,
                content=(
                    f'{prefix}<project_instructions path="{escape(context_file.path)}">\n'
                    f"{context_file.content}\n</project_instructions>{suffix}"
                ),
            )
        )
    return tuple(sources)


def _skill_sources(skills: Sequence[Skill]) -> tuple[SystemPromptSource, ...]:
    visible_skills = sorted(
        (skill for skill in skills if not skill.disable_model_invocation),
        key=lambda item: item.name,
    )
    if not visible_skills:
        return ()
    prefix = (
        "\n\nThe following skills provide specialized instructions for specific tasks.\n"
        "Read the full skill file when the task matches its description.\n"
        "When a skill file references a relative path, resolve it against the skill directory "
        "(parent of SKILL.md / dirname of the path) and use that absolute path in tool "
        "commands.\n\n"
        "<available_skills>\n"
    )
    sources: list[SystemPromptSource] = []
    for index, skill in enumerate(visible_skills):
        description = skill.description or "No description"
        entry = "\n".join(
            (
                "  <skill>",
                f"    <name>{escape(skill.name)}</name>",
                f"    <description>{escape(description)}</description>",
                f"    <location>{escape(str(skill.path))}</location>",
                "  </skill>",
            )
        )
        sources.append(
            SystemPromptSource(
                kind="skill",
                label=f"Skill: {skill.name}",
                source=str(skill.path),
                content=(prefix if index == 0 else "\n")
                + entry
                + ("\n</available_skills>" if index == len(visible_skills) - 1 else ""),
            )
        )
    return tuple(sources)


def format_skills_for_prompt(skills: Sequence[Skill]) -> str:
    """Format skills for inclusion in a system prompt using Pi's XML style.

    Skills with ``disable_model_invocation`` set are excluded from the prompt;
    they remain invocable explicitly via ``/skill:<name>``.
    """
    visible_skills = [skill for skill in skills if not skill.disable_model_invocation]
    if not visible_skills:
        return ""

    lines = [
        "\n\nThe following skills provide specialized instructions for specific tasks.",
        "Read the full skill file when the task matches its description.",
        "When a skill file references a relative path, resolve it against the skill directory "
        "(parent of SKILL.md / dirname of the path) and use that absolute path in tool commands.",
        "",
        "<available_skills>",
    ]
    for skill in sorted(visible_skills, key=lambda item: item.name):
        description = skill.description or "No description"
        lines.extend(
            [
                "  <skill>",
                f"    <name>{escape(skill.name)}</name>",
                f"    <description>{escape(description)}</description>",
                f"    <location>{escape(str(skill.path))}</location>",
                "  </skill>",
            ]
        )
    lines.append("</available_skills>")
    return "\n".join(lines)


def _has_tool(tools: Sequence[AgentTool], name: str) -> bool:
    return any(tool.name == name for tool in tools)


def _format_path(path: Path) -> str:
    return str(path).replace("\\", "/")
```

### 12.5 深入 `TuiState`：流式缓冲提交、连续 `read` 分组与技能块折叠

读下面两段 `state.py` 源码时，重点体会“**草稿区（Streaming Buffer）与归档区（Committed Items）分离**”的设计：
- 模型正在吐字时，增量文本只写入临时流式草稿，避免每吐一个字就疯狂新建 DOM 卡片；
- 收到 `MessageEndEvent` 时，再把草稿清洗、过滤空白块、折叠 `<skill>` XML 与摘要前缀后，正式归档进 `self.items`；
- 连续的 `read` 工具调用则自动合并进同一个 `GroupedToolCall`，让用户一眼看清“Agent 刚读了 6 个文件”，而不是被 6 大块绿色卡片刷满屏幕。

**源码：`src/tau_coding/tui/state.py`（L211–L390 · TuiState 消息追加、流式更新与工具执行状态迁移）**

```python
                ):
                    block = f"{block}\n\n{member.tool_result_text}"
                blocks.append(block)
            separator = "\n\n" if item.tool_name in RESULTFUL_FILE_GROUP_NAMES else "\n"
            return separator.join(blocks)
        line: str | None = None
        if item.tool_name is not None and self.tool_call_renderer is not None:
            line = self.tool_call_renderer(item.tool_name, item.tool_arguments or {})
        if line is None and expanded and item.tool_name == "bash":
            exact_command = format_tool_call_invocation(
                ToolCall(
                    id=item.tool_call_id or "display-call",
                    name=item.tool_name,
                    arguments=item.tool_arguments or {},
                ),
                expanded=True,
            )
            line = f"{item.text}\n{exact_command}"
        if item.tool_result_text is None and item.started_at is not None:
            elapsed = time.monotonic() - item.started_at
            if elapsed >= TOOL_TIMER_MIN_SECONDS:
                return f"{line if line is not None else item.text} ({format_elapsed(elapsed)})"
        return line

    def resolve_tool_result(self, item: ChatItem, *, expanded: bool) -> str | None:
        """Render a tool item's result via its tool's `render_result`, or ``None``.

        Resolved lazily at render time (like `resolve_tool_invocation`) so
        results restored before the extension runtime connects still pick up
        their tool's `render_result` on the next redraw. ``None`` means "no
        renderer" and the caller falls back to the generic result block.
        """
        if (
            item.role != "tool"
            or item.tool_batch_items is not None
            or item.grouped_tool_calls is not None
            or item.tool_result is None
            or self.tool_result_renderer is None
        ):
            return None
        if item.tool_name is None:
            return None
        return self.tool_result_renderer(item.tool_name, item.tool_result, expanded)

    def new_tool_batch_id(self) -> int:
        """Return a presentation-only id for calls from one assistant message."""
        self._next_tool_batch_id += 1
        return self._next_tool_batch_id

    def add_tool_call(
        self,
        tool_call: ToolCall,
        *,
        batch_id: int | None = None,
        allows_tool_continuation: bool = False,
    ) -> ChatItem:
        """Append a tool call, batching adjacent calls for compact presentation."""
        skill_name = self._read_skill_name(tool_call)
        if skill_name is not None:
            self.add_item(
                "skill",
                f"Loading skill: {skill_name}",
                tool_call_id=tool_call.id,
            )
            return self.items[-1]
        if self._can_continue_tool_run(tool_call, allowed=allows_tool_continuation):
            item = self.items[-1]
            item.tool_batch_id = batch_id
            self._append_batched_tool_call(item, tool_call)
            return item
        if self._can_append_tool_batch(tool_call, batch_id=batch_id):
            item = self.items[-1]
            self._append_batched_tool_call(item, tool_call)
            return item
        item = self._new_tool_item(
            tool_call,
            batch_id=batch_id,
            allows_tool_continuation=allows_tool_continuation,
        )
        self.items.append(item)
        self._tool_items_by_call_id[tool_call.id] = item
        return item

    def _new_tool_item(
        self,
        tool_call: ToolCall,
        *,
        batch_id: int | None,
        allows_tool_continuation: bool = False,
    ) -> ChatItem:
        return ChatItem(
            role="tool",
            text=format_tool_call_block(tool_call, cwd=self.cwd),
            tool_call_id=tool_call.id,
            tool_name=tool_call.name,
            tool_arguments=tool_call.arguments,
            started_at=time.monotonic(),
            allows_tool_continuation=allows_tool_continuation,
            tool_batch_id=batch_id,
        )

    def _can_append_tool_batch(self, tool_call: ToolCall, *, batch_id: int | None) -> bool:
        if batch_id is None or not self.items or tool_call.name not in BATCHABLE_TOOL_NAMES:
            return False
        previous = self.items[-1]
        if previous.role != "tool" or previous.tool_batch_id != batch_id:
            return False
        if self._has_custom_call_rendering(tool_call.name, tool_call.arguments):
            return False
        previous_row = (
            previous.tool_batch_items[-1] if previous.tool_batch_items is not None else previous
        )
        if previous_row.tool_name not in BATCHABLE_TOOL_NAMES:
            return False
        return not self._has_custom_call_rendering(
            previous_row.tool_name,
            previous_row.tool_arguments or {},
        )

    def _can_continue_tool_run(self, tool_call: ToolCall, *, allowed: bool) -> bool:
        """Return whether a tool-only message extends the previous tool run.

        A model that calls tools one per response produces one item per call,
        which the transcript then spreads out into separate blocks. When the
        message carries no visible prose or thinking to interleave, its call
        joins the previous completed tool item instead, so a run reads as one
        block without changing block ordering. This is also what carries
        serialized edit and write continuations onto one file row.
        """
        if not allowed or not self.items or tool_call.name not in BATCHABLE_TOOL_NAMES:
            return False
        previous = self.items[-1]
        if (
            previous.role != "tool"
            or not previous.allows_tool_continuation
            or previous.always_show_tool_result
        ):
            return False
        # Only a settled, successful row keeps the run alive: pending rows mean
        # interleaved execution, and a failure deserves its own visible block.
        if previous.tool_result_text is None or previous.tool_result_text.startswith("✗"):
            return False
        rows, tail_name, tail_arguments = self._tool_run_tail(previous)
        if rows >= TOOL_RUN_ROW_LIMIT or tail_name != tool_call.name:
            return False
        if self.resolve_tool_result(previous, expanded=False) is not None:
            return False
        if self._has_custom_call_rendering(tool_call.name, tool_call.arguments):
            return False
        return not self._has_custom_call_rendering(tail_name or "", tail_arguments)

    def _tool_run_tail(self, item: ChatItem) -> tuple[int, str | None, dict[str, JSONValue]]:
        """Return an item's visible row count and its last row's identity.

        Grouped file runs keep their members in ``grouped_tool_calls`` rather
        than ``tool_batch_items``, so the row count has to look at both: a
        group is one collapsed row but still consumes the run's row budget.
        """
        if item.grouped_tool_calls:
            member = item.grouped_tool_calls[-1]
            return len(item.grouped_tool_calls), member.tool_name, member.tool_arguments
        if item.tool_batch_items:
            runs = [self._tool_run_tail(row) for row in item.tool_batch_items]
            _, tail_name, tail_arguments = runs[-1]
            return sum(count for count, _, _ in runs), tail_name, tail_arguments
        return 1, item.tool_name, item.tool_arguments or {}

    def _has_custom_call_rendering(
        self,
        tool_name: str | None,
        arguments: dict[str, JSONValue],
    ) -> bool:
        if tool_name is None or self.tool_call_renderer is None:
            return False
        return self.tool_call_renderer(tool_name, arguments) is not None

    def _append_batched_tool_call(self, item: ChatItem, tool_call: ToolCall) -> None:
        if (
            item.tool_batch_items is None
            and item.tool_name in GROUPABLE_FILE_TOOL_NAMES
```

**源码：`src/tau_coding/tui/state.py`（L759–L890 · 可见性判定、分支/压缩摘要解析与工具块格式化）**

```python
def has_visible_assistant_text(text: str) -> bool:
    """Return whether assistant text renders transcript content.

    Providers routinely emit whitespace-only text blocks (a bare ``"\\n\\n"``)
    around tool calls, and some emit whitespace-only thinking blocks with them.
    Projecting one as an item creates a zero-height row that still contributes
    its block margins, doubling the gap between adjacent tool rows.
    """
    return bool(text.strip())


def assistant_block_is_visible(block: TextContent | ThinkingContent) -> bool:
    """Return whether an assistant content block renders transcript content.

    Single predicate for both content types, shared by display projection, the
    streaming canonical-block filter, and tool-run classification so they cannot
    disagree about which blocks exist.
    """
    text = block.text if isinstance(block, TextContent) else block.thinking
    return has_visible_assistant_text(text)


def _is_tool_only_message(message: AssistantMessage) -> bool:
    """Return whether a message holds tool calls and no visible prose/thinking.

    Such a message contributes nothing between two tool runs, so its calls may
    join the previous run. Any block the transcript would render (prose, or
    thinking when the user expands it) ends the run, because block order is
    preserved exactly as persisted.
    """
    if not message.tool_calls:
        return False
    for block in message.content:
        if isinstance(block, ToolCall):
            continue
        if isinstance(block, TextContent | ThinkingContent) and not assistant_block_is_visible(
            block
        ):
            continue
        return False
    return True


def _parse_branch_summary_message(content: str) -> str | None:
    prefix = (
        "The following is a summary of a branch that this conversation came back from:\n<summary>\n"
    )
    suffix = "\n</summary>"
    if content.startswith(prefix) and content.endswith(suffix):
        return content.removeprefix(prefix).removesuffix(suffix)
    return None


def _parse_compaction_summary_message(content: str) -> str | None:
    prefix = "Previous conversation summary:\n"
    if content.startswith(prefix):
        return content.removeprefix(prefix)
    return None


def format_elapsed(seconds: float) -> str:
    """Format an elapsed duration tersely: 23s, 1m 23s, 1h 2m."""
    total = int(seconds)
    if total < 60:
        return f"{total}s"
    minutes, secs = divmod(total, 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m"


def format_tool_call_block(
    tool_call: ToolCall, *, compact: bool = True, cwd: Path | None = None
) -> str:
    """Format a tool call, optionally compacting long bash invocations."""
    invocation = format_tool_call_invocation(tool_call, expanded=not compact, cwd=cwd)
    if tool_call.name == "bash":
        return invocation
    return f"→ {invocation}"


def format_tool_call_invocation(
    tool_call: ToolCall, *, expanded: bool = False, cwd: Path | None = None
) -> str:
    """Format a tool call as a terse human-readable invocation."""
    arguments = tool_call.arguments
    if tool_call.name == "read":
        path = _string_argument(arguments, "path")
        if path is None:
            return _fallback_tool_call_invocation(tool_call)
        return f"read {_display_tool_path(path, cwd)}{_read_line_suffix(arguments)}"
    if tool_call.name == "edit":
        path = _string_argument(arguments, "path")
        if path is None:
            return _fallback_tool_call_invocation(tool_call)
        return f"edit {_display_tool_path(path, cwd)}"
    if tool_call.name == "write":
        path = _string_argument(arguments, "path")
        if path is None:
            return _fallback_tool_call_invocation(tool_call)
        return f"write {path}"
    if tool_call.name == "bash":
        invocation = _format_bash_tool_call_invocation(arguments, compact=not expanded)
        return invocation if invocation is not None else _fallback_tool_call_invocation(tool_call)
    return _fallback_tool_call_invocation(tool_call)


def _format_bash_tool_call_invocation(
    arguments: dict[str, JSONValue], *, compact: bool
) -> str | None:
    command = _string_argument(arguments, "command")
    if command is None:
        return None
    timeout = _number_argument(arguments, "timeout")
    suffix = f" (timeout {timeout:g}s)" if timeout is not None else ""
    if compact:
        description = _string_argument(arguments, "description")
        if description is not None:
            displayed_description = _normalize_bash_description(description)
            if displayed_description:
                return f"→ {displayed_description}{suffix}"
        return f"→ Running shell command{suffix}"
    return f"$ {command}{suffix}"


def _normalize_bash_description(description: str) -> str:
    return " ".join(description.split())


def _read_line_suffix(arguments: dict[str, JSONValue]) -> str:
    offset = _int_argument(arguments, "offset")
```


---

# 第四篇：工程化工作区、会话管理与交互体验

> **PART 4 · WORKSPACE, SESSION MANAGER & INTERACTION** — Phase 13 – Phase 17.5：TauPaths 路径体系与 .agents 资源、SessionManager 与断点续跑、CommandRegistry 斜杠命令、容错资源发现与 TUI 自动补全


## Phase 13：Tau Home、路径规范与 `.agents` 自动资源

### 13.1 设计动机：别弄脏用户的 Git 仓库，并拥抱跨工具 `.agents` 生态

很多命令行工具在早期原型阶段，喜欢直接在项目根目录偷偷建一个 `.myagent/history.jsonl`。等用户一敲 `git status`，满屏未跟踪的私密对话文件，一不小心 `git add .` 就把聊天记录甚至调试密钥提交到了公共仓库！

Phase 13 在 `src/tau_coding/paths.py` 建立了全项目的**单一路径权威 `TauPaths`**，用三条清晰规则彻底治理磁盘布局：

1. **会话集中归档到用户主目录（按项目路径哈希分桶）**：`<TAU_HOME>/sessions/<项目名>-<短哈希>/<session-id>.jsonl`。为什么加短哈希？因为你可能同时有 `/work/app` 和 `/personal/app` 两个同名项目文件夹，加一段路径哈希既能让文件夹名可读，又 100% 避免撞名！
2. **一键多 Profile 隔离**：只需设置环境变量 `TAU_HOME=/tmp/test_tau`，所有配置、凭证、会话瞬间切到独立沙箱，互不干扰。
3. **四级资源优先级（后者覆盖前者，越靠近当前项目权重越高）**：
   - 第 1 级（最低）：`~/.tau/skills`、`~/.tau/prompts`（个人全局 Tau 资源）
   - 第 2 级：`~/.agents/skills`、`~/.agents/prompts`（个人全局跨工具共享资源，与 Codex / Pi 互通）
   - 第 3 级：`<project>/.tau/skills`、`<project>/.tau/prompts`（项目专属 Tau 资源）
   - 第 4 级（最高）：`<project>/.agents/skills`、`<project>/.agents/prompts`（项目跨工具团队共享资源）

### 13.2 核心源码全量精讲：`src/tau_coding/paths.py`

读下面 `paths.py` 时，留意它如何把“路径拼接”这个容易散落在代码各处的脏活集中收口到一个不可变数据类里，让后续所有模块都不再手写字符串拼路径：

**源码：`src/tau_coding/paths.py`（L1–L179 · TauPaths 全局/项目路径解析与项目目录 slug 哈希）**

```python
"""Canonical filesystem paths for Tau user and project data."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from hashlib import sha256
from os import environ
from pathlib import Path


def _default_tau_home() -> Path:
    """Return the configured Tau home, falling back to ``~/.tau``."""
    value = environ.get("TAU_HOME")
    if value is None or value == "":
        return Path.home() / ".tau"

    try:
        path = Path(value).expanduser()
    except RuntimeError as exc:
        raise ValueError(
            "TAU_HOME could not expand '~'; use an absolute path or an existing user home"
        ) from exc
    if not path.is_absolute():
        raise ValueError("TAU_HOME must be an absolute path after '~' expansion")
    return path


@dataclass(frozen=True, slots=True)
# [中文注释] 【路径权威】统一管理 TAU_HOME、全局/项目 .tau 与 .agents 目录及哈希会话路径
class TauPaths:
    """Resolved Tau filesystem locations.

    Tau keeps durable application data under ``TAU_HOME`` (``~/.tau`` by
    default) while also loading project-local resources from the active working
    directory.
    """

    home: Path = field(default_factory=_default_tau_home)
    agents_home: Path = field(default_factory=lambda: Path.home() / ".agents")

    @property
    def sessions_dir(self) -> Path:
        """Return the user-level session directory."""
        return self.home / "sessions"

    @property
    def logs_dir(self) -> Path:
        """Return Tau's user-level diagnostic log directory."""
        return self.home / "logs"

    @property
    def agent_calls_log_path(self) -> Path:
        """Return the JSONL diagnostic log for agent-call failures."""
        return self.logs_dir / "agent-calls.jsonl"

    @property
    def models_store_path(self) -> Path:
        """Return the persisted remote model-catalog cache path."""
        return self.home / "models-store.json"

    @property
    def codex_version_store_path(self) -> Path:
        """Return the latest released Codex-version cache path."""
        return self.home / "codex-version-store.json"

    @property
    def codex_models_store_path(self) -> Path:
        """Return the account-scoped Codex model-catalog cache path."""
        return self.home / "codex-models-store.json"

    @property
    def extension_state_dir(self) -> Path:
        """Return the user-level state directory owned by built-in extensions."""
        return self.home / "state" / "extensions"

    @property
    def llama_cpp_state_path(self) -> Path:
        """Return the safe built-in llama.cpp integration state path."""
        return self.extension_state_dir / "llama.cpp.json"

    @property
    def user_skills_dir(self) -> Path:
        """Return Tau's user-level skills directory."""
        return self.home / "skills"

    @property
    def user_prompts_dir(self) -> Path:
        """Return Tau's user-level prompt templates directory."""
        return self.home / "prompts"

    @property
    def user_themes_dir(self) -> Path:
        """Return Tau's user-level TUI themes directory."""
        return self.home / "themes"

    @property
    def user_extensions_dir(self) -> Path:
        """Return Tau's user-level extension directory."""
        return self.home / "extensions"

    @property
    def user_agents_skills_dir(self) -> Path:
        """Return the user-level `.agents/skills` directory."""
        return self.agents_home / "skills"

    @property
    def user_agents_prompts_dir(self) -> Path:
        """Return the user-level `.agents/prompts` directory."""
        return self.agents_home / "prompts"

    def project_tau_dir(self, cwd: Path) -> Path:
        """Return the project-local Tau resource directory."""
        return cwd / ".tau"

    def project_agents_dir(self, cwd: Path) -> Path:
        """Return the project-local `.agents` resource directory."""
        return cwd / ".agents"

    def project_skills_dir(self, cwd: Path) -> Path:
        """Return the project-local Tau skills directory."""
        return self.project_tau_dir(cwd) / "skills"

    def project_prompts_dir(self, cwd: Path) -> Path:
        """Return the project-local Tau prompt templates directory."""
        return self.project_tau_dir(cwd) / "prompts"

    def project_themes_dir(self, cwd: Path) -> Path:
        """Return the project-local Tau TUI themes directory."""
        return self.project_tau_dir(cwd) / "themes"

    def project_agents_skills_dir(self, cwd: Path) -> Path:
        """Return the project-local `.agents/skills` directory."""
        return self.project_agents_dir(cwd) / "skills"

    def project_agents_prompts_dir(self, cwd: Path) -> Path:
        """Return the project-local `.agents/prompts` directory."""
        return self.project_agents_dir(cwd) / "prompts"

    def project_session_dir(self, cwd: Path) -> Path:
        """Return the user-home session directory for a project cwd."""
        resolved = cwd.resolve()
        digest = sha256(str(resolved).encode("utf-8")).hexdigest()[:6]
        slug = _slugify_path(resolved)
        return self.sessions_dir / f"{slug or 'project'}-{digest}"

    def default_session_path(self, cwd: Path) -> Path:
        """Return the default JSONL session path for a project cwd."""
        path = self.project_session_dir(cwd) / "default.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


def _slugify_path(path: Path, *, max_length: int = 72) -> str:
    parts = [part for part in path.parts if part not in (path.anchor, "")]
    try:
        relative_to_home = path.relative_to(Path.home())
    except ValueError:
        pass
    else:
        parts = ["home", *relative_to_home.parts]

    slug_parts = [
        normalized
        for part in parts
        if (normalized := re.sub(r"[^a-zA-Z0-9._-]+", "-", part).strip(".-_").lower())
    ]
    slug = "-".join(slug_parts)
    if len(slug) <= max_length:
        return slug

    suffix_parts: list[str] = []
    suffix_length = 0
    for part in reversed(slug_parts):
        next_length = suffix_length + len(part) + (1 if suffix_parts else 0)
        if next_length > max_length:
            break
        suffix_parts.append(part)
        suffix_length = next_length
    return "-".join(reversed(suffix_parts)) or slug[-max_length:].strip("-")
```

## Phase 14：会话管理器与断点续跑（Session Manager & Resume）

### 14.1 设计动机：把“单个 JSONL 文件”升级为“可秒开检索的历史档案库”

Phase 7 的 `JsonlSessionStorage` 只管读写**一个** `.jsonl` 文件；当你在十几个项目里用了一个月，磁盘上躺着 300 个 `.jsonl` 文件时，用户敲 `/resume` 想挑出昨天下午那次对话，系统该怎么办？

如果每次打开 `/resume` 都把 300 个几 MB 的 `.jsonl` 从头到尾解析一遍，终端一定会卡顿好几秒！Phase 14 的 `src/tau_coding/session_manager.py` 用两招巧妙解决：

1. **轻量元数据索引（`CodingSessionRecord`）**：把每个会话的 `id`、`cwd`、`model`、`title`、创建/更新时间与归档状态汇总成一份紧凑索引，列表页瞬间秒开。
2. **时间戳 + 文件大小指纹缓存（`_IndexSnapshot`）**：刷新列表时先看每个文件的 `(mtime_ns, size)`——只要文件没被改过，直接复用缓存记录，零磁盘全文扫描！

> [!TIP] **🐍 Python / 工程加油站：Python / 安全加油站：为什么 `session_id` 必须做严格字符校验？**
> 凡是把用户输入（例如 `tau --resume <id>`）拼进文件路径的地方，都必须防范**路径穿越攻击（Path Traversal）**——防止有人传入 `../../etc/passwd` 跳出 `sessions/` 目录。留意下面代码里对 ID 的正则白名单校验，这是写 CLI/后端工具的必备安全习惯。

### 14.2 核心源码精讲：`src/tau_coding/session_manager.py`

**源码：`src/tau_coding/session_manager.py`（L30–L195 · 会话名规范化、安全 ID 校验、记录模型与管理器初始化）**

```python
def normalize_session_name(value: str) -> str:
    """Return a trimmed, single-line session name or raise ValueError."""
    name = value.strip()
    if not name:
        raise ValueError("Session name cannot be empty")
    if any(char in name for char in "\r\n\t"):
        raise ValueError("Session name must be a single line.")
    return name


def validate_session_id(session_id: str) -> None:
    """Reject custom session ids that are unsafe as file names."""
    if not _SESSION_ID_PATTERN.fullmatch(session_id):
        raise ValueError(
            "Session id must be non-empty, contain only alphanumeric characters, '-', '_', "
            "and '.', and start and end with an alphanumeric character"
        )
    if len(session_id.encode("utf-8")) > _MAX_SESSION_ID_BYTES:
        raise ValueError(f"Session id must be at most {_MAX_SESSION_ID_BYTES} bytes")
    normalized_id = session_id.casefold()
    if normalized_id in _RESERVED_SESSION_IDS:
        raise ValueError(f"Session id is reserved: {session_id}")
    if normalized_id.partition(".")[0] in _WINDOWS_RESERVED_FILE_STEMS:
        raise ValueError(f"Session id is not a portable file name: {session_id}")


class SessionRecordModel(BaseModel):
    """JSON-serializable coding-session metadata."""

    model_config = ConfigDict(extra="ignore")

    id: str
    path: str
    cwd: str
    model: str
    provider_name: str | None = None
    inference_provider: str | None = None
    inference_provider_mode: InferenceProviderMode | None = None
    title: str | None = None
    created_at: float
    updated_at: float


@dataclass(frozen=True, slots=True)
# [中文注释] 【会话元数据】索引单个历史会话的 ID、路径、cwd、模型、标题与归档状态
class CodingSessionRecord:
    """Metadata for one durable coding session."""

    id: str
    path: Path
    cwd: Path
    model: str
    title: str | None
    created_at: float
    updated_at: float
    provider_name: str | None = None
    inference_provider: str | None = None
    inference_provider_mode: InferenceProviderMode = "automatic"

    @classmethod
    def from_model(cls, model: SessionRecordModel) -> CodingSessionRecord:
        """Convert a JSON model to a record."""
        return cls(
            id=model.id,
            path=Path(model.path),
            cwd=Path(model.cwd),
            model=model.model,
            title=model.title,
            created_at=model.created_at,
            updated_at=model.updated_at,
            provider_name=model.provider_name,
            inference_provider=model.inference_provider,
            inference_provider_mode=(
                model.inference_provider_mode
                or ("fixed" if model.inference_provider is not None else "automatic")
            ),
        )

    def to_model(self) -> SessionRecordModel:
        """Convert this record to a JSON model."""
        return SessionRecordModel(
            id=self.id,
            path=str(self.path),
            cwd=str(self.cwd),
            model=self.model,
            title=self.title,
            created_at=self.created_at,
            updated_at=self.updated_at,
            provider_name=self.provider_name,
            inference_provider=self.inference_provider,
            inference_provider_mode=self.inference_provider_mode,
        )


@dataclass(frozen=True, slots=True)
class _IndexSnapshot:
    """Parsed index records plus the file stamp they were read from."""

    stamp: tuple[int, int, int]
    records: tuple[CodingSessionRecord, ...]


# Frontends look up the active session's record many times per second (titles,
# sidebars), and each lookup scans every project index. Parsed records are
# reused until an index file's stamp changes. The cache is shared by all
# managers so a write through one is never hidden from another.
_INDEX_CACHE: dict[Path, _IndexSnapshot] = {}


# [中文注释] 【会话管家】负责创建、按项目列举、搜索、归档与时间戳缓存索引刷新
class SessionManager:
    """Create, index, list, and resume user-home coding sessions."""

    def __init__(self, paths: TauPaths | None = None) -> None:
        self.paths = paths or TauPaths()

    @property
    def index_path(self) -> Path:
        """Return the legacy global session metadata index path."""
        return self.paths.sessions_dir / "index.jsonl"

    def project_index_path(self, cwd: Path) -> Path:
        """Return the session metadata index path for a project cwd."""
        return self.paths.project_session_dir(cwd) / "index.jsonl"

    @property
    def archive_index_path(self) -> Path:
        """Return the metadata index for sessions hidden from the resume picker."""
        return self.paths.sessions_dir / "archive.jsonl"

    # [中文注释] 【核心方法】结合缓存印记按更新时间倒序返回历史会话列表
    def list_sessions(self, cwd: Path | None = None) -> list[CodingSessionRecord]:
        """Return indexed sessions, newest updated first.

        When `cwd` is provided, only sessions for that resolved working directory
        are returned. Without `cwd`, records are aggregated across project
        indexes and the legacy global index.
        """
        records = self._read_project_records(cwd) if cwd is not None else self._read_all_records()
        return sorted(records, key=lambda record: record.updated_at, reverse=True)

    def get_session(
        self, session_id: str, *, cwd: Path | None = None
    ) -> CodingSessionRecord | None:
        """Return a session record by id, if present.

        ``cwd`` is a lookup hint: that project's index is searched first, and
        every index is scanned only when the session is not found there.
        """
        if cwd is not None:
            for record in self._read_project_records(cwd):
                if record.id == session_id:
                    return record
        for record in self._read_all_records():
            if record.id == session_id:
                return record
        return None

    def latest_session_for_cwd(self, cwd: Path) -> CodingSessionRecord | None:
        """Return the most recently updated session for a working directory."""
        records = self.list_sessions(cwd)
        return records[0] if records else None

    def list_archived_sessions(self, cwd: Path | None = None) -> list[CodingSessionRecord]:
        """Return archived sessions, optionally restricted to one project."""
        records = _deduplicate_records(self._read_index(self.archive_index_path))
        if cwd is not None:
            resolved_cwd = cwd.resolve()
            records = [record for record in records if record.cwd.resolve() == resolved_cwd]
```

**源码：`src/tau_coding/session_manager.py`（L196–L325 · 创建会话、触摸更新时间与按项目列举历史会话）**

```python
        return sorted(records, key=lambda record: record.updated_at, reverse=True)

    def archive_session(self, session_id: str) -> bool:
        """Move a session out of the resume index without touching its transcript."""
        matches = [record for record in self._read_all_records() if record.id == session_id]
        if not matches:
            return False
        self._add_to_archive(matches)
        for record in matches:
            self._remove(record)
            if self.index_path.exists():
                self._remove_from_index(self.index_path, session_id)
        return True

    def archive_project(self, cwd: Path) -> bool:
        """Move a project's sessions out of resume indexes without touching files."""
        resolved_cwd = cwd.resolve()
        records = [
            record for record in self._read_all_records() if record.cwd.resolve() == resolved_cwd
        ]
        if not records:
            return False
        self._add_to_archive(records)
        project_path = self.project_index_path(resolved_cwd)
        project_records = [
            record
            for record in self._read_index(project_path)
            if record.cwd.resolve() != resolved_cwd
        ]
        self._write_index(project_path, project_records)
        if self.index_path.exists():
            legacy_records = [
                record
                for record in self._read_index(self.index_path)
                if record.cwd.resolve() != resolved_cwd
            ]
            self._write_index(self.index_path, legacy_records)
        return True

    def unarchive_session(self, session_id: str) -> bool:
        """Restore one archived session to the active resume index."""
        matches = [record for record in self.list_archived_sessions() if record.id == session_id]
        if not matches:
            return False
        for record in matches:
            self._upsert(record)
        self._remove_from_archive(session_id)
        return True

    def unarchive_project(self, cwd: Path) -> bool:
        """Restore all archived sessions for a project to the active index."""
        resolved_cwd = cwd.resolve()
        matches = [
            record
            for record in self.list_archived_sessions()
            if record.cwd.resolve() == resolved_cwd
        ]
        if not matches:
            return False
        for record in matches:
            self._upsert(record)
        archived = [
            record
            for record in self._read_index(self.archive_index_path)
            if record.cwd.resolve() != resolved_cwd
        ]
        self._write_index(self.archive_index_path, archived)
        return True

    def create_session(
        self,
        *,
        cwd: Path,
        model: str,
        provider_name: str | None = None,
        inference_provider: str | None = None,
        inference_provider_mode: InferenceProviderMode | None = None,
        title: str | None = None,
        session_id: str | None = None,
    ) -> CodingSessionRecord:
        """Create and index a new session record."""
        record = self.prepare_session(
            cwd=cwd,
            model=model,
            provider_name=provider_name,
            inference_provider=inference_provider,
            inference_provider_mode=inference_provider_mode,
            title=title,
            session_id=session_id,
        )
        self.index_session(record)
        return record

    def create_session_exclusive(
        self,
        *,
        cwd: Path,
        model: str,
        provider_name: str | None = None,
        inference_provider: str | None = None,
        inference_provider_mode: InferenceProviderMode | None = None,
        title: str | None = None,
        session_id: str | None = None,
    ) -> CodingSessionRecord:
        """Atomically reserve and index a session transcript without overwriting."""
        record = self.prepare_session(
            cwd=cwd,
            model=model,
            provider_name=provider_name,
            inference_provider=inference_provider,
            inference_provider_mode=inference_provider_mode,
            title=title,
            session_id=session_id,
        )
        if self.get_session(record.id) is not None:
            raise RuntimeError(f"Session already exists with id '{record.id}'")
        try:
            with record.path.open("x", encoding="utf-8"):
                pass
        except FileExistsError as exc:
            raise RuntimeError(f"Session already exists with id '{record.id}'") from exc
        except Exception:
            with suppress(OSError):
                record.path.unlink(missing_ok=True)
            raise
        try:
            return self.index_session(record)
        except Exception:
            with suppress(Exception):
                self._remove(record)
```

## Phase 15：斜杠命令注册表（Slash Command Registry）

### 15.1 设计动机：告别几百行的 `if/elif`，用“声明式指令单”解耦 UI

刚开始只有 `/help` 和 `/exit` 时，写个 `if cmd == "/help": ... elif cmd == "/exit": ...` 很顺手。但当命令涨到二十多个（`/new`、`/resume`、`/model`、`/login`、`/compact`、`/export`、`/tree`、`/reload`、`/system`、`/theme`），还要允许 Phase 21 的外部插件注册新命令时，硬编码 `if/elif` 就会变成一场维护灾难。

Phase 15 的 `src/tau_coding/commands.py` 运用了软件工程里经典的**命令模式（Command Pattern）+ 声明式动作回执**：

- **`SlashCommand`**：每条命令是一张自描述卡片，包含 `name`、可执行别名 `aliases`、以及一个很贴心的 **`search_terms`**（非可执行搜索词——比如习惯 Claude Code 的用户习惯敲 `/clear`，Tau 把 `"clear"` 放进 `/new` 的 `search_terms`，自动补全时就能智能推荐 `/new`，同时又不会把 `/clear` 误当成独立命令污染命令表！）。
- **`CommandResult`**：命令处理器**绝对不直接调用 Textual 弹窗！** 比如执行 `/resume` 时，处理器只返回一个纯数据回执 `CommandResult(handled=True, open_resume_picker=True)`，由外层 TUI 看到这个标志再去弹窗。这样所有命令逻辑都能脱离界面 100% 单元测试！

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：用“窄协议（`CommandSession(Protocol)`）”根治循环导入**
> `session.py` 需要调用 `commands.py` 来执行斜杠命令；反过来，`commands.py` 里的处理器又需要操作 `session` 对象。如果两个文件互相 `import`，Python 启动就会立刻报 `ImportError: circular import`！Tau 在 `commands.py` 顶部用 `class CommandSession(Protocol):` 只声明命令真正用到的那几个方法，彻底切断循环依赖，还能在单测里用 10 行假对象轻松测试所有命令！

### 15.2 核心源码精讲：`src/tau_coding/commands.py`

**源码：`src/tau_coding/commands.py`（L103–L221 · CommandResult、CommandContext、SlashCommand 与 CommandRegistry）**

```python
# [中文注释] 【声明式结果】命令返回消息与 UI 动作指令（如打开选择器），不直接碰 Textual
class CommandResult:
    """Result of handling a coding-session slash command."""

    handled: bool
    exit_requested: bool = False
    clear_requested: bool = False
    reload_requested: bool = False
    new_session_requested: bool = False
    compact_summary: str | None = None
    export_requested: bool = False
    export_destination: Path | None = None
    export_format: str | None = None
    resume_session_id: str | None = None
    resume_picker_requested: bool = False
    prompts_picker_requested: bool = False
    tree_picker_requested: bool = False
    login_picker_requested: bool = False
    custom_provider_login_requested: bool = False
    local_requested: bool = False
    sidebar_toggle_requested: bool = False
    login_provider: str | None = None
    login_method: str | None = None
    logout_picker_requested: bool = False
    logout_provider: str | None = None
    model_picker_requested: bool = False
    model_selection_provider: str | None = None
    model_selection_model: str | None = None
    tools_picker_requested: bool = False
    scoped_models_picker_requested: bool = False
    skills_picker_requested: bool = False
    theme_picker_requested: bool = False
    thinking_level: str | None = None
    theme: str | None = None
    message: str | None = None
    system_prompt_inspection: SystemPromptInspection | None = None
    session_name: str | None = None


@dataclass(frozen=True, slots=True)
class CommandContext:
    """Runtime context passed to slash-command handlers."""

    session: CommandSession
    registry: CommandRegistry
    text: str
    name: str
    args: str


CommandHandler = Callable[[CommandContext], CommandResult]


@dataclass(frozen=True, slots=True)
class SlashCommand:
    """A registered slash command and its user-facing metadata."""

    name: str
    description: str
    usage: str
    handler: CommandHandler
    aliases: tuple[str, ...] = ()
    search_terms: tuple[str, ...] = ()


# [中文注释] 【命令中心】管理斜杠命令注册、别名/搜索词解析与统一异步分发
class CommandRegistry:
    """Parse, register, list, and execute slash commands."""

    def __init__(self) -> None:
        self._commands: dict[str, SlashCommand] = {}
        self._aliases: dict[str, str] = {}

    def register(self, command: SlashCommand) -> None:
        """Register a slash command and its aliases."""
        name = _normalize_name(command.name)
        if name in self._commands:
            raise ValueError(f"Duplicate slash command: /{name}")
        self._commands[name] = command
        for alias in command.aliases:
            normalized_alias = _normalize_name(alias)
            if normalized_alias in self._commands or normalized_alias in self._aliases:
                raise ValueError(f"Duplicate slash command alias: /{normalized_alias}")
            self._aliases[normalized_alias] = name

    def get(self, name: str) -> SlashCommand | None:
        """Return a command by name or alias."""
        normalized = _normalize_name(name)
        command_name = self._aliases.get(normalized, normalized)
        return self._commands.get(command_name)

    def list_commands(self) -> tuple[SlashCommand, ...]:
        """Return registered commands sorted by name."""
        return tuple(self._commands[name] for name in sorted(self._commands))

    def execute(self, session: CommandSession, text: str) -> CommandResult:
        """Execute a slash command, or return unhandled for ordinary prompts."""
        stripped = text.strip()
        if not stripped.startswith("/"):
            return CommandResult(handled=False)

        if stripped.startswith("/skill:"):
            return CommandResult(handled=False)

        name, args = _parse_command(stripped)
        if not name:
            return CommandResult(handled=False)

        command = self.get(name)
        if command is None and name == "scoped" and args.lower() == "models":
            command = self.get("scoped-models")
            name = "scoped-models"
            args = ""
        if command is None:
            return CommandResult(handled=False)

        return command.handler(
            CommandContext(session=session, registry=self, text=stripped, name=name, args=args)
        )


```

**源码：`src/tau_coding/commands.py`（L222–L345 · 默认内置斜杠命令注册表（与 Pi 命令体系对齐））**

```python
# [中文注释] 【内置装配】注册与 Pi 对齐的全部默认斜杠命令（/new /resume /compact /tree 等）
def create_default_command_registry() -> CommandRegistry:
    """Create Tau's built-in slash command registry."""
    registry = CommandRegistry()
    registry.register(
        SlashCommand(
            name="quit",
            usage="/quit",
            description="Exit the current session.",
            handler=_exit_command,
            aliases=("exit",),
        )
    )
    registry.register(
        SlashCommand(
            name="new",
            usage="/new",
            description="Start a new session.",
            handler=_new_command,
            search_terms=("clear", "reset"),
        )
    )
    registry.register(
        SlashCommand(
            name="compact",
            usage="/compact [instructions]",
            description="Summarize and compact active context.",
            handler=_compact_command,
        )
    )
    registry.register(
        SlashCommand(
            name="export",
            usage="/export [--format html|jsonl] [destination]",
            description="Export the current session.",
            handler=_export_command,
        )
    )
    registry.register(
        SlashCommand(
            name="session",
            usage="/session",
            description="Show session info and stats.",
            handler=_status_command,
            search_terms=("info",),
        )
    )
    registry.register(
        SlashCommand(
            name="system",
            usage="/system",
            description="Show the active system prompt without saving it.",
            handler=_system_command,
            search_terms=("prompt", "instructions"),
        )
    )
    registry.register(
        SlashCommand(
            name="skill",
            usage="/skill:<name> [request]",
            description="Expand a loaded skill into your prompt.",
            handler=_skill_command,
            search_terms=("skills",),
        )
    )
    registry.register(
        SlashCommand(
            name="skills",
            usage="/skills",
            description="Browse and insert a loaded skill.",
            handler=_skills_command,
            search_terms=("skill", "picker", "search"),
        )
    )
    registry.register(
        SlashCommand(
            name="hotkeys",
            usage="/hotkeys",
            description="Show common keyboard shortcuts.",
            handler=_hotkeys_command,
            search_terms=("keys", "shortcuts", "bindings"),
        )
    )
    registry.register(
        SlashCommand(
            name="prompts",
            usage="/prompts",
            description="Choose a loaded prompt template.",
            handler=_prompts_command,
            search_terms=("templates", "picker"),
        )
    )
    registry.register(
        SlashCommand(
            name="reload",
            usage="/reload",
            description="Reload local resources and project context.",
            handler=_reload_command,
        )
    )
    registry.register(
        SlashCommand(
            name="resume",
            usage="/resume [session-id]",
            description="Resume a previous session.",
            handler=_resume_command,
            search_terms=("history", "previous"),
        )
    )
    registry.register(
        SlashCommand(
            name="tree",
            usage="/tree",
            description="Branch from a previous session entry.",
            handler=_tree_command,
            search_terms=("branch", "history", "fork"),
        )
    )
    registry.register(
        SlashCommand(
            name="name",
            usage="/name <new name>",
            description="Rename the current session.",
            handler=_name_command,
            search_terms=("rename", "title"),
```

## Phase 16：健壮资源发现机制（Robust Resource Discovery）

### 16.1 设计动机：坏掉一个 Markdown 文件，绝不能让整个程序打不开！

初学者写配置加载器时，习惯遇到格式错误就直接 `raise ValueError(...)`。但在真实开发工具里，这会带来极差的用户体验：假设你只是随手在 `~/.tau/skills/` 里写了个草稿技能、少打了一行 `---`，结果第二天整个 `tau` 命令都直接报错崩溃、连主界面都进不去！

Phase 16 在 `src/tau_coding/resources.py` 确立了工业级 CLI 必备的**“优雅降级 + 诊断收集（Graceful Degradation）”**原则：

- 遇到语法损坏、同名冲突、高优先级覆盖低优先级时，**绝不抛异常阻断启动**；
- 而是记录一条结构化的 **`ResourceDiagnostic`**（标明类型 `kind`、名称 `name`、出错文件 `path`、原因 `message` 与严重级别 `severity`），挂载到 `session.resource_diagnostics` 上；
- 正常资源照常加载，用户随时敲 `/resources` 或 `/status` 就能把所有警告排查得清清楚楚！

### 16.2 核心源码精讲：`src/tau_coding/resources.py`

**源码：`src/tau_coding/resources.py`（L1–L151 · ResourceDiagnostic 与 TauResourcePaths 四级发现路径）**

```python
"""Markdown resource path and frontmatter helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from tau_agent.types import JSONValue
from tau_coding.paths import TauPaths


class ResourceError(ValueError):
    """Raised when Tau resources are invalid or cannot be expanded."""


@dataclass(frozen=True, slots=True)
class SystemPromptResources:
    """Discovered Tau-native system-prompt file contents and sources."""

    custom_prompt: str | None = None
    custom_prompt_path: Path | None = None
    append_prompt: str | None = None
    append_prompts: tuple[str, ...] = ()
    append_prompt_paths: tuple[Path, ...] = ()
    diagnostics: tuple[ResourceDiagnostic, ...] = ()


@dataclass(frozen=True, slots=True)
# [中文注释] 【非致命诊断】记录资源覆盖、重名或格式错误，保证坏文件绝不阻断启动
class ResourceDiagnostic:
    """A non-fatal resource discovery problem or precedence note."""

    kind: str
    message: str
    path: Path | None = None
    name: str | None = None
    severity: str = "warning"

    def format(self) -> str:
        """Return a concise human-readable diagnostic line."""
        parts = [self.severity, self.kind]
        if self.name is not None:
            parts.append(self.name)
        label = " ".join(parts)
        if self.path is None:
            return f"{label}: {self.message}"
        return f"{label}: {self.message} ({self.path})"


@dataclass(frozen=True, slots=True)
# [中文注释] 【发现顺序】定义 user .tau → user .agents → project .tau → project .agents 四级链
class TauResourcePaths:
    """Filesystem locations for Tau markdown resources.

    By default Tau loads Tau-native resources from the configured Tau home and
    `.agents` resources from the user home directory. When a cwd is provided,
    project-local `.tau` and `.agents` resources are loaded automatically as
    well.
    """

    root: Path = field(default_factory=lambda: TauPaths().home)
    cwd: Path | None = None
    agents_root: Path | None = field(default_factory=lambda: Path.home() / ".agents")
    paths: TauPaths | None = None
    project_resources_enabled: bool = True

    @property
    def skills_dir(self) -> Path:
        """Return the primary Tau skills directory."""
        return self.root / "skills"

    @property
    def prompts_dir(self) -> Path:
        """Return the primary Tau prompt templates directory."""
        return self.root / "prompts"

    @property
    def system_prompt_path(self) -> Path:
        """Return the user-level replacement system-prompt file."""
        return self.root / "SYSTEM.md"

    @property
    def append_system_prompt_path(self) -> Path:
        """Return the user-level appended system-prompt file."""
        return self.root / "APPEND_SYSTEM.md"

    @property
    def skills_dirs(self) -> tuple[Path, ...]:
        """Return skill directories in increasing precedence order.

        Only the ``skills`` subdirectory of an ``.agents`` root is scanned,
        never the root ``.agents`` directory itself (which may contain
        ``README.md``, ``AGENTS.md``, etc.).
        """
        paths = self._paths()
        dirs = [self.skills_dir]
        if self.agents_root is not None:
            dirs.append(self.agents_root / "skills")
        if self.cwd is not None and self.project_resources_enabled:
            dirs.extend(
                [
                    paths.project_skills_dir(self.cwd),
                    paths.project_agents_skills_dir(self.cwd),
                ]
            )
        return tuple(_dedupe_paths(dirs))

    @property
    def themes_dirs(self) -> tuple[Path, ...]:
        """Return TUI theme directories in increasing precedence order.

        Themes are Tau-specific, so unlike skills and prompts no ``.agents``
        directories are scanned.
        """
        paths = self._paths()
        dirs = [self.root / "themes"]
        if self.cwd is not None and self.project_resources_enabled:
            dirs.append(paths.project_themes_dir(self.cwd))
        return tuple(_dedupe_paths(dirs))

    @property
    def prompts_dirs(self) -> tuple[Path, ...]:
        """Return prompt template directories in increasing precedence order."""
        paths = self._paths()
        dirs = [self.prompts_dir]
        if self.agents_root is not None:
            dirs.append(self.agents_root / "prompts")
        if self.cwd is not None and self.project_resources_enabled:
            dirs.extend(
                [
                    paths.project_prompts_dir(self.cwd),
                    paths.project_agents_prompts_dir(self.cwd),
                ]
            )
        return tuple(_dedupe_paths(dirs))

    def _paths(self) -> TauPaths:
        agents_home = self.agents_root or Path.home() / ".agents"
        return self.paths or TauPaths(home=self.root, agents_home=agents_home)


def _dedupe_paths(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    deduped: list[Path] = []
    for path in paths:
        resolved = path.expanduser()
        if resolved in seen:
            continue
        seen.add(resolved)
        deduped.append(resolved)
    return deduped


```

**源码：`src/tau_coding/resources.py`（L152–L265 · 系统提示词文件（SYSTEM.md / APPEND_SYSTEM.md）优先级发现）**

```python
# [中文注释] 【提示词发现】按优先级定位项目或全局 SYSTEM.md 与 APPEND_SYSTEM.md
def discover_system_prompt_resources(
    paths: TauResourcePaths,
    *,
    custom_prompt_explicit: bool = False,
    enabled: bool = True,
) -> SystemPromptResources:
    """Discover a precedence-selected base and cumulative append prompt files."""
    if not enabled:
        return SystemPromptResources()

    diagnostics: list[ResourceDiagnostic] = []
    custom_prompt, custom_path = _discover_system_prompt_file(
        paths,
        filename="SYSTEM.md",
        label="replacement",
        explicit=custom_prompt_explicit,
        diagnostics=diagnostics,
    )
    append_prompts, append_paths = _discover_append_system_prompt_files(
        paths,
        diagnostics=diagnostics,
    )
    return SystemPromptResources(
        custom_prompt=custom_prompt,
        custom_prompt_path=custom_path,
        append_prompt="\n\n".join(append_prompts) if append_prompts else None,
        append_prompts=append_prompts,
        append_prompt_paths=append_paths,
        diagnostics=tuple(diagnostics),
    )


def _discover_system_prompt_file(
    paths: TauResourcePaths,
    *,
    filename: str,
    label: str,
    explicit: bool,
    diagnostics: list[ResourceDiagnostic],
) -> tuple[str | None, Path | None]:
    candidates: list[tuple[str, Path]] = []
    if paths.cwd is not None and paths.project_resources_enabled:
        candidates.append(("project", paths.cwd / ".tau" / filename))
    candidates.append(("user", paths.root / filename))

    existing: list[tuple[str, Path]] = []
    for scope, path in candidates:
        try:
            if path.exists():
                existing.append((scope, path))
        except OSError as exc:
            raise ResourceError(
                f"Could not inspect {label} system prompt file {path}: {exc}"
            ) from exc

    if explicit:
        for _scope, path in existing:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="system-prompt",
                    name=label,
                    path=path,
                    severity="info",
                    message="ignored because an explicit startup value takes precedence",
                )
            )
        return None, None
    if not existing:
        return None, None

    selected_scope, selected_path = existing[0]
    try:
        content = selected_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ResourceError(
            f"Could not read {label} system prompt file {selected_path} as UTF-8: {exc}"
        ) from exc

    diagnostics.append(
        ResourceDiagnostic(
            kind="system-prompt",
            name=label,
            path=selected_path,
            severity="info",
            message=f"selected {selected_scope} system prompt file",
        )
    )
    for _scope, path in existing[1:]:
        diagnostics.append(
            ResourceDiagnostic(
                kind="system-prompt",
                name=label,
                path=path,
                message=f"shadowed by higher-precedence file {selected_path}",
            )
        )
    return content, selected_path


def _discover_append_system_prompt_files(
    paths: TauResourcePaths,
    *,
    diagnostics: list[ResourceDiagnostic],
) -> tuple[tuple[str, ...], tuple[Path, ...]]:
    """Read every append file in broad-to-specific order."""
    candidates: list[tuple[str, Path]] = [("user", paths.root / "APPEND_SYSTEM.md")]
    if paths.cwd is not None and paths.project_resources_enabled:
        candidates.append(("project", paths.cwd / ".tau" / "APPEND_SYSTEM.md"))

    contents: list[str] = []
    selected_paths: list[Path] = []
    seen_paths: set[Path] = set()
    for scope, path in candidates:
        try:
```

## Phase 17 & 17.5：TUI 自动补全与 Transcript 视觉折行

### 17.1 纯函数补全引擎：`src/tau_coding/tui/autocomplete.py`

延续 Phase 12 的“UI 只是壳，逻辑全纯化”哲学，Tau 把所有自动补全算法做成了一个**纯函数 `build_completion_state(text, ...)`**：你给它输入框里的字符串和候选列表，它返回一个不可变的 `CompletionState`，完全不知道 Textual 是谁。

它一口气优雅支持了五类日常高频补全，并且排序极具人情味：
1. **斜杠命令（`/`）**：直接前缀匹配（如 `/res` → `/resume`）永远排在 `search_terms` 语义兜底（如 `/res` → `/new("reset")`）前面；
2. **技能（`/skill:`）**：补全技能名时，**绝不吞掉**光标后面用户已经打好的指令正文；
3. **提示词模板（`/<template>`）**：顺带提示需要填哪些参数；
4. **命令参数**：如 `/theme `、`/model `、`/export --format ` 的动态候选项；
5. **`@` 文件引用**：自动跳过 `.git`、`node_modules`、`__pycache__` 等巨无霸噪音目录，且在 TUI 中设计为 `Tab` 接受补全、`Enter` 直接发送原文本，彻底杜绝“本来只想发个邮箱地址或 `@装饰器`，一按回车却误插入了文件名”的恼人误触！

**源码：`src/tau_coding/tui/autocomplete.py`（L34–L177 · CompletionState 与 build_completion_state 纯补全核心）**

```python
class CompletionOption:
    """A possible argument completion value with optional picker metadata."""

    value: str
    description: str | None = None


class CompletionKind(StrEnum):
    """Source of a prompt completion and its Enter-key behavior."""

    COMMAND = "command"
    PROMPT_TEMPLATE = "prompt_template"
    SKILL = "skill"
    ARGUMENT = "argument"
    FILE_REFERENCE = "file_reference"
    SHELL_PATH = "shell_path"


@dataclass(frozen=True, slots=True)
class CompletionItem:
    """One selectable prompt completion."""

    display: str
    replacement: str
    start: int
    end: int
    kind: CompletionKind
    description: str | None = None
    category: str | None = None

    def apply(self, text: str) -> str:
        """Apply this completion to input text."""
        return f"{text[: self.start]}{self.replacement}{text[self.end :]}"

    def cursor_after_apply(self) -> int:
        """Return the cursor offset just after the applied replacement."""
        return self.start + len(self.replacement)


@dataclass(frozen=True, slots=True)
class CompletionState:
    """Current autocomplete state for the prompt input."""

    items: tuple[CompletionItem, ...] = ()
    selected_index: int = 0

    @property
    def selected(self) -> CompletionItem | None:
        """Return the currently selected completion item."""
        if not self.items:
            return None
        return self.items[self.selected_index]

    def select_next(self) -> CompletionState:
        """Return a state with the next item selected."""
        if not self.items:
            return self
        return CompletionState(
            items=self.items,
            selected_index=(self.selected_index + 1) % len(self.items),
        )

    def select_previous(self) -> CompletionState:
        """Return a state with the previous item selected."""
        if not self.items:
            return self
        return CompletionState(
            items=self.items,
            selected_index=(self.selected_index - 1) % len(self.items),
        )


# [中文注释] 【核心引擎】纯函数补全匹配与排序：支持斜杠命令、技能、模板、参数与 @ 文件引用
def build_completion_state(
    text: str,
    *,
    cursor: int | None = None,
    command_registry: CommandRegistry,
    skills: Sequence[Skill],
    prompt_templates: Sequence[PromptTemplate],
    model_names: Sequence[str] = (),
    provider_names: Sequence[str] = (),
    thinking_levels: Sequence[str] = (),
    theme_names: Sequence[str] = (),
    session_ids: Sequence[str] = (),
    session_options: Sequence[CompletionOption] = (),
    cwd: Path | None = None,
) -> CompletionState:
    """Build autocomplete suggestions for the current prompt text."""
    cursor = len(text) if cursor is None else max(0, min(cursor, len(text)))
    if not text.startswith("/") or text.startswith("//"):
        if cwd is not None:
            shell_completions = _shell_path_completions(text=text, cursor=cursor, cwd=cwd)
            if shell_completions is not None:
                return CompletionState(shell_completions)
            return CompletionState(_file_reference_completions(text=text, cursor=cursor, cwd=cwd))
        return CompletionState()

    token_end = _first_token_end(text)
    token = text[:token_end]
    has_argument_text = token_end < len(text)
    if token.startswith("/skill:"):
        if has_argument_text and _matches_skill_command(token, skills):
            # Skill arguments are prompt text, so @ file references stay available.
            if cwd is not None:
                return CompletionState(
                    _file_reference_completions(text=text, cursor=cursor, cwd=cwd)
                )
            return CompletionState()
        return CompletionState(_skill_completions(token=token, token_end=token_end, skills=skills))

    if ":" in token:
        return CompletionState()

    argument_completions = _command_argument_completions(
        text=text,
        token_end=token_end,
        model_names=model_names,
        provider_names=provider_names,
        thinking_levels=thinking_levels,
        theme_names=theme_names,
        session_ids=session_ids,
        session_options=session_options,
    )
    if argument_completions is not None:
        return CompletionState(argument_completions)

    if has_argument_text and _matches_prompt_template_command(token, prompt_templates):
        if cwd is not None:
            return CompletionState(_file_reference_completions(text=text, cursor=cursor, cwd=cwd))
        return CompletionState()

    if has_argument_text and _matches_registered_command(token, command_registry):
        return CompletionState()

    return CompletionState(
        _command_completions(
            token=token,
            token_end=token_end,
            registry=command_registry,
            prompt_templates=prompt_templates,
        )
    )


```

### 17.2 Phase 17.5：无前缀块状对话流与折行选区模型

在 Phase 17.5（`dev-notes/architecture/phase-17-5-transcript-wrapping.md`）中，Tau 对终端对话区做了一次立竿见影的视觉升级：

- **告别冗余 `you:` / `assistant:` 前缀**：改用 Pi 风格的独立着色块（按 `user` / `assistant` / `tool` / `status` / `error` 五种角色区分底色与左边框），把宝贵的水平宽度全部还给正文与代码。
- **独立可复制卡片**：从一整块 `RichLog` 升级为 `VerticalScroll` + 每条消息独立的 `TranscriptMessageWidget`，鼠标拖选复制某段代码时，再也不会意外把整屏几百行历史全选中。
- **智能折行（`overflow="fold"`）**：自然语言随窗口缩放自动重排，超长 URL 或无空格 Token 强制折行不撑破边框。

### 17.3 实战示例：编程测试斜杠命令注册与自动补全排序

下面 20 行脚本不启动任何终端界面，直接验证 `CommandRegistry` 与 `build_completion_state` 的智能排序与 `search_terms` 兜底推荐：

```python
from tau_coding.commands import create_default_command_registry
from tau_coding.tui.autocomplete import build_completion_state

registry = create_default_command_registry()

# 1. 验证输入 "/res" 时，直接匹配 /resume 排在 search_term 匹配 /new("reset") 之前
state_slash = build_completion_state(
    "/res",
    commands=registry.list_commands(),
    skills=[],
    prompt_templates=[],
)
print("输入 '/res' 的补全候选:")
for item in state_slash.items:
    print(f"  {item.label:<14} -> 插入: {item.insert_text}  ({item.description})")

# 2. 验证输入 "/clear" 时，通过 search_term 智能推荐 /new
state_clear = build_completion_state(
    "/clear",
    commands=registry.list_commands(),
    skills=[],
    prompt_templates=[],
)
print("\n输入 '/clear' 的补全候选:", [i.insert_text for i in state_clear.items])
```

第四篇把 Tau 打造成了一个真正工程可用、容错稳健、交互顺手的开发工具。第五篇将进入“多模型生产治理”：Provider 配置目录、OAuth/密钥凭证库、项目上下文自动发现、精确上下文 Token 核算、跨厂商思考模式控制以及独立 HTML 会话导出。

## Phase 14, 15 & 17 深入专题：会话归档索引、内置斜杠命令处理器与 `@` 文件补全

### 14.3 会话索引持久化、归档与搜索（`session_manager.py` 后半段）

注意这里一个很温和的数据安全理念——**“归档代替物理删除”**。当用户在 `/resume` 里清理旧会话时，`SessionManager` 默认把会话标记为 `archived=True` 藏起来，而保留磁盘上的原始 `.jsonl`，防止误删珍贵的调试记录；同时用原子写回更新索引文件。精读后半段核心源码：

**源码：`src/tau_coding/session_manager.py`（L326–L534 · 会话搜索、归档切换、索引落盘与时间戳快照去重）**

```python
            with suppress(OSError):
                record.path.unlink(missing_ok=True)
            raise

    def prepare_session(
        self,
        *,
        cwd: Path,
        model: str,
        provider_name: str | None = None,
        inference_provider: str | None = None,
        inference_provider_mode: InferenceProviderMode | None = None,
        title: str | None = None,
        session_id: str | None = None,
    ) -> CodingSessionRecord:
        """Return metadata for a session without adding it to the resume index."""
        now = time()
        resolved_cwd = cwd.resolve()
        record_id = uuid4().hex if session_id is None else session_id
        validate_session_id(record_id)
        project_session_dir = self.paths.project_session_dir(resolved_cwd)
        default_session_id = f"default-{project_session_dir.name}"
        if record_id.casefold() == default_session_id.casefold():
            raise ValueError(f"Session id is reserved: {record_id}")
        path = project_session_dir / f"{record_id}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        return CodingSessionRecord(
            id=record_id,
            path=path,
            cwd=resolved_cwd,
            model=model,
            provider_name=provider_name,
            inference_provider=inference_provider,
            inference_provider_mode=(
                inference_provider_mode
                or ("fixed" if inference_provider is not None else "automatic")
            ),
            title=title,
            created_at=now,
            updated_at=now,
        )

    def index_session(self, record: CodingSessionRecord) -> CodingSessionRecord:
        """Add a prepared session record to the resume index."""
        self._upsert(record)
        return record

    def get_or_create_default_session(
        self, *, cwd: Path, model: str, provider_name: str | None = None
    ) -> CodingSessionRecord:
        """Return the default project session, creating an index record when needed."""
        resolved_cwd = cwd.resolve()
        project_hash = self.paths.project_session_dir(resolved_cwd).name
        session_id = f"default-{project_hash}"
        existing = self.get_session(session_id)
        if existing is not None:
            return existing

        now = time()
        path = self.paths.default_session_path(resolved_cwd)
        record = CodingSessionRecord(
            id=session_id,
            path=path,
            cwd=resolved_cwd,
            model=model,
            provider_name=provider_name,
            title="Default session",
            created_at=now,
            updated_at=now,
        )
        self._upsert(record)
        return record

    def touch_session(
        self,
        session_id: str,
        *,
        model: str | None = None,
        provider_name: str | None = None,
        inference_provider: str | None = None,
        inference_provider_mode: InferenceProviderMode | None = None,
        preserve_inference_provider: bool = True,
        title: str | None = None,
        cwd: Path | None = None,
    ) -> CodingSessionRecord | None:
        """Update a session's last-used metadata; ``cwd`` is a lookup hint."""
        existing = self.get_session(session_id, cwd=cwd)
        if existing is None:
            return None
        updated = CodingSessionRecord(
            id=existing.id,
            path=existing.path,
            cwd=existing.cwd,
            model=model or existing.model,
            provider_name=provider_name if provider_name is not None else existing.provider_name,
            inference_provider=(
                existing.inference_provider if preserve_inference_provider else inference_provider
            ),
            inference_provider_mode=(
                existing.inference_provider_mode
                if preserve_inference_provider or inference_provider_mode is None
                else inference_provider_mode
            ),
            title=title if title is not None else existing.title,
            created_at=existing.created_at,
            updated_at=time(),
        )
        self._upsert(updated)
        return updated

    def _read_index(self, path: Path) -> list[CodingSessionRecord]:
        stamp = _index_stamp(path)
        if stamp is None:
            _INDEX_CACHE.pop(path, None)
            return []
        cached = _INDEX_CACHE.get(path)
        if cached is not None and cached.stamp == stamp:
            return list(cached.records)

        records: list[CodingSessionRecord] = []
        # Split on newlines only: str.splitlines() would also split on characters
        # like U+2028 that appear unescaped inside JSON string values.
        for line in path.read_text(encoding="utf-8").split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            model = SessionRecordModel.model_validate_json(stripped)
            records.append(CodingSessionRecord.from_model(model))
        _INDEX_CACHE[path] = _IndexSnapshot(stamp=stamp, records=tuple(records))
        return records

    def _read_project_records(self, cwd: Path) -> list[CodingSessionRecord]:
        resolved_cwd = cwd.resolve()
        records = self._read_index(self.project_index_path(resolved_cwd))
        records.extend(
            record for record in self._read_index(self.index_path) if record.cwd == resolved_cwd
        )
        return _deduplicate_records(records)

    def _read_all_records(self) -> list[CodingSessionRecord]:
        records = self._read_index(self.index_path)
        for index_path in self._project_index_paths():
            records.extend(self._read_index(index_path))
        return _deduplicate_records(records)

    def _project_index_paths(self) -> list[Path]:
        # Listing project directories directly avoids `glob("*/index.jsonl")`,
        # which scans every project directory's contents on each call.
        try:
            entries = list(os.scandir(self.paths.sessions_dir))
        except (FileNotFoundError, NotADirectoryError):
            return []
        return [Path(entry.path) / "index.jsonl" for entry in entries if entry.is_dir()]

    def _write_index(self, path: Path, records: list[CodingSessionRecord]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        content = "\n".join(record.to_model().model_dump_json() for record in records)
        if content:
            content += "\n"
        path.write_text(content, encoding="utf-8")
        # Seed the cache with what was just written: two writes inside one
        # filesystem timestamp tick can leave the stamp unchanged.
        stamp = _index_stamp(path)
        if stamp is None:
            _INDEX_CACHE.pop(path, None)
        else:
            _INDEX_CACHE[path] = _IndexSnapshot(stamp=stamp, records=tuple(records))

    def _upsert(self, record: CodingSessionRecord) -> None:
        path = self.project_index_path(record.cwd)
        records = [item for item in self._read_index(path) if item.id != record.id]
        records.append(record)
        self._write_index(path, records)

    def _remove(self, record: CodingSessionRecord) -> None:
        self._remove_from_index(self.project_index_path(record.cwd), record.id)

    def _remove_from_index(self, path: Path, session_id: str) -> None:
        records = [item for item in self._read_index(path) if item.id != session_id]
        self._write_index(path, records)

    def _add_to_archive(self, records: list[CodingSessionRecord]) -> None:
        archived = [
            item
            for item in _deduplicate_records(self._read_index(self.archive_index_path))
            if all(item.id != record.id for record in records)
        ]
        archived.extend(records)
        self._write_index(self.archive_index_path, archived)

    def _remove_from_archive(self, session_id: str) -> None:
        self._remove_from_index(self.archive_index_path, session_id)


def _index_stamp(path: Path) -> tuple[int, int, int] | None:
    try:
        stat = path.stat()
    except (FileNotFoundError, NotADirectoryError):
        return None
    return (stat.st_mtime_ns, stat.st_size, stat.st_ino)


def _deduplicate_records(records: list[CodingSessionRecord]) -> list[CodingSessionRecord]:
    by_id: dict[str, CodingSessionRecord] = {}
    for record in records:
        existing = by_id.get(record.id)
        if existing is None or record.updated_at >= existing.updated_at:
            by_id[record.id] = record
    return list(by_id.values())
```

### 15.3 内置斜杠命令处理器全览（`commands.py` L420–L680）

下面这段源码是学习“如何用声明式 `CommandResult` 驱动 UI”的绝佳参考。仔细看 `/compact`、`/export`、`/resume`、`/model`、`/tree`、`/system` 这些命令处理器：它们全都干干净净地只调用 `ctx.session` 上的窄协议方法，不碰任何界面细节：

**源码：`src/tau_coding/commands.py`（L420–L675 · 内置斜杠命令处理器核心实现）**

```python
def _help_command(context: CommandContext) -> CommandResult:
    lines = ["Available commands:"]
    for command in context.registry.list_commands():
        lines.append(f"{command.usage}\t{command.description}")
    return CommandResult(handled=True, message="\n".join(lines))


def _exit_command(context: CommandContext) -> CommandResult:
    return CommandResult(handled=True, exit_requested=True, message="Exiting session.")


def _new_command(context: CommandContext) -> CommandResult:
    return CommandResult(handled=True, new_session_requested=True)


def _compact_command(context: CommandContext) -> CommandResult:
    return CommandResult(
        handled=True,
        compact_summary=context.args.strip(),
    )


def _export_command(context: CommandContext) -> CommandResult:
    try:
        export_format, destination = _parse_export_args(context.args)
    except ValueError as exc:
        return CommandResult(handled=True, message=str(exc))
    return CommandResult(
        handled=True,
        export_requested=True,
        export_destination=destination,
        export_format=export_format,
    )


def _status_command(context: CommandContext) -> CommandResult:
    session = context.session
    context_usage = getattr(session, "context_usage", None)
    lines = [
        f"Model: {session.model}",
        f"Provider: {session.provider_name}",
        f"CWD: {session.cwd}",
        f"Tools: {len(session.tools)}",
        f"Skills: {len(session.skills)}",
        f"Prompt templates: {len(session.prompt_templates)}",
        f"Context files: {len(session.context_files)}",
        f"Estimated context tokens: {session.context_token_estimate}",
        f"Context window: {session.context_window_tokens}",
    ]
    if session.provider_name == "huggingface":
        route = getattr(session, "inference_provider", None)
        mode = getattr(session, "inference_provider_mode", "fixed" if route else "automatic")
        if mode == "automatic":
            route_status = f"automatic (last observed {route})" if route else "automatic"
        else:
            route_status = f"{route} (fixed)" if route else "fixed"
        lines.append(f"Hugging Face inference provider: {route_status}")
    context_window_source = getattr(session, "context_window_source", None)
    if context_window_source:
        lines.append(f"Context window source: {context_window_source}")
    discovery_error = getattr(session, "model_limits_discovery_error", None)
    if discovery_error:
        lines.append(f"Model limit discovery: unavailable ({discovery_error})")
    if context_usage is not None:
        if context_usage.uses_provider_usage:
            lines.append(
                "Context token basis: "
                f"provider={context_usage.provider_tokens}, "
                f"estimated trailing={context_usage.trailing_tokens}",
            )
        else:
            lines.append(
                "Context token breakdown: "
                f"system={context_usage.system_tokens}, "
                f"messages={context_usage.message_tokens}, "
                f"tools={context_usage.tool_tokens}",
            )
    lines.extend(_thinking_status_lines(session))
    lines.append(f"Resource diagnostics: {len(session.resource_diagnostics)}")
    if session.auto_compact_token_threshold is not None:
        lines.append(f"Auto compact threshold: {session.auto_compact_token_threshold}")
    if session.session_id is not None:
        lines.append(f"Session: {session.session_id}")
    if session.session_title:
        lines.append(f"Session name: {session.session_title}")
    return CommandResult(handled=True, message="\n".join(lines))


def _system_command(context: CommandContext) -> CommandResult:
    if context.args:
        return CommandResult(handled=True, message="Usage: /system")
    inspection = getattr(context.session, "system_prompt_inspection", None)
    if inspection is None:
        inspection = SystemPromptInspection(
            text=context.session.system_prompt,
            sources=(
                SystemPromptSource(
                    kind="runtime",
                    label="Effective system prompt",
                    source="active Tau session",
                    content=context.session.system_prompt,
                ),
            ),
        )
    return CommandResult(
        handled=True,
        message=format_system_prompt_inspection(inspection),
        system_prompt_inspection=inspection,
    )


def _hotkeys_command(context: CommandContext) -> CommandResult:
    lines = [
        "Common keyboard shortcuts:",
        "- Enter: submit prompt (or queue steering while running)",
        "- Shift+Enter: insert newline",
        "- Alt+Enter: queue follow-up while running",
        "- Alt+Up: restore queued messages to editor without cancelling",
        "- Esc: send queued steering now, or cancel active run",
        "- Ctrl+K: open slash-command completions",
        "- Ctrl+R: open session picker",
        "- Ctrl+P / Shift+Ctrl+P: cycle scoped models forward / backward",
        "- Shift+Tab: cycle thinking mode",
        "- Ctrl+T: toggle thinking tokens",
        "- Ctrl+O: collapse or expand tool output",
        "- Ctrl+C: copy selection, clear prompt input, or quit when empty",
        "- Ctrl+D: quit",
    ]
    return CommandResult(handled=True, message="\n".join(lines))


def _skills_command(context: CommandContext) -> CommandResult:
    if context.args:
        return CommandResult(handled=True, message="Usage: /skills")
    return CommandResult(handled=True, skills_picker_requested=True)


def _resources_command(context: CommandContext) -> CommandResult:
    session = context.session
    lines = [
        f"Skills: {len(session.skills)}",
        f"Prompt templates: {len(session.prompt_templates)}",
        f"Context files: {len(session.context_files)}",
    ]
    if session.resource_diagnostics:
        lines.append("")
        lines.extend(_format_diagnostics(session.resource_diagnostics))
    else:
        lines.append("Resource diagnostics: none")
    return CommandResult(handled=True, message="\n".join(lines))


def _reload_command(context: CommandContext) -> CommandResult:
    # Reload owns async extension lifecycle hooks, so frontends execute it from
    # their async command path rather than inside this synchronous registry.
    return CommandResult(handled=True, reload_requested=True)


def _context_command(context: CommandContext) -> CommandResult:
    session = context.session
    if not session.context_files:
        lines = ["No project context files loaded."]
        if session.resource_diagnostics:
            lines.append("")
            lines.extend(_format_diagnostics(session.resource_diagnostics, kind="context"))
        return CommandResult(handled=True, message="\n".join(lines))

    lines = ["Active project context files:"]
    lines.extend(f"- {context_file.path}" for context_file in session.context_files)
    if session.resource_diagnostics:
        lines.append("")
        lines.extend(_format_diagnostics(session.resource_diagnostics, kind="context"))
    return CommandResult(handled=True, message="\n".join(lines))


def _skill_command(context: CommandContext) -> CommandResult:
    return CommandResult(
        handled=True,
        message="Use /skill:<name> [request] to expand a loaded skill into your prompt.",
    )


def _prompts_command(context: CommandContext) -> CommandResult:
    if context.args:
        return CommandResult(handled=True, message="Usage: /prompts")
    return CommandResult(handled=True, prompts_picker_requested=True)


def _resume_command(context: CommandContext) -> CommandResult:
    if not context.args:
        return CommandResult(handled=True, resume_picker_requested=True)
    manager = context.session.session_manager
    if manager is None:
        return CommandResult(handled=True, message="Session manager is not available.")
    session_id = context.args.strip()
    if manager.get_session(session_id) is None:
        return CommandResult(handled=True, message=f"Unknown session: {session_id}")
    return CommandResult(
        handled=True,
        resume_session_id=session_id,
    )


def _tree_command(context: CommandContext) -> CommandResult:
    if context.args:
        return CommandResult(handled=True, message="Usage: /tree")
    return CommandResult(handled=True, tree_picker_requested=True)


def _name_command(context: CommandContext) -> CommandResult:
    manager = context.session.session_manager
    session_id = context.session.session_id
    if manager is None or session_id is None:
        return CommandResult(handled=True, message="Session manager is not available.")

    if not context.args:
        record = manager.get_session(session_id)
        title = (
            record.title if record is not None else context.session.session_title
        ) or "Untitled session"
        return CommandResult(
            handled=True,
            message=f"Current session name: {title}\nUsage: /name <new name>",
        )

    try:
        name = _validated_session_name(context.args)
    except ValueError as exc:
        return CommandResult(handled=True, message=str(exc))

    return CommandResult(
        handled=True,
        session_name=name,
        message=f"Session renamed: {name}",
    )


def _format_sessions(context: CommandContext) -> str:
    manager = context.session.session_manager
    if manager is None:
        return "Session manager is not available."

    records = manager.list_sessions(context.session.cwd)
    if not records:
        return "No sessions found."

    lines = ["Indexed sessions:"]
    for record in records:
        lines.append(_format_session_record(record))
    return "\n".join(lines)


def _tools_command(context: CommandContext) -> CommandResult:
    return CommandResult(handled=True, tools_picker_requested=True)


```

### 17.4 `@` 文件引用补全与目录过滤算法（`autocomplete.py` L178–L365）

在拥有几万个文件的真实大仓库里敲 `@src/`，如果用普通的 `Path.rglob("*")` 傻傻遍历，会把 `.git` 和 `node_modules` 全扫一遍，卡死好几秒。留意下面源码如何用 `os.walk` 在遍历过程中**原地剪枝（`dirnames[:] = [...]`）**跳过黑名单目录，并支持补全项目外的相对/绝对路径：

**源码：`src/tau_coding/tui/autocomplete.py`（L178–L365 · @ 文件引用补全、外部路径解析与目录过滤）**

```python
# [中文注释] 【文件补全】扫描项目工作区生成 @path 候选，自动过滤 .git/node_modules 等目录
def _file_reference_completions(*, text: str, cursor: int, cwd: Path) -> tuple[CompletionItem, ...]:
    token = _active_file_reference_token(text, cursor)
    if token is None:
        return ()
    start, end = token
    prefix = text[start + 1 : cursor]
    existing = text[start:end]
    external_completions = _external_file_reference_completions(
        prefix=prefix,
        existing=existing,
        start=start,
        end=end,
        cwd=cwd,
    )
    if external_completions is not None:
        return external_completions

    suggestions: list[CompletionItem] = []
    for path in _iter_file_reference_paths(cwd):
        relative = path.relative_to(cwd).as_posix()
        if prefix.lower() not in relative.lower():
            continue
        display = f"@{relative}{'/' if path.is_dir() else ''}"
        if display == existing:
            continue
        suggestions.append(
            CompletionItem(
                display=display,
                replacement=display,
                start=start,
                end=end,
                kind=CompletionKind.FILE_REFERENCE,
                description="File reference",
            )
        )
        if len(suggestions) >= MAX_FILE_COMPLETIONS:
            break
    return tuple(suggestions)


def _external_file_reference_completions(
    *, prefix: str, existing: str, start: int, end: int, cwd: Path
) -> tuple[CompletionItem, ...] | None:
    if prefix == ".." or prefix.endswith("/.."):
        target = cwd / prefix
        if not target.is_dir():
            return ()
        display = f"@{prefix}/"
        if display == existing:
            return ()
        return (
            CompletionItem(
                display=display,
                replacement=display,
                start=start,
                end=end,
                kind=CompletionKind.FILE_REFERENCE,
                description="File reference",
            ),
        )

    if not prefix.startswith("../"):
        return None

    parent_text, name_prefix = prefix.rsplit("/", 1)
    if any(part in IGNORED_FILE_COMPLETION_DIRS for part in Path(parent_text).parts):
        return ()
    parent_dir = cwd / parent_text
    if not parent_dir.is_dir():
        return ()

    try:
        children = sorted(parent_dir.iterdir(), key=lambda path: path.name.lower())
    except OSError:
        return ()

    suggestions: list[CompletionItem] = []
    for child in children:
        if child.name in IGNORED_FILE_COMPLETION_DIRS:
            continue
        if not child.name.lower().startswith(name_prefix.lower()):
            continue
        display = f"@{parent_text}/{child.name}{'/' if child.is_dir() else ''}"
        if display == existing:
            continue
        suggestions.append(
            CompletionItem(
                display=display,
                replacement=display,
                start=start,
                end=end,
                kind=CompletionKind.FILE_REFERENCE,
                description="File reference",
            )
        )
        if len(suggestions) >= MAX_FILE_COMPLETIONS:
            break
    return tuple(suggestions)


def _active_file_reference_token(text: str, cursor: int) -> tuple[int, int] | None:
    token_start = max(text.rfind(" ", 0, cursor), text.rfind("\n", 0, cursor)) + 1
    at_index = text.rfind("@", token_start, cursor)
    if at_index == -1:
        return None
    end = cursor
    while end < len(text) and not text[end].isspace():
        end += 1
    return at_index, end


def _iter_file_reference_paths(cwd: Path) -> tuple[Path, ...]:
    if not cwd.exists() or not cwd.is_dir():
        return ()
    paths: list[Path] = []
    stack = [cwd]
    while stack:
        directory = stack.pop()
        try:
            children = sorted(directory.iterdir(), key=lambda path: path.name.lower())
        except OSError:
            continue
        for child in children:
            if _is_ignored_file_completion_path(child, cwd=cwd):
                continue
            paths.append(child)
            if child.is_dir():
                stack.append(child)
    return tuple(paths)


def _is_ignored_file_completion_path(path: Path, *, cwd: Path) -> bool:
    try:
        relative_parts = path.relative_to(cwd).parts
    except ValueError:
        return True
    return any(part in IGNORED_FILE_COMPLETION_DIRS for part in relative_parts)


def _shell_path_completions(
    *, text: str, cursor: int, cwd: Path
) -> tuple[CompletionItem, ...] | None:
    prefix_span = _shell_command_prefix_span(text)
    if prefix_span is None:
        return None
    if cursor < prefix_span[1]:
        return ()

    start, end = _active_shell_path_token(text=text, cursor=cursor, command_start=prefix_span[1])
    token = text[start:cursor]
    if not token:
        return ()

    shell_path = _parse_shell_path_token(token)
    if shell_path is None:
        return ()
    parent_text, name_prefix, replacement_prefix = shell_path

    parent_dir = cwd / parent_text if parent_text else cwd
    if not parent_dir.exists() or not parent_dir.is_dir():
        return ()
    if parent_dir != cwd and _is_ignored_file_completion_path(parent_dir, cwd=cwd):
        return ()

    try:
        children = sorted(parent_dir.iterdir(), key=lambda path: path.name.lower())
    except OSError:
        return ()

    suggestions: list[CompletionItem] = []
    for child in children:
        if _is_ignored_file_completion_path(child, cwd=cwd):
            continue
        if not child.name.lower().startswith(name_prefix.lower()):
            continue
        relative = child.relative_to(cwd).as_posix()
        replacement = f"{replacement_prefix}{relative}{'/' if child.is_dir() else ''}"
        if replacement == text[start:end]:
            continue
        suggestions.append(
            CompletionItem(
                display=replacement,
                replacement=replacement,
                start=start,
                end=end,
                kind=CompletionKind.SHELL_PATH,
                description="Directory" if child.is_dir() else "File",
            )
```


---

# 第五篇：多模型配置、上下文治理与思考控制

> **PART 5 · PROVIDERS, CONTEXT GOVERNANCE & THINKING** — Phase 18 – Phase 20.4：配置驱动的 Provider 目录与凭证隔离、祖先目录 AGENTS.md 发现与热重载、精确上下文计量、跨厂商思考控制与会话导出


## Phase 18：Provider 配置基础、目录与凭证管理

> [!NOTE] **衔接第一篇：这一章如何把配置变成 Phase 2 的 `ModelProvider`？**
> 在第一篇里，我们是手动 `FakeProvider(...)` 传给大脑的。到了真实生产环境，用户会同时配置 Claude、GPT、Gemini、OpenRouter 甚至本地 llama.cpp。Phase 18 的核心就是打造一条**“安全配置 → 独立密钥库 → 统一工厂 `create_model_provider()`”**的流水线，最终吐出一个干净的 `tau_ai.ModelProvider` 实例交给大脑！

### 18.1 设计动机：把“模型怎么连”和“密钥放哪里”彻底物理隔离

新手最常踩的安全大坑，是把 `base_url`、`model_name` 和 `api_key` 统统塞进同一个 `config.json`。结果一想把配置文件分享给同事或者同步进 dotfiles 仓库，API Key 就直接明文泄露了！

Phase 18 在 `tau_coding` 建立了一套教科书级的**三层模型治理体系**：

| 层级 | 文件 / 模块 | 存放什么内容 | 能否提交 Git / 分享？ |
| :--- | :--- | :--- | :--- |
| **1. 模型能力目录** | `provider_catalog.py` & `models_dev.py` | 上下文窗口大小、是否支持视觉/思考、阶梯单价（`ModelCostTier`） | 公开只读元数据 |
| **2. 用户连接配置** | `~/.tau/providers.json`（`provider_config.py`） | 默认模型、自定义代理 URL、超时与重试参数，**零明文密钥** | 可安全备份分享 |
| **3. 独立私有凭证库** | `~/.tau/credentials.json`（`credentials.py`） | API Key 与 OAuth Token，优先回退环境变量，文件权限锁死 `0o600` | 严禁分享，严格隔离 |

### 18.2 核心源码精讲：目录、配置与凭证隔离

先看 `src/tau_coding/provider_catalog.py` 中的阶梯定价（为什么需要阶梯定价？因为像 Claude / Gemini 在超过 200K 上下文后，单价会跳涨到更高档位！）：

**源码：`src/tau_coding/provider_catalog.py`（L32–L111 · ModelCostTier 阶梯定价与内置 Provider 目录）**

```python
# [中文注释] 【阶梯定价】按输入 Token 阈值分段定义模型单价，精确核算长上下文费用
class ModelCostTier:
    """Model rates that apply up to an optional input-token limit."""

    cost: dict[str, float]
    max_input_tokens: int | None = None


@dataclass(frozen=True, slots=True)
class ModelCatalogMetadata:
    """Provider-catalog metadata for a single model."""

    name: str | None = None
    api: ProviderApi | None = None
    base_url: str | None = None
    reasoning: bool | None = None
    input: tuple[ModelInput, ...] = ()
    cost: dict[str, float] | None = None
    cost_tiers: tuple[ModelCostTier, ...] = ()
    context_window: int | None = None
    max_tokens: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    compat: dict[str, JSONValue] = field(default_factory=dict)
    thinking_level_map: ThinkingLevelMap = field(default_factory=dict)


# [中文注释] 【费用计算】根据当前输入规模匹配对应阶梯费率计算单次请求成本
def model_cost_for_input_tokens(
    metadata: ModelCatalogMetadata,
    input_tokens: int,
) -> dict[str, float] | None:
    """Return model rates for an input size, falling back to the flat base cost."""
    if not isinstance(input_tokens, int) or isinstance(input_tokens, bool) or input_tokens < 0:
        raise ValueError("input_tokens must be a non-negative integer")
    for tier in metadata.cost_tiers:
        if tier.max_input_tokens is None or input_tokens <= tier.max_input_tokens:
            return dict(tier.cost)
    return dict(metadata.cost) if metadata.cost is not None else None


@dataclass(frozen=True, slots=True)
class ProviderCatalogEntry:
    """A built-in provider Tau can present during login."""

    name: str
    display_name: str
    kind: ProviderKind
    base_url: str
    api_key_env: str
    credential_name: str | None
    models: tuple[str, ...]
    default_model: str
    docs_url: str
    api: ProviderApi | None = None
    context_windows: dict[str, int] | None = None
    headers: dict[str, str] = field(default_factory=dict)
    compat: dict[str, JSONValue] = field(default_factory=dict)
    model_metadata: dict[str, ModelCatalogMetadata] = field(default_factory=dict)
    thinking_levels: tuple[ThinkingLevel, ...] | None = None
    thinking_models: tuple[str, ...] = ()
    thinking_default: ThinkingLevel | None = None
    thinking_parameter: ThinkingParameter | None = None
    removed_models: tuple[str, ...] = ()
    auth_methods: tuple[AuthMethod, ...] = ("api_key",)


def _load_builtin_catalog() -> tuple[ProviderCatalogEntry, ...]:
    # Imported lazily: catalog_loader imports ProviderCatalogEntry from this module.
    from tau_coding.catalog_loader import builtin_catalog

    return builtin_catalog()


BUILTIN_PROVIDER_CATALOG: tuple[ProviderCatalogEntry, ...] = _load_builtin_catalog()


def builtin_provider_entry(name: str) -> ProviderCatalogEntry | None:
    """Return a built-in catalog entry by provider name."""
    for entry in BUILTIN_PROVIDER_CATALOG:
        if entry.name == name:
            return entry
    return None
```

再看 `src/tau_coding/provider_config.py` 中的配置数据模型（注意不同厂商协议的差异被规整为清晰的配置类）：

**源码：`src/tau_coding/provider_config.py`（L69–L187 · ProviderModelMetadata 与 OpenAICompatibleProviderConfig）**

```python
# [中文注释] 【能力元数据】描述模型上下文窗口、视觉支持、思考等级列表与费率
class ProviderModelMetadata:
    """Runtime metadata for one configured model."""

    name: str | None = None
    api: ProviderApi | None = None
    base_url: str | None = None
    reasoning: bool | None = None
    input: tuple[str, ...] = ()
    cost: dict[str, float] = field(default_factory=dict)
    cost_tiers: tuple[ModelCostTier, ...] = ()
    context_window: int | None = None
    max_tokens: int | None = None
    headers: dict[str, str] = field(default_factory=dict)
    compat: dict[str, Any] = field(default_factory=dict)
    thinking_level_map: dict[ThinkingLevel, str | None] = field(default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        """Serialize this model metadata to JSON-compatible data."""
        return {
            "name": self.name,
            "api": self.api,
            "base_url": self.base_url,
            "reasoning": self.reasoning,
            "input": list(self.input),
            "cost": dict(self.cost),
            "cost_tiers": [
                {
                    **(
                        {"max_input_tokens": tier.max_input_tokens}
                        if tier.max_input_tokens is not None
                        else {}
                    ),
                    **tier.cost,
                }
                for tier in self.cost_tiers
            ],
            "context_window": self.context_window,
            "max_tokens": self.max_tokens,
            "headers": dict(self.headers),
            "compat": dict(self.compat),
            "thinking_level_map": dict(self.thinking_level_map),
        }


@dataclass(frozen=True, slots=True)
# [中文注释] 【厂商配置】OpenAI 及兼容端点持久化配置（严禁存明文 API Key）
class OpenAICompatibleProviderConfig:
    """Durable settings for one OpenAI-compatible provider."""

    name: str
    base_url: str = DEFAULT_OPENAI_COMPATIBLE_BASE_URL
    api: ProviderApi = "openai-completions"
    api_key_env: str = "OPENAI_API_KEY"
    credential_name: str | None = None
    models: tuple[str, ...] = (DEFAULT_MODEL,)
    default_model: str = DEFAULT_MODEL
    context_windows: dict[str, int] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    compat: dict[str, Any] = field(default_factory=dict)
    model_metadata: dict[str, ProviderModelMetadata] = field(default_factory=dict)
    timeout_seconds: float = DEFAULT_OPENAI_COMPATIBLE_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRIES
    max_retry_delay_seconds: float = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRY_DELAY_SECONDS
    thinking_levels: tuple[ThinkingLevel, ...] | None = None
    thinking_models: tuple[str, ...] = ()
    thinking_default: ThinkingLevel | None = None
    thinking_parameter: ThinkingParameter | None = None
    thinking_defaults: dict[str, ThinkingLevel] = field(default_factory=dict)
    inference_providers: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_provider_numbers(
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            max_retry_delay_seconds=self.max_retry_delay_seconds,
        )
        _validate_context_windows(self.context_windows)
        _validate_model_metadata(self.models, self.model_metadata)
        _validate_json_object(self.compat, "Provider compat")
        _validate_thinking_config(
            thinking_levels=self.thinking_levels,
            thinking_models=self.thinking_models,
            thinking_default=self.thinking_default,
            thinking_parameter=self.thinking_parameter,
        )
        _validate_thinking_defaults(self.thinking_defaults)
        _validate_inference_providers(self.name, self.models, self.inference_providers)

    def to_json(self) -> dict[str, Any]:
        """Serialize this provider config to JSON-compatible data."""
        return {
            "name": self.name,
            "type": "openai-compatible",
            "base_url": self.base_url,
            "api": self.api,
            "api_key_env": self.api_key_env,
            "credential_name": self.credential_name,
            "models": list(self.models),
            "default_model": self.default_model,
            "context_windows": dict(self.context_windows),
            "headers": dict(self.headers),
            "compat": dict(self.compat),
            "model_metadata": {
                model: metadata.to_json() for model, metadata in self.model_metadata.items()
            },
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "max_retry_delay_seconds": self.max_retry_delay_seconds,
            "thinking_levels": (
                list(self.thinking_levels) if self.thinking_levels is not None else None
            ),
            "thinking_models": list(self.thinking_models),
            "thinking_default": self.thinking_default,
            "thinking_parameter": self.thinking_parameter,
            "thinking_defaults": dict(self.thinking_defaults),
            "inference_providers": dict(self.inference_providers),
        }


@dataclass(frozen=True, slots=True)
```

**源码：`src/tau_coding/provider_config.py`（L349–L385 · ProviderSettings 与 ProviderSelection）**

```python
# [中文注释] 【总配置】管理 ~/.tau/providers.json 全部厂商列表与默认选中项
class ProviderSettings:
    """Tau provider settings loaded from Tau home."""

    default_provider: str = DEFAULT_PROVIDER_NAME
    providers: tuple[ProviderConfig, ...] = field(
        default_factory=lambda: builtin_provider_configs()
    )
    scoped_models: tuple[ScopedModelConfig, ...] = ()

    def get_provider(self, name: str | None = None) -> ProviderConfig:
        """Return a configured provider by name."""
        target = name or self.default_provider
        for provider in self.providers:
            if provider.name == target:
                return provider
        raise ProviderConfigError(f"Unknown provider: {target}")

    def to_json(self) -> dict[str, Any]:
        """Serialize runtime preferences to JSON-compatible data."""
        return {
            "schema_version": PROVIDER_SETTINGS_SCHEMA_VERSION,
            "default_provider": self.default_provider,
            "provider_preferences": {
                provider.name: _provider_preference_to_json(provider) for provider in self.providers
            },
            "scoped_models": [model.to_json() for model in self.scoped_models],
        }


@dataclass(frozen=True, slots=True)
class ProviderSelection:
    """Resolved provider/model selection for a Tau run."""

    provider: ProviderConfig
    model: str


```

> [!TIP] **🐍 Python / 工程加油站：Python / 系统安全加油站：原子写回 + `0o600` 权限锁定**
> 看 `credentials.py` 时，留意两个关键安全细节：① 创建/写回凭证文件时强制设权限为 `0o600`（在 Unix 权限里表示“仅文件所有者可读写，同组与其他用户连偷看一眼都不行”）；② 写入时先写临时文件再 `os.replace()` 原子覆盖，哪怕写盘瞬间进程崩掉，老凭证文件依然完好无损。

**源码：`src/tau_coding/credentials.py`（L20–L169 · OAuthCredential、ApiKeyCredential 与 FileCredentialStore）**

```python
class OAuthCredential:
    """Refreshable OAuth credential persisted under Tau home.

    ``account_id`` remains optional so legacy OpenAI Codex credentials load
    unchanged while device-code providers can persist only the metadata they
    actually receive. Provider-specific, non-secret values live in ``metadata``.
    """

    access: str
    refresh: str
    expires: int
    account_id: str | None = None
    metadata: dict[str, JSONValue] = field(default_factory=dict)

    def to_json(self) -> dict[str, JSONValue]:
        """Serialize this OAuth credential to JSON-compatible data."""
        result: dict[str, JSONValue] = {
            "type": "oauth",
            "access": self.access,
            "refresh": self.refresh,
            "expires": self.expires,
        }
        if self.account_id is not None:
            result["account_id"] = self.account_id
        if self.metadata:
            result["metadata"] = dict(self.metadata)
        return result


@dataclass(frozen=True, slots=True)
class ApiKeyCredential:
    """API-key credential persisted under Tau home."""

    key: str

    def to_json(self) -> dict[str, JSONValue]:
        """Serialize this API key credential to JSON-compatible data."""
        return {"type": "api_key", "key": self.key}


type StoredCredential = str | ApiKeyCredential | OAuthCredential
type StoredCredentialKind = Literal["api_key", "oauth"]


class CredentialStore(Protocol):
    """Mutable credential-store operations used by setup integrations."""

    def get(self, name: str) -> str | None: ...

    def set(self, name: str, value: str) -> None: ...

    def delete(self, name: str) -> None: ...

    def names(self, *, prefix: str | None = None) -> tuple[str, ...]: ...


# [中文注释] 【私有凭证库】以 0o600 权限原子读写 ~/.tau/credentials.json，隔离敏感密钥
class FileCredentialStore:
    """Small JSON-backed provider credential store under Tau home."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or credentials_path()

    def get(self, name: str) -> str | None:
        """Return a stored API-key credential value by name."""
        credential = self._load().get(name)
        if isinstance(credential, str):
            return credential
        if isinstance(credential, ApiKeyCredential):
            return credential.key
        return None

    def set(self, name: str, value: str) -> None:
        """Store an API-key credential value by name."""
        name = _validate_credential_name(name)
        value = value.strip()
        if not value:
            raise CredentialStoreError("Credential value must not be empty")
        data = self._load()
        data[name] = value
        self._save(data)

    def set_api_key(self, name: str, value: str) -> None:
        """Store an API-key credential value by name."""
        self.set(name, value)

    def get_oauth(self, name: str) -> OAuthCredential | None:
        """Return a stored OAuth credential by name."""
        credential = self._load().get(name)
        if isinstance(credential, OAuthCredential):
            return credential
        return None

    def set_oauth(self, name: str, credential: OAuthCredential) -> None:
        """Store a refreshable OAuth credential by name."""
        name = _validate_credential_name(name)
        _validate_oauth_credential(credential)
        data = self._load()
        data[name] = credential
        self._save(data)

    def delete(self, name: str) -> None:
        """Delete a stored credential value by name."""
        data = self._load()
        data.pop(name, None)
        self._save(data)

    def names(self, *, prefix: str | None = None) -> tuple[str, ...]:
        """Return credential names without exposing their values."""
        names = tuple(sorted(self._load()))
        if prefix is None:
            return names
        return tuple(name for name in names if name.startswith(prefix))

    def _load(self) -> dict[str, StoredCredential]:
        if not self.path.exists():
            return {}
        raw = loads(self.path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise CredentialStoreError("Tau credentials must be a JSON object")
        credentials: dict[str, StoredCredential] = {}
        for key, value in raw.items():
            if not isinstance(key, str):
                raise CredentialStoreError("Tau credential names must be strings")
            credentials[key] = _credential_from_json(value)
        return credentials

    def _save(self, data: dict[str, StoredCredential]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        raw = {key: _credential_to_json(value) for key, value in data.items()}
        content = dumps(raw, indent=2, sort_keys=True) + "\n"
        temporary_path: Path | None = None
        try:
            with NamedTemporaryFile(
                "w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=f".{self.path.name}.",
                delete=False,
            ) as handle:
                temporary_path = Path(handle.name)
                temporary_path.chmod(0o600)
                handle.write(content)
                handle.flush()
            temporary_path.replace(self.path)
            self.path.chmod(0o600)
        finally:
            if temporary_path is not None and temporary_path.exists():
                temporary_path.unlink()


```

最后看总装配工厂 `src/tau_coding/provider_runtime.py` 的 `create_model_provider()`——它负责把上面三层的信息（目录能力 + 用户配置 + 私有密钥）翻译成对应的 `tau_ai` 适配器实例，完美守住 `tau_coding → tau_ai` 的单向边界：

**源码：`src/tau_coding/provider_runtime.py`（L231–L365 · create_model_provider() 统一运行时适配器工厂）**

```python
# [中文注释] 【运行时工厂】将静态配置与动态凭证组装为具体的 tau_ai 流式适配器实例
def create_model_provider(
    provider: ProviderConfig,
    *,
    credential_store: FileCredentialStore | None = None,
    model: str | None = None,
    thinking_level: ThinkingLevel | None = None,
    inference_provider: str | None = None,
    response_headers_observer: Callable[[Mapping[str, str]], None] | None = None,
) -> ClosableModelProvider:
    """Create a runtime model provider from durable provider settings."""
    if model is not None:
        validate_provider_model(provider, model)
    if inference_provider is not None:
        if provider.name != "huggingface" or model is None:
            raise ProviderConfigError(
                "Inference-provider pinning is only available for Hugging Face models"
            )
        inference_provider = validate_huggingface_inference_provider(inference_provider)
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
    if isinstance(provider, OpenAICodexProviderConfig):
        return OpenAICodexProvider(
            OpenAICodexConfig(
                credential_resolver=OpenAICodexCredentialResolver(
                    provider,
                    credential_store=credentials,
                ),
                base_url=provider.base_url,
                provider_name=provider.name,
                headers=provider.headers,
                timeout_seconds=provider.timeout_seconds,
                max_retries=provider.max_retries,
                max_retry_delay_seconds=provider.max_retry_delay_seconds,
                reasoning_effort=_codex_reasoning_effort(
                    provider,
                    model=model,
                    thinking_level=thinking_level,
                ),
                supports_images=provider_model_supports_images(provider, model),
                client_version_resolver=CodexClientVersionResolver(
                    paths=TauPaths(home=credentials.path.parent)
                ),
            )
        )
    if isinstance(provider, OpenAICompatibleProviderConfig):
        credential = _oauth_credential(provider, credentials)
        compatible_config = openai_compatible_config_from_provider(
            provider,
            credential_reader=credentials,
            model=model,
            thinking_level=thinking_level,
        )
        if inference_provider is not None and model is not None:
            compatible_config = replace(
                compatible_config,
                model_aliases={model: f"{model}:{inference_provider}"},
            )
        if response_headers_observer is not None:
            compatible_config = replace(
                compatible_config,
                response_headers_observer=response_headers_observer,
            )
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
        selected_api = compatible_config.api
        if selected_api == "anthropic-messages":
            if credential is None:
                raise ProviderConfigError(
                    "Anthropic-protocol models on openai-compatible providers require OAuth"
                )
            gateway_retention, gateway_cache_control_on_tools = anthropic_cache_settings(
                provider, model, oauth=True
            )
            anthropic_config = AnthropicConfig(
                api_key=compatible_config.api_key,
                base_url=compatible_config.base_url,
                headers=compatible_config.headers,
                timeout_seconds=compatible_config.timeout_seconds,
                provider_name=compatible_config.provider_name,
                max_retries=compatible_config.max_retries,
                max_retry_delay_seconds=compatible_config.max_retry_delay_seconds,
                max_tokens=provider_model_max_tokens(provider, model),
                bearer_auth=True,
                credential_resolver=compatible_config.credential_resolver,
                supports_images=compatible_config.supports_images,
                # Resolved from compat like the first-party path, so a gateway
                # proxying real Claude can opt back in per provider or per model.
                cache_retention=gateway_retention,
                cache_control_on_tools=gateway_cache_control_on_tools,
            )
            return AnthropicProvider(anthropic_config)
        if selected_api == "google-generative-ai":
            return GoogleGenerativeAIProvider(compatible_config)
        if selected_api == "mistral-conversations":
            return MistralConversationsProvider(compatible_config)
        return OpenAICompatibleProvider(compatible_config)
    raise ProviderConfigError(f"Unsupported provider config: {provider.name}")


```

## Phase 19：项目上下文自动发现与热重载

### 19.1 设计动机：像 `.gitignore` 一样沿祖先目录层层叠加团队规范

大型单体仓库（Monorepo）里，根目录规定了全局编码规范，`frontend/` 下有 React 约定，`backend/` 下有 SQL 规范。如果每次进子目录都要手动贴一遍规范，体验会非常割裂。

Phase 19 的 `src/tau_coding/context.py` 实现了类似 Git 祖先查找的 **6 级 `AGENTS.md` 自动发现链**（从通用到具体依次叠加，越靠近当前目录的规则越靠后、权重越高）：

1. `~/.tau/AGENTS.md`（用户个人全局 Tau 约定）
2. `~/.agents/AGENTS.md`（用户个人跨工具通用约定）
3. `<project root>/AGENTS.md`（向上寻找 `.git` / `pyproject.toml` / `package.json` 定位项目根）
4. `<project root>/.../<cwd>/AGENTS.md`（从根到当前子目录的每一层中间目录）
5. `<cwd>/.tau/AGENTS.md`
6. `<cwd>/.agents/AGENTS.md`

所有路径都会先用 `Path.resolve()` 解开符号链接再去重（防止软链接导致同一份规范被重复注入两次浪费 Token）。更贴心的是 **热重载（`/reload`）**：你在对话中途改了 `AGENTS.md` 或新建了个技能，敲一下 `/reload`，Tau 只刷新系统提示词，**当前聊到一半的对话历史与会话树纹丝不动**！

### 19.2 核心源码全量精讲：`src/tau_coding/context.py` & `reload.py`

**源码：`src/tau_coding/context.py`（L1–L95 · 祖先目录 AGENTS.md 自动发现与去重）**

```python
"""Project instruction discovery for Tau coding sessions."""

from __future__ import annotations

from pathlib import Path

from tau_coding.resources import ResourceDiagnostic, TauResourcePaths
from tau_coding.system_prompt import ProjectContextFile

PROJECT_MARKERS = (".git", "pyproject.toml", "uv.lock", "setup.py", "package.json")


def discover_project_context(
    paths: TauResourcePaths | None = None,
) -> tuple[ProjectContextFile, ...]:
    """Discover project instruction files for system prompt context."""
    context_files, _diagnostics = discover_project_context_with_diagnostics(paths)
    return context_files


# [中文注释] 【上下文发现】沿 6 级祖先目录自动收集 AGENTS.md 并按真实路径去重
def discover_project_context_with_diagnostics(
    paths: TauResourcePaths | None = None,
) -> tuple[tuple[ProjectContextFile, ...], tuple[ResourceDiagnostic, ...]]:
    """Discover project instruction files and return non-fatal diagnostics."""
    resource_paths = paths or TauResourcePaths()
    context_files: list[ProjectContextFile] = []
    diagnostics: list[ResourceDiagnostic] = []
    for path in _context_file_candidates(resource_paths):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError as exc:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="context",
                    path=path,
                    message=f"could not read context file: {exc}",
                )
            )
            continue
        context_files.append(ProjectContextFile(path=str(path), content=content))
    return tuple(context_files), tuple(diagnostics)


def _context_file_candidates(paths: TauResourcePaths) -> tuple[Path, ...]:
    candidates: list[Path] = [paths.root / "AGENTS.md"]
    if paths.agents_root is not None:
        candidates.append(paths.agents_root / "AGENTS.md")

    if paths.cwd is not None and paths.project_resources_enabled:
        cwd = paths.cwd.expanduser().resolve()
        project_root = _find_project_root(cwd)
        candidates.extend(_ancestor_agents_files(project_root, cwd))
        tau_paths = paths._paths()
        candidates.extend(
            [
                tau_paths.project_tau_dir(cwd) / "AGENTS.md",
                tau_paths.project_agents_dir(cwd) / "AGENTS.md",
            ]
        )

    existing = [path for path in candidates if path.is_file()]
    return tuple(_dedupe_resolved_paths(existing))


def _find_project_root(cwd: Path) -> Path:
    for path in (cwd, *cwd.parents):
        if any((path / marker).exists() for marker in PROJECT_MARKERS):
            return path
    return cwd


def _ancestor_agents_files(project_root: Path, cwd: Path) -> list[Path]:
    try:
        relative = cwd.relative_to(project_root)
    except ValueError:
        return [cwd / "AGENTS.md"]

    paths = [project_root / "AGENTS.md"]
    current = project_root
    for part in relative.parts:
        current = current / part
        paths.append(current / "AGENTS.md")
    return paths


def _dedupe_resolved_paths(paths: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    deduped: list[Path] = []
    for path in paths:
        resolved = path.expanduser().resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        deduped.append(resolved)
    return deduped
```

**源码：`src/tau_coding/reload.py`（L1–L31 · 热重载分类摘要模型）**

```python
"""Reload summary types for Tau coding-session resources."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReloadCategorySummary:
    """Before/after state for one reload category."""

    before: int
    after: int
    changed: bool

    @property
    def delta(self) -> int:
        """Return the count delta for this category."""
        return self.after - self.before


@dataclass(frozen=True, slots=True)
# [中文注释] 【热重载摘要】汇报 /reload 刷新前后技能、模板与项目上下文的增减变化
class CodingReloadSummary:
    """Summary of a local coding-resource reload."""

    skills: ReloadCategorySummary
    prompt_templates: ReloadCategorySummary
    context_files: ReloadCategorySummary
    extensions: ReloadCategorySummary
    diagnostics: ReloadCategorySummary
    system_prompt_rebuilt: bool
```

## Phase 20 & 20.1：打包分发与精确上下文计量

### 20.1 设计动机：为什么简单的 `len(text) // 4` 估算会严重翻车？

Phase 20 先用标准的 `pyproject.toml` `[project.scripts]` 把 Tau 打包成一行 `uv tool install` / `pipx install` 就能装好的正规 CLI。紧接着 Phase 20.1 解决了一个所有长对话 Agent 都会踩的痛点——**上下文窗口估算不准**！

为什么业界常见的“字符数 ÷ 4 ≈ Token 数”在 Coding Agent 里极不靠谱？
- 中文往往 1~2 个字就占 1~2 个 Token，除以 4 会低估一倍以上；
- 几十个工具的 JSON Schema 和多模态图片，纯算文本字符根本算不出来；
- 如果估算偏低，还没触发自动压缩就已经被厂商 API 报“Context Overflow”直接打回；估算偏高，又会过早压缩丢失细节。

Tau 在 `src/tau_coding/context_window.py` 采用了一种极其聪明的**「雷达校准法（Provider-Anchored Accounting）」**：
- 只要对话里已经有过至少 1 次大模型回复，厂商在 `AssistantMessage.usage` 里已经白纸黑字告诉了我们上一轮**绝对精确的真实 Token 数**（`input + cache_read + cache_write + output`）！
- 所以 `estimate_context_usage()` 直接拿最近一次真实 `usage` 当“精确锚点”，**只对锚点之后新追加的 1~2 条消息**做字符增量估算！误差瞬间从 50% 骤降到 2% 以内，既能驱动 TUI 侧边栏的实时水位进度条，又能精准触发 Phase 22 的自动压缩。

### 20.2 核心源码精讲：`src/tau_coding/context_window.py` & `session_usage.py`

**源码：`src/tau_coding/context_window.py`（L110–L264 · ContextUsageEstimate 混合锚定估算与自动压缩阈值）**

```python
# [中文注释] 【上下文快照】按系统提示词/消息/工具三项拆解当前上下文 Token 占用
class ContextUsageEstimate:
    """Best available context-size accounting for one provider request."""

    total_tokens: int
    system_tokens: int
    message_tokens: int
    tool_tokens: int
    message_count: int
    tool_count: int
    provider_tokens: int = 0
    trailing_tokens: int = 0

    @property
    def uses_provider_usage(self) -> bool:
        """Return whether a provider-reported usage block anchors this estimate."""
        return self.provider_tokens > 0


def estimate_text_tokens(text: str) -> int:
    """Return a deterministic rough token estimate for text."""
    if not text:
        return 0
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


def estimate_message_tokens(message: AgentMessage) -> int:
    """Return a rough token estimate for one provider-neutral message."""
    tokens = MESSAGE_OVERHEAD_TOKENS + estimate_text_tokens(message_text(message))
    if isinstance(message, AssistantMessage):
        tokens += sum(
            estimate_text_tokens(block.thinking)
            for block in message.content
            if isinstance(block, ThinkingContent)
        )
        tokens += sum(
            estimate_text_tokens(call.name) + estimate_text_tokens(str(call.arguments))
            for call in message.tool_calls
        )
    elif isinstance(message, ToolResultMessage):
        tokens += estimate_text_tokens(message.tool_name)
    return tokens


def estimate_tool_tokens(tool: AgentTool) -> int:
    """Return a rough token estimate for one tool definition."""
    return (
        TOOL_OVERHEAD_TOKENS
        + estimate_text_tokens(tool.name)
        + estimate_text_tokens(tool.description)
        + estimate_text_tokens(str(tool.input_schema))
    )


def estimate_context_tokens(
    *,
    system: str,
    messages: tuple[AgentMessage, ...],
    tools: tuple[AgentTool, ...],
) -> int:
    """Return a rough estimate of the active provider context size."""
    return estimate_context_usage(system=system, messages=messages, tools=tools).total_tokens


def auto_compaction_threshold_for_context_window(context_window_tokens: int) -> int | None:
    """Return Pi-style automatic compaction threshold for a model context window."""
    if context_window_tokens <= 0:
        return None
    return max(1, context_window_tokens - DEFAULT_COMPACTION_RESERVE_TOKENS)


def provider_context_tokens(message: AssistantMessage) -> int:
    """Return the provider-reported context represented by an assistant response."""
    usage = message.usage
    return usage.total_tokens or (usage.input + usage.output + usage.cache_read + usage.cache_write)


def _last_applicable_provider_usage(
    messages: tuple[AgentMessage, ...],
) -> tuple[int, int] | None:
    """Find the latest valid usage block that still describes the active prefix.

    A newer prefix message can be inserted by compaction or history rewriting. In that
    case an older assistant's usage describes the pre-rewrite context and must not be
    reused.
    """
    latest_prefix_timestamp = -1
    usage_info: tuple[int, int] | None = None
    for index, message in enumerate(messages):
        if isinstance(message, AssistantMessage):
            tokens = provider_context_tokens(message)
            if (
                message.timestamp >= latest_prefix_timestamp
                and message.stop_reason not in {"aborted", "error"}
                and tokens > 0
            ):
                usage_info = (index, tokens)
        latest_prefix_timestamp = max(latest_prefix_timestamp, message.timestamp)
    return usage_info


# [中文注释] 【混合锚定算法】优先锚定厂商最近真实 Usage，仅对新增消息做字符增量估算
def estimate_context_usage(
    *,
    system: str,
    messages: tuple[AgentMessage, ...],
    tools: tuple[AgentTool, ...],
) -> ContextUsageEstimate:
    """Return provider-anchored context accounting with a deterministic fallback.

    Provider usage is authoritative for the prefix represented by the latest successful
    assistant response. Only messages and dynamically added tools after that response
    are estimated. Without applicable usage, the whole request uses the character-based
    fallback.
    """
    usage_info = _last_applicable_provider_usage(messages)
    if usage_info is not None:
        usage_index, provider_tokens = usage_info
        trailing_messages = messages[usage_index + 1 :]
        trailing_message_tokens = sum(
            estimate_message_tokens(message) for message in trailing_messages
        )
        added_tool_names = {
            name
            for message in trailing_messages
            if isinstance(message, ToolResultMessage) and message.added_tool_names
            for name in message.added_tool_names
        }
        added_tool_tokens = sum(
            estimate_tool_tokens(tool) for tool in tools if tool.name in added_tool_names
        )
        trailing_tokens = trailing_message_tokens + added_tool_tokens
        return ContextUsageEstimate(
            total_tokens=provider_tokens + trailing_tokens,
            system_tokens=0,
            message_tokens=trailing_message_tokens,
            tool_tokens=added_tool_tokens,
            message_count=len(messages),
            tool_count=len(tools),
            provider_tokens=provider_tokens,
            trailing_tokens=trailing_tokens,
        )

    system_tokens = estimate_text_tokens(system)
    message_tokens = sum(estimate_message_tokens(message) for message in messages)
    tool_tokens = sum(estimate_tool_tokens(tool) for tool in tools)
    return ContextUsageEstimate(
        total_tokens=system_tokens + message_tokens + tool_tokens,
        system_tokens=system_tokens,
        message_tokens=message_tokens,
        tool_tokens=tool_tokens,
        message_count=len(messages),
        tool_count=len(tools),
        trailing_tokens=system_tokens + message_tokens + tool_tokens,
    )


```

再看 `src/tau_coding/session_usage.py` 如何精确核算每一轮请求的美元账单——注意它把**普通输入、缓存命中读取（`cache_read`，通常仅 1 折）、缓存写入（`cache_write`）和输出 Token** 分别按阶梯单价计算，让你对每次重构花了多少钱心中有数：

**源码：`src/tau_coding/session_usage.py`（L36–L147 · RequestUsage、SessionUsage 与阶梯成本计算）**

```python
class RequestUsage:
    """Token usage for a single assistant response."""

    number: int
    kind: str
    timestamp: str
    provider: str
    model: str
    response_provider: str | None
    fresh: int
    cached: int
    cache_write: int
    cache_write_1h: int
    output: int
    reasoning: int
    stop_reason: str
    estimated_cost: float | None

    @property
    def prompt(self) -> int:
        return self.fresh + self.cached + self.cache_write

    @property
    def hit_rate(self) -> float:
        return self.cached / self.prompt if self.prompt else 0.0


@dataclass(frozen=True, slots=True)
class UsageEvent:
    """A notable session event positioned against the next model request."""

    request_number: int
    timestamp: str
    kind: str
    label: str
    position: Literal["before", "after"] = "before"


@dataclass(frozen=True, slots=True)
class SessionUsage:
    """Aggregated usage for the entries shown in an export."""

    requests: tuple[RequestUsage, ...]
    tool_calls: tuple[tuple[str, int], ...]
    compactions: int
    events: tuple[UsageEvent, ...] = ()

    @property
    def total_fresh(self) -> int:
        return sum(item.fresh for item in self.requests)

    @property
    def total_cached(self) -> int:
        return sum(item.cached for item in self.requests)

    @property
    def total_cache_write(self) -> int:
        return sum(item.cache_write for item in self.requests)

    @property
    def total_prompt(self) -> int:
        return self.total_fresh + self.total_cached + self.total_cache_write

    @property
    def total_output(self) -> int:
        return sum(item.output for item in self.requests)

    @property
    def hit_rate(self) -> float | None:
        if self.total_prompt <= 0:
            return None
        if self.total_cached == 0 and self.total_cache_write == 0:
            return None
        return self.total_cached / self.total_prompt

    @property
    def total_cost(self) -> float | None:
        costs = [item.estimated_cost for item in self.requests if item.estimated_cost is not None]
        return sum(costs) if costs else None


def estimated_request_cost(
    provider: str,
    model: str,
    *,
    fresh: int,
    cached: int,
    cache_write: int,
    cache_write_1h: int,
    output: int,
) -> float | None:
    """Estimate a request cost in USD from the built-in provider catalog rates."""
    entry = builtin_provider_entry(provider)
    metadata = entry.model_metadata.get(model) if entry is not None else None
    if metadata is None:
        return None
    rates = model_cost_for_input_tokens(metadata, fresh + cached + cache_write)
    if not rates:
        return None
    # cache_write already includes the 1-hour TTL writes; Anthropic bills those at
    # the higher cacheWrite1h rate, falling back to the 5-minute rate when the
    # catalog entry has no cacheWrite1h value.
    return _response_cost(
        input_tokens=fresh,
        output_tokens=output,
        cache_read_tokens=cached,
        cache_write_tokens=cache_write,
        cache_write_1h_tokens=cache_write_1h,
        rates=rates,
    )


```

## Phase 20.2 – 20.4：思考模式控制、技能可靠调用与会话导出

### 20.3 Phase 20.2：跨厂商统一思考深度控制（`src/tau_coding/thinking.py`）

不同厂商控制“慢思考（Reasoning / Extended Thinking）”的参数完全不统一：OpenAI 用字符串档位 `reasoning_effort`（`low`/`medium`/`high`/`xhigh`），Anthropic 用预算数字 `thinking.budget_tokens`（1024 / 4096 / 10000 / 32000），而普通非推理模型传了这些参数甚至会直接报 HTTP 400。

Tau 的解法是**“统一 6 档油门 + 能力前置安检”**：对外统一提供 `off / minimal / low / medium / high / xhigh` 六档（TUI 里按 `Shift+Tab` 循环切换），对内按厂商自动翻译；如果目录里标注当前模型不支持思考，界面直接显示 `unavailable` 绝不乱传参数；每次换挡还会写入一条 `ThinkingLevelChangeEntry` 到会话树，断点续跑自动记住你上次开的档位！

**源码：`src/tau_coding/thinking.py`（L1–L93 · 六档统一思考模式与 OpenAI/Anthropic 参数映射）**

```python
"""Thinking-mode primitives for Tau coding sessions."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

ThinkingLevel = Literal["off", "minimal", "low", "medium", "high", "xhigh", "max"]
ThinkingParameter = Literal["reasoning_effort", "reasoning.effort", "anthropic.thinking"]
ReasoningEffort = Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"]

THINKING_LEVELS: tuple[ThinkingLevel, ...] = (
    "off",
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
    "max",
)
DEFAULT_THINKING_LEVEL: ThinkingLevel = "medium"

THINKING_LEVEL_DESCRIPTIONS: dict[ThinkingLevel, str] = {
    "off": "No reasoning",
    "minimal": "Very brief reasoning",
    "low": "Light reasoning",
    "medium": "Moderate reasoning",
    "high": "Deep reasoning",
    "xhigh": "Very deep reasoning",
    "max": "Maximum reasoning",
}


def normalize_thinking_level(value: str | None) -> ThinkingLevel:
    """Return a valid Tau thinking level or raise a user-facing error."""
    if value is None:
        return DEFAULT_THINKING_LEVEL
    normalized = value.strip().lower()
    if normalized in THINKING_LEVELS:
        return normalized
    allowed = ", ".join(THINKING_LEVELS)
    raise ValueError(f"Unknown thinking mode: {value}. Available modes: {allowed}")


def normalize_thinking_levels(values: Sequence[str]) -> tuple[ThinkingLevel, ...]:
    """Return a validated, duplicate-free thinking level tuple."""
    if isinstance(values, str) or not values:
        allowed = ", ".join(THINKING_LEVELS)
        raise ValueError(f"Thinking modes must be a non-empty list. Available modes: {allowed}")

    normalized = tuple(normalize_thinking_level(value) for value in values)
    if len(set(normalized)) != len(normalized):
        raise ValueError("Thinking modes must be unique")
    return normalized


# [中文注释] 【参数映射】将 Tau 6 档统一思考等级映射为 OpenAI/Codex reasoning_effort
def reasoning_effort_for_level(level: str | None) -> ReasoningEffort:
    """Map Tau's UI thinking level to an OpenAI-compatible reasoning effort."""
    normalized = normalize_thinking_level(level)
    if normalized == "off":
        return "none"
    return normalized


# [中文注释] 【参数映射】将 Tau 6 档统一思考等级映射为 Anthropic thinking.budget_tokens
def anthropic_thinking_budget_for_level(level: str | None) -> int | None:
    """Map Tau's UI thinking level to Anthropic extended-thinking tokens."""
    normalized = normalize_thinking_level(level)
    if normalized == "off":
        return None
    return {
        "minimal": 1024,
        "low": 2048,
        "medium": 4096,
        "high": 8192,
        "xhigh": 16384,
        "max": 32768,
    }[normalized]


def next_thinking_level(
    current: str | None,
    *,
    available: tuple[ThinkingLevel, ...] = THINKING_LEVELS,
) -> ThinkingLevel:
    """Return the next thinking level in a stable cycle."""
    if not available:
        return DEFAULT_THINKING_LEVEL
    try:
        normalized_current = normalize_thinking_level(current)
        index = available.index(normalized_current)
    except ValueError:
        return available[0]
    return available[(index + 1) % len(available)]
```

### 20.4 Phase 20.3：技能可靠调用的“双层视图”

在 Phase 20.3 中，Tau 打通了自动发现与手动调用的最后一公里：
1. **自动触发**：仅当 `read` 工具可用时，系统提示词注入 `<available_skills>` 列表并提示模型 `Read the full skill file when the task matches its description.`——复用现有 `read` 工具，不给 `tau_agent` 增加任何私有技能工具。
2. **手动触发**：`/skill:<name> <指令>` 展开为完整 XML 块发送给模型并落盘；TUI 层调用 `parse_skill_invocation()` 将其折叠显示为紧凑的 `Using skill: <name>` 卡片，兼顾上下文完整与视觉清爽。

### 20.5 Phase 20.4：自包含单文件 HTML 会话导出（`src/tau_coding/session_export.py`）

普通的聊天软件导出成 Markdown 就够了，但 Tau 的会话是一棵**带分支、带压缩、带思考块、带工具 Diff 的立体树**——压扁成 Markdown 会丢掉一半精髓！

Phase 20.4 的 `tau export <session-id>`（或 `/export`）给出了一个非常惊艳的方案：**零外部依赖的单文件交互式 HTML**！打开这个 `.html` 文件，断网也能直接看：左边是完整的树状拓扑图，右边是可按角色筛选、可折叠思考和工具输出的阅读流；更绝的是，HTML 内部用 Base64 无损塞进了原始 `.jsonl` 数据，点一下页面上的“Download JSONL”就能把这份分享给同事的报告 100% 还原成可继续运行的 Tau 会话！

**源码：`src/tau_coding/session_export.py`（L54–L160 · SessionExportError、默认导出路径与 HTML/JSONL 导出主入口）**

```python
class SessionExportError(ValueError):
    """Raised when a session cannot be exported."""


def default_session_export_path(session_path: Path) -> Path:
    """Return the default HTML export path for a JSONL session file."""
    return session_path.with_suffix(".html")


def default_session_export_artifact_path(
    session_path: Path,
    *,
    destination_dir: Path,
    format: str = "html",
) -> Path:
    """Return the default user-facing export artifact path."""
    suffix = _export_suffix(format)
    return destination_dir / f"{session_path.stem}{suffix}"


def export_session_jsonl(entries: Sequence[SessionEntry], output_path: Path) -> Path:
    """Write session entries to a JSONL export and return its path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(_session_jsonl_text(entries), encoding="utf-8")
    return output_path


def _session_jsonl_text(entries: Sequence[SessionEntry]) -> str:
    """Serialize session entries to JSONL text (one JSON object per line)."""
    lines = [entry.model_dump_json() for entry in entries]
    return "\n".join(lines) + ("\n" if lines else "")


# [中文注释] 【HTML 导出】生成零依赖交互式双视图 HTML，内嵌 Base64 原始 JSONL 可无损还原
def export_session_html(
    entries: Sequence[SessionEntry],
    output_path: Path,
    *,
    title: str = "Tau Session Export",
    source: str | None = None,
    system_prompt: str | None = None,
) -> Path:
    """Write a self-contained HTML session export and return its path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        render_session_html(
            entries,
            title=title,
            source=source,
            system_prompt=system_prompt,
        ),
        encoding="utf-8",
    )
    return output_path


def export_session_artifact(
    entries: Sequence[SessionEntry],
    output_path: Path,
    *,
    title: str = "Tau Session Export",
    source: str | None = None,
    format: str | None = None,
    system_prompt: str | None = None,
) -> Path:
    """Write a session export in the requested or inferred format."""
    export_format = normalize_export_format(format or output_path.suffix.removeprefix("."))
    if export_format == "jsonl":
        return export_session_jsonl(entries, output_path)
    return export_session_html(
        entries,
        output_path,
        title=title,
        source=source,
        system_prompt=system_prompt,
    )


def normalize_export_format(value: str | None) -> str:
    """Normalize a session export format name."""
    normalized = (value or "html").strip().lower().removeprefix(".")
    if normalized in {"htm", "html"}:
        return "html"
    if normalized == "jsonl":
        return "jsonl"
    raise SessionExportError(f"Unsupported export format: {value}")


def _export_suffix(format: str) -> str:
    return ".jsonl" if normalize_export_format(format) == "jsonl" else ".html"


def _jsonl_filename(title: str, source: str | None) -> str:
    """Return the filename used by the in-page JSONL download button."""
    if source:
        stem = Path(source).stem
        if stem:
            return f"{stem}.jsonl"
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return f"{slug or 'tau-session'}.jsonl"


def _export_theme_css(theme: TuiTheme) -> str:
    """Map a built-in TUI theme to the export's semantic CSS variables."""
    return "\n".join(
        (
            f"      --bg: {theme.screen_background};",
            f"      --canvas: {theme.chrome_background};",
```

### 20.6 实战示例：验证上下文估算与跨厂商思考参数映射

```python
from tau_agent.messages import UserMessage
from tau_coding.context_window import estimate_context_usage
from tau_coding.thinking import (
    anthropic_thinking_budget_for_level,
    next_thinking_level,
    reasoning_effort_for_level,
)

# 1. 测试跨厂商思考等级映射与循环切换
for lvl in ("off", "minimal", "low", "medium", "high", "xhigh"):
    print(
        f"{lvl:<8} -> OpenAI effort={str(reasoning_effort_for_level(lvl)):<8} "
        f"| Anthropic budget={anthropic_thinking_budget_for_level(lvl)}"
    )

print("medium 的下一档:", next_thinking_level("medium", ("low", "medium", "high")))

# 2. 测试上下文 Token 拆解估算
usage = estimate_context_usage(
    system="You are Tau, an expert coding assistant.",
    messages=[UserMessage(content="请帮我分析 src/tau_agent/loop.py 的状态机设计")],
    tools=[],
)
print(
    f"估算总计: {usage.total_tokens} tokens "
    f"(system={usage.system_tokens}, messages={usage.message_tokens}, tools={usage.tool_tokens})"
)
```

第五篇完成了从“能跑”到“生产级可治理”的跨越。在最后的第六篇中，我们将解锁 Tau 最强大的高阶架构：Phase 21 扩展插件系统、Phase 22 无损上下文压缩与溢出自愈、Phase 23 TUI 性能打磨、Phase 24–25 会话树分支漫游与系统命令，以及 Phase 28 Headless JSON-RPC 协议。

## Phase 18 & 20 深入专题：OAuth 认证流、models.dev 离线目录与全会话成本核算

### 18.3 Anthropic / Codex Provider 配置与 OAuth PKCE 流程

> [!TIP] **🐍 Python / 工程加油站：Python / 安全加油站：什么是 OAuth PKCE 本地回环登录？**
> 命令行工具没有浏览器弹窗，怎么安全登录账号？Tau 执行 `/login` 时会：① 在本地临时起一个只监听 `127.0.0.1` 的微型 HTTP 服务器（`_LocalOAuthServer`）；② 生成一次性随机验证码（PKCE `code_verifier` + SHA-256 `code_challenge`，防回调劫持）；③ 拉起浏览器让用户授权，授权后浏览器自动跳回本地回环端口把令牌交给 Tau，再加密写入 `0o600` 凭证库！

**源码：`src/tau_coding/provider_config.py`（L188–L348 · AnthropicProviderConfig 与 OpenAICodexProviderConfig）**

```python
# [中文注释] 【厂商配置】Anthropic Messages API 专属配置（支持 OAuth 与提示词缓存）
class AnthropicProviderConfig:
    """Durable settings for Anthropic's Messages API."""

    name: str = "anthropic"
    base_url: str = DEFAULT_ANTHROPIC_BASE_URL
    api: ProviderApi = "anthropic-messages"
    api_key_env: str = "ANTHROPIC_API_KEY"
    credential_name: str | None = "anthropic"
    models: tuple[str, ...] = ("claude-sonnet-4-6",)
    default_model: str = "claude-sonnet-4-6"
    context_windows: dict[str, int] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    compat: dict[str, Any] = field(default_factory=dict)
    model_metadata: dict[str, ProviderModelMetadata] = field(default_factory=dict)
    timeout_seconds: float = DEFAULT_OPENAI_COMPATIBLE_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRIES
    max_retry_delay_seconds: float = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRY_DELAY_SECONDS
    thinking_levels: tuple[ThinkingLevel, ...] | None = None
    thinking_models: tuple[str, ...] = ()
    thinking_default: ThinkingLevel | None = None
    thinking_parameter: ThinkingParameter | None = None
    thinking_defaults: dict[str, ThinkingLevel] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_provider_numbers(
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            max_retry_delay_seconds=self.max_retry_delay_seconds,
        )
        _validate_context_windows(self.context_windows)
        _validate_model_metadata(self.models, self.model_metadata)
        _validate_json_object(self.compat, "Provider compat")
        _validate_thinking_config(
            thinking_levels=self.thinking_levels,
            thinking_models=self.thinking_models,
            thinking_default=self.thinking_default,
            thinking_parameter=self.thinking_parameter,
        )
        _validate_thinking_defaults(self.thinking_defaults)

    def to_json(self) -> dict[str, Any]:
        """Serialize this provider config to JSON-compatible data."""
        return {
            "name": self.name,
            "type": "anthropic",
            "base_url": self.base_url,
            "api": self.api,
            "api_key_env": self.api_key_env,
            "credential_name": self.credential_name,
            "models": list(self.models),
            "default_model": self.default_model,
            "context_windows": dict(self.context_windows),
            "headers": dict(self.headers),
            "compat": dict(self.compat),
            "model_metadata": {
                model: metadata.to_json() for model, metadata in self.model_metadata.items()
            },
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "max_retry_delay_seconds": self.max_retry_delay_seconds,
            "thinking_levels": (
                list(self.thinking_levels) if self.thinking_levels is not None else None
            ),
            "thinking_models": list(self.thinking_models),
            "thinking_default": self.thinking_default,
            "thinking_parameter": self.thinking_parameter,
            "thinking_defaults": dict(self.thinking_defaults),
        }


@dataclass(frozen=True, slots=True)
class OpenAICodexProviderConfig:
    """Durable settings for OpenAI Codex subscription OAuth."""

    name: str = "openai-codex"
    base_url: str = DEFAULT_OPENAI_CODEX_BASE_URL
    api_key_env: str = "OPENAI_CODEX_ACCESS_TOKEN"
    credential_name: str | None = "openai-codex"
    models: tuple[str, ...] = (
        "gpt-5.5",
        "gpt-5.4",
        "gpt-5.4-mini",
        "gpt-5.3-codex",
        "gpt-5.3-codex-spark",
        "gpt-5.2",
    )
    default_model: str = "gpt-5.5"
    context_windows: dict[str, int] = field(default_factory=dict)
    headers: dict[str, str] = field(default_factory=dict)
    model_metadata: dict[str, ProviderModelMetadata] = field(default_factory=dict)
    timeout_seconds: float = DEFAULT_OPENAI_COMPATIBLE_TIMEOUT_SECONDS
    max_retries: int = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRIES
    max_retry_delay_seconds: float = DEFAULT_OPENAI_COMPATIBLE_MAX_RETRY_DELAY_SECONDS
    thinking_levels: tuple[ThinkingLevel, ...] | None = None
    thinking_models: tuple[str, ...] = ()
    thinking_default: ThinkingLevel | None = None
    thinking_parameter: ThinkingParameter | None = None
    thinking_defaults: dict[str, ThinkingLevel] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _validate_provider_numbers(
            timeout_seconds=self.timeout_seconds,
            max_retries=self.max_retries,
            max_retry_delay_seconds=self.max_retry_delay_seconds,
        )
        _validate_context_windows(self.context_windows)
        _validate_model_metadata(self.models, self.model_metadata)
        _validate_thinking_config(
            thinking_levels=self.thinking_levels,
            thinking_models=self.thinking_models,
            thinking_default=self.thinking_default,
            thinking_parameter=self.thinking_parameter,
        )
        _validate_thinking_defaults(self.thinking_defaults)

    def to_json(self) -> dict[str, Any]:
        """Serialize this provider config to JSON-compatible data."""
        return {
            "name": self.name,
            "type": "openai-codex",
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "credential_name": self.credential_name,
            "models": list(self.models),
            "default_model": self.default_model,
            "context_windows": dict(self.context_windows),
            "headers": dict(self.headers),
            "model_metadata": {
                model: metadata.to_json() for model, metadata in self.model_metadata.items()
            },
            "timeout_seconds": self.timeout_seconds,
            "max_retries": self.max_retries,
            "max_retry_delay_seconds": self.max_retry_delay_seconds,
            "thinking_levels": (
                list(self.thinking_levels) if self.thinking_levels is not None else None
            ),
            "thinking_models": list(self.thinking_models),
            "thinking_default": self.thinking_default,
            "thinking_parameter": self.thinking_parameter,
            "thinking_defaults": dict(self.thinking_defaults),
        }


type ProviderConfig = (
    OpenAICompatibleProviderConfig | AnthropicProviderConfig | OpenAICodexProviderConfig
)


@dataclass(frozen=True, slots=True)
class ScopedModelConfig:
    """A provider/model pair enabled for quick model cycling."""

    provider: str
    model: str

    def to_json(self) -> dict[str, str]:
        """Serialize this scoped model reference."""
        return {"provider": self.provider, "model": self.model}


@dataclass(frozen=True, slots=True)
```

**源码：`src/tau_coding/oauth.py`（L49–L215 · OAuth PKCE 授权流、本地回调服务器与 Token 过期校验）**

```python
class AuthorizationCode:
    """Parsed OAuth authorization callback data."""

    code: str | None = None
    state: str | None = None


@dataclass(frozen=True, slots=True)
class AuthorizationFlow:
    """OpenAI Codex OAuth authorization flow state."""

    verifier: str
    state: str
    url: str


@dataclass(frozen=True, slots=True)
class TokenResponse:
    """Successful OAuth token response."""

    access: str
    refresh: str
    expires: int


class OAuthError(RuntimeError):
    """Raised when an OAuth flow cannot complete."""


# [中文注释] 【OAuth 认证】实现 PKCE 防拦截码授权流、本地回环回调与自动 Token 刷新
class OpenAICodexOAuthProvider:
    """Registered OpenAI Codex subscription OAuth behavior."""

    id = OPENAI_CODEX_OAUTH_PROVIDER
    name = "OpenAI Codex (ChatGPT subscription)"
    flow_kinds: tuple[OAuthFlowKind, ...] = ("browser",)

    async def login(self, callbacks: OAuthLoginCallbacks) -> OAuthCredential:
        if callbacks.method == "device_code":
            raise OAuthError("OpenAI Codex device-code login is not implemented in Tau yet")
        return await login_openai_codex(
            on_auth=callbacks.on_auth,
            on_prompt=callbacks.on_prompt,
            on_manual_code_input=callbacks.on_manual_code_input,
            on_progress=callbacks.on_progress,
        )

    async def refresh(self, credential: OAuthCredential) -> OAuthCredential:
        if not oauth_credential_is_expired(credential):
            return credential
        return await refresh_openai_codex_token(credential.refresh)

    def runtime_auth(self, credential: OAuthCredential) -> OAuthRuntimeAuth:
        return OAuthRuntimeAuth(api_key=credential.access)


class _LocalOAuthServer:
    def __init__(
        self,
        server: ThreadingHTTPServer,
        thread: threading.Thread,
        future: asyncio.Future[str | None],
    ) -> None:
        self._server = server
        self._thread = thread
        self._future = future

    async def wait_for_code(self) -> str | None:
        """Wait for the local callback server to receive a code."""
        return await self._future

    def cancel_wait(self) -> None:
        """Resolve the pending wait without an authorization code."""
        if not self._future.done():
            self._future.set_result(None)

    def close(self) -> None:
        """Stop the local callback server."""
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=1)


def create_pkce_pair() -> tuple[str, str]:
    """Return a PKCE verifier and S256 challenge."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = _base64url(digest)
    return verifier, challenge


def create_openai_codex_authorization_flow(
    *,
    originator: str = "tau",
) -> AuthorizationFlow:
    """Create an OpenAI Codex OAuth authorization URL."""
    verifier, challenge = create_pkce_pair()
    state = secrets.token_hex(16)
    params = {
        "response_type": "code",
        "client_id": OPENAI_CODEX_CLIENT_ID,
        "redirect_uri": OPENAI_CODEX_REDIRECT_URI,
        "scope": OPENAI_CODEX_SCOPE,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
        "id_token_add_organizations": "true",
        "codex_cli_simplified_flow": "true",
        "originator": originator,
    }
    return AuthorizationFlow(
        verifier=verifier,
        state=state,
        url=f"{OPENAI_CODEX_AUTHORIZE_URL}?{urlencode(params)}",
    )


def parse_authorization_input(value: str) -> AuthorizationCode:
    """Parse a pasted redirect URL, query string, code#state pair, or raw code."""
    stripped = value.strip()
    if not stripped:
        return AuthorizationCode()

    parsed_url = urlparse(stripped)
    if parsed_url.scheme and parsed_url.netloc:
        params = parse_qs(parsed_url.query)
        return AuthorizationCode(
            code=_first_query_value(params, "code"),
            state=_first_query_value(params, "state"),
        )

    if "#" in stripped:
        code, state = stripped.split("#", 1)
        return AuthorizationCode(code=code or None, state=state or None)

    if "code=" in stripped:
        params = parse_qs(stripped)
        return AuthorizationCode(
            code=_first_query_value(params, "code"),
            state=_first_query_value(params, "state"),
        )

    return AuthorizationCode(code=stripped)


def oauth_credential_is_expired(credential: OAuthCredential) -> bool:
    """Return whether an OAuth credential should be refreshed before use."""
    return int(time.time() * 1000) >= credential.expires - TOKEN_REFRESH_SKEW_MS


async def login_openai_codex(
    *,
    on_auth: AuthCallback,
    on_prompt: PromptCallback,
    on_manual_code_input: ManualCodeCallback | None = None,
    on_progress: ProgressCallback | None = None,
    open_browser: bool = True,
    originator: str = "tau",
    client: httpx.AsyncClient | None = None,
) -> OAuthCredential:
    """Run OpenAI Codex OAuth and return refreshable credentials."""
    flow = create_openai_codex_authorization_flow(originator=originator)
    server = await _start_local_oauth_server(flow.state)

    on_auth(
        OAuthAuthInfo(
            url=flow.url,
            instructions="A browser window should open. Complete login to finish.",
```

### 18.4 `models.dev` 构建时目录叠加与离线回退（`models_dev.py`）

大模型几乎每周都在发新版本，如果全靠人工改代码维护上下文窗口和价格表，永远追不上。`src/tau_coding/models_dev.py` 采用“**内置离线快照 + 在线增量刷新**”双保险：断网时直接用随包打包的 `models.dev` 快照，联网时可一键同步最新模型参数与阶梯费率：

**源码：`src/tau_coding/models_dev.py`（L66–L245 · models.dev 目录叠加、离线快照与模型资格过滤）**

```python
def thinking_level_map_from_reasoning_options(
    reasoning_options: object,
) -> dict[ThinkingLevel, str | None] | None:
    """Convert verified models.dev effort values using Pi's exact semantics."""
    if not isinstance(reasoning_options, list):
        return None

    values: set[str | None] = set()
    for option in reasoning_options:
        if not isinstance(option, Mapping) or option.get("type") != "effort":
            continue
        raw_values = option.get("values")
        if isinstance(raw_values, list):
            values.update(value for value in raw_values if isinstance(value, str) or value is None)

    # Pi emits no map when models.dev has no usable effort values. Toggle-only
    # and empty option arrays therefore retain provider/manual behavior.
    selectable = set(THINKING_LEVELS) - {"off"}
    if not values or not (selectable.intersection(values) or "none" in values):
        return None

    return {
        "off": "none" if "none" in values else None,
        **{
            level: level if level in values else None for level in THINKING_LEVELS if level != "off"
        },
    }


def models_dev_catalog_document(
    source: object,
    catalog: Iterable[ProviderCatalogEntry],
    *,
    provider_model_filters: Mapping[str, set[str]] | None = None,
    generated_at: int = 0,
) -> dict[str, Any]:
    """Generate complete model inventories and metadata for Tau providers.

    Like Pi, models.dev supplies the model rows while provider transport/auth
    configuration remains application-owned. Existing catalog-only rows are
    retained as explicit Tau corrections; source rows that are deprecated or do
    not advertise tool calling are removed unless they are the provider default.
    """
    if not isinstance(source, Mapping):
        raise ValueError("models.dev data must be a JSON object")

    providers: dict[str, Any] = {}
    for provider in sorted(catalog, key=lambda item: item.name):
        source_key = _MODELS_DEV_PROVIDER_KEYS.get(provider.name, provider.name)
        source_provider = source.get(source_key)
        if not isinstance(source_provider, Mapping):
            continue
        source_models = source_provider.get("models")
        if not isinstance(source_models, Mapping):
            continue

        allowed_models = (provider_model_filters or {}).get(provider.name)
        eligible = {
            model_id: model
            for model_id, model in source_models.items()
            if isinstance(model_id, str)
            and isinstance(model, Mapping)
            and (allowed_models is None or model_id in allowed_models)
            and _is_eligible_model(model)
        }
        source_ids = {model_id for model_id in source_models if isinstance(model_id, str)}
        retained_manual = [
            model
            for model in provider.models
            if model not in source_ids or model == provider.default_model
        ]
        existing_eligible = [model for model in provider.models if model in eligible]
        new_models = sorted(set(eligible) - set(provider.models))
        models = list(dict.fromkeys([*existing_eligible, *retained_manual, *new_models]))
        if not models:
            continue

        metadata = {
            model_id: _model_metadata(model_id, model, provider)
            for model_id, model in sorted(eligible.items())
        }
        providers[provider.name] = {
            "models": models,
            "model_metadata": metadata,
        }

    return {
        "schema_version": 1,
        "source": MODELS_DEV_URL,
        "generated_at": generated_at,
        "providers": providers,
    }


def bundled_models_dev_catalog_document() -> dict[str, Any] | None:
    """Load and validate generated model data, or fall back silently."""
    try:
        text = files("tau_coding").joinpath(MODELS_DEV_CATALOG_RESOURCE).read_text(encoding="utf-8")
        document = json.loads(text)
        models_dev_catalog_overlay(document)
        return document if isinstance(document, dict) else None
    except (OSError, TypeError, ValueError, json.JSONDecodeError):
        return None


def bundled_models_dev_catalog_overlay() -> dict[str, Any] | None:
    document = bundled_models_dev_catalog_document()
    return models_dev_catalog_overlay(document) if document is not None else None


# [中文注释] 【目录叠加】兼容 Pi 的 models.dev 快照格式，支持离线内嵌与在线更新
def models_dev_catalog_overlay(document: object) -> dict[str, Any]:
    """Validate a generated document and return raw partial provider tables."""
    if not isinstance(document, Mapping) or document.get("schema_version") != 1:
        raise ValueError("models.dev catalog has an unsupported schema")
    providers = document.get("providers")
    if not isinstance(providers, Mapping):
        raise ValueError("models.dev catalog providers must be an object")

    raw_providers: list[dict[str, Any]] = []
    for provider_name, provider in providers.items():
        if not isinstance(provider_name, str) or not provider_name:
            raise ValueError("models.dev provider names must be non-empty strings")
        if not isinstance(provider, Mapping):
            raise ValueError("models.dev provider entries must be objects")
        models = provider.get("models")
        metadata = provider.get("model_metadata")
        if (
            not isinstance(models, list)
            or not models
            or not all(isinstance(model, str) and model for model in models)
            or len(models) != len(set(models))
            or not isinstance(metadata, Mapping)
        ):
            raise ValueError("models.dev provider model data is invalid")
        if any(model not in models for model in metadata):
            raise ValueError("models.dev metadata references an unknown model")
        raw_providers.append(
            {
                "name": provider_name,
                "models": list(models),
                "model_metadata": dict(metadata),
            }
        )
    return {"schema_version": 1, "providers": raw_providers}


def _is_eligible_model(model: Mapping[object, object]) -> bool:
    if model.get("tool_call") is not True or model.get("status") == "deprecated":
        return False
    modalities = model.get("modalities")
    if not isinstance(modalities, Mapping):
        return True
    inputs = modalities.get("input")
    outputs = modalities.get("output")
    return not (
        isinstance(inputs, list)
        and "text" not in inputs
        or isinstance(outputs, list)
        and "text" not in outputs
    )


def _model_metadata(
    model_id: str,
    model: Mapping[object, object],
    provider: ProviderCatalogEntry,
) -> dict[str, Any]:
    modalities = model.get("modalities")
    inputs = modalities.get("input") if isinstance(modalities, Mapping) else None
    cost = model.get("cost")
    limits = model.get("limit")
    metadata: dict[str, Any] = {
        "name": _string_or(model.get("name"), model_id),
        "reasoning": model.get("reasoning") is True,
        "input": ["text", "image"] if isinstance(inputs, list) and "image" in inputs else ["text"],
        "cost": _cost_rates(cost),
        "context_window": _positive_int_or(
            limits.get("context") if isinstance(limits, Mapping) else None, 4096
        ),
        "max_tokens": _positive_int_or(
```

### 20.7 全会话真实 Token 与费用汇总引擎（`session_usage.py` L148–L286）

`collect_session_usage()` 会同时遍历整棵会话树与当前活跃分支，把输入、输出、缓存读取、缓存写入以及对应的美元开销精准累加，直接支撑 `/session` 费用面板与 Phase 20.4 HTML 导出里的 Usage 统计页：

**源码：`src/tau_coding/session_usage.py`（L148–L286 · 全会话 Token 与缓存费用聚合引擎）**

```python
# [中文注释] 【成本聚合】遍历会话树精确汇总全会话输入/输出/缓存命中率与美元开销
def collect_session_usage(entries: Sequence[SessionEntry]) -> SessionUsage:
    """Collect per-request token usage, tool-call counts, and notable events."""
    requests: list[RequestUsage] = []
    tools: dict[str, int] = {}
    compactions = 0
    pending_events: list[tuple[str, str, str]] = []
    events: list[UsageEvent] = []
    current_provider = "unknown"
    current_model = "unknown"

    def append_request(
        usage: Usage,
        *,
        timestamp: float,
        kind: str,
        provider: str,
        model: str,
        response_provider: str | None = None,
        stop_reason: str = "-",
    ) -> None:
        cache_write_1h = usage.cache_write_1h or 0
        estimated = estimated_request_cost(
            provider,
            model,
            fresh=usage.input,
            cached=usage.cache_read,
            cache_write=usage.cache_write,
            cache_write_1h=cache_write_1h,
            output=usage.output,
        )
        if estimated is None and usage.cost.total > 0:
            estimated = usage.cost.total
        request_number = len(requests) + 1
        requests.append(
            RequestUsage(
                number=request_number,
                kind=kind,
                timestamp=_entry_time(timestamp),
                provider=provider,
                model=model,
                response_provider=response_provider,
                fresh=usage.input,
                cached=usage.cache_read,
                cache_write=usage.cache_write,
                cache_write_1h=cache_write_1h,
                output=usage.output,
                reasoning=usage.reasoning or 0,
                stop_reason=stop_reason,
                estimated_cost=estimated,
            )
        )
        events.extend(
            UsageEvent(
                request_number=request_number,
                timestamp=event_timestamp,
                kind=event_kind,
                label=label,
            )
            for event_timestamp, event_kind, label in pending_events
        )
        pending_events.clear()

    for entry in entries:
        event = _usage_event(entry)
        if isinstance(entry, CompactionEntry):
            compactions += 1
            if entry.usage is not None:
                append_request(
                    entry.usage,
                    timestamp=entry.timestamp,
                    kind="compaction summary",
                    provider=entry.provider or current_provider,
                    model=entry.model or current_model,
                    response_provider=entry.response_provider,
                )
            if event is not None:
                kind, label = event
                pending_events.append((_entry_time(entry.timestamp), kind, label))
            continue
        if isinstance(entry, BranchSummaryEntry):
            if entry.usage is not None:
                append_request(
                    entry.usage,
                    timestamp=entry.timestamp,
                    kind="branch summary",
                    provider=entry.provider or current_provider,
                    model=entry.model or current_model,
                    response_provider=entry.response_provider,
                )
            if event is not None:
                kind, label = event
                pending_events.append((_entry_time(entry.timestamp), kind, label))
            continue
        if event is not None:
            kind, label = event
            pending_events.append((_entry_time(entry.timestamp), kind, label))
        if isinstance(entry, ModelChangeEntry):
            current_model = entry.model
            if entry.provider is not None:
                current_provider = entry.provider
            continue
        if not isinstance(entry, MessageEntry):
            continue
        message = entry.message
        if not isinstance(message, AssistantMessage):
            continue
        current_provider = message.provider
        current_model = message.model
        for call in message.tool_calls:
            tools[call.name] = tools.get(call.name, 0) + 1
        append_request(
            message.usage,
            timestamp=entry.timestamp,
            kind="assistant",
            provider=message.provider,
            model=message.model,
            response_provider=message.response_provider,
            stop_reason=message.stop_reason,
        )
    if requests:
        events.extend(
            UsageEvent(
                request_number=len(requests),
                timestamp=timestamp,
                kind=kind,
                label=label,
                position="after",
            )
            for timestamp, kind, label in pending_events
        )
    ordered_tools = tuple(sorted(tools.items(), key=lambda item: (-item[1], item[0])))
    return SessionUsage(
        requests=tuple(requests),
        tool_calls=ordered_tools,
        compactions=compactions,
        events=tuple(events),
    )


```


---

# 第六篇：扩展生态、上下文压缩、分支与 RPC

> **PART 6 · EXTENSIONS, COMPACTION, BRANCHING & RPC** — Phase 21 – Phase 28：ExtensionAPI 插件系统、无损上下文压缩与溢出自愈、TUI 性能打磨、树状分支漫游、/system 诊断与 Headless JSON-RPC


## Phase 21：扩展系统架构（Extensions）

> [!NOTE] **衔接第一篇：为什么加了这么强大的插件系统，`tau_agent` 内核却一行代码都不用改？**
> 这正是我们在第一篇反复强调“接缝（Seam）”设计的终极回报！Phase 21 的全部扩展能力，没有一个需要修改 `tau_agent`——它们全都是像乐高一样，精准扣在 Phase 1–16 早已预留好的 5 个标准插槽上：
> 1. 监听事件 → 扣在 Phase 4 的 `AgentHarness.subscribe()`；
> 2. 拦截/改写工具 → 用装饰器包住 Phase 1 的 `AgentTool.executor`；
> 3. 新增斜杠命令 → 塞进 Phase 15 的 `CommandRegistry`；
> 4. 插件私有记忆 → 写进 Phase 7 的 `CustomEntry` / `CustomMessageEntry`；
> 5. 插件崩了怎么办 → 吞掉异常转成 Phase 16 的 `ResourceDiagnostic`，绝不弄崩主程序！

### 21.1 设计动机：把安全门禁、私有工具与定制 UI 交给用户自由拼装

不同公司和个人的工作流千差万别：有人想在执行 `rm -rf` 或 `git push --force` 前加一道人工审批门禁；有人想接入公司内部工单系统工具；有人想在 TUI 侧边栏实时显示当前 Git 分支和费用预警。如果把这些全写死进 Tau 核心，项目很快会臃肿不堪。

Phase 21 给插件作者暴露了一个极简的 **`ExtensionAPI`** 对象：只要写一个几十行的普通 `.py` 文件、定义一个 `setup(api)` 函数，就能安全介入下面图 6-1 中的全部 4 个关键生命周期节点（用户输入 → 工具调用前门禁 → 工具结果脱敏改写 → 全局事件观察）：

```mermaid
flowchart TD
    In["用户输入 prompt()"] --> HookIn["1. input 钩子链<br/>(改写文本 / 直接拦截返回)"]
    HookIn --> Brain["2. AgentHarness / Loop<br/>(大模型推理产生 ToolCall)"]
    Brain --> HookCall{"3. tool_call 权限门禁钩子"}
    HookCall -->|"block=True (如 rm -rf)"| Blocked["拦截并生成拒绝 ToolResult 返回模型"]
    HookCall -->|"allow / 改写参数"| RealExec["4. 真实工具执行器<br/>(read / edit / bash / 扩展工具)"]
    RealExec --> HookRes["5. tool_result 钩子链<br/>(敏感信息脱敏 / 裁剪 / 增强 details)"]
    HookRes --> Brain
    Blocked --> Brain
    Brain -.->|"广播全部 AgentEvent"| Obs["6. 扩展 on(...) 观察器与侧边栏状态"]

    style HookIn fill:#fefce8,stroke:#b45309,color:#92400e
    style HookCall fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style HookRes fill:#fefce8,stroke:#b45309,color:#92400e
    style Brain fill:#164e63,color:#ffffff,stroke:#0e3a4a
```
*图 21-1：Phase 21 扩展系统全生命周期拦截链与事件观察*

> [!NOTE] **重要裁定：为什么技能是“后覆盖前”，而扩展是“先注册者胜出（Project-First）”？**
> 技能是声明式文本，后者覆盖前者很直观；但扩展是可以执行任意代码的 Python 模块，如果允许后加载的全局扩展静默覆盖项目团队定好的安全门禁，就会引发安全风险！因此扩展严格按 `<cwd>/.tau/extensions/` → `~/.tau/extensions/` → 显式 `-e PATH` 的顺序加载，同名工具/命令**先到先得**。

### 21.2 扩展发现与安全加载器：`src/tau_coding/extensions/loader.py`

> [!TIP] **🐍 Python / 工程加油站：Python 语法加油站：怎么在运行时动态加载任意路径的 `.py` 插件？**
> Python 标准库 `importlib.util.spec_from_file_location` 允许在不修改 `sys.path` 的前提下，把磁盘上任意一个 `.py` 文件当成独立模块加载进内存。Tau 还专门给每个插件分配带路径哈希的唯一模块名，防止两个不同目录里都叫 `extension.py` 的插件在 `sys.modules` 里互相撞车覆盖！

**源码：`src/tau_coding/extensions/loader.py`（L26–L185 · 扩展发现目录、Manifest 声明与隔离加载模型）**

```python
class DiscoveredExtension:
    """A discovered extension entry file before loading."""

    name: str
    path: Path
    package_dir: Path | None = None
    source_id: str | None = None
    source: ExtensionSource = "explicit"


@dataclass(frozen=True, slots=True)
class LoadedExtension:
    """A successfully imported extension module and its entry point."""

    name: str
    path: Path | None
    source_id: str
    setup: Callable[..., object]
    source: ExtensionSource = "explicit"
    hidden: bool = False


@dataclass(frozen=True, slots=True)
class ExtensionSourceMetadata:
    """Non-executable provenance retained for one active extension source."""

    name: str
    source_id: str
    source: ExtensionSource
    hidden: bool
    path: Path | None


@dataclass(frozen=True, slots=True)
class ExtensionLoadResult:
    """Loaded extensions plus non-fatal discovery/load diagnostics."""

    extensions: tuple[LoadedExtension, ...]
    diagnostics: tuple[ResourceDiagnostic, ...]


def extension_dirs(
    paths: TauResourcePaths,
    *,
    include_project_dir: bool = False,
    include_user_dir: bool = True,
) -> tuple[Path, ...]:
    """Return extension directories in load order (project first, then user).

    Unlike skills precedence, extension ordering follows Pi's rule: earlier
    directories win name conflicts, so project extensions shadow user ones.
    Project extensions are opt-in (`--project-extensions`) until Tau has a
    project trust store, because they execute at session startup.
    """
    dirs: list[Path] = []
    if include_project_dir and paths.cwd is not None and paths.project_resources_enabled:
        dirs.append(paths.cwd / ".tau" / "extensions")
    if include_user_dir:
        dirs.append(paths.root / "extensions")
    return tuple(_dedupe(dirs))


# [中文注释] 【扩展发现】按项目优先(Project-First)规则扫描 *.py、extension.py 与 pyproject 清单
def discover_extensions(
    paths: TauResourcePaths,
    *,
    extra_paths: Sequence[Path] = (),
    include_resource_dirs: bool = True,
    include_project_dir: bool = False,
    include_user_dir: bool = True,
) -> tuple[tuple[DiscoveredExtension, ...], tuple[ResourceDiagnostic, ...]]:
    """Discover extension entry files.

    Discovery covers project and user extension directories plus explicitly
    passed paths (files or directories). Explicit paths always load, even when
    `include_resource_dirs` is False (the `--no-extensions` escape hatch).
    """
    discovered: list[DiscoveredExtension] = []
    diagnostics: list[ResourceDiagnostic] = []
    seen_paths: set[Path] = set()
    seen_names: set[str] = set()

    def add(entry: DiscoveredExtension) -> None:
        resolved = entry.path.resolve()
        if resolved in seen_paths:
            return
        if entry.name in seen_names:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="extension",
                    name=entry.name,
                    path=entry.path,
                    message="duplicate extension name ignored (first-loaded wins)",
                )
            )
            return
        seen_paths.add(resolved)
        seen_names.add(entry.name)
        discovered.append(replace(entry, source_id=f"extension:{resolved.as_uri()}"))

    if include_resource_dirs:
        directories: list[tuple[Path, ExtensionSource]] = []
        if include_project_dir and paths.cwd is not None and paths.project_resources_enabled:
            directories.append((paths.cwd / ".tau" / "extensions", "project"))
        if include_user_dir:
            directories.append((paths.root / "extensions", "user"))
        seen_directories: set[Path] = set()
        for directory, source in directories:
            resolved_directory = directory.expanduser().resolve()
            if resolved_directory in seen_directories:
                continue
            seen_directories.add(resolved_directory)
            for entry in _discover_in_dir(directory, diagnostics, source=source):
                add(entry)

    for path in extra_paths:
        expanded = path.expanduser()
        if expanded.is_dir():
            manifest_entries = _manifest_entries(expanded, diagnostics)
            if manifest_entries:
                for entry in manifest_entries:
                    add(entry)
                continue
            entry_file = expanded / "extension.py"
            if entry_file.is_file():
                add(
                    DiscoveredExtension(
                        name=expanded.name,
                        path=entry_file,
                        package_dir=expanded,
                        source="explicit",
                    )
                )
                continue
            found_any = False
            for entry in _discover_in_dir(expanded, diagnostics, source="explicit"):
                found_any = True
                add(entry)
            if not found_any:
                diagnostics.append(
                    ResourceDiagnostic(
                        kind="extension",
                        path=expanded,
                        message="no extensions found in explicit extension path",
                    )
                )
        elif expanded.is_file():
            add(DiscoveredExtension(name=expanded.stem, path=expanded, source="explicit"))
        else:
            diagnostics.append(
                ResourceDiagnostic(
                    kind="extension",
                    path=expanded,
                    message="explicit extension path does not exist",
                    severity="error",
                )
            )

    return tuple(discovered), tuple(diagnostics)


```

### 21.3 扩展 API 表面与运行时编排：`api.py` & `runtime.py`

先看 `api.py` 给插件作者准备的三大拦截事件（`InputEvent`、`ToolCallEvent`、`ToolResultEvent`）与 `ExtensionAPI` 注册入口，再看 `runtime.py` 如何在热重载（`/reload`）时用代际编号隔离新旧插件，并按顺序执行 `input` 拦截链：

**源码：`src/tau_coding/extensions/api.py`（L430–L514 · InputEvent、ToolCallEvent 与 ToolResultEvent 拦截载荷）**

```python
# [中文注释] 【拦截事件】用户输入进入推理循环前的可改写/可拦截事件载荷
class InputEvent:
    """Payload for the `input` hook: raw user prompt text, before expansion.

    Mirrors Pi's `InputEvent`. `source` says where the input came from:
    ``"interactive"`` for TUI/print-mode user input, ``"extension"`` for a turn
    an extension started via ``send_user_message``/``send_custom_message``.
    `streaming_behavior` says how the input will be queued when the agent is
    mid-run (``"steer"``/``"follow_up"``), and is ``None`` on the idle prompt
    path.

    Pi's `images` field is omitted (Tau has no image input yet) and Pi's
    ``"rpc"`` source is omitted (Tau has no RPC mode). Both defaults keep
    existing handlers that read only ``.text`` working unchanged.
    """

    text: str
    source: Literal["interactive", "extension"] = "interactive"
    streaming_behavior: Literal["steer", "follow_up"] | None = None


@dataclass(frozen=True, slots=True)
class InputHookResult:
    """Result of an `input` hook handler.

    `action="continue"` leaves the text unchanged, `"transform"` replaces it
    with `text` (transforms chain across handlers), and `"handled"` consumes
    the input entirely, optionally showing `message` to the user.
    """

    action: Literal["continue", "transform", "handled"] = "continue"
    text: str | None = None
    message: str | None = None


@dataclass(frozen=True, slots=True)
# [中文注释] 【拦截事件】工具执行前触发，允许扩展阻断高危命令或改写参数
class ToolCallHookEvent:
    """Payload for the `tool_call` hook, before a tool executes.

    Carries no tool-call id: the hook runs inside the tool executor seam,
    which the agent loop invokes without the id. Use the observation events
    (`tool_execution_start`/`tool_execution_end`) for id correlation.
    """

    tool_name: str
    arguments: Mapping[str, JSONValue]


@dataclass(frozen=True, slots=True)
class ToolCallHookResult:
    """Result of a `tool_call` hook handler.

    Set `block=True` (with an optional `reason`) to prevent execution, or
    return replacement `arguments` to rewrite the call. Blocking wins over
    argument rewrites and short-circuits remaining handlers.
    """

    block: bool = False
    reason: str | None = None
    arguments: Mapping[str, JSONValue] | None = None


@dataclass(frozen=True, slots=True)
# [中文注释] 【变换事件】工具执行后触发，允许扩展脱敏、裁剪或增强返回结果
class ToolResultHookEvent:
    """Payload for the `tool_result` hook, after a tool executes."""

    tool_name: str
    arguments: Mapping[str, JSONValue]
    result: AgentToolResult


@dataclass(frozen=True, slots=True)
class ToolResultHookResult:
    """Result of a `tool_result` hook handler; set fields to override."""

    content: str | None = None
    details: dict[str, JSONValue] | None = None


ExtensionHandler = Callable[[object, "ExtensionContext"], object | Awaitable[object]]
# Command handlers are sync-only: the slash-command path (CommandRegistry ->
# CodingSession.handle_command -> TUI submit) is synchronous end to end.
ExtensionCommandHandler = Callable[["str", "ExtensionCommandContext"], "str | None"]


@dataclass(frozen=True, slots=True)
```

**源码：`src/tau_coding/extensions/api.py`（L1028–L1185 · ExtensionAPI 核心注册方法（register_tool / register_command / on））**

```python
# [中文注释] 【扩展入口】暴露给插件作者的唯一受控接口：注册工具、命令、事件钩子与 UI 区块
class ExtensionAPI:
    """The object handed to each extension's `setup(tau)` entry point.

    Every method and property asserts the load generation first (Pi's
    ``assertActive`` parity): after `/reload` replaces the registration set,
    a `tau` object captured by the previous instance raises
    :class:`ExtensionError` on any use instead of silently acting against
    the new world.
    """

    def __init__(
        self,
        runtime: ExtensionRuntime,
        extension_name: str,
        generation: ExtensionGeneration | None = None,
        *,
        source_id: str | None = None,
    ) -> None:
        self._runtime = runtime
        self._extension_name = extension_name
        self._source_id = source_id or f"extension-name:{extension_name}"
        self._generation = generation if generation is not None else ExtensionGeneration()
        self._context = ExtensionContext(
            runtime,
            self._generation,
            extension_name=extension_name,
        )

    @property
    def name(self) -> str:
        """Return this extension's name."""
        self._generation.assert_active()
        return self._extension_name

    @property
    def context(self) -> ExtensionContext:
        """Return read-only session context."""
        self._generation.assert_active()
        return self._context

    def set_inference_provider(self, route: str | None) -> str:
        """Select or reset the active Hugging Face session route."""
        self._generation.assert_active()
        return self._runtime.session_view.set_inference_provider(route)

    # [中文注释] 【核心方法】向当前会话注册扩展自定义工具（自动融入系统提示词与工具循环）
    def register_tool(self, tool: AgentTool) -> None:
        """Register an agent tool (first registration per name wins)."""
        self._generation.assert_active()
        self._runtime.register_tool(self._source_id, self._extension_name, tool)

    def register_provider(self, provider: DynamicProvider) -> None:
        """Register or atomically replace this source's dynamic provider layer."""
        self._generation.assert_active()
        self._runtime.register_provider(self._source_id, provider)

    def update_provider(self, provider: DynamicProvider) -> bool:
        """Update this source's provider snapshot while preserving its layer token."""
        self._generation.assert_active()
        return self._runtime.update_provider(self._source_id, provider)

    def register_local_backend(self, backend: LocalBackend) -> None:
        """Register a backend paired with this source's provider layer."""
        self._generation.assert_active()
        self._runtime.register_local_backend(self._source_id, backend)

    # [中文注释] 【核心方法】向 CommandRegistry 注册扩展专属斜杠命令
    def register_command(
        self,
        name: str,
        handler: ExtensionCommandHandler,
        *,
        description: str = "",
        usage: str | None = None,
        aliases: tuple[str, ...] = (),
    ) -> None:
        """Register a slash command backed by this extension."""
        self._generation.assert_active()
        self._runtime.register_command(
            self._source_id,
            self._extension_name,
            name,
            handler,
            description=description,
            usage=usage,
            aliases=aliases,
        )

    def add_prompt_guideline(self, guideline: str) -> None:
        """Add a standalone guideline line to the system prompt.

        Tool-attached guidance belongs on the tool (`prompt_snippet`,
        `prompt_guidelines`); this is for behavioral guidance not tied to
        any tool. Duplicate lines are de-duplicated at prompt build time.
        """
        self._generation.assert_active()
        self._runtime.register_prompt_guideline(self._source_id, self._extension_name, guideline)

    def add_prompt_section(self, title: str | None, body: str) -> None:
        """Append a free-form, optionally titled section to the system prompt.

        Use this for structured, always-on extension context such as procedures,
        paragraphs, and code blocks. Use :meth:`add_prompt_guideline` for one
        behavioral bullet instead.
        """
        self._generation.assert_active()
        self._runtime.register_prompt_section(
            self._source_id,
            self._extension_name,
            title,
            body,
        )

    # [中文注释] 【核心方法】订阅任意生命周期事件或注册 input/tool_call/tool_result 拦截钩子
    def on(
        self,
        event: str,
        handler: ExtensionHandler | None = None,
    ) -> Callable[[ExtensionHandler], ExtensionHandler] | ExtensionHandler:
        """Subscribe to an event, directly or as a decorator."""
        self._generation.assert_active()
        if handler is not None:
            self._runtime.subscribe(self._source_id, event, handler)
            return handler

        def decorator(decorated: ExtensionHandler) -> ExtensionHandler:
            self._generation.assert_active()
            self._runtime.subscribe(self._source_id, event, decorated)
            return decorated

        return decorator

    def send_user_message(
        self,
        content: str,
        *,
        deliver_as: DeliverAs = "follow_up",
    ) -> None:
        """Queue a user message for the active or next agent run."""
        self._generation.assert_active()
        self._runtime.send_user_message(content, deliver_as=deliver_as)

    def register_message_renderer(
        self,
        custom_type: str,
        renderer: MessageRenderer,
    ) -> None:
        """Register a renderer for custom messages with this ``custom_type``.

        Ports Pi's ``registerMessageRenderer``: the first registration per
        ``custom_type`` wins. The renderer receives a :class:`CustomMessageView`
        and :class:`MessageRenderOptions` and returns a Rich-markup string; it
        must not return a Textual widget (that keeps extensions TUI-free).
        """
        self._generation.assert_active()
        self._runtime.register_message_renderer(
            self._source_id, self._extension_name, custom_type, renderer
        )

    def send_custom_message(
        self,
```

**源码：`src/tau_coding/extensions/runtime.py`（L204–L315 · ExtensionRuntime 运行时状态与生命周期初始化）**

```python
# [中文注释] 【扩展运行时】管理扩展代际、工具包装器、事件分发与生命周期优雅回收
class ExtensionRuntime:
    """Owns loaded extensions and dispatches events between them and a session.

    Each runtime belongs to one prepared session snapshot. Reload and
    destination replacement stage a fresh runtime, then retire the prior
    generation only after preparation succeeds. This prevents project extension
    registrations from crossing cwd trust boundaries.
    """

    def __init__(
        self,
        *,
        ui: UiBridge | None = None,
        durable_providers: Sequence[ProviderConfig] = (),
        credentials: CredentialReader | None = None,
        environment: Mapping[str, str] | None = None,
        built_in_extensions: Sequence[BuiltInExtension] | None = None,
        paths: TauPaths | None = None,
        built_in_credentials: CredentialStore | None = None,
        built_in_http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._generation = ExtensionGeneration()
        self._built_in_extensions = tuple(
            built_in_extension_registry.BUILT_IN_EXTENSIONS
            if built_in_extensions is None
            else built_in_extensions
        )
        self._built_ins_loaded = False
        self._durable_providers = tuple(durable_providers)
        self._provider_credentials = credentials
        self._provider_environment = environment
        built_in_paths = paths or TauPaths()
        resolved_built_in_credentials: CredentialStore = (
            built_in_credentials
            if built_in_credentials is not None
            else (
                cast(CredentialStore, credentials)
                if credentials is not None
                and all(
                    callable(getattr(credentials, name, None))
                    for name in ("set", "delete", "names")
                )
                else FileCredentialStore(credentials_path(built_in_paths))
            )
        )
        self._built_in_context = BuiltInExtensionContext(
            paths=built_in_paths,
            credential_store=resolved_built_in_credentials,
            environment=dict(environment) if environment is not None else dict(os.environ),
            http_client=built_in_http_client,
        )
        self._provider_registry = DynamicProviderRegistry(
            self._durable_providers,
            generation_id=self._generation.id,
            credentials=credentials,
            environment=environment,
        )
        self._local_backend_registry = LocalBackendRegistry(
            self._provider_registry,
            generation_id=self._generation.id,
        )
        self._retired_provider_registries: list[DynamicProviderRegistry] = []
        self._retired_local_backend_registries: list[LocalBackendRegistry] = []
        self._extensions: list[RegisteredExtension] = []
        self._tools: dict[str, RegisteredExtensionTool] = {}
        self._commands: dict[str, ExtensionCommand] = {}
        self._prompt_guidelines: list[tuple[str, str, str]] = []
        self._prompt_sections: list[tuple[str, str, PromptSection]] = []
        self._message_renderers: dict[str, tuple[str, str, MessageRenderer]] = {}
        self._renderer_failures_reported: set[str] = set()
        self._load_diagnostics: list[ResourceDiagnostic] = []
        self._runtime_diagnostics: list[ResourceDiagnostic] = []
        # Keep constructor-provided paths visible until ``load`` installs the
        # authoritative resource-path snapshot.
        self._paths: TauPaths = paths or TauPaths()
        self._session: BoundSession | None = None
        self._ui: UiBridge = ui or NullUiBridge()
        self._turn_requested: TurnRequestedCallback | None = None
        self._harness_unsubscribe: Callable[[], None] | None = None
        self._extension_turn_index = 0

    # -- loading -----------------------------------------------------------

    def load(
        self,
        paths: TauResourcePaths,
        *,
        extra_paths: Sequence[Path] = (),
        include_resource_dirs: bool = True,
        include_project_dir: bool = False,
        include_user_dir: bool = True,
    ) -> None:
        """Load built-ins, then discover extensions and run isolated setup."""
        self._paths = paths.paths or TauPaths(
            home=paths.root,
            agents_home=paths.agents_root or Path.home() / ".agents",
        )
        self._load_built_ins()
        result = load_extensions(
            paths,
            extra_paths=extra_paths,
            include_resource_dirs=include_resource_dirs,
            include_project_dir=include_project_dir,
            include_user_dir=include_user_dir,
        )
        self._load_diagnostics.extend(result.diagnostics)
        for extension in result.extensions:
            self._setup_extension(extension)

    def _load_built_ins(self) -> None:
        """Load each trusted declaration once, before filesystem sources."""
        if self._built_ins_loaded:
```

**源码：`src/tau_coding/extensions/runtime.py`（L1202–L1285 · run_input_hooks 输入改写与拦截链）**

```python
    # [中文注释] 【钩子链】按加载顺序依次运行所有 input 钩子，支持短路拦截或连续改写
    async def run_input_hooks(
        self,
        text: str,
        *,
        source: Literal["interactive", "extension"] = "interactive",
        streaming_behavior: Literal["steer", "follow_up"] | None = None,
    ) -> InputHookOutcome:
        """Run `input` hooks over prompt text; transforms chain, handled wins.

        `source`/`streaming_behavior` are surfaced to handlers on the
        `InputEvent` payload; they do not change chaining semantics.
        """
        current = text
        for owner, handler in self._handlers_for("input"):
            try:
                result = await _resolve(
                    handler(
                        InputEvent(
                            text=current,
                            source=source,
                            streaming_behavior=streaming_behavior,
                        ),
                        self._fresh_context(owner.source_id),
                    )
                )
            except Exception as exc:  # noqa: BLE001 - extensions are an isolation boundary
                self._record_runtime_failure(owner.name, "input", exc)
                continue
            if result is None:
                continue
            if not isinstance(result, InputHookResult):
                self._record_bad_result(owner.name, "input", result)
                continue
            if result.action == "handled":
                return InputHookOutcome(handled=True, text=current, message=result.message)
            if result.action == "transform" and result.text is not None:
                current = result.text
        return InputHookOutcome(handled=False, text=current)

    async def emit_event(self, event: object) -> None:
        """Dispatch one canonical agent or coding-session event to extensions."""
        event_type = getattr(event, "type", None)
        if not isinstance(event_type, str):
            raise TypeError("Extension events must expose a string type")
        handlers = list(self._handlers_for(event_type))
        handlers.extend(self._handlers_for(AGENT_EVENT_WILDCARD))
        for owner, handler in handlers:
            try:
                await _resolve(handler(event, self._fresh_context(owner.source_id)))
            except Exception as exc:  # noqa: BLE001 - extensions are an isolation boundary
                self._record_runtime_failure(owner.name, event_type, exc)

    async def _on_agent_event(self, event: AgentEvent) -> None:
        """Adapt core turn events to Pi's extension-facing session metadata."""
        extension_event: object = event
        if isinstance(event, AgentStartEvent):
            self._extension_turn_index = 0
        elif isinstance(event, AgentTurnStartEvent):
            extension_event = TurnStartEvent(
                turn_index=self._extension_turn_index,
                timestamp=time_ns() // 1_000_000,
            )
        elif isinstance(event, AgentTurnEndEvent):
            extension_event = TurnEndEvent(
                turn_index=self._extension_turn_index,
                message=event.message,
                tool_results=list(event.tool_results),
            )
        await self.emit_event(extension_event)
        if isinstance(event, AgentTurnEndEvent):
            self._extension_turn_index += 1

    async def _emit_lifecycle(self, event_name: str, payload: object) -> None:
        for owner, handler in self._handlers_for(event_name):
            try:
                await _resolve(handler(payload, self._fresh_context(owner.source_id)))
            except Exception as exc:  # noqa: BLE001 - extensions are an isolation boundary
                self._record_runtime_failure(owner.name, event_name, exc)

    # -- internals -------------------------------------------------------------

    def _handlers_for(self, event: str) -> Iterator[tuple[RegisteredExtension, ExtensionHandler]]:
        for extension in self._extensions:
            for handler in extension.handlers.get(event, ()):
```

### 21.4 官方实战扩展示例精读（`examples/extensions/`）

光看接口抽象不过瘾，直接看仓库自带的 4 个极简实战扩展——每个都不到 45 行，拷贝到 `~/.tau/extensions/` 立刻生效！

#### 示例 A：注册自定义工具（`examples/extensions/hello_tool.py`）

**源码：`examples/extensions/hello_tool.py`（L1–L35 · 最小自定义工具扩展）**

```python
"""Minimal Tau extension: one custom tool.

Install by copying into `~/.tau/extensions/`, or run:

    tau -e examples/extensions/hello_tool.py
"""

from tau_agent.messages import TextContent
from tau_agent.tools import AgentTool, AgentToolResult
from tau_coding.extensions import ExtensionAPI


async def _run_hello(tool_call_id, arguments, signal=None, on_update=None):  # noqa: ANN001, ANN202
    del tool_call_id, signal, on_update
    who = str(arguments.get("who", "world"))
    return AgentToolResult(content=[TextContent(text=f"Hello, {who}!")])


# [中文注释] 【扩展示例】最小插件入口：向 Tau 注册一个自定义 hello 工具
def setup(tau: ExtensionAPI) -> None:
    """Register the hello tool."""
    tau.register_tool(
        AgentTool(
            name="hello",
            label="hello",
            description="Greet someone by name.",
            parameters={
                "type": "object",
                "properties": {
                    "who": {"type": "string", "description": "Who to greet."},
                },
            },
            execute_fn=_run_hello,
            prompt_snippet="Greet someone by name.",
        )
    )
```

#### 示例 B：高危命令权限门禁（`examples/extensions/permission_gate.py`）

这 45 行代码极具实战价值：只要模型试图用 `bash` 跑 `rm -rf`、`git push --force` 这类高危命令，`tool_call` 钩子立刻在真正执行前把它拦下来，既可以弹出审批也可以直接返回 `block=True` 拒绝，让模型换一种安全方式完成任务！

**源码：`examples/extensions/permission_gate.py`（L1–L45 · 拦截高危 Bash 命令的权限门禁扩展）**

```python
"""Tau extension that blocks dangerous bash commands before they run.

Demonstrates the `tool_call` hook: return a blocking result and the tool
never executes; the model sees the block reason instead.

Install by copying into `~/.tau/extensions/`, or run:

    tau -e examples/extensions/permission_gate.py
"""

import re

from tau_coding.extensions import ExtensionAPI, ToolCallHookEvent, ToolCallHookResult

DANGEROUS_PATTERNS = (
    # rm with a flag cluster containing both r and f, in either order
    re.compile(r"\brm\s+-(?=[a-zA-Z]*r)(?=[a-zA-Z]*f)[a-zA-Z]+"),
    re.compile(r"\bgit\s+push\s+--force"),
    re.compile(r"\bgit\s+reset\s+--hard"),
    re.compile(r"\bchmod\s+-R\s+777\b"),
    re.compile(r"\bdd\s+if="),
    re.compile(r"\bmkfs\b"),
)


# [中文注释] 【安全示例】在 tool_call 钩子中正则拦截高危 Bash 命令并要求审批
def _gate_tool_call(event: ToolCallHookEvent, context) -> ToolCallHookResult | None:  # noqa: ANN001
    del context
    if event.tool_name != "bash":
        return None
    command = str(event.arguments.get("command", ""))
    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(command):
            return ToolCallHookResult(
                block=True,
                reason=(
                    f"command matches guarded pattern `{pattern.pattern}`; "
                    "ask the user to run it manually if it is intended"
                ),
            )
    return None


def setup(tau: ExtensionAPI) -> None:
    """Subscribe the bash guard."""
    tau.on("tool_call", _gate_tool_call)
```

#### 示例 C：动态注入系统提示词区块与侧边栏状态

**源码：`examples/extensions/prompt_section.py`（L1–L19 · 动态注入系统提示词区块）**

```python
"""Append structured, always-on instructions to Tau's system prompt."""

from tau_coding.extensions import ExtensionAPI


# [中文注释] 【扩展示例】通过 register_prompt_section 动态向系统提示词注入自定义段落
def setup(tau: ExtensionAPI) -> None:
    """Add a labeled procedure while this extension generation is active."""
    tau.add_prompt_section(
        "Review procedure",
        """Read the complete diff before editing.

Run the relevant checks before reporting success:

```bash
uv run pytest
uv run ruff check .
```
""",
    )
```

**源码：`examples/extensions/sidebar_status.py`（L1–L39 · 宿主托管的 TUI 侧边栏状态扩展）**

```python
"""Add a small, host-framed status section to Tau's TUI sidebar."""

from tau_coding.extensions import ExtensionAPI, ExtensionContext


# [中文注释] 【扩展示例】订阅会话与回合事件，实时更新宿主托管的 TUI 侧边栏状态
def setup(tau: ExtensionAPI) -> None:
    """Show and update a turn counter when the active frontend has a sidebar."""
    turn_count = 0

    def show(context: ExtensionContext) -> None:
        sidebar = getattr(context.ui, "sidebar", None)
        if sidebar is not None and sidebar.supported:
            sidebar.set_section(
                "turns",
                title="extension status",
                content=[f"[green]{turn_count}[/green] completed turns"],
            )

    def on_session_start(event: object, context: ExtensionContext) -> None:
        nonlocal turn_count
        del event
        turn_count = 0
        show(context)

    def on_turn_end(event: object, context: ExtensionContext) -> None:
        nonlocal turn_count
        del event
        turn_count += 1
        show(context)

    def on_session_shutdown(event: object, context: ExtensionContext) -> None:
        del event
        sidebar = getattr(context.ui, "sidebar", None)
        if sidebar is not None:
            sidebar.remove_section("turns")

    tau.on("session_start", on_session_start)
    tau.on("turn_end", on_turn_end)
    tau.on("session_shutdown", on_session_shutdown)
```

## Phase 22：上下文压缩与重放机制（Compaction Foundation）

### 22.1 设计动机：像“整理工作笔记”一样给长会话无限续命，且一字节不丢！

做大型重构时，聊上四五十轮，光 `read` 和 `bash` 的输出就能吃掉十几万 Token。新手常想到的两个土办法都有硬伤：
- **土办法 1（直接砍掉最早的消息）**：模型瞬间忘了最初的架构目标和约束条件，开始胡乱改代码；
- **土办法 2（把磁盘历史文件覆盖改成摘要）**：原始排查记录永久丢失，事后审计或想回退分支时彻底抓瞎。

Tau 结合 Phase 7 的追加写会话树，实现了极其优雅的**「无损滑动锚点压缩（First-Kept Anchor Compaction）」**：
- **磁盘上**：原始的 `E1..E6` 一个字节都不删，只在树末尾**追加**一条 `CompactionEntry`（里面写着总结 `E1..E6` 的结构化摘要，以及一个锚点指针 `first_kept_entry_id = E7`）。
- **重放给模型看时**：`SessionState` 看到这条压缩节点，自动把 `E1..E6` 折叠成一条精炼的摘要消息，然后原封不动接上最近的 `E7、E8、E9`——既保留了长期记忆，又保留了手头热乎的近期代码细节！

```mermaid
flowchart TB
    subgraph Disk["磁盘 JSONL 追加写日志 (全量无损 · 永不删改)"]
        direction LR
        D1["E1..E6 (早期历史)"] --> D2["E7 (first_kept 锚点)"] --> D3["E8..E9 (近期对话)"] --> D4["E10: CompactionEntry<br/>(summary + first_kept=E7)"]
    end

    subgraph Replay["重放后的活跃模型上下文 (精准瘦身)"]
        direction LR
        M1["摘要消息 (浓缩 E1..E6)"] --> M2["E7 (原文保留)"] --> M3["E8..E9 (原文保留)"] --> M4["后续新消息..."]
    end

    Trigger["触发条件:<br/>1. 手动 /compact<br/>2. 混合锚定估算超阈值<br/>3. 厂商报 Context Overflow 自动紧急压缩并重试"]

    Trigger --> D4
    Disk -->|"SessionState._apply_compaction()"| Replay

    style D4 fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style Replay fill:#f0f7f9,stroke:#164e63,stroke-width:1.5px,color:#0e3a4a
```
*图 22-1：Phase 22 无损滑动锚点压缩（First-Kept Anchor）与溢出自愈机制*

除了手动敲 `/compact [重点保留什么]`，Tau 还准备了**两道自动化安全网**：
1. **水位预警自动压缩**：每轮结束用 Phase 20.1 的混合锚定估算器看水位，快满时自动把旧历史压成摘要；
2. **溢出兜底自愈（Overflow Compact-and-Retry）**：哪怕极少数情况厂商直接报 Context Overflow，系统也能当场拦截错误、紧急压缩一次，然后透明重试，用户几乎无感！

### 22.2 核心源码精讲：`CodingSession.compact_detailed()`

**源码：`src/tau_coding/session.py`（L3223–L3335 · 手动与自动上下文压缩主干流程）**

```python
    # [中文注释] 【核心方法】生成 Pi 风格压缩摘要并追加 CompactionEntry，支持溢出自动重试
    async def compact_detailed(self, instructions: str | None = None) -> ManualCompactionResult:
        """Compact older context while preserving a real recent-entry boundary."""
        await self._flush_pending_message_writes(context=self._diagnostic_context())
        plan = self._recent_preserving_compaction_plan()
        if plan is None:
            raise ValueError("Not enough context to compact while preserving recent entries")
        tokens_before = self.context_token_estimate
        generated = await self._generate_compaction_summary(
            plan.messages_to_summarize,
            custom_instructions=instructions,
        )
        await self._append_compaction(
            generated.text,
            first_kept_entry_id=plan.first_kept_entry_id,
            tokens_before=tokens_before,
            usage=generated.usage,
            provider=generated.provider,
            model=generated.model,
            response_provider=generated.response_provider,
        )
        return ManualCompactionResult(
            summary=generated.text,
            first_kept_entry_id=plan.first_kept_entry_id,
            tokens_before=tokens_before,
            estimated_tokens_after=self.context_token_estimate,
            replaced_entry_count=plan.replaced_entry_count,
        )

    async def compact(self, instructions: str | None = None) -> str:
        """Generate a manual compaction summary and rebuild active context."""
        result = await self.compact_detailed(instructions)
        return f"Compacted {result.replaced_entry_count} context entries."

    async def aclose(self) -> None:
        """Close every owned extension/provider resource exactly once.

        Caller cancellation is remembered but cannot cancel the durable close
        task. The first call propagates it only after all ownership ledgers are
        discharged; later calls observe the same completed task idempotently.
        """
        close_task = self._close_task
        if close_task is None:
            close_task = asyncio.create_task(
                self._close_owned_resources(),
                name="tau-coding-session-close",
            )
            self._close_task = close_task

        cancelled = await _await_cleanup_completion(close_task)
        error: BaseException | None = None
        try:
            close_task.result()
        except BaseException as exc:  # all resources were attempted before this outcome
            error = exc
        if cancelled:
            raise asyncio.CancelledError
        if error is not None:
            raise error

    async def _close_owned_resources(self) -> None:
        """Run the sole close pass, continuing after individual failures."""
        error: BaseException | None = None
        try:
            if self._extension_runtime.active:
                await self._extension_runtime.emit_session_shutdown("quit")
        except BaseException as exc:
            error = exc

        # Final close has no successor sharing the UI bridge. Remove any
        # source-owned widgets/interceptors before invalidating the API.
        try:
            self._extension_runtime.clear_ui_components()
        except BaseException as exc:
            if error is None:
                error = exc

        # A runtime may already be synchronously retired by replacement. Close
        # still owns the async drain/containment step and must never skip it.
        try:
            await self._extension_runtime.aclose()
        except BaseException as exc:
            if error is None:
                error = exc

        # Remove each provider from the ownership ledger before its only close
        # attempt. One hostile provider cannot prevent later providers closing.
        providers = tuple(self._owned_providers)
        self._owned_providers.clear()
        for provider in providers:
            try:
                await provider.aclose()
            except BaseException as exc:
                if error is None:
                    error = exc

        if error is not None:
            raise error

    def handle_command(self, text: str) -> CommandResult:
        """Handle coding-session slash commands.

        Prompt-template slash commands are expansion directives, so they remain
        unhandled here and flow through `prompt()` for on-the-fly replacement.
        """
        if expand_prompt_template_command(text, self._prompt_templates) is not None:
            return CommandResult(handled=False)
        return self._command_registry.execute(self, text)

    def ensure_session_indexed(self) -> None:
        """Persist pending session metadata and add this session to the resume index."""
        if self._config.session_id is None or self._config.session_manager is None:
            return
        if self._config.session_manager.get_session(self._config.session_id) is None:
```

## Phase 23：TUI 进阶打磨与长对话性能优化

Phase 23（见 `dev-notes/architecture/phase-23-tui-polish.md` 与 `tui-long-transcript-performance.md`）告诉我们一个很朴素的道理：**架构好是底子，细节打磨决定了开发者愿不愿意天天用它**。在不破坏三层边界的前提下，Phase 23 集中攻克了 4 项终端体验痛点：

1. **防刷屏预览 + 内联彩色 Diff**：`read` / `bash` 成功输出默认只展示前几行预览加折叠提示；`edit` 工具则直接拿 Phase 5 存进 `details["unified_patch"]` 的补丁渲染红绿高亮 Diff，而且重启恢复会话时视觉分毫不差。
2. **有节制的 Markdown 渲染**：只对助手回复渲染 Markdown 标题与代码高亮；用户粘贴的原始日志和工具输出原样字面展示，绝不把报错堆栈里的下划线误解析成斜体。
3. **长对话有界 DOM 性能**：上千条消息如果全挂载到 Textual Widget 树里，滚轮会卡成 PPT；Tau 用时间戳缓存与有界窗口控制挂载节点数量，保持丝滑滚动。
4. **顺手的小确幸**：`Ctrl+K` 快速命令面板、拖拽文件进终端自动转 `@path`（`tui/file_drop.py`）、跨平台剪贴板（`tui/clipboard.py`）、终端标签页标题实时同步与长耗时任务结束桌面通知。

## Phase 24 & 25：会话树分支漫游（`/tree`）与系统命令（`/system`）

### 24.1 Phase 24：把追加写树变成可视化“时光机”

Phase 7 埋下的 `id` + `parent_id` 树状种子，到了 Phase 24 彻底开花结果！在 TUI 敲 `/tree`，整棵会话树像 Git 历史图一样展现在眼前：

- **按 `Enter`（轻盈穿越）**：只在内存里把 `active_leaf_id` 指针拨回到目标旧节点，此时磁盘还不动；等你发出下一句新指令，新消息自然以那个旧节点为父节点长出一条新分支！
- **按 `S`（带着经验穿越）**：假设你在分支 A 折腾了半小时发现此路不通，想退回分叉点改走分支 B，又怕新分支上的模型重复踩刚才的坑——按 `S` 会在离开前发起一次独立小请求，按固定五段式模板（**目标 Goal、约束 Constraints、进展 Progress、决策 Decisions、下一步 Next Steps**）把分支 A 的血泪教训浓缩成一条 `BranchSummaryEntry` 挂到新分支起点，绝不白交学费！

**源码：`src/tau_coding/branch_summary.py`（L68–L176 · 离轨分支摘要生成与五段式结构化提示词）**

```python
# [中文注释] 【分支摘要】独立于主转录发起单次模型请求，按五段式模板提炼旧分支经验
async def summarize_branch_messages_with_model(
    *,
    provider: ModelProvider,
    model: str,
    messages: Sequence[AgentMessage],
    custom_instructions: str | None = None,
    replace_instructions: bool = False,
) -> tuple[str, Usage, str | None] | None:
    """Return a generated summary, usage, and resolved provider, or None on failure."""
    if not messages:
        return None

    response: AssistantMessage | None = None
    response_usages: list[Usage] = []
    async for event in provider.stream_response(
        model=model,
        system=BRANCH_SUMMARY_SYSTEM_PROMPT,
        messages=[
            UserMessage(
                content=_branch_summary_prompt(
                    messages,
                    custom_instructions=custom_instructions,
                    replace_instructions=replace_instructions,
                )
            )
        ],
        tools=[],
    ):
        if isinstance(event, AssistantErrorEvent):
            return None
        if isinstance(event, AssistantDoneEvent):
            response = event.message
            response_usages.append(event.message.usage)

    if response is None:
        return None
    summary = response.text.strip()
    if not summary:
        return None
    return (
        _add_branch_summary_context(summary, messages),
        sum_usage(response_usages),
        response.response_provider,
    )


def _branch_summary_prompt(
    messages: Sequence[AgentMessage],
    *,
    custom_instructions: str | None = None,
    replace_instructions: bool = False,
) -> str:
    conversation = _serialize_branch_conversation(messages)
    if replace_instructions and custom_instructions:
        instructions = custom_instructions
    elif custom_instructions:
        instructions = f"{BRANCH_SUMMARY_PROMPT}\n\nAdditional focus: {custom_instructions}"
    else:
        instructions = BRANCH_SUMMARY_PROMPT
    return f"<conversation>\n{conversation}\n</conversation>\n\n{instructions}"


def _serialize_branch_conversation(messages: Sequence[AgentMessage]) -> str:
    parts: list[str] = []
    remaining_chars = MAX_SUMMARY_SOURCE_TOTAL_CHARS
    omitted_count = 0

    for index, message in enumerate(messages, start=1):
        rendered = _format_summary_source_message(message)
        if len(rendered) > remaining_chars:
            omitted_count = len(messages) - index + 1
            break
        parts.append(rendered)
        remaining_chars -= len(rendered)

    if omitted_count:
        parts.append(f"[... {omitted_count} message(s) omitted because the branch was too long]")

    return "\n\n".join(parts)


def _format_summary_source_message(message: AgentMessage) -> str:
    match message:
        case UserMessage():
            return f"[User]: {_trim_summary_source_text(message.text)}"
        case AssistantMessage():
            return _format_assistant_summary_source(message)
        case ToolResultMessage():
            status = "failed" if message.is_error else "ok"
            content = _trim_summary_source_text(message.text, max_chars=TOOL_RESULT_MAX_CHARS)
            return f"[Tool result: {message.tool_name} ({status})]: {content}"
        case _:
            return f"[{message.role}]: {_trim_summary_source_text(message_text(message))}"


def _format_assistant_summary_source(message: AssistantMessage) -> str:
    parts: list[str] = []
    content = _trim_summary_source_text(message.text)
    if content != "(empty)":
        parts.append(f"[Assistant]: {content}")
    if message.tool_calls:
        calls = [
            f"{call.name}({_format_tool_call_arguments(call.arguments)})"
            for call in message.tool_calls
        ]
        parts.append(f"[Assistant tool calls]: {'; '.join(calls)}")
    return "\n".join(parts) if parts else "[Assistant]: (empty)"


```

**源码：`src/tau_coding/session.py`（L1042–L1138 · CodingSession.branch_to_entry() 树节点跳转与摘要挂接）**

```python
    # [中文注释] 【树漫游】将活跃叶节点切换至历史任意节点，并可选挂接 BranchSummaryEntry
    async def branch_to_entry(
        self,
        entry_id: str,
        *,
        summarize: bool = False,
        custom_instructions: str | None = None,
        replace_instructions: bool = False,
    ) -> SessionTreeBranchResult:
        """Move the active leaf to a previous entry, preserving existing history."""
        if self._harness.is_running:
            raise RuntimeError(TREE_RUNNING_MESSAGE)
        await self._flush_pending_message_writes(context=self._diagnostic_context())
        entries = await self._read_session_entries()
        by_id = {entry.id: entry for entry in entries}
        if entry_id not in by_id:
            raise ValueError(f"Unknown session entry: {entry_id}")
        selected_entry = by_id[entry_id]
        if not _is_branchable_tree_entry(selected_entry):
            raise ValueError(f"Session entry cannot be branched from: {entry_id}")

        target_id: str | None = entry_id
        input_prefill: str | None = None
        summary_entry: BranchSummaryEntry | None = None
        if summarize:
            abandoned_messages = _messages_after_entry_on_active_path(
                entries,
                entry_id,
                self._last_parent_id,
            )
            if abandoned_messages:
                generated = await self._summarize_branch_messages(
                    abandoned_messages,
                    custom_instructions=custom_instructions,
                    replace_instructions=replace_instructions,
                )
                summary_entry = BranchSummaryEntry(
                    parent_id=entry_id,
                    branch_root_id=entry_id,
                    summary=generated.text,
                    usage=generated.usage,
                    provider=generated.provider,
                    model=generated.model,
                    response_provider=generated.response_provider,
                )
                await self._append_session_entry(summary_entry)
                target_id = summary_entry.id
        elif selected_entry.type == "message" and isinstance(selected_entry.message, UserMessage):
            target_id = selected_entry.parent_id
            input_prefill = selected_entry.message.text

        self._preview_model = None
        self._preview_thinking = None
        self._preview_thinking_explicit = False
        self._preview_thinking_choice = None
        self._last_parent_id = target_id

        # Plain navigation is in-memory only. A summary above is the sole write,
        # and becomes the file-order tip when present.
        await self._refresh_persisted_state(leaf_id=target_id)
        history_repair = await self._persist_active_tool_history_repairs()
        if history_repair is None:
            self._harness.replace_messages(self._state.messages)
        self._invalidate_context_usage_cache()
        self._thinking_level = _state_thinking_level(
            self._state,
            default=_default_thinking_level_for_active_model(self),
        )
        self._sync_thinking_level_to_active_model()
        self._refresh_runtime_provider()
        suffix = " with branch summary" if summary_entry is not None else ""
        if history_repair is not None:
            suffix += " and repaired malformed tool history"
        if input_prefill is not None:
            return SessionTreeBranchResult(
                message=f"Branched session before {entry_id}{suffix}.",
                input_prefill=input_prefill,
            )
        return SessionTreeBranchResult(message=f"Branched session at {target_id}{suffix}.")

    @property
    def thinking_level(self) -> ThinkingLevel:
        """Return the active thinking mode for future turns."""
        choice = ModelChoice(self.provider_name, self.model)
        if self._preview_thinking is not None and self._preview_thinking_choice == choice:
            return self._preview_thinking
        return self._thinking_level

    @property
    def available_thinking_levels(self) -> tuple[ThinkingLevel, ...]:
        """Return thinking modes supported by the active provider/model."""
        dynamic = self._active_dynamic_provider
        if dynamic is not None:
            model = self._active_dynamic_model
            if model is None:
                return ()
            return model.thinking_levels or ()
        if self._provider_settings is None:
```

### 24.2 Phase 25：`/system` 零污染诊断命令

当你同时开启了全局 `AGENTS.md`、子目录 `AGENTS.md`、多个技能、自定义 `SYSTEM.md` 和扩展区块时，最常想确认的就是：“现在发给大模型的最终系统提示词到底长啥样？”

Phase 25 的 `/system` 直接读取 Phase 10 的 `SystemPromptInspection`，把最终拼好的完整提示词与每块来源直接展示在终端——**零 API 请求、不塞进 `session.messages`、不写入任何 JSONL**，是排查提示词冲突的 X 光机。

## Phase 28：Pi 兼容 Headless JSON-RPC 协议（`tau --mode rpc`）

### 28.1 设计动机：把 Tau 变成任意 IDE、桌面端或移动端的无头引擎

Phase 28（`src/tau_coding/rpc.py`）是对整套三层架构的**终极验收**！只要执行 `tau --mode rpc`，Tau 立刻卸下终端界面，变身成一个通过标准输入输出（`stdin` / `stdout`）收发 **JSONL（每行一条 JSON）** 的无头后台引擎——无论你想用 VS Code 插件、Tauri 桌面应用、Web 网页还是手机端套壳驱动 Tau，只需按统一协议往 `stdin` 写 JSON、从 `stdout` 读事件流即可！

> [!TIP] **🐍 Python / 工程加油站：Python / 并发加油站：为什么 `RpcServer` 需要 `task_group` + `anyio.Lock`？**
> 1. **为什么开后台任务组（`anyio.create_task_group`）？** 如果 `prompt()` 阻塞了主读取循环，那模型正在生成时，前端发过来的 `abort`（取消）和 `steer`（中途插话）命令就会被堵在 `stdin` 管道里根本读不到！把 `prompt()` 丢进后台任务跑，主循环就能随时响应新指令。
> 2. **为什么给 `stdout` 加一把 `anyio.Lock`？** 后台任务不断往 `stdout` 吐流式 `event`，主循环同时也在往 `stdout` 回命令 `response`。没有锁保护，两条 JSON 的字节一旦交错拼在同一行，前端 `json.loads()` 就会直接解析崩溃！一把轻量异步锁，让每行 JSON 永远完整无缺。

```mermaid
flowchart LR
    Host["外部宿主<br/>(IDE 插件 / Tauri / Web / 移动端)"]

    subgraph RPC["tau --mode rpc (RpcServer)"]
        Reader["stdin 读取主循环<br/>(永不阻塞)"]
        TG["anyio.TaskGroup 后台任务<br/>运行 session.prompt()"]
        Ctrl["实时控制指令<br/>steer / follow_up / abort / get_state"]
        Lock["anyio.Lock 串行写锁<br/>(防止 JSON 字节交错)"]
    end

    Host -->|"stdin: 每行一条 JSON 命令"| Reader
    Reader -->|"prompt 指令派发到后台"| TG
    Reader -->|"控制指令即时响应"| Ctrl
    Ctrl -.->|"中断或插话"| TG
    TG -->|"流式 AgentEvent"| Lock
    Ctrl -->|"命令 response"| Lock
    Lock -->|"stdout: 严格每行一条 JSONL"| Host

    style Lock fill:#fefce8,stroke:#b45309,stroke-width:2px,color:#92400e
    style Host fill:#164e63,color:#ffffff,stroke:#0e3a4a
```
*图 28-1：Phase 28 Headless JSON-RPC 并发任务组与 `anyio.Lock` 串行输出架构*

### 28.2 核心源码精讲：`src/tau_coding/rpc.py`

**源码：`src/tau_coding/rpc.py`（L143–L295 · RpcServer 主循环、并发任务组与指令分发核心）**

```python
# [中文注释] 【无头引擎】基于 stdin/stdout JSONL 的 Pi 兼容 RPC 服务，供 IDE/桌面/移动端集成
class RpcServer:
    """Read Pi-style commands and stream responses/events as strict JSONL."""

    def __init__(
        self,
        session: RpcSession,
        *,
        stdin: IO[str] | None = None,
        stdout: IO[str] | None = None,
    ) -> None:
        self._session = session
        self._stdin = stdin or sys.stdin
        self._stdout = stdout or sys.stdout
        self._write_lock = anyio.Lock()
        self._active_prompt_tasks = 0

    # [中文注释] 【主事件循环】在 AnyIO TaskGroup 中并发处理流式推理与实时 steer/abort 控制
    async def run(self) -> None:
        """Serve commands until stdin reaches EOF."""
        await self._session.emit_pending_session_start()
        async with anyio.create_task_group() as tasks:
            while True:
                line = await anyio.to_thread.run_sync(self._stdin.readline)
                if line == "":
                    break
                if line.endswith("\n"):
                    line = line[:-1]
                if line.endswith("\r"):
                    line = line[:-1]
                if not line:
                    continue
                if len(line.encode("utf-8")) > _MAX_RECORD_BYTES:
                    await self._error(None, "parse", "RPC record exceeds 16 MiB")
                    continue
                try:
                    value = json.loads(line)
                except json.JSONDecodeError as exc:
                    await self._error(None, "parse", f"Failed to parse command: {exc.msg}")
                    continue
                if not isinstance(value, dict):
                    await self._error(None, "parse", "Command must be a JSON object")
                    continue
                await self._dispatch(cast(dict[str, object], value), tasks)
            if self._active_prompt_tasks:
                self._session.cancel()
        await self._session.aclose()

    # [中文注释] 【指令路由】将 JSON-RPC 指令无重复逻辑地直接映射至 CodingSession 公共方法
    async def _dispatch(self, command: dict[str, object], tasks: anyio.abc.TaskGroup) -> None:
        request_id = command.get("id")
        command_type = command.get("type")
        if not isinstance(command_type, str):
            await self._error(request_id, "parse", "Command requires a string 'type'")
            return
        try:
            if command_type in {"prompt", "steer", "follow_up"}:
                message = _required_string(command, "message")
                behavior: Literal["steer", "follow_up"] | None = None
                if command_type == "steer":
                    behavior = "steer"
                elif command_type == "follow_up":
                    behavior = "follow_up"
                explicit = command.get("streamingBehavior")
                if explicit is not None:
                    if explicit not in {"steer", "followUp"}:
                        raise ValueError("streamingBehavior must be 'steer' or 'followUp'")
                    behavior = "follow_up" if explicit == "followUp" else "steer"
                if self._active_prompt_tasks and behavior is None:
                    raise ValueError(
                        "Agent is already streaming; set streamingBehavior to steer or followUp"
                    )
                stream = self._session.prompt(message, streaming_behavior=behavior)
                try:
                    first_event = await anext(stream)
                except StopAsyncIteration:
                    await self._response(request_id, command_type)
                    return
                self._active_prompt_tasks += 1
                await self._response(request_id, command_type)
                tasks.start_soon(self._run_prompt, stream, first_event)
                return
            if command_type == "abort":
                self._session.cancel()
                await self._response(request_id, command_type)
                return
            if command_type == "get_state":
                await self._response(
                    request_id,
                    command_type,
                    {
                        "model": _model_wire(self._session),
                        "thinkingLevel": self._session.thinking_level,
                        "isStreaming": self._active_prompt_tasks > 0,
                        "isCompacting": False,
                        "steeringMode": "one-at-a-time",
                        "followUpMode": "one-at-a-time",
                        "sessionFile": _session_file(self._session),
                        "sessionId": self._session.session_id or "",
                        "sessionName": self._session.session_title,
                        "autoCompactionEnabled": self._session.auto_compaction_enabled,
                        "messageCount": len(self._session.messages),
                        "pendingMessageCount": self._session.queued_message_count,
                    },
                )
                return
            if command_type == "get_messages":
                await self._response(
                    request_id, command_type, {"messages": list(self._session.messages)}
                )
                return
            if command_type == "get_available_models":
                await self._response(
                    request_id,
                    command_type,
                    {
                        "models": [
                            _model_wire(self._session, choice=choice)
                            for choice in self._session.available_model_choices
                        ]
                    },
                )
                return
            if command_type == "set_model":
                provider = command.get("provider", self._session.provider_name)
                if not isinstance(provider, str):
                    raise ValueError("provider must be a string")
                self._session.set_model_choice(
                    ModelChoice(
                        provider_name=provider,
                        model=_required_string(command, "modelId"),
                    )
                )
                await self._response(request_id, command_type, _model_wire(self._session))
                return
            if command_type == "cycle_model":
                choices = self._session.available_model_choices
                if len(choices) <= 1:
                    await self._response(request_id, command_type, None, include_data=True)
                    return
                current = ModelChoice(
                    provider_name=self._session.provider_name,
                    model=self._session.model,
                )
                try:
                    index = choices.index(current)
                except ValueError:
                    index = -1
                choice = choices[(index + 1) % len(choices)]
                self._session.set_model_choice(choice)
                await self._response(
                    request_id,
                    command_type,
                    {
                        "model": _model_wire(self._session),
                        "thinkingLevel": self._session.thinking_level,
```

### 28.3 实战示例：用 30 行 Python 子进程驱动 `tau --mode rpc`

如果你正打算给 Tau 写一个自己的桌面端或 Web 后端，下面这 30 行就是最精简的双向对接模板：

```python
import json, subprocess

proc = subprocess.Popen(
    ["tau", "--mode", "rpc", "--cwd", "."],
    stdin=subprocess.PIPE,
    stdout=subprocess.PIPE,
    text=True,
    bufsize=1,
)

def send(cmd: dict):
    proc.stdin.write(json.dumps(cmd, ensure_ascii=False) + "\n")
    proc.stdin.flush()

# 1. 查询当前会话状态
send({"id": "req-1", "type": "get_state"})

# 2. 发送提示词（流式事件将持续按行推送到 stdout）
send({"id": "req-2", "type": "prompt", "message": "列出当前目录下的主要模块"})

for line in proc.stdout:
    msg = json.loads(line)
    if msg.get("type") == "response":
        print(f"[RPC 响应] id={msg.get('id')} ok={msg.get('success')}")
    elif msg.get("type") == "message_update":
        ev = msg.get("assistantMessageEvent", {})
        if ev.get("type") == "text_delta":
            print(ev.get("delta", ""), end="", flush=True)
    elif msg.get("type") == "agent_end":
        print("\n[RPC 回合结束]")
        break

proc.stdin.close()
proc.wait()
```

## 全书总览与二次开发通关指南

回顾从 Phase 0 到 Phase 28 的完整演进，Tau 之所以能用极高的代码内聚度支撑起如此丰富的特性，全靠**六条一以贯之的架构不变量**：

| 维度 | 核心机制 | 对应核心源码 |
| :--- | :--- | :--- |
| **依赖方向** | `tau_coding → tau_agent → tau_ai` 严禁逆向 | 全仓库包结构 |
| **统一数据协议** | `WireModel` 自动 camelCase + 判别联合事件流 | `tau_agent/messages.py`, `events.py` |
| **模型解耦** | `ModelProvider` + `canonicalize_provider_stream` | `tau_ai/stream.py`, `openai_compatible.py` |
| **推理闭环** | 双层 Loop + Steering 跳工具 + ToolHistory 自愈 | `tau_agent/loop.py`, `harness.py` |
| **记忆与压缩** | 追加写树状 JSONL + `first_kept` 锚点重放 | `tau_agent/session/memory.py`, `storage.py` |
| **前端与生态** | 纯状态适配器 + ExtensionAPI 钩子 + Headless RPC | `tui/adapter.py`, `extensions/runtime.py`, `rpc.py` |

#### 推荐动手进阶路径
1. **入门练手（1 小时）**：在第一篇四步复刻 `mini_tau` 的基础上，仿照 `examples/extensions/hello_tool.py` 和 `permission_gate.py`，在 `~/.tau/extensions/` 写一个自己的工具或高危命令审批门禁，用 `tau -e` 加载验证。
2. **中级定制（半天）**：仅导入 `tau_agent` + `tau_ai`，不依赖 `tau_coding`，用 `AgentHarness` 组装一个你自己的垂直领域 Agent（如数据库诊断助手或文档审校助手），复用 `JsonlSessionStorage` 获得开箱即用的树状记忆。
3. **高级集成（1–2 天）**：基于 Phase 28 的 `tau --mode rpc`，用任何你熟悉的前端框架（Tauri / React / 移动端 WebView）接入 `stdin`/`stdout` JSONL 流，复刻一套自带分支切换、工具 Diff 预览与中途 Steering 插话能力的图形化 Coding Agent 客户端！

## Phase 21 & 28 深入专题：扩展加载细节、受信任内置扩展与 RPC 完整协议映射

### 21.5 扩展加载器底层实现与受信任内置扩展（`loader.py` & `built_in_extensions.py`）

检验一套插件系统设计得好不好，有一个终极试金石——**“框架作者自己愿不愿意用这套插件 API 来写官方内置功能？”** 下面精读 `extensions/loader.py` 后半段（`pyproject.toml` 清单解析与异常隔离动态导入），再看 `built_in_extensions.py` 如何把 `llama.cpp` 本地推理后端当成一个“受信任内置扩展”挂进同一套扩展运行时，真正做到“吃自己的狗粮（Dogfooding）”！

**源码：`src/tau_coding/extensions/loader.py`（L186–L375 · 扩展目录遍历、Manifest 解析与异常隔离动态导入）**

```python
# [中文注释] 【隔离加载】动态导入扩展并调用 setup(api)，单模块异常仅记诊断不崩会话
def load_extensions(
    paths: TauResourcePaths,
    *,
    extra_paths: Sequence[Path] = (),
    include_resource_dirs: bool = True,
    include_project_dir: bool = False,
    include_user_dir: bool = True,
) -> ExtensionLoadResult:
    """Discover and import extensions, isolating per-extension failures."""
    discovered, diagnostics = discover_extensions(
        paths,
        extra_paths=extra_paths,
        include_resource_dirs=include_resource_dirs,
        include_project_dir=include_project_dir,
        include_user_dir=include_user_dir,
    )
    # Discovery freezes every source before any import. Extension code may
    # mutate entry or parent symlinks during import/setup, but ownership stays
    # tied to the canonical source selected by the host.
    loaded: list[LoadedExtension] = []
    all_diagnostics = list(diagnostics)
    for entry in discovered:
        source_id = entry.source_id
        if source_id is None:  # defensive: discovery always assigns it
            raise RuntimeError(f"extension source identity was not frozen: {entry.path}")
        extension, entry_diagnostics = _load_extension(entry, source_id=source_id)
        all_diagnostics.extend(entry_diagnostics)
        if extension is not None:
            loaded.append(extension)
    return ExtensionLoadResult(
        extensions=tuple(loaded),
        diagnostics=tuple(all_diagnostics),
    )


def _discover_in_dir(
    directory: Path,
    diagnostics: list[ResourceDiagnostic],
    *,
    source: ExtensionSource,
) -> Iterator[DiscoveredExtension]:
    if not directory.is_dir():
        return
    for path in sorted(directory.iterdir(), key=lambda item: item.name):
        if path.name.startswith(("_", ".")):
            continue
        if path.is_file() and path.suffix == ".py":
            yield DiscoveredExtension(name=path.stem, path=path, source=source)
        elif path.is_dir():
            manifest_entries = _manifest_entries(path, diagnostics)
            if manifest_entries:
                yield from (replace(entry, source=source) for entry in manifest_entries)
                continue
            entry_file = path / "extension.py"
            if entry_file.is_file():
                yield DiscoveredExtension(
                    name=path.name,
                    path=entry_file,
                    package_dir=path,
                    source=source,
                )


def _manifest_entries(
    directory: Path, diagnostics: list[ResourceDiagnostic]
) -> list[DiscoveredExtension]:
    """Resolve entry files declared in `<dir>/pyproject.toml` under `[tool.tau]`.

    Pi's loader resolves a directory's `package.json` `pi.extensions` field
    before falling back to the `index.ts` convention ("complex packages must
    use package.json manifest"); `tool.tau.extensions` is the Python-shaped
    equivalent. An empty result means "no usable manifest" and callers fall
    back to the `extension.py` convention.
    """
    manifest = directory / "pyproject.toml"
    if not manifest.is_file():
        return []
    try:
        with manifest.open("rb") as handle:
            data = tomllib.load(handle)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        diagnostics.append(
            ResourceDiagnostic(
                kind="extension",
                path=manifest,
                message=f"could not parse pyproject.toml: {exc}",
            )
        )
        return []
    tool_table = data.get("tool")
    tau_table = tool_table.get("tau") if isinstance(tool_table, dict) else None
    declared = tau_table.get("extensions") if isinstance(tau_table, dict) else None
    if declared is None:
        return []
    if not isinstance(declared, list) or not all(isinstance(item, str) for item in declared):
        diagnostics.append(
            ResourceDiagnostic(
                kind="extension",
                path=manifest,
                message="`tool.tau.extensions` must be a list of file paths",
                severity="error",
            )
        )
        return []
    entries: list[DiscoveredExtension] = []
    for item in declared:
        entry_file = directory / item
        if not entry_file.is_file():
            diagnostics.append(
                ResourceDiagnostic(
                    kind="extension",
                    path=manifest,
                    message=f"declared extension entry does not exist: {item}",
                    severity="error",
                )
            )
            continue
        # Manifest entries always load as packages: the manifest exists to
        # point at structured layouts (e.g. src/<pkg>/extension.py), where
        # sibling modules must stay reachable through relative imports.
        name = entry_file.parent.name if entry_file.stem == "extension" else entry_file.stem
        entries.append(
            DiscoveredExtension(name=name, path=entry_file, package_dir=entry_file.parent)
        )
    return entries


def _load_extension(
    entry: DiscoveredExtension,
    *,
    source_id: str,
) -> tuple[LoadedExtension | None, list[ResourceDiagnostic]]:
    global _load_counter
    _load_counter += 1
    module_name = f"{_MODULE_NAME_PREFIX}_{_slugify(entry.name)}_{_load_counter}"

    # Directory extensions load as real packages so sibling modules are
    # reachable with relative imports and stay namespaced in sys.modules.
    search_locations = [str(entry.package_dir)] if entry.package_dir is not None else None
    spec = spec_from_file_location(
        module_name,
        entry.path,
        submodule_search_locations=search_locations,
    )
    if spec is None or spec.loader is None:
        return None, [_error_diagnostic(entry, f"could not create an import spec for {entry.path}")]

    module = module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException as exc:  # noqa: BLE001 - extensions are an isolation boundary
        del sys.modules[module_name]
        return None, [_error_diagnostic(entry, f"failed to import extension: {exc!r}")]

    setup = getattr(module, EXTENSION_ENTRY_ATTRIBUTE, None)
    if not callable(setup):
        del sys.modules[module_name]
        return None, [
            _error_diagnostic(
                entry,
                "extension does not define a callable "
                f"`{EXTENSION_ENTRY_ATTRIBUTE}(tau)` entry point",
            )
        ]
    if iscoroutinefunction(setup):
        del sys.modules[module_name]
        return None, [
            _error_diagnostic(
                entry,
                f"`{EXTENSION_ENTRY_ATTRIBUTE}` must be a sync function"
                " (async setup is not supported)",
            )
        ]

    return LoadedExtension(
        name=entry.name,
        path=entry.path,
        source_id=source_id,
        setup=setup,
        source=entry.source,
    ), []


def unload_extension_modules() -> int:
    """Remove previously imported extension modules from `sys.modules`.

    Used by reload so re-discovered extensions import fresh module objects.
    Returns the number of modules removed.
    """
```

**源码：`src/tau_coding/built_in_extensions.py`（L1–L114 · 受信任内置扩展（llama.cpp）注册框架）**

```python
"""Trusted extension declarations bundled with Tau."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from inspect import iscoroutinefunction
from typing import TYPE_CHECKING

import httpx

from tau_coding.credentials import CredentialStore
from tau_coding.paths import TauPaths

if TYPE_CHECKING:
    from tau_coding.extensions.api import ExtensionAPI


@dataclass(frozen=True, slots=True)
class BuiltInExtensionContext:
    """Trusted runtime dependencies supplied only to bundled extensions.

    Filesystem extensions receive the ordinary :class:`ExtensionAPI` only. The
    context exists so a bundled integration uses the session's Tau home,
    credential store, environment snapshot, and deterministic HTTP client
    rather than silently reaching process-global defaults.
    """

    paths: TauPaths
    credential_store: CredentialStore
    environment: Mapping[str, str]
    http_client: httpx.AsyncClient | None = None


BuiltInExtensionSetup = Callable[["ExtensionAPI"], None]
BuiltInExtensionContextSetup = Callable[["ExtensionAPI", BuiltInExtensionContext], None]


@dataclass(frozen=True, slots=True)
# [中文注释] 【内置扩展】以受信任隐藏扩展形态挂载 llama.cpp 等官方能力，验证 API 完备性
class BuiltInExtension:
    """One trusted extension setup function shipped as part of Tau.

    Built-ins use the normal extension API and runtime lifecycle. They differ
    only in provenance: Tau declares their callable directly, loads them before
    filesystem extensions, and may hide them from ordinary extension listings.
    """

    name: str
    setup: BuiltInExtensionSetup
    hidden: bool = True
    setup_with_context: BuiltInExtensionContextSetup | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("Built-in extension name must be a non-empty string")
        if self.name != self.name.strip():
            raise ValueError("Built-in extension name must not have surrounding whitespace")
        if not callable(self.setup):
            raise ValueError("Built-in extension setup must be callable")
        setup_call = type(self.setup).__call__
        if iscoroutinefunction(self.setup) or iscoroutinefunction(setup_call):
            raise ValueError("Built-in extension setup must be a sync function")
        if not isinstance(self.hidden, bool):
            raise ValueError("Built-in extension hidden flag must be a boolean")
        if self.setup_with_context is not None:
            if not callable(self.setup_with_context):
                raise ValueError("Built-in contextual setup must be callable")
            context_setup_call = type(self.setup_with_context).__call__
            if iscoroutinefunction(self.setup_with_context) or iscoroutinefunction(
                context_setup_call
            ):
                raise ValueError("Built-in contextual setup must be a sync function")

    @property
    def source_id(self) -> str:
        """Return the stable host-owned source identity for this declaration."""
        return f"built-in:{self.name}"


def _llama_cpp_setup(api: ExtensionAPI) -> None:
    """Load the product extension with its normal process dependencies."""
    from tau_coding.extensions.builtins.llama_cpp import setup

    setup(api)


def _llama_cpp_setup_with_context(
    api: ExtensionAPI,
    context: BuiltInExtensionContext,
) -> None:
    """Load the product extension lazily with trusted runtime dependencies."""
    from tau_coding.extensions.builtins.llama_cpp import setup

    setup(api, context)


# Product capabilities are declared explicitly so filesystem discovery or
# project inputs cannot change what Tau treats as trusted.
BUILT_IN_EXTENSIONS: tuple[BuiltInExtension, ...] = (
    BuiltInExtension(
        name="llama.cpp",
        setup=_llama_cpp_setup,
        hidden=True,
        setup_with_context=_llama_cpp_setup_with_context,
    ),
)

__all__ = [
    "BUILT_IN_EXTENSIONS",
    "BuiltInExtension",
    "BuiltInExtensionContext",
    "BuiltInExtensionContextSetup",
    "BuiltInExtensionSetup",
]
```

#### 动态 Provider 认证原语（`src/tau_coding/extensions/providers.py`）

扩展不仅可以注册工具和命令，还可以注册动态模型提供方（`DynamicProvider`），并通过三种显式认证契约（`RequiredApiKey`、`OptionalApiKey`、`NoAuth`）与 Phase 18 的统一凭证库无缝对接：

**源码：`src/tau_coding/extensions/providers.py`（L43–L200 · 扩展动态 Provider 与 Required/Optional/NoAuth 认证契约）**

```python
class DynamicProviderError(ValueError):
    """Raised when a dynamic provider contract is invalid."""


class ProviderAuthError(RuntimeError):
    """Raised when required provider authentication cannot be resolved."""


class _MissingRequiredApiKeyError(ProviderAuthError):
    """Host-authored missing-key guidance safe to preserve at runtime boundaries."""


class CredentialReader(Protocol):
    """Read-only credential lookup used by dynamic auth strategies."""

    def get(self, name: str) -> str | None: ...


@dataclass(frozen=True, slots=True)
class ProviderAuthContext:
    """Secret-bearing inputs available only while resolving provider auth."""

    credentials: CredentialReader = field(repr=False)
    environment: Mapping[str, str] = field(repr=False)


@dataclass(frozen=True, slots=True)
class ResolvedProviderAuth:
    """Authentication resolved immediately before refresh or runtime creation.

    Secret-bearing fields are deliberately omitted from ``repr``. This value is
    runtime-only and has no serialization helper.
    """

    api_key: str | None = field(default=None, repr=False)
    headers: Mapping[str, str] = field(default_factory=dict, repr=False)
    source: str = field(default="none", repr=False)
    omit_authorization_header: bool = True

    def __post_init__(self) -> None:
        if self.api_key is not None and (
            not isinstance(self.api_key, str) or not self.api_key.strip()
        ):
            raise ProviderAuthError("Resolved provider API key must be a non-empty string or None")
        if not isinstance(self.omit_authorization_header, bool):
            raise ProviderAuthError("Authorization omission flag must be a boolean")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ProviderAuthError("Authentication source must be a non-empty string")
        headers = _string_mapping(self.headers, "Auth headers")
        has_authorization = _has_header(headers, "authorization")
        if self.api_key is None and not self.omit_authorization_header and not has_authorization:
            raise ProviderAuthError(
                "Resolved provider auth must supply an API key or Authorization header"
            )
        object.__setattr__(self, "headers", headers)


class ProviderAuth(Protocol):
    """Resolve dynamic provider authentication without persisting it."""

    async def resolve(self, context: ProviderAuthContext) -> ResolvedProviderAuth: ...


@dataclass(frozen=True, slots=True)
# [中文注释] 【认证契约】声明扩展动态 Provider 必须提供有效 API Key 才可激活
class RequiredApiKey:
    """Resolve a required API key from Tau credentials, then the environment."""

    credential_name: str
    env_var: str

    def __post_init__(self) -> None:
        _require_non_empty(self.credential_name, "Credential name")
        _require_non_empty(self.env_var, "Environment variable")

    async def resolve(self, context: ProviderAuthContext) -> ResolvedProviderAuth:
        stored = context.credentials.get(self.credential_name)
        if stored:
            return ResolvedProviderAuth(
                api_key=stored,
                source="stored credential",
                omit_authorization_header=False,
            )
        environment_value = context.environment.get(self.env_var)
        if environment_value:
            return ResolvedProviderAuth(
                api_key=environment_value,
                source=f"environment variable {self.env_var}",
                omit_authorization_header=False,
            )
        raise _MissingRequiredApiKeyError(
            f"Missing required authentication. Store credential `{self.credential_name}` "
            f"or set {self.env_var}."
        )


@dataclass(frozen=True, slots=True)
class OptionalApiKey:
    """Resolve an optional API key, omitting Authorization when absent."""

    credential_name: str
    env_var: str

    def __post_init__(self) -> None:
        _require_non_empty(self.credential_name, "Credential name")
        _require_non_empty(self.env_var, "Environment variable")

    async def resolve(self, context: ProviderAuthContext) -> ResolvedProviderAuth:
        stored = context.credentials.get(self.credential_name)
        if stored:
            return ResolvedProviderAuth(
                api_key=stored,
                source="stored credential",
                omit_authorization_header=False,
            )
        environment_value = context.environment.get(self.env_var)
        if environment_value:
            return ResolvedProviderAuth(
                api_key=environment_value,
                source=f"environment variable {self.env_var}",
                omit_authorization_header=False,
            )
        return ResolvedProviderAuth()


@dataclass(frozen=True, slots=True)
# [中文注释] 【认证契约】声明本地推理后端（如 Ollama/llama.cpp）无需认证头
class NoAuth:
    """Authentication strategy that never reads credentials or environment."""

    async def resolve(self, context: ProviderAuthContext) -> ResolvedProviderAuth:
        del context
        return ResolvedProviderAuth()


@dataclass(frozen=True, slots=True)
class ProviderModel:
    """One model in a complete dynamic provider snapshot.

    Unknown metadata remains ``None``. Runtime headers are never represented in
    ``repr`` and this type intentionally has no generic persistence method.
    """

    id: str
    display_name: str | None = None
    api: ProviderApi | None = None
    base_url: str | None = None
    reasoning: bool | None = None
    input_modalities: tuple[ModelInput, ...] | None = None
    context_window: int | None = None
    max_tokens: int | None = None
    cost: ModelCost | None = None
    headers: Mapping[str, str] = field(default_factory=dict, repr=False)
    compat: ModelCompat = field(default_factory=dict)
    thinking_levels: tuple[ThinkingLevel, ...] | None = None

    def __post_init__(self) -> None:
        _require_identifier(self.id, "Model id")
        if self.display_name is not None:
            _require_non_empty(self.display_name, "Model display name")
```

#### 进阶官方扩展示例：`ask_user_question.py` 与 `structured_output.py`

这两个官方示例分别演示了**交互式人机协作工具**（让模型拿不准需求时主动向用户弹出多选题）与**结构化输出自定义渲染器**（`register_message_renderer`）：

**源码：`examples/extensions/ask_user_question.py`（L1–L95 · 人机交互提问工具扩展）**

```python
"""Let the agent ask the user a multiple-choice question.

Install by copying into `~/.tau/extensions/`, or run:

    tau -e examples/extensions/ask_user_question.py
"""

from collections.abc import Mapping

from tau_agent.messages import TextContent
from tau_agent.tools import (
    AgentTool,
    AgentToolResult,
    ToolCancellationToken,
    ToolUpdateCallback,
)
from tau_agent.types import JSONValue
from tau_coding.extensions import ExtensionAPI


def _result(text: str, *, selected: str | None = None) -> AgentToolResult:
    return AgentToolResult(
        content=[TextContent(text=text)],
        details={"selected": selected},
    )


def setup(tau: ExtensionAPI) -> None:
    """Register the ask_user_question tool."""

    # [中文注释] 【交互示例】允许模型在需求模糊时向用户弹出多选题卡片收集澄清
    async def ask_user_question(
        tool_call_id: str,
        arguments: Mapping[str, JSONValue],
        signal: ToolCancellationToken | None = None,
        on_update: ToolUpdateCallback | None = None,
    ) -> AgentToolResult:
        del tool_call_id, signal, on_update

        question = arguments.get("question")
        if not isinstance(question, str) or not question.strip():
            return _result("The question must be a non-empty string.")

        raw_options = arguments.get("options")
        if not isinstance(raw_options, list) or len(raw_options) < 2:
            return _result("At least two options are required.")

        options: list[str] = []
        for option in raw_options:
            if not isinstance(option, str) or not option.strip():
                return _result("Every option must be a non-empty string.")
            options.append(option.strip())
        if len(set(options)) != len(options):
            return _result("Options must be unique.")

        selected = await tau.context.ui.select(question.strip(), options)
        if selected is None:
            return _result("The user did not select an option.")
        return _result(f"The user selected: {selected}", selected=selected)

    tau.register_tool(
        AgentTool(
            name="ask_user_question",
            label="ask user question",
            description=(
                "Ask the user one multiple-choice question and wait for their selection. "
                "Use this when user input is needed before proceeding."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "minLength": 1,
                        "description": "The question to show the user.",
                    },
                    "options": {
                        "type": "array",
                        "minItems": 2,
                        "uniqueItems": True,
                        "items": {"type": "string", "minLength": 1},
                        "description": "The available answers.",
                    },
                },
                "required": ["question", "options"],
                "additionalProperties": False,
            },
            execute_fn=ask_user_question,
            execution_mode="sequential",
            prompt_snippet="Ask the user a multiple-choice question when their input is needed.",
            prompt_guidelines=(
                "When ask_user_question reports no selection, do not assume an answer; "
                "ask how the user wants to proceed.",
            ),
        )
    )
```

**源码：`examples/extensions/structured_output.py`（L1–L67 · 结构化输出与自定义消息渲染扩展）**

```python
"""Submit a final structured answer without an automatic follow-up model call.

Run: tau -e examples/extensions/structured_output.py
Then ask: "Summarize this repository and submit a structured output."
The result lives in the tool message's details; this example writes no external file.
"""

from collections.abc import Mapping

from tau_agent.messages import TextContent
from tau_agent.tools import AgentTool, AgentToolResult, ToolCancellationToken, ToolUpdateCallback
from tau_agent.types import JSONValue
from tau_coding.extensions import ExtensionAPI


async def _submit(
    tool_call_id: str,
    arguments: Mapping[str, JSONValue],
    signal: ToolCancellationToken | None = None,
    on_update: ToolUpdateCallback | None = None,
) -> AgentToolResult:
    del tool_call_id, signal, on_update
    # Tool parameters describe the model-facing schema. Validate inputs before
    # accepting a submission: failures must remain non-terminating tool errors.
    headline = arguments.get("headline")
    summary = arguments.get("summary")
    action_items = arguments.get("actionItems")
    if not isinstance(headline, str) or not isinstance(summary, str):
        raise ValueError("headline and summary must be strings")
    if not isinstance(action_items, list) or not all(
        isinstance(item, str) for item in action_items
    ):
        raise ValueError("actionItems must be a list of strings")
    return AgentToolResult(
        content=[
            TextContent(
                text=f"{headline}\n\n{summary}" + "".join(f"\n- {item}" for item in action_items)
            )
        ],
        details={"headline": headline, "summary": summary, "actionItems": action_items},
        terminate=True,
    )


# [中文注释] 【渲染示例】结合工具与 register_message_renderer 实现结构化输出定制视图
def setup(tau: ExtensionAPI) -> None:
    """Register a final-answer tool; the name itself has no special meaning."""
    tau.register_tool(
        AgentTool(
            name="structured_output",
            label="Structured output",
            description="Submit a final structured answer. Call this alone as your last action.",
            parameters={
                "type": "object",
                "properties": {
                    "headline": {"type": "string"},
                    "summary": {"type": "string"},
                    "actionItems": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["headline", "summary", "actionItems"],
            },
            execute_fn=_submit,
            prompt_snippet="Submit a final structured answer.",
            prompt_guidelines=(
                "For structured output, call structured_output alone as your final action.",
            ),
        )
    )
```

### 28.4 RPC 指令全量分发与 Pi 协议 Wire 序列化（`rpc.py` L296–L660）

精读 `src/tau_coding/rpc.py` 的后半段，可以完整看到 `prompt`、`steer`、`follow_up`、`abort`、`compact`、`switch_session`、`fork`、`bash`、`export_html` 等全部 RPC 指令如何零重复逻辑地直接转发给 `CodingSession`，并按 Pi 协议规范序列化为线缆 JSON：

**源码：`src/tau_coding/rpc.py`（L296–L545 · RPC 全量指令处理器与后台流式任务调度）**

```python
                        "isScoped": False,
                    },
                )
                return
            if command_type == "cycle_thinking_level":
                levels = self._session.available_thinking_levels
                if len(levels) <= 1:
                    await self._response(request_id, command_type, None, include_data=True)
                    return
                level = await self._session.cycle_thinking_level()
                await self._response(request_id, command_type, {"level": level})
                return
            if command_type == "get_available_thinking_levels":
                await self._response(
                    request_id,
                    command_type,
                    {"levels": list(self._session.available_thinking_levels)},
                )
                return
            if command_type == "set_thinking_level":
                await self._session.set_thinking_level(_required_string(command, "level"))
                await self._response(request_id, command_type)
                return
            if command_type == "compact":
                instructions = _optional_string(command, "customInstructions")
                result = await self._session.compact_detailed(instructions)
                await self._response(
                    request_id,
                    command_type,
                    {
                        "summary": result.summary,
                        "firstKeptEntryId": result.first_kept_entry_id,
                        "tokensBefore": result.tokens_before,
                        "estimatedTokensAfter": result.estimated_tokens_after,
                        "details": {},
                    },
                )
                return
            if command_type == "set_auto_compaction":
                self._session.set_auto_compaction_enabled(_required_bool(command, "enabled"))
                await self._response(request_id, command_type)
                return
            if command_type == "bash":
                bash_result = await self._session.run_terminal_command(
                    _required_string(command, "command"),
                    add_to_context=not bool(command.get("excludeFromContext", False)),
                )
                await self._response(
                    request_id,
                    command_type,
                    {
                        "output": bash_result.output,
                        "exitCode": bash_result.exit_code,
                        "cancelled": False,
                        "truncated": False,
                    },
                )
                return
            if command_type == "abort_bash":
                raise ValueError("abort_bash is not supported by Tau yet")
            if command_type == "new_session":
                await self._session.new_session()
                await self._response(request_id, command_type, {"cancelled": False})
                return
            if command_type == "switch_session":
                session_ref = command.get("sessionId", command.get("sessionPath"))
                if not isinstance(session_ref, str):
                    raise ValueError("switch_session requires sessionPath")
                session_id = _resolve_session_id(self._session, session_ref)
                await self._session.resume(session_id)
                await self._response(request_id, command_type, {"cancelled": False})
                return
            if command_type == "get_session_stats":
                await self._response(
                    request_id,
                    command_type,
                    _session_stats_wire(self._session),
                )
                return
            if command_type == "export_html":
                output_path = _optional_string(command, "outputPath")
                path = await self._session.export(
                    Path(output_path).expanduser() if output_path is not None else None,
                    format="html",
                )
                await self._response(request_id, command_type, {"path": str(path)})
                return
            if command_type == "get_fork_messages":
                entries = await self._session.session_entries()
                await self._response(
                    request_id,
                    command_type,
                    {
                        "messages": [
                            {"entryId": entry.id, "text": entry.message.text}
                            for entry in entries
                            if entry.type == "message" and isinstance(entry.message, UserMessage)
                        ]
                    },
                )
                return
            if command_type == "get_entries":
                cursor_entries = list(await self._session.session_entries())
                since = _optional_string(command, "since")
                if since is not None:
                    try:
                        index = next(
                            i for i, entry in enumerate(cursor_entries) if entry.id == since
                        )
                    except StopIteration as exc:
                        raise ValueError(f"Entry not found: {since}") from exc
                    cursor_entries = cursor_entries[index + 1 :]
                await self._response(
                    request_id,
                    command_type,
                    {
                        "entries": [
                            projected
                            for entry in cursor_entries
                            if (projected := _entry_wire(entry, self._session.provider_name))
                            is not None
                        ],
                        "leafId": _leaf_id(self._session.state),
                    },
                )
                return
            if command_type == "get_tree":
                entries = await self._session.session_entries()
                await self._response(
                    request_id,
                    command_type,
                    {
                        "tree": _tree_wire(entries, self._session.provider_name),
                        "leafId": _leaf_id(self._session.state),
                    },
                )
                return
            if command_type == "get_last_assistant_text":
                text = next(
                    (
                        message.text
                        for message in reversed(self._session.messages)
                        if isinstance(message, AssistantMessage)
                    ),
                    None,
                )
                await self._response(request_id, command_type, {"text": text})
                return
            if command_type == "set_session_name":
                await self._session.set_session_name(_required_string(command, "name"))
                await self._response(request_id, command_type)
                return
            if command_type == "fork":
                entry_id = _required_string(command, "entryId")
                entries = await self._session.session_entries()
                selected_text = next(
                    (
                        entry.message.text
                        for entry in entries
                        if entry.id == entry_id
                        and entry.type == "message"
                        and isinstance(entry.message, UserMessage)
                    ),
                    "",
                )
                await self._session.branch_to_entry(entry_id)
                await self._response(
                    request_id,
                    command_type,
                    {"text": selected_text, "cancelled": False},
                )
                return
            if command_type == "get_commands":
                commands = self._session.command_registry.list_commands()
                await self._response(
                    request_id,
                    command_type,
                    {
                        "commands": [
                            {
                                "name": item.name,
                                "description": item.description,
                                "source": "extension",
                                "sourceInfo": {
                                    "path": "tau://command/" + item.name,
                                    "source": "tau",
                                    "scope": "temporary",
                                    "origin": "top-level",
                                },
                            }
                            for item in commands
                        ]
                    },
                )
                return
            raise ValueError(f"Unknown command: {command_type}")
        except Exception as exc:
            await self._error(request_id, command_type, str(exc))

    async def _run_prompt(
        self,
        stream: AsyncIterator[CodingSessionEvent],
        first_event: CodingSessionEvent,
    ) -> None:
        try:
            await self._write(first_event)
            async for event in stream:
                await self._write(event)
        except (RuntimeError, ValueError) as exc:
            await self._write({"type": "rpc_error", "error": str(exc)})
        finally:
            self._active_prompt_tasks -= 1

    async def _response(
        self,
        request_id: object,
        command: str,
        data: object | None = None,
        *,
        include_data: bool = False,
    ) -> None:
        response: dict[str, object] = {
            "type": "response",
            "command": command,
            "success": True,
        }
        if request_id is not None:
            response["id"] = request_id
        if data is not None or include_data:
            response["data"] = data
        await self._write(response)

    async def _error(self, request_id: object, command: str, error: str) -> None:
        response: dict[str, object] = {
            "type": "response",
            "command": command,
            "success": False,
            "error": error,
        }
        if request_id is not None:
            response["id"] = request_id
        await self._write(response)

    # [中文注释] 【并发写锁】用 anyio.Lock 串行化 stdout 写操作，防止响应与流事件字节交错
    async def _write(self, value: object) -> None:
        payload = json.dumps(_jsonable(value), ensure_ascii=False, separators=(",", ":"))
        async with self._write_lock:
            self._stdout.write(payload + "\n")
            self._stdout.flush()


```

**源码：`src/tau_coding/rpc.py`（L546–L680 · RPC 参数校验器与 Pi 兼容模型/统计 Wire 序列化）**

```python
def _required_string(command: Mapping[str, object], key: str) -> str:
    value = command.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(f"{key} must be a non-empty string")
    return value


def _required_bool(command: Mapping[str, object], key: str) -> bool:
    value = command.get(key)
    if not isinstance(value, bool):
        raise ValueError(f"{key} must be a boolean")
    return value


def _optional_string(command: Mapping[str, object], key: str) -> str | None:
    value = command.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{key} must be a string")
    return value


def _leaf_id(state: object) -> object:
    return getattr(state, "active_leaf_id", None)


def _model_wire(session: RpcSession, *, choice: ModelChoice | None = None) -> dict[str, JSONValue]:
    selected = choice or ModelChoice(provider_name=session.provider_name, model=session.model)
    provider = session.provider_config(selected.provider_name)
    metadata = provider.model_metadata.get(selected.model) if provider is not None else None
    configured_api = (
        provider.api
        if isinstance(provider, OpenAICompatibleProviderConfig | AnthropicProviderConfig)
        else None
    )
    api = (
        metadata.api
        if metadata is not None and metadata.api is not None
        else configured_api
        if isinstance(configured_api, str)
        else "openai-responses"
        if selected.provider_name == "openai-codex"
        else "openai-completions"
    )
    reasoning = (
        metadata.reasoning
        if metadata is not None and metadata.reasoning is not None
        else bool(provider_thinking_levels(provider, model=selected.model))
        if provider is not None
        else bool(session.available_thinking_levels)
    )
    context_window = (
        metadata.context_window
        if metadata is not None and metadata.context_window is not None
        else provider.context_windows.get(selected.model)
        if provider is not None
        else None
    )
    cost = metadata.cost if metadata is not None else {}
    return {
        "id": selected.model,
        "name": metadata.name if metadata is not None and metadata.name else selected.model,
        "api": api,
        "provider": selected.provider_name,
        "baseUrl": (
            metadata.base_url
            if metadata is not None and metadata.base_url is not None
            else provider.base_url
            if provider is not None
            else ""
        ),
        "reasoning": reasoning,
        "input": list(metadata.input) if metadata is not None and metadata.input else ["text"],
        "contextWindow": context_window or session.context_window_tokens,
        "maxTokens": (
            metadata.max_tokens
            if metadata is not None and metadata.max_tokens is not None
            else 16_384
        ),
        "cost": {
            "input": cost.get("input", 0.0),
            "output": cost.get("output", 0.0),
            "cacheRead": cost.get("cacheRead", 0.0),
            "cacheWrite": cost.get("cacheWrite", 0.0),
        },
    }


def _session_file(session: RpcSession) -> str | None:
    storage = session.storage
    return str(storage.path) if isinstance(storage, JsonlSessionStorage) else None


def _session_stats_wire(session: RpcSession) -> dict[str, JSONValue]:
    stats = session.session_stats
    user_messages = sum(isinstance(message, UserMessage) for message in session.messages)
    assistant_messages = sum(isinstance(message, AssistantMessage) for message in session.messages)
    uncached_input = max(
        0,
        stats.input_tokens - stats.cached_input_tokens - stats.cache_write_tokens,
    )
    return {
        "sessionFile": _session_file(session),
        "sessionId": session.session_id or "",
        "userMessages": user_messages,
        "assistantMessages": assistant_messages,
        "toolCalls": stats.tool_call_count,
        "toolResults": stats.tool_call_count,
        "totalMessages": len(session.messages),
        "tokens": {
            "input": uncached_input,
            "output": stats.output_tokens,
            "cacheRead": stats.cached_input_tokens,
            "cacheWrite": stats.cache_write_tokens,
            "total": (
                uncached_input
                + stats.output_tokens
                + stats.cached_input_tokens
                + stats.cache_write_tokens
            ),
        },
        "cost": stats.estimated_cost if stats.estimated_cost is not None else 0.0,
        "contextUsage": {
            "tokens": session.context_token_estimate,
            "contextWindow": session.context_window_tokens,
            "percent": round(
                session.context_token_estimate / session.context_window_tokens * 100,
                2,
            ),
        },
    }


def _entry_wire(entry: SessionEntry, provider_name: str) -> dict[str, JSONValue] | None:
```
