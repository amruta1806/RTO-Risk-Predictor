import os, sys
from streamlit.testing.v1 import AppTest
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "src"))
from auth import ensure_demo, login
ensure_demo()
app = os.path.join(here, "app.py")

at = AppTest.from_file(app, default_timeout=180).run()
print("login screen: exceptions =", len(at.exception))
at.session_state["user"] = login("demo@rto.com", "demo123")
at.run()
print("logged in: exceptions =", len(at.exception), "| tabs =", len(at.tabs))
at.tabs[4].text_input[0].set_value("999999"); at.tabs[4].button[0].click(); at.run()
print("single order: exceptions =", len(at.exception))
at.tabs[5].slider[0].set_value(5); at.tabs[5].slider[1].set_value(0.1); at.tabs[5].button[0].click(); at.run()
print("live feed: exceptions =", len(at.exception))
b = [x for x in at.tabs[6].button if "Save policy" in x.label][0]; b.click(); at.run()
print("gatekeeper save: exceptions =", len(at.exception))
at.tabs[6].button[-1].click() if False else None
f = [x for x in at.tabs[6].button if "gatekeeper" in x.label.lower()]
if f: f[0].click(); at.run()
print("gatekeeper run: exceptions =", len(at.exception))
for lab in ["Send confirmation", "Simulate customer"]:
    x = [y for y in at.tabs[7].button if lab in y.label][0]; x.click(); at.run()
print("workflow: exceptions =", len(at.exception))
at.chat_input[0].set_value("Which pincodes should I avoid?").run()
print("copilot: exceptions =", len(at.exception), "| messages =", len(at.chat_message))
x = [y for y in at.tabs[10].button if "Build report" in y.label][0]; x.click(); at.run()
print("reports: exceptions =", len(at.exception))
for e in at.exception: print(e.value)
sys.exit(1 if at.exception else 0)
