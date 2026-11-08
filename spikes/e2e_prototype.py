"""Drive the prototype end to end in headless Chrome and save screenshots for the report.

Needs: pip install playwright (Chrome installed), the server running on an EMPTY migrated database."""
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8000"
FIG = Path(__file__).resolve().parents[2] / "docs" / "figures"
PASSWORD = "correct-horse"

problems = []


def watch(page):
    page.on("console", lambda m: problems.append(f"console {m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: problems.append(f"pageerror: {e}"))


def sign_up(page, name, email):
    page.get_by_role("tab", name="Sign up").click()
    page.get_by_label("Your name").fill(name)
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Create account").click()


with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=True)

    # --- first person: sign up, create a household
    alex = browser.new_context(viewport={"width": 1100, "height": 720})
    page = alex.new_page(); watch(page)
    page.goto(BASE)
    expect(page).to_have_url(f"{BASE}/login")
    expect(page.get_by_role("heading", name="Equity tasks")).to_be_visible()
    page.wait_for_timeout(400)
    page.screenshot(path=FIG / "prototype_login.png")

    # wrong password on an account that doesn't exist -> visible error, no navigation
    page.get_by_label("Email").fill("nobody@example.com")
    page.get_by_label("Password").fill("wrong-password")
    page.get_by_role("button", name="Log in").last.click()
    expect(page.get_by_text("That email and password do not match.")).to_be_visible()
    print("ok: bad login shows an error")

    sign_up(page, "Eloi", "eloi@example.com")
    expect(page).to_have_url(f"{BASE}/household/setup")
    expect(page.get_by_text("Hi Eloi")).to_be_visible()
    page.wait_for_timeout(300)
    page.screenshot(path=FIG / "prototype_setup.png")
    print("ok: sign up leads to household setup")

    page.get_by_label("Household name").fill("Our home")
    page.get_by_role("button", name="Create household").click()
    expect(page.get_by_text("Invite someone")).to_be_visible()
    code = page.get_by_test_id("join-code").inner_text()
    assert len(code) == 8, code
    print("ok: household created, code", len(code), "chars")

    # the session survives a reload (cookie), and a deep link is handled by the SPA
    page.reload()
    expect(page.get_by_text("Invite someone")).to_be_visible()
    page.goto(f"{BASE}/some/unknown/page")
    expect(page).to_have_url(f"{BASE}/")
    print("ok: reload and deep link keep the session")

    # --- second person: wrong code, then the right one
    sam = browser.new_context(viewport={"width": 1100, "height": 720})
    page2 = sam.new_page(); watch(page2)
    page2.goto(BASE)
    sign_up(page2, "Gisela", "gisela@example.com")
    expect(page2).to_have_url(f"{BASE}/household/setup")
    page2.get_by_label("Join code").fill("NOPE1234")
    page2.get_by_role("button", name="Join household").click()
    expect(page2.get_by_text("No household has that code.")).to_be_visible()
    print("ok: wrong code shows an error")
    page2.get_by_label("Join code").fill(code.lower())
    page2.get_by_role("button", name="Join household").click()
    expect(page2.get_by_role("heading", name="Members")).to_be_visible()
    expect(page2.get_by_text("Invite someone")).to_have_count(0)
    expect(page2.locator(".v-list-item-title", has_text="Gisela")).to_be_visible()
    print("ok: partner joined, sees members, no join code")

    # --- back to the admin: both members are listed
    page.reload()
    expect(page.locator(".v-list-item-title", has_text="Gisela")).to_be_visible()
    page.wait_for_timeout(300)
    page.screenshot(path=FIG / "prototype_home.png")
    print("ok: admin sees the new member")

    # --- phone width: no horizontal scroll (NF5)
    phone = browser.new_context(viewport={"width": 390, "height": 780}, storage_state=alex.storage_state())
    page3 = phone.new_page(); watch(page3)
    page3.goto(BASE)
    expect(page3.get_by_text("Invite someone")).to_be_visible()
    overflow = page3.evaluate("document.documentElement.scrollWidth - window.innerWidth")
    print("phone horizontal overflow px:", overflow)

    # --- log out: the session is gone, the home page is protected
    page.get_by_role("button", name="Log out").click()
    expect(page).to_have_url(f"{BASE}/login")
    page.goto(BASE)
    expect(page).to_have_url(f"{BASE}/login")
    print("ok: logout ends the session")

    browser.close()

# A rejected login / wrong code is a 4xx the browser logs by itself: those are expected.
real = [x for x in problems if "400" not in x and "404" not in x and "401" not in x]
print("expected 4xx console lines:", len(problems) - len(real))
print("unexpected browser errors:", real or "none")
sys.exit(1 if real else 0)
