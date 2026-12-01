from datetime import date
import importlib
import pytest

from services.numbering import get_financial_year, generate_new_quotation_number


def test_financial_year_rollover():
    # Middle of FY
    assert get_financial_year(date(2026, 10, 6)) == "2026-27"
    # End of FY (31 March)
    assert get_financial_year(date(2027, 3, 31)) == "2026-27"
    # Start of new FY (1 April)
    assert get_financial_year(date(2027, 4, 1)) == "2027-28"
    # Leap year boundary
    assert get_financial_year(date(2028, 2, 29)) == "2027-28"
    assert get_financial_year(date(2028, 4, 1)) == "2028-29"


@pytest.fixture()
def db_session(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'num.db'}")
    import config.settings as s
    importlib.reload(s)
    import database.connection as c
    importlib.reload(c)
    c.init_schema()
    return c


def test_number_generation_sequence(db_session):
    num1 = generate_new_quotation_number("mumbai", dt=date(2026, 10, 6))
    assert num1 == "NWTS/26_27/001"

    num2 = generate_new_quotation_number("mumbai", dt=date(2026, 10, 6))
    assert num2 == "NWTS/26_27/002"

    num_ahm = generate_new_quotation_number("ahmedabad", dt=date(2026, 10, 6))
    assert num_ahm == "NWTS/26_27/003"

    # Next financial year starts sequence at 0001
    num_next_fy = generate_new_quotation_number("mumbai", dt=date(2027, 4, 1))
    assert num_next_fy == "NWTS/27_28/001"


def test_concurrent_reservations(db_session):
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: generate_new_quotation_number("mumbai", date(2026, 10, 6)), range(24)))
    assert len(set(results)) == 24
