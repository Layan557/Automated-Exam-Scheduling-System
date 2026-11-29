# Formal Constraint Specification

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project  
**Document Status:** Version 1.0 (Week 2 Foundation)  

---

## 1. Overview & Mathematical Modeling Paradigm

The examination timetabling problem is modeled as a discrete **Constraint Satisfaction and Optimization Problem (CSOP)**.
The scheduling engine assigns each examination $e \in \mathcal{E}$ to a designated:
- Time Slot (Period) $t \in \mathcal{T}$
- Examination Room $r \in \mathcal{R}$
- Proctor / Invigilator $p \in \mathcal{P}$

### Decision Variables in Google OR-Tools CP-SAT
To implement clean, decoupled solver logic, we define the primary decision variables:
1. **$X_{e,t,r} \in \{0, 1\}$:** Binary indicator variable equal to $1$ if examination $e$ is scheduled in time slot $t$ and room $r$, and $0$ otherwise.
2. **$Y_{e,p} \in \{0, 1\}$:** Binary indicator variable equal to $1$ if proctor $p$ is assigned to supervise examination $e$, and $0$ otherwise.
3. **$\text{Slot}_e \in \{0, \dots, |\mathcal{T}|-1\}$:** Integer variable representing the time slot index of examination $e$.
4. **$\text{Room}_e \in \{0, \dots, |\mathcal{R}|-1\}$:** Integer variable representing the room index of examination $e$.
5. **$\text{Proctor}_e \in \{0, \dots, |\mathcal{P}|-1\}$:** Integer variable representing the proctor index assigned to examination $e$.

---

## 2. Hard Constraints (HC) — Inviolable Feasibility Rules

Hard constraints represent strict operational, physical, and academic mandates. A schedule is considered **strictly infeasible** if any hard constraint is breached.

```mermaid
graph TD
    subgraph Operational & Physical Feasibility
        HC1[HC1: Room Exclusivity]
        HC4[HC4: Room Capacity]
        HC5[HC5: Period Duration]
        HC8[HC8: Room Availability]
    end

    subgraph Academic & Student Non-Overlap
        HC3[HC3: Academic Level Non-Overlap]
        HC9[HC9: Student Clash-Free]
        HC7[HC7: Period Eligibility]
    end

    subgraph Proctoring & Supervision
        HC2[HC2: Proctor Non-Overlap]
        HC6[HC6: Proctor Availability]
    end

    subgraph Benchmark Institutional
        BC1[EXAM_COINCIDENCE]
        BC2[EXCLUSION]
        BC3[AFTER]
        BC4[ROOM_EXCLUSIVE]
    end
```

---

### HC1. Room Exclusivity (No Room Double-Booking)
- **Description:** A physical examination room cannot host more than one examination during the same time slot.
- **Input Entities:** `Room` $r$, `TimeSlot` $t$, `Course`/`Exam` $e_1, e_2$.
- **Source:** Project Requirement & Physical Reality.
- **Logical Condition:**
  $$\forall r \in \mathcal{R}, \; \forall t \in \mathcal{T}: \quad \sum_{e \in \mathcal{E}} X_{e,t,r} \le 1$$
- **Planned CP-SAT Formulation:**
  For each $r$ and $t$, enforce `model.Add(sum(x[e, t, r] for e in E) <= 1)`.

---

### HC2. Proctor Exclusivity (No Proctor Double-Booking)
- **Description:** A faculty proctor cannot supervise more than one examination during the same time slot.
- **Input Entities:** `Proctor` $p$, `TimeSlot` $t$, `Course`/`Exam` $e_1, e_2$.
- **Source:** Project Requirement & Faculty Scheduling Rules.
- **Logical Condition:**
  $$\forall p \in \mathcal{P}, \; \forall t \in \mathcal{T}: \quad \sum_{e \in \mathcal{E}} (X_{e,t,*} \cdot Y_{e,p}) \le 1$$
- **Planned CP-SAT Formulation:**
  Create an assignment indicator $Z_{e,t,p} \in \{0, 1\}$ channelled via `model.AddMultiplicationEquality` or slot-proctor interval constraints:
  $$\forall p \in \mathcal{P}, \; \forall t \in \mathcal{T}: \quad \sum_{e \in \mathcal{E}} Z_{e,t,p} \le 1$$

