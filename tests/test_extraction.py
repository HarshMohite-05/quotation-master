import pytest

from extraction.field_mapper import map_raw_content_to_plant_equipment
from extraction.file_validation import validate_vendor_file


def test_file_validation():
    # Valid PDF
    valid_pdf_bytes = b"%PDF-1.4\nsome content..."
    ok, err = validate_vendor_file("quote.pdf", valid_pdf_bytes)
    assert ok is True
    assert err == ""

    # Invalid extension
    ok, err = validate_vendor_file("quote.exe", b"binary")
    assert ok is False
    assert "Unsupported file extension" in err

    # Empty file
    ok, err = validate_vendor_file("quote.pdf", b"")
    assert ok is False
    assert "empty" in err


def test_field_mapping_from_text():
    sample_text = """
    VENDOR OFFER
    Client: Sun Pharma Industries Ltd
    Site Location: Dahej, Gujarat
    Contact: Dr. Rajesh Shah (rajesh@sunpharma.com, +91 98250 11223)
    
    System: Reverse Osmosis (RO) Plant
    Design Capacity: 10000 LPH
    Raw Water TDS: 2000 ppm
    System Recovery: 70%
    Operating Pressure: 15 kg/cm2
    
    Vendor Bank Details:
    HDFC Bank A/c 50200012345678, IFSC: HDFC0000123
    Vendor Quotation No: VEN/2026/999
    Total Vendor Price: Rs. 14,50,000/-
    """

    res = map_raw_content_to_plant_equipment(
        filename="vendor_quote.pdf",
        full_text=sample_text,
        tables=[],
        method="direct_pdf",
    )

    cust = res["customer"]
    tech = res["technical"]

    assert "Sun Pharma" in cust["company_name"]
    assert "Dahej" in cust["city"]
    assert "rajesh@sunpharma.com" in cust["email"]
    assert "10000 LPH" in tech["capacity"]
    assert "Reverse Osmosis" in tech["plant_name"]
    assert "2000 ppm" in tech["design_parameters"]["raw_water_tds"]
    assert "70%" in tech["design_parameters"]["recovery_rate"]

    # Critical Rule: Vendor pricing must NOT be copied into customer prices!
    # Check that vendor bank and vendor prices are not mapped
    traces = res["traces"]
    for trace in traces:
        assert "14,50,000" not in str(trace.get("value"))
        assert "50200012345678" not in str(trace.get("value"))
