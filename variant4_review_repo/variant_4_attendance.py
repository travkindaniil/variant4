# Вариант 4. Журнал посещаемости группы
# Студент: ____________  Группа: ____________
# Что делает: хранит отметки студентов, считает пропуски, выгружает ведомость.
# Версия после код-ревью (ветка fix/review).

import json
import logging
import os
import urllib.error
import urllib.request
from datetime import date

logger = logging.getLogger(__name__)

# Ключ API больше не хранится в коде: он берётся из переменной окружения
# ATTENDANCE_API_KEY (замечание №1 ревью — секрет в исходнике).
API_KEY_ENV = "ATTENDANCE_API_KEY"
API_URL = "https://example.internal/api/attendance"

JOURNAL_FILE = "journal.txt"
EXPORT_FILE = "absences.csv"

# Сколько пропусков допускается без попадания в ведомость.
# Источник: исходный код автора (if cnt > 2); значение уточнить у автора
# по положению о посещаемости.
ABSENCE_LIMIT = 2

# Дата, после которой учитываются отметки (формат ISO ГГГГ-ММ-ДД).
# Источник: исходный код автора; граница не включается (date > cutoff).
CUTOFF_DATE = "2026-11-15"

# Время ожидания ответа сервера, секунд (договорённость команды).
REQUEST_TIMEOUT_SEC = 10

# Число полей в строке журнала: студент, дата, отметка.
FIELDS_PER_LINE = 3

# Отметки отсутствия: строчная и заглавная кириллическая «н».
ABSENT_MARKS = {"н", "Н"}


def load_journal(path):
    """Читает журнал и возвращает список строк или None, если файла нет."""
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()
    except OSError as err:
        logger.error("не удалось прочитать журнал %s: %s", path, err)
        return None


def is_iso_date(text):
    """True, если строка - дата в формате ГГГГ-ММ-ДД."""
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def is_valid_record(student, day, mark):
    """Все три поля заполнены, а дата корректна."""
    return all((student, day, mark)) and is_iso_date(day)


def parse_mark(line):
    """Разбирает строку 'студент, дата, отметка'. Плохая строка -> None."""
    parts = line.split(",")
    if len(parts) != FIELDS_PER_LINE:
        return None
    student, day, mark = map(str.strip, parts)
    if not is_valid_record(student, day, mark):
        return None
    return {"student": student, "date": day, "mark": mark}


def warn_bad_line(number, line):
    """Предупреждает о непустой строке, которую не удалось разобрать."""
    if line.strip():
        logger.warning("строка %d пропущена: %r", number, line)


def parse_journal(lines):
    """Разбирает все строки, пропуская пустые и ошибочные."""
    records = []
    for number, line in enumerate(lines, start=1):
        record = parse_mark(line)
        if record is None:
            warn_bad_line(number, line)
        else:
            records.append(record)
    return records


def is_present(m):
    return m["mark"] not in ABSENT_MARKS


def count_by(records, field):
    """Считает пропуски, сгруппированные по полю field (студент или дата)."""
    counts = {}
    for r in records:
        counts[r[field]] = counts.get(r[field], 0) + int(not is_present(r))
    return counts


def count_absences(records):
    return count_by(records, "student")


def filter_after(records, cutoff):
    limit = date.fromisoformat(cutoff)
    return [r for r in records if date.fromisoformat(r["date"]) > limit]


def export_absences(per_student, path, limit=ABSENCE_LIMIT):
    with open(path, "w", encoding="utf-8") as f:
        f.write("student,absences\n")
        for name, cnt in per_student.items():
            if cnt > limit:
                f.write(f"{name},{cnt}\n")


HEADERS_JSON = {"Content-Type": "application/json"}


# Адрес фиксированный и только https, поэтому предупреждение S310 подавлено.
def send_to_server(data, key):
    """Отправляет JSON на сервер. Возвращает ответ или None при ошибке сети."""
    headers = {**HEADERS_JSON, "X-Api-Key": key}
    req = urllib.request.Request(API_URL, data=data.encode("utf-8"), headers=headers)
    try:
        resp = urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_SEC)  # noqa: S310
        with resp:
            return resp.read().decode("utf-8")
    except (urllib.error.URLError, TimeoutError) as err:
        logger.error("сервер недоступен: %s", err)
        return None


def most_absent(per_student, n):
    return sorted(per_student.items(), key=lambda kv: kv[1], reverse=True)[:n]


def daily_counts(records):
    return count_by(records, "date")


def upload(absences):
    """Отправляет ведомость на сервер и возвращает текст для вывода."""
    key = os.environ.get(API_KEY_ENV)
    if not key:
        return f"переменная {API_KEY_ENV} не задана, отправка пропущена"
    answer = send_to_server(json.dumps(absences, ensure_ascii=False), key)
    return "отправка не удалась" if answer is None else answer


def main():
    lines = load_journal(JOURNAL_FILE)
    if lines is None:
        print("не удалось прочитать журнал")
        return
    recent = filter_after(parse_journal(lines), CUTOFF_DATE)
    absences = count_absences(recent)
    export_absences(absences, EXPORT_FILE)
    print(upload(absences))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    main()
