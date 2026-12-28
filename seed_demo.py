"""Create tables and load fictional demo data for local development."""

from app import create_app
from app.seed import seed_demo_data

app = create_app()
with app.app_context():
    created = seed_demo_data(reset=False)
    print(f"Demo seed complete: {created}")
