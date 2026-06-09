"""Test the 教师作业批改助手 web app UI."""
from playwright.sync_api import sync_playwright
import os

# 截图保存到 docs/screenshots/ 目录
SCREENSHOT_DIR = os.path.join(os.path.dirname(__file__), "..", "docs", "screenshots")
os.makedirs(SCREENSHOT_DIR, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page(viewport={"width": 1440, "height": 900})

    # 1. Navigate and wait
    page.goto("http://localhost:5000")
    page.wait_for_load_state("networkidle")

    # 2. Screenshot the full page
    screenshot_path = os.path.join(SCREENSHOT_DIR, "screenshot_main.png")
    page.screenshot(path=screenshot_path, full_page=False)
    print(f"Screenshot saved: {screenshot_path}")

    # 3. Check title
    title = page.locator("h1").first.inner_text()
    print(f"Title: {title}")
    assert "教师作业批改助手" in title, f"Title mismatch: {title}"

    # 4. Check subject buttons
    subjects = page.locator(".subject-btn").all()
    print(f"Subject buttons found: {len(subjects)}")
    for btn in subjects:
        print(f"  - {btn.inner_text().strip()}")
    assert len(subjects) == 3, f"Expected 3 subject buttons, got {len(subjects)}"

    # 5. Check model dropdown
    model_select = page.locator("#modelSelect")
    assert model_select.is_visible(), "Model dropdown not visible"
    options = model_select.locator("option").all()
    print(f"Model options: {len(options)}")
    for opt in options:
        print(f"  - {opt.inner_text()}")

    # 6. Check welcome message
    welcome = page.locator("#messageList").inner_text()
    assert "AI 作业批改助手" in welcome or "批改" in welcome, "Welcome message missing"
    print("Welcome message: OK")

    # 7. Check input area
    textarea = page.locator("#messageInput")
    send_btn = page.locator("#sendBtn")
    assert textarea.is_visible(), "Textarea not visible"
    assert send_btn.is_visible(), "Send button not visible"
    print("Input area: OK")

    # 8. Test subject switching - click 数学
    page.locator('.subject-btn[data-subject="math"]').click()
    page.wait_for_timeout(500)
    page.screenshot(path=os.path.join(SCREENSHOT_DIR, "screenshot_math.png"))
    print("Math subject selected: OK")

    # 9. Type a message and take screenshot (don't send)
    textarea.fill("请批改以下数学作业：\n1. 25 + 38 = 63\n2. 156 ÷ 12 = 13")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(SCREENSHOT_DIR, "screenshot_typed.png"))
    print("Message typed: OK")

    print("\nAll UI tests passed!")
    browser.close()
