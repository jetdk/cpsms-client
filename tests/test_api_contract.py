"""Documented CPSMS API contracts, exercised against both clients."""

import inspect
import json
from datetime import date, datetime, timedelta, timezone

import pytest
import respx
from httpx import Response

from cpsms import (
    AsyncCPSMSClient,
    AuthenticationError,
    BadRequestError,
    ConflictError,
    CPSMSClient,
    CPSMSError,
    ForbiddenError,
    InsufficientCreditError,
    InternalServerError,
    NotAcceptableError,
    NotFoundError,
    SMSFlow,
    SMSFlowMember,
    SMSFormat,
)

BASE = "https://api.cpsms.dk/v2"
PHONE = "4512345678"
AUTH = "Basic dGVzdDprZXk="


@pytest.fixture(params=["sync", "async"])
async def invoke(request):
    """Use one set of request/response assertions for both public clients."""
    cls = CPSMSClient if request.param == "sync" else AsyncCPSMSClient
    client = cls("test", "key", timestamp_timezone=timezone.utc)

    async def call(method, *args, **kwargs):
        result = getattr(client, method)(*args, **kwargs)
        return await result if inspect.isawaitable(result) else result

    try:
        yield call
    finally:
        await call("close")


@respx.mock
async def test_partial_send(invoke):
    route = respx.post(f"{BASE}/send").mock(return_value=Response(207, json={
        "success": [{"to": PHONE, "cost": 1, "smsAmount": 1}],
        "error": [{"to": "123", "code": 409, "message": "Invalid number"}],
    }))
    result = await invoke(
        "send_sms", [PHONE, "123"], "Hi", from_="App",
        timestamp=0, flash=True, reference="test", format_=SMSFormat.UNICODE,
        encoding="UTF-8", dlr_url="https://example.com/dlr",
    )
    assert result.success[0].to == PHONE
    assert result.errors[0].to == "123"
    assert result.errors[0].code == 409
    assert route.call_count == 1
    request = route.calls.last.request
    assert request.headers["Authorization"] == AUTH
    assert json.loads(request.content) == {
        "to": [PHONE, "123"], "message": "Hi", "from": "App",
        "timestamp": 0, "flash": 1, "reference": "test", "format": "UNICODE",
        "encoding": "UTF-8", "dlr_url": "https://example.com/dlr",
    }


@respx.mock
async def test_group_send_and_cancel(invoke):
    send = respx.post(f"{BASE}/sendgroup").mock(return_value=Response(207, json={
        "success": [{"to": PHONE, "cost": 1, "smsAmount": 1}],
        "error": [{"to": "123", "code": 409, "message": "Invalid number"}],
    }))
    cancel = respx.delete(f"{BASE}/deletesms").mock(
        return_value=Response(200, json={"success": "SMS(s) deleted"})
    )
    when = datetime(2030, 1, 1, tzinfo=timezone.utc)
    result = await invoke(
        "send_to_group", 42, "Hi", from_="App", timestamp=when, reference="group",
    )
    assert len(result.success) == len(result.errors) == 1
    assert json.loads(send.calls.last.request.content) == {
        "to_group": 42, "message": "Hi", "from": "App",
        "timestamp": int(when.timestamp()), "reference": "group",
    }
    assert await invoke("delete_sms", "group") is True
    assert json.loads(cancel.calls.last.request.content) == {"reference": "group"}


@respx.mock
async def test_simple_send(invoke):
    route = respx.get(
        f"{BASE}/simplesend/{PHONE}/Hi%20%2F%3F%23%25/App%20Name"
    ).mock(return_value=Response(200, json={"success": [{"to": PHONE, "cost": 1}]}))
    result = await invoke("simple_send", PHONE, "Hi /?#%", "App Name")
    assert result.success[0].to == PHONE
    request = route.calls.last.request
    assert request.url.raw_path == (
        b"/v2/simplesend/4512345678/Hi%20%2F%3F%23%25/App%20Name"
    )
    assert request.headers["Authorization"] == AUTH
    assert not request.url.userinfo


