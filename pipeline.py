"""A bounded DAG runner with an explicit, provider-neutral model boundary."""
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Callable, Mapping


@dataclass(frozen=True)
class Role:
    name: str
    model: str
    salary: int  # Maximum total tokens per job, including input.


@dataclass(frozen=True)
class Job:
    id: str
    role: str
    instruction: str
    after: tuple[str, ...] = ()


@dataclass(frozen=True)
class Output:
    text: str
    tokens: int


def run(
    roles: Mapping[str, Role], jobs: list[Job],
    provider: Callable[[Role, Job, Mapping[str, str]], Output],
    *, token_budget: int, workers: int = 6,
) -> dict:
    """The provider MUST enforce role.salary before issuing a model call.

    Budget is reserved before work starts and settled on success; errors keep
    the full reservation because model spend may already have occurred.
    One job per role runs at a time. No automatic retries or external actions.
    """
    if (type(token_budget) is not int or token_budget < 0 or
            type(workers) is not int or not 1 <= workers <= 100):
        raise ValueError("Invalid budget or worker limit")
    if len(roles) > 100 or any(type(r.salary) is not int or r.salary < 1 for r in roles.values()):
        raise ValueError("Expected up to 100 roles, each with a positive integer salary")
    by_id = {j.id: j for j in jobs}
    if len(by_id) != len(jobs) or any(
        j.role not in roles or any(p not in by_id for p in j.after) for j in jobs
    ):
        raise ValueError("Duplicate job, unknown dependency or unknown role")
    # Validate the complete graph before running any potentially billable work.
    verified = set()
    while len(verified) < len(jobs):
        ready = {j.id for j in ready_jobs(jobs, verified) if j.id not in verified}
        if not ready:
            raise ValueError("Cycle in job dependencies")
        verified.update(ready)

    pending, active, occupied, reports = dict(by_id), {}, set(), {}
    spent = reserved = 0
    enforced = True
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while pending or active:
            for id, job in list(pending.items()):
                if not all(p in reports for p in job.after):
                    continue
                if any(reports[p]["status"] != "done" for p in job.after):
                    reports[id] = {"status": "dependency_failed"}
                elif not enforced:
                    reports[id] = {"status": "provider_contract_violation"}
                elif job.role in occupied or len(active) == workers:
                    continue
                else:
                    role = roles[job.role]
                    if role.salary > token_budget - spent - reserved:
                        if active:
                            continue
                        reports[id] = {"status": "budget_blocked"}
                    else:
                        reserved += role.salary
                        occupied.add(job.role)
                        dependencies = {p: reports[p]["text"] for p in job.after}
                        active[pool.submit(provider, role, job, dependencies)] = (job, role)
                del pending[id]
            if active:
                done, _ = wait(active, return_when=FIRST_COMPLETED)
                for future in done:
                    job, role = active.pop(future)
                    occupied.remove(job.role)
                    reserved -= role.salary
                    try:
                        output = future.result()
                        if not isinstance(output, Output) or type(output.tokens) is not int or output.tokens < 0:
                            raise ValueError("Invalid provider usage")
                    except Exception:
                        spent += role.salary
                        reports[job.id] = {"status": "failed", "tokens_held": role.salary}
                    else:
                        spent += output.tokens
                        if output.tokens > role.salary:
                            enforced = False
                            reports[job.id] = {"status": "provider_contract_violation", "tokens": output.tokens}
                        else:
                            reports[job.id] = {"status": "done", "text": output.text, "tokens": output.tokens}
    return {"jobs": reports, "tokens_used_or_held": spent, "budget": token_budget}


def ready_jobs(jobs: list[Job], finished: set[str]) -> list[Job]:
    """Shared dependency predicate for static jobs and durable orchestration."""
    return [job for job in jobs if set(job.after) <= finished]
