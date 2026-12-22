"""Independent Chrome exercise of the built web client over loopback TLS.

Run with the API venv. The browser driver runs in a separate interpreter with
Playwright installed. Only synthetic identities in qualivern_test are used.
"""

import json
import os
import re
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://localhost:8443"
OUT = ROOT / ".local/evidence"
SIZES = [(360, 800), (390, 844), (768, 1024), (1024, 768), (1366, 768), (1920, 1080), (1440, 950)]


def exercise():
    from playwright.sync_api import sync_playwright

    inputs = json.load(sys.stdin)
    OUT.mkdir(parents=True, exist_ok=True)
    results = []
    overflows = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        print("Chrome", browser.version, flush=True)
        # Local certificate only. The isolated test context blocks all external requests.
        context = browser.new_context(ignore_https_errors=True, has_touch=True, color_scheme="light")
        context.route("**/*", lambda route: route.continue_() if
                      route.request.url.startswith(ORIGIN + "/") else route.abort())
        page = context.new_page()
        page.set_default_timeout(6500)
        errors = []
        page.on("pageerror", lambda e: errors.append(type(e).__name__))

        def button(name):
            return page.get_by_role("button", name=name, exact=True).first

        def link(name):
            return page.get_by_role("link", name=name, exact=True).first

        def visible(text):
            page.get_by_text(text, exact=True).first.wait_for()

        def snapshot(screen, sizes=SIZES):
            # Exercise each state at all four SRS widths and at a narrow reflow width.
            sizes = sorted(set(sizes) | {SIZES[i] for i in (0, 2, 4, 5)} | {(320, 720)})
            for width, height in sizes:
                page.set_viewport_size(dict(width=width, height=height))
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(180)
                page.evaluate("window.scrollTo(0, 0)")
                actual = page.evaluate("document.documentElement.scrollWidth")
                assert actual <= width, (screen, width, actual)
                page.screenshot(path=OUT / f"{screen}-{width}.png", full_page=True,
                                animations="disabled")
                row = {"screen": screen, "width": width, "height": height, "scrollWidth": actual}
                if width == 768:
                    # Exercise text enlargement separately from viewport changes.
                    root = page.locator("html")
                    old = root.evaluate("node => node.style.fontSize")
                    try:
                        root.evaluate("node => node.style.fontSize = '200%'")
                        zoomed = root.evaluate("node => [node.scrollWidth, getComputedStyle(node).fontSize]")
                        assert zoomed[1] == "32px"
                        if zoomed[0] > width:
                            elements = page.evaluate("""() => Array.from(document.querySelectorAll('body *'))
                                .filter(el => el.getBoundingClientRect().right > innerWidth &&
                                    !el.closest('.report-table')).slice(0, 5).map(el => el.tagName + '.' + el.className)""")
                            overflows.append((screen, zoomed[0], elements))
                            print("Text overflow", overflows[-1], flush=True)
                        row["doubleTextScrollWidth"] = zoomed[0]
                    finally:
                        root.evaluate("(node, value) => node.style.fontSize = value", old)
                results.append(row)
            page.set_viewport_size(dict(width=1440, height=950))
            print("Checked", screen, [w for w, _ in sizes], flush=True)

        def login(password, email=None):
            page.locator("#email").fill(email or inputs["email"])
            page.locator("#password").fill(password)
            button("Sign in").tap()

        try:
            page.goto(ORIGIN + "/", wait_until="networkidle")
            visible("Sign in to Qualivern")
            if "--reopen" in sys.argv:
                login(inputs["tester_password"], inputs["tester_email"])
                page.get_by_text("Review workspace", exact=True).first.click()
                link("Reports").click()
                link("RPT-3").click()
                table = page.get_by_role("table", name="Automated attempts")
                table.wait_for()
                assert table.locator("tbody tr").count() == 5
                link("Execution").click()
                page.get_by_text("Original job ", exact=False).first.wait_for()
                assert page.get_by_text("Attempt 1 · failed", exact=False).count() == 1
                button("View screenshot").click()
                page.get_by_role("img", name="Failed checkout step").wait_for()
                button("Sign out").click()
                visible("Sign in to Qualivern")
                assert not errors, errors
                print("Frozen report, five attempts and protected evidence verified after API restart.")
                return
            for name in ("Google", "GitHub"):
                assert button("Continue with " + name).is_disabled()
            snapshot("login")
            page.set_viewport_size(dict(width=360, height=800))
            login("synthetic wrong password")
            visible("Sign-in failed. Check your email address and password.")
            assert page.locator("#password").input_value() == ""
            login(inputs["password"])
            visible("Review workspace")
            page.set_viewport_size(dict(width=360, height=800))
            button("Open menu").click()
            menu = page.get_by_role("dialog", name="Main navigation")
            menu.wait_for()
            assert menu.evaluate("d => d.contains(document.activeElement)")
            page.keyboard.press("Escape")
            menu.wait_for(state="hidden")
            assert button("Open menu").evaluate("b => b === document.activeElement")
            snapshot("projects")
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Members").click()
            button("Edit access for Jamie").click()
            # D2: administrators assign independent reviewers. Jamie reviews Morgan's requirement later.
            page.locator("#role").select_option("independent_reviewer")
            button("Save access").click()
            page.locator("#role").wait_for(state="hidden")
            # D2: administrators assign testers too. Casey never writes or reviews, so Casey may test.
            button("Edit access for Casey").click()
            page.locator("#role").select_option("tester")
            button("Save access").click()
            page.locator("#role").wait_for(state="hidden")
            button("Edit access for Jamie").wait_for()
            snapshot("members", [SIZES[1], SIZES[-1]])
            # M02: create, analyze, clarify and submit a requirement in the seeded workspace.
            link("Requirements").click()
            visible("No requirements yet")
            link("New requirement").click()
            page.locator("#req-title").fill("Fast payment confirmation")
            page.locator("#req-body").fill("As a shopper, I want to pay quickly. The payment page must load fast.")
            page.locator("#req-criteria").fill("Confirmation appears within 3 seconds, otherwise show a timeout")
            snapshot("requirement-new", [SIZES[0], SIZES[-1]])
            button("Create requirement").click()
            button("Analyze").click()
            page.get_by_text("Required", exact=False).first.wait_for()
            assert button("Submit for review").is_disabled()
            # Saving an answer creates a new revision. Locate each prompt again by its text.
            for term in ("quickly", "fast"):
                item = page.locator("li.question").filter(has_text=f'"{term}" has no measurable limit')
                item.get_by_text("Open · required", exact=True).wait_for()
                item.get_by_label("Clarification", exact=True).fill("Under 2 seconds on a 4G connection.")
                item.get_by_role("button", name="Answer", exact=True).click()
                item.get_by_text("Answered · required", exact=True).wait_for()
                item.locator(".answer").filter(has_text="Under 2 seconds on a 4G connection.").wait_for()
            button("Analyze again").click()
            page.wait_for_load_state("networkidle")
            button("Submit for review").click()
            page.get_by_text("Its clauses and spans are frozen.", exact=False).wait_for()
            visible("Awaiting review")
            snapshot("requirement")
            link("Requirements").click()
            visible("Fast payment confirmation")
            snapshot("requirements", [SIZES[0], SIZES[2], SIZES[-1]])
            link("Projects").click()
            link("New project").click()
            page.locator("#project-name").fill("Mobile checkout")
            page.locator("#description").fill("Review mobile checkout across browsers and devices.")
            snapshot("create", [SIZES[0], SIZES[-1]])
            button("Create project").click()
            visible("Mobile checkout")
            snapshot("dashboard")
            link("Project settings").click()
            page.locator("#project-name").fill("Checkout QA")
            button("Save changes").click()
            visible("Project settings saved.")
            page.reload()
            page.locator("#project-name").wait_for()
            assert page.locator("#project-name").input_value() == "Checkout QA"
            snapshot("settings", [SIZES[0], SIZES[-1]])
            link("Appearance settings").click()
            preview = page.locator(".preview-board")
            for mode in ("system", "light", "dark"):
                page.locator(f'label:has(input[name="mode"][value="{mode}"])').first.click()
                colors = []
                for scheme in ("light", "dark"):
                    page.emulate_media(color_scheme=scheme)
                    colors.append(preview.evaluate("node => getComputedStyle(node).backgroundColor"))
                assert (colors[0] != colors[1]) == (mode == "system"), (mode, colors)
            page.emulate_media(color_scheme="light")
            for name, value in (("mode","dark"), ("accent","teal"), ("background","soft_tint")):
                page.locator(f'label:has(input[name="{name}"][value="{value}"])').first.tap()
            button("Save preferences").tap()
            visible("Preferences saved.")
            page.reload()
            page.locator('input[name="mode"][value="dark"]:checked').wait_for(state="attached")
            for value in ("teal","soft_tint"):
                assert page.locator(f'input[value="{value}"]').is_checked()
            snapshot("appearance")
            link("Sign-in methods").click()
            page.wait_for_load_state("networkidle")
            snapshot("account", [SIZES[1], SIZES[-1]])
            page.set_viewport_size(dict(width=390, height=844))
            button("Open menu").tap()
            link("Projects").tap()
            visible("Checkout QA")
            button("Sign out of workspace").tap()
            visible("Sign in to Qualivern")
            page.reload()
            visible("Sign in to Qualivern")
            assert "Checkout QA" not in page.locator("body").inner_text()
            # FR-M02.06 and FR-M02.07: the independent reviewer confirms the rule and approves.
            page.set_viewport_size(dict(width=1440, height=950))
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Requirements").click()
            page.get_by_text("Fast payment confirmation", exact=True).first.click()
            page.get_by_role("heading", name="Independent review").wait_for()
            assert not page.get_by_role("button", name="Edit", exact=True).count()
            page.locator("#decision-reason").fill("Limit matches the payment brief.")
            assert button("Approve revision 3").is_disabled()
            for index in (1, 2):
                page.locator(f"li.question:has(#rule-{index}-condition)").get_by_role(
                    "button", name="Classify as informal").click()
                page.locator(f"#rule-{index}-condition").wait_for(state="detached")
            page.locator("#rule-3-condition").fill("Payment submitted")
            page.locator("#rule-3-consequence").fill("Show the confirmation")
            page.locator("#rule-3-otherwise").fill("Show a timeout")
            button("Confirm rule").click()
            visible("Rule confirmed")
            snapshot("review", [SIZES[0], SIZES[-1]])
            button("Approve revision 3").click()
            page.get_by_text("Revision 3 is approved and pinned", exact=False).wait_for()
            snapshot("approved", [SIZES[1], SIZES[-1]])
            # M03: the author generates rule examples from the approved revision.
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["password"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Requirements").click()
            page.get_by_text("Fast payment confirmation", exact=True).first.click()
            page.get_by_role("heading", name="Generate test cases").wait_for()
            page.get_by_label("Step size for", exact=False).fill("1")
            button("Generate").click()
            page.get_by_text("draft cases created", exact=False).wait_for()
            snapshot("generated", [SIZES[0], SIZES[-1]])
            page.get_by_role("link", name="REQ-1 boundary", exact=False).click()
            page.get_by_text("4 seconds", exact=False).first.wait_for()
            snapshot("case", [SIZES[0], SIZES[-1]])
            # M04: a clear attempt is evidence only. Change all three assertions and inspect history.
            button("Validate").click()
            visible("No blocking findings")
            assert button("Validate again").is_disabled()
            button("Edit").click()
            page.locator("#expected-0").fill("Send a receipt within 9 seconds")
            page.locator("#expected-1").fill("Show a helpful message")
            page.locator("#expected-2").fill("Show the confirmation after 4 seconds")
            page.locator("#claim-2").select_option("consequence")
            button("Save revision").click()
            page.get_by_text("This attempt is out of date", exact=False).wait_for()
            button("Validate again").click()
            visible("Blocked")
            visible("Values without a source: 9")
            visible("Held for a person")
            visible("Contradicted")
            button("All attempts").click()
            older = button("Attempt 1 · revision 1 · No blocking findings · out of date")
            older.wait_for()
            snapshot("validation")
            older.click()
            page.get_by_text("This attempt is out of date", exact=False).wait_for()
            page.get_by_text("Expected at validation: Rule is violated", exact=False).wait_for()
            assert button("Validate again").is_disabled()
            page.reload()
            visible("Blocked")
            visible("Draft")
            assert not button("Submit for review").count() and not button("Submit for assessment").count()
            link("Test cases").click()
            page.get_by_text("REQ-1 criterion 1", exact=False).first.wait_for()
            snapshot("cases", [SIZES[0], SIZES[-1]])
            # M05: compare an edited revision, cancel once, then approve as the independent reviewer.
            page.get_by_role("link", name="REQ-1 valid partition", exact=False).click()
            button("Edit").click()
            page.locator("#case-title").fill("Timely confirmation")
            button("Save revision").click()
            page.get_by_role("heading", name="Timely confirmation", exact=False).wait_for()
            button("Validate").click()
            visible("No blocking findings")
            button("Submit for review").click()
            visible("Submitted · revision 2")
            assert not button("Approve").count()
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Case reviews").click()
            page.locator("#queue-outcome").select_option("clear")
            visible("1 pending review")
            snapshot("review-queue", [SIZES[0], SIZES[-1]])
            page.get_by_role("link", name="Timely confirmation", exact=False).click()
            visible("Previous · revision 1")
            visible("Submitted · revision 2")
            assert button("Approve").is_disabled()
            page.locator("#review-reason").fill("Rule and expected confirmation match.")
            button("Approve").click()
            button("Cancel").click()
            button("Approve").click()
            button("Confirm approval").wait_for()
            snapshot("case-review")
            button("Confirm approval").click()
            visible("Approved by Jamie")
            link("Test cases").click()
            page.get_by_label("Filter by status").select_option("approved")
            page.get_by_role("link", name="Timely confirmation", exact=False).wait_for()
            assert page.locator(".record-list .record").count() == 1
            page.get_by_role("link", name="Timely confirmation", exact=False).click()
            visible("Review history")
            page.get_by_role("link", name="Revision 2 · Approved", exact=False).wait_for()
            # M06: the trace matrix shows the approved case, pending siblings and an uncovered criterion.
            link("Traceability").click()
            page.get_by_label("Trace totals").wait_for()
            totals = page.get_by_label("Trace totals").inner_text()
            assert "Approved\n1" in totals and "Stale\n0" in totals, totals
            visible("Approved by an independent reviewer on the current baseline.")
            assert page.get_by_role("button", name="Export").is_disabled()
            snapshot("trace")
            # M07: Casey assigns the approved case to themself, records every step and finishes the run.
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["tester_password"], inputs["tester_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Manual runs").click()
            library = page.get_by_role("list", name="Approved case revisions")
            library.get_by_text("Timely confirmation", exact=False).wait_for()
            assert library.get_by_role("checkbox").count() == 1
            library.get_by_role("checkbox").check()
            page.get_by_label("Tester", exact=True).select_option(label="Casey")
            snapshot("run-library", [SIZES[0], SIZES[-1]])
            page.get_by_role("button", name="Assign run (1)").click()
            page.get_by_role("heading", name="RUN-1").wait_for()
            steps = page.get_by_role("group", name=re.compile(r"^Record step \d+$"))
            count = steps.count()
            assert count >= 1, count
            for index in range(count):
                group = page.get_by_role("group", name=f"Record step {index + 1}")
                if index == 0:
                    group.get_by_label("Result").select_option("failed")
                    group.get_by_label("Actual result").fill("No confirmation after 9 seconds.")
                else:
                    group.get_by_label("Result").select_option("blocked")
                    group.get_by_label("Reason").fill("Payment sandbox unavailable.")
                group.get_by_role("button", name="Save result").click()
                page.get_by_role("group", name=f"Correct step {index + 1}").wait_for()
            button("Attach redacted status").click()
            page.get_by_text("Verified status receipt", exact=False).first.wait_for()
            # M09: Casey reports the failure, sets severity and priority, and confirms the defect.
            button("Report defect").click()
            page.get_by_role("heading", name="BUG-1").wait_for()
            assert page.get_by_role("button", name="Confirm defect").is_disabled()
            page.get_by_text("Source status receipt verified.", exact=False).first.wait_for()
            page.get_by_label("Summary").fill("Payment confirmation never appears")
            page.get_by_label("Severity").select_option("major")
            page.get_by_label("Priority").select_option("high")
            button("Save draft").click()
            page.wait_for_function("() => [...document.querySelectorAll('button')].some("
                                   "b => b.textContent === 'Confirm defect' && !b.disabled)")
            snapshot("defect-draft", [SIZES[0], SIZES[-1]])
            button("Confirm defect").click()
            page.get_by_text("Confirmed by", exact=True).wait_for()
            link("RUN-1").click()
            page.get_by_role("link", name="BUG-1").wait_for()
            button("Finish run").click()
            page.get_by_role("button", name="Finish run").wait_for(state="detached")
            outcome = "Failed"
            assert page.locator(".page-title .tag").inner_text() == outcome, outcome
            page.get_by_role("heading", name="Unresolved steps").wait_for()
            snapshot("run-finished", [SIZES[0], SIZES[-1]])
            link("Traceability").click()
            page.get_by_role("link", name="RUN-1").wait_for()
            page.get_by_role("link", name="BUG-1").wait_for()
            # M06 impact: Morgan changes the criterion from 3 to 5 seconds and submits it.
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["password"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Requirements").click()
            page.get_by_text("Fast payment confirmation", exact=True).first.click()
            button("Edit").click()
            page.locator("#req-criteria").fill("Confirmation appears within 5 seconds, otherwise show a timeout\n"
                                               "Confirmation shows the order number")
            button("Save new revision").click()
            button("Analyze").click()
            page.wait_for_load_state("networkidle")
            for term in ("quickly", "fast"):
                item = page.locator("li.question").filter(has_text=f'"{term}" has no measurable limit')
                if item.get_by_text("Open · required", exact=True).count():
                    item.get_by_label("Clarification", exact=True).fill("Under 2 seconds on a 4G connection.")
                    item.get_by_role("button", name="Answer", exact=True).click()
                    item.get_by_text("Answered · required", exact=True).wait_for()
            button("Analyze again").click()
            page.wait_for_load_state("networkidle")
            button("Submit for review").click()
            page.get_by_text("Its clauses and spans are frozen.", exact=False).wait_for()
            button("Sign out").click()
            visible("Sign in to Qualivern")
            # Jamie approves the new revision. The replacement baseline compares every case left behind.
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Requirements").click()
            page.get_by_text("Fast payment confirmation", exact=True).first.click()
            page.get_by_role("heading", name="Independent review").wait_for()
            for index in (1, 2):
                page.locator(f"li.question:has(#rule-{index}-condition)").get_by_role(
                    "button", name="Classify as informal").click()
                page.locator(f"#rule-{index}-condition").wait_for(state="detached")
            page.locator("#rule-3-condition").fill("Payment submitted")
            page.locator("#rule-3-consequence").fill("Show the confirmation")
            page.locator("#rule-3-otherwise").fill("Show a timeout")
            button("Confirm rule").click()
            visible("Rule confirmed")
            page.locator("#decision-reason").fill("The payment brief now allows 5 seconds.")
            page.get_by_role("button", name=re.compile(r"^Approve revision \d+$")).click()
            page.get_by_text("is approved and pinned", exact=False).wait_for()
            link("Traceability").click()
            page.get_by_label("Trace totals").wait_for()
            totals = page.get_by_label("Trace totals").inner_text()
            assert "Approved\n0" in totals and "Stale\n4" in totals, totals
            page.get_by_role("link", name="What changed when baseline 2", exact=False).click()
            page.get_by_label("Impact totals").wait_for()
            totals = page.get_by_label("Impact totals").inner_text()
            assert "Needs reconciliation\n6" in totals, totals
            snapshot("impact", [SIZES[0], SIZES[-1]])
            page.get_by_role("link", name="TC-2 step 1", exact=False).click()
            page.get_by_role("heading", name="Reconcile").wait_for()
            choice = page.locator("select[id^='map-']")
            choice.select_option(choice.locator("option", has_text="within 5 seconds").get_attribute("value"))
            page.locator("#reconcile-reason").fill("Same criterion with the raised limit.")
            button("Save mapping").click()
            page.get_by_role("heading", name="Reconciliation history").wait_for()
            assert not page.get_by_role("heading", name="Reconcile").count()
            snapshot("impact-detail", [SIZES[0], SIZES[-1]])
            button("Sign out").click()
            visible("Sign in to Qualivern")
            # Morgan rebases the reconciled case. It needs fresh validation and review afterwards.
            login(inputs["password"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Test cases").click()
            page.get_by_role("link", name="Timely confirmation", exact=False).click()
            visible("Out of date")
            page.get_by_role("button", name=re.compile(r"^Rebase onto revision \d+$")).click()
            page.get_by_text("Rebased", exact=False).first.wait_for()
            assert not page.get_by_role("button", name=re.compile(r"^Rebase onto")).count()
            # The earlier clear attempt cannot clear the rebased revision.
            page.get_by_text("This attempt is out of date", exact=False).wait_for()
            assert not button("Validate again").is_disabled()
            snapshot("rebased", [SIZES[0], SIZES[-1]])
            # M12: Morgan corrects the stale limit in the rebased case, then it is validated and approved on the
            # new baseline and rerun as a regression.
            button("Edit").click()
            page.locator("#expected-0").fill("Show the confirmation within 5 seconds")
            page.locator("#claim-0").select_option("consequence")
            button("Save revision").click()
            page.get_by_text("Revision 4", exact=False).first.wait_for()
            button("Validate again").click()
            visible("No blocking findings")
            button("Submit for review").click()
            page.get_by_text("Submitted · revision", exact=False).first.wait_for()
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Case reviews").click()
            page.get_by_role("link", name="Timely confirmation", exact=False).click()
            page.locator("#review-reason").fill("Rebased case still matches the criterion.")
            button("Approve").click()
            button("Confirm approval").click()
            visible("Approved by Jamie")
            link("Regression").click()
            affected = page.get_by_role("list", name="Affected cases")
            affected.get_by_text("Timely confirmation", exact=False).wait_for()
            page.locator("#scope-rationale").fill("Confirmation limit raised to 5 seconds.")
            snapshot("regression-candidates", [SIZES[0], SIZES[-1]])
            page.get_by_role("button", name="Freeze scope (1)").click()
            page.get_by_role("heading", name="REG-1").wait_for()
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["tester_password"], inputs["tester_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Regression").click()
            link("REG-1").click()
            page.get_by_role("option", name="Casey").wait_for(state="attached")
            page.get_by_label("Tester", exact=True).select_option(label="Casey")
            button("Create regression run").click()
            page.get_by_role("heading", name="RUN-2").wait_for()
            steps = page.get_by_role("group", name=re.compile(r"^Record step \d+$")).count()
            for index in range(steps):
                group = page.get_by_role("group", name=f"Record step {index + 1}")
                group.get_by_label("Result").select_option("passed")
                group.get_by_label("Actual result").fill("Confirmation appeared after 2 seconds.")
                group.get_by_role("button", name="Save result").click()
                page.get_by_role("group", name=f"Correct step {index + 1}").wait_for()
            button("Finish run").click()
            page.get_by_role("button", name="Finish run").wait_for(state="detached")
            link("REG-1").click()
            cases = page.get_by_role("list", name="Scope cases")
            cases.get_by_text("Fixed", exact=True).wait_for()
            snapshot("regression-scope", [SIZES[0], SIZES[-1]])
            # M10 read-only: facts only; no gate passes and no decision is offered without a release policy (D5).
            link("Readiness").click()
            visible("Release policy not approved. Score and decision are withheld.")
            gates = page.get_by_role("list", name="Gates").get_by_role("listitem")
            assert gates.count() == 8, gates.count()
            regression = gates.filter(has_text="Regression (M12)")
            regression.get_by_text("Evidence available", exact=True).wait_for()
            assert gates.filter(has_text="API testing (M11)").get_by_text("Unavailable", exact=True).count() == 1
            assert page.get_by_role("button", name=re.compile("approve|release|override", re.I)).count() == 0
            snapshot("readiness", [SIZES[0], SIZES[-1]])
            # M16 protected preview: frozen snapshot with planned and executed totals apart, no distribution (D7).
            link("Reports").click()
            visible("No previews")
            button("Freeze preview").click()
            page.get_by_role("heading", name="RPT-1 · Test summary").wait_for()
            page.get_by_role("table", name="Executed runs").get_by_role("link", name="RUN-2").wait_for()
            page.get_by_role("table", name="Planned cases").wait_for()
            assert page.get_by_role("button", name=re.compile("export|publish|download|share", re.I)).count() == 0
            assert not button("Save local summary").count()
            snapshot("report", [SIZES[0], SIZES[-1]])
            link("Execution").click()
            visible("No jobs yet.")
            snapshot("execution")
            button("Sign out").click()
            visible("Sign in to Qualivern")
            # D7: an administrator cannot export a colleague's preview.
            login(inputs["password"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Reports").click()
            link("RPT-1").click()
            page.get_by_role("heading", name="RPT-1 · Test summary").wait_for()
            assert button("Save local summary").count() == 0
            link("Reports").click()
            button("Freeze preview").click()
            page.get_by_role("heading", name="RPT-2 · Test summary").wait_for()
            snapshot("local-summary", [SIZES[0], SIZES[-1]])
            with page.expect_download() as saved:
                button("Save local summary").click()
            download = saved.value
            assert download.suggested_filename == "RPT-2.json"
            summary = json.loads(download.path().read_bytes())
            assert summary["code"] == "RPT-2" and summary["format"] == "qualivern-summary-v1"
            assert set(summary) == {"code", "format", "template", "createdAt", "baseline", "digest", "sections"}
            assert summary["sections"] and all(set(s) == {"key", "state", "figures"} for s in summary["sections"])
            assert all(term not in json.dumps(summary) for term in
                       ("Morgan", "Casey", "Jamie", "Timely confirmation", "@example.com", "Payment confirmation"))
            # Give the same baseline a second approved case compatible with the closed checkout fixture.
            link("Requirements").click()
            page.get_by_text("Fast payment confirmation", exact=True).first.click()
            page.get_by_role("checkbox", name="Negative").uncheck()
            page.get_by_role("checkbox", name="Boundary").uncheck()
            button("Generate").click()
            page.get_by_role("link", name="REQ-1 criterion 2", exact=False).first.click()
            button("Validate").click()
            visible("No blocking findings")
            button("Submit for review").click()
            visible("Submitted · revision 1")
            # FR-M11.01: change a completed tester's role and save a draft without a case or job.
            link("Members").click()
            button("Edit access for Casey").click()
            page.locator("#role").select_option("operator")
            button("Save access").click()
            page.locator("#role").wait_for(state="hidden")
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Case reviews").click()
            page.get_by_role("link", name="REQ-1 criterion 2", exact=False).first.click()
            page.locator("#review-reason").fill("The confirmation criterion explicitly requires the order number.")
            button("Approve").click()
            button("Confirm approval").click()
            visible("Approved by Jamie")
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["tester_password"], inputs["tester_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Execution").click()
            page.get_by_label("Local profile", exact=True).select_option("api")
            button("Save API draft").click()
            page.get_by_text("Private draft · API testing", exact=False).first.wait_for()
            page.reload()
            button("Use saved request").click()
            assert page.locator("#fixture").input_value() == "api"
            assert button("Queue run").is_disabled()
            visible("No jobs yet.")
            snapshot("request-draft")
            assert page.locator("#approved option").count() == 2

            def queue_profile(profile, count):
                page.locator("#fixture").select_option(profile)
                page.locator("#approved").select_option(index=1)
                button("Queue run").click()
                page.locator("section.panel h3").nth(count - 1).wait_for()

            def await_attempts(count):
                for _ in range(60):
                    if page.get_by_text(re.compile("^Finished ")).count() == count:
                        return
                    page.wait_for_timeout(400)
                    with page.expect_response(lambda r: r.request.method == "GET" and r.url.endswith("/execution")):
                        button("Refresh jobs").click()
                raise AssertionError("Dispatcher did not finish the expected attempts")

            for count, profile in enumerate(("api", "web", "headers", "web-moved"), 1):
                queue_profile(profile, count)
            await_attempts(4)
            assert page.get_by_text("Attempt 1 · passed", exact=False).count() == 3
            button("View screenshot").click()
            page.get_by_role("img", name="Failed checkout step").wait_for()
            snapshot("worker-evidence")
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["reviewer_password"], inputs["reviewer_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Execution").click()
            page.get_by_label("Review rationale").fill("Synthetic review. One control matches the payment label.")
            snapshot("locator-review", [SIZES[0], SIZES[-1]])
            button("Approve").click()
            page.get_by_label("Review rationale").wait_for(state="detached")
            button("Sign out").click()
            visible("Sign in to Qualivern")
            login(inputs["tester_password"], inputs["tester_email"])
            page.get_by_text("Review workspace", exact=True).first.click()
            link("Execution").click()
            button("Verify").click()
            await_attempts(5)
            assert page.get_by_text("Attempt 1 · passed", exact=False).count() == 4
            assert page.get_by_text("Attempt 1 · failed", exact=False).count() == 1
            snapshot("verification", [SIZES[0], SIZES[-1]])
            with page.expect_response(lambda r: r.url.endswith("/readiness") and r.status == 200) as response:
                link("Readiness").click()
            facts = response.value.json()
            assert facts["decision"]["state"] == "withheld" and facts["score"] is None
            assert facts["viewer"] == {"canDecide": False, "canOverride": False}
            blockers = {item["kind"]: item["count"] for item in facts["blockers"]}
            assert blockers["prior_confirmed_defects"] == 1 and blockers["failed_attempts"] == 1
            assert len(blockers) == len(facts["blockers"])
            visible("Release policy not approved. Score and decision are withheld.")
            for title in ("Web automation (M08)", "API testing (M11)", "Non-functional testing (M14)"):
                gates.filter(has_text=title).get_by_text("Evidence available", exact=True).wait_for()
            gates.get_by_text("No dedicated Android lab is configured.", exact=False).wait_for()
            snapshot("release-evidence")
            link("Reports").click()
            button("Freeze preview").click()
            page.get_by_role("heading", name="RPT-3 · Test summary").wait_for()
            assert page.get_by_role("table", name="Automated attempts").locator("tbody tr").count() == 5
            snapshot("summary", [SIZES[0], SIZES[-1]])
            button("Sign out").click()
            visible("Sign in to Qualivern")
            assert not errors, errors
            assert not overflows, overflows
            (OUT / "viewports.json").write_text(json.dumps(
                dict(browser=browser.version, screens=results, readiness={
                    "score": None, "decision": facts["decision"]["state"], "permissions": facts["viewer"],
                    "blockers": blockers, "gates": {g["key"]: g["state"] for g in facts["gates"]}}), indent=2), encoding="utf-8")
            print("Browser workflow passed.", flush=True)
        except Exception:
            page.screenshot(path=OUT / "failure.png", full_page=True)
            print("Failed at", page.url.partition("#")[2].split("?")[0], errors, flush=True)
            raise
        finally:
            browser.close()


def run():
    if not __debug__:
        raise SystemExit("Browser acceptance requires Python assertions.")
    started = datetime.now(UTC)
    receipt = OUT / "acceptance.json"
    receipt.unlink(missing_ok=True)
    import m01
    from sqlalchemy import create_engine, func, select, text
    from sqlalchemy.orm import Session
    sys.path.insert(0, str(m01.API))
    from app import models as m
    from app.core import INDEPENDENT, POLICY
    from app.security import hash_password

    for key in list(os.environ):
        if key.startswith("PG") or key in ("DATABASE_URL", "MIGRATION_DATABASE_URL"):
            del os.environ[key]
    with m01.cluster.connect() as admin:
        m01.cluster.identify(admin)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 8443))
    engine = create_engine(m01.environment("test", migration=True)["MIGRATION_DATABASE_URL"],
                           hide_parameters=True)
    uid, peer, tester, project_id = uuid4(), uuid4(), uuid4(), uuid4()
    email = f"qa-{uid.hex}@example.com"
    password = secrets.token_urlsafe(24)
    reviewer_email = f"qa-{peer.hex}@example.com"
    reviewer_password = secrets.token_urlsafe(24)
    tester_email = f"qa-{tester.hex}@example.com"
    tester_password = secrets.token_urlsafe(24)
    with Session(engine) as db, db.begin():
        assert db.scalar(text("SELECT current_database()")) == "qualivern_test"
        db.add_all([m.User(id=uid, display_name="Morgan"), m.User(id=peer, display_name="Jamie"),
                    m.User(id=tester, display_name="Casey")])
        db.flush()
        db.add_all([m.AuthIdentity(user_id=uid, email_normalized=email, password_hash=hash_password(password)),
                    m.AuthIdentity(user_id=peer, email_normalized=reviewer_email,
                                   password_hash=hash_password(reviewer_password)),
                    m.AuthIdentity(user_id=tester, email_normalized=tester_email,
                                   password_hash=hash_password(tester_password)),
                    m.Appearance(user_id=tester),
                    m.AccountGrant(user_id=uid, capability="create_project", policy_version=POLICY),
                    m.Appearance(user_id=uid), m.Appearance(user_id=peer),
                    m.Project(id=project_id, name="Review workspace", creator_id=uid,
                              description="Check role assignments and workspace permissions.",
                              governance_policy_id=INDEPENDENT, policy_version=POLICY)])
        db.flush()
        # Morgan also authors in the seeded workspace so the M02 flow can run.
        for user, roles in ((uid, ["member", "administrator", "author"]), (peer, ["member"]), (tester, ["member"])):
            member = m.Membership(user_id=user, project_id=project_id)
            db.add(member)
            db.flush()
            for role in roles:
                db.add(m.MembershipRole(membership_id=member.id, project_id=project_id,
                                        role=role, policy_version=POLICY))

    import start_local
    env = m01.environment("test")
    env.pop("QV_CHECKOUT_LAB", None)
    env["QV_FIXTURE_PYTHON"] = start_local.fixture_python()
    credentials = json.dumps(dict(email=email, password=password, reviewer_email=reviewer_email,
                                  reviewer_password=reviewer_password, tester_email=tester_email,
                                  tester_password=tester_password))
    try:
        with start_local.api_server(env), start_local.child(env, "app.automation", "--fixture-project", str(project_id)):
            subprocess.run(["py", "-3.13", str(Path(__file__).resolve()), "--driver"],
                           input=credentials, text=True, check=True)
        # Restart the API before the independent signed-in read. No browser session, cache or worker survives.
        with start_local.api_server(env):
            subprocess.run(["py", "-3.13", str(Path(__file__).resolve()), "--driver", "--reopen"],
                           input=credentials, text=True, check=True)
        with Session(engine) as db:
            assert db.scalar(select(m.Project.name).where(m.Project.creator_id == uid,
                                                          m.Project.id != project_id)) == "Checkout QA"
            assert db.scalar(select(m.Appearance.accent).where(m.Appearance.user_id == uid)) == "teal"
            assert db.scalar(select(m.MembershipRole.id).where(
                m.MembershipRole.project_id == project_id, m.MembershipRole.role == "independent_reviewer",
                m.MembershipRole.membership_id != select(m.Membership.id).where(
                    m.Membership.user_id == uid, m.Membership.project_id == project_id).scalar_subquery()))
            submitted = db.execute(select(m.RequirementVersion.revision, m.RequirementVersion.state).join(
                m.Requirement, m.Requirement.id == m.RequirementVersion.requirement_id).where(
                m.Requirement.project_id == project_id).order_by(m.RequirementVersion.revision)).all()
            assert submitted[-1].state == "approved" and len(submitted) >= 2, submitted
            codes = db.scalars(select(m.TestCase.code).where(m.TestCase.project_id == project_id)
                               .order_by(m.TestCase.code)).all()
            assert codes == [f"TC-{i}" for i in range(1, 7)], codes
            findings = db.execute(select(m.Validation.attempt, m.CaseVersion.revision, m.Validation.outcome,
                                         m.ValidationFinding.class_).join_from(
                m.Validation, m.CaseVersion, m.CaseVersion.id == m.Validation.case_version_id).join_from(
                m.Validation, m.ValidationFinding).where(m.Validation.project_id == project_id,
                                                        m.CaseVersion.category == "boundary")
                .order_by(m.Validation.attempt, m.ValidationFinding.ordinal)).all()
            assert findings == [(1, 1, "clear", "supported")] * 3 + [
                (2, 2, "blocked", kind) for kind in ("unsupported", "held", "contradicted")], findings
            decision = db.execute(select(m.CaseDecision.outcome, m.CaseDecision.snapshot_hash,
                                         m.CaseReview.snapshot_hash, m.Membership.user_id).join_from(
                m.CaseDecision, m.CaseReview).join_from(
                m.CaseDecision, m.Membership, m.Membership.id == m.CaseDecision.reviewer_id).where(
                m.CaseDecision.project_id == project_id)).all()
            # M05 approval of the first case, then M12 approval of the rebased revision; both by Jamie.
            assert len(decision) == 3 and all(
                row[0] == "approved" and row[1] == row[2] and row[3] == peer for row in decision), decision
            # M06: six comparisons at the replacement baseline, one mapping by Jamie, one rebased revision.
            assert db.scalar(select(func.count()).select_from(m.ImpactCheck).where(
                m.ImpactCheck.project_id == project_id, m.ImpactCheck.disposition == "unmapped")) == 6
            mapping = db.execute(select(m.ImpactReconciliation.decision, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.ImpactReconciliation.reviewer_id).where(
                m.ImpactReconciliation.project_id == project_id)).one()
            assert mapping == ("map", peer), mapping
            assert db.scalar(select(func.count()).select_from(m.CaseVersion).where(
                m.CaseVersion.project_id == project_id, m.CaseVersion.origin == "rebased")) == 1
            # M07: Casey's run is finished, every step has one result and none came from anyone else.
            run = db.execute(select(m.TestRun.outcome, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.TestRun.assigned_to).where(
                m.TestRun.project_id == project_id, m.TestRun.code == "RUN-1")).one()
            assert run.user_id == tester and run.outcome == "failed", run
            bug = db.execute(select(m.Defect.state, m.Defect.severity, m.Defect.priority, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.Defect.confirmed_by).where(m.Defect.project_id == project_id)).one()
            assert tuple(bug) == ("confirmed", "major", "high", tester), bug
            # M12: Jamie froze one affected case and Casey's regression run cites the scope.
            scope = db.execute(select(m.RegressionScope.id, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.RegressionScope.reviewer_id).where(
                m.RegressionScope.project_id == project_id)).one()
            assert scope.user_id == peer, scope
            assert db.scalar(select(func.count()).select_from(m.RegressionItem).where(
                m.RegressionItem.scope_id == scope.id, m.RegressionItem.decision == "included")) == 1
            assert db.scalar(select(m.TestRun.outcome).where(m.TestRun.scope_id == scope.id)) == "passed"
            # M16: both snapshots committed. Only the administrator exported their own.
            reports = db.execute(select(m.ReportSnapshot.template, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.ReportSnapshot.created_by).where(
                m.ReportSnapshot.project_id == project_id).order_by(m.ReportSnapshot.code)).all()
            assert reports == [("test_summary", tester), ("test_summary", uid), ("test_summary", tester)]
            assert db.scalars(select(m.AuditEvent.actor_id).where(
                m.AuditEvent.project_id == project_id, m.AuditEvent.action == "report.local_export",
                m.AuditEvent.outcome == "accepted")).all() == [uid]
            recorders = db.execute(select(m.StepResult.attempt, m.Membership.user_id).join(
                m.Membership, m.Membership.id == m.StepResult.recorded_by).where(
                m.StepResult.project_id == project_id)).all()
            assert recorders and all(row == (1, tester) for row in recorders), recorders
            assert db.scalar(select(m.MembershipRole.role).join(m.Membership).where(
                m.Membership.user_id == tester, m.Membership.project_id == project_id,
                m.MembershipRole.ended_at.is_(None), m.MembershipRole.role != "member")) == "operator"
            assert db.scalar(select(m.MembershipRole.id).join(m.Membership).where(
                m.Membership.user_id == tester, m.Membership.project_id == project_id,
                m.MembershipRole.ended_at.is_not(None), m.MembershipRole.role == "tester"))
            assert db.scalar(select(m.RequestDraft.profile).join(m.Membership).where(
                m.Membership.user_id == tester, m.RequestDraft.project_id == project_id)) == "api"
            attempts = db.execute(select(m.Execution, m.Attempt).join(m.Attempt).where(
                m.Execution.project_id == project_id).order_by(m.Attempt.finished)).all()
            assert len(attempts) == 5
            assert {job.profile: attempt.outcome for job, attempt in attempts} == {
                "web": "passed", "api": "passed", "headers": "passed", "web-moved": "failed", "web-verify": "passed"}
            assert all(job.created_at <= attempt.created_at <= attempt.finished for job, attempt in attempts)
            assert len({job.case_version_id for job, _ in attempts}) == 1
            assert len({job.binding["check"]["assertion"] for job, _ in attempts}) == 1
            assert db.scalar(select(m.Repair.decision).where(m.Repair.project_id == project_id)) == "approve"
            assert db.scalar(select(m.BaselineItem.requirement_version_id).join(m.Baseline).where(
                m.Baseline.project_id == project_id, m.Baseline.superseded_at.is_(None))) is not None
            assert db.scalar(select(m.Clarification.id).where(m.Clarification.project_id == project_id))
            assert not db.scalar(select(m.LoginSession.id).where(
                m.LoginSession.user_id == uid, m.LoginSession.revoked_at.is_(None)))
            proof = {
                "synthetic": True, "humanReview": False, "startedUtc": started.isoformat(),
                "completedUtc": datetime.now(UTC).isoformat(), "cases": codes,
                "apiRestart": True, "reopened": ["RPT-3", "five attempts", "failure screenshot"],
                "separateDbSession": True, "reviewDecisions": len(decision), "snapshots": len(reports),
                "acceptedLocalExports": 1, "caseVersionId": str(attempts[0][0].case_version_id),
                "assertionSha256": sha256(attempts[0][0].binding["check"]["assertion"].encode()).hexdigest(),
                "attempts": [{"profile": job.profile, "outcome": attempt.outcome,
                              "queued": job.created_at.isoformat(), "started": attempt.created_at.isoformat(),
                              "finished": attempt.finished.isoformat()} for job, attempt in attempts],
            }
        print("Commit visibility and logout verified from a separate database connection.")
    finally:
        # Only remove the test records belonging to the random IDs created above.
        cleanup(engine, uid, peer, tester)
        engine.dispose()

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    proof["revision"] = git("rev-parse", "HEAD")
    proof["dirty"] = bool(git("status", "--porcelain"))
    results = (OUT / "viewports.json").read_bytes()
    proof["viewportsSha256"] = sha256(results).hexdigest()
    proof["screenshotsSha256"] = {}
    for item in json.loads(results)["screens"]:
        name = f"{item['screen']}-{item['width']}.png"
        proof["screenshotsSha256"][name] = sha256((OUT / name).read_bytes()).hexdigest()
    receipt.write_text(json.dumps(proof, indent=2) + "\n", encoding="utf-8")


def cleanup(engine, uid, *peers):
    """Remove only the synthetic records owned by these QA accounts. run() has set the import path."""
    from sqlalchemy import select, text
    from sqlalchemy.orm import Session
    from app import models as m
    with Session(engine) as db, db.begin():
        assert db.scalar(text("SELECT current_database()")) == "qualivern_test"
        projects = select(m.Project.id).where(m.Project.creator_id == uid)
        versions = select(m.RequirementVersion.id).where(m.RequirementVersion.project_id.in_(projects))
        cases = select(m.CaseVersion.id).where(m.CaseVersion.project_id.in_(projects))
        attempts = select(m.Validation.id).where(m.Validation.project_id.in_(projects))
        impacts = select(m.ImpactCheck.id).where(m.ImpactCheck.project_id.in_(projects))
        for model in (m.RequestDraft, m.Artifact, m.Repair, m.Attempt, m.Execution, m.ReportSnapshot, m.Defect, m.StepResult, m.RunCase, m.TestRun, m.RegressionItem,
                      m.RegressionScope):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        db.query(m.ImpactLink).filter(m.ImpactLink.impact_id.in_(impacts)).delete(synchronize_session=False)
        db.query(m.ImpactReconciliation).filter(m.ImpactReconciliation.project_id.in_(projects)).delete(
            synchronize_session=False)
        db.query(m.ImpactCheck).filter(m.ImpactCheck.project_id.in_(projects)).delete(synchronize_session=False)
        for model in (m.CaseAssessment, m.CaseDecision, m.CaseReview):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        db.query(m.ValidationFinding).filter(m.ValidationFinding.validation_id.in_(attempts)).delete(
            synchronize_session=False)
        db.query(m.Validation).filter(m.Validation.project_id.in_(projects)).delete(synchronize_session=False)
        steps = select(m.TestStep.id).where(m.TestStep.case_version_id.in_(cases))
        checks = select(m.Assertion.id).where(m.Assertion.step_id.in_(steps))
        db.query(m.AssertionSource).filter(m.AssertionSource.assertion_id.in_(checks)).delete(synchronize_session=False)
        db.query(m.Assertion).filter(m.Assertion.step_id.in_(steps)).delete(synchronize_session=False)
        db.query(m.TestStep).filter(m.TestStep.case_version_id.in_(cases)).delete(synchronize_session=False)
        for model in (m.CaseVersion, m.TestCase, m.Generation):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        baselines = select(m.Baseline.id).where(m.Baseline.project_id.in_(projects))
        db.query(m.BaselineItem).filter(m.BaselineItem.baseline_id.in_(baselines)).delete(synchronize_session=False)
        for model in (m.RuleDecision, m.ReviewDecision):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        # Each baseline points to its predecessor, so delete the newest first.
        for baseline in db.scalars(select(m.Baseline.id).where(m.Baseline.project_id.in_(projects))
                                   .order_by(m.Baseline.sequence_no.desc())).all():
            db.query(m.Baseline).filter(m.Baseline.id == baseline).delete(synchronize_session=False)
        for model in (m.RequirementClause, m.AcceptanceCriterion):
            db.query(model).filter(model.requirement_version_id.in_(versions)).delete(synchronize_session=False)
        for model in (m.Clarification, m.RequirementQuestion, m.RequirementAnalysis, m.RequirementVersion,
                      m.Requirement):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        for model in (m.MembershipRole, m.Membership, m.AuditEvent, m.Receipt):
            db.query(model).filter(model.project_id.in_(projects)).delete(synchronize_session=False)
        for actor in (uid, *peers):
            db.query(m.AuditEvent).filter_by(actor_id=actor).delete()
            db.query(m.Receipt).filter_by(actor_id=actor).delete()
        db.query(m.Project).filter_by(creator_id=uid).delete()
        for model in (m.LoginSession, m.AccountGrant, m.Appearance, m.AuthIdentity):
            db.query(model).filter(model.user_id.in_([uid, *peers])).delete()
        db.query(m.User).filter(m.User.id.in_([uid, *peers])).delete()



def sweep():
    """Remove QA accounts left by interrupted runs: qa-<32 hex>@example.com on qualivern_test only.
    Pairs are found through the review workspace that one creates and the other joins."""
    import m01
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session
    sys.path.insert(0, str(m01.API))
    from app import models as m
    engine = create_engine(m01.environment("test", migration=True)["MIGRATION_DATABASE_URL"], hide_parameters=True)
    with Session(engine) as db:
        ids = db.scalars(select(m.AuthIdentity.user_id).where(
            m.AuthIdentity.email_normalized.regexp_match(r"^qa-[0-9a-f]{32}@example\.com$"))).all()
        owners = db.execute(select(m.Project.creator_id, m.Membership.user_id).join(
            m.Membership, m.Membership.project_id == m.Project.id).where(
            m.Project.creator_id.in_(ids), m.Membership.user_id.in_(ids), m.Membership.user_id != m.Project.creator_id)).all()
    pairs = sorted(set(owners))
    for uid, peer in pairs:
        cleanup(engine, uid, peer)
    leftover = set(ids) - {item for pair in pairs for item in pair}
    for uid in sorted(leftover):
        cleanup(engine, uid, uid)
    engine.dispose()
    print(f"Removed {len(pairs)} QA pair(s) and {len(leftover)} unpaired QA account(s).")


if __name__ == "__main__":
    exercise() if "--driver" in sys.argv else sweep() if "--sweep" in sys.argv else run()