@respx.mock
async def test_simple_send_partial_success(invoke):
    route = respx.get(
        f"{BASE}/simplesend/{PHONE}%2C123/Hi/App"
    ).mock(return_value=Response(207, json={
        "success": [{"to": PHONE, "cost": 1}],
        "error": [{"to": "123", "code": 409, "message": "Invalid number"}],
    }))
    result = await invoke("simple_send", f"{PHONE},123", "Hi", "App")
    assert len(result.success) == len(result.errors) == 1
    assert result.success[0].to == PHONE
    assert result.success[0].cost == 1
    assert result.errors[0].to == "123"
    assert result.errors[0].code == 409
    assert result.errors[0].message == "Invalid number"
    assert route.call_count == 1
    assert route.calls.last.request.headers["Authorization"] == AUTH


@pytest.mark.parametrize("message", ["a\nb", "a\rb", ""])
async def test_simple_send_rejects_invalid_message(invoke, message):
    with pytest.raises(ValueError):
        await invoke("simple_send", PHONE, message, "App")


@respx.mock
async def test_sms_flows(invoke):
    respx.get(f"{BASE}/listsmsflows").mock(return_value=Response(
        200, json=[{"flowId": 42, "flowName": "Welcome"}]
    ))
    assert await invoke("list_sms_flows") == [SMSFlow(42, "Welcome")]

    add = respx.post(f"{BASE}/addsmsflowmember/42").mock(
        return_value=Response(200, json={"success": "Member added to flow"})
    )
    assert await invoke("add_sms_flow_member", 42, PHONE, "Customer", date(2026, 5, 1))
    assert json.loads(add.calls.last.request.content) == {
        "phoneNumber": PHONE, "contactName": "Customer", "startTime": "2026-05-01",
    }
    assert await invoke("add_sms_flow_member", 42, PHONE, start_time="2026-05-01")
    assert json.loads(add.calls.last.request.content) == {
        "phoneNumber": PHONE, "startTime": "2026-05-01",
    }
    assert await invoke("add_sms_flow_member", 42, PHONE)
    assert json.loads(add.calls.last.request.content) == {"phoneNumber": PHONE}

    respx.get(f"{BASE}/listsmsflowmembers/42").mock(return_value=Response(
        200, json={"count": 1, "members": [{
            "phoneNumber": PHONE, "contactName": "Customer",
            "startTime": "2026-05-01", "nextSms": "2026-05-15T12:00:00+02:00",
        }]}
    ))
    members = await invoke("list_sms_flow_members", 42)
    assert members.count == 1
    assert isinstance(members.members[0], SMSFlowMember)
    assert members.members[0].start_time == date(2026, 5, 1)
    assert members.members[0].next_sms.utcoffset() == timedelta(hours=2)

    remove = respx.delete(f"{BASE}/removesmsflowmember/42/{PHONE}").mock(
        return_value=Response(200, json={"success": "Member removed from flow"})
    )
    assert await invoke("remove_sms_flow_member", 42, PHONE) is True
    assert remove.call_count == 1


@respx.mock
async def test_empty_flow_and_membership_errors(invoke):
    respx.get(f"{BASE}/listsmsflows").mock(return_value=Response(200, json=[]))
    assert await invoke("list_sms_flows") == []
    respx.get(f"{BASE}/listsmsflowmembers/42").mock(
        return_value=Response(200, json={"count": 0, "members": []})
    )
    result = await invoke("list_sms_flow_members", 42)
    assert result.count == 0
    assert result.members == []
    respx.delete(f"{BASE}/removesmsflowmember/42/{PHONE}").mock(
        return_value=Response(404, json={"error": {"message": "Not an active member"}})
    )
    with pytest.raises(NotFoundError, match="Not an active member"):
        await invoke("remove_sms_flow_member", 42, PHONE)
    respx.post(f"{BASE}/addsmsflowmember/42").mock(
        return_value=Response(409, json={"error": {"message": "Already enrolled"}})
    )
    with pytest.raises(ConflictError, match="Already enrolled"):
        await invoke("add_sms_flow_member", 42, PHONE)


@pytest.mark.parametrize("start_time", ["20260501", "2026-02-30", "2026-05-01T12:00:00"])
async def test_invalid_flow_date(invoke, start_time):
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        await invoke("add_sms_flow_member", 42, PHONE, start_time=start_time)


