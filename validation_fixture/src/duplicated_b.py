"""Second copy of a deliberately duplicated business logic block."""


def normalize_invoice_records_b(records: list[dict]) -> list[dict]:
    cleaned: list[dict] = []
    for record in records:
        raw_amount = float(record.get("amount", 0.0))
        tax_rate = float(record.get("tax_rate", 0.08))
        subtotal = round(raw_amount, 2)
        tax_amount = round(subtotal * tax_rate, 2)
        grand_total = round(subtotal + tax_amount, 2)
        customer = str(record.get("customer", "unknown")).strip().upper()
        cleaned.append(
            {
                "customer": customer,
                "subtotal": subtotal,
                "tax": tax_amount,
                "total": grand_total,
            }
        )
    return cleaned
