import sys
import threading

from PyQt5 import QtWidgets as qtw

from src.Data.DataHub import DataHub
import src.FileHandler as FileHandler
from src.Data.UnifiedTemperature import UnifiedTemperature
from src.ExtraClasses import MeasurementDeviceType as mdType
import src.DefaultSettings as ds
from src.Gui.GuiMain import GuiMain
from src.Devices.LakeshoreChannel import LakeshoreChannel
from src.Devices.QDInstrumentDevice import QDInstrumentDevice
from src.Devices.QDInstrumentChannel import QDInstrumentChannel
from src.Devices.RodWrapper import RodWrapper


class Controller:

    def __init__(self):
        self.devices = []
        self.datahub = None

        app = qtw.QApplication(sys.argv)
        self.main_window = GuiMain(self)
        app.exec_()

    # instantiates measurement_devices from data in setup.json
    def instantiate_devices(self):
        devices = []
        setup_json = FileHandler.get_setup_json()
        slots = setup_json.get("slots", [])
        settings = {d["id"]: d for d in setup_json.get("devices", [])}
        for i, slot in enumerate(slots):
            if slot is None:
                continue

            print(slot)
            match slot.get("type", None):
                case mdType.LAKESHORE:
                    devices.append(LakeshoreChannel(slot, settings.get(slot["id"], None)))
                case mdType.QDInstrument:
                    devices.append(QDInstrumentChannel(slot, settings.get(slot["id"], None)))
                case _:
                    pass
        priority_list = []
        for i, d in enumerate(devices):
            if d.calibration is not None:
                t_key = list(d.calibration_mapping.values())[0]
                priority_list.append((i+1, d.logging_keys[d.keys.index(t_key)]))
        rods = FileHandler.get_rods()
        rods = [rod for rod in rods if rod.get("id", "") == setup_json.get("rod", None)]
        rod = rods[0] if len(rods) == 1 else ds.ROD_SETTINGS
        rod_wrapper = RodWrapper(rod)
        devices.append(rod_wrapper)
        if rod_wrapper.calibration is not None:
            t_key = list(rod_wrapper.calibration_mapping.values())[0]
            priority_list.append((len(devices), rod_wrapper.logging_keys[rod_wrapper.keys.index(t_key)]))
        devices.append(QDInstrumentDevice.get_device())
        priority_list.append((len(devices), "temp"))
        print(priority_list)
        devices.append(UnifiedTemperature(priority_list))

        self.devices = devices
        print("Devices:", self.devices)

        for device in self.devices:
            device.connect_async()

        for device in self.devices:
            t = threading.Thread(target=device.start_reading, daemon=True)
            t.start()

    # starts the data reading and logging process and selected sequence
    def start_sequence(self, save_path):
        self.datahub = DataHub(self.devices, save_path, self)
        self.datahub.start_logging()

