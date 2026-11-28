"""Create the demo login and load the sample Biology course.

    python -m backend.seed_demo              # demo user + sample course + 2 past attempts + a plan
    python -m backend.seed_demo --empty      # just the demo user, blank slate
"""
import argparse

from .config import DEMO_EMAIL, DEMO_PASSWORD
from .database import SessionLocal, ensure_demo_user, init_db
from .diagnostic import gap_report, load_sample_course
from .rag_engine import engine_name


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--empty", action="store_true", help="only create the demo user")
    args = ap.parse_args()

    init_db()
    with SessionLocal() as db:
        user = ensure_demo_user(db)
        print(f"Demo user ready: {DEMO_EMAIL} / {DEMO_PASSWORD}   (engine: {engine_name()})")
        if args.empty:
            return
        summary = load_sample_course(db, user, with_history=True)
        rep = gap_report(db, user)
        print(f"Loaded sample course: {summary['topics']} topics, {summary['mapped_questions']}/{summary['past_questions']} past questions mapped.")
        print("Gap report:", {k: v for k, v in rep["counts"].items()}, "| readiness:", rep["readiness_pct"], "%")


if __name__ == "__main__":
    main()
