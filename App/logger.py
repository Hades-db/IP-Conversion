from datetime import datetime


def save_results_to_file(filename, text: str):
    with open(filename, "a", encoding="utf-8") as file:
        file.write(f"===== {datetime.now():%Y-%m-%d %H:%M:%S} =====\n{text}\n")
