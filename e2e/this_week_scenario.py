"""A tester's first run, on a phone (polish A4): the week that is already under way.

One person signs up at 390 px, creates a household, starts *this* week (the default when no week is open),
takes the typical home, enters 0 minutes for the days already past, generates, confirms and ticks a task of
today. It checks what the main scenario (week_scenario.py, which starts next week) never sees: the mid-week start,
the one-line week bar on a phone, and that the past days are treated as the hint says.

Needs the same as week_scenario.py. Run:  python e2e/this_week_scenario.py [base URL]
Screenshots go to e2e/out/tw-*.png. Never point it at real data.
"""
import datetime as dt
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent / "out"
RUN = str(int(time.time()))
PASSWORD = "scenario-password"
DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
TODAY = dt.date.today().weekday()
problems = []


def shot(page, name):
    page.wait_for_timeout(300)
    page.screenshot(path=OUT / f"tw-{name}.png", full_page=True)


OUT.mkdir(exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)
    page = browser.new_context(viewport={"width": 390, "height": 844}).new_page()
    page.on("console", lambda m: m.type == "error" and "status of 401" not in m.text
            and problems.append(f"console error on {page.url}: {m.text.splitlines()[0]}"))
    page.on("pageerror", lambda e: problems.append(f"pageerror on {page.url}: {e}"))

    page.goto(BASE)
    page.get_by_role("tab", name="Sign up").click()
    page.get_by_label("Your name").fill("Tess")
    page.get_by_label("Email").fill(f"tess.{RUN}@example.com")
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Create account").click()
    page.get_by_label("Household name").fill("Tester home")
    page.get_by_role("button", name="Create household").click()
    expect(page).to_have_url(f"{BASE}/")
    print("ok: signed up and created the household")

    # the week bar is one line on a phone
    bar = page.get_by_test_id("week-bar")
    assert bar.bounding_box()["height"] < 70, f"week bar is {bar.bounding_box()['height']} px high on a phone"
    shot(page, "1-dashboard")
    bar.get_by_role("button", name="Start the week").click()
    dialog = page.get_by_role("dialog")
    this_week = dialog.get_by_role("radio", name=re.compile("^This week"))
    expect(this_week).to_be_checked()
    expect(dialog.get_by_text("Nothing is planned on the days already past.")).to_be_visible()
    shot(page, "2-start-dialog")
    dialog.get_by_role("button", name="Start the week").click()
    expect(page).to_have_url(f"{BASE}/tasks")
    print("ok: started this week (the default)")

    page.get_by_role("button", name="Start with a typical home").click()
    expect(page.get_by_test_id("total")).not_to_contain_text("0 tasks")
    print("ok: typical home:", page.get_by_test_id("total").inner_text())

    page.goto(f"{BASE}/members")
    for day, name in enumerate(DAYS):                   # the days already past ask for nothing
        field = page.get_by_label(f"{name}, minutes")
        if day < TODAY:
            expect(field).to_have_count(0)
        else:
            field.fill("180")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_text("Saved.", exact=True)).to_be_visible()
    shot(page, "3-free-time")
    print(f"ok: free time saved; the {TODAY} days already past show as past")

    page.goto(f"{BASE}/plan")
    page.get_by_role("button", name="Generate plan").click()
    confirm = page.get_by_role("button", name=re.compile("^Confirm (plan|anyway)$"))
    impossible = page.get_by_text("No plan is possible this week")
    expect(confirm.or_(impossible).first).to_be_visible(timeout=20_000)
    shot(page, "4-plan")
    if impossible.is_visible():
        problems.append("the typical home gives no possible plan when started mid-week: " +
                        page.locator("main").inner_text()[:400].replace("\n", " | "))
    else:
        busy = page.get_by_text("A busy week").count() > 0
        print("ok: plan ready" + (" (a busy week)" if busy else ""))
        confirm.click()
        dialog = page.get_by_role("dialog")
        if dialog.count() and dialog.is_visible():
            dialog.get_by_role("button", name=re.compile("^Confirm")).click()
        expect(page.get_by_text("Plan confirmed").first).to_be_visible()
        print("ok: plan confirmed")

        page.goto(BASE + "/")
        expect(page.get_by_text("Your week")).to_be_visible()
        today = page.get_by_role("heading", name=re.compile("^Today, ")).locator("xpath=..")
        boxes = today.get_by_role("checkbox")
        if boxes.count():
            boxes.first.check()
            expect(page.get_by_text("done by you").first).to_be_visible()
            print("ok: ticked a task of today")
        else:
            print("note: nothing planned for today")
        shot(page, "5-running")
        expect(page.get_by_test_id("pending")).to_have_count(0)   # nothing was planned on the days already past
    browser.close()

if problems:
    print("\nPROBLEMS:\n" + "\n".join(problems))
    sys.exit(1)
print("this-week scenario passed")
