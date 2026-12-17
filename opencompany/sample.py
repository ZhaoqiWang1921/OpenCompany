"""A deterministic journal-app project. The normal scheduler runs every handoff and review."""
import json

SAMPLE_GOAL = "小满手帐 · 准备第一轮内测"
ROLES = [
    ("pm", "阿岑 · 产品", "product"),
    ("ui", "梨子 · 设计", "design"),
    ("ios", "小孟 · 开发", "engineering"),
    ("qa", "安然 · 测试", "qa"),
    ("launch", "南希 · 宣传", "marketing"),
]
JOBS = [
    ("scope", "确定第一版范围", "pm", []),
    ("page", "画手帐内页", "ui", ["scope"]),
    ("store", "设计离线存储", "ios", ["page"]),
    ("proof", "复现跨日错页", "qa", ["store"]),
    ("beta", "安排内测", "pm", ["proof"]),
    ("invite", "撰写招募帖", "launch", ["beta"]),
    ("support", "制定回访与故障预案", "qa", ["invite"]),
    ("deliver", "汇总内测包", "pm", ["support"]),
]
BUTTONS = {
    "direction": ["允许补写", "只写今天"],
    "design": ["照片页", "横线纸"],
    "hire": ["加一位测试员", "先测 iPhone"],
    "external_spend": ["同意 $10 计划", "只用免费渠道"],
}


def sample_response(tier, instructions, context):
    return sample_step(json.loads(context)), 0, 0


