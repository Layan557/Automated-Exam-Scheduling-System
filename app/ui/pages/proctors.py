"""
Proctor & Invigilator Management Screen
=======================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Manages faculty proctor profiles, unique employee IDs, maximum duty quotas, and active
status via ProctorService. Notes that proctors constitute project-specific supplemental data.
"""

import pandas as pd
import streamlit as st

from app.services.proctor_service import ProctorService
from app.services.exceptions import (
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)
from app.ui.session import get_ui_db_session, is_admin


def render_proctors_page() -> None:
    """Renders the faculty proctor profile management interface."""
    st.title("👨‍🏫 Faculty Proctor & Invigilator Management")
    st.caption("Manage faculty supervisor profiles, employee identifiers, maximum exam workloads, and active status.")

    st.info(
        "📌 **Data Provenance Notice:** Faculty proctors and their workload limits constitute "
        "institution-specific supplemental data defined for the University of Hail Examination Committee. "
        "They are not present in the native ITC 2007 benchmark files."
    )
    st.markdown("---")

    admin_mode = is_admin()

    try:
        with get_ui_db_session() as session:
            proctor_svc = ProctorService(session)
            proctors = proctor_svc.list_proctors()

            # Top controls
            col_search, col_stats = st.columns([2, 1.5])
            with col_search:
                search_q = st.text_input("🔍 Search Proctors", placeholder="Search by name or ID (e.g. P01 or Dr. Smith)...").strip().lower()

            filtered_proctors = (
                [p for p in proctors if search_q in p.id.lower() or search_q in p.proctor_name.lower()]
                if search_q
                else proctors
            )

            with col_stats:
                total_quota = sum(p.max_exams for p in proctors if p.is_active)
                active_count = sum(1 for p in proctors if p.is_active)
                st.write(f"Active Faculty: **{active_count}** of **{len(proctors)}** | Total Quota: **{total_quota:,} duties**")

            # Table of Proctors
            if filtered_proctors:
                table_data = [
                    {
                        "Proctor ID": p.id,
                        "Faculty Name": p.proctor_name,
                        "Max Duty Quota": p.max_exams,
                        "Active Status": "Active ✅" if p.is_active else "Inactive ❌",
                        "Total Recorded Availabilities": len(p.availabilities),
                    }
                    for p in sorted(filtered_proctors, key=lambda x: x.id)
                ]
                st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)
            else:
                st.info("No proctors match the current search query.")

            st.markdown("---")

            if admin_mode:
                tab_create, tab_edit, tab_delete = st.tabs(["➕ Add Proctor", "✏️ Edit Proctor", "🗑️ Delete Proctor"])

                # 1. CREATE PROCTOR
                with tab_create:
                    st.subheader("Register New Faculty Proctor")
                    with st.form("create_proctor_form", clear_on_submit=True):
                        p_col1, p_col2 = st.columns(2)
                        with p_col1:
                            new_id = st.text_input("Proctor Identifier *", placeholder="e.g. P86").strip()
                            new_name = st.text_input("Full Name *", placeholder="e.g. Dr. Jane Doe").strip()
                        with p_col2:
                            new_max = st.number_input("Maximum Exam Duties *", min_value=1, max_value=50, value=10, step=1)
                            new_active = st.checkbox("Active for Scheduling", value=True)

                        submitted_create = st.form_submit_button("Register Proctor", type="primary")
                        if submitted_create:
                            try:
                                created = proctor_svc.create_proctor(
                                    proctor_id=new_id,
                                    proctor_name=new_name,
                                    max_exams=int(new_max),
                                    is_active=new_active,
                                )
                                session.commit()
                                st.success(f"Proctor '{created.proctor_name}' ({created.id}) registered successfully!")
                                st.rerun()
                            except (ValidationError, EntityConflictError) as err:
                                st.error(f"Validation Error: {err.message if hasattr(err, 'message') else str(err)}")
                            except Exception as exc:
                                st.error(f"Creation failed: {exc}")

                # 2. EDIT PROCTOR
                with tab_edit:
                    st.subheader("Edit Proctor Profile & Workload Limits")
                    proctor_choices = {p.id: f"{p.id} — {p.proctor_name} (Max: {p.max_exams})" for p in proctors}
                    if proctor_choices:
                        selected_edit_id = st.selectbox(
                            "Select Proctor to Edit",
                            options=list(proctor_choices.keys()),
                            format_func=lambda x: proctor_choices[x],
                            key="edit_proctor_select",
                        )
                        target_proctor = proctor_svc.get_proctor(selected_edit_id)

                        if target_proctor:
                            with st.form("edit_proctor_form"):
                                ep_col1, ep_col2 = st.columns(2)
                                with ep_col1:
                                    edit_name = st.text_input("Full Name", value=target_proctor.proctor_name).strip()
                                with ep_col2:
                                    edit_max = st.number_input("Maximum Exam Duties", min_value=1, max_value=50, value=target_proctor.max_exams, step=1)
                                    edit_active = st.checkbox("Active for Scheduling", value=target_proctor.is_active)

                                submitted_edit = st.form_submit_button("Save Changes", type="primary")
                                if submitted_edit:
                                    try:
                                        updated = proctor_svc.update_proctor(
                                            proctor_id=selected_edit_id,
                                            proctor_name=edit_name,
                                            max_exams=int(edit_max),
                                            is_active=edit_active,
                                        )
                                        session.commit()
                                        st.success(f"Proctor '{updated.proctor_name}' updated successfully!")
                                        st.rerun()
                                    except (ValidationError, EntityNotFoundError) as err:
                                        st.error(f"Update Error: {err}")
                                    except Exception as exc:
                                        st.error(f"Unexpected Error: {exc}")

                # 3. DELETE PROCTOR
                with tab_delete:
                    st.subheader("Delete Proctor")
                    del_choices = proctor_choices
                    if del_choices:
                        selected_del_id = st.selectbox(
                            "Select Proctor to Delete",
                            options=list(del_choices.keys()),
                            format_func=lambda x: del_choices[x],
                            key="del_proctor_select",
                        )
                        del_proc = proctor_svc.get_proctor(selected_del_id)

                        if del_proc:
                            st.warning(f"⚠️ You are about to delete proctor **{del_proc.proctor_name}** ({del_proc.id}).")
                            confirm_del = st.checkbox(f"Confirm deletion of '{del_proc.proctor_name}'", key="confirm_proc_del")

                            if st.button("Delete Proctor", type="primary", disabled=not confirm_del):
                                try:
                                    proctor_svc.delete_proctor(selected_del_id)
                                    session.commit()
                                    st.success(f"Proctor '{del_proc.proctor_name}' deleted successfully.")
                                    st.rerun()
                                except Exception as exc:
                                    st.error(f"Deletion failed: {exc}")
            else:
                st.info("ℹ️ **Assistant Mode:** Read-only access to faculty proctor directory.")

    except Exception as exc:
        st.error(f"Failed to load proctor management data: {exc}")

