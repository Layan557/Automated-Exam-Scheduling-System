# Core Constraint-Based Scheduling Model & Solver Architecture

**Project:** Automated Exam Scheduling System Using Constraint-Based Algorithm  
**Institution:** University of Hail — College of Computer Science and Software Engineering  
**Academic Year:** Graduation Project (Week 6 Implementation)  
**Status:** Core Mathematical Formulation & Solver Engine Established  

---

## 1. Executive Summary & Week 6 Objectives

Week 6 establishes the core mathematical optimization model and constraint programming architecture for the Automated Exam Scheduling System using **Google OR-Tools CP-SAT**.

Building upon the relational persistence layer (Week 4) and scheduling data compilation service (Week 5), this week delivers the mathematical engine that assigns each course examination to:
1. Exactly one examination period / time slot ($t \in \mathcal{T}$).
2. Exactly one examination room / hall ($r \in \mathcal{R}$).
3. Exactly one qualified faculty proctor / invigilator ($p \in \mathcal{P}$).

In strict adherence to the project roadmap, Week 6 focuses on the **architectural foundation, decision variables, domain precomputation, basic assignment guarantees, solution extraction, and structural validation**. Multi-entity hard constraint elimination (HC1–HC9) will be incorporated in Week 7, and soft constraint optimization (SC1–SC6) in Week 8.

---

## 2. Solver Architecture & Package Organization

The solver package in `app/scheduling/` is designed as a decoupled, pure in-memory module. It accepts an immutable snapshot of `SchedulingProblemData` and returns a pure `SchedulingResult` DTO. It does not query MySQL, read disk files, or access Streamlit UI state during model construction or search.

### Component Layout (`app/scheduling/`)

```text
app/scheduling/
├── __init__.py               # Public API exports for the scheduling engine
├── config.py                 # SolverConfig hyperparameter encapsulation
├── problem_instance.py       # Pure in-memory DTO snapshots (SchedulingProblemData, ExamDTO, etc.)
├── variables.py              # CandidateAssignment, ExamDomain, SchedulingVariables registry
├── model_builder.py          # SchedulingModelBuilder & CP-SAT variable/constraint generation
├── solver.py                 # SchedulingSolver & ScheduleSolverSkeleton (legacy bridge)
├── result.py                 # SchedulingResult, ExamAssignment, SolverStatistics, SolverStatus
├── solution_extractor.py     # SolutionExtractor for variable binding translation
└── validators.py             # StructuralSolutionValidator & validate_solution foundation
```

### End-to-End Solver Execution Flow

```mermaid
flowchart TD
    A[SchedulingProblemData Snapshot] --> B[SchedulingSolver.solve]
    B --> C[SolverConfig Parameters]
    C --> D[SchedulingModelBuilder]
    
    subgraph Model Construction & Domain Reduction
        D --> E[Precompute Domains: DF-DUR, DF-CAP, DF-PROC]
        E --> F[Generate CandidateAssignment Tuples]
        F --> G[Instantiate CP-SAT CpModel]
        G --> H[Create Candidate Booleans: x_e_t_r_p]
        H --> I[Channel Integer Variables: slot_e, room_e]
        I --> J[Enforce Fundamental Assignment: sum x == 1]
    end
    
    J --> K[cp_model.CpSolver.Solve]
    K --> L{Solver Status}
    
    L -->|OPTIMAL or FEASIBLE| M[SolutionExtractor.extract]
    L -->|INFEASIBLE or UNKNOWN| N[Package Diagnostic Result]
    
    M --> O[StructuralSolutionValidator.validate]
    O --> P{Violations Found?}
    P -->|No Violations| Q[Package Valid SchedulingResult]
    P -->|Violations Found| R[Record Violations & Return Result]
    
    N --> S[Return SchedulingResult DTO]
    Q --> S
    R --> S
```

---

## 3. Decision Variable Design & Tradeoff Evaluation

Modeling examination timetabling requires assigning each exam $e$ to a tuple $(t, r, p)$. In constraint programming literature, three primary formulations exist. We evaluated all three systematically:

### 3.1 Evaluated Formulations

