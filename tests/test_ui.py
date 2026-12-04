import pytest

from ibl_forecast.ui import build_ui, make_handler


def test_handler_formats_prediction():
    handler = make_handler(lambda payload: (1650.0, "v1"))
    units, change, version = handler("Canned Tuna", "Port Louis", 51, 90, 85, True, 1500, 1400)
    assert units == "1,650 units"
    assert change == "+10.0% vs last week"
    assert version == "Model version: v1"


def test_handler_passes_clean_payload():
    seen = {}

    def fake(payload):
        seen.update(payload)
        return 100.0, "v1"

    make_handler(fake)("Pet Food", "Flacq", 3.0, 50, 260, False, 0, 0)
    assert seen["week_of_year"] == 3 and seen["promo"] == 0 and seen["lag_1"] == 0.0


def test_handler_wraps_errors():
    import gradio as gr

    def boom(payload):
        raise RuntimeError("Model not loaded yet")

    with pytest.raises(gr.Error):
        make_handler(boom)("Pet Food", "Flacq", 3, 50, 260, False, 10, 10)


def test_build_ui_returns_blocks():
    assert build_ui(lambda payload: (1.0, "v")) is not None


def test_ui_page_and_redirect(client):
    assert client.get("/ui/").status_code == 200
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/ui"


def test_ui_prediction_end_to_end(client):
    from ibl_forecast.api import _ui_predict

    units, version = _ui_predict(
        {"category": "Canned Tuna", "region": "Port Louis", "week_of_year": 51,
         "tourism_index": 90, "price_mur": 85, "promo": 0, "lag_1": 1500, "lag_4": 1400}
    )
    assert 500 < units < 5000 and version
