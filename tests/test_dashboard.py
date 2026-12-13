"""Exercise every screen on an offline warehouse without changing the user's build."""

from streamlit.testing.v1 import AppTest

from analytics_lab.warehouse import build


def test_dashboard_views(tmp_path, monkeypatch):
    from dashboard import common, store

    db = tmp_path / "fixture.duckdb"
    build(db)
    for module in (common, store):
        monkeypatch.setattr(module, "DB", db)
    for view in (
        "store.performance",
        "store.journey",
        "store.cohorts",
        "research.results",
        "research.planning",
        "research.lab",
        "research.cases",
    ):
        app = AppTest.from_string(
            f"from dashboard import store, research\n{view}()", default_timeout=40
        ).run()
        assert not app.exception, view
        if view == "research.planning":
            assert app.metric[0].value == "4,804"
            app.radio[0].set_value("Continuous outcome").run()
            assert not app.exception
        if view == "research.results":
            app.selectbox[0].select("Checkout form").run()
            assert not app.exception
        if view == "research.cases":
            app.radio[0].set_value("Personalization").run()
            assert not app.exception
