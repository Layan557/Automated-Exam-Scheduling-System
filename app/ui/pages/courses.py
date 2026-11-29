"""
Course Management Screen
========================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides comprehensive course/exam catalog inspection, searching, creation, editing,
and safe deletion via CourseService. Never executes raw SQL directly from the UI.
"""

import pandas as pd
import streamlit as st

from app.services.academic_level_service import AcademicLevelService
from app.services.course_service import CourseService
from app.services.exceptions import (
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)
from app.ui.session import get_ui_db_session, is_admin


def render_courses_page() -> None:
    """Renders the course/exam administration interface."""
    st.title("📚 Course & Examination Management")
    st.caption("Manage course codes, exam titles, academic cohorts, durations, and student cohort sizes.")
    st.markdown("---")

    admin_mode = is_admin()

    try:
        with get_ui_db_session() as session:
            course_svc = CourseService(session)
            level_svc = AcademicLevelService(session)

            academic_levels = level_svc.list_all()
            level_map = {lvl.id: f"{lvl.code} ({lvl.name})" for lvl in academic_levels}

            # Top Filter Controls
            col_search, col_filter, col_actions = st.columns([2, 1.5, 1])
            with col_search:
                search_query = st.text_input("🔍 Search Courses", placeholder="Filter by course code or title...").strip().lower()
            with col_filter:
                level_options = [("All Levels", None)] + [(f"{lvl.code} - {lvl.name}", lvl.id) for lvl in academic_levels]
                selected_level_label = st.selectbox(
                    "Academic Level Filter",
                    options=[label for label, _ in level_options],
                    index=0,
                )
                selected_level_id = next(lid for lbl, lid in level_options if lbl == selected_level_label)

            # Query Courses via CourseService
            all_exams = course_svc.list_exams(academic_level_id=selected_level_id)

            # Filter locally by search query
            if search_query:
                filtered_exams = [
                    e for e in all_exams
                    if search_query in e.course_code.lower() or search_query in e.title.lower()
                ]
            else:
                filtered_exams = all_exams

            st.write(f"Showing **{len(filtered_exams)}** courses (out of {len(all_exams)} total in selection).")

            # Tabular Display
            if filtered_exams:
                table_data = [
                    {
                        "ID": e.id,
                        "Course Code": e.course_code,
                        "Exam Title": e.title,
                        "Academic Level": e.academic_level.code if e.academic_level else f"LVL-{e.academic_level_id}",
                        "Duration (mins)": e.duration_minutes,
                        "Student Count": e.student_count,
                    }
                    for e in filtered_exams[:100]  # Cap display at 100 for responsive rendering
                ]
                st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)
                if len(filtered_exams) > 100:
                    st.info(f"Showing first 100 of {len(filtered_exams)} matches. Refine search query to locate specific courses.")
            else:
                st.info("No courses match the current search criteria.")

            st.markdown("---")

            # Management Tabs (Admin Only for Mutations)
            if admin_mode:
                tab_create, tab_edit, tab_delete = st.tabs(["➕ Add New Course", "✏️ Edit Course", "🗑️ Delete Course"])

                # 1. CREATE COURSE
                with tab_create:
                    st.subheader("Register New Course Examination")
                    with st.form("create_course_form", clear_on_submit=True):
                        c_col1, c_col2 = st.columns(2)
                        with c_col1:
                            new_code = st.text_input("Course Code *", placeholder="e.g. CS-301").strip()
                            new_title = st.text_input("Course / Exam Title *", placeholder="e.g. Operating Systems").strip()
                        with c_col2:
                            new_level_id = st.selectbox(
                                "Academic Cohort / Level *",
                                options=list(level_map.keys()),
                                format_func=lambda x: level_map.get(x, str(x)),
                            )
                            new_duration = st.number_input("Duration (minutes) *", min_value=15, max_value=360, value=120, step=15)
                            new_students = st.number_input("Enrolled Student Count", min_value=0, max_value=1000, value=30, step=5)

                        submitted_create = st.form_submit_button("Create Course", type="primary")
                        if submitted_create:
                            try:
                                created = course_svc.create_exam(
                                    course_code=new_code,
                                    title=new_title,
                                    duration_minutes=int(new_duration),
                                    academic_level_id=int(new_level_id),
                                    student_count=int(new_students),
                                )
                                session.commit()
                                st.success(f"Successfully registered course '{created.course_code}' (ID: {created.id})!")
                                st.rerun()
                            except (ValidationError, EntityConflictError) as err:
                                st.error(f"Validation Error: {err.message if hasattr(err, 'message') else str(err)}")
                            except Exception as exc:
                                st.error(f"Unexpected Error: {exc}")

                # 2. EDIT COURSE
                with tab_edit:
                    st.subheader("Modify Existing Course Details")
                    course_choices = {e.id: f"{e.course_code} — {e.title}" for e in all_exams}
                    if course_choices:
                        selected_edit_id = st.selectbox(
                            "Select Course to Edit",
                            options=list(course_choices.keys()),
                            format_func=lambda x: course_choices[x],
                            key="edit_course_select",
                        )
                        target_exam = course_svc.get_exam(selected_edit_id)

                        if target_exam:
                            with st.form("edit_course_form"):
                                e_col1, e_col2 = st.columns(2)
                                with e_col1:
                                    edit_code = st.text_input("Course Code", value=target_exam.course_code).strip()
                                    edit_title = st.text_input("Exam Title", value=target_exam.title).strip()
                                with e_col2:
                                    level_idx = list(level_map.keys()).index(target_exam.academic_level_id) if target_exam.academic_level_id in level_map else 0
                                    edit_level_id = st.selectbox(
                                        "Academic Level",
                                        options=list(level_map.keys()),
                                        format_func=lambda x: level_map.get(x, str(x)),
                                        index=level_idx,
                                        key="edit_level_select",
                                    )
                                    edit_duration = st.number_input("Duration (minutes)", min_value=15, max_value=360, value=target_exam.duration_minutes, step=15)
                                    edit_students = st.number_input("Student Count", min_value=0, max_value=1000, value=target_exam.student_count, step=5)

                                submitted_edit = st.form_submit_button("Save Changes", type="primary")
                                if submitted_edit:
                                    try:
                                        updated = course_svc.update_exam(
                                            exam_id=selected_edit_id,
                                            course_code=edit_code,
                                            title=edit_title,
                                            duration_minutes=int(edit_duration),
                                            academic_level_id=int(edit_level_id),
                                            student_count=int(edit_students),
                                        )
                                        session.commit()
                                        st.success(f"Course '{updated.course_code}' updated successfully!")
                                        st.rerun()
                                    except (ValidationError, EntityConflictError, EntityNotFoundError) as err:
                                        st.error(f"Update Error: {err}")
                                    except Exception as exc:
                                        st.error(f"Unexpected Error: {exc}")

                # 3. DELETE COURSE
                with tab_delete:
                    st.subheader("Delete Course")
                    del_choices = {e.id: f"{e.course_code} — {e.title}" for e in all_exams}
                    if del_choices:
                        selected_del_id = st.selectbox(
                            "Select Course to Delete",
                            options=list(del_choices.keys()),
                            format_func=lambda x: del_choices[x],
                            key="del_course_select",
                        )
                        del_exam = course_svc.get_exam(selected_del_id)

                        if del_exam:
                            st.warning(
                                f"⚠️ You are about to delete course **{del_exam.course_code}** ('{del_exam.title}'). "
                                "This action cannot be undone."
                            )
                            confirm_del = st.checkbox(f"Confirm permanent deletion of '{del_exam.course_code}'", key="confirm_course_del")

                            if st.button("Delete Course Permanently", type="primary", disabled=not confirm_del):
                                try:
                                    course_svc.delete_exam(selected_del_id)
                                    session.commit()
                                    st.success(f"Course '{del_exam.course_code}' deleted successfully.")
                                    st.rerun()
                                except DependencyConflictError as dep_err:
                                    st.error(f"Cannot Delete Course: {dep_err}")
                                except Exception as exc:
                                    st.error(f"Deletion failed: {exc}")
            else:
                st.info("ℹ️ **Assistant Mode:** Read-only access to course catalog. Contact an Administrator to modify course records.")

    except Exception as exc:
        st.error(f"Failed to load course management data: {exc}")

