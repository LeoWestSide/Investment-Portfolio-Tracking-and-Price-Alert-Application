
from unittest.mock import MagicMock

import pytest
from backend.alerts.alert_rules_repo import (
    AlertRulesRepository,
)
from botocore.exceptions import ClientError


@pytest.fixture
def mock_table():
    table = MagicMock()
    table.meta.client.exceptions.ConditionalCheckFailedException = (
        type("ConditionalCheckFailedException", (Exception,), {})
    )
    return table


@pytest.fixture
def repository(mock_table):
    return AlertRulesRepository(mock_table)


@pytest.fixture
def valid_rule():
    return {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "portfolio_id": "portfolio-001",
        "asset_id": "crypto:BTC",
        "asset_symbol": "BTC",
        "asset_type": "crypto",
        "alert_type": "ONE_TIME",
        "operator": "GTE",
        "threshold": "100000",
        "currency": "USD",
        "enabled": True,
        "status": "ACTIVE",
    }




def test_create_rule_success(
    repository, mock_table, valid_rule
):
    result = repository.create_rule(valid_rule)

    assert result is True
    mock_table.put_item.assert_called_once()

    saved_item = mock_table.put_item.call_args.kwargs["Item"]

    assert saved_item["alert_id"] == "alert-001"
    assert saved_item["owner_id"] == "user-001"
    assert saved_item["version"] == 1
    assert "created_at" in saved_item
    assert "updated_at" in saved_item
    assert saved_item["created_at"] == saved_item["updated_at"]


def test_create_rule_uses_conditional_expression(
    repository, mock_table, valid_rule
):
    repository.create_rule(valid_rule)

    condition = mock_table.put_item.call_args.kwargs[
        "ConditionExpression"
    ]

    assert condition is not None


def test_create_rule_rejects_duplicate_id(
    repository, mock_table, valid_rule
):
    exception_class = (
        mock_table.meta.client.exceptions.ConditionalCheckFailedException
    )
    mock_table.put_item.side_effect = exception_class()

    result = repository.create_rule(valid_rule)

    assert result is False


@pytest.mark.parametrize(
    "invalid_rule",
    [
        None,
        [],
        "invalid",
    ],
)
def test_create_rule_rejects_invalid_input(
    repository, mock_table, invalid_rule
):
    with pytest.raises(ValueError):
        repository.create_rule(invalid_rule)

    mock_table.put_item.assert_not_called()


@pytest.mark.parametrize(
    "field",
    ["alert_id", "owner_id"],
)
def test_create_rule_rejects_missing_required_field(
    repository, mock_table, valid_rule, field
):
    del valid_rule[field]

    with pytest.raises(ValueError):
        repository.create_rule(valid_rule)

    mock_table.put_item.assert_not_called()


@pytest.mark.parametrize(
    "field",
    ["alert_id", "owner_id"],
)
def test_create_rule_rejects_empty_id(
    repository, mock_table, valid_rule, field
):
    valid_rule[field] = " "

    with pytest.raises(ValueError):
        repository.create_rule(valid_rule)

    mock_table.put_item.assert_not_called()


def test_get_rule_success(repository, mock_table):
    expected = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "status": "ACTIVE",
    }

    mock_table.get_item.return_value = {
        "Item": expected
    }

    result = repository.get_rule("alert-001")

    assert result == expected

    mock_table.get_item.assert_called_once_with(
        Key={"alert_id": "alert-001"}
    )


def test_get_rule_not_found(repository, mock_table):
    mock_table.get_item.return_value = {}

    result = repository.get_rule("alert-001")

    assert result is None


def test_get_rule_rejects_empty_id(repository, mock_table):
    with pytest.raises(ValueError):
        repository.get_rule("")

    mock_table.get_item.assert_not_called()




def test_update_rule_success(repository, mock_table):
    expected = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "threshold": "110000",
        "version": 2,
    }

    mock_table.update_item.return_value = {
        "Attributes": expected
    }

    result = repository.update_rule(
        alert_id="alert-001",
        owner_id="user-001",
        updates={"threshold": "110000"},
        expected_version=1,
    )

    assert result == expected
    mock_table.update_item.assert_called_once()

    kwargs = mock_table.update_item.call_args.kwargs

    assert kwargs["Key"] == {
        "alert_id": "alert-001"
    }
    assert kwargs["ReturnValues"] == "ALL_NEW"
    assert kwargs["ExpressionAttributeValues"][":owner_id"] == "user-001"
    assert kwargs["ExpressionAttributeValues"][":expected_version"] == 1
    assert kwargs["ExpressionAttributeValues"][":next_version"] == 2
    assert kwargs["ExpressionAttributeValues"][":value0"] == "110000"


