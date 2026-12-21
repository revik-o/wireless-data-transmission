import os
import sys

PLAIN_NAMES = [
    "plain.txt",
    "with space.txt",
    "Отчёт за квартал.txt",
    "日本語.txt",
    "quote'single.txt",
    'quote"double.txt',
    "dollar$HOME.txt",
    "back`tick`.txt",
    "-dash.txt",
    "percent%20name.txt",
    "semi;colon&amp.txt",
    "new\nline.txt",
]
INVALID_UTF8_NAME = b"bad-\xff-name.txt"
MANY_FILE_COUNT = 30
FOLDER_NAME = "Sub Folder"


def create_test_tree(root_folder):
    root_bytes = os.fsencode(root_folder)
    os.makedirs(root_bytes, exist_ok=True)
    os.makedirs(os.path.join(root_bytes, FOLDER_NAME.encode()), exist_ok=True)
    names = [name.encode() for name in PLAIN_NAMES] + [INVALID_UTF8_NAME]
    names += [f"many {number}.dat".encode() for number in range(1, MANY_FILE_COUNT + 1)]
    for name in names:
        open(os.path.join(root_bytes, name), "wb").close()


if __name__ == "__main__":
    create_test_tree(sys.argv[1])
