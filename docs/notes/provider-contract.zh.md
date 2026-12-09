# Provider 契约学习笔记

> 从 `src/tau_agent/provider.py` 和 `src/tau_ai/provider.py` 的 docstring 中移出的个人笔记，
> 避免与上游英文源码混在一起。

## `tau_agent/provider.py`：契约定义

- 本模块只定义"接口"(`typing.Protocol` 结构化类型),不含任何具体模型实现;
- 实现方:`tau_ai` 包下的各适配器(AnthropicProvider、OpenAICompatibleProvider、
  GoogleGenerativeAIProvider、MistralConversationsProvider、OpenAICodexProvider),
  以及测试用的 `tau_ai.fake.FakeProvider`。它们都是"鸭子类型"实现——不继承
  本 Protocol,只要方法签名匹配即可被当作 ModelProvider 使用;
- 消费方:`tau_agent.loop`(核心 agent 循环)与 `tau_agent.harness`。循环里通过
  `provider.stream_response(...)` 拿到异步事件流,逐个消费
  AssistantMessageEvent 来驱动整轮对话;
- 组装方:`tau_coding.provider_runtime` / `tau_coding.session` 负责按配置创建、
  替换和关闭 provider 实例(扩展出带 `aclose()` 的 ClosableModelProvider)。

这样 tau_agent(可移植层)与具体模型 API 完全解耦:换模型/换厂商只影响 tau_ai。

### CancellationToken

取消信号:由调用方(loop/harness)持有,调用时经 `signal` 参数传给 provider。

Provider 应在流式过程中(例如每收到一个分片前后)轮询 `is_cancelled()`,
一旦返回 True 就尽快停止请求并结束事件流。不需要抛异常——直接正常结束
迭代即可,loop 会据此把这一轮标记为 aborted(见 `tau_agent/loop.py`)。

### ModelProvider

唯一需要实现的方法是 `stream_response`:发起一次模型调用,把返回内容
以 AssistantMessageEvent 事件流的形式逐步产出(而非一次性返回完整消息)。

事件流的约定(事件类型见 `tau_agent/provider_events.py`):

- 先 yield 一个 AssistantStartEvent;
- 中间按内容块交错 yield text_start/delta/end、thinking_*、toolcall_*;
- 最后必须以 AssistantDoneEvent(stop/length/toolUse)或
  AssistantErrorEvent(aborted/error)收尾。

`stream_response` 参数说明:

- `model`:本次请求使用的模型 id(同一 provider 可服务多个模型);
- `system`:系统提示词,provider 负责映射到各家 API 的对应字段;
- `messages`:当前会话的完整消息历史(用户/助手/工具结果),由调用方
  每轮全量传入;provider 不负责维护会话状态;
- `tools`:本轮可用的工具 schema 列表,provider 负责转换成各家
  API 的 tool/function 格式;
- `signal`:可选取消信号,见 CancellationToken;
- `session_id`:可选的会话标识。

## `tau_ai/provider.py`：门面

本文件只是一个"门面":契约真正定义在 `tau_agent.provider`(可移植 agent 层),
这里原样 re-export,方便宿主代码和测试统一从 `tau_ai` 包导入:

```python
from tau_ai import ModelProvider, CancellationToken
```

注意:tau_ai 里的具体适配器(anthropic.py、openai_compatible.py 等)并不导入
这个 Protocol,而是按相同的方法签名"结构化实现"它——因此任何满足
`stream_response` 签名的对象都可以当作 ModelProvider 传给 agent harness。
