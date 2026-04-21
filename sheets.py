import gspread
from google.oauth2.service_account import Credentials
from datetime import datetime

from config import SPREADSHEET_ID, GOOGLE_CREDENTIALS_FILE, SHEET_NAME

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

# Sheet layout (based on "Main" tab structure)
HEADER_ROW = 2
DATA_START_ROW = 4

# 0-based column indices
COL_ID = 1          # B
COL_FIRST_NAME = 4  # E — Ism
COL_LAST_NAME = 5   # F — Familiya
COL_PHONE = 7       # H — Nomer
COL_PAKET = 8       # I — Paket
COL_DEBT = 9        # J — Qarzdorlik
COL_STATUS = 10     # K — Status

# Headers for feedback columns (created automatically if missing)
FEEDBACK_HEADERS = {
    "call_status": "Qo'ng'iroq holati",
    "comment":     "Izoh",
    "call_date":   "Qo'ng'iroq sanasi",
    "operator":    "Operator",
}


def _col_letter(n: int) -> str:
    """Convert 1-indexed column number to Excel letter (1→A, 27→AA)."""
    result = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        result = chr(65 + r) + result
    return result


def _get_sheet() -> gspread.Worksheet:
    creds = Credentials.from_service_account_file(GOOGLE_CREDENTIALS_FILE, scopes=SCOPES)
    gc = gspread.authorize(creds)
    return gc.open_by_key(SPREADSHEET_ID).worksheet(SHEET_NAME)


def _ensure_feedback_columns(sheet: gspread.Worksheet) -> dict[str, int]:
    """Return 1-indexed column positions for feedback headers, adding missing ones."""
    headers = sheet.row_values(HEADER_ROW)
    positions: dict[str, int] = {}

    for key, header_name in FEEDBACK_HEADERS.items():
        if header_name in headers:
            positions[key] = headers.index(header_name) + 1
        else:
            next_col = len(headers) + 1
            sheet.update_cell(HEADER_ROW, next_col, header_name)
            headers.append(header_name)
            positions[key] = next_col

    return positions


def get_call_list(n: int = 10) -> list[dict]:
    """Return up to n members that haven't been called yet."""
    sheet = _get_sheet()
    all_rows = sheet.get_all_values()

    headers = all_rows[HEADER_ROW - 1]
    try:
        call_status_col = headers.index(FEEDBACK_HEADERS["call_status"])
    except ValueError:
        call_status_col = -1

    data_rows = all_rows[DATA_START_ROW - 1:]
    members = []

    for i, row in enumerate(data_rows):
        if not any(cell.strip() for cell in row):
            continue

        # Skip already-called members
        if call_status_col >= 0 and len(row) > call_status_col and row[call_status_col].strip():
            continue

        def cell(idx: int) -> str:
            return row[idx].strip() if idx < len(row) else ""

        name = f"{cell(COL_FIRST_NAME)} {cell(COL_LAST_NAME)}".strip()
        if not name and not cell(COL_PHONE):
            continue

        members.append({
            "row":        DATA_START_ROW + i,
            "id":         cell(COL_ID),
            "name":       name or "Noma'lum",
            "phone":      cell(COL_PHONE),
            "paket":      cell(COL_PAKET),
            "debt":       cell(COL_DEBT),
            "status":     cell(COL_STATUS),
        })

        if len(members) >= n:
            break

    return members


def save_feedback(row: int, call_status: str, comment: str, operator: str) -> None:
    """Write call result and comment to the given sheet row."""
    sheet = _get_sheet()
    positions = _ensure_feedback_columns(sheet)

    now = datetime.now().strftime("%d.%m.%Y %H:%M")
    batch = [
        {"range": f"{_col_letter(positions['call_status'])}{row}", "values": [[call_status]]},
        {"range": f"{_col_letter(positions['comment'])}{row}",     "values": [[comment]]},
        {"range": f"{_col_letter(positions['call_date'])}{row}",   "values": [[now]]},
        {"range": f"{_col_letter(positions['operator'])}{row}",    "values": [[operator]]},
    ]
    sheet.batch_update(batch, value_input_option="USER_ENTERED")
