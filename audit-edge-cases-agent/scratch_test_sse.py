import os
import sys

sys.path.insert(0, os.path.abspath("."))

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.agent import root_workflow

session_service = InMemorySessionService()
session = session_service.create_session_sync(user_id="test_user", app_name="test")
runner = Runner(agent=root_workflow, session_service=session_service, app_name="test")

message = types.Content(role="user", parts=[types.Part.from_text(text="Hi!")])

try:
    events = list(
        runner.run(
            new_message=message,
            user_id="test_user",
            session_id=session.id,
        )
    )

    print("Total events:", len(events))
    for i, event in enumerate(events):
        print(f"Event {i}:")
        if hasattr(event, "model_dump"):
            print("  dump:", event.model_dump())
        else:
            print("  str:", str(event))
except Exception:
    import traceback

    traceback.print_exc()
