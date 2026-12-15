# OpenCompany 运行层

## 从任务到验收

- `opencompany/server.py` 提供本机 HTTP 服务，`opencompany/web/` 显示当前项目、决策卡、团队、支出和成果。历史视图为只读。
- `workflow.py` 定义模型请求、任务和团队约束。计划必须包含跨部门协作、独立审核及末尾有依赖的 `deliver`。精简模式仅允许常规模型。自动模式按目标组建 2–7 名员工，另有负责人。
- `runtime.py` 负责派发和结算。单 worker 使用条件变量唤醒，依赖全部完成的任务才会派发。动态任务与计划内任务都要等所依赖的审核通过。拒绝可选方向时仅跳过对应分支。拒绝必要的额外预算会取消对应任务。
- 产物以逻辑 ID、版本、作者、前一版本及审核状态标识。返工时替换未执行者依赖的原稿和审核记录。审核只读指定版本。每个版本限一名审核人，同一轮最多自动返工两次。
- 汇总前等待各项工作和待决事项处理完毕，包括新员工的任务。汇总输入包含当前版本的工作材料，超出模型单项额度时会停止该次生成，不静默截断。独立审核通过后发起 CEO 验收。退回必须附意见，并再次审核。验收与具体版本绑定。
- `sample.py` 是离线替身，使用相同调度器和 SQLite。示例不发送网络请求、不计费。自定义意见只附在示例稿中，不会自动改写正文。

## 费用与恢复

每次状态变更将完整快照提交到 SQLite。运行层同时只处理最新的一个项目，历史快照可以查阅。文件锁避免同一数据库被两个服务同时调度。密钥不存储在数据库中。仅限本机，不支持多人登录。

调用前按单项输入输出上限预留。模型提议中的金额必须写为十进制美元字符串并指定 USD，如 `{"amount":"10.00","currency":"USD"}`。后端统一换算为整数微美元。项目预算最高 100 美元。模型费率见下方的模型平台与价格。外部花费与发布决定只记录，无法触发实际执行。

停止项目会等待在途调用结算，不再派发。服务中断时在途调用的预留转为待确认。可恢复的请求失败需要手动授权重试，原有预留和已结算记录保留。用量异常、预算拒绝、审核次数耗尽均不会自动重试。项目最多 60 项任务、80 条审批。

## 模型平台与价格

每个项目可以连接多个 API 账号，最多 8 个。每位成员使用其中一个账号的常规或资深模型，费用按该模型的价格结算。价格为输入 / 输出每百万 tokens 的美元标价，于 2026-12-15 从各平台价格页读取，不含缓存、批量和区域调整，使用前请自行核对。

| 平台 | 常规成员 | 资深成员 | 来源 |
| --- | --- | --- | --- |
| OpenAI | `gpt-5.4-mini` $0.75 / $4.50 | `gpt-5.4` $2.50 / $15 | [价格页](https://developers.openai.com/api/docs/pricing) |
| Anthropic | `claude-haiku-5-5` $0.10 / $0.50 | `claude-opus-5-5` $4 / $20 | [价格页](https://platform.claude.com/docs/en/about-claude/pricing) |
| Google Gemini | `gemini-3.8-flash` $1.50 / $7.50 | `gemini-3.1-pro-preview` $2 / $12 | [价格页](https://ai.google.dev/gemini-api/docs/pricing) |
| DeepSeek | `deepseek-flash` $0.30 / $1.20 | `deepseek-v4-pro` $1.32 / $3.96 | [价格页](https://api-docs.deepseek.com/quick_start/pricing) |
| xAI Grok | `grok-4.20-0309-non-reasoning` $1.25 / $2.50 | `grok-4.7` $2 / $6 | [价格页](https://docs.x.ai/docs/models) |
| Mistral | `mistral-small-latest` $0.15 / $0.60 | `mistral-large-latest` $0.70 / $2.10 | [价格页](https://docs.mistral.ai/inference/pricing) |
| 阿里云百炼 Qwen | `qwen3.8-flash` $0.15 / $0.47 | `qwen4-max` $1.50 / $4.50 | [价格页](https://www.alibabacloud.com/help/en/model-studio/model-pricing) |
| 智谱 Z.ai | `glm-5.3-flash` $0.15 / $0.50 | `glm-5.4` $1.40 / $4.40 | [价格页](https://docs.z.ai/guides/overview/pricing) |
| Groq | `openai/gpt-oss-20b` $0.17 / $0.36 | `openai/gpt-oss-120b` $0.33 / $0.71 | [价格页](https://console.groq.com/docs/models) |
| OpenRouter、Ollama（本机）、自定义 OpenAI 兼容接口 | 自填模型 ID 和价格 | 同左 | Ollama 按 $0 计 |

- Google Gemini 的常规模型按 2027 年起的价格计，2026-12-31 前的实际价格是一半。DeepSeek 按高峰时段价格计，非高峰是一半。两处都宁可高估。
- OpenAI 走 Responses 接口，Anthropic 走 Messages 接口，两者在调用前精确计数输入 tokens。其余平台走 OpenAI 兼容的 Chat Completions 接口，没有计数接口，调用前按偏高的估算拦截超长输入。
- 平台以 4xx 拒绝请求时不产生费用，任务标记为失败并可重试。其他错误视为费用未确认，预留金额保留。
- 自定义接口地址必须是 https，本机地址可以用 http 且不需要密钥。模型列表和价格在 `opencompany/provider.py` 的 `PLATFORMS` 中维护。

## 团队调整与流程图

- 项目进行中可以添加成员（角色名、部门、模型和第一项任务）、更换成员的模型、移除成员。移除时，未完成的任务改派给负责人或其他成员，并避开会造成自己审核自己的人选。汇总开始后不能再加成员。离线示例不支持调整。
- 工作台顶部的流程图由任务依赖和审批记录生成：方框是任务，圆角是审核，六边形是需要 CEO 决定的事项。已被返工替换或跳过的步骤变淡。

## 验证范围

可用替身模型测试组队、审核、动态交接、预算、CEO 决策、恢复、多平台结算和团队调整。**所有平台的接入只用替身响应测试过，没有向任何平台发过真实请求**，各平台的参数兼容性、生成质量、长上下文表现和费用仍待验证。当前仅执行文本任务，不会调用外部工具或实际付款。
