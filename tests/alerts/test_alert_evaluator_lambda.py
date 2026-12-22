
from unittest.mock import patch

from backend.alerts.alert_evaluator_lambda import lambda_handler


def test_lambda_handler_success():
    expected_result = {
        "total": 4,
        "successful": 3,
        "failed": 0,
        "triggered": 2,
        "skipped": 1,
        "details": [],
    }

    with patch(
        "backend.alerts.alert_evaluator_lambda.run_active_alert_evaluation",
        return_value=expected_result,
    ) as mock_evaluate:

        response = lambda_handler(
            event={},
            context=None,
        )

    mock_evaluate.assert_called_once_with(limit=100)

    assert response == {
        "statusCode": 200,
        "body": expected_result,
    }
