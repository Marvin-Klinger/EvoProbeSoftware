import sys

from src.Controller import Controller
import src.FileHandler as FileHandler


if __name__ == '__main__':
    print("programm started")
    print(FileHandler.ROOT_PATH)
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        input()
    FileHandler.setup_folder_structure()
    controller = Controller()