---

### HC3. Academic Level Isolation (Cohort Non-Collision)
- **Description:** Courses that belong to the same academic level (year/semester cohort) must not be scheduled in the same time slot, guaranteeing students in that cohort can attend all curriculum exams without conflict.
- **Input Entities:** `AcademicLevel` $L$, `Course`/`Exam` $e_1, e_2$ where $\text{Level}(e_1) = \text{Level}(e_2) = L$.
- **Source:** University of Hail Academic Regulation.
- **Logical Condition:**
  $$\forall L \in \mathcal{L}, \; \forall t \in \mathcal{T}: \quad \sum_{e \in \mathcal{E} : \text{Level}(e) = L} \left( \sum_{r \in \mathcal{R}} X_{e,t,r} \right) \le 1$$
- **Planned CP-SAT Formulation:**
  For each academic level $L$ and period $t$, constrain the sum of period assignment booleans:
  `model.Add(sum(is_in_slot[e, t] for e in E_L) <= 1)`

---

### HC4. Room Seating Capacity
- **Description:** An examination can only be assigned to a room whose physical seating capacity is greater than or equal to the number of enrolled students taking that examination.
- **Input Entities:** `Course`/`Exam` $e$ ($\text{students}(e)$), `Room` $r$ ($\text{capacity}(r)$).
- **Source:** Project Requirement & Physical Health/Safety Bounds.
- **Logical Condition:**
  $$\forall e \in \mathcal{E}, \; \forall r \in \mathcal{R}: \quad \left( \sum_{t \in \mathcal{T}} X_{e,t,r} = 1 \right) \implies \text{capacity}(r) \ge \text{students}(e)$$
- **Planned CP-SAT Formulation:**
  **Pre-Filtering Domain Reduction:** Statically forbid variable instantiations where $\text{capacity}(r) < \text{students}(e)$ by omitting $X_{e,t,r}$ from the model or enforcing `model.Add(x[e, t, r] == 0)`.

---

### HC5. Period Duration Compatibility
- **Description:** An examination must fit entirely within the operating duration of its assigned period/time slot.
- **Input Entities:** `Course`/`Exam` $e$ ($\text{duration}(e)$), `TimeSlot` $t$ ($\text{duration}(t)$).
- **Source:** Project Requirement & Timetabling Integrity.
- **Logical Condition:**
  $$\forall e \in \mathcal{E}, \; \forall t \in \mathcal{T}: \quad \left( \sum_{r \in \mathcal{R}} X_{e,t,r} = 1 \right) \implies \text{duration}(e) \le \text{duration}(t)$$
- **Planned CP-SAT Formulation:**
  **Pre-Filtering Domain Reduction:** Statically forbid $X_{e,t,r}$ for any period $t$ where $\text{duration}(t) < \text{duration}(e)$.

---

### HC6. Proctor Availability Compliance
- **Description:** A faculty proctor can only be assigned to an examination if they have declared availability for that examination's assigned time slot.
- **Input Entities:** `Proctor` $p$, `TimeSlot` $t$, `ProctorAvailability` ($\text{available}(p, t)$).
- **Source:** Project Requirement & Faculty Scheduling Contracts.
- **Logical Condition:**
  $$\forall e \in \mathcal{E}, \; \forall p \in \mathcal{P}, \; \forall t \in \mathcal{T}: \quad (X_{e,t,*} = 1 \land Y_{e,p} = 1) \implies \text{available}(p, t) = 1$$
- **Planned CP-SAT Formulation:**
  If $\text{available}(p, t) == 0$, forbid simultaneous assignment:
  `model.Add(is_in_slot[e, t] + Y[e, p] <= 1)` for all unavailable $(p, t)$.

---

### HC7. Valid Period Assignment & Institutional Ordering
- **Description:** An examination may only be assigned to periods that satisfy institutional precedence and time constraints (e.g., benchmark `AFTER` constraints).
- **Input Entities:** `Course`/`Exam` $e_a, e_b$, `TimeSlot` $t$.
- **Source:** ITC 2007 Benchmark Specification.
- **Logical Condition:**
  $$(e_a, \text{AFTER}, e_b) \implies \text{Slot}_{e_a} > \text{Slot}_{e_b}$$
