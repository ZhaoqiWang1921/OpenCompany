<h1 align="center"><img src="assets/readme/mark.svg" width="34" alt=""> OpenCompany</h1>

<p align="center"><strong>Run a team of AI agents from a pixel office. You’re the CEO.</strong></p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> &nbsp; / &nbsp;
  <a href="#quick-start">Quick start</a> &nbsp; / &nbsp;
  <a href="#bring-an-existing-project">Bring a project</a> &nbsp; / &nbsp;
  <a href="TODO.md">Roadmap</a> &nbsp; / &nbsp;
  <a href="LICENSE">MIT</a>
</p>

<img src="assets/readme/night-office.svg" width="100%" alt="Pixel office illustration with five agents. Two are waiting for decisions while the others work and review drafts.">

Your designer wants to change the layout. Marketing wants $10 for a test campaign. Open either request, read the proposal and make a call. Independent work keeps moving while you decide.

OpenCompany runs locally. Give it a goal, a budget and one or more models. The lead proposes a team, assigns models to roles and waits for your approval. You can start from a blank page or hand over an existing project.

**Alpha** — The interface is in Chinese. A paid planning call has succeeded. A full paid run through sign-off and live provider tools still need verification.

## Quick start

You need Python 3.10+ and either a provider API key or a local model already running in Ollama. The app uses the Python standard library.

```sh
git clone https://github.com/danielqingz/OpenCompany.git
cd OpenCompany
python3 -m opencompany --open
```

On Windows, use `py -3 -m opencompany --open` for the last command. On macOS, you can also double-click [OpenCompany.command](OpenCompany.command). Keep the terminal open. If the browser doesn’t open, go to [127.0.0.1:8741](http://127.0.0.1:8741/). Press Ctrl+C to stop the server.

### Your first milestone

Try this small brief with one model, four agents and tools off. If you leave the milestone blank, the team works directly on the long-term goal.

| Field | Example |
| --- | --- |
| 公司名称 / Company | Night Shelf |
| 长期目标 / Long-term goal | Help our neighborhood book club welcome first-time readers. |
| 第一个里程碑 / First milestone | Write a 100-word invitation and a 60-minute agenda in English. Leave the venue and date blank. |

1. **Set up the team.** Click **下一步**. Choose 4–9 agents, including the lead and legal reviewer. Enter a USD budget and connect a model. For Ollama, select **Ollama（本机）** and enter the installed model ID.
2. **Review the assignments.** Click **生成分工**. The first model plans the work and can match models to roles based on difficulty and cost. Check each role, task, model and rate. Choose **确认开工** to start or **重新分工** with feedback. Planning and replanning both use tokens.
3. **Make decisions at the desks.** Click a speech bubble to inspect a request or a desk to see the work. Up to three agents can work in parallel. For design and direction changes, you can accept the proposal, keep the original or write your own alternative.
4. **Review the result.** If reviewers still have concerns after two automatic revisions, you’ll see them alongside the draft. Choose **退回修改** to request changes or **验收并完成** to sign off. Download the Markdown and an optional English summary of usage and costs.

## Bring an existing project

Open **接手已有的产品** before starting. Paste notes, select UTF-8 text files, a folder or a ZIP, or enter a **public GitHub repository** URL such as `https://github.com/danielqingz/OpenCompany`. Try asking the team to write a first-run guide from the repository and flag any steps it could not verify.

The local server downloads the default branch. Review the estimated calls, cost and skipped files before authorizing the model to read the material. Edit the one-page brief and choose **采用简报** to share it with the team.

Start with a few relevant files. Reading is limited to 12 chunks per milestone. Long documents may be truncated and excess files skipped. Agents work from the approved brief. PDF and private repository imports are unsupported.

## Keep the company running

| Where | What you can do |
| --- | --- |
| **目标** / Goals | Edit the current milestone, add files for the next one and queue future work. After sign-off, set the next budget and click **开始下一个里程碑**. |
| **团队** / Team | Add a specialist or change an idle agent’s model. Connect up to eight models at setup. Later rows with the same provider and endpoint can reuse the first key by leaving the key field blank. |
| **薪资** / Pay | See estimated API spend by task, including tool charges. The rates on the assignment card are USD per million input and output tokens. |
| **高级** / Advanced | Edit the company charter and five procedures for staffing, execution, review, delivery and legal review. Saved rules apply to future calls across local projects. |

Each milestone has its own budget and history. The next one inherits the model connections, team size, tool setting, approved brief and excerpts from the last three accepted milestones. The lead proposes a fresh roster for your approval.

## Costs and privacy

- **Tools are off by default.** The optional OpenAI and Anthropic integrations can request web research and code execution in provider-hosted sandboxes. A single tool-enabled task can require more than the default $0.25 budget. Actual tool costs can exceed the reservation. The budget is **not a hard billing cap**.
- **Check your provider bill.** Estimates use configured rates. In-flight calls can still incur charges after you pause or stop. Retrying can incur another charge. Approval of a publishing or advertising proposal only records your decision. OpenCompany does not post, buy ads or transfer money.
- **Keep the server private.** Projects, source material and decisions are stored in plaintext SQLite. API keys stay in process memory and may remain there between milestones. Restarting clears them. Remote models receive the context for their tasks, including approved material and feedback. Remove secrets before importing files.

## Contributing

Small pull requests are welcome. Fork the repository, create a branch and describe how to reproduce or verify your change. For UI work, include a screenshot with sensitive details removed.

Run `./check.sh` with Python and Node.js 22 in a POSIX shell. Tests use mock providers and a temporary local port. Use `./check.sh --no-listen` where listening is blocked.

[Runtime guide (Chinese)](docs/RUNTIME.md) / [Changelog](CHANGELOG.md) / [MIT license](LICENSE)
