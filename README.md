<h1 align="center"><img src="assets/readme/mark.svg" width="34" alt=""> OpenCompany</h1>

<p align="center"><strong>Give your AI team a goal and a budget. You make the calls.</strong></p>

<p align="center">
  English · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="#quick-start"><strong>Run locally</strong></a> ·
  <a href="TODO.md">Roadmap</a> ·
  <a href="LICENSE">MIT</a>
</p>

<img src="assets/readme/team.webp" alt="An AI team brings a proposal to the CEO for approval" width="100%">

You're the CEO of a small AI team. Give OpenCompany a writing brief and an operations lead assigns the work. While the agents draft and review, you decide when to change direction, add a teammate or approve the final copy.

**Local alpha** · Text projects · Chinese workspace

## Quick start

On macOS or Linux, install Python 3.10+ and run this command from the project folder.

```sh
python3 -m opencompany --open
```

On macOS you can also double-click `OpenCompany.command`. The server uses the Python standard library. Keep the terminal open while you work. Press Ctrl+C to stop it.

Open the [local workspace](http://127.0.0.1:8741/).

1. Name the company, enter a brief and choose **下一步**. Pick 4–9 agents including the operations lead and legal reviewer. HR and finance rules take no seats.
2. Set a USD budget. Choose a model and enter its key on each row, up to eight connections. The info button shows prices and data handling.
3. Click **生成分工**. The first model proposes assignments. Approve the plan or request changes before workers begin. Both planning and replanning use the model budget.
4. Click a speech bubble to read a proposal and its source draft. Answer requests in any order while independent work continues. Click a desk without a bubble to see that person's work. Click the company name to rename it or view the brief.
5. Download the accepted Markdown and project summary. Open **项目记录** to revisit earlier work.

[Supported platforms and prices](docs/RUNTIME.md#模型平台与价格). Chat subscriptions do not cover API usage. Paid end-to-end runs are still awaiting validation.

> Write an English X post, a Chinese Xiaohongshu post and a pre-launch checklist for OpenCompany. Focus on how indie developers can review drafts and control model spending. OpenCompany assigns work, requests approval for extra budget and lets me return a draft with comments. Leave out unverified numbers. Save everything as drafts.

| The team handles | You decide |
| --- | --- |
| The operations lead assigns work. Up to three agents can work in parallel. | Review the roster and assignments before work starts. |
| Agents flag changes to scope, design, staffing or budget when needed. | Accept a proposal, keep the original direction or write your own. Approve or decline budget increases. |
| Finance estimates spend and picks models, HR approves routine hires, legal reviews privacy and policy. | Only the exceptions: a plan over budget, a hire over headcount or at senior level, personal data in the brief, a risk legal wants you to accept. |
| A separate reviewer checks the draft and reviews revisions. | Return it with specific feedback or accept it for download. Check facts before sharing. |

### Costs and privacy

- **Budget.** The workspace reserves funds before each model call and estimates cost from returned usage and configured text rates. The provider's bill may differ. Pausing or stopping leaves in-flight calls active. Unconfirmed charges stay reserved. Retrying can incur another charge.
- **Data.** Keep this single-user server local. Projects and decisions are stored in plaintext SQLite. The API key stays in process memory and must be re-entered after restart. Live briefs, feedback and handoffs go to the model platform each teammate uses. Keep sensitive information out of those fields.
- **External actions.** The team produces text. It cannot browse the web, execute generated code, publish, pay or buy ads. Approving an external action only records your decision and leaves the model budget unchanged.

## Development

[Roadmap & contributions](TODO.md) · [Runtime](docs/RUNTIME.md) · [Changelog](CHANGELOG.md)

Run the checks with Python and Node.js 22. They use mock models and a temporary local HTTP port.

```sh
./check.sh
```

If local ports are blocked, `./check.sh --no-listen` skips the socket test and retains in-memory HTTP checks.
