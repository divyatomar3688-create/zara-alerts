"""
Zara restock checker.

Checks specific product pages for a specific size, and sends a push
notification to your phone (via ntfy.sh) the moment that size is back in stock.

Meant to be run on a schedule (see .github/workflows/check-stock.yml),
but you can also run it locally:

    pip install playwright requests
    playwright install --with-deps chromium
    NTFY_TOPIC=your-secret-topic-name python check_stock.py
"""

import asyncio
import os
from playwright.async_api import async_playwright
import requests

NTFY_TOPIC = os.environ.get("NTFY_TOPIC")

PRODUCTS = [
    {
        "name": "Midi Dress with Lace Inserts",
        "url": "https://www.zara.com/in/en/midi-dress-with-lace-inserts-p02949022.html",
        "size": "L",
    },
    {
        "name": "Polka Dot Stand Collar Top",
        "url": "https://www.zara.com/in/en/polka-dot-stand-collar-top-p03067053.html",
        "size": "L",
    },
    {
        "name": "SOFT KNIT JUMPER",
        "url": "https://www.zara.com/in/en/soft-knit-jumper-p02142161.html?v1=495675018",
        "size": "S",
    },
]


def send_notification(title: str, message: str, url: str) -> None:
    if not NTFY_TOPIC:
        print("[NOTIFY - skipped, no NTFY_TOPIC set]", title, "-", message)
        return
    try:
        requests.post(
            f"https://ntfy.sh/{NTFY_TOPIC}",
            data=message.encode("utf-8"),
            headers={
                "Title": title,
                "Click": url,
                "Priority": "urgent",
                "Tags": "tada,shopping",
            },
            timeout=15,
        )
    except Exception as e:
        print(f"Failed to send notification: {e}")


async def check_product(page, product: dict) -> bool:
    """Returns True if the requested size appears to be purchasable."""
    await page.goto(product["url"], wait_until="networkidle", timeout=45000)

    # Try to open the size selector (button text/selector may need adjusting
    # if Zara changes their site markup - see README).
    for selector in [
        "button[data-qa-action='size-selector-open']",
        "button:has-text('Select size')",
        "button:has-text('ADD TO BASKET')",
    ]:
        try:
            await page.click(selector, timeout=4000)
            break
        except Exception:
            continue

    await page.wait_for_timeout(2000)

    size_label = product["size"]
    in_stock = False
    try:
        size_items = await page.query_selector_all(
            "li[data-qa-action='size-item'], button[data-qa-action='size-item']"
        )
        for item in size_items:
            text = (await item.inner_text()).strip()
            if text.split()[0] == size_label or text.startswith(size_label):
                disabled_attr = await item.get_attribute("aria-disabled")
                classes = (await item.get_attribute("class")) or ""
                if disabled_attr != "true" and "disabled" not in classes.lower():
                    in_stock = True
                break
    except Exception as e:
        print(f"  (error while reading size list: {e})")

    return in_stock


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
            )
        )

        for product in PRODUCTS:
            try:
                in_stock = await check_product(page, product)
                status = "IN STOCK ✅" if in_stock else "out of stock"
                print(f"{product['name']} (size {product['size']}): {status}")

                if in_stock:
                    send_notification(
                        f"🎉 Back in stock: {product['name']}",
                        f"Size {product['size']} is available now. Tap to grab it before it sells out again.",
                        product["url"],
                    )
            except Exception as e:
                print(f"Failed to check {product['name']}: {e}")

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
