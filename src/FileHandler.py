import json
import os
import sys

ROOT_PATH = os.path.abspath(os.path.join(sys._MEIPASS, "..")) \
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS") \
    else os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SETUP_PATH = os.path.abspath(os.path.join(ROOT_PATH, "persistent", "setup.json"))
USER_DATA_PATH = os.path.abspath(os.path.join(ROOT_PATH, "persistent", "user_data.json"))
PUCK_DIR_PATH = os.path.abspath(os.path.join(ROOT_PATH, "persistent", "pucks"))
ROD_DIR_PATH = os.path.abspath(os.path.join(ROOT_PATH, "persistent", "rods"))
VERSION_PATH = os.path.abspath(os.path.join(ROOT_PATH, "version.txt"))


def get_json(path):
    if not os.path.exists(path):
        return {}

    with open(path, "r") as file:
        try:
            s = "".join(file.readlines())
            return json.loads(s)
        except:
            return {}


def save_json(path, data):
    directory = os.path.abspath(os.path.join(path, ".."))
    if not os.path.exists(directory):
        print("creating directory")
        os.mkdir(directory)

    with open(path, "w") as file:
        s = json.dumps(data, indent=4)
        file.write(s)


def get_setup_json():
    data = get_json(SETUP_PATH)
    if "devices" in data:
        return data
    else:
        return {"devices": []}


# TODO: overwrite only values in data ?
def save_setup_json(data):
    save_json(SETUP_PATH, data)


def get_user_data_json():
    data = get_json(USER_DATA_PATH)
    if len(data):
        return data
    else:
        return {"save_path": os.path.abspath(os.path.join(ROOT_PATH, "data", "out.csv"))}


def save_user_data_json(data):
    save_json(USER_DATA_PATH, data)


def get_pucks():
    files = [file for file in os.listdir(PUCK_DIR_PATH) if file.endswith(".json")]
    pucks = [get_json(os.path.join(PUCK_DIR_PATH, file)) for file in files]
    return pucks


def get_rods():
    files = [file for file in os.listdir(ROD_DIR_PATH) if file.endswith(".json")]
    rods = [get_json(os.path.join(ROD_DIR_PATH, file)) for file in files]
    return rods


def get_version():
    path = VERSION_PATH
    if not os.path.exists(path):
        return ""

    with open(path, "r") as file:
        try:
            s = "".join(file.readlines()).strip()
            return s
        except:
            return ""


def setup_folder_structure():
    if not os.path.exists(os.path.join(ROOT_PATH, "persistent")):
        os.mkdir(os.path.join(ROOT_PATH, "persistent"))
    if not os.path.exists(os.path.join(ROOT_PATH, "persistent", "pucks")):
        os.mkdir(os.path.join(ROOT_PATH, "persistent", "pucks"))
    if not os.path.exists(os.path.join(ROOT_PATH, "persistent", "rods")):
        os.mkdir(os.path.join(ROOT_PATH, "persistent", "rods"))
    if not os.path.exists(os.path.join(ROOT_PATH, "data")):
        os.mkdir(os.path.join(ROOT_PATH, "data"))
