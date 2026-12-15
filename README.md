<h1 align="center"><img src="assets/readme/mark.svg" width="34" alt=""> OpenCompany</h1>

<p align="center"><strong>Give your AI team a goal and a budget. You make the calls.</strong></p>

<p align="center">
  English · <a href="README.zh-CN.md">简体中文</a>
</p>

<p align="center">
  <a href="#try-the-demo"><strong>Try the offline demo</strong></a> ·
  <a href="#quick-start"><strong>Run locally</strong></a> ·
  <a href="TODO.md">Roadmap</a> ·
  <a href="LICENSE">MIT</a>
</p>

<img src="assets/readme/team.webp" alt="An AI team brings a proposal to the CEO for approval" width="100%">

You're the CEO of a small AI team. Give OpenCompany a writing brief and an operations lead assigns the work. While the agents draft and review, you decide when to change direction, add a teammate or approve the final copy.

**Local alpha** · Text projects · Bilingual demo · Chinese workspace

## Try the demo

We asked OpenCompany to **write its own launch posts for X and Xiaohongshu**. Both drafts are ready. Would you bring in a bilingual editor for a second take?

<p align="center">
  <img src="assets/readme/decision.svg" width="410" alt="The editorial lead asks whether to add a bilingual editor or keep the current team.">
  <img src="assets/readme/drafts.svg" width="410" alt="Approving the hire adds a second X opening about OpenCompany writing its own launch posts.">
</p>

[**Open the demo file**](docs/index.html) on GitHub, select **Download raw file**, then open the saved HTML in your browser. No installation, account, API key or internet connection is needed after download.

Pick a launch angle and decide on the editor. Go back, reverse your hiring decision and compare the drafts. Sign off to download the Markdown. The illustrations above show one of four prewritten outcomes available in English and Chinese.

## Quick start

On macOS or Linux, install Python 3.10+ and run this command from the project folder.

```sh
python3 -m opencompany --open
```

On macOS you can also double-click `OpenCompany.command`. The server uses the Python standard library. Keep the terminal open while you work. Press Ctrl+C to stop it.

1. Open the [local workspace](http://127.0.0.1:8741/) and select **打开离线示例** (offline example). This runs the approval workflow with fixed drafts and no model calls. Free-form feedback is recorded only.
2. Review the result, request changes or sign off. Download the accepted Markdown and an optional English summary of project statistics and estimated cost.
3. Open **项目记录** (project history) to revisit earlier work.

## Give the team your own goal

Enter a brief and a budget in USD, pick a model platform and paste its API key. Confirm paid calls to start. Once a project is running you can add more platforms, give each teammate its own model, and add or remove teammates. [Supported platforms and prices](docs/RUNTIME.md#模型平台与价格). Chat subscriptions do not cover API usage. **Paid end-to-end runs are still awaiting validation.**

> Write an English X post, a Chinese Xiaohongshu post and a pre-launch checklist for OpenCompany. Focus on how indie developers can review drafts and control model spending. OpenCompany assigns work, requests approval for extra budget and lets me return a draft with comments. Leave out unverified numbers. Save everything as drafts.

| The team handles | You decide |
| --- | --- |
| The operations lead plans and assigns one task at a time. | Start with 2–7 agents in automatic mode or 2–3 in lean mode, plus the lead. Lean mode uses standard models only. |
| Agents flag changes to scope, design, staffing or budget when needed. | Accept a proposal, keep the original direction or write your own. Approve or decline extra staffing and budget requests. |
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

If local ports are blocked, `./check.sh --no-listen` skips the socket test and retains in-memory HTTP checks. After editing the offline example, rebuild the standalone demo with `python3 -B -m opencompany.preview` before testing.
