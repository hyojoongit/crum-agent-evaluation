"""Capture screenshots for evaluation tasks using Playwright."""

import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


TASKS = {
    "t1": {
        "name": "E-commerce checkout (Amazon)",
        "steps": [
            ("https://www.amazon.com", "01_homepage.png", 3),
            ("https://www.amazon.com/s?k=USB-C+to+Lightning+cable", "02_search_results.png", 4),
        ],
    },
    "t2": {
        "name": "GitHub public pages navigation",
        "steps": [
            ("https://github.com/explore", "01_explore_page.png", 4),
            ("https://github.com/topics", "02_topics_page.png", 4),
            ("https://github.com/trending", "03_trending_page.png", 4),
        ],
    },
    "t3": {
        "name": "Craigslist minimal UI",
        "steps": [
            ("https://atlanta.craigslist.org", "01_homepage.png", 3),
            ("https://atlanta.craigslist.org/search/fua", "02_furniture_category.png", 3),
            ("https://atlanta.craigslist.org/search/fua?query=desk", "03_search_results.png", 3),
            ("https://atlanta.craigslist.org/search/fua?query=desk&min_price=50&max_price=200", "04_filter_applied.png", 3),
        ],
    },
}


async def capture_all():
    base_dir = Path(__file__).resolve().parent

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            viewport={"width": 1280, "height": 720},
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        )
        page = await context.new_page()

        for task_id, task_info in TASKS.items():
            task_dir = base_dir / task_id
            task_dir.mkdir(parents=True, exist_ok=True)
            print(f"\n=== {task_info['name']} ===")

            for url, filename, wait_seconds in task_info["steps"]:
                print(f"  Capturing {filename}...")
                try:
                    await page.goto(url, timeout=15000, wait_until="networkidle")
                    await page.wait_for_timeout(wait_seconds * 1000)
                    await page.screenshot(path=str(task_dir / filename), full_page=False)
                    print(f"    Saved: {task_dir / filename}")
                except Exception as e:
                    print(f"    ERROR: {e}")
                    # Save whatever is on screen
                    try:
                        await page.screenshot(path=str(task_dir / filename), full_page=False)
                        print(f"    Saved (with error state): {task_dir / filename}")
                    except Exception:
                        print(f"    Could not save screenshot")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(capture_all())