#### Approach A: Pure Integer Variables
- **Variables:**
  - $\text{Slot}_e \in \{0, \dots, |\mathcal{T}|-1\}$
  - $\text{Room}_e \in \{0, \dots, |\mathcal{R}|-1\}$
  - $\text{Proctor}_e \in \{0, \dots, |\mathcal{P}|-1\}$
- **Tradeoffs:**
  - *Pros:* Minimum variable count ($3 \cdot |\mathcal{E}|$ variables). Precedence constraints ($Slot_{e_a} > Slot_{e_b}$) and student conflict disjunctions ($Slot_{e_1} \ne Slot_{e_2}$) are simple linear inequalities.
  - *Cons:* Room double-booking exclusivity requires quadratic reified constraints: $(Slot_{e_1} == Slot_{e_2}) \implies (Room_{e_1} \ne Room_{e_2})$. Proctor availability depending on slot requires non-linear table constraints or complex element lookups.

#### Approach B: Pure 4-Dimensional Boolean Assignment Variables
- **Variables:**
  - $X_{e, t, r, p} \in \{0, 1\}$ for all $(e, t, r, p) \in \mathcal{E} \times \mathcal{T} \times \mathcal{R} \times \mathcal{P}$.
- **Tradeoffs:**
  - *Pros:* Completely linear constraint formulations. Room exclusivity is simply $\sum_{e, p} X_{e, t, r, p} \le 1$.
  - *Cons:* Uncontrolled Cartesian explosion if unpruned. For 600 exams, 36 periods, 50 rooms, and 50 proctors, unfiltered variable count reaches $600 \times 36 \times 50 \times 50 = 54,000,000$ variables, causing extreme memory overhead.

#### Approach C: Hybrid Direct Candidate Assignment with Channeled Integer Coordinates (Chosen)
- **Variables:**
  1. **Candidate Assignment Booleans:**
     $$x_{e, c} \in \{0, 1\} \quad \forall c \in \mathcal{C}_e$$
     where $\mathcal{C}_e$ is the strictly precomputed set of admissible candidate tuples $(t, r, p)$ satisfying slot duration, room capacity, and proctor availability.
  2. **Channeled Integer Variables:**
     $$\text{Slot}_e = \sum_{c \in \mathcal{C}_e} t(c) \cdot x_{e, c}$$
     $$\text{Room}_e = \sum_{c \in \mathcal{C}_e} r(c) \cdot x_{e, c}$$
- **Tradeoffs:**
  - *Pros:*
    - **Linear Exclusivity:** Room exclusivity $\sum_{c \in \mathcal{C}(t, r)} x_c \le 1$ and proctor exclusivity $\sum_{c \in \mathcal{C}(t, p)} x_c \le 1$ are 100% linear exact cover sums.
    - **Native Precedence & Clash Modeling:** Retains integer variables $\text{Slot}_e$, allowing Week 7 benchmark institutional precedence (`AFTER`: $\text{Slot}_{e_a} > \text{Slot}_{e_b}$) and student clash inequalities ($\text{Slot}_{e_1} \ne \text{Slot}_{e_2}$) to be posted directly without boolean expansion.
    - **Manageable Variable Count:** Eliminates 95%+ of infeasible tuples before variable creation, yielding tens of thousands of active booleans rather than tens of millions.
    - **Defense Explainability:** High academic clarity. Can be presented during project viva as a **Direct Assignment Formulation** with channeled coordinate projections.

### 3.2 Formulation Comparison Matrix

| Evaluation Dimension | Approach A (Integer Only) | Approach B (Unfiltered 4D Booleans) | Approach C: Chosen Hybrid (Candidate Booleans + Coordinates) |
| :--- | :--- | :--- | :--- |
| **Variable Count** | Lowest ($\approx 3 \cdot \|\mathcal{E}\|$) | Prohibitive ($\approx 5.4 \times 10^7$) | Optimal ($\approx 10^4 - 10^5$ active variables) |
| **Room Exclusivity Expression** | Reified / Non-linear | Linear sum | **Linear sum over index $\mathcal{C}(t, r)$** |
| **Proctor Availability** | Complex element table | Direct pruning | **Direct domain reduction** |
| **Precedence / Distance Constraints** | Native linear inequalities | Indirect boolean penalty | **Native integer linear expressions** |
| **Academic Defense Clarity** | Moderate | Poor (brute force) | **Superior (Set Partitioning / Column Generation style)** |

