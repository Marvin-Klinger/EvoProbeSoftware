import sys

from src.Controller import Controller
import src.FileHandler as FileHandler


if __name__ == '__main__':
    print("programm started")
    FileHandler.setup_folder_structure()
    controller = Controller()