- **Planned CP-SAT Formulation:**
  `model.Add(slot_var[e_a] > slot_var[e_b])`

---

### HC8. Room Availability & Exclusivity
- **Description:** A room may only be utilized if active, and if an exam is flagged as `ROOM_EXCLUSIVE`, it must be the only exam in that room during that period.
- **Input Entities:** `Course`/`Exam` $e$, `Room` $r$, `TimeSlot` $t$.
- **Source:** ITC 2007 Benchmark Specification.
- **Logical Condition:**
  $$(e, \text{ROOM\_EXCLUSIVE}) \land X_{e,t,r} = 1 \implies \sum_{e' \ne e} X_{e',t,r} = 0$$
- **Planned CP-SAT Formulation:**
  `model.Add(sum(x[e_prime, t, r] for e_prime in E if e_prime != e) == 0).OnlyEnforceIf(x[e, t, r])`

---

### HC9. Student Clash-Free Scheduling (Enrollment Non-Overlap)
- **Description:** No student can be scheduled to take more than one examination in the exact same time slot.
- **Input Entities:** `Student` $s$, `Enrollment` bridge pairs $(s, e_1), (s, e_2)$.
- **Source:** Core University Timetabling Mandate & ITC 2007.
- **Logical Condition:**
  $$\forall s \in \mathcal{S}, \; \forall t \in \mathcal{T}: \quad \sum_{e \in \mathcal{E} : s \in \text{Students}(e)} \left( \sum_{r \in \mathcal{R}} X_{e,t,r} \right) \le 1$$
- **Planned CP-SAT Formulation:**
  Construct the student conflict graph $\mathcal{G} = (\mathcal{E}, \mathcal{E}_{\text{clash}})$ where $(e_1, e_2) \in \mathcal{E}_{\text{clash}}$ if $\text{Students}(e_1) \cap \text{Students}(e_2) \ne \emptyset$.
  For all $(e_1, e_2) \in \mathcal{E}_{\text{clash}}$:
  `model.Add(slot_var[e_1] != slot_var[e_2])`

---

### HC10. Benchmark Institutional Constraints Summary
1. **`EXAM_COINCIDENCE` ($e_a, e_b$):** Exams must be assigned to the exact same period:
   `model.Add(slot_var[e_a] == slot_var[e_b])`
2. **`EXCLUSION` ($e_a, e_b$):** Exams cannot be assigned to the same period:
   `model.Add(slot_var[e_a] != slot_var[e_b])`
3. **`AFTER` ($e_a, e_b$):** Exam $e_a$ must occur in a later period than $e_b$:
   `model.Add(slot_var[e_a] > slot_var[e_b])`
4. **`ROOM_EXCLUSIVE` ($e$):** Exam $e$ must have exclusive room occupancy.

---

## 3. Soft Constraints (SC) — Optimization Objectives

Soft constraints are evaluated in the objective function to maximize schedule quality.

## 3. Soft Constraints (SC) — Optimization Objectives (Week 8)

Soft constraints define timetable quality and human preferences. They guide the solver to select the most desirable schedule among all feasible options.

> [!CAUTION]
> **Cardinal Invariant:** Soft constraint penalties must never relax, compromise, or override any hard constraint.
> Priority hierarchy:
> 1. Feasibility (hard constraints strictly satisfied)
> 2. Hard-constraint correctness (0 violations via independent validation)
> 3. Optimization quality (minimizing total soft penalty)

### SC1. Exam Distribution Across Days
- **Objective:** Avoid clustering examinations onto a small number of days where a more even spread across available examination days is possible.
- **Why it Matters:** Allows academic departments and facilities to operate with balanced daily traffic and prevents compressed revision cycles.
- **Mathematical Formulation:**
  - Let $\mathcal{D}$ be the set of distinct calendar dates with available periods, and $N_{\text{days}} = |\mathcal{D}|$.
  - Target average daily exams: $\mu_{\text{day}} = \lfloor |\mathcal{E}| / N_{\text{days}} \rfloor$.
  - For each date $d \in \mathcal{D}$, let $C_d = \sum_{e \in \mathcal{E}} \sum_{t \in \mathcal{T}_d} \sum_{r, p} X_{e,t,r,p}$ be the actual scheduled exams on day $d$.
  - Day deviation penalty:
    $$\text{Penalty}_{\text{day}} = \sum_{d \in \mathcal{D}} |C_d - \mu_{\text{day}}|$$