---

## 4. Candidate Domain Precomputation & Filtering Rules

Before instantiating CP-SAT decision variables, `SchedulingModelBuilder.precompute_domains()` evaluates physical, temporal, and human constraints to construct the admissible candidate set $\mathcal{C}_e$ for each examination $e$.

> [!IMPORTANT]
> **Domain Reduction Protocol:** Domain filtering reduces search space size, but logical rules are never hidden. Every filtering step is deterministically tracked, logs diagnostic warnings upon domain emptiness, and is independently validated by the post-solution validator.

### Formal Domain Filtering Rules

```text
Exam e, TimeSlot t, Room r, Proctor p
------------------------------------------------------------------------------------------------
Rule ID   Constraint Description           Admissibility Condition
------------------------------------------------------------------------------------------------
DF-DUR    Period Duration Compatibility     slot.duration_minutes >= exam.duration_minutes
DF-CAP    Room Seating Capacity Bounds      room.capacity >= exam.student_count
DF-PROC   Proctor Availability Compliance   proctor.is_active AND is_proctor_available(p, t)
------------------------------------------------------------------------------------------------
```

A candidate assignment tuple $c = (e, t, r, p)$ is generated if and only if:
$$t \in \mathcal{T}_{\text{valid}}(e) \land r \in \mathcal{R}_{\text{valid}}(e) \land p \in \mathcal{P}_{\text{avail}}(t)$$

If an exam has zero candidates due to any filtering rule, the builder emits an explicit diagnostic warning and posts $0 == 1$ into the CP-SAT model to trigger immediate, provable `INFEASIBLE` status.

---

## 5. Basic Assignment Requirement (Task 6 Formulation)

The fundamental axiom of examination timetabling is that **every examination must receive exactly one comprehensive assignment**.

### Mathematical Formulation
For each examination $e \in \mathcal{E}$:
$$\sum_{c \in \mathcal{C}_e} x_{e, c} = 1$$

In Google OR-Tools CP-SAT:
```python
for exam_id, exam in problem_data.exams.items():
    candidates = variables.get_candidates_for_exam(exam_id)
    if candidates:
        model.Add(sum(variables.assignment_vars[c.candidate_id] for c in candidates) == 1)
    else:
        model.Add(0 == 1)
```

This guarantees:
1. No examination is left unscheduled.
2. No examination is assigned to two different time slots, rooms, or proctors.
3. Every scheduled exam has a complete tripartite assignment $(t, r, p)$.

---

## 6. Solver Configuration (`SolverConfig`)

Solver parameters are cleanly abstracted in `app/scheduling/config.py` using an immutable dataclass with runtime validation:

```python
@dataclass(frozen=True)
class SolverConfig:
    time_limit_seconds: float = 300.0
    num_workers: int = 8
    random_seed: int = 42
    log_search_progress: bool = False
    relative_gap_limit: Optional[float] = None
    stop_after_first_solution: bool = False
```

### Parameter Responsibilities
- `time_limit_seconds`: Prevents runaway execution during long searches (default: 300s).
- `num_workers`: Enables multi-threaded parallel search strategies in CP-SAT (default: 8 threads).
- `random_seed`: Enforces deterministic, repeatable solver runs for reproducible research benchmarking.
- `stop_after_first_solution`: Halts upon finding the first feasible assignment, useful for rapid satisfaction checks.

---

## 7. Solution Extraction & Structural Validation Foundation

### 7.1 Solution Extractor (`SolutionExtractor`)
Once CP-SAT terminates with `OPTIMAL` or `FEASIBLE`, `SolutionExtractor` inspects variable bindings:
1. Iterates over each exam $e \in \mathcal{E}$.
2. Inspects all candidate Booleans $x_{e, c}$ for which `solver.Value(x) == 1`.
3. Verifies that **exactly one** candidate is active. If 0 or $>1$ are active, raises `SolutionExtractionError`.
4. Constructs an immutable `ExamAssignment(exam_id, time_slot_id, room_id, proctor_id)`.
5. Returns a deterministically sorted list of assignments.

