**TASK 41 and 42**

# User Stories

## User Story 1

- As a **water supply planner**, I want to view and filter available water sources, their capacity, treatment costs, and water quality parameters, so that I understand which sources are reliable before building a supply scenario.

Acceptance Criteria:

- Navigating to /sources displays a list of water sources with type, availability status, model-readiness badge, cost, quality summary.

## User Story 2

- As a **water supply planner**, I want to create or edit a scenario by selecting active water sources, treatment plants, daily suburb demand targets, and water-quality profiles, and validate those inputs, so that I can test "what-if" operational conditions without submitting incomplete or invalid configurations.

Acceptance Criteria:

- Users can create a new scenario or edit an existing scenario

## User Story 3

- As a **water supply planner**, I want to trigger an optimisation run from a scenario and watch its progress update automatically until it finishes, so that I know whether the solver is queued, actively computing, or finished.

Acceptance Criteria:

- Users can start a standard run (or a forced re-run) from a ready scenario page and receive a unique runId.

- Automatic polling stops cleanly as soon as the run reaches a terminal status (milp_completed or failed).

## User Story 4

- As an **operations manager (decision maker)**, I want to view a high-level dashboard of recent optimisation runs, total daily operating costs, and a plain-English executive summary without needing to understand mathematical solver variables, so that I can quickly compare cost trade-offs and justify budget decisions.

Acceptance Criteria:

- Navigating to dashboard shows a summary list of runs with status badges, total cost, and timestamps.

- Opening the previous runs page displays a concise overview card and key metrics strip (total cost, demand met, quality status) in plain language.

## User Story 5

- As a **system administrator**, I want to manage water source records, check system health/diagnostics when a run fails, and enforce role-based access (Admin, Analyst, Viewer), do that only authorised staff can modify reference data

Acceptance Criteria:

- Authorised admins are allowed to update source availability and capacity while keeping /sources read-only for general viewers.

**The following is a prototype of the front end using the above user stories. From running the frontend locally, all of these functionalities exist.**

![Prototype wireframe for User Story 1: Water Source Profiles page with a filterable and sortable table](images/prototype-1.png)

![Prototype wireframe for User Stories 2 and 3: Edit Optimisation Scenarios form with source and treatment plant checkboxes, daily suburb demand inputs and a Run button](images/prototype-2.png)

![Prototype wireframe for User Story 4: Dashboard with an executive summary, Lowest Daily Cost and Demand Fulfilment cards, and recently run scenarios](images/prototype-3.png)

![Prototype wireframe for User Story 5: Water Source Profiles page viewed as SysAdmin, with a Manage Source Date button](images/prototype-4.png)