@respx.mock
async def test_contacts_and_membership(invoke):
    update = respx.put(f"{BASE}/updatecontact").mock(
        return_value=Response(200, json={"success": "Contact updated"})
    )
    delete = respx.delete(f"{BASE}/deletecontact").mock(
        return_value=Response(200, json={"success": "Contact deleted/removed"})
    )
    assert await invoke("update_contact", 42, PHONE, "New name")
    assert json.loads(update.calls.last.request.content) == {
        "groupId": 42, "phoneNumber": PHONE, "contactName": "New name",
    }
    assert await invoke("delete_contact", 42, PHONE)
    assert json.loads(delete.calls.last.request.content) == {
        "groupId": 42, "phoneNumber": PHONE,
    }
    group = {"groupId": "42", "groupName": "Customers"}
    route = respx.get(f"{BASE}/listgroupmembership/{PHONE}").mock(
        return_value=Response(200, json={"success": group})
    )
    assert (await invoke("list_group_membership", PHONE))[0].group_id == 42
    route.mock(return_value=Response(200, json={"success": [group, group]}))
    assert len(await invoke("list_group_membership", PHONE)) == 2

    respx.get(f"{BASE}/listcontacts/42").mock(return_value=Response(200, json=[
        {"phoneNumber": PHONE, "contactName": "New name", "timeAdded": 0},
        {"phoneNumber": "4587654321", "timeAdded": None},
    ]))
    contacts = await invoke("list_contacts", 42)
    assert contacts[0].time_added == datetime(1970, 1, 1, tzinfo=timezone.utc)
    assert contacts[1].time_added is None


@respx.mock
async def test_log_query_and_timezone(invoke):
    route = respx.get(
        f"{BASE}/getlog", params={"to": PHONE, "fromDate": "0", "toDate": "60"}
    ).mock(return_value=Response(200, json=[{
        "to": PHONE, "from": "App", "smsAmount": 1, "pointPrice": 1,
        "userReference": None, "dlrStatus": 0, "dlrStatusText": "", "timeSent": 0,
    }]))
    entries = await invoke(
        "get_log", to=PHONE, from_date=0,
        to_date=datetime(1970, 1, 1, 0, 1, tzinfo=timezone.utc),
    )
    assert route.call_count == 1
    assert entries[0].time_sent == datetime(1970, 1, 1, tzinfo=timezone.utc)


@pytest.mark.parametrize(("status", "exception"), [
    (400, BadRequestError), (401, AuthenticationError),
    (402, InsufficientCreditError), (403, ForbiddenError),
    (404, NotFoundError), (406, NotAcceptableError), (409, ConflictError),
    (500, InternalServerError), (429, CPSMSError),
])
@respx.mock
async def test_http_errors(invoke, status, exception):
    route = respx.get(f"{BASE}/creditvalue").mock(
        return_value=Response(status, json={"error": {"message": "API error"}})
    )
    with pytest.raises(exception, match="API error") as caught:
        await invoke("get_credit")
    assert caught.value.code == status
    assert route.call_count == 1


@pytest.mark.parametrize(("body", "message"), [
    ({"error": [{"message": "first"}, {"message": "second"}]}, "first; second"),
    ({"error": "plain JSON error"}, "plain JSON error"),
    (["first", "second"], "first; second"),
])
@respx.mock
async def test_error_shapes(invoke, body, message):
    respx.get(f"{BASE}/creditvalue").mock(return_value=Response(400, json=body))
    with pytest.raises(BadRequestError, match=message):
        await invoke("get_credit")


@respx.mock
async def test_non_json_error(invoke):
    respx.get(f"{BASE}/creditvalue").mock(return_value=Response(500, text="Unavailable"))
    with pytest.raises(InternalServerError, match="Unavailable"):
        await invoke("get_credit")


@respx.mock
async def test_non_send_partial_status_is_not_silently_accepted(invoke):
    respx.get(f"{BASE}/creditvalue").mock(
        return_value=Response(207, json={"error": {"message": "Unexpected status"}})
    )
    with pytest.raises(CPSMSError, match="Unexpected status"):
        await invoke("get_credit")
