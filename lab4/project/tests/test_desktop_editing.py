"""用离屏桌面表单和临时数据库验证编辑时保留未改动的字段。"""

from uuid import uuid4

import pytest
from PySide6.QtWidgets import QApplication, QLineEdit, QPushButton, QWidget

from app.ui.entry_view import EditSource, EntryEditor
from app.ui.forms import FormDialog, ledger_form


@pytest.fixture(scope="module", autouse=True)
def qt_application():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("QT_QPA_PLATFORM", "offscreen")
        yield QApplication.instance() or QApplication([])


def _click(parent, text):
    next(button for button in parent.findChildren(QPushButton) if button.text() == text).click()


def _save_settings(monkeypatch, ledger, edits):
    def submit(dialog):
        for name, value in edits.items():
            dialog.findChild(QLineEdit, name).setText(value)
        _click(dialog, "保存")
        return dialog.result()

    monkeypatch.setattr(FormDialog, "exec", submit)
    parent = QWidget()
    return ledger_form(parent, ledger)


def test_renaming_from_old_settings_keeps_newer_budget(api, group, monkeypatch):
    url = f"/ledgers/{group.ledger_id}"
    headers = group.owner.headers
    original = api.client.get(url, headers=headers).json()
    first = api.client.patch(url, headers=headers, json={"budget_cents": 80_000})
    assert first.status_code == 200, first.text
    assert first.json()["budget_cents"] == 80_000

    payload = _save_settings(monkeypatch, original, {"ledgerName": "秋游活动"})
    saved = api.client.patch(url, headers=headers, json=payload)
    assert saved.status_code == 200, saved.text
    assert saved.json()["name"] == "秋游活动"
    assert saved.json()["budget_cents"] == 80_000


@pytest.mark.parametrize(("typed_budget", "expected"), [
    ("1000", None), ("", {"budget_cents": None}), ("0", {"budget_cents": 0}),
])
def test_ledger_settings_preserve_meaning_of_blank_and_zero(monkeypatch, typed_budget, expected):
    original = {"name": "共享活动", "budget_cents": 100_000}
    assert _save_settings(monkeypatch, original, {"ledgerBudget": typed_budget}) == expected


@pytest.mark.parametrize("business_date", ["1700-01-01", "0001-01-01", "9999-12-31"])
def test_editing_entry_purpose_preserves_business_date(api, group, business_date):
    book_url = f"/ledgers/{group.ledger_id}"
    headers = group.owner.headers
    ledger = api.client.get(book_url, headers=headers).json()
    members = api.client.get(f"{book_url}/members", headers=headers).json()
    entry_url = f"{book_url}/entries"
    original = api.client.post(entry_url, headers=headers, json={
        "kind": "expense", "request_id": str(uuid4()), "amount_cents": 2_400,
        "category": "采购", "purpose": "水果", "business_date": business_date,
        "payer_member_id": group.owner.member_id, "no_receipt_reason": "现金小额采购",
        "splits": [{"member_id": group.owner.member_id, "amount_cents": 2_400}],
    })
    assert original.status_code == 201, original.text
    snapshot = original.json()
    editor = EntryEditor(members, ledger, EditSource(snapshot=snapshot))
    submissions = []
    editor.submitted.connect(submissions.append)
    editor.purpose.setText("水果与饮料")
    _click(editor, "提交审核")
    assert len(submissions) == 1, editor.error.text()

    saved = api.client.patch(f"{entry_url}/{snapshot['record']['id']}",
                             headers=headers, json=submissions[0])
    assert saved.status_code == 200, saved.text
    assert saved.json()["content"]["purpose"] == "水果与饮料"
    assert saved.json()["content"]["business_date"] == business_date
