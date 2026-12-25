from datetime import date
from unittest.mock import patch

import build


def test_build_calls_render_history_deploy(tmp_path):
    today = date(2026, 5, 20)
    with patch("build.render_module.render") as mock_render, \
         patch("build.history_module.build_history") as mock_history, \
         patch("build.deploy_module.deploy") as mock_deploy:
        build.run(today=today, build_dir=tmp_path, bucket="test-bucket")

    mock_render.assert_called_once_with(today=today, output_dir=tmp_path, weekly_only=False)
    mock_history.assert_called_once_with(today=today, bucket="test-bucket", output_dir=tmp_path, include_today=True)
    mock_deploy.assert_called_once_with(build_dir=tmp_path, bucket="test-bucket")


def test_build_order_is_render_history_deploy(tmp_path):
    call_order = []
    today = date(2026, 5, 20)

    with patch("build.render_module.render", side_effect=lambda **kw: call_order.append("render")), \
         patch("build.history_module.build_history", side_effect=lambda **kw: call_order.append("history")), \
         patch("build.deploy_module.deploy", side_effect=lambda **kw: call_order.append("deploy")):
        build.run(today=today, build_dir=tmp_path, bucket="test-bucket")

    assert call_order == ["render", "history", "deploy"]


def test_weekly_only_build_does_not_list_a_day_it_did_not_render(tmp_path, monkeypatch):
    monkeypatch.setenv("ENV", "prod")
    saturday = date(2026, 5, 23)
    with patch("build.history_module.list_s3_dates", return_value=[date(2026, 5, 22)]):
        build.run(today=saturday, build_dir=tmp_path, weekly_only=True, deploy=False)

    html = (tmp_path / "history.html").read_text()
    assert "/2026-05-22.html" in html
    assert "/2026-05-23.html" not in html