def sample_step(d):
    job = d["task_id"]
    if job == "plan":
        return dict(agents=[dict(id=k, name=n, department=dept, tier="standard")
                            for k, n, dept in ROLES],
                    tasks=[dict(id=k, title=t, instruction=t, agent=a, deps=deps, review=k=="proof")
                           for k, t, a, deps in JOBS])
    choices = {i["kind"]: i["status"] == "approved" for i in d["prior_decisions"]}
    backfill, photo, extra, paid = (choices.get(k, False) for k in BUTTONS)
    day = "在月历点选过去的日期补写" if backfill else "只写今天，旧页只读"
    page = "一张方照片，下面留三行字" if photo else "一页横线纸，直接落笔"
    devices = "iPhone 和 iPad" if extra else "iPhone"
    if job == "scope":
        return dict(artifact="我想留住的是下班路上的小事。打开就是一页纸，无须注册，不做打卡排名。",
                    memory="访谈摘录（模拟）：“周日才有空把周五的演出票贴进本子里。”",
                    action=dict(kind="direction", title="错过了周五，周日还能补写吗？",
                                detail="补写要加一张月历；只写今天，打开就能记。两个方案都保留旧页。",
                                instruction="过去的日期可以补写，未来日期不可选。"))
    if job == "page":
        return dict(artifact=f"{day}。\n\n星期五 · 小雨\n车站门口的烤栗子摊又回来了。\n这次老板记得我不吃太甜。\n\n默认横线纸，日期固定在页眉。",
                    memory="内页只留日期和正文。没有连续签到，也没有断签提醒。",
                    action=dict(kind="design", title="那张演出票，要给它留个位置吗？",
                                detail="照片页能贴票根，得处理相册权限和本地空间；横线纸写得更快。",
                                instruction="加一张可选照片，拒绝授权时仍可写字。"))
    if job == "store":
        issue = "凌晨 00:01 自动保存时按当前日期写入，可能把昨晚的内容放错页。"
        return dict(artifact=f"{page}。用本机数据库保存草稿，停笔 500 毫秒后写入。{issue}",
                    memory="存储方案待测：打开一页，等到午夜后再保存。")
    if d["review"]:
        if job == "proof":
            return dict(artifact="23:59 写下“末班车”，00:01 自动保存，文字跑到了新的一天。请固定打开时的日期。",
                        verdict="rework", memory="跨日用例没过，已退回开发。")
        if d["role"] == "法务":
            return dict(artifact="邀请只收联系方式和系统版本。不要收日记原文或私人照片。", verdict="pass",
                        memory="招募和回访都不索要日记截图。")
        if d["final"] or "最终稿" in d["task"]:
            return dict(artifact="已核对内测范围、招募方式和费用。还没有发帖或付款。", verdict="pass",
                        memory="内测包可交付，保留了停止招募条件。")
        return dict(artifact="按原页日期保存，跨日用例复核通过（模拟）。", verdict="pass",
                    memory="00:01 再打开，昨晚那句“末班车”还在原页。")
    if d.get("feedback") and not d["final"]:
        return dict(artifact="进入编辑器时锁定 entryDay。自动保存写入该页，重新打开才切换到今天。",
                    memory="已把保存键从系统当天改为打开时的页日期。")
    if job == "beta":
        return dict(artifact="先找 12 人试用 7 天。安然负责手机，平板分屏和键盘遮挡还没有人测。",
                    memory="手机端用例已有负责人，iPad 分屏还缺一人。",
                    action=dict(kind="hire", title="要把 iPad 也放进这轮内测吗？",
                                detail="小乔可以接手平板横竖屏和分屏测试。维持原班人马，就先让 12 人只测手机。",
                                name="小乔 · 平板测试", tier="standard", department="qa",
                                instruction="给出 iPad 分屏和外接键盘测试步骤。"))
    if d["task"] == "新员工的首项工作":
        return dict(artifact="横屏分屏至 1/3 宽，连接键盘，输入末行再旋转。光标不能被挡，草稿不能丢。",
                    memory="平板用例增加分屏、旋转和外接键盘。")
    if job == "invite":
        return dict(artifact=f"招募 12 位 {devices} 用户。每天用小满写一页，七天后聊聊你哪天没打开它。"
                             "不必展示写了什么。",
                    memory="招募帖先写清人数、设备和试用时间，删掉“永不丢失”。",
                    action=dict(kind="consult", agent="ios", title="换机能找回吗？",
                                detail="有人问换手机能不能恢复手帐。招募帖能写“自动备份”吗？"))
    if d.get("consultation") == "reply":
        return dict(artifact="不能。首版只存本机，卸载可能丢稿。请提醒内测者用虚构内容，别拿它当唯一备份。")
    if d.get("consultation") == "apply":
        return dict(artifact="已改成“仅存本机，换机不迁移”。招募表只问系统版本和联系方式。")
    if job == "support":
        return dict(artifact="第 1 天问能否找到昨天的记录；第 3 天确认草稿；第 7 天访谈。发生一次丢稿就暂停扩招。",
                    action=dict(kind="external_spend", title="拿 $10 试一次手帐社群招募？",
                                detail="先发一条社群置顶，48 小时看报名；不花钱就从读书会老朋友里招。仅模拟审批。",
                                amount="10", currency="USD"))
    if d["final"]:
        channel = "社群置顶预算 $10，48 小时后复盘，满 12 人即撤下" if paid else "读书会定向邀请，预算 $0"
        storage = "照片仅复制到本机，拒绝授权后可写纯文字。" if photo else "不请求相册权限。"
        test = "平板分屏缩至 1/3，接键盘再旋转，检查末行和焦点。" if extra else "平板适配放到下一轮。"
        notes = [i["comment"] for i in d["prior_decisions"] if i["comment"]]
        return dict(artifact=f"""# 小满手帐 · 七天内测包

## 01 产品与设计
{day}。{page}。不用注册。{storage}
样页 ｜ 星期五 · 小雨
车站门口的烤栗子摊又回来了。这次老板记得我不吃太甜。

## 02 开发交接
以 entryDay 为本地唯一页键，正文与修改时间同事务写入。停笔 500 毫秒或切到后台时保存。失败时保留草稿，提示重试，不能显示“已保存”。

## 03 回归测试
{devices}。23:59 打开，00:01 保存并重启，核对原页，今天不能有重复内容。{test}

## 04 招募帖
“最近有哪件小事，过了今天就怕自己忘了？我们想找 12 位朋友，用{devices}试写七天。可以只写一句。第七天聊十分钟，你写的内容不用给我们看。”
仅存本机，换机不迁移。内测请用虚构内容。

## 05 运营与财务
{channel}。首日看能否独立完成首篇，第三天问草稿有没有丢，第七天问哪一天不想再打开。只记录自愿反馈，出现一次丢稿就暂停招募并交开发排查。

## 06 放行条件
日期、离线重启与权限用例通过后，运营才可手动邀请。只收联系方式和系统版本，结束后删除联系表。模拟方案，未开发、发布或付款。""" +
                    ("\n\n## 待人工处理的意见\n" + "\n".join(notes) if notes else ""))
    return dict(artifact=d["instruction"], memory=d["instruction"])
