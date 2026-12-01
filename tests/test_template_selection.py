from pathlib import Path
from documents.template_resolver import resolve_city_template


def test_mumbai_template_resolution():
    info = resolve_city_template("mumbai")
    assert info["city_key"] == "mumbai"
    assert info["label"] == "Mumbai"
    assert info["office_address"] == ""
    assert "mumbai" in info["seal_path"]
    assert info["template_exists"] == Path(info["template_path"]).is_file()
    assert info["seal_exists"] == Path(info["seal_path"]).is_file()
    assert "mumbai" in info["seal_path"].lower()


def test_ahmedabad_template_resolution():
    info = resolve_city_template("ahmedabad")
    assert info["city_key"] == "ahmedabad"
    assert info["label"] == "Ahmedabad"
    assert info["office_address"] == ""
    assert "ahmedabad" in info["seal_path"]
    assert info["template_exists"] == Path(info["template_path"]).is_file()
    assert info["seal_exists"] == Path(info["seal_path"]).is_file()
    assert "ahmedabad" in info["seal_path"].lower()
