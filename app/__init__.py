"""
Automated Exam Scheduling System
University of Hail — Graduation Project

Root application package containing modular layers:
- config: Configuration and database connection factories
- data: ITC-2007 parser, validators, and transformers
- models: Domain entities and data schemas
- repositories: Database abstraction and data access interfaces
- services: Application use cases and business workflow orchestration
- scheduling: Google OR-Tools CP-SAT formulation and solver interfaces
- validation: Operational, relational, and business rule validators
- ui: Streamlit user interface components, views, and helpers
- utils: Cross-cutting utilities including structured logging
"""

__version__ = "0.3.0"
