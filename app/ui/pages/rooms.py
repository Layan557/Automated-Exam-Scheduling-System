"""
Room and Venue Management Screen
================================
University of Hail — Automated Exam Scheduling System
Week 10 Implementation

Provides examination hall / venue inspection, capacity configuration, penalty weighting,
and safe deletion via RoomService.
"""

import pandas as pd
import streamlit as st

from app.services.room_service import RoomService
from app.services.exceptions import (
    DependencyConflictError,
    EntityConflictError,
    EntityNotFoundError,
    ValidationError,
)
from app.ui.session import get_ui_db_session, is_admin


def render_rooms_page() -> None:
    """Renders the examination venue management interface."""
    st.title("🏛️ Examination Room & Venue Management")
    st.caption("Manage examination halls, classrooms, seating capacities, and room usage penalty weights.")
    st.markdown("---")

    admin_mode = is_admin()

    try:
        with get_ui_db_session() as session:
            room_svc = RoomService(session)
            rooms = room_svc.list_rooms()

            # Overview statistics
            col_stat1, col_stat2, col_stat3 = st.columns(3)
            with col_stat1:
                st.metric("Total Examination Halls", len(rooms))
            with col_stat2:
                total_seats = sum(r.capacity for r in rooms)
                st.metric("Total Simultaneous Seating", f"{total_seats:,} seats")
            with col_stat3:
                largest_hall = max((r.capacity for r in rooms), default=0)
                st.metric("Largest Venue Capacity", f"{largest_hall} seats")

            st.markdown("---")

            # Table of Rooms
            st.subheader("Registered Examination Venues")
            if rooms:
                table_data = [
                    {
                        "ID": r.id,
                        "Room Code": r.room_code,
                        "Seating Capacity": r.capacity,
                        "Usage Penalty Weight": r.penalty,
                    }
                    for r in sorted(rooms, key=lambda x: x.id)
                ]
                st.dataframe(pd.DataFrame(table_data), use_container_width=True, hide_index=True)
            else:
                st.warning("No examination venues registered in the database.")

            st.markdown("---")

            if admin_mode:
                tab_create, tab_edit, tab_delete = st.tabs(["➕ Add New Room", "✏️ Edit Room", "🗑️ Delete Room"])

                # 1. CREATE ROOM
                with tab_create:
                    st.subheader("Register New Examination Venue")
                    with st.form("create_room_form", clear_on_submit=True):
                        r_col1, r_col2 = st.columns(2)
                        with r_col1:
                            new_code = st.text_input("Venue Code *", placeholder="e.g. HALL-08").strip()
                            new_capacity = st.number_input("Seating Capacity *", min_value=1, max_value=2000, value=100, step=10)
                        with r_col2:
                            new_penalty = st.number_input(
                                "Usage Penalty Weight", min_value=0, max_value=1000, value=0, step=5,
                                help="Penalty applied when this room is assigned (SC6 Room Penalty minimization)."
                            )

                        submitted_create = st.form_submit_button("Create Venue", type="primary")
                        if submitted_create:
                            try:
                                created = room_svc.create_room(
                                    room_code=new_code,
                                    capacity=int(new_capacity),
                                    penalty=int(new_penalty),
                                )
                                session.commit()
                                st.success(f"Room '{created.room_code}' (Capacity: {created.capacity}) created successfully!")
                                st.rerun()
                            except (ValidationError, EntityConflictError) as err:
                                st.error(f"Validation Error: {err.message if hasattr(err, 'message') else str(err)}")
                            except Exception as exc:
                                st.error(f"Creation failed: {exc}")

                # 2. EDIT ROOM
                with tab_edit:
                    st.subheader("Edit Venue Seating Capacity & Penalty")
                    room_choices = {r.id: f"{r.room_code} (Capacity: {r.capacity})" for r in rooms}
                    if room_choices:
                        selected_edit_id = st.selectbox(
                            "Select Room to Edit",
                            options=list(room_choices.keys()),
                            format_func=lambda x: room_choices[x],
                            key="edit_room_select",
                        )
                        target_room = room_svc.get_room(selected_edit_id)

                        if target_room:
                            with st.form("edit_room_form"):
                                er_col1, er_col2 = st.columns(2)
                                with er_col1:
                                    edit_code = st.text_input("Room Code", value=target_room.room_code).strip()
                                    edit_capacity = st.number_input("Seating Capacity", min_value=1, max_value=2000, value=target_room.capacity, step=10)
                                with er_col2:
                                    edit_penalty = st.number_input("Usage Penalty", min_value=0, max_value=1000, value=target_room.penalty, step=5)

                                submitted_edit = st.form_submit_button("Save Changes", type="primary")
                                if submitted_edit:
                                    try:
                                        updated = room_svc.update_room(
                                            room_id=selected_edit_id,
                                            room_code=edit_code,
                                            capacity=int(edit_capacity),
                                            penalty=int(edit_penalty),
                                        )
                                        session.commit()
                                        st.success(f"Venue '{updated.room_code}' updated successfully!")
                                        st.rerun()
                                    except (ValidationError, EntityConflictError, EntityNotFoundError) as err:
                                        st.error(f"Update Error: {err}")
                                    except Exception as exc:
                                        st.error(f"Unexpected Error: {exc}")

                # 3. DELETE ROOM
                with tab_delete:
                    st.subheader("Delete Venue")
                    del_choices = {r.id: f"{r.room_code} (Cap: {r.capacity})" for r in rooms}
                    if del_choices:
                        selected_del_id = st.selectbox(
                            "Select Room to Delete",
                            options=list(del_choices.keys()),
                            format_func=lambda x: del_choices[x],
                            key="del_room_select",
                        )
                        del_room = room_svc.get_room(selected_del_id)

                        if del_room:
                            st.warning(f"⚠️ You are about to delete room **{del_room.room_code}**.")
                            confirm_del = st.checkbox(f"Confirm deletion of '{del_room.room_code}'", key="confirm_room_del")

                            if st.button("Delete Venue", type="primary", disabled=not confirm_del):
                                try:
                                    room_svc.delete_room(selected_del_id)
                                    session.commit()
                                    st.success(f"Room '{del_room.room_code}' deleted successfully.")
                                    st.rerun()
                                except DependencyConflictError as dep_err:
                                    st.error(f"Cannot Delete Room: {dep_err}")
                                except Exception as exc:
                                    st.error(f"Deletion failed: {exc}")
            else:
                st.info("ℹ️ **Assistant Mode:** Read-only access to venue catalog.")

    except Exception as exc:
        st.error(f"Failed to load room management data: {exc}")

