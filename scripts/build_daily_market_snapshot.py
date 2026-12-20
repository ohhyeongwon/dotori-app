"""Build and persist the daily market-report PNG for instant landing-page display."""

from datetime import datetime
from io import BytesIO
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, PngImagePlugin

from menu_data import KAKAO_CHAT_URL, get_today_market_report
from price_card import OVERALL_REPORT_SIZE, create_market_report_png


KST = ZoneInfo("Asia/Seoul")
OUTPUT_PATH = Path(__file__).resolve().parents[1] / "assets" / "market" / "last_successful.png"


def validate_report(report):
    items = [item for group in report["groups"] for item in group["items"]]
    sold_out = [
        item for item in items
        if item.get("availability_status") == "sold_out"
    ]
    unavailable = [
        item for item in items
        if item.get("kg_price") is None
        and item.get("availability_status") != "sold_out"
        and item.get("display_status") in {"현재 조회 불가", "연동 준비 중"}
    ]
    unresolved = [
        item for item in items
        if item.get("kg_price") is None
        and item.get("availability_status") != "sold_out"
        and item.get("display_status") not in {"현재 조회 불가", "연동 준비 중"}
    ]
    priced_count = sum(item.get("kg_price") is not None for item in items)
    healthy_count = priced_count + len(sold_out)

    print(
        "validation",
        {
            "items": len(items),
            "priced": priced_count,
            "sold_out": len(sold_out),
            "unavailable": len(unavailable),
            "unresolved": len(unresolved),
            "healthy": healthy_count,
        },
    )

    if len(items) != 58:
        raise RuntimeError(f"expected 58 configured items, got {len(items)}")
    if unresolved:
        raise RuntimeError(
            "unresolved items: "
            + ", ".join(str(item.get("item_id")) for item in unresolved)
        )
    if healthy_count < 50:
        raise RuntimeError(f"only {healthy_count} healthy items; preserving previous snapshot")

    return items


def render_groups(report):
    return [
        {
            "category_id": group["category_id"],
            "category_name": group["category_name"],
            "items": [
                {
                    key: item.get(key)
                    for key in (
                        "item_id",
                        "item_name",
                        "storage_status",
                        "kg_price",
                        "display_status",
                        "availability_status",
                    )
                }
                for item in group["items"]
            ],
        }
        for group in report["groups"]
    ]


def write_snapshot(png, generated_at, price_basis):
    output = BytesIO()
    with Image.open(BytesIO(png)) as image:
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("generated_at", generated_at.isoformat())
        metadata.add_text("price_basis", price_basis.isoformat())
        image.save(
            output,
            format="PNG",
            pnginfo=metadata,
            dpi=image.info.get("dpi", (300, 300)),
        )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_bytes(output.getvalue())


def main():
    print("daily market snapshot: querying live prices")
    report = get_today_market_report(None, include_live_prices=True)
    validate_report(report)

    price_basis = report.get("queried_at") or datetime.now(KST)
    if price_basis.tzinfo is None:
        price_basis = price_basis.replace(tzinfo=KST)
    else:
        price_basis = price_basis.astimezone(KST)

    png = create_market_report_png(
        "실시간 축산 도매 시세표",
        render_groups(report),
        queried_at=price_basis,
        canvas_size=OVERALL_REPORT_SIZE,
        kakao_chat_url=KAKAO_CHAT_URL,
    )

    generated_at = datetime.now(KST)
    write_snapshot(png, generated_at, price_basis)
    print(
        f"daily market snapshot written: {OUTPUT_PATH} "
        f"generated_at={generated_at.isoformat()} price_basis={price_basis.isoformat()}"
    )


if __name__ == "__main__":
    main()
