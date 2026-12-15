# OpenCompany

**Give an AI team a goal and a budget. Make the key decisions. Review the result.**

[中文使用说明](#第一次体验) · [Milestones](TODO.md) · [MIT](LICENSE)

**Local alpha · text only.** OpenCompany plans a small team, routes work for review and asks you to approve changes to the brief, staffing or budget. You can send a draft back with feedback before accepting it.

### Try two decisions in your browser

Download [docs/index.html](docs/index.html) and open the saved file in a browser. If you are on GitHub, use **Download raw file**. Pick a launch angle, then decide whether to add a bilingual editor. Go back to compare the drafts. This English/Chinese preview replays four prewritten examples. No install, account, API key or network access is required for the walkthrough.

### Run the local workspace

On macOS or Linux with Python 3.10+, run this from the project directory.

```sh
python3 server.py --open
```

The local workspace currently uses Chinese labels. Choose **打开离线示例** for the no-cost walkthrough. To try your own goal, use an OpenAI API key and set a USD budget. Paid end-to-end runs are still pending validation. Model spend is estimated. The local workspace stores project text in SQLite and sends live project context to OpenAI. It does not post, pay, run generated code or reuse chat subscriptions.

## 第一次体验

给 AI 团队一个目标和一笔模型预算。团队分工、起草和审核，你决定关键取舍，验收最终成果。

只想试一次决策？下载 [docs/index.html](docs/index.html) 后用浏览器打开，支持中英文，离线预设文稿。以下步骤用于本机完整工作台。

1. Mac 双击 `OpenCompany.command`，或在项目目录运行 `python3 server.py --open`。需要 macOS 或 Linux 和 Python 3.10+，无第三方运行依赖。保持终端开启，按 Ctrl+C 可以关闭服务。
2. 在 [本机工作台](http://127.0.0.1:8741/) 选择 **打开离线示例**。试试主打 CEO 体验，批准本地化编辑加入，查看首发文案里新增的备选标题。
3. 通过验收后，可以下载 Markdown 文稿，也可以单独下载只含统计与费用的英文项目摘要。新建项目后，右上角「项目记录」可以找回旧稿。

离线示例使用固定文案，走实际任务和审批流程，不需要密钥、不调用模型。两次选择会改变文案。自由意见只作记录，离线示例不会理解或改写自定义要求。

## 用自己的模型预算执行任务

填入目标、OpenAI API Key 和预算，再确认付费调用。目标可以这样写：

> 为 OpenCompany 写一套面向独立开发者的首发资料。它能按目标安排 AI 团队、控制模型预算、让用户审批重要事项并验收文字稿。请交付一条英文 X 帖子、一篇中文小红书短文和一份发布前检查表。不要捏造用户数、效果或已经上线的功能，不要实际发布。

- **自动组队** 由负责人按复杂度安排 2–7 名员工，默认使用常规模型。**精简团队** 初始安排 2–3 名员工，只允许常规模型。两种模式均另有一名运营负责人，单次调度一项任务。
- **方向与设计** 可以采用提议、保留原案，或输入自己的方案。招聘需要批准。员工只有提出相关申请时才会出现这些选择。
- **交付** 经过独立审核后，最终稿交给你验收。可以写明要求退回修改，或验收并下载。审核通过不保证事实准确，请自行核对对外内容。
- **费用** 模型调用前预留，返回后按用量和项目配置的文本费率估算。金额与官方账单可能有差异。暂停和结束不撤回在途请求。未确认的费用保留，手动重试可能再次产生费用。
- **边界** 仅支持文本。没有联网研究、运行生成代码、真实发布、付款或广告投放能力。外部事项的批准只作记录，不会增加模型预算。

服务仅面向本机单用户。不要开放公网。项目内容和记录明文保存在本机 SQLite，模型密钥只保留在运行进程中。重启后继续付费工作需要重输密钥。目标、意见和交接材料将发送给 OpenAI，请勿将密钥或隐私信息写入这些字段。

## 开发与测试

```sh
./check.sh
```

改动离线样例后先用 `python3 -B build_preview.py` 更新演示文稿。受限环境可运行 `./check.sh --no-listen`，这会明确跳过真实端口测试，保留内存 HTTP 路由验证。

测试使用替身模型，HTTP 集成测试需要允许本机监听临时端口。前端测试使用 Node.js 22。尚未完成付费模型端到端验收。

[运行层](LIVE_RUNTIME.md) · [架构](ARCHITECTURE.md) · [更新日志](CHANGELOG.md)

早期 [PokémonGPT 固定演示](http://127.0.0.1:8741/demo) 和 [部门协作手册](COMPANY_PLAYBOOK.md) 保留供参考，与主工作台分开。旧招聘页可显式启用独立的付费示例，不纳入工作台账本。
