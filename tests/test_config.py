"""First tiny test: the city config loads and uses Dhaka time."""

from openwindow.config import load_config


def test_city_config_uses_dhaka_timezone() -> None:
    city = load_config("city")
    assert city["name"] == "Dhaka"
    assert city["timezone"] == "Asia/Dhaka"


def test_city_coordinates_are_in_bangladesh() -> None:
    city = load_config("city")
    assert 20 < city["latitude"] < 27
    assert 88 < city["longitude"] < 93