### 7.2 Independent Structural Validator (`StructuralSolutionValidator`)
The schedule is never trusted based solely on the solver return code. `StructuralSolutionValidator` verifies the assignments against the original `SchedulingProblemData`:
- **Completeness:** All expected exams appear in the schedule.
- **Uniqueness:** No exam ID is duplicated.
- **Referential Integrity:** Exam, time slot, room, and proctor IDs exist in problem dictionaries.
- **Presence:** No `None` or empty room/period/proctor fields.
- **Domain Feasibility:**
  - $slot.duration \ge exam.duration$ (HC5 check)
  - $room.capacity \ge exam.student\_count$ (HC4 check)
  - $proctor$ is active and available at assigned slot (HC6 check)

---

## 8. Test Problem Results & Verification

A dedicated synthetic test fixture (`create_tiny_problem_data`) was implemented to test model behavior independently of the ITC 2007 benchmark files.

### 8.1 Feasible Test Case (3 Exams, 2 Rooms, 3 Slots, 3 Proctors)
- **Exam Cohort:**
  - Exam 1: 90 min, 30 students, Level 1
  - Exam 2: 120 min, 40 students, Level 2
  - Exam 3: 90 min, 25 students, Level 1
- **Venues:** Hall 101 (cap 50), Hall 102 (cap 100)
- **Periods:** Slot 1, 2, 3 (each 120 min)
- **Proctors:** P1, P2, P3 (all active and available)
- **Result:**
  - Status: `OPTIMAL` / `FEASIBLE`
  - Assigned exams: 3/3
  - Structural violations: 0
  - Extraction consistency: 100%

### 8.2 Infeasible Test Cases
1. **Duration Infeasibility:** Exam duration set to 240 min when maximum slot duration is 120 min.
   - Status: `INFEASIBLE`
   - Warnings: `Exam 1 duration 240m exceeds all available time slot durations.`
2. **Capacity Infeasibility:** Exam student count set to 500 when maximum room capacity is 100.
   - Status: `INFEASIBLE`
   - Warnings: `Exam 2 cohort size 500 exceeds all available room capacities.`
3. **Proctor Availability Infeasibility:** All proctors marked unavailable across all time slots.
   - Status: `INFEASIBLE`
   - Warnings: `Exam has no valid candidate assignments due to zero available proctors.`

---

## 9. Performance Metrics & Statistics Schema

Every solved schedule captures structured performance telemetry via `SolverStatistics`:
- `wall_time_seconds`: Real elapsed solving time from OR-Tools.
- `user_time_seconds`: Cumulative CPU execution time across all search workers.
- `num_variables`: Total active CP-SAT decision variables.
- `num_constraints`: Total registered mathematical constraints.
- `num_conflicts`: CP-SAT conflict count during branch-and-bound search.
- `num_branches`: Decision tree branch count.
- `candidate_assignment_count`: Total precomputed candidate tuples.
- `objective_value`: Realized total weighted penalty when optimization is enabled (`None` in feasible-only mode).
- `best_objective_bound`: Lower dual bound on optimal objective value reported by CP-SAT.

---

## 10. Soft Constraint Optimization Architecture (Week 8)

Week 8 implements multi-criteria soft constraint optimization on top of the hard-feasible model without compromising hard constraints.

### 10.1 Modular Optimization Pipeline
1. **Configurable Centralized Weights (`SoftConstraintWeights`):**
   Encapsulates integer penalty weights:
   - `day_distribution`: Default `1`
   - `room_utilization`: Default `1`
   - `proctor_balance`: Default `2`
   - `student_consecutive`: Default `5`
   - `period_penalty`: Default `1`
   - `room_penalty`: Default `1`
