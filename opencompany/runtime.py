"""Single-operator event-driven orchestration for persistent text work."""
import copy
import json
import os
import sqlite3
import threading
from contextlib import closing
from uuid import uuid4

from .provider import Tier, connect, connection, cost, usage_count, NoGeneration
from .workflow import (INSTRUCTIONS, PLAN, WORK, DECISIONS, MAX_TASKS, MAX_INBOX,
                      timestamp, label, api_key, money, agent, task, parse_plan,
                      attach_reviews, reserve_for, check_text)
from .sample import SAMPLE_GOAL, BUTTONS, sample_response
from .legacy_sample import sample_response as legacy_response
from .office import BackOffice

TERMINAL = ("failed", "completed", "stopped")


def company_title(name, keys):
    if not isinstance(name, str) or len(name.strip()) > 48:
        raise ValueError("公司名称限 48 个字符")
    title = " ".join(name.split()) or "OpenCompany"
    check_text(title, keys)
    return title


class Company(BackOffice):
    MAX_CONCURRENT = 3

    def __init__(self, db, provider=connect, *, background=True):
        self.db = db
        self.provider = provider
        self.keys = {}  # connection id -> API key, memory only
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
        if r and "connections" not in r:  # Projects saved before multiple platforms.
            r["connections"] = [connection("c1")]
            for a in self.state["agents"]:
                a["provider"] = "c1"
        if r and r["status"] not in TERMINAL:
            if r["mode"] == "sample":
                if r["status"] != "paused":
                    r["status"] = "running"
            else:
                r["status"] = "needs_key"
            for t in self.state["tasks"]:
                if t["status"] == "running":
                    t.update(status="failed", retryable=True)
                    self.event("interrupted", f'{t["title"]} 中断，费用继续保留，不自动重跑。', t)
            for a in self.state["agents"]:
                if a["status"] != "removed":
                    a["status"] = "idle"
            for entry in self.state["ledger"]:
                if entry["status"] == "reserved":
                    entry["status"] = "uncertain"
            if r.get("stopping") and not any(job["status"] == "running" for job in self.state["tasks"]):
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
            s = copy.deepcopy(self.state)
            for c in (s["run"] or {}).get("connections", []):
                c["ready"] = self.has_key(c)
            return s

    def conn(self, id_):
        found = next((c for c in self.state["run"]["connections"] if c["id"] == id_), None)
        if not found:
            raise ValueError("未知的 API 连接")
        return found

    def tier(self, a, name=None):
        return Tier(**self.conn(a["provider"])["tiers"][name or a["tier"]])

    def has_key(self, c):
        return c["keyless"] or c["id"] in self.keys or self.state["run"]["mode"] == "sample"

    def ready(self):
        if self.planning():
            return all(self.has_key(c) for c in self.state["run"]["connections"])
        return all(self.has_key(self.conn(a["provider"]))
                   for a in self.state["agents"] if a["status"] != "removed")

    def load_keys(self, key=None, keys=None):
        if keys is not None and not isinstance(keys, dict):
            raise ValueError("请输入该平台的 API Key")
        for id_, value in {**({self.state["run"]["connections"][0]["id"]: key} if key else {}),
                           **(keys or {})}.items():
            self.keys[self.conn(id_)["id"]] = api_key(value)

    def history(self, run_id=None):
        with self.cv, closing(sqlite3.connect(self.db)) as c:
            if run_id:
                row = c.execute("SELECT state FROM runs WHERE id=?", (run_id,)).fetchone()
                return json.loads(row[0]) if row else None
            return [dict(id=k, goal=g, status=v, opened=d, company_name=n) for k, g, v, d, n in c.execute(
                """SELECT id,json_extract(state,'$.run.goal'),json_extract(state,'$.run.status'),
                   json_extract(state,'$.run.opened'),json_extract(state,'$.run.company_name')
                   FROM runs ORDER BY seq DESC""")]

    def rename(self, run_id, company_name):
        # Display metadata is local. Changing it never rewrites the model brief.
        with self.cv:
            run = self.state["run"]
            if not run or run["id"] != run_id:
                raise ValueError("项目已切换，请刷新")
            run["company_name"] = company_title(company_name, self.keys.values())
            self.save()

    def sample(self):
        conn = connection("c1", "ollama", model="sample")
        conn.update(platform="sample", name="离线示例")
        self._start(SAMPLE_GOAL, {}, 0, "sample", "auto", [conn], True, 7, True, "小满手帐")

    def start(self, goal, key="", budget=None, staffing="auto", platform="openai", office=False,
              connections=None, team_size=None, confirm_team=None, company_name="", **custom):
        goal, budget = label(goal, 4000), money(budget)
        if staffing not in ("auto", "lean"):
            raise ValueError("请选择自动或精简团队")
        if type(office) is not bool or (confirm_team is not None and type(confirm_team) is not bool):
            raise ValueError("无效设置")
        if team_size is not None:
            if type(team_size) is not int or not 4 <= team_size <= (5 if staffing == "lean" else 9):
                raise ValueError("请选择 4–9 人，精简模式最多 5 人")
            office = True
        confirm_team = bool(confirm_team or connections is not None or team_size is not None)
        if connections is None:
            connections = [dict(platform=platform, key=key, **custom)]
        elif key or custom or platform != "openai":
            raise ValueError("请把每个模型和密钥放在同一行")
        if not isinstance(connections, list) or not 1 <= len(connections) <= 8:
            raise ValueError("请选择 1–8 个模型")
        # Validate the whole batch before acquiring the project lock or dispatching a call.
        pool, keys = [], {}
        for pos, row in enumerate(connections, 1):
            if (not isinstance(row, dict) or "platform" not in row or
                    row.keys() - {"platform","model","key","input_price","output_price","base_url"}):
                raise ValueError(f"第 {pos} 个模型配置无效")
            opts = row.copy()
            secret = opts.pop("key", "")
            try:
                conn = connection(f"c{pos}", **opts)
                if not conn["keyless"] or secret:
                    keys[conn["id"]] = api_key(secret)
            except ValueError as exc:
                raise ValueError(f"第 {pos} 个模型，{exc}") from exc
            pool.append(conn)
        check_text(goal, keys.values())
        for c in pool:
            for value in [c["base_url"], *(level["model"] for level in c["tiers"].values())]:
                check_text(value, keys.values())
        self._start(goal, keys, budget, "live", staffing, pool, office, team_size, confirm_team,
                    company_title(company_name, keys.values()))

    def planning(self):
        run = self.state["run"]
        return run.get("confirm_team") and not run.get("team_confirmed")

    def connect(self, platform, key="", **custom):
        """Add another API account to the current project."""
        with self.cv:
            r = self.state["run"]
            if not r or r["status"] in TERMINAL or r.get("stopping") or r["mode"] == "sample" or self.planning():
                raise ValueError("当前项目不能添加 API")
            if len(r["connections"]) >= 8:
                raise ValueError("每个项目最多 8 个 API")
            conn = connection("c%d" % (len(r["connections"]) + 1), platform, **custom)
            self.keys[conn["id"]] = "" if conn["keyless"] and not key else api_key(key)
            r["connections"].append(conn)
            self.event("connected", "已添加 API " + conn["name"])
            if self.office() and not r.get("confirm_team"):
                self.assign_models()
            self.save()

    def staff(self, action, id_=None, name=None, department=None, tier=None, provider=None,
              instruction=None):
        """The CEO adds a member with a first assignment, changes a member's model or removes one."""
        with self.cv:
            r = self.state["run"]
            if not r or r["status"] in TERMINAL or r.get("stopping") or r["mode"] == "sample" or self.planning():
                raise ValueError("当前项目不能调整团队")
            agents, tasks = self.state["agents"], self.state["tasks"]
            if r.get("staffing") == "lean" and action in ("add", "update") and tier == "senior":
                raise ValueError("精简团队只使用常规模型")
            if action == "add":
                if any(t.get("final") and t["status"] not in ("queued", "waiting") for t in tasks):
                    raise ValueError("汇总已开始，不能再加成员")
                if sum(a["status"] != "removed" for a in agents) >= 100 or len(tasks) >= MAX_TASKS:
                    raise ValueError("已达到成员或任务上限")
                a = agent("a_" + uuid4().hex[:24], name, department, tier,
                          self.conn(provider) if provider else r["connections"][0])
                instruction = label(instruction, 3000)
                check_text(instruction, self.keys.values())
                a["pinned"] = True
                agents.append(a)
                self.add_task(instruction.splitlines()[0][:60], a["id"], instruction, ["plan"])
                self.event("hired", a["name"])
            else:
                a = next((x for x in agents if x["id"] == id_ and x["status"] != "removed"), None)
                if not a or a["status"] == "working":
                    raise ValueError("成员不存在或正在工作")
                if action == "update":
                    a.update(agent(a["id"], a["name"], a["department"], tier or a["tier"],
                                   self.conn(provider or a["provider"])), pinned=True)
                    self.event("staff_updated", f'{a["name"]} 改用 {a["model"]}')
                elif action == "remove" and a["id"] != "coo" and not a.get("office"):
                    others = ["coo"] + [x["id"] for x in agents if x["status"] != "removed"
                                        and not x.get("office") and x["id"] not in ("coo", a["id"])]
                    moves = [(t, self.heir(t, others)) for t in tasks if t["agent"] == a["id"]
                             and t["status"] in ("queued", "waiting", "failed")]
                    for t, heir in moves:
                        t["agent"] = heir
                    a["status"] = "removed"
                    self.event("removed", f'{a["name"]} 已离开，{len(moves)} 项未完成任务已改派')
                else:
                    raise ValueError("未知操作")
            if r["status"] == "running" and not self.ready():
                r["status"] = "needs_key"
            self.save()
            self.cv.notify_all()

    def heir(self, t, candidates):
        """Whoever takes over must not end up reviewing their own work."""
        tasks = self.state["tasks"]
        banned = ({self.find(t["deps"][0])["agent"]} if t["review"] else
                  {j["agent"] for j in tasks if j["review"] and j["deps"][0] == t["id"]})
        heir = next((c for c in candidates if c not in banned), None)
        if not heir:
            raise ValueError("没有其他成员可以接手审核")
        return heir

    def _start(self, goal, keys, budget, mode, staffing, pool, office, team_size, confirm_team,
               company_name="OpenCompany"):
        conn = pool[0]
        with self.cv:
            if self.state["run"] and self.state["run"]["status"] not in TERMINAL:
                raise ValueError("请先完成当前项目")
            self.state = dict(run=dict(id=uuid4().hex, goal=goal, company_name=company_name,
                                       budget=budget, spent=0, held=0,
                                       status="running", mode=mode, staffing=staffing, opened=timestamp(),
                                       connections=pool, office=office, team_size=team_size,
                                       confirm_team=confirm_team, team_confirmed=False),
                              agents=[agent("coo", "运营负责人", "ops", "standard", conn)],
                              tasks=[task("plan", "组建公司并制定计划", "coo", "根据目标组队", [])],
                              inbox=[], artifacts=[], events=[], ledger=[], memory=[])
            self.keys = keys
            if mode == "sample":
                self.state["run"]["sample_version"] = 2
            self.event("started", "已收到 CEO 目标")
            if office:
                self.state["agents"].append(dict(agent("legal", "法务", "legal", "standard", conn), office=True))
                self.screen_goal(goal)
            self.save()
            self.cv.notify_all()

    def control(self, action, key=None, keys=None):
        with self.cv:
            r = self.state["run"]
            if not r or r.get("halted") or r.get("stopping"):
                raise ValueError("没有可控制的项目")
            if action == "retry" and r["status"] == "failed":
                retries = [t for t in self.state["tasks"] if t["status"] == "failed"]
                if not retries or not all(t.get("retryable") for t in retries):
                    raise ValueError("该项目不能重试")
                self.load_keys(key, keys)
                if not self.ready():
                    raise ValueError("请输入 API Key")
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
                self.load_keys(key, keys)
                if not self.ready():
                    raise ValueError("服务已重启，请重新输入 API Key")
                r["status"] = "running"
                self.event("resumed", "已恢复派发")
            else:
                raise ValueError("未知操作")
            self.save()
            self.cv.notify_all()

    def stop(self):
        r = self.state["run"]
        r.update(status="failed" if r.get("halted") else "stopped", stopping=False)
        for t in self.state["tasks"]:
            if t["status"] in ("queued", "waiting"):
                t["status"] = "cancelled"
        for item in self.state["inbox"]:
            if item["status"] == "pending":
                item["status"] = "cancelled"
        self.keys.clear()
        if not r.get("halted"):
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
        if any(a["id"] == who and a["status"] == "removed" for a in self.state["agents"]):
            who = "coo"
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
                check_text(comment, self.keys.values())
            kind = item["kind"]
            if custom and (kind not in ("direction", "design") or not approve or not comment):
                raise ValueError("自定方案仅适用于方向或设计，请填写具体要求")
            if kind == "team":
                if approve:
                    r["team_confirmed"] = True
                    if self.office() and r["mode"] != "sample":
                        self.budget_check()
                else:
                    if r["mode"] == "sample":
                        raise ValueError("示例采用固定分工")
                    if not comment:
                        raise ValueError("请告诉负责人怎样调整分工")
                    if len(self.state["inbox"]) >= MAX_INBOX - 1:
                        raise ValueError("已达到审批上限")
                    plan = self.find("plan")
                    plan.update(status="queued", feedback=comment)
                    self.state["tasks"] = [plan]
                    self.state["agents"] = [a for a in self.state["agents"] if a["id"] in ("coo","legal")]
                    self.state["artifacts"] = []
                    self.event("replan", "负责人重新安排分工", plan)
            elif kind == "acceptance":
                source = self.find(item["source"])
                if approve:
                    r.update(status="completed", accepted=source["id"])
                    self.artifact_for(source)["review_status"] = "accepted"
                    self.keys.clear()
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
                elif item.get("plan"):
                    self.economize()
            elif kind == "legal":
                if item.get("blocking_task"):
                    if not approve:
                        self.stop()
                elif approve:
                    review = self.find(item["check"])
                    review["verdict"] = "pass"
                    self.approve_artifact(self.find(item["source"]), review)
                else:
                    if len(self.state["tasks"]) + 2 > MAX_TASKS:
                        raise ValueError("已达到项目上限，请下载现有成果")
                    self.rework(self.find(item["check"]), comment or item["detail"], ceo=True)
            elif kind == "hire" and approve:
                self.hire(item)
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
                r["status"] = "running" if self.ready() else "needs_key"
            self.save()
            self.cv.notify_all()

    def hire(self, item):
        if len(self.state["agents"]) >= 100:
            raise ValueError("公司已达到 100 人上限")
        item["task"] = self.followup("新员工的首项工作", item["candidate"]["id"],
                                     item["instruction"], item["source"])["id"]
        self.state["agents"].append(item["candidate"])
        self.event("hired", item["candidate"]["name"])

    def consult(self, source, who, title, question):
        """Ask one colleague, then have the author apply the answer before handing off."""
        tasks = self.state["tasks"]
        if (who == source["agent"] or len(tasks) + 2 > MAX_TASKS
                or sum(t.get("consultation") == "reply" for t in tasks) >= 3):
            raise ValueError("协作请求已达上限或收件人无效")
        downstream = [t for t in tasks if t["status"] == "queued" and not t["review"]
                      and source["id"] in t["deps"]]
        reply = self.followup("答复 " + title[:100], who, question, source["id"])
        reply["consultation"] = "reply"
        apply = self.add_task("跟进 " + title[:100], source["agent"],
                              "结合答复更新交接要点，注明对下游工作的影响。", [source["id"], reply["id"]])
        apply["consultation"] = "apply"
        for consumer in downstream:
            consumer["deps"].append(apply["id"])
        self.event("question", question, source, to_agent=who)

    def action(self, source, proposal):
        if not isinstance(proposal, dict):
            raise ValueError("无效提议")
        kind = proposal["kind"]
        title, detail = label(proposal["title"], 120), label(proposal["detail"], 1000)
        instruction = proposal.get("instruction") or ""
        if instruction:
            instruction = label(instruction, 3000)
        if kind in ("task", "consult"):
            if not any(a["id"] == proposal.get("agent") and a["status"] != "removed"
                       and not a.get("office") for a in self.state["agents"]):
                raise ValueError("未知员工")
            if kind == "consult":
                self.consult(source, proposal["agent"], title, detail)
            else:
                self.followup(title, proposal["agent"], instruction or detail, source["id"])
            return
        if kind not in DECISIONS:
            raise ValueError("无效审批类型")
        data = {}
        if kind == "hire":
            candidate = agent("a_" + uuid4().hex[:24], proposal["name"],
                              proposal["department"], proposal["tier"],
                              self.state["run"]["connections"][0])
            if self.state["run"].get("staffing") == "lean" and candidate["tier"] != "standard":
                raise ValueError("精简团队只接受常规员工")
            if self.office() and self.state["run"]["mode"] != "sample":
                self.switch(candidate, candidate["tier"])
            data = dict(candidate=candidate, instruction=instruction or detail,
                        reserve=reserve_for(self.tier(candidate)))
            if self.office() and self.state["run"]["mode"] != "sample":
                concerns = self.hire_concerns(candidate, data["reserve"])
                routine = not concerns and self.record("hr", "hire", title, detail, source["id"], **data)
                if routine:
                    return self.hire(routine)
                detail += "\n人事与财务：" + "、".join(concerns or ["审批记录已满"]) + "。"
        elif kind in ("budget", "external_spend"):
            if proposal.get("currency") != "USD":
                raise ValueError("请使用 USD")
            data = dict(amount=money(proposal["amount"]), currency="USD")
        elif kind in ("direction", "design"):
            if len(self.state["tasks"]) >= MAX_TASKS:
                raise ValueError("已达到项目任务上限")
            instruction = instruction or detail
            data = dict(instruction=instruction)
        item = self.inbox(kind, title, detail, source["id"], **data)
        if self.state["run"].get("sample_version") and kind in BUTTONS:
            item["captions"] = BUTTONS[kind]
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
        # A legal return also invalidates the content check. Restart with that reviewer.
        first = next((t for t in previous if t["review"] and t["agent"] != "legal"
                      and t["deps"][0] == original["id"] and not t.get("replaced_by")), review)
        check = self.add_task("复审：" + first["title"][-100:], first["agent"],
                              first["instruction"], [revision["id"]],
                              review=True, round_=0 if ceo else review["revision"]+1)
        original["replaced_by"] = revision["id"]
        for other in previous:  # Every review of the old draft is void, whoever asked for the change.
            if other["review"] and other["deps"][0] == original["id"] and not other.get("replaced_by"):
                other["replaced_by"] = check["id"]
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
        if not r or r["status"] != "running" or not self.ready():
            return None
        if any(i["status"] == "pending" and (i["kind"] == "team" or r.get("sample_version"))
               for i in self.state["inbox"]):
            r["status"] = "waiting"
            self.save()
            return None
        tasks = self.state["tasks"]
        # Reservations and assignment happen under the same lock as settlement.
        busy = {t["agent"] for t in tasks if t["status"] == "running"}
        if len(busy) >= (1 if r["mode"] == "sample" else self.MAX_CONCURRENT):
            return None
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
        ready = [t for t in tasks if t["status"] == "queued" and done.issuperset(t["deps"])]
        gates = {i["source"] for i in self.state["inbox"]
                 if i["status"] == "pending" and i["kind"] in ("direction", "design")}
        for t in ready:
            if t["agent"] in busy or t["id"] in pending or gates.intersection(t["deps"]):
                continue
            if t.get("final") and not self.ready_to_assemble(t):
                continue
            a = next(a for a in self.state["agents"] if a["id"] == t["agent"])
            tier = self.tier(a)
            reserve = 0 if r["mode"] == "sample" else reserve_for(tier)
            shortage = r["spent"] + r["held"] + reserve - r["budget"]
            if shortage > 0:
                # A concurrent reservation may be released for much less. Wait for settlement.
                if busy:
                    continue
                # One budget question at a time, including finance's question about the whole plan.
                if pending or any(i["status"] == "pending" and i["kind"] == "budget"
                                  for i in self.state["inbox"]):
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
            offline = sample_response if r.get("sample_version") else legacy_response
            provider = (offline if r["mode"] == "sample" else
                        self.provider(self.keys.get(a["provider"], ""), self.conn(a["provider"])))
            return t, a, tier, entry, c, provider
        if busy:
            return None
        if any(i["status"] == "pending" for i in self.state["inbox"]):
            r["status"] = "waiting"
        else:
            checks = [t for t in tasks if t["review"] and not t.get("replaced_by")
                      and self.find(t["deps"][0]).get("final")]
            if (checks and all(t.get("verdict") == "pass" for t in checks)
                    and all(t["status"] in ("done", "skipped") for t in tasks)
                    and len(self.state["inbox"]) < MAX_INBOX):
                # A CEO revision request goes back through the reviewer, then legal again.
                check = next((t for t in checks if t["agent"] != "legal"), checks[0])
                legal = next((self.artifact_for(t)["text"] for t in checks
                              if t["agent"] == "legal" and t is not check), None)
                final = self.find(check["deps"][0])
                self.inbox("acceptance", "验收最终稿", self.artifact_for(check)["text"],
                           final["id"], check=check["id"], **(dict(legal=legal) if legal else {}))
                r["status"] = "waiting"
            else:
                r["status"] = "failed"
                self.event("failed", "项目未通过验收，请检查任务与费用记录")
                self.keys.clear()
        self.save()
        return None

    def context(self, t, a):
        r = self.state["run"]
        related = [f'{x["title"]} v{x.get("version", 1)}: {x["text"]}'
                   for x in self.state["artifacts"] if x["task"] in t["deps"] and x["task"] != "plan"]
        memory = [m["text"][:180] for m in self.state["memory"]
                  if not self.find(m["task"]).get("replaced_by")][-5:]
        decisions = [dict(kind=i["kind"], title=i["title"], status=i["status"], comment=i.get("comment", ""),
                          by=i.get("by", "ceo"),
                          choice=i.get("instruction", "") if i["status"] == "approved" else "")
                     for i in self.state["inbox"] if i["status"] in ("approved", "rejected") and not i.get("superseded")]
        data = dict(goal=self.state["run"]["goal"], task=t["title"], instruction=t["instruction"],
                    staffing=r.get("staffing", "auto"), budget_usd=r["budget"]/1_000_000,
                    available_usd=(r["budget"]-r["spent"]-r["held"])/1_000_000,
                    task_limits_usd={k: reserve_for(self.tier(a, k))/1_000_000 for k in ("standard", "senior")},
                    criteria=self.find("deliver")["instruction"] if self.find("deliver") else "",
                    task_id=t["id"], final=t.get("final", False), feedback=t.get("feedback", ""),
                    role=a["name"], department=a["department"], review=t["review"],
                    dependencies=related, memory=memory, prior_decisions=decisions,
                    teammates=[dict(id=x["id"], name=x["name"], department=x["department"])
                               for x in self.state["agents"]
                               if x["status"] != "removed" and not x.get("office")][:15])
        if t["id"] == "plan" and r.get("team_size"):
            data.update(team_size=r["team_size"], worker_count=r["team_size"] - 2)
        if t.get("consultation"):
            data["consultation"] = t["consultation"]
        return json.dumps(data, ensure_ascii=False)

    def tick(self):
        with self.cv:
            work = self.prepare()
        if not work:
            return False
        return self.execute(work)

    def execute(self, work):
        t, a, tier, entry, context, provider = work
        uncertain = False
        try:
            value, i, o = provider(tier, INSTRUCTIONS + "\n" + (PLAN if t["id"] == "plan" else WORK),
                                   context)
            usage_count(i)
            usage_count(o)
        except NoGeneration:
            value, i, o = None, 0, 0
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
                    r.update(status="paused", halted=True, stopping=True)
                    t["status"] = "failed"
                    self.keys.clear()
                    self.event("budget_conflict", "返回用量超出预留，已停止后续模型调用。", t)
                elif r.get("stopping"):
                    t["status"] = "cancelled"
                else:
                    try:
                        self.accept(t, value)
                    except (ValueError, TypeError, KeyError, AttributeError):
                        t.update(status="failed", retryable=True)
                        self.event("failed", "模型未返回可用结果，请检查密钥、模型权限或任务长度。", t)
            if r.get("stopping") and not any(job["status"] == "running" for job in self.state["tasks"]):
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
            r = self.state["run"]
            pool = r["connections"]
            count = r.get("team_size")
            check_text(json.dumps(value, ensure_ascii=False), self.keys.values())
            if count and isinstance(value.get("agents"), list) and len(value["agents"]) != count - 2:
                t.update(status="failed", retryable=True,
                         feedback=f"上次岗位数有误。只生成 {count-2} 个业务岗位，不含负责人和法务。"
                                  + t.get("feedback", "")[-800:])
                self.event("failed", f"分工人数不符。需要 {count-2} 个业务岗位，可让负责人重试。", t)
                return
            people, jobs = parse_plan(value, r.get("staffing", "auto"), pool[0],
                                      count - 2 if count else None)
            if self.planning():
                # The first account plans. Place workers, then legal, across the selected pool.
                for n, member in enumerate(people + [a for a in self.state["agents"] if a.get("office")], 1):
                    member.update(agent(member["id"], member["name"], member["department"],
                                        member["tier"], pool[n % len(pool)]))
            self.state["agents"].extend(people)
            self.state["tasks"].extend(jobs)
            self.artifact(t, "\n".join(j["title"] for j in jobs))
            roster = self.state["agents"]
            self.event("org_created", f"创建 {len(roster)} 人团队")
            if self.planning():
                def assignment(a):
                    duties = [j["title"] for j in jobs if j["agent"] == a["id"]]
                    return "、".join(duties) or ("终审与隐私检查" if a.get("office") else "组队与协调")
                lines = [a["name"] + (" (" + a["model"] + ")" if r["mode"] == "live" else "")
                         + "  " + assignment(a) for a in roster]
                self.inbox("team", f"这 {len(roster)} 人这样分工，可以吗？",
                           "\n".join(lines), "plan")
            elif self.office():
                self.assign_models()
                self.budget_check()
        else:
            content = label(value["artifact"], 18000)
            verdict = value.get("verdict")
            if t["review"] and verdict not in ("pass", "rework", *(["escalate"] * (t["agent"] == "legal"))):
                raise ValueError("无效审核结论")
            if t.get("final") and not t.get("supersedes") and len(self.state["tasks"]) >= MAX_TASKS:
                t["status"] = "failed"
                self.event("review_failed", "任务上限不足以安排最终审核", t)
                return
            self.artifact(t, content)
            if t.get("consultation"):
                previous = self.find(t["deps"][-1])
                self.event(t["consultation"], self.artifact_for(t)["text"][:400], t,
                           to_agent=previous["agent"] if t["consultation"] == "reply" else None)
            if value.get("memory"):
                try:
                    note = label(value["memory"], 800)
                    check_text(note, self.keys.values())
                    self.state["memory"].append(dict(task=t["id"], text=note))
                    if not t.get("consultation"):
                        self.event("report", note, t)
                except ValueError:
                    self.event("note_ignored", "忽略无效项目笔记", t)
            if t["review"]:
                t["verdict"] = verdict
                original = self.find(t["deps"][0])
                if verdict == "rework":
                    self.rework(t, content)
                    if t["status"] == "failed":
                        return
                elif verdict == "escalate":
                    self.inbox("legal", "法务提请 CEO 决定", content, original["id"], check=t["id"])
                elif original.get("final") and self.office() and t["agent"] != "legal":
                    self.legal_review(original, t["revision"])
                else:
                    self.approve_artifact(original, t)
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
            elif value.get("action") and not t.get("consultation"):
                proposal = value["action"]
                # A proposal linked to a reviewed draft is only shown after it passes.
                if (isinstance(proposal, dict) and proposal.get("kind") in ("publish", "external_spend")
                        and any(j["review"] and j["deps"][0] == t["id"] for j in self.state["tasks"])):
                    t["proposal"] = proposal
                else:
                    self.propose(t, proposal)
        t["status"] = "done"
        self.event("finished_task", t["title"], t)

    def approve_artifact(self, original, review):
        """Only the last review releases a proposal, including after CEO risk acceptance."""
        self.artifact_for(original).update(review_status="approved", approved_by=review["agent"])
        proposal = original.get("proposal")
        if proposal and not any(i["source"] == original["id"] and i["kind"] == proposal.get("kind")
                                for i in self.state["inbox"]):
            self.propose(original, proposal)

    def propose(self, t, proposal):
        try:
            check_text(json.dumps(proposal, ensure_ascii=False), self.keys.values())
            self.action(t, proposal)
        except (ValueError, TypeError, KeyError):
            self.event("proposal_ignored", "忽略无效任务或审批提议，保留产物。", t)

    def artifact(self, t, content):
        for key in self.keys.values():
            if key:
                content = content.replace(key, "[已删除密钥]")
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
                                 self.state["run"]["status"] == "running" and self.ready())
                work = self.prepare()
                if not work:
                    # No eligible desk. Wait atomically for a decision or a completed call.
                    if self.state["run"]["status"] == "running":
                        self.cv.wait()
                    continue
            threading.Thread(target=self.execute, args=(work,), daemon=True).start()