def test_update_rule_uses_conditional_expression(
    repository, mock_table
):
    repository.update_rule(
        alert_id="alert-001",
        owner_id="user-001",
        updates={"enabled": False},
        expected_version=1,
    )

    condition = mock_table.update_item.call_args.kwargs[
        "ConditionExpression"
    ]

    assert condition is not None


def test_update_rule_rejects_wrong_owner(
    repository, mock_table
):
    exception_class = (
        mock_table.meta.client.exceptions.ConditionalCheckFailedException
    )
    mock_table.update_item.side_effect = exception_class()

    result = repository.update_rule(
        alert_id="alert-001",
        owner_id="wrong-user",
        updates={"enabled": False},
        expected_version=1,
    )

    assert result is None


def test_update_rule_rejects_version_conflict(
    repository, mock_table
):
    exception_class = (
        mock_table.meta.client.exceptions.ConditionalCheckFailedException
    )
    mock_table.update_item.side_effect = exception_class()

    result = repository.update_rule(
        alert_id="alert-001",
        owner_id="user-001",
        updates={"threshold": "110000"},
        expected_version=5,
    )

    assert result is None


@pytest.mark.parametrize(
    "field",
    [
        "alert_id",
        "owner_id",
        "created_at",
        "version",
    ],
)
def test_update_rule_rejects_protected_fields(
    repository, mock_table, field
):
    with pytest.raises(ValueError):
        repository.update_rule(
            alert_id="alert-001",
            owner_id="user-001",
            updates={field: "modified"},
            expected_version=1,
        )

    mock_table.update_item.assert_not_called()


def test_update_rule_rejects_unsupported_field(
    repository, mock_table
):
    with pytest.raises(ValueError):
        repository.update_rule(
            alert_id="alert-001",
            owner_id="user-001",
            updates={"unknown_field": "value"},
            expected_version=1,
        )

    mock_table.update_item.assert_not_called()


def test_update_rule_rejects_empty_updates(
    repository, mock_table
):
    with pytest.raises(ValueError):
        repository.update_rule(
            alert_id="alert-001",
            owner_id="user-001",
            updates={},
            expected_version=1,
        )

    mock_table.update_item.assert_not_called()


@pytest.mark.parametrize(
    "version",
    [0, -1, True, "1"],
)
def test_update_rule_rejects_invalid_version(
    repository, mock_table, version
):
    with pytest.raises(ValueError):
        repository.update_rule(
            alert_id="alert-001",
            owner_id="user-001",
            updates={"enabled": False},
            expected_version=version,
        )

    mock_table.update_item.assert_not_called()



def test_delete_rule_soft_delete(repository, mock_table):
    expected = {
        "alert_id": "alert-001",
        "owner_id": "user-001",
        "enabled": False,
        "status": "DELETED",
        "version": 2,
    }

    mock_table.update_item.return_value = {
        "Attributes": expected
    }

    result = repository.delete_rule(
        alert_id="alert-001",
        owner_id="user-001",
        expected_version=1,
    )

    assert result == expected

    kwargs = mock_table.update_item.call_args.kwargs

    assert kwargs["ExpressionAttributeValues"][":value0"] is False
    assert kwargs["ExpressionAttributeValues"][":value1"] == "DELETED"


def test_create_rule_sets_server_managed_fields(
    repository, mock_table, valid_rule
):
    repository.create_rule(valid_rule)

    saved_item = mock_table.put_item.call_args.kwargs["Item"]

    assert saved_item["version"] == 1
    assert "created_at" in saved_item
    assert "updated_at" in saved_item
    assert saved_item["created_at"] == saved_item["updated_at"]


def test_delete_rule_rejects_conditional_failure(
    repository, mock_table
):
    exception_class = (
        mock_table.meta.client.exceptions.ConditionalCheckFailedException
    )
    mock_table.update_item.side_effect = exception_class()

    result = repository.delete_rule(
        alert_id="alert-001",
        owner_id="user-001",
        expected_version=1,
    )

    assert result is None


def test_update_rule_rejects_unsupported_field_without_db_call(
    repository, mock_table
):
    with pytest.raises(ValueError):
        repository.update_rule(
            alert_id="alert-001",
            owner_id="user-001",
            updates={"unknown_field": "value"},
            expected_version=1,
        )

    mock_table.update_item.assert_not_called()