2. **Exact Integer Channeling (`add_soft_constraints_and_objective`):**
   - **SC1 (Day Distribution):** Group candidate assignment variables by calendar date, track total daily exams $C_d$, and channel deviation $|C_d - \mu_{\text{day}}|$ via `model.AddAbsEquality(dev_d, diff_d)`.
   - **SC2 (Room Utilization):** Direct linear objective coefficient on candidate assignment booleans: $\text{wasted\_seats} = \text{capacity}(r) - \text{student\_count}(e)$.
   - **SC3 (Proctor Balance):** Group candidate assignment variables by proctor, track duty count $D_p$, and channel deviation $|D_p - \mu_{\text{proctor}}|$ via `model.AddAbsEquality(pdev_p, diff_p)`.
   - **SC4 (Student Consecutive Exams):** Identify adjacent periods on the same calendar date. For conflicting exams $(e_1, e_2)$, enforce exact boolean AND channeling:
     $$b \le y_1, \quad b \le y_2, \quad b \ge y_1 + y_2 - 1$$
     This guarantees $b = 1$ if and only if both exams are in adjacent periods, preventing spurious penalty counting in non-optimal intermediate solutions.
   - **SC5 & SC6 (Period & Room Penalties):** Direct linear objective coefficients using source values from benchmark / institutional configurations.
3. **Independent Solution Scoring (`calculate_soft_constraint_score`):**
   Independently recalculates unweighted and weighted penalties from raw assignment lists, producing `SoftConstraintScore` for validation and presentation.
4. **Feasible-Only vs Optimized Modes:**
   - `optimization_enabled=False`: Focuses strictly on feasibility (fastest solve time, baseline schedule).
   - `optimization_enabled=True`: Executes branch-and-bound optimization to minimize soft penalties while strictly maintaining `Hard Violations = 0`.
5. **Time Limit & Status Precision:**
   Configurable `time_limit_seconds`. If the solver terminates at timeout with an active feasible solution, it accurately reports `SolverStatus.FEASIBLE` and records `best_objective_bound` (never mislabeling it as `OPTIMAL`).

---

## 11. Constraint Implementation Roadmap Status

| Constraint Code | Description | Status | Implementation Mechanism |
| :--- | :--- | :--- | :--- |
| **Fundamental Assignment** | Exactly 1 assignment per exam | ✅ Completed (W6) | Exact unique cover `sum(x) == 1` |
| **HC1 (Room Exclusivity)** | No room double-booking | ✅ Completed (W7) | Exact clique cover per period & room |
| **HC2 (Proctor Exclusivity)** | No proctor double-booking | ✅ Completed (W7) | Exact clique cover per period & proctor |
| **HC3 (Level Isolation)** | Cohorts non-collision | ✅ Completed (W7) | Disjoint period cover for academic levels |
| **HC4 (Room Capacity)** | Room capacity >= student count | ✅ Completed (W6-7)| Domain precomputation & pre-filtering |
| **HC5 (Period Duration)** | Slot duration >= exam duration | ✅ Completed (W6-7)| Domain precomputation & pre-filtering |
| **HC6 (Proctor Availability)** | Proctor available at time slot | ✅ Completed (W6-7)| Domain precomputation & pre-filtering |
| **HC7 (Precedence / AFTER)** | Exam order restrictions | ✅ Completed (W7) | Strict inequality `slot_var[a] > slot_var[b]` |
| **HC8 (Room Exclusivity / ITC)**| Special room assignment rules | ✅ Completed (W7) | Benchmark domain restrictions |
| **HC9 (Student Clash-Free)** | Enrollment non-overlap | ✅ Completed (W7) | Strict disjunction `slot_var[e1] != slot_var[e2]` |
| **SC1 (Day Distribution)** | Balanced session daily load | ✅ Completed (W8) | Exact L1 distance channeling (`AddAbsEquality`) |
| **SC2 (Room Utilization)** | Seating slack minimization | ✅ Completed (W8) | Linear minimization of unused seat capacity |
| **SC3 (Proctor Balance)** | Equitable proctor duty sharing | ✅ Completed (W8) | Exact L1 distance channeling (`AddAbsEquality`) |
| **SC4 (Avoid Consecutive)** | No adjacent exams on same day | ✅ Completed (W8) | Exact boolean AND channeling on adjacent slots |
| **SC5 (Period Penalties)** | Avoid inconvenient time slots | ✅ Completed (W8) | Linear sum of benchmark period penalties |
| **SC6 (Room Penalties)** | Avoid secondary/expensive rooms| ✅ Completed (W8) | Linear sum of benchmark room penalties |

