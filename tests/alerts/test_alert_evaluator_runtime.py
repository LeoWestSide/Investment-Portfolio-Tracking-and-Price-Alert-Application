
from unittest.mock import Mock, patch

import pytest

from backend.alerts import alert_evaluator_runtime


@patch.dict(
    "os.environ",
    {
        "AWS_REGION": "us-east-1",
        "ALERT_RULES_TABLE": "AlertRules",
        "LATEST_PRICES_TABLE": "LatestPrices",
        "ALERT_HISTORY_TABLE": "AlertHistory",
    },
    clear=True,
)
@patch("backend.alerts.alert_evaluator_runtime.boto3.resource")
@patch("backend.alerts.alert_evaluator_runtime.AlertEvaluationService")
def test_create_alert_evaluation_service(
    mock_service_class,
    mock_dynamodb_resource,
):
    dynamodb = Mock()
    mock_dynamodb_resource.return_value = dynamodb

    rules_table = Mock()
    prices_table = Mock()
    history_table = Mock()

    def get_table(name):
        return {
            "AlertRules": rules_table,
            "LatestPrices": prices_table,
            "AlertHistory": history_table,
        }[name]

    dynamodb.Table.side_effect = get_table

    expected_service = Mock()
    mock_service_class.return_value = expected_service

    result = alert_evaluator_runtime.create_alert_evaluation_service()

    mock_dynamodb_resource.assert_called_once_with(
        "dynamodb",
        region_name="us-east-1",
    )

    assert dynamodb.Table.call_count == 3

    mock_service_class.assert_called_once()

    kwargs = mock_service_class.call_args.kwargs

    assert kwargs["rules_repo"].table is rules_table
    assert kwargs["prices_repo"].table is prices_table
    assert kwargs["history_repo"].table is history_table

    assert result is expected_service


@pytest.mark.parametrize(
    "missing_variable",
    [
        "ALERT_RULES_TABLE",
        "LATEST_PRICES_TABLE",
        "ALERT_HISTORY_TABLE",
    ],
)
def test_create_service_rejects_missing_environment_variable(
    monkeypatch,
    missing_variable,
):
    monkeypatch.setenv("AWS_REGION", "us-east-1")

    for variable in (
        "ALERT_RULES_TABLE",
        "LATEST_PRICES_TABLE",
        "ALERT_HISTORY_TABLE",
    ):
        monkeypatch.delenv(variable, raising=False)

    monkeypatch.setenv(missing_variable, "")

    with patch(
        "backend.alerts.alert_evaluator_runtime.boto3.resource"
    ) as mock_resource:
        with pytest.raises(ValueError):
            alert_evaluator_runtime.create_alert_evaluation_service()

        mock_resource.assert_not_called()


def test_run_active_alert_evaluation():
    expected_result = {
        "total": 2,
        "successful": 1,
        "failed": 0,
        "triggered": 1,
        "skipped": 1,
        "details": [],
    }

    service = Mock()
    service.evaluate_active_rules.return_value = expected_result

    with patch(
        "backend.alerts.alert_evaluator_runtime.create_alert_evaluation_service",
        return_value=service,
    ):
        result = alert_evaluator_runtime.run_active_alert_evaluation(
            limit=50
        )

    service.evaluate_active_rules.assert_called_once_with(
        now=None,
        limit=50,
    )

    assert result == expected_result
