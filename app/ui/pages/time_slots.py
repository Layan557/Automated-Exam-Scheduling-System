"""
Time-Slot and Period Management Screen
======================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides chronological time slot management, period duration configuration,
penalty weighting, and derived end-time calculations via TimeSlotService.
"""

from datetime import date, datetime, time, timedelta
import pandas as pd
import streamlit as st

from app.services.time_slot_service import TimeSlotService
from app.services.exceptions import (
    DependencyConflictError,
    EntityNotFoundError,
    ValidationError,
)
from app.ui.session import get_ui_db_session, is_admin


def render_time_slots_page() -> None:
    """Renders the examination time-slot management interface."""
    st.title("⏰ Examination Period & Time-Slot Management")
    st.caption("Manage official exam dates, start times, operational durations, and period penalty weights.")
    st.markdown("---")

    admin_mode = is_admin()

    try:
        with get_ui_db_session() as session:
            slot_svc = TimeSlotService(session)
            all_slots = slot_svc.list_time_slots()

            # Date Filter
            distinct_dates = sorted(list({s.exam_date for s in all_slots}))
            col_filter, col_metrics = st.columns([1.5, 2])
            with col_filter:
                date_choices = ["All Dates"] + [d.strftime("%Y-%m-%d (%A)") for d in distinct_dates]
                selected_date_str = st.selectbox("Filter by Examination Date", options=date_choices, index=0)

            if selected_date_str != "All Dates":
                filter_date = datetime.strptime(selected_date_str.split()[0], "%Y-%m-%d").date()
                displayed_slots = [s for s in all_slots if s.exam_date == filter_date]
            else:
                displayed_slots = all_slots

            with col_metrics:
                st.write(
                    f"Showing **{len(displayed_slots)}** time slots across "
                    f"**{len(distinct_dates)}** scheduled examination day(s)."
                )

            # Chronological Table Display
            if displayed_slots:
                table_data = [
                    {
                        "ID": s.id,
                        "Exam Date": s.exam_date.strftime("%Y-%m-%d (%A)"),
                        "Start Time": s.start_time.strftime("%H:%M"),
                        "Duration (mins)": s.duration_minutes,
                        "Derived End Time": (
                            datetime.combine(s.exam_date, s.start_time) + timedelta(minutes=s.duration_minutes)
                        ).strftime("%H:%M"),
                        "Period Penalty Weight": s.penalty,
                    }
                    for s in sorted(displayed_slots, key=lambda x: (x.exam_date, x.start_time, x.id))
                ]
                st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)
            else:
                st.info("No time slots found matching selection.")

            st.markdown("---")

            if admin_mode:
                tab_create, tab_edit, tab_delete = st.tabs(["➕ Add Time Slot", "✏️ Edit Time Slot", "🗑️ Delete Time Slot"])

                # 1. CREATE TIME SLOT
                with tab_create:
                    st.subheader("Add Official Examination Period")
                    with st.form("create_slot_form", clear_on_submit=True):
                        s_col1, s_col2 = st.columns(2)
                        with s_col1:
                            new_date = st.date_input("Examination Date *", value=date(2026, 6, 1))
                            new_time = st.time_input("Start Time *", value=time(9, 0))
                        with s_col2:
                            new_duration = st.number_input("Duration (minutes) *", min_value=30, max_value=360, value=120, step=15)
                            new_penalty = st.number_input("Period Penalty Weight", min_value=0, max_value=1000, value=0, step=5)

                        submitted_create = st.form_submit_button("Create Time Slot", type="primary")
                        if submitted_create:
                            try:
                                created = slot_svc.create_time_slot(
                                    exam_date=new_date,
                                    start_time=new_time,
                                    duration_minutes=int(new_duration),
                                    penalty=int(new_penalty),
                                )
                                session.commit()
                                st.success(f"Time slot #{created.id} on {created.exam_date} at {created.start_time} created!")
                                st.rerun()
                            except ValidationError as err:
                                st.error(f"Validation Error: {err.message if hasattr(err, 'message') else str(err)}")
                            except Exception as exc:
                                st.error(f"Creation failed: {exc}")

                # 2. EDIT TIME SLOT
                with tab_edit:
                    st.subheader("Edit Examination Period")
                    slot_choices = {
                        s.id: f"Slot #{s.id}: {s.exam_date} at {s.start_time.strftime('%H:%M')} ({s.duration_minutes}m)"
                        for s in sorted(all_slots, key=lambda x: (x.exam_date, x.start_time))
                    }
                    if slot_choices:
                        selected_edit_id = st.selectbox(
                            "Select Time Slot to Edit",
                            options=list(slot_choices.keys()),
                            format_func=lambda x: slot_choices[x],
                            key="edit_slot_select",
                        )
                        target_slot = slot_svc.get_time_slot(selected_edit_id)

                        if target_slot:
                            with st.form("edit_slot_form"):
                                es_col1, es_col2 = st.columns(2)
                                with es_col1:
                                    edit_date = st.date_input("Exam Date", value=target_slot.exam_date)
                                    edit_time = st.time_input("Start Time", value=target_slot.start_time)
                                with es_col2:
                                    edit_duration = st.number_input("Duration (minutes)", min_value=30, max_value=360, value=target_slot.duration_minutes, step=15)
                                    edit_penalty = st.number_input("Period Penalty", min_value=0, max_value=1000, value=target_slot.penalty, step=5)

                                submitted_edit = st.form_submit_button("Save Changes", type="primary")
                                if submitted_edit:
                                    try:
                                        updated = slot_svc.update_time_slot(
                                            slot_id=selected_edit_id,
                                            exam_date=edit_date,
                                            start_time=edit_time,
                                            duration_minutes=int(edit_duration),
                                            penalty=int(edit_penalty),
                                        )
                                        session.commit()
                                        st.success(f"Time Slot #{updated.id} updated successfully!")
                                        st.rerun()
                                    except (ValidationError, EntityNotFoundError) as err:
                                        st.error(f"Update Error: {err}")
                                    except Exception as exc:
                                        st.error(f"Unexpected Error: {exc}")

                # 3. DELETE TIME SLOT
                with tab_delete:
                    st.subheader("Delete Time Slot")
                    del_choices = slot_choices
                    if del_choices:
                        selected_del_id = st.selectbox(
                            "Select Time Slot to Delete",
                            options=list(del_choices.keys()),
                            format_func=lambda x: del_choices[x],
                            key="del_slot_select",
                        )
                        del_slot = slot_svc.get_time_slot(selected_del_id)

                        if del_slot:
                            st.warning(f"⚠️ You are about to delete Time Slot **#{del_slot.id}** ({del_slot.exam_date} {del_slot.start_time}).")
                            confirm_del = st.checkbox(f"Confirm deletion of Slot #{del_slot.id}", key="confirm_slot_del")

                            if st.button("Delete Time Slot", type="primary", disabled=not confirm_del):
                                try:
                                    slot_svc.delete_time_slot(selected_del_id)
                                    session.commit()
                                    st.success(f"Time Slot #{del_slot.id} deleted successfully.")
                                    st.rerun()
                                except DependencyConflictError as dep_err:
                                    st.error(f"Cannot Delete Time Slot: {dep_err}")
                                except Exception as exc:
                                    st.error(f"Deletion failed: {exc}")
            else:
                st.info("ℹ️ **Assistant Mode:** Read-only access to time slot definitions.")

    except Exception as exc:
        st.error(f"Failed to load time slot management data: {exc}")

