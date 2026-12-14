"""Create the CDEBite management presentation as a PowerPoint file."""

from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


NAVY = RGBColor(20, 45, 78)
BLUE = RGBColor(49, 130, 206)
LIGHT = RGBColor(237, 242, 247)
WHITE = RGBColor(255, 255, 255)


def add_title(slide, title: str) -> None:
    box = slide.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.1), Inches(0.55))
    frame = box.text_frame
    frame.text = title
    frame.paragraphs[0].font.size = Pt(26)
    frame.paragraphs[0].font.bold = True
    frame.paragraphs[0].font.color.rgb = NAVY


def add_bullets(slide, bullets: list[str]) -> None:
    box = slide.shapes.add_textbox(Inches(0.8), Inches(1.2), Inches(11.8), Inches(5.7))
    frame = box.text_frame
    frame.clear()
    for index, text in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = text
        paragraph.level = 0
        paragraph.font.size = Pt(22)
        paragraph.font.color.rgb = NAVY
        paragraph.space_after = Pt(16)


def add_slide(prs: Presentation, title: str, bullets: list[str]) -> None:
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    add_title(slide, title)
    add_bullets(slide, bullets)


slides = [
    ("CDEBite Unified Data Platform", [
        "Consulting Data Engineer capstone",
        "Supabase, AWS S3, and Google Sheets",
        "Unified lake, warehouse, dbt, and management reporting",
    ]),
    ("Business problem", [
        "Profitability is split across payments, refunds, commissions, discounts, and courier costs",
        "Delivery delays lack reliable restaurant, courier, congestion, and dispatch attribution",
        "Marketing lacks trustworthy funnel and promotion repeat-use reporting",
        "Manual formats and late or duplicate data increase reconciliation friction",
    ]),
    ("Solution architecture", [
        "Python extraction package ingests all three source types",
        "Raw source data lands as metadata-rich Parquet",
        "DuckDB validates locally; Snowflake serves cloud analytics",
        "dbt builds trusted models under Airflow orchestration",
    ]),
    ("Data platform components", [
        "Watermark-based incremental Postgres extraction",
        "Manifest-based S3 telemetry extraction",
        "Snapshot extraction for operational sheets",
        "Snowflake/DuckDB loading and dbt transformations",
        "Retry, alert, and observability controls",
    ]),
    ("Unified data model", [
        "Dimensions: date, customer, restaurant, courier, promotion",
        "Facts: orders, items, payments, GPS deliveries, events, shifts, and support tickets",
        "Reporting: profitability, funnel, promotion, courier, restaurant, and delivery performance",
    ]),
    ("Trust and quality controls", [
        "Source presence checks",
        "Order amount and margin reconciliation",
        "Refund limit and delivery timeline validation",
        "Watermark overlap and key deduplication",
        "Late S3 partition and idempotent write handling",
    ]),
    ("Engineering reliability", [
        "Daily Airflow schedule with one active run",
        "Retries with exponential backoff and task limits",
        "DuckDB write serialization",
        "Docker deployment and Terraform infrastructure",
        "GitHub Actions CI/CD",
    ]),
    ("Business outcomes", [
        "Faster and more accurate contribution-margin reporting",
        "Clearer attribution of restaurant, courier, and network delays",
        "Promotion repeat-use and app-funnel visibility",
        "Traceable reconciliation from raw sources to reporting marts",
        "Repeatable and auditable reporting refreshes",
    ]),
    ("Recommendations", [
        "Assign source owners and freshness targets",
        "Standardize promotion and discount definitions",
        "Use consistent refund and dispute reason codes",
        "Standardize identifiers and timestamps at source",
        "Publish warehouse and data-quality cost dashboards",
        "Add BI semantic definitions over reporting marts",
    ]),
    ("Next 30 days", [
        "Complete live credential setup and Terraform apply",
        "Run live extraction and warehouse loads",
        "Validate production counts and freshness",
        "Publish dbt documentation and lineage",
        "Deliver reporting extracts or dashboards",
        "Record an operational handover",
    ]),
]


def main() -> None:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    for index, (title, bullets) in enumerate(slides):
        add_slide(prs, title, bullets)
        if index == 0:
            slide = prs.slides[0]
            for shape in slide.shapes:
                if getattr(shape, "text", "") == title:
                    shape.text_frame.paragraphs[0].font.size = Pt(34)

    output = Path("docs/CDEBite_Management_Presentation.pptx")
    output.parent.mkdir(parents=True, exist_ok=True)
    prs.save(output)
    print(output)


if __name__ == "__main__":
    main()
