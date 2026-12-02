# ruff: noqa: S311
# Synthetic dataset randomness must be reproducible.
"""Synthetic DS-01/02; these are never labelled gold datasets."""

import random
import unicodedata
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def commerce(seed: int = 20261201, count: int = 100) -> dict:
    """Supported M04 schemas. count<5 is the clean partition; larger sets add four faults."""
    rng = random.Random(seed)
    instant = "2026-12-01T00:00:00+0000"
    customers = [
        {
            "_id": f"c-{i:05}",
            "customerId": f"QH-CUST-{i:06}",  # M04 policy: 6 digits
            "fullName": f"Khách giả {i}",
            "emailAddress": f"customer{i}@example.test",
            "createdAt": instant,
            "currency": "VND",
            "status": "active",
        }
        for i in range(count)
    ]
    orders = [
        {
            "_id": f"o-{i:05}",
            "order_id": f"QH-ORDER-{i:05}",
            "customer_code": customers[i]["customerId"],
            "full_name": customers[i]["fullName"],
            "email": customers[i]["emailAddress"],
            "total_amount": rng.randint(1, 1000),
            "status": "IN_TRANSIT",
            "created_at": instant,
            "updated_at": instant,
        }
        for i in range(count)
    ]
    products = [
        {
            "_id": f"p-{i:05}",
            "listing_id": f"QH-LIST-{i:05}",
            "sku_id": f"QH-SKU-{i:05}",
            "channel": "QH-Web",
            "brand": "Synthetic",
            "color": "BLACK",
            "material": "COTTON",
            "size": "M",
            "age_group": "ADULT",
            "list_price": 1000,
            "currency": "VND",
            "status": "ACTIVE",
        }
        for i in range(10)
    ]
    faults = []
    if count >= 5:
        customers[1]["fullName"] = unicodedata.normalize("NFD", customers[0]["fullName"])
        customers[1]["customerId"] = customers[0]["customerId"]
        customers[1]["emailAddress"] = customers[0]["emailAddress"]
        orders[2]["created_at"] = "2026-99-99"
        orders[3]["total_amount"] = "invalid-number"
        customers[4].pop("customerId")
        faults = [
            {"collection": c, "index": i, "field": field, "fault": fault}
            for c, i, field, fault in [
                ("customers", 1, "/customerId", "duplicate"),
                ("orders", 2, "/created_at", "invalid_date"),
                ("orders", 3, "/total_amount", "invalid_type"),
                ("customers", 4, "/customerId", "missing_required"),
            ]
        ]
    return dict(
        customers=customers, orders=orders, product_listings=products, intentional_faults=faults
    )


def documents(destination: Path) -> dict[str, str]:
    from docx import Document
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    destination.mkdir(parents=True, exist_ok=True)
    text = "Tài liệu giả. Email: person@example.test. Chính sách hoàn tiền trong 30 ngày."
    (destination / "normal.txt").write_text(text, encoding="utf-8")
    (destination / "empty.txt").write_bytes(b"")
    (destination / "corrupt.pdf").write_bytes(b"not a PDF")
    doc = Document()
    doc.core_properties.created = datetime(2026, 12, 1, tzinfo=UTC)
    doc.core_properties.modified = datetime(2026, 12, 1, tzinfo=UTC)
    doc.add_paragraph(text)
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    with ZipFile(buffer) as original, ZipFile(destination / "normal.docx", "w") as canonical:
        for name in sorted(original.namelist()):
            info = ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.create_system = 0
            canonical.writestr(info, original.read(name))
    writer = PdfWriter()
    for index in range(3):
        page = writer.add_blank_page(width=595, height=842)
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})}
        )
        stream = DecodedStreamObject()
        paragraphs = [
            [
                "Refund policy for synthetic customers",
                "Customers may request a refund within thirty days after receiving an order.",
                "Keep the original receipt and ask the synthetic support team for authorization.",
                "Returned items are inspected before payment is sent to the original method.",
            ],
            [
                "Delivery and return procedures",
                "Customers should record the order identifier when requesting a return.",
                "Support provides a tracking reference and confirms the receiving warehouse.",
                "The refund policy applies to eligible unused items in their original packaging.",
            ],
            [
                "Warranty and refund evidence",
                "A return request includes the order receipt and a description of the defect.",
                "The synthetic review team records a reason for approval or rejection.",
                "All examples in this test document are artificial and contain no customer data.",
            ],
        ]
        commands = " ".join("(" + line + ") Tj 0 -18 Td" for line in paragraphs[index])
        stream.set_data(("BT /F1 12 Tf 72 720 Td " + commands + " ET").encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    with (destination / "normal.pdf").open("wb") as output:
        writer.write(output)
    writer.encrypt("synthetic-password")
    with (destination / "encrypted.pdf").open("wb") as output:
        writer.write(output)
    return {p.name: str(p) for p in sorted(destination.iterdir())}
