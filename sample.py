"""An explicitly offline walkthrough. No client, credentials or paid calls."""
import json

SAMPLE_GOAL = "为 OpenCompany 准备首发文案，交付一条 X 帖子和一篇小红书短文，不对外发布。"


def sample_response(tier, instructions, context):
    data = json.loads(context)
    return sample_step(data), 0, 0


def sample_step(data):
    job = data["task_id"]
    if job == "plan":
        return dict(agents=[
            dict(id=k, name=n, department=d, tier="standard") for k, n, d in [
                ("pm", "产品负责人", "product"), ("writer", "文案编辑", "marketing"),
                ("qa", "内容审核", "qa")]],
            tasks=[dict(id=k, title=t, instruction=t, agent=a, deps=deps, review=k=="check")
                   for k, t, a, deps in [
                       ("brief", "确定首发角度", "pm", []),
                       ("draft", "起草双平台文案", "writer", ["brief"]),
                       ("check", "核对功能描述", "qa", ["draft"]),
                       ("deliver", "首发文案包", "writer", ["check"])]])
    if job == "brief":
        return dict(artifact="原方案以节省管理时间为主，介绍目标、预算和交付。",
                    action=dict(kind="direction", title="首发主打「当 CEO」的体验吗？",
                                detail="用一次招聘决策开场，更有故事感。沿用原案则突出节省时间，适合已有 AI 工具的用户。",
                                instruction="改用第一人称，从 AI 团队向 CEO 申请增员写起。"))
    if data["review"]:
        return dict(artifact="两份文案均为草稿，未宣称自动发布或付款。", verdict="pass")
    if job == "draft":
        story = any(x["status"] == "approved" for x in data["prior_decisions"])
        x = ("My AI team just asked for a second editor. Should I say yes?"
             if story else "One brief. One budget. Drafts for two audiences.")
        cn = ("今天，AI 团队向我申请招人" if story else "把来回转发的工作交给 AI 团队")
        return dict(artifact=f"## X\n\n{x} With OpenCompany, set a goal and a budget, review key decisions and get a draft you can use. What would you delegate first?\n\n"
                             f"## 小红书\n\n{cn}\n\n我给 OpenCompany 布置了一个任务，给自己写首发文案。产品定方向，编辑写初稿，审核检查有没有夸大功能。我只需要决定怎么讲这个故事，最后看稿。\n\n如果你也有一支 AI 团队，第一件事会交给它做什么？",
                    action=dict(kind="hire", name="本地化编辑", tier="standard", department="marketing",
                                title="增加一名本地化编辑？", detail="补充 X 和小红书各一个备选开头。不增员则只交付两份原稿。",
                                instruction="提供两种语言的备选开头"))
    if data["final"]:
        copy = next(x.split(": ",1)[1] for x in data["dependencies"] if x.startswith("起草双平台文案 "))
        extra = next((x.split(": ",1)[1] for x in data["dependencies"] if x.startswith("新员工的首项工作 ")), "")
        notes = [x["comment"] for x in data["prior_decisions"] if x["comment"]]
        return dict(artifact="# OpenCompany 首发文案\n\n" + copy + ("\n\n"+extra if extra else "")
                    + ("\n\n待人工落实的 CEO 意见（离线示例）\n" + "\n".join(notes) if notes else ""))
    if data["task"] == "新员工的首项工作":
        return dict(artifact="## Alternative opening for X\n\nI gave OpenCompany its first assignment: write its own launch posts.\n\n备选标题 · 我把新产品的首发，交给了它自己的 AI 团队")
    return dict(artifact="从团队申请招聘、用户做决定的场景切入。")
