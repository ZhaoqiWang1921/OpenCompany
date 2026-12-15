"""Single-operator event-driven orchestration for persistent text work."""
import copy
import json
import os
import sqlite3
import threading
from contextlib import closing
from uuid import uuid4

from company_provider import OpenAI, TIERS, cost, usage_count, NoGeneration
from pipeline import Job, ready_jobs

from workflow import (INSTRUCTIONS, PLAN, WORK, DECISIONS, MAX_TASKS, MAX_INBOX,
                      timestamp, label, api_key, money, agent, task, parse_plan,
                      attach_reviews, reserve_for, check_text)
from sample import SAMPLE_GOAL, sample_response

TERMINAL = ("failed", "completed", "stopped")


class Company:
    def __init__(self, db, provider=OpenAI, *, background=True):
        self.db = db
        self.provider = provider
        self.key = None
        self.cv = threading.Condition()
        # Restrict new SQLite files, including journals, to the local operator.
        fd = os.open(db, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(db)) as c, c:
            c.execute("CREATE TABLE IF NOT EXISTS runs (seq INTEGER PRIMARY KEY, id TEXT UNIQUE, state TEXT)")
            row = c.execute("SELECT state FROM runs ORDER BY seq DESC LIMIT 1").fetchone()
        self.state = json.loads(row[0]) if row else dict(run=None, agents=[], tasks=[], inbox=[],
                                                       artifacts=[], events=[], ledger=[], memory=[])
        r = self.state["run"]
        if r and r["status"] not in TERMINAL:
            if r["mode"] == "sample":
                self.key = "offline-sample"
                if r["status"] != "paused":
                    r["status"] = "running"
            else:
                r["status"] = "needs_key"
            for t in self.state["tasks"]:
                if t["status"] == "running":
                    t.update(status="failed", retryable=True)
                    self.event("interrupted", f'{t["title"]} 中断，费用继续保留，不自动重跑。', t)
            for a in self.state["agents"]:
                a["status"] = "idle"
            for entry in self.state["ledger"]:
                if entry["status"] == "reserved":
                    entry["status"] = "uncertain"
            if r.get("stopping"):
                self.stop()
            self.save()
        if background:
            threading.Thread(target=self.worker, daemon=True).start()

    def save(self):
        # Each transition updates all views and its audit trail in one SQLite transaction.
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("""INSERT INTO runs(id,state) VALUES(?,?) ON CONFLICT(id)
                         DO UPDATE SET state=excluded.state""",
                      (self.state["run"]["id"], json.dumps(self.state, ensure_ascii=False)))

    def event(self, kind, detail, t=None, **data):
        self.state["events"].append(dict(kind=kind, detail=detail, at=timestamp(),
                                         task=t["id"] if t else None,
                                         agent=t["agent"] if t else None, **data))

    def snapshot(self):
        with self.cv:
            return copy.deepcopy(self.state)

    def history(self, run_id=None):
        with self.cv, closing(sqlite3.connect(self.db)) as c:
            if run_id:
                row = c.execute("SELECT state FROM runs WHERE id=?", (run_id,)).fetchone()
                return json.loads(row[0]) if row else None
            return [dict(id=k, goal=g, status=v, opened=d) for k, g, v, d in c.execute(
                """SELECT id,json_extract(state,'$.run.goal'),json_extract(state,'$.run.status'),
                   json_extract(state,'$.run.opened') FROM runs ORDER BY seq DESC""")]

    def sample(self):
        self._start(SAMPLE_GOAL, "offline-sample", 0, "sample", "auto")

    def start(self, goal, key, budget, staffing="auto"):
        goal, key, budget = label(goal, 4000), api_key(key), money(budget)
        check_text(goal, key)
        if staffing not in ("auto", "lean"):
            raise ValueError("请选择自动或精简团队")
        self._start(goal, key, budget, "live", staffing)

    def _start(self, goal, key, budget, mode, staffing):
        with self.cv:
            if self.state["run"] and self.state["run"]["status"] not in TERMINAL:
                raise ValueError("请先完成当前项目")
            self.state = dict(run=dict(id=uuid4().hex, goal=goal, budget=budget, spent=0, held=0,
                                       status="running", mode=mode, staffing=staffing, opened=timestamp()),
                              agents=[agent("coo", "运营负责人", "ops", "standard")],
                              tasks=[task("plan", "组建公司并制定计划", "coo", "根据目标组队", [])],
                              inbox=[], artifacts=[], events=[], ledger=[], memory=[])
            self.key = key
            self.event("started", "已收到 CEO 目标")
            self.save()
            self.cv.notify_all()

    def control(self, action, key=None):
        with self.cv:
            r = self.state["run"]
            if not r or r.get("halted") or r.get("stopping"):
                raise ValueError("没有可控制的项目")
            if action == "retry" and r["status"] == "failed":
                retries = [t for t in self.state["tasks"] if t["status"] == "failed"]
                if not retries or not all(t.get("retryable") for t in retries):
                    raise ValueError("该项目不能重试")
                self.key = "offline-sample" if r["mode"] == "sample" else api_key(key)
                for t in self.state["tasks"]:
                    if t in retries or t.get("blocked"):
                        t.update(status="queued", blocked=False, retryable=False)
                r["status"] = "running"
                self.event("retry", "CEO 授权重新派发失败任务，原费用记录保留")
            elif r["status"] in TERMINAL:
                raise ValueError("没有可控制的项目")
            elif action == "stop":
                if any(t["status"] == "running" for t in self.state["tasks"]):
                    r.update(status="paused", stopping=True)
                    self.event("stopping", "等待在途调用结算")
                else:
                    self.stop()
            elif action == "pause":
                r["status"] = "paused"
                self.event("paused", "已暂停派新任务，在途请求仍会结算。")
            elif action == "resume":
                if key:
                    self.key = api_key(key)
                if not self.key:
                    raise ValueError("服务已重启，请重新输入 API Key")
                r["status"] = "running"
                self.event("resumed", "已恢复派发")
            else:
                raise ValueError("未知操作")
            self.save()
            self.cv.notify_all()

    def stop(self):
        self.state["run"].update(status="stopped", stopping=False)
        for t in self.state["tasks"]:
            if t["status"] in ("queued", "waiting"):
                t["status"] = "cancelled"
        for item in self.state["inbox"]:
            if item["status"] == "pending":
                item["status"] = "cancelled"
        self.key = None
        self.event("stopped", "CEO 已结束项目")

    def inbox(self, kind, title, detail, source=None, **data):
        if len(self.state["inbox"]) >= MAX_INBOX:
            raise ValueError("审批数量已达上限")
        item = dict(id=uuid4().hex, kind=kind, title=title, detail=detail,
                    status="pending", source=source, **data)
        self.state["inbox"].append(item)
        self.event("approval_requested", title, source and self.find(source), approval=item["id"])
        return item

    def find(self, id_):
        return next((t for t in self.state["tasks"] if t["id"] == id_), None)

    def add_task(self, title, who, instruction, deps, **kwargs):
        if len(self.state["tasks"]) >= MAX_TASKS:
            raise ValueError("已达到项目任务上限")
        t = task("t_" + uuid4().hex[:24], title, who, instruction, deps, **kwargs)
        self.state["tasks"].append(t)
        self.event("task_created", title, t)
        return t

    def followup(self, title, who, instruction, source):
        t = self.add_task(title, who, instruction, [source])
        attach_reviews(t, self.state["tasks"])
        return t

    def decide(self, id_, approve, comment="", custom=False):
        if type(approve) is not bool or type(custom) is not bool:
            raise ValueError("请选择批准或拒绝")
        with self.cv:
            r = self.state["run"]
            if not r or r["status"] in TERMINAL or r.get("stopping"):
                raise ValueError("没有待处理的项目")
            item = next((i for i in self.state["inbox"] if i["id"] == id_), None)
            if not item or item["status"] != "pending":
                raise ValueError("审批不存在或已处理")
            if comment != "":
                comment = label(comment, 800)
                check_text(comment, self.key)
            kind = item["kind"]
            if custom and (kind not in ("direction", "design") or not approve or not comment):
                raise ValueError("自定方案仅适用于方向或设计，请填写具体要求")
            if kind == "acceptance":
                source = self.find(item["source"])
                if approve:
                    r.update(status="completed", accepted=source["id"])
                    self.artifact_for(source)["review_status"] = "accepted"
                    self.key = None
                    self.event("completed", "CEO 已验收最终稿", source)
                else:
                    if not comment:
                        raise ValueError("请写下需要修改的内容")
                    if len(self.state["tasks"]) + 2 > MAX_TASKS or len(self.state["inbox"]) >= MAX_INBOX:
                        raise ValueError("已达到项目上限，请下载现有成果")
                    self.rework(self.find(item["check"]), comment, ceo=True)
            elif kind == "budget":
                if approve:
                    if item["amount"] + r["budget"] > 100_000_000:
                        raise ValueError("项目预算不能超过 $100")
                    r["budget"] += item["amount"]
                elif item.get("blocking_task"):
                    self.find(item["blocking_task"])["status"] = "cancelled"
            elif kind == "hire" and approve:
                if len(self.state["agents"]) >= 100:
                    raise ValueError("公司已达到 100 人上限")
                self.followup("新员工的首项工作", item["candidate"]["id"],
                              item["instruction"], item["source"])
                self.state["agents"].append(item["candidate"])
                self.event("hired", item["candidate"]["name"])
            elif kind in ("direction", "design"):
                branches = [t for t in self.state["tasks"] if t["gate"] == id_
                            and t["status"] == "waiting"]
                if custom:
                    if not branches:
                        raise ValueError("当前决定没有可调整的后续任务")
                    item.update(custom=True, proposed=item["instruction"], instruction=comment)
                for branch in branches:
                    if custom:
                        branch.update(title="落实 CEO 方案", instruction=comment)
                    branch["status"] = "queued" if approve else "skipped"
                    if approve:
                        for t in self.state["tasks"]:
                            if (t is not branch and t["status"] == "queued" and not t["review"]
                                    and not t.get("supersedes") and item["source"] in t["deps"]):
                                t["deps"].append(branch["id"])
            item.update(status="approved" if approve else "rejected", decided=timestamp(), comment=comment)
            note = "批准：" if approve else "拒绝："
            self.event("approval_decided", note + item["title"], approval=id_)
            if r["status"] == "waiting":
                r["status"] = "running" if self.key else "needs_key"
            self.save()
            self.cv.notify_all()

    def action(self, source, proposal):
        if not isinstance(proposal, dict):
            raise ValueError("无效提议")
        kind = proposal["kind"]
        title, detail = label(proposal["title"], 120), label(proposal["detail"], 1000)
        instruction = proposal.get("instruction") or ""
        if instruction:
            instruction = label(instruction, 3000)
        if kind == "task":
            if not any(a["id"] == proposal.get("agent") for a in self.state["agents"]):
                raise ValueError("未知员工")
            self.followup(title, proposal["agent"], instruction or detail, source["id"])
            return
        if kind not in DECISIONS:
            raise ValueError("无效审批类型")
        data = {}
        if kind == "hire":
            candidate = agent("a_" + uuid4().hex[:24], proposal["name"],
                              proposal["department"], proposal["tier"])
            if self.state["run"].get("staffing") == "lean" and candidate["tier"] != "standard":
                raise ValueError("精简团队只接受常规员工")
            data = dict(candidate=candidate, instruction=instruction or detail,
                        reserve=reserve_for(TIERS[candidate["tier"]]))
        elif kind in ("budget", "external_spend"):
            if proposal.get("currency") != "USD":
                raise ValueError("请使用 USD")
            data = dict(amount=money(proposal["amount"]), currency="USD")
        elif kind in ("direction", "design"):
            if len(self.state["tasks"]) >= MAX_TASKS:
                raise ValueError("已达到项目任务上限")
            instruction = instruction or detail
            data = dict(instruction=instruction)
        if kind in ("publish", "external_spend"):
            detail += "（此版本只记录决策，不会发布或付款。）"
        item = self.inbox(kind, title, detail, source["id"], **data)
        if kind in ("direction", "design") and instruction:
            branch = self.add_task("落实：" + title[:100], source["agent"], instruction,
                          [source["id"]], gate=item["id"])
            attach_reviews(branch, self.state["tasks"])

    def artifact_for(self, t):
        return next(a for a in self.state["artifacts"] if a["task"] == t["id"])

    def rework(self, review, feedback, ceo=False):
        original = self.find(review["deps"][0])
        if not ceo and (review["revision"] >= 2 or len(self.state["tasks"]) + 2 > MAX_TASKS):
            review["status"] = "failed"
            self.event("review_failed", "返工次数或任务数量已达上限", review)
            return
        previous = list(self.state["tasks"])
        # A revision reads the previous draft, but no older rejected versions.
        inputs = [d for d in original["deps"] if not self.find(d).get("replaced_by")]
        revision = self.add_task("返工：" + original["title"][-100:], original["agent"],
                                 original["instruction"], inputs + [original["id"]])
        revision.update(supersedes=original["id"], feedback=feedback,
                        final=original.get("final", False))
        check = self.add_task("复审：" + review["title"][-100:], review["agent"],
                              review["instruction"], [revision["id"]],
                              review=True, round_=0 if ceo else review["revision"]+1)
        original["replaced_by"] = revision["id"]
        review["replaced_by"] = check["id"]
        self.artifact_for(original)["review_status"] = "superseded"
        replacements = {original["id"]: revision["id"], review["id"]: check["id"]}
        for t in previous:
            if t["status"] in ("queued", "waiting"):
                t["deps"] = [replacements.get(d, d) for d in t["deps"]]
        for item in self.state["inbox"]:
            if item["source"] == original["id"] and item["kind"] in ("publish", "external_spend"):
                item["superseded"] = True
            if item["status"] == "pending" and item["source"] == original["id"]:
                item["status"] = "superseded"
                for t in previous:
                    if t["gate"] == item["id"]:
                        t["status"] = "skipped"
        self.event("rework", f'{original["title"]}需要修改', review)

    def ready_to_assemble(self, final):
        if final.get("supersedes"):
            return True
        if any(i["status"] == "pending" for i in self.state["inbox"]):
            return False
        inputs = []
        for t in self.state["tasks"]:
            if t is final or t["id"] == "plan" or t.get("replaced_by") or t["status"] == "skipped":
                continue
            if t["status"] != "done":
                return False
            inputs.append(t["id"])
        final["deps"] = inputs
        return bool(inputs)

    def prepare(self):
        r = self.state["run"]
        if not r or r["status"] != "running" or not self.key:
            return None
        tasks = self.state["tasks"]
        bad = {"failed", "cancelled"}
        while True:
            blocked = {t["id"] for t in tasks if t["status"] in bad}
            pulled = [t for t in tasks if t["status"] == "queued" and blocked.intersection(t["deps"])]
            if not pulled:
                break
            for t in pulled:
                t.update(status="cancelled", blocked=True)
                self.event("blocked", "前置工作未完成", t)
        done = {t["id"] for t in tasks if t["status"] == "done"}
        pending = {i["blocking_task"] for i in self.state["inbox"]
                   if i["status"] == "pending" and i.get("blocking_task")}
        ready = ready_jobs([Job(t["id"], t["agent"], t["instruction"], tuple(t["deps"]))
                            for t in tasks if t["status"] == "queued"], done)
        gates = {i["source"] for i in self.state["inbox"]
                 if i["status"] == "pending" and i["kind"] in ("direction", "design")}
        for job in ready:
            if job.id in pending or gates.intersection(job.after):
                continue
            t = self.find(job.id)
            if t.get("final") and not self.ready_to_assemble(t):
                continue
            a = next(a for a in self.state["agents"] if a["id"] == t["agent"])
            tier = TIERS[a["tier"]]
            reserve = 0 if r["mode"] == "sample" else reserve_for(tier)
            shortage = r["spent"] + r["held"] + reserve - r["budget"]
            if shortage > 0:
                if pending:
                    continue
                if len(self.state["inbox"]) >= MAX_INBOX:
                    t["status"] = "failed"
                    self.event("failed", "预算不足且审批数量已达上限", t)
                    continue
                self.inbox("budget", "增加模型预算", f'{t["title"]}需要新的费用预留。',
                           t["id"], amount=shortage, blocking_task=t["id"])
                pending.add(t["id"])
                continue
            c = self.context(t, a)
            entry = dict(task=t["id"], status="reserved", input=None, output=None, cost=reserve,
                         model=tier.model, at=timestamp(), reservation=reserve)
            self.state["ledger"].append(entry)
            r["held"] += reserve
            t["status"], a["status"] = "running", "working"
            for p in t["deps"]:
                prior = self.find(p)
                if prior["agent"] != a["id"]:
                    self.event("handoff", f'{prior["title"]} → {t["title"]}', t,
                               from_agent=prior["agent"])
            self.event("review" if t["review"] else "started_task", t["title"], t)
            self.save()
            provider = sample_response if r["mode"] == "sample" else self.provider(self.key)
            return t, a, tier, entry, c, provider
        if any(i["status"] == "pending" for i in self.state["inbox"]):
            r["status"] = "waiting"
        else:
            check = next((t for t in tasks if t.get("verdict") == "pass" and
                          not t.get("replaced_by") and self.find(t["deps"][0]).get("final")), None)
            if (check and all(t["status"] in ("done", "skipped") for t in tasks)
                    and len(self.state["inbox"]) < MAX_INBOX):
                final = self.find(check["deps"][0])
                self.inbox("acceptance", "验收最终稿", self.artifact_for(check)["text"],
                           final["id"], check=check["id"])
                r["status"] = "waiting"
            else:
                r["status"] = "failed"
                self.event("failed", "项目未通过验收，请检查任务与费用记录")
                self.key = None
        self.save()
        return None

    def context(self, t, a):
        r = self.state["run"]
        related = [f'{x["title"]} v{x.get("version", 1)}: {x["text"]}'
                   for x in self.state["artifacts"] if x["task"] in t["deps"] and x["task"] != "plan"]
        memory = [m["text"][:180] for m in self.state["memory"]
                  if not self.find(m["task"]).get("replaced_by")][-5:]
        decisions = [dict(title=i["title"], status=i["status"], comment=i.get("comment", ""),
                          choice=i.get("instruction", "") if i["status"] == "approved" else "")
                     for i in self.state["inbox"] if i["status"] in ("approved", "rejected") and not i.get("superseded")]
        data = dict(goal=self.state["run"]["goal"], task=t["title"], instruction=t["instruction"],
                    staffing=r.get("staffing", "auto"), budget_usd=r["budget"]/1_000_000,
                    available_usd=(r["budget"]-r["spent"]-r["held"])/1_000_000,
                    task_limits_usd={k:reserve_for(v)/1_000_000 for k,v in TIERS.items()},
                    criteria=self.find("deliver")["instruction"] if self.find("deliver") else "",
                    task_id=t["id"], final=t.get("final", False), feedback=t.get("feedback", ""),
                    role=a["name"], department=a["department"], review=t["review"],
                    dependencies=related, memory=memory, prior_decisions=decisions,
                    teammates=[dict(id=x["id"], name=x["name"])
                               for x in self.state["agents"][:15]])
        return json.dumps(data, ensure_ascii=False)

    def tick(self):
        with self.cv:
            work = self.prepare()
        if not work:
            return False
        t, a, tier, entry, context, provider = work
        response = None
        uncertain = False
        try:
            response = provider(tier, INSTRUCTIONS + "\n" + (PLAN if t["id"] == "plan" else WORK),
                                context)
            value, i, o = response
            usage_count(i)
            usage_count(o)
        except NoGeneration:
            response = (None, 0, 0)
            value, i, o = response
        except Exception:
            uncertain = True
        with self.cv:
            r = self.state["run"]
            a["status"] = "idle"
            if uncertain:
                entry["status"] = "uncertain"
                t.update(status="failed", retryable=True)
                self.event("failed", "模型请求未确认，预留金额保留；未自动重试。", t)
            else:
                actual = cost(tier, i, o)
                r["held"] -= entry["reservation"]
                r["spent"] += actual
                entry.update(status="settled", input=i, output=o, cost=actual)
                if i + o > tier.salary or o > tier.output or actual > entry["reservation"]:
                    r.update(status="failed", halted=True)
                    t["status"] = "failed"
                    self.key = None
                    self.event("budget_conflict", "返回用量超出预留，已停止后续模型调用。", t)
                else:
                    try:
                        self.accept(t, value)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        t.update(status="failed", retryable=True)
                        self.event("failed", "模型未返回可用结果，请检查密钥、模型权限或任务长度。", t)
            if r.get("stopping"):
                self.stop()
            self.save()
            self.cv.notify_all()
        return True

    def accept(self, t, value):
        if not isinstance(value, dict):
            raise ValueError("无有效结果")
        if t["id"] == "plan":
            if "refusal" in value:
                self.artifact(t, label(value["refusal"], 2000))
                t["status"] = "failed"
                self.event("refused", "无法执行该目标", t)
                return
            people, jobs = parse_plan(value, self.state["run"].get("staffing", "auto"))
            self.state["agents"].extend(people)
            self.state["tasks"].extend(jobs)
            self.artifact(t, "\n".join(j["title"] for j in jobs))
            self.event("org_created", f"创建 {len(people)+1} 人团队")
        else:
            content = label(value["artifact"], 18000)
            verdict = value.get("verdict")
            if t["review"] and verdict not in ("pass", "rework"):
                raise ValueError("无效审核结论")
            if t.get("final") and not t.get("supersedes") and len(self.state["tasks"]) >= MAX_TASKS:
                t["status"] = "failed"
                self.event("review_failed", "任务上限不足以安排最终审核", t)
                return
            self.artifact(t, content)
            if value.get("memory"):
                try:
                    self.state["memory"].append(dict(task=t["id"], text=label(value["memory"], 800)))
                except ValueError:
                    self.event("note_ignored", "忽略无效项目笔记", t)
            if t["review"]:
                t["verdict"] = verdict
                original = self.find(t["deps"][0])
                if verdict == "rework":
                    self.rework(t, content)
                    if t["status"] == "failed":
                        return
                else:
                    self.artifact_for(original).update(review_status="approved", approved_by=t["agent"])
                    if original.get("proposal"):
                        self.propose(original, original["proposal"])
            elif t.get("final"):
                # rework() has already paired a revised draft with its new check.
                if not t.get("supersedes"):
                    reviewer = next((x["agent"] for x in self.state["tasks"]
                                     if x["review"] and x["agent"] != t["agent"]), "coo")
                    self.add_task("核对最终稿", reviewer,
                                  "逐项核对原始目标、CEO 决定和交付标准。缺项、矛盾或虚构执行结果须退回。",
                                  [t["id"]], review=True)
                if isinstance(value.get("action"), dict) and value["action"].get("kind") in ("publish", "external_spend"):
                    t["proposal"] = value["action"]
            elif value.get("action"):
                proposal = value["action"]
                # A proposal linked to a reviewed draft is only shown after it passes.
                if (isinstance(proposal, dict) and proposal.get("kind") in ("publish", "external_spend")
                        and any(j["review"] and j["deps"][0] == t["id"] for j in self.state["tasks"])):
                    t["proposal"] = proposal
                else:
                    self.propose(t, proposal)
        t["status"] = "done"
        self.event("finished_task", t["title"], t)

    def propose(self, t, proposal):
        try:
            self.action(t, proposal)
        except (ValueError, TypeError, KeyError):
            self.event("proposal_ignored", "忽略无效任务或审批提议，保留产物。", t)

    def artifact(self, t, content):
        if self.key:
            content = content.replace(self.key, "[已删除密钥]")
        prior = self.artifact_for(self.find(t["supersedes"])) if t.get("supersedes") else {}
        self.state["artifacts"].append(dict(task=t["id"], title=t["title"], text=content,
                                            artifact_id=prior.get("artifact_id", t["id"]),
                                            version=prior.get("version", 0)+1, author=t["agent"],
                                            supersedes=t.get("supersedes"), final=t.get("final", False),
                                            review_status="draft",
                                            created=timestamp()))

    def worker(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.state["run"] and
                                 self.state["run"]["status"] == "running" and self.key)
            self.tick()
