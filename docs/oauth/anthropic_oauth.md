# Anthropic OAuth 登录：从入门到源码

> 这份文档讲 Tau 如何让你用 **Claude Pro / Max 订阅** 登录，并在之后自动保持登录状态。
> 第一部分是通俗讲解，第二部分开始对照源码。
>
> 文中所有 token、code、verifier 都是**示例值**，不是真实凭证。
> 所有源码行号基于 `main` 分支。

---

## 目录

1. [一句话理解 OAuth](#1-一句话理解-oauth)
2. [先认识几个名词](#2-先认识几个名词)
3. [存储里到底长什么样](#3-存储里到底长什么样)
4. [登录：分 6 步走](#4-登录分-6-步走)
5. [使用：每次请求怎么带上凭证](#5-使用每次请求怎么带上凭证)
6. [刷新：房卡过期后怎么办](#6-刷新房卡过期后怎么办)
7. [出错了怎么办](#7-出错了怎么办)
8. [源码地图](#8-源码地图)
9. [安全设计](#9-安全设计)
10. [已知观察与验证方法](#10-已知观察与验证方法)

---

## 1. 一句话理解 OAuth

> **让 Tau 替你使用 Claude，但 Tau 永远不知道你的密码。**

它靠的是一张"**房卡**"：你在 Anthropic 官网登录一次，Anthropic 发给 Tau 一张房卡。Tau 之后每次调用 Claude 都出示这张卡。房卡有有效期，过期了可以用另一张"换卡凭证"自动换新，全程不需要你再输密码。

```
            ┌──────────────┐
  你 ───────│ 输入密码      │──────> Anthropic 官网（只有这里见过密码）
            └──────────────┘
                    │
                    ▼  Anthropic 发一张房卡
            ┌──────────────┐
            │     Tau      │ 只拿到房卡，不认识密码
            └──────────────┘
                    │  每次请求出示房卡
                    ▼
               Claude API
```

---

## 2. 先认识几个名词

| 名词 | 通俗比喻 | 在 Tau 里是什么 |
|---|---|---|
| **密码** | 身份证 | 只在 Anthropic 官网输入，Tau 不接触 |
| **access token** | 房卡 | 每次请求放进 `Authorization` 头里 |
| **refresh token** | 换卡凭证 | 房卡过期时，用它换一张新房卡 |
| **code** | 临时小票 | 登录成功后浏览器带回来的一次性凭证，只能换一次 |
| **verifier** | 只有 Tau 知道的暗号 | 一个随机字符串，Tau 本地保存，登录期间用 |
| **challenge** | 暗号的指纹 | `verifier` 的 SHA-256 哈希，发给 Anthropic 登记 |
| **PKCE** | "暗号 + 指纹"的核对方式 | 保证只有发起登录的 Tau 能换到房卡 |
| **credentials.json** | 保险箱 | Tau 本地保存房卡的文件 |

> **PKCE 为什么需要？** 浏览器地址栏里的 `code` 可能被其它程序看到。但它没有 `verifier`，拿到 `code` 也换不到房卡。换卡时，Tau 必须亮出 `verifier`，Anthropic 核对它的指纹与登录时登记的 `challenge` 是否一致。

---

## 3. 存储里到底长什么样

Tau 把登录凭证保存在 `credentials.json` 中（位于 Tau 主目录下，具体路径见 `TauPaths`）。

### 3.1 登录前

文件不存在，或内容为：

```json
{}
```

### 3.2 登录后

Anthropic 对应一条记录，格式如下（字段按字母顺序写入）：

```json
{
  "anthropic": {
    "access": "EXAMPLE-access-token-aaaa",
    "expires": 1796813700000,
    "refresh": "EXAMPLE-refresh-token-bbbb",
    "type": "oauth"
  }
}
```

### 3.3 每个字段是什么

| 字段 | 示例值 | 含义 | 什么时候变 |
|---|---|---|---|
| `"anthropic"` | — | 凭证名（等于 provider 的 `credential_name`） | 不变 |
| `"type"` | `"oauth"` | 说明这是 OAuth 凭证，区别于普通 API Key（普通 key 只是一段字符串） | 不变 |
| `"access"` | `EXAMPLE-access-...` | 房卡。每次请求都要放进 `Authorization: Bearer` | 刷新时 |
| `"refresh"` | `EXAMPLE-refresh-...` | 换卡凭证。**可能会被轮换** | 刷新时（如果服务端返回了新的） |
| `"expires"` | `1796813700000` | 过期时间，**毫秒**时间戳 | 刷新时 |

> **`expires` 的读法**：`1796813700000` 毫秒 ≈ `2026-12-09 10:55:00 UTC`。
> 它不是 token 真正的过期时间（真正过期是 11:00），而是 Tau 提前 5 分钟记下的"安全线"。

用命令行验证这个时间戳（可选）：

```bash
python3 -c "import datetime; print(datetime.datetime.fromtimestamp(1796813700000/1000, datetime.UTC))"
```

---

## 4. 登录：分 6 步走

以下以你在 TUI 里输入 `/login anthropic` 为例，假设今天 **2026-12-09 10:00 UTC**。

### 第 1 步：Tau 生成"暗号"和"指纹"

Tau 生成随机字符串 `verifier`，再算出它的指纹 `challenge`：

```
verifier  = "k3Vb9x…（随机 43+ 字符）"            ← 留在 Tau 本地，不外传
challenge = base64url( SHA256( verifier ) )      ← 发给 Anthropic
```

**代码**：`create_pkce_pair()`（`src/tau_coding/oauth.py:131`）

### 第 2 步：Tau 打开授权页面

Tau 拼出授权地址，并在本地 `localhost:53692` 开一个临时服务器接收回调，然后自动打开浏览器：

```
https://claude.ai/oauth/authorize
  ?client_id=9d1c250a-…          Tau 在 Anthropic 注册的身份
  &redirect_uri=http://localhost:53692/callback
  &response_type=code            "我要一张临时小票"
  &scope=user:inference …        "我要使用推理能力"等权限
  &code_challenge=Xb3q…          指纹
  &code_challenge_method=S256    指纹算法
  &state=k3Vb9x…                 Tau 用 verifier 作为防伪标记
```

**代码**：`login_anthropic`（`oauth_anthropic.py:46`）、`_start_local_oauth_server`（`oauth.py:449`）

> 注意：这里的 `state` 直接用了 `verifier`。这是 Tau 的实现选择，好处是不需要额外随机数，回调时只要比对它是否等于本地的 `verifier` 即可。

### 第 3 步：你在 Anthropic 官网登录并同意

这一步发生在浏览器的 `claude.ai` 页面里。**你的密码只在这里输入，Tau 看不到。** 点击"同意"后，浏览器被重定向：

```
http://localhost:53692/callback?code=AbC123…&state=k3Vb9x…
```

Tau 的本地服务器接住这个请求，取出 `code` 和 `state`。

> 如果你的浏览器和 Tau 不在同一台机器上，回调会失败。此时界面允许你把浏览器地址栏里的完整 URL 粘贴回 Tau，效果相同。

**代码**：`_wait_for_input`（`oauth_anthropic.py:221`）、`parse_authorization_input`（`oauth.py:165`）

### 第 4 步：Tau 校验 `state`

```
收到的 state  = "k3Vb9x…"
本地 verifier = "k3Vb9x…"
→ 相等，通过。不相等则报 "OAuth state mismatch"，防止别人伪造回调。
```

**代码**：`login_anthropic` 中 `if parsed.state != verifier: raise OAuthError(...)`

### 第 5 步：Tau 用小票换房卡

Tau 向 token 服务发送 POST，**同时出示 `code` 和 `verifier`**：

```http
POST https://platform.claude.com/v1/oauth/token
Content-Type: application/json

{
  "grant_type": "authorization_code",
  "client_id": "9d1c250a-…",
  "code": "AbC123…",
  "redirect_uri": "http://localhost:53692/callback",
  "code_verifier": "k3Vb9x…",
  "state": "k3Vb9x…"
}
```

Anthropic 用 `verifier` 算出指纹，与第 1 步登记的 `challenge` 比对。一致才返回 token：

```json
{
  "access_token": "EXAMPLE-access-token-aaaa",
  "refresh_token": "EXAMPLE-refresh-token-bbbb",
  "expires_in": 3600
}
```

`expires_in: 3600` 表示 access 1 小时后过期。

**代码**：`_anthropic_token_request`（`oauth_anthropic.py:136`）

### 第 6 步：Tau 保存房卡

Tau 把响应转换成本地格式。关键是计算 `expires`：

```
expires = 当前时间(ms) + expires_in × 1000 − 5 分钟
        = 1796810400000 + 3600000 − 300000
        = 1796813700000        （≈ 10:55 UTC）
```

然后写入 `credentials.json`（格式见第 3 节）。写入时先写临时文件再替换，避免写一半时文件损坏。

**代码**：`FileCredentialStore.set_oauth`（`credentials.py:112`），保存逻辑 `_handle_oauth_login_result`（`tui/app.py:8035`）

登录完成后，Tau 还会把 provider 设为 `anthropic` 并切换过去。

---

## 5. 使用：每次请求怎么带上凭证

登录只做一次，之后每次你发消息，Tau 都会重复下面这些步骤。

### 第 1 步：读取保险箱

Tau 构造 provider 时，从 `credentials.json` 读出 `anthropic` 这一条（`_oauth_credential`，`provider_runtime.py:475`）。

### 第 2 步：转换成请求头

调用 `runtime_auth`（`oauth_anthropic.py:276`），把 access 变成 HTTP 头：

| 请求头 | 值 | 作用 |
|---|---|---|
| `Authorization` | `Bearer EXAMPLE-access-token-aaaa` | 出示房卡 |
| `anthropic-beta` | `claude-code-20250219,oauth-2025-04-20` | 告诉服务端这是订阅 OAuth 请求 |
| `user-agent` | `claude-cli/tau` | 客户端标识 |
| `x-app` | `cli` | 客户端类型 |

### 第 3 步：每次发请求前"现检查"

这一步由 `OAuthRuntimeCredentialResolver`（`provider_runtime.py:484`）完成，它不是只在启动时做一次：

```
1. 拿到锁（同一凭证同一时间只允许一个刷新）
2. 重新读取 credentials.json   ← 等待的人能读到别人刚刷新好的结果
3. 判断是否该刷新（见第 6 节）
4. 返回最新的 access 与请求头
```

### 第 4 步：发出请求

```http
POST https://api.anthropic.com/v1/messages
anthropic-version: 2023-06-01
Authorization: Bearer EXAMPLE-access-token-aaaa
anthropic-beta: claude-code-20250219,oauth-2025-04-20
...
```

Anthropic 验证房卡，通过后返回模型的回复。

---

## 6. 刷新：房卡过期后怎么办

### 6.1 什么时候刷新

Tau 的判断规则：

```
需要刷新  ⇔  当前时间 ≥ expires − 60 秒
```

以 `expires = 1796813700000`（10:55）为例，刷新线是 `1796813640000`（10:54:00）。

| 时间 | 当前时间(ms) | 是否刷新 | 说明 |
|---|---|---|---|
| 10:30 | `1796812200000` | 否 | 离刷新线还远，直接用 |
| 10:54:00 | `1796813640000` | **是** | 到达刷新线 |
| 10:57 | `1796813820000` | **是** | 已过安全线，必须刷新 |

> 真正的过期时间是 11:00。Tau 在 10:54 就刷新，提前约 6 分钟（5 分钟的存储余量 + 60 秒的判断余量）。这样就算网络慢，也不会用到快过期的房卡。

### 6.2 刷新的过程

假设 10:54 有一个请求进来，触发刷新：

```http
POST https://platform.claude.com/v1/oauth/token
Content-Type: application/json

{
  "grant_type": "refresh_token",
  "client_id": "9d1c250a-…",
  "refresh_token": "EXAMPLE-refresh-token-bbbb"
}
```

服务端返回：

```json
{
  "access_token": "EXAMPLE-access-token-cccc",
  "refresh_token": "EXAMPLE-refresh-token-dddd",
  "expires_in": 3600
}
```

Tau 计算新的 `expires`：

```
1796813640000 + 3600000 − 300000 = 1796816940000   （≈ 11:49 UTC）
```

### 6.3 保险箱的变化

刷新前：

```json
{
  "anthropic": {
    "access": "EXAMPLE-access-token-aaaa",
    "expires": 1796813700000,
    "refresh": "EXAMPLE-refresh-token-bbbb",
    "type": "oauth"
  }
}
```

刷新后：

```json
{
  "anthropic": {
    "access": "EXAMPLE-access-token-cccc",
    "expires": 1796816940000,
    "refresh": "EXAMPLE-refresh-token-dddd",
    "type": "oauth"
  }
}
```

注意两点：

- **`refresh` 也变了。** 服务端轮换了换卡凭证。旧的 `refresh-bbbb` **立即作废**，如果 Tau 没把新值存下来，下次刷新就会失败。
- **写回是必需的。** 所以 resolver 在 `refreshed != credential` 时会调用 `set_oauth`。

### 6.4 为什么要加锁

假设两个请求同时到达（比如正在对话的同时，后台还在给会话自动命名）：

```
没有锁：
  请求 A 读到 refresh-bbbb → 刷新成功，拿到 refresh-dddd
  请求 B 也读到 refresh-bbbb → 刷新失败（bbbb 已作废）→ 报错
  而且 A、B 写回的顺序不定，可能把已作废的 token 留在文件里

有锁（Tau 的做法）：
  请求 A 拿锁 → 读到 bbbb → 刷新 → 写入 dddd → 释放锁
  请求 B 等锁 → 拿锁后重读文件，读到 dddd → 不需要刷新 → 直接用
```

**代码**：`_refresh_lock`（`provider_runtime.py:450`）。锁是按事件循环缓存的，避免跨循环使用时出错。

---

## 7. 出错了怎么办

| 阶段 | 情况 | Tau 的表现 | 你该怎么做 |
|---|---|---|---|
| 登录 | 回调里的 `state` 不对 | 报 `OAuth state mismatch` | 重新 `/login` |
| 登录 | 没拿到 `code` | 报 `Missing authorization code` | 重新 `/login`，注意完整复制 URL |
| 登录 | token 交换返回 4xx | 报 `Anthropic token exchange failed (…)`，错误已脱敏 | 看错误信息；多半是 code 过期，重来即可 |
| 保存 | 写文件失败（如权限问题） | 报 `Could not save login` | 检查 Tau 主目录的写权限 |
| 使用 | 文件里没有 `anthropic` | 报 `Missing OAuth credentials… Run /login anthropic` | 执行 `/login anthropic` |
| 刷新 | refresh token 已失效 | 报 `Anthropic token refresh failed (…)` | 重新 `/login anthropic` |

> 刷新失败时，**不要手动改 `credentials.json`**。refresh token 已被轮换，旧值不可用。直接重新登录最可靠。

---

## 8. 源码地图

### 8.1 按"你在哪一步"找代码

| 步骤 | 文件 : 位置 | 作用 |
|---|---|---|
| 输入命令 | `commands.py:753` `_login_command` | 解析 `/login anthropic` |
| 打开弹窗 | `tui/app.py:3654` `OAuthLoginScreen` | 显示 URL、接收手动粘贴 |
| 登录入口 | `oauth_anthropic.py:263` `AnthropicOAuthProvider.login` | 适配层，转给 `login_anthropic` |
| 生成暗号 | `oauth.py:131` `create_pkce_pair` | 生成 verifier 与 challenge |
| 授权主流程 | `oauth_anthropic.py:46` `login_anthropic` | 串起第 1-5 步 |
| 接收回调 | `oauth.py:449` `_start_local_oauth_server` | 监听 53692 端口 |
| 解析回调 | `oauth.py:165` `parse_authorization_input` | 从 code 或 URL 中取 `code`、`state` |
| 换房卡 | `oauth_anthropic.py:136` `_anthropic_token_request` | POST token 端点，构造 `OAuthCredential` |
| 保存 | `credentials.py:112` `set_oauth` | 写入 `credentials.json` |
| 读取 | `provider_runtime.py:475` `_oauth_credential` | 构造 provider 时读取 |
| 转请求头 | `oauth_anthropic.py:276` `runtime_auth` | 生成 Bearer 与 beta 头 |
| 请求前检查 | `provider_runtime.py:484` `OAuthRuntimeCredentialResolver` | 加锁、重读、刷新、写回 |
| 刷新判定 | `oauth.py:193` `oauth_credential_is_expired` | `now ≥ expires − 60s` |
| 刷新请求 | `oauth_anthropic.py:118` `refresh_anthropic_token` | `grant_type=refresh_token` |
| 发出请求 | `tau_ai/anthropic.py:116` `_stream_provider_events` | 合并头部，发送 `POST /messages` |

### 8.2 数据类

| 类型 | 位置 | 说明 |
|---|---|---|
| `OAuthCredential` | `credentials.py:20` | `access` / `refresh` / `expires` / `account_id` / `metadata` |
| `OAuthRuntimeAuth` | `oauth_types.py` | `runtime_auth` 的返回值 |
| `RuntimeProviderAuth` | `tau_ai/env.py:29` | 交给 `AnthropicProvider` 的请求认证 |
| `OAuthLoginCallbacks` | `oauth_types.py` | 登录时 UI 传给 provider 的回调集合 |

---

## 9. 安全设计

| 机制 | 防的是什么 |
|---|---|
| **PKCE**（verifier + challenge） | 授权码被截获后，别人换不到房卡 |
| **state 校验** | 别人伪造回调，塞入自己的授权码 |
| **本地回调服务器只监听 localhost** | 回调不经过网络，外部访问不到 |
| **刷新加锁 + 锁内重读** | 并发刷新导致 refresh token 被重复消耗 |
| **写回轮换后的 refresh** | 避免下次启动拿到已作废的 token |
| **错误信息脱敏** | 服务端回显的错误中不泄露 token |
| **凭证与配置分文件** | 密钥（`credentials.json`）和普通设置（`settings`）分开存放 |
| **文件权限 600** | `credentials.json` 写入后只有当前用户可读写（`credentials.py` 中 `chmod(0o600)`） |

---

## 10. 已知观察与验证方法

### 10.1 已知观察

1. **双重提前量**：存储的 `expires` 减去了 5 分钟，判断时又减去 60 秒。真正过期前约 6 分钟就开始刷新。这是有意设计，但阅读时容易困惑。
2. **构造期读两次**：`_oauth_credential` 与 `_api_key_from_provider` 都会读取 store。结果以 OAuth 覆盖为准，行为正确，但有冗余。
3. **复用订阅身份**：Anthropic 实现使用订阅 client id、Claude Code 的 beta 头和系统提示（`You are Claude Code…`）。代码层面无法判断是否符合 Anthropic 服务条款，需要维护者自行确认。
4. **刷新只在请求开始时做一次**：重试循环（429 / 5xx）复用同一组请求头。长时间重试时 token 理论上可能过期，但 60 秒余量通常足够。

### 10.2 验证方法

**手动验证（推荐）**

1. 在 TUI 中执行 `/login anthropic`，完成浏览器授权（或粘贴回调 URL）。
2. 打开 `credentials.json`，确认出现 `"anthropic"` 条目，且 `"type": "oauth"`。
3. 检查 `expires` 是否约为"当前时间 + expires_in − 5 分钟"。
4. 发送一条消息，确认请求成功。

**自动化测试**

```bash
# 以下命令需要先确认测试名称确实存在，-k 只是按名字筛选
uv run pytest tests/test_provider_runtime.py -q
uv run pytest tests/test_tau_ai.py -q -k anthropic
```

> 当前我还没有核对 `tests/` 中 Anthropic OAuth 登录与刷新的具体用例。如需确认覆盖范围，可以告诉我，我来查。
