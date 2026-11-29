"""
Scheduling Data Service
=======================
Retrieves, verifies, and compiles relational database records into an in-memory,
solver-ready SchedulingProblemData instance.
Forms the clean architectural bridge between MySQL persistence and Google OR-Tools CP-SAT.
"""

from collections import defaultdict
from itertools import combinations
from typing import Dict, List, Optional, Set, Tuple
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.academic_level import AcademicLevel
from app.models.benchmark_constraint import BenchmarkConstraint
from app.models.enrollment import Enrollment
from app.models.exam import Exam
from app.models.proctor import Proctor
from app.models.proctor_availability import ProctorAvailability
from app.models.room import Room
from app.models.student import Student
from app.models.time_slot import TimeSlot
from app.scheduling.problem_instance import (
    AcademicLevelDTO,
    BenchmarkConstraintDTO,
    EnrollmentDTO,
    ExamDTO,
    ProctorAvailabilityDTO,
    ProctorDTO,
    RoomDTO,
    SchedulingProblemData,
    StudentDTO,
    TimeSlotDTO,
)
from app.utils.logger import get_logger

logger = get_logger("app.services.scheduling_data_service")


class SchedulingDataService:
    """
    Service responsible for loading database records and assembling
    a decoupled, solver-ready SchedulingProblemData instance.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def load_problem_data(self, max_exams: Optional[int] = None) -> SchedulingProblemData:
        """
        Loads all required scheduling entities from MySQL and constructs
        the complete in-memory SchedulingProblemData container.
        
        Calculates precomputed conflict matrices and availability lookups.
        
        Args:
            max_exams: Optional limit on the number of exams to load (useful for pilot/cohort scopes).
        """
        logger.info("Assembling SchedulingProblemData from database (max_exams=%s)...", max_exams)

        # 1. Academic Levels
        levels_db = self.session.scalars(select(AcademicLevel).order_by(AcademicLevel.id.asc())).all()
        levels_map: Dict[int, AcademicLevelDTO] = {
            lvl.id: AcademicLevelDTO(
                id=lvl.id,
                code=lvl.code,
                name=lvl.name,
                year_number=lvl.year_number,
            )
            for lvl in levels_db
        }

        # 2. Rooms
        rooms_db = self.session.scalars(select(Room).order_by(Room.id.asc())).all()
        rooms_map: Dict[int, RoomDTO] = {
            r.id: RoomDTO(
                id=r.id,
                room_code=r.room_code,
                capacity=r.capacity,
                penalty=r.penalty,
            )
            for r in rooms_db
        }

        # 3. Time Slots
        slots_db = self.session.scalars(
            select(TimeSlot).order_by(TimeSlot.exam_date.asc(), TimeSlot.start_time.asc())
        ).all()
        slots_map: Dict[int, TimeSlotDTO] = {
            s.id: TimeSlotDTO(
                id=s.id,
                exam_date=s.exam_date,
                start_time=s.start_time,
                duration_minutes=s.duration_minutes,
                penalty=s.penalty,
                end_time=s.end_time,
            )
            for s in slots_db
        }

        # 4. Proctors
        proctors_db = self.session.scalars(select(Proctor).order_by(Proctor.id.asc())).all()
        proctors_map: Dict[str, ProctorDTO] = {
            p.id: ProctorDTO(
                id=p.id,
                proctor_name=p.proctor_name,
                max_exams=p.max_exams,
                is_active=p.is_active,
            )
            for p in proctors_db
        }

        # 5. Exams
        exams_query = select(Exam).order_by(Exam.id.asc())
        if max_exams is not None and max_exams > 0:
            exams_query = exams_query.limit(max_exams)
        exams_db = self.session.scalars(exams_query).all()
        exam_ids_set: Set[int] = {e.id for e in exams_db}

        exams_map: Dict[int, ExamDTO] = {
            e.id: ExamDTO(
                id=e.id,
                course_code=e.course_code,
                title=e.title,
                duration_minutes=e.duration_minutes,
                student_count=e.student_count,
                academic_level_id=e.academic_level_id or 1,
            )
            for e in exams_db
        }

        # 6. Students
        students_db = self.session.scalars(select(Student).order_by(Student.id.asc())).all()
        students_map: Dict[int, StudentDTO] = {
            s.id: StudentDTO(
                id=s.id,
                student_number=s.student_number,
                student_name=s.student_name,
            )
            for s in students_db
        }

        # 7. Enrollments
        enrollments_db = self.session.scalars(select(Enrollment).order_by(Enrollment.id.asc())).all()
        enrollments_list: List[EnrollmentDTO] = []
        exam_students: Dict[int, Set[int]] = defaultdict(set)
        student_exams: Dict[int, Set[int]] = defaultdict(set)

        for en in enrollments_db:
            if max_exams is not None and en.exam_id not in exam_ids_set:
                continue
            dto = EnrollmentDTO(id=en.id, exam_id=en.exam_id, student_id=en.student_id)
            enrollments_list.append(dto)
            exam_students[en.exam_id].add(en.student_id)
            student_exams[en.student_id].add(en.exam_id)

        # 8. Compute Student Conflict Matrix (Pairs of exams with shared students)
        conflict_matrix: Dict[Tuple[int, int], int] = defaultdict(int)
        for s_id, enrolled_eids in student_exams.items():
            if len(enrolled_eids) > 1:
                for e1, e2 in combinations(enrolled_eids, 2):
                    pair = (min(e1, e2), max(e1, e2))
                    conflict_matrix[pair] += 1

        # 9. Academic Level to Exams Mapping
        level_exams: Dict[int, Set[int]] = defaultdict(set)
        for e_dto in exams_map.values():
            level_exams[e_dto.academic_level_id].add(e_dto.id)

        # 10. Proctor Availabilities
        avail_db = self.session.scalars(
            select(ProctorAvailability).order_by(
                ProctorAvailability.proctor_id.asc(), ProctorAvailability.time_slot_id.asc()
            )
        ).all()
        avail_list: List[ProctorAvailabilityDTO] = []
        proctor_avail_slots: Dict[str, Set[int]] = defaultdict(set)
        slot_avail_proctors: Dict[int, Set[str]] = defaultdict(set)

        for a in avail_db:
            dto = ProctorAvailabilityDTO(
                proctor_id=a.proctor_id,
                time_slot_id=a.time_slot_id,
                available=a.available,
            )
            avail_list.append(dto)
            if a.available:
                proctor_avail_slots[a.proctor_id].add(a.time_slot_id)
                slot_avail_proctors[a.time_slot_id].add(a.proctor_id)

        # 11. Benchmark Constraints
        constraints_db = self.session.scalars(
            select(BenchmarkConstraint).order_by(BenchmarkConstraint.id.asc())
        ).all()
        constraints_list: List[BenchmarkConstraintDTO] = []
        coincidences: List[Tuple[int, int]] = []
        exclusions: List[Tuple[int, int]] = []
        after_rules: List[Tuple[int, int]] = []

        for c in constraints_db:
            if max_exams is not None and (c.exam_a_id not in exam_ids_set or c.exam_b_id not in exam_ids_set):
                continue
            dto = BenchmarkConstraintDTO(
                id=c.id,
                constraint_type=c.constraint_type,
                exam_a_id=c.exam_a_id,
                exam_b_id=c.exam_b_id,
                raw_line=c.raw_line,
            )
            constraints_list.append(dto)
            c_type = c.constraint_type.upper()
            if "COINCIDENCE" in c_type:
                coincidences.append((c.exam_a_id, c.exam_b_id))
            elif "EXCLUSION" in c_type:
                exclusions.append((c.exam_a_id, c.exam_b_id))
            elif "AFTER" in c_type:
                after_rules.append((c.exam_a_id, c.exam_b_id))

        problem_data = SchedulingProblemData(
            academic_levels=levels_map,
            exams=exams_map,
            students=students_map,
            enrollments=enrollments_list,
            rooms=rooms_map,
            time_slots=slots_map,
            proctors=proctors_map,
            proctor_availabilities=avail_list,
            benchmark_constraints=constraints_list,
            exam_students=dict(exam_students),
            student_exams=dict(student_exams),
            conflict_matrix=dict(conflict_matrix),
            academic_level_exams=dict(level_exams),
            proctor_available_slots=dict(proctor_avail_slots),
            slot_available_proctors=dict(slot_avail_proctors),
            coincidence_constraints=coincidences,
            exclusion_constraints=exclusions,
            after_constraints=after_rules,
        )

        logger.info(
            "SchedulingProblemData assembled: %d exams, %d rooms, %d slots, %d proctors, %d conflict pairs.",
            len(exams_map),
            len(rooms_map),
            len(slots_map),
            len(proctors_map),
            len(conflict_matrix),
        )
        return problem_data