- **Integer CP-SAT Formulation:**
  Channeled via exact absolute equality:
  `diff_d == C_d - target`
  `model.AddAbsEquality(dev_d, diff_d)`
  `term = W_day * sum(dev_d for d in D)`

---

### SC2. Seating Capacity Utilization Efficiency
- **Objective:** Minimize wasted physical seating capacity by scheduling cohorts into rooms that match their enrollment size as closely as possible.
- **Why it Matters:** Prevents booking large 250-seat auditoriums for 15-student exams, conserving facility operational costs and keeping major venues open for large cohorts.
- **Mathematical Formulation:**
  For each examination assignment:
  $$\text{Slack}(e, r) = \max(0, \text{capacity}(r) - \text{student\_count}(e))$$
  $$\text{Penalty}_{\text{utilization}} = \sum_{e \in \mathcal{E}} \sum_{t \in \mathcal{T}} \sum_{r \in \mathcal{R}} \sum_{p \in \mathcal{P}} X_{e,t,r,p} \cdot (\text{capacity}(r) - \text{student\_count}(e))$$
- **Integer CP-SAT Formulation:**
  Direct linear objective coefficient $W_{\text{util}} \cdot (\text{capacity}(r) - \text{students}(e))$ on candidate assignment booleans.

---

### SC3. Balanced Proctor Workload Distribution
- **Objective:** Distribute exam supervision duties equitably among all active faculty proctors.
- **Why it Matters:** Prevents faculty burnout, eliminates perceived unfairness in duty assignment, and respects faculty workload equity.
- **Mathematical Formulation:**
  - Let $\mathcal{P}_{\text{active}}$ be the set of active proctors, $N_{\text{proctors}} = |\mathcal{P}_{\text{active}}|$.
  - Target supervision duty: $\mu_{\text{proctor}} = \lfloor |\mathcal{E}| / N_{\text{proctors}} \rfloor$.
  - Assigned duty count: $D_p = \sum_{e \in \mathcal{E}} \sum_{t, r} X_{e,t,r,p}$.
  - Proctor workload penalty:
    $$\text{Penalty}_{\text{proctor}} = \sum_{p \in \mathcal{P}_{\text{active}}} |D_p - \mu_{\text{proctor}}|$$
- **Integer CP-SAT Formulation:**
  Channeled via exact absolute equality:
  `diff_p == D_p - target`
  `model.AddAbsEquality(pdev_p, diff_p)`
  `term = W_proctor * sum(pdev_p for p in P_active)`

---

### SC4. Student Consecutive Exam Reduction
- **Objective:** Minimize situations where the same student has examinations in immediately consecutive time slots on the exact same calendar day.
- **Why it Matters:** Alleviates severe cognitive fatigue, stress, and schedule crowding for students enrolled in concurrent curriculum subjects.
- **Definition of Adjacency:** Two time slots $t_1, t_2$ are consecutive if and only if $\text{Date}(t_1) = \text{Date}(t_2)$ and they are chronologically adjacent based on start time. Different calendar days or non-adjacent periods do not incur consecutive penalties.
- **Mathematical Formulation:**
  For every pair of conflicting exams $(e_1, e_2)$ with shared enrollment $S(e_1, e_2) > 0$:
  $$\text{Penalty}_{\text{consec}} = \sum_{(e_1, e_2) \in \text{Conflicts}} S(e_1, e_2) \cdot \mathbb{I}(\text{Consecutive}(e_1, e_2))$$
- **Integer CP-SAT Formulation:**
  Exact boolean AND channeling:
  `model.Add(b <= y1)`
  `model.Add(b <= y2)`
  `model.Add(b >= y1 + y2 - 1)`
  `term = W_consec * sum(S(e1, e2) * (b1 + b2))`

---

### SC5. Benchmark Period Inconvenience Penalties
- **Objective:** Respect institutional preferences regarding time slots by penalizing assignments to undesirable periods (e.g., late evening slots or weekend slots).
- **Source:** Preserved directly from benchmark source definitions (`TimeSlotDTO.penalty`).
- **Mathematical Formulation:**
  $$\text{Penalty}_{\text{period}} = \sum_{e \in \mathcal{E}} \sum_{t \in \mathcal{T}} \sum_{r, p} X_{e,t,r,p} \cdot \text{penalty}(t)$$

