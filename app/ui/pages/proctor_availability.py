"""
Proctor Availability Management Screen
======================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides intuitive, scalable proctor availability matrix configuration without horizontal
table bloat. Supports batch updates, date grouping, and time-slot bottleneck inspection.
"""

from collections import defaultdict
from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from app.services.proctor_service import ProctorService
from app.services.room_service import RoomService
from app.services.time_slot_service import TimeSlotService
from app.ui.session import get_ui_db_session


def render_proctor_availability_page() -> None:
    """Renders the proctor availability management screen."""
    st.title("📋 Proctor Availability Matrix")
    st.caption(
        "Configure slot-specific faculty invigilator availability enforcing Hard Constraint HC6. "
        "Accessible to Administrators and Assistants."
    )
    st.markdown("---")

    try:
        with get_ui_db_session() as session:
            proctor_svc = ProctorService(session)
            slot_svc = TimeSlotService(session)
            room_svc = RoomService(session)

            proctors = proctor_svc.list_proctors(only_active=True)
            time_slots = sorted(slot_svc.list_time_slots(), key=lambda s: (s.exam_date, s.start_time, s.id))
            room_count = len(room_svc.list_rooms())

            if not proctors:
                st.warning("No active proctors found. Please register proctors first.")
                return

            if not time_slots:
                st.warning("No examination time slots found. Please define time slots first.")
                return

            view_mode = st.radio(
                "Select Availability Management View:",
                options=["👤 Manage by Faculty Proctor", "⏰ Inspect by Examination Time Slot"],
                horizontal=True,
            )

            st.markdown("---")

            # -----------------------------------------------------------------
            # MODE 1: MANAGE BY FACULTY PROCTOR
            # -----------------------------------------------------------------
            if view_mode == "👤 Manage by Faculty Proctor":
                proctor_options = {p.id: f"{p.id} — {p.proctor_name} (Max: {p.max_exams} duties)" for p in proctors}
                selected_proctor_id = st.selectbox(
                    "Select Proctor to Update",
                    options=list(proctor_options.keys()),
                    format_func=lambda x: proctor_options[x],
                )

                selected_proctor = proctor_svc.get_proctor(selected_proctor_id)
                current_availabilities = proctor_svc.list_availabilities_for_proctor(selected_proctor_id)
                avail_slot_ids = {a.time_slot_id for a in current_availabilities if a.available}

                # Summary stats for this proctor
                col_p1, col_p2, col_p3 = st.columns(3)
                with col_p1:
                    st.metric("Faculty Name", selected_proctor.proctor_name)
                with col_p2:
                    st.metric("Workload Quota", f"{selected_proctor.max_exams} exams max")
                with col_p3:
                    avail_pct = (len(avail_slot_ids) / len(time_slots) * 100) if time_slots else 0
                    st.metric("Available Slots", f"{len(avail_slot_ids)} of {len(time_slots)} ({avail_pct:.1f}%)")

                st.markdown("---")
                st.subheader(f"Slot Availability Checklist for {selected_proctor.proctor_name}")
                st.caption("Check slots where the faculty member is available to supervise examinations.")

                # Group time slots by date
                slots_by_date = defaultdict(list)
                for s in time_slots:
                    slots_by_date[s.exam_date].append(s)

                with st.form("proctor_availability_form"):
                    form_state = {}

                    for exam_d, day_slots in slots_by_date.items():
                        day_str = exam_d.strftime("%Y-%m-%d (%A)")
                        st.markdown(f"##### 📅 {day_str}")

                        cols = st.columns(min(len(day_slots), 4))
                        for idx, s in enumerate(day_slots):
                            col = cols[idx % len(cols)]
                            with col:
                                end_t = (datetime.combine(s.exam_date, s.start_time) + timedelta(minutes=s.duration_minutes)).time()
                                label = f"**Slot #{s.id}:** {s.start_time.strftime('%H:%M')} – {end_t.strftime('%H:%M')} ({s.duration_minutes}m)"
                                is_default_checked = s.id in avail_slot_ids
                                form_state[s.id] = st.checkbox(
                                    label,
                                    value=is_default_checked,
                                    key=f"slot_{selected_proctor_id}_{s.id}",
                                )

                    st.markdown("---")
                    col_submit, _ = st.columns([1.5, 3])
                    with col_submit:
                        save_btn = st.form_submit_button("💾 Save Availability Matrix", type="primary", use_container_width=True)

                    if save_btn:
                        updated_count = proctor_svc.batch_set_availability(
                            selected_proctor_id, form_state
                        )
                        session.commit()
                        st.success(
                            f"Successfully updated {updated_count} availability records for {selected_proctor.proctor_name}!"
                        )
                        st.rerun()

            # -----------------------------------------------------------------
            # MODE 2: INSPECT BY TIME SLOT (BOTTLENECK AUDIT)
            # -----------------------------------------------------------------
            else:
                st.subheader("Available Proctor Coverage per Examination Slot")
                st.caption("Audit supervisor headcount for each period to prevent HC6 scheduling bottlenecks.")

                slot_labels = {
                    s.id: f"Slot #{s.id} — {s.exam_date.strftime('%Y-%m-%d (%A)')} at {s.start_time.strftime('%H:%M')} ({s.duration_minutes}m)"
                    for s in time_slots
                }
                selected_slot_id = st.selectbox(
                    "Select Examination Period",
                    options=list(slot_labels.keys()),
                    format_func=lambda x: slot_labels[x],
                )

                available_proctors = proctor_svc.list_available_proctors_for_slot(selected_slot_id)
                target_slot = slot_svc.get_time_slot(selected_slot_id)

                col_s1, col_s2, col_s3 = st.columns(3)
                with col_s1:
                    st.metric("Total Examination Halls", f"{room_count} venues")
                with col_s2:
                    st.metric("Available Proctors", f"{len(available_proctors)} faculty")
                with col_s3:
                    coverage_ratio = (len(available_proctors) / room_count) if room_count > 0 else 0
                    st.metric("Coverage Headroom", f"{coverage_ratio:.1f}x")

                if len(available_proctors) < room_count:
                    st.error(
                        f"⚠️ **PROCTOR DEFICIT WARNING:** This slot has only {len(available_proctors)} proctor(s) "
                        f"available, but {room_count} examination venues exist. Simultaneous exam assignments "
                        "will be constrained by supervisor availability."
                    )
                else:
                    st.success(
                        f"✅ **SUFFICIENT SUPERVISION:** {len(available_proctors)} proctor(s) available for {room_count} venues."
                    )

                if available_proctors:
                    st.markdown("##### Available Faculty List")
                    table_rows = [
                        {
                            "Proctor ID": p.id,
                            "Faculty Name": p.proctor_name,
                            "Max Quota": p.max_exams,
                            "Active": "Active ✅" if p.is_active else "Inactive",
                        }
                        for p in available_proctors
                    ]
                    st.dataframe(pd.DataFrame(table_rows), use_container_width=True, hide_index=True)
                else:
                    st.warning("No proctors are currently marked available for this time slot.")

    except Exception as exc:
        st.error(f"Failed to load proctor availability data: {exc}")

