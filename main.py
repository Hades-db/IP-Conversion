from pathlib import Path

from App.calculator import calculate
from App.logger import save_results_to_file
from App.ui import format_results, print_welcome_message

LOG_FILE = Path(__file__).resolve().parent / "outputdata.txt"
EXIT_COMMANDS = {"exit", "quit", "q"}


def read_input(prompt: str) -> str:
    text = input(prompt).strip()
    if text.lower() in EXIT_COMMANDS:
        raise EOFError
    return text


def run():
    while True:
        ip_text = read_input("$:-Enter IP-Address (192.168.1.10 or 192.168.1.10/24) ==> ")
        if not ip_text:
            continue

        ip_text, slash, mask_text = ip_text.partition("/")
        if not slash:
            mask_text = read_input("$:-Enter Subnet mask (255.255.255.0 or /24) ==> ")
            if not mask_text:
                continue

        try:
            report = format_results(calculate(ip_text, mask_text))
        except ValueError as e:
            print(f"\nERROR: {e}. TRY AGAIN\n")
            continue

        print(report)
        try:
            save_results_to_file(LOG_FILE, report)
        except OSError as e:
            print(f"WARNING: the result was not saved to {LOG_FILE.name}: {e}\n")


def main():
    print_welcome_message()
    try:
        run()
    except (KeyboardInterrupt, EOFError):
        print("\nExiting program. Goodbye!")


if __name__ == "__main__":
    main()
