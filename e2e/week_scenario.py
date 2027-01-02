"""Browser scenario (block 7 of the CA3 coding plan): two people run one whole week in a real browser.

Eloi signs up and creates a household; Gisela joins it. Eloi sets the split (60 / 40), starts the week and adds
the tasks of the CA2 worked examples; both enter their free time. The first plan is impossible (the weekly shop
is pinned to Gisela on Saturday, when she isn't available), the quick fix opens the task, and the second plan is
overloaded (Eloi is away Monday to Wednesday): Eloi confirms it anyway. Both tick tasks (each only their own),
Eloi closes the week and both read the results. Any browser console error fails the scenario.

Accessibility (U9): axe-core checks the page at every screenshot (WCAG 2.1 A and AA; a serious or critical issue
fails the scenario). At the end Eloi goes through every page at phone (390 px) and tablet (768 px) width: the same
check, no sideways scrolling of the page, a title per page, and the skip link as the first Tab stop.

Needs: `pip install playwright` (it drives the installed Chrome), `npm install` in frontend/ (axe-core) and the
app running, e.g. on a throwaway database:
    TFG_DATABASE_URL=sqlite+aiosqlite:///scenario.db alembic upgrade head   (from backend/)
    TFG_DATABASE_URL=sqlite+aiosqlite:///scenario.db python -m uvicorn app.main:app --port 8000
Run:  python e2e/week_scenario.py [base URL]          Screenshots go to e2e/out/.
The accounts get a unique suffix, so it can run again on the same database. Never point it at real data.
"""
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent / "out"
RUN = str(int(time.time()))
PASSWORD = "scenario-password"
AXE = Path(__file__).resolve().parent.parent / "frontend" / "node_modules" / "axe-core" / "axe.min.js"
AXE_RUN = """async () => {
  const r = await axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] } })
  return r.violations.filter((v) => ['serious', 'critical'].includes(v.impact))
    .map((v) => `${v.id} (${v.impact}, ${v.nodes.length}x): ${v.help}. First: ${v.nodes[0].target.join(' ')}`)
}"""

problems = []


def step(text):
    print("ok:", text)


def watch(page):
    """Collect browser errors. A 401 on the first "who am I?" call, before logging in, is expected."""
    def on_console(m):
        if m.type == "error" and "status of 401" not in m.text:
            problems.append(f"console error on {page.url}: {m.text.splitlines()[0]}")
    page.on("console", on_console)
    page.on("pageerror", lambda e: problems.append(f"pageerror on {page.url}: {e}"))


def check_a11y(page, where):
    """axe-core on the page as it is now (U9): serious or critical WCAG 2.1 A / AA issues fail the scenario."""
    if not page.evaluate("() => !!window.axe"):
        page.add_script_tag(path=str(AXE))
    for issue in page.evaluate(AXE_RUN):
        problems.append(f"accessibility on {where} ({page.url}): {issue}")


def shot(page, name):
    page.wait_for_timeout(300)
    check_a11y(page, name)
    page.screenshot(path=OUT / f"{name}.png", full_page=True)


def sign_up(page, name, email):
    page.goto(BASE)
    page.get_by_role("tab", name="Sign up").click()
    page.get_by_label("Your name").fill(name)
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Create account").click()
    expect(page).to_have_url(f"{BASE}/household/setup")


def nav(page, name):
    """Go to a page with the main navigation (the sidebar at this window size)."""
    page.get_by_role("navigation", name="Main").get_by_role("link", name=name, exact=True).click()