---

### SC6. Benchmark Room Usage Penalties
- **Objective:** Respect institutional venue preferences by penalizing utilization of secondary, expensive, or off-campus overflow facilities.
- **Source:** Preserved directly from benchmark source definitions (`RoomDTO.penalty`).
- **Mathematical Formulation:**
  $$\text{Penalty}_{\text{room}} = \sum_{e \in \mathcal{E}} \sum_{t \in \mathcal{T}} \sum_{r \in \mathcal{R}} \sum_{p \in \mathcal{P}} X_{e,t,r,p} \cdot \text{penalty}(r)$$

---

## 4. Multi-Criteria Objective Aggregation

The scheduling engine combines all soft constraint criteria into a single composite integer minimization objective:

$$\text{Minimize} \quad \mathcal{Z} = W_1 \cdot \text{SC1} + W_2 \cdot \text{SC2} + W_3 \cdot \text{SC3} + W_4 \cdot \text{SC4} + W_5 \cdot \text{SC5} + W_6 \cdot \text{SC6}$$

### Centralized Weight Configuration (`SoftConstraintWeights`)

| Constraint | Weight Parameter | Default Value | Rationale |
| :--- | :--- | :--- | :--- |
| **SC1 Day Distribution** | `day_distribution` | `1` | Smooth session load across calendar days |
| **SC2 Room Utilization** | `room_utilization` | `1` | Minimize unused seat slack linearly |
| **SC3 Proctor Balance** | `proctor_balance` | `2` | Prioritize faculty workload fairness |
| **SC4 Student Consecutive** | `student_consecutive` | `5` | Highest non-hard priority to protect student well-being |
| **SC5 Period Penalty** | `period_penalty` | `1` | Respect institutional period preferences |
| **SC6 Room Penalty** | `room_penalty` | `1` | Respect institutional venue preferences |

*Note: Default weights are project configuration baselines established for the university environment; they can be customized via `SolverConfig` without altering solver logic.*

---

## 5. Constraint Classification Matrix

| Code | Constraint Name | Category | Mathematical Type | Implementation Strategy |
| :--- | :--- | :--- | :--- | :--- |
| **HC1** | Room Exclusivity | Hard | Exact Unique Cover | `sum(candidates(t, r)) <= 1` |
| **HC2** | Proctor Exclusivity | Hard | Non-Overlap Matching | `sum(candidates(t, p)) <= 1` |
| **HC3** | Academic Level Isolation | Hard | Clique Disjointness | `sum(candidates(e in Level_L, t)) <= 1` |
| **HC4** | Room Capacity | Hard | Domain Bound | Pre-filter invalid $(e, r)$ pairs |
| **HC5** | Period Duration | Hard | Domain Bound | Pre-filter invalid $(e, t)$ pairs |
| **HC6** | Proctor Availability | Hard | Domain Bound | Pre-filter unavailable $(p, t)$ pairs |
| **HC7** | Valid Period Assignment | Hard | Precedence / AFTER | `slot_var[a] > slot_var[b]` |
| **HC8** | Room Availability | Hard | Domain Bound | Domain restriction / `ROOM_EXCLUSIVE` |
| **HC9** | Student Clash-Free | Hard | Graph Coloring Edge | `slot_var[e1] != slot_var[e2]` for conflicting pairs |
| **SC1** | Exam Day Spread | Soft | L1 Distance Minimization | `AddAbsEquality(dev, daily_cnt - target)` |
| **SC2** | Room Capacity Efficiency | Soft | Slack Minimization | Minimize $\sum (\text{cap} - \text{size})$ |
| **SC3** | Balanced Proctor Workload | Soft | L1 Distance Minimization | `AddAbsEquality(pdev, duties - target)` |
| **SC4** | Avoid Consecutive Exams | Soft | Adjacency Penalty | Exact boolean AND channeling on adjacent slots |
| **SC5** | Period Penalties | Soft | Weighted Sum | Direct slot penalty coefficients |
| **SC6** | Room Penalties | Soft | Weighted Sum | Direct room penalty coefficients |

