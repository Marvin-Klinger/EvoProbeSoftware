import time
from datetime import datetime
from threading import Thread

from PyQt5 import QtWidgets as qtw
from PyQt5 import QtGui as qtg
from PyQt5.QtCore import Qt

import src.DefaultSettings as ds
from src.ExtraClasses import MeasurementDeviceType as mdType, CalibrationFactory


class MeasurementDevice:

    def __init__(self, data, settings=None):
        self.info = None
        self.keys = []
        self.units = [""] * len(self.keys)
        self.logging_keys = [key[:3] for key in self.keys]
        self.default_plot_keys = [False] * len(self.keys)
        self.calibration = CalibrationFactory.create_function(data.get("calibration", None))
        self.calibration_mapping = {}
        self.connected = False
        self.name = data.get("name", "no_name")
        self.hide_preview = False

        self.is_logging = False
        self.interval = 2
        self.last_reading = {}
        self.datahub = None
        self.logging_id = None
        self.start_time = None

    # gets raw readings from device
    def get_readings(self):
        return {}

    # converts readings to data usable by DataHub and applies calibration if available
    def get_logging_readings(self):
        readings = self.get_readings()
        readings = self.apply_calibration(readings)
        logging_readings = []
        for key in self.keys:
            logging_readings.append(readings[key])
        return logging_readings

    def apply_calibration(self, readings):
        if self.calibration is not None:
            for source, target in self.calibration_mapping.items():
                readings[target] = self.calibration(readings.get(source, 0))
        return readings

    def log_readings(self, readings):
        if self.datahub is not None and self.logging_id is not None:
            self.datahub.update_df(readings, self.logging_id)

    # configures physical device
    def configure(self, settings):
        pass

    # establishes connection to the physical device
    def connect(self):
        pass

    # connects to the devices asynchronously to not freeze the GUI
    def connect_async(self):
        t = Thread(target=self.connect, daemon=True)
        t.start()

    # starts routines necessary for measuring data
    def start_reading(self):
        pass

    # stops routines necessary for measuring data
    def stop_reading(self):
        pass

    # overridable method for reading thread
    @staticmethod
    def _run(device):
        while device.is_logging:
            readings = device.get_logging_readings()
            time_data = [datetime.now(), time.monotonic() - device.start_time]
            device.log_readings(time_data + readings)
            time.sleep(device.interval)

    # starts the logging and writing process
    def start_logging(self, datahub, logging_id: int, start_time):
        self.datahub = datahub
        self.logging_id = logging_id
        self.start_time = start_time
        self.is_logging = True

        t = Thread(daemon=True, target=(lambda: self._run(self)))
        t.start()

    # stops the logging and writing process
    def stop_logging(self):
        self.is_logging = False

    # returns the widget used for settings in GuiActive and its name
    def get_settings_tab(self):
        tab = qtw.QWidget()
        tab.setLayout(qtw.QVBoxLayout())
        tab.layout().addWidget(qtw.QLabel("here are settings"))
        return tab, self.name

    # overridable method for getting device specific card
    @staticmethod
    def get_card(gui_setup, data=None):
        print("getting card")
        return DeviceCard(gui_setup, data if data is not None else {})


# Used to display added MeasurementDevice info and options
class DeviceCard(qtw.QFrame):
    NAME = "Dummy"
    TYPE = mdType.DUMMY

    running_index = 0

    def __init__(self, gui_setup, data):
        super().__init__()

        self.gui_setup = gui_setup
        self.id = DeviceCard.running_index
        DeviceCard.running_index += 1
        self.gui_elements = {}

        self.type = self.TYPE
        self.name = data.get("name", self.NAME)

        self.setLayout(qtw.QVBoxLayout())
        self.layout().setSpacing(0)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.setFrameStyle(qtw.QFrame.StyledPanel | qtw.QFrame.Plain)
        self.setLineWidth(3)

        topbar = qtw.QWidget()
        topbar.setLayout(qtw.QHBoxLayout())
        topbar.layout().setContentsMargins(0, 0, 0, 0)
        topbar.layout().setSpacing(0)
        self.layout().addWidget(topbar)

        btn_size = (30, 30)
        info_btn = qtw.QPushButton("i")
        info_btn.setFixedSize(*btn_size)
        info_btn.setContentsMargins(0, 0, 0, 0)
        topbar.layout().addWidget(info_btn)
        topbar.layout().addStretch()
        edit_btn = qtw.QPushButton("Ξ")
        edit_btn.setFixedSize(*btn_size)
        edit_btn.setContentsMargins(0, 0, 0, 0)
        edit_btn.clicked.connect(self.open_edit_window)
        topbar.layout().addWidget(edit_btn)
        remove_btn = qtw.QPushButton("⨉")
        remove_btn.setFixedSize(*btn_size)
        remove_btn.setContentsMargins(0, 0, 0, 0)
        remove_btn.clicked.connect(lambda: self.gui_setup.remove_device(self))
        topbar.layout().addWidget(remove_btn)

        name_label = qtw.QLabel(self.name)
        name_label.setAlignment(Qt.AlignCenter)
        name_label.setFont(qtg.QFont("Bahnschrift", 26))
        name_label.setContentsMargins(20, 0, 20, 10)
        self.layout().addWidget(name_label)
        self.gui_elements["name"] = name_label

    # [deprecated] ("was split into get_device_data() and get_slot_data()")
    def get_data(self, extra=None):
        return {"id": self.id, "type": self.type, "name": self.name, "warning": "deprecated"}

    def get_device_data(self):
        return {"id": self.id, "type": self.type, "name": self.name}

    def get_slot_data(self, extra=None):
        return {"id": self.id, "type": self.type, "name": self.name}

    def get_extra(self, slot, selection=None):
        return qtw.QWidget()

    def open_edit_window(self):
        dlg = qtw.QDialog(self)
        dlg.setWindowTitle("edit")
        dlg.setFont(ds.FONT)
        layout = qtw.QVBoxLayout()
        dlg.setLayout(layout)

        # Settings
        form_holder = qtw.QWidget()
        form_holder.setFont(ds.FONT)
        form_layout = qtw.QFormLayout()
        form_holder.setLayout(form_layout)
        layout.addWidget(form_holder)
        name = qtw.QLineEdit()
        name.setText(self.name)
        form_layout.addRow("Name ", name)

        btn_holder = qtw.QWidget()
        btn_holder.setLayout(qtw.QHBoxLayout())
        btn_holder.setContentsMargins(0, 10, 0, 0)
        layout.addWidget(btn_holder)
        btn_holder.layout().addStretch()
        apply_btn = qtw.QPushButton("Apply")
        btn_holder.layout().addWidget(apply_btn)

        def apply_changes():
            self.name = name.text()
            self.gui_elements["name"].setText(self.name)
            self.gui_setup.update_slots()
            self.gui_setup.save_setup_settings()
            dlg.close()

        apply_btn.clicked.connect(apply_changes)

        dlg.exec()