def set_free_time(page, minutes, old_address=False):
    if old_address:                            # the address before U1 still works: it redirects
        page.goto(f"{BASE}/week/availability")
        expect(page).to_have_url(f"{BASE}/members")
    else:
        nav(page, "Members & free time")
    for day, value in zip(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"), minutes):
        page.get_by_label(f"{day}, minutes").fill(str(value))
    page.get_by_role("button", name="Save for this week").click()
    expect(page.get_by_text("Free time saved for this week.")).to_be_visible()


def add_task(page, name, minutes, every_day, days=None, pinned_to=None):
    page.get_by_role("button", name="New task").click()
    dialog = page.get_by_role("dialog")
    # The dialog focuses Name itself once it has opened; typing before that can land the next field's text in Name.
    expect(dialog.get_by_label("Name")).to_be_focused()
    dialog.get_by_label("Name").fill(name)
    dialog.get_by_label("Duration").fill(str(minutes))
    if every_day:
        dialog.get_by_label("On every day selected below").check()
    if days is not None:                       # all 7 are selected by default: untick the others
        for i, d in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            if i not in days:
                dialog.get_by_text(d, exact=True).click()
    if pinned_to:
        dialog.get_by_label("Always done by").click(force=True)  # Vuetify covers the input with its field
        page.get_by_role("option", name=pinned_to).click()
    dialog.get_by_role("button", name="Add task").click()
    expect(page.get_by_role("dialog")).to_be_hidden()
    expect(page.get_by_role("rowheader", name=re.compile(f"^{name}"))).to_be_visible()


OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    eloi_ctx = browser.new_context(viewport={"width": 1100, "height": 800})
    eloi = eloi_ctx.new_page(); watch(eloi)
    gisela_ctx = browser.new_context(viewport={"width": 1100, "height": 800})
    gisela = gisela_ctx.new_page(); watch(gisela)

    # --- household: Eloi creates it, Gisela joins
    sign_up(eloi, "Eloi", f"eloi.{RUN}@example.com")
    eloi.get_by_label("Household name").fill("Scenario home")
    eloi.get_by_role("button", name="Create household").click()
    expect(eloi).to_have_url(f"{BASE}/")
    nav(eloi, "Household")
    code = eloi.get_by_test_id("join-code").inner_text()
    sign_up(gisela, "Gisela", f"gisela.{RUN}@example.com")
    gisela.get_by_label("Join code").fill(code)
    gisela.get_by_role("button", name="Join household").click()
    expect(gisela.get_by_text("Scenario home", exact=True)).to_be_visible()
    step("Eloi created the household and Gisela joined it")

    # --- split 60 / 40 ± 5
    nav(eloi, "Members & free time")
    eloi.get_by_label("Eloi's share").fill("60")
    eloi.get_by_label("Gisela's share").fill("40")
    eloi.get_by_role("button", name="Save split").click()
    expect(eloi.get_by_text("Split saved.")).to_be_visible()
    step("split saved")

    # --- start the week, add the tasks of the CA2 worked examples
    bar = eloi.get_by_test_id("week-bar")
    expect(bar.get_by_text("No week planned yet")).to_be_visible()
    expect(gisela.get_by_test_id("week-bar").get_by_text("An admin starts the week")).to_be_visible()
    bar.get_by_role("button", name="Start the week").click()               # the week bar (U2)
    dialog = eloi.get_by_role("dialog")
    if dialog.get_by_role("radio").count():                                 # mid-week: this week or the next (B1)
        expect(dialog.get_by_role("radio", name=re.compile("^This week"))).to_be_checked()
        dialog.get_by_role("radio", name=re.compile("^Next week")).check()   # the scenario's dates: next Monday
    dialog.get_by_role("button", name="Start the week").click()
    expect(eloi).to_have_url(f"{BASE}/tasks")
    # U4: the first week offers a typical home; the scenario starts from scratch, with the worked example's tasks
    expect(eloi.get_by_role("button", name="Start with a typical home")).to_be_visible()
    add_task(eloi, "Cooking", 30, every_day=True)
    add_task(eloi, "Dishes", 15, every_day=True)
    add_task(eloi, "Laundry", 45, every_day=False)
    add_task(eloi, "Weekly shop", 60, every_day=False, days=[5], pinned_to="Gisela")
    expect(eloi.get_by_test_id("total")).to_have_text("4 tasks · 7 h in total")
    expect(eloi.get_by_test_id("recommended")).not_to_contain_text("Weekly shop")  # already in the week
    shot(eloi, "1-tasks")
    step("week started with 4 tasks (7 h)")

    # --- free time: Eloi away Monday to Wednesday, Gisela not on Saturday
    set_free_time(eloi, [0, 0, 0, 60, 60, 120, 120])
    set_free_time(gisela, [30, 30, 30, 30, 30, 0, 120], old_address=True)
    expect(eloi).to_have_url(f"{BASE}/members")
    eloi.reload()                                                    # U5: everyone's week in one table
    expect(eloi.locator("tbody tr", has_text="Gisela")).to_contain_text("4 h 30 min")
    shot(eloi, "1c-free-time")
    nav(eloi, "Dashboard")
    nav(gisela, "Dashboard")
    expect(eloi.get_by_text("Everything is ready to generate the plan.")).to_be_visible()
    expect(eloi.get_by_test_id("week-bar").get_by_text("ready to generate the plan")).to_be_visible()
    expect(gisela.get_by_role("link", name="Generate plan")).to_have_count(0)   # only admins generate
    step("both set their free time; only the admin can generate")

    # --- U6 sketch 5: the Plan page sums up the week before generating
    nav(eloi, "Plan")
    expect(eloi.get_by_test_id("summary-tasks")).to_contain_text("4 tasks · 7 h this week")
    expect(eloi.get_by_test_id("summary-time")).to_contain_text("Gisela")
    expect(eloi.get_by_role("img", name="Agreed split: Eloi 60 %, Gisela 40 %")).to_be_visible()
    shot(eloi, "1b-before-generating")

    # --- impossible week (S7), then the quick fix
    eloi.get_by_role("button", name="Generate plan").click()
    expect(eloi.get_by_text("No plan is possible this week")).to_be_visible(timeout=15_000)
    expect(eloi.get_by_text("Weekly shop (Sat, pinned to Gisela): Gisela is unavailable on Saturday")).to_be_visible()
    expect(eloi.get_by_role("button", name="Confirm plan")).to_have_count(0)
    shot(eloi, "2-impossible")
    eloi.get_by_role("link", name="Edit the task's days or pin").click()
    dialog = eloi.get_by_role("dialog")
    expect(dialog.get_by_label("Name")).to_have_value("Weekly shop")
    dialog.get_by_text("Sun", exact=True).click()                 # allow Sunday too
    dialog.get_by_role("button", name="Save").click()
    expect(eloi.get_by_role("dialog")).to_be_hidden()
    step("impossible week explained by name; the quick fix opened the task")

    # --- overloaded week (S6), confirmed anyway (decision 4)
    nav(eloi, "Dashboard")
    eloi.get_by_test_id("week-bar").get_by_role("link", name="Generate plan").click()
    expect(eloi.get_by_text("A busy week: the tasks")).to_be_visible(timeout=15_000)
    expect(eloi.get_by_text("Gisela: 15 min over on Mon, Tue and Wed, 45 min in total").first).to_be_visible()
    shot(eloi, "3-overloaded")
    nav(gisela, "Plan")                                             # members see it before it's confirmed
    expect(gisela.get_by_text("an admin of the household will confirm it")).to_be_visible()
    expect(gisela.get_by_role("button", name="Confirm anyway")).to_have_count(0)
    expect(eloi.get_by_test_id("metrics")).to_contain_text("The fairest plan possible")   # U6 sketch 6
    eloi.get_by_role("button", name="Confirm anyway").click()
    confirm = eloi.get_by_role("dialog")                             # U6 sketch 5.1: warnings and fixes
    expect(confirm.get_by_test_id("dialog-warnings")).to_contain_text("Gisela: 15 min over on Mon, Tue and Wed")
    expect(confirm.get_by_text("Add free time on the busy days")).to_be_visible()
    shot(eloi, "3b-confirm-anyway")
    confirm.get_by_role("button", name="Confirm anyway").click()
    expect(eloi.get_by_text("Plan confirmed on")).to_be_visible()
    step("overloaded plan shown with who is over and when; confirmed anyway")

    # --- running the week: each ticks only their own tasks
    nav(eloi, "Dashboard")
    expect(eloi.get_by_text("Your week")).to_be_visible()
    expect(eloi.get_by_text("The household week")).to_be_visible()                  # U3: everyone's tasks
    eloi.get_by_role("button", name="Only me").click()                             # the sketch's me / all
    expect(eloi.get_by_role("rowheader", name=re.compile("Gisela"))).to_have_count(0)
    eloi.get_by_role("button", name="Everyone").click()
    expect(eloi.get_by_role("rowheader", name=re.compile("Gisela"))).to_have_count(1)
    eloi.get_by_role("checkbox").first.check()
    expect(eloi.get_by_text("done by you")).to_have_count(1)
    nav(gisela, "Dashboard")
    gisela_tasks = gisela.get_by_role("checkbox")
    expect(gisela_tasks.first).to_be_visible()
    gisela_tasks.first.check()
    expect(gisela.get_by_text("done by you")).to_have_count(1)
    shot(gisela, "4-my-tasks")
    step("Eloi and Gisela each ticked one of their own tasks")

    # --- close the week (admin), results for both
    nav(eloi, "Plan")
    expect(eloi.get_by_text("Done so far")).to_be_visible()
    expect(eloi.get_by_test_id("week-bar").get_by_text("2 of 16 tasks done")).to_be_visible()

    # --- plan the next week while this one runs: the running week stays locked
    expect(gisela.get_by_role("button", name="Plan next week")).to_have_count(0)   # only admins start weeks
    eloi.get_by_test_id("week-bar").get_by_role("button", name="Plan next week").click()
    expect(eloi.get_by_role("dialog").get_by_text("This week keeps running.")).to_be_visible()
    eloi.get_by_role("dialog").get_by_role("button", name="Start the week").click()
    expect(eloi).to_have_url(f"{BASE}/tasks")
    picker = eloi.get_by_role("navigation", name="Choose the week")
    expect(picker.get_by_role("button", name=re.compile("^Next week"))).to_have_attribute("aria-pressed", "true")
    expect(eloi.get_by_text("Cooking").first).to_be_visible()                       # last week's tasks copied
    expect(eloi.get_by_role("button", name="New task")).to_be_visible()             # the next week takes edits
    expect(eloi.get_by_role("button", name="Start with a typical home")).to_have_count(0)  # not the first week
    expect(eloi.get_by_test_id("week-bar").get_by_text("2 of 16 tasks done")).to_be_visible()
    expect(eloi.get_by_test_id("week-bar-setup")).to_be_visible()                  # ... and has its own row
    picker.get_by_role("button", name=re.compile("^This week")).click()
    expect(eloi.get_by_role("button", name="New task")).to_have_count(0)            # the running one doesn't
    set_free_time(gisela, [30, 30, 30, 60, 60, 120, 120])                          # for the next week
    shot(eloi, "4b-next-week")
    step("next week started and prepared while this one runs; this one stays locked")
    nav(gisela, "Plan")
    expect(gisela.get_by_role("button", name="Close week")).to_have_count(0)   # only admins close
    eloi.get_by_test_id("week-bar").get_by_role("button", name="Close week").click()
    expect(eloi.get_by_role("dialog").get_by_text("still unticked")).to_be_visible()
    eloi.get_by_role("dialog").get_by_role("button", name="Close week").click()
    expect(eloi).to_have_url(re.compile(r"/results/\d+$"))
    expect(eloi.get_by_text("Missed tasks")).to_be_visible()
    expect(eloi.get_by_text("A busy week")).to_be_visible()
    shot(eloi, "5-results")
    nav(gisela, "Results")                                          # U7: every closed week (US26)
    expect(gisela).to_have_url(f"{BASE}/results")
    expect(gisela.get_by_text("Weeks in a row", exact=True)).to_be_visible()
    shot(gisela, "6-history")
    gisela.get_by_role("link", name=re.compile("^Week of")).first.click()
    expect(gisela).to_have_url(re.compile(r"/results/\d+$"))
    expect(gisela.get_by_text("Missed tasks")).to_be_visible()
    expect(gisela.get_by_test_id("week-bar-setup")).to_be_visible()   # the next week is now the one in course
    step("week closed from the week bar; both read the results; the next week carries on")

    # --- U9: every page at phone and tablet width
    pages = [("dashboard", "/", "Dashboard"), ("household", "/household", "Household"),
             ("members", "/members", "Members & free time"), ("tasks", "/tasks", "Tasks"), ("plan", "/plan", "Plan"),
             ("results", "/results", "Results")]
    for width, label in ((390, "phone"), (768, "tablet")):
        found = len(problems)
        ctx = browser.new_context(viewport={"width": width, "height": 844})
        page = ctx.new_page(); watch(page)
        page.goto(BASE)
        page.get_by_label("Email").fill(f"eloi.{RUN}@example.com")
        page.get_by_label("Password").fill(PASSWORD)
        page.get_by_role("button", name="Log in").last.click()
        expect(page).to_have_url(f"{BASE}/")
        for name, path, title in pages:
            page.goto(BASE + path)
            expect(page).to_have_title(f"{title} · Equity tasks")
            expect(page.get_by_role("heading", level=1)).to_be_visible()
            page.wait_for_load_state("networkidle")
            overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
            if overflow > 1:
                problems.append(f"{label}: {path} scrolls sideways by {overflow} px")
            shot(page, f"{label}-{name}")
        page.keyboard.press("Tab")                                   # skip link first, then into the page
        expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#main-content")).to_be_focused()
        ctx.close()
        if len(problems) == found:
            step(f"every page at {label} width ({width} px): no serious accessibility issues, no sideways scrolling")
        else:
            print(f"FAILED: every page at {label} width ({width} px): see the problems at the end")

    # --- U8: the household page. Gisela picks a colour and leaves; Eloi makes a new code and deletes it all
    nav(gisela, "Household")
    gisela.get_by_role("radio", name="teal").click()
    expect(gisela.get_by_text("Colour saved.")).to_be_visible()
    expect(gisela.get_by_role("radio", name="teal")).to_have_attribute("aria-checked", "true")
    shot(gisela, "7-household")
    gisela.get_by_role("button", name="Leave the household").click()
    gisela.get_by_role("dialog").get_by_role("button", name="Leave").click()
    expect(gisela).to_have_url(f"{BASE}/household/setup")
    nav(eloi, "Household")
    expect(eloi).to_have_url(f"{BASE}/household")
    eloi.reload()                                                    # Gisela left meanwhile
    expect(eloi.get_by_test_id("identity")).to_contain_text("1 member")
    old_code = eloi.get_by_test_id("join-code").inner_text()
    eloi.get_by_role("button", name="Make a new code").click()
    eloi.get_by_role("dialog").get_by_role("button", name="Make a new code").click()
    expect(eloi.get_by_test_id("join-code")).not_to_have_text(old_code)
    eloi.get_by_role("button", name="Delete the household").click()
    dialog = eloi.get_by_role("dialog")
    dialog.get_by_label("Type Scenario home to confirm").fill("Scenario home")
    dialog.get_by_role("button", name="Delete for everyone").click()
    expect(eloi).to_have_url(f"{BASE}/household/setup")
    step("Gisela chose a colour and left; Eloi made a new join code and deleted the household")

    browser.close()

if problems:
    print("\n".join(problems))
    sys.exit(1)
print("scenario passed: no console errors, no serious accessibility issues")
