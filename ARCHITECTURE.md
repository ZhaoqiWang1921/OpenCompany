# OpenCompany

The primary app is the local CEO workspace. See [the runtime guide](LIVE_RUNTIME.md)
for its planner, approvals, SQLite storage, versioned deliverables and recovery.
The standalone scheduler and the historical demo below are separate from that app.

## Standalone scheduler and legacy demo

- The PokémonGPT launch story is a local playable demo. Its simulated departments
  are not 100 simultaneous model calls. The optional API bridge can generate the
  hired PM's first deliverable if the operator supplies their own key.
- `pipeline.py` is a reusable bounded scheduler. It validates a dependency graph
  before dispatch, reserves a role's token budget before each job, and hands
  successful outputs to downstream jobs. It allows up to 100 configured roles,
  limits concurrency, and does not retry automatically after a provider error.

A caller hands the scheduler a provider function. The provider must handle token
accounting and enforce the per-job cap before calling its model; the scheduler
cannot enforce provider-side spend on its own. Amounts shown in the demo are
illustrative, not compensation or a provider quote.

```python
from pipeline import Job, Output, Role, run

roles = {
    "pm": Role("Product manager", "mock", 200),
    "qa": Role("QA lead", "mock", 200),
}
jobs = [
    Job("criteria", "pm", "Write acceptance criteria"),
    Job("review", "qa", "Review the criteria", ("criteria",)),
]

def mock(role, job, upstream):
    return Output(f"{role.name}: {job.instruction}; got {list(upstream)}", 15)

print(run(roles, jobs, mock, token_budget=400, workers=2))
```

No production capability is implied by this prototype. It does not persist
sessions across process restarts, carry production department secrets, send
external communications, or modify the existing PokémonGPT repositories.


## The office map

- `office-rooms.js` describes each room (label, staff, furnishing, and optional task binding). A new room should usually be a definition rather than a new component.
- `office.js` draws the map and its side inspector from those definitions. UI styling stays in `office.css`.
- `company-flow.js` owns the release state, allowed actions and approvals for both the flat release board and the map. The map calls that engine rather than duplicating permissions.
- `hire.html` is the separate staffing scene, with its optional API bridge. It passes only the demo staffing outcome (99 or 100), not credentials, models, run history, or salary. Refreshing restarts the offline review. The separate Python scheduler is not wired to this map yet.
