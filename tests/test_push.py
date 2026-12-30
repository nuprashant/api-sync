from types import SimpleNamespace

import gspread
import pytest

import sync


class FakeSheet:
    title = "Marketing budget"

    def worksheet(self, name):
        raise gspread.WorksheetNotFound(name)

    def worksheets(self):
        return [SimpleNamespace(title="Sheet1"), SimpleNamespace(title="Q3 totals")]


def test_missing_tab_names_spreadsheet_and_its_tabs(monkeypatch):
    monkeypatch.setenv("GOOGLE_SA_KEY_PATH", "key.json")
    monkeypatch.setenv("SHEET_ID", "sheet-id")
    client = SimpleNamespace(open_by_key=lambda key: FakeSheet())
    monkeypatch.setattr(sync.gspread, "service_account", lambda filename: client)

    with pytest.raises(sync.TabNotFound) as error:
        sync.push([])

    message = str(error.value)
    assert "No tab named 'Comments'" in message
    assert "'Marketing budget'" in message
    assert "'Sheet1', 'Q3 totals'" in message
    assert "Check SHEET_ID and the tab name" in message
    assert "SHEET_ID already set in the terminal overrides" in message
