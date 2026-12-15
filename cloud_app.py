import os
import runpy
import streamlit as st
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
os.environ["DATABASE_URL"] = "sqlite:///data/exam_scheduler.db"

from sqlalchemy.orm import Session
from app.config import get_db_engine
from app.models import Base, Exam
from app.services.auth_service import AuthService, UserRole
from scripts.import_dataset import import_dataset

@st.cache_resource(show_spinner=False)
def initialize_database(password):
    engine = get_db_engine()
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        empty = session.query(Exam).count() == 0

    if empty:
        success, _ = import_dataset(engine=engine)
        if not success:
            raise RuntimeError("Dataset import failed")

    with Session(engine) as session:
        auth = AuthService(session)
        if not auth.get_user_by_username("admin"):
            auth.create_user(
                username="admin",
                email="admin@example.com",
                password=password,
                full_name="Administrator",
                role=UserRole.ADMIN
            )
            session.commit()

password = st.secrets.get("ADMIN_PASSWORD", "")

if len(password) < 16:
    st.error("Configure a secure administrator password.")
    st.stop()

initialize_database(password)
runpy.run_path("streamlit_app.py", run_name="__main__")
