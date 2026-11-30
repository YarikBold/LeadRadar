import csv
from datetime import UTC, datetime
from io import BytesIO, StringIO

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

LICENSE = "ODbL 1.0 — https://www.openstreetmap.org/copyright"
COLUMNS = (
    ("name", "Организация"),
    ("category", "Рубрика OSM"),
    ("district", "Округ"),
    ("address", "Адрес"),
    ("phone", "Телефон"),
    ("phone_status", "Статус телефона"),
    ("lat", "Широта"),
    ("lon", "Долгота"),
    ("score", "Lead Fit Score"),
    ("confidence", "Достоверность"),
    ("website_status", "Сигнал OSM о сайте"),
    ("verification_status", "Ручная проверка"),
    ("domain_status", "Проверка домена"),
    ("review_reason", "Основание"),
    ("fetched_at", "Дата снимка UTC"),
    ("source_url", "Объект OSM"),
    ("phone_source_url", "Источник номера"),
    ("generated_at", "Дата формирования UTC"),
    ("source", "Поставщик данных"),
    ("license", "Лицензия и атрибуция"),
)


def safe_csv(value):
    if isinstance(value, str) and (
        value.startswith(("\t", "\r", "\n"))
        or value.lstrip().startswith(("=", "+", "-", "@"))
    ):
        return "'" + value
    return value


def values_for(row, generated_at):
    values = row | {
        "generated_at": generated_at.isoformat(),
        "source": "© OpenStreetMap contributors",
        "license": LICENSE,
    }
    return [
        value.isoformat() if isinstance(value, datetime) else value
        for key, _ in COLUMNS
        for value in (values.get(key),)
    ]


def export_bytes(rows, extension):
    generated_at = datetime.now(UTC)
    headers = [label for _, label in COLUMNS]
    if extension == "csv":
        output = StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(headers)
        writer.writerows(map(safe_csv, values_for(row, generated_at)) for row in rows)
        return output.getvalue().encode("utf-8-sig"), generated_at
    output = BytesIO()
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Лиды")
    sheet.append(headers)
    for row in rows:
        cells = []
        for value in values_for(row, generated_at):
            cell = WriteOnlyCell(sheet, value=value)
            if isinstance(value, str):
                cell.data_type = "s"
            cells.append(cell)
        sheet.append(cells)
    metadata = workbook.create_sheet("Источник")
    metadata.append(["Дата формирования UTC", generated_at.isoformat()])
    metadata.append(["Источник", "© OpenStreetMap contributors"])
    metadata.append(["Лицензия", LICENSE])
    workbook.save(output)
    return output.getvalue(), generated_at