@pytest.fixture
def valid_event():
    return {
        "alert_id": "alert-001",
        "event_id": "event-001",
        "owner_id": "user-001",
        "asset_id": "crypto:BTC",
        "asset_symbol": "BTC",
        "operator": "GTE",
        "price": "105000",
        "threshold": "100000",
        "currency": "USD",
        "triggered_at": "2026-12-16T10:00:00+00:00",
        "notification_status": "PENDING",
    }


@pytest.fixture
def mock_history_repo(valid_event):
    history_repo = MagicMock()
    history_repo.TABLE_NAME = "AlertHistory"
    history_repo._prepare_event.return_value = valid_event.copy()
    return history_repo


def test_transact_trigger_success(
    repository,
    mock_table,
    valid_event,
    mock_history_repo,
):
    result = repository.transact_trigger(
        alert_id="alert-001",
        owner_id="user-001",
        updates={
            "condition_met": True,
            "status": "TRIGGERED",
        },
        expected_version=1,
        event=valid_event,
        history_repo=mock_history_repo,
    )

    assert result is True

    mock_table.meta.client.transact_write_items.assert_called_once()

    kwargs = (
        mock_table.meta.client.transact_write_items.call_args.kwargs
    )

    assert len(kwargs["TransactItems"]) == 2
    assert "Update" in kwargs["TransactItems"][0]
    assert "Put" in kwargs["TransactItems"][1]

    mock_history_repo._prepare_event.assert_called_once_with(
        valid_event
    )


def test_transact_trigger_returns_false_when_transaction_cancelled(
    repository,
    mock_table,
    valid_event,
    mock_history_repo,
):
    mock_table.meta.client.transact_write_items.side_effect = ClientError(
        {
            "Error": {
                "Code": "TransactionCanceledException",
                "Message": "Transaction cancelled",
            }
        },
        "TransactWriteItems",
    )

    result = repository.transact_trigger(
        alert_id="alert-001",
        owner_id="user-001",
        updates={"condition_met": True},
        expected_version=1,
        event=valid_event,
        history_repo=mock_history_repo,
    )

    assert result is False


@pytest.mark.parametrize(
    ("field", "wrong_value"),
    [
        ("alert_id", "alert-999"),
        ("owner_id", "wrong-user"),
    ],
)
def test_transact_trigger_rejects_mismatched_event(
    repository,
    mock_table,
    valid_event,
    mock_history_repo,
    field,
    wrong_value,
):
    event = valid_event.copy()
    event[field] = wrong_value
    mock_history_repo._prepare_event.return_value = event

    with pytest.raises(ValueError):
        repository.transact_trigger(
            alert_id="alert-001",
            owner_id="user-001",
            updates={"condition_met": True},
            expected_version=1,
            event=event,
            history_repo=mock_history_repo,
        )

    mock_table.meta.client.transact_write_items.assert_not_called()


@pytest.mark.parametrize(
    "limit",
    [0, -1, True, "10", None],
)
def test_list_active_rules_rejects_invalid_limit(
    repository,
    mock_table,
    limit,
):
    with pytest.raises(ValueError, match="Invalid limit"):
        repository.list_active_rules(limit=limit)

    mock_table.scan.assert_not_called()


def test_list_active_rules_returns_active_rules(
    repository,
    mock_table,
):
    active_rules = [
        {
            "alert_id": "alert-001",
            "enabled": True,
            "status": "ACTIVE",
        },
        {
            "alert_id": "alert-002",
            "enabled": True,
            "status": "ACTIVE",
        },
    ]

    mock_table.scan.return_value = {
        "Items": active_rules,
    }

    result = repository.list_active_rules()

    assert result == active_rules
    mock_table.scan.assert_called_once()

    kwargs = mock_table.scan.call_args.kwargs
    assert kwargs["Limit"] == 100
    assert "FilterExpression" in kwargs


def test_list_active_rules_handles_pagination(
    repository,
    mock_table,
):
    first_page = [
        {
            "alert_id": "alert-001",
            "enabled": True,
            "status": "ACTIVE",
        }
    ]

    second_page = [
        {
            "alert_id": "alert-002",
            "enabled": True,
            "status": "ACTIVE",
        }
    ]

    mock_table.scan.side_effect = [
        {
            "Items": first_page,
            "LastEvaluatedKey": {"alert_id": "alert-001"},
        },
        {
            "Items": second_page,
        },
    ]

    result = repository.list_active_rules(limit=10)

    assert result == first_page + second_page
    assert mock_table.scan.call_count == 2

    second_call_kwargs = mock_table.scan.call_args_list[1].kwargs

    assert second_call_kwargs["ExclusiveStartKey"] == {
        "alert_id": "alert-001",
    }
    assert second_call_kwargs["Limit"] == 10
