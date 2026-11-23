import time
from collections import deque
from threading import Thread, Lock
import numpy as np
from lakeshore import Model372, Model372InputSetupSettings

from PyQt5 import QtWidgets as qtw
from PyQt5 import QtGui as qtg
from PyQt5.QtCore import Qt, QTimer

from src.Gui.GuiThread import GuiThread
from src.Mocks.Model372Mock import Model372Mock
from src.ExtraClasses import MeasurementDeviceType as mdType
import src.DefaultSettings as ds
from src.Gui.GuiHelper import range_text_converter
from src.Devices.MeasurementDevice import DeviceCard
import src.FileHandler as FileHandler


class LakeshoreDevice:
    IP_ADDRESS = "192.168.0.12"
    BAUD_RATE = 57600
    SCANNER_SETTLE_TIME = 3

    Devices = {}

    def __init__(self, scanner_interval=7, baud_rate=BAUD_RATE, ip_address=IP_ADDRESS):

        self.lakeshore: Model372 = None
        self.input_channels = []
        self.filter_times = {}
        self.scanner_queue = deque()
        self.scanner_interval = scanner_interval
        self.baud_rate = baud_rate
        self.ip_address = ip_address
        self.current_channel = None
        self.is_ready = False
        self.filter_is_ready = False
        self.is_cycling = False
        self.cycle_is_alive = False
        self.connected = False
        self.lock = Lock()

        self.info = None

        self.scanner_ready_thread_id = 0
        self.current_filter_time = 0

        self.debug = FileHandler.get_user_data_json().get("debug", False)

    def add_channel(self, channel: Model372.InputChannel):
        self.lock.acquire()
        self.input_channels.append(channel)
        if channel != Model372.InputChannel.CONTROL:
            self.scanner_queue.append(channel)
        self.lock.release()

    # starts changing scanner position every scanner_interval
    def start_scanner_cycle(self):
        self.lock.acquire()
        if self.is_cycling:
            self.lock.release()
            return

        if len(self.scanner_queue) <= 1:
            print("scanner cycling not necessary")
            self.set_next_scanner_position()
            self.is_cycling = False
            self.lock.release()
            return

        self.is_cycling = True
        if self.cycle_is_alive:
            self.lock.release()
            return
        self.lock.release()

        def cycle():
            self.lock.acquire()
            self.cycle_is_alive = True
            while self.is_cycling:
                self.lock.release()
                self.set_next_scanner_position()
                time.sleep(LakeshoreDevice.SCANNER_SETTLE_TIME + self.current_filter_time + self.scanner_interval)
                self.lock.acquire()
            self.cycle_is_alive = False
            self.lock.release()

        t = Thread(target=cycle, daemon=True)
        print("starting scanner cycle")
        print(self.scanner_queue)
        t.start()

    # stops the scanner cycling
    def stop_scanner_cycle(self):
        self.lock.acquire()
        self.is_cycling = False
        self.lock.release()

    # gets raw readings from device and applies calibration if necessary
    def get_readings(self, input_channel: Model372.InputChannel):
        self.lock.acquire()
        readings = {k: np.nan for k in ["kelvin", "resistance", "power", "quadrature"]}
        if (not self.connected or (self.current_channel != input_channel or not self.is_ready) and
                input_channel != Model372.InputChannel.CONTROL):
            self.lock.release()
            return readings
        try:
            readings = self.lakeshore.get_all_input_readings(input_channel.value)
        except:
            print("couldn't read lakeshore ch ", input_channel)
        self.lock.release()
        return readings

    # sets scanner to next channel in scanner_queue
    def set_next_scanner_position(self):
        if len(self.scanner_queue) and self.connected:
            channel = self.scanner_queue.popleft()
            if self.current_channel == channel:
                self.scanner_queue.append(channel)
                return

            self.set_scanner_position(channel)
            self.scanner_queue.append(channel)

    def set_scanner_position(self, input_channel: Model372.InputChannel):
        if input_channel == Model372.InputChannel.CONTROL:
            return

        self.lakeshore.set_scanner_status(input_channel.value, False)
        self.current_channel = input_channel
        self.is_ready = False
        self.filter_is_ready = False
        self.scanner_ready_thread_id = (self.scanner_ready_thread_id+1) % 0b10000000

        if input_channel not in self.filter_times:
            self.filter_times[input_channel] = self.lakeshore.get_filter(input_channel.value).get("settle_time", 0)
        self.current_filter_time = self.filter_times[input_channel]

        def wait_for_ready():
            id = self.scanner_ready_thread_id
            time.sleep(LakeshoreDevice.SCANNER_SETTLE_TIME)
            if id == self.scanner_ready_thread_id:
                self.is_ready = True
                time.sleep(self.current_filter_time)
                if id == self.scanner_ready_thread_id:
                    self.filter_is_ready = True

        t = Thread(target=wait_for_ready, daemon=True)
        t.start()

    # gets scanner position from the physical device
    def get_scanner_position(self):
        try:
            return Model372.InputChannel(self.lakeshore.get_scanner_status()["input_channel"])
        except:
            return None

    # configures physical device
    def configure(self, input_channel: Model372.InputChannel, settings: Model372InputSetupSettings):
        self.lakeshore.configure_input(input_channel.value, settings)

    # returns ChannelInputSetupSettings for Channel
    def get_input_setup_parameters(self, input_channel: Model372.InputChannel) -> Model372InputSetupSettings:
        return self.lakeshore.get_input_setup_parameters(input_channel.value)

    def set_filter(self, input_channel: Model372.InputChannel, state, settle_time, window):
        self.lakeshore.set_filter(input_channel.value, state, settle_time, window)

    def get_filter(self, input_channel: Model372.InputChannel):
        return self.lakeshore.get_filter(input_channel.value)

    def set_excitation_frequency(self, input_channel: Model372.InputChannel, frequency: Model372.InputFrequency):
        self.lakeshore.set_excitation_frequency(input_channel.value, frequency)

    def get_excitation_frequency(self, input_channel: Model372.InputChannel) -> Model372.InputFrequency:
        return self.lakeshore.get_excitation_frequency(input_channel.value)

    # establishes connection to the physical device
    def connect(self, use_usb=False, use_ip=False):
        print("connecting to lakeshore ...")
        self.lock.acquire(blocking=True)
        if self.lakeshore is not None:
            print("already connected")
            self.lock.release()
            return

        if self.debug:
            self.lakeshore = Model372Mock(baud_rate=None)
            self.connected = True
            print("connection successful")
            self.lock.release()
            return

        if use_usb == use_ip:
            use_usb = True
            use_ip = False

        if use_usb:
            try:
                self.lakeshore = Model372(baud_rate=self.baud_rate)
            except:
                print("couldn't connect to lakeshore using usb\n"
                      "trying again ...")
                try:
                    self.lakeshore = Model372(baud_rate=self.baud_rate)
                except:
                    print("still couldn't connect to lakeshore using usb\n"
                          "aborting process")
                    self.connected = False
                    self.lock.release()
                    return
        elif use_ip:
            try:
                self.lakeshore = Model372(baud_rate=None, ip_address=self.ip_address)
            except:
                print("couldn't connect to lakeshore using ethernet\n"
                      "trying again ...")
                try:
                    self.lakeshore = Model372(baud_rate=None, ip_address=self.ip_address)
                except:
                    print("still couldn't connect to lakeshore using ethernet\n"
                          "aborting process")
                    self.connected = False
                    self.lock.release()
                    return
        self.connected = True
        print("connection successful")
        self.lock.release()

    def disconnect(self):
        if not self.connected:
            return

        try:
            self.lakeshore.disconnect_usb()
        except:
            try:
                self.lakeshore.disconnect_tcp()
            except:
                pass
        self.connected = False

    @staticmethod
    def get_card(gui_setup, data=None):
        print("getting card")
        return LakeshoreCard(gui_setup, data if data is not None else {})

    @staticmethod
    def get_device(id: int):
        if id not in LakeshoreDevice.Devices:
            LakeshoreDevice.Devices[id] = LakeshoreDevice()

        return LakeshoreDevice.Devices[id]


class LakeshoreCard(DeviceCard):
    NAME = "Lakeshore"
    TYPE = mdType.LAKESHORE

    def __init__(self, gui_setup, data):
        super().__init__(gui_setup, data)

        self.use_usb = data.get("use_usb", True)
        self.baud_rate = data.get("baud_rate", 57600)
        self.use_ip = data.get("use_ip", False)
        self.ip = data.get("ip", "192.168.0.12")

        self.channel_forms = []

        if self.use_usb == self.use_ip:
            self.use_usb = True
            self.use_ip = False

        # references for live editing
        self.connection_status = None
        self.reconnect_btn = None
        self.tabs = None
        self.lakeshore = None
        self.reading_timer = None

    def get_device_data(self, extra=None):
        data = {"id": self.id, "type": self.type, "name": self.name,
                "use_usb": self.use_usb, "baud_rate": self.baud_rate,
                "use_ip": self.use_ip, "ip": self.ip}
        return data

    def get_slot_data(self, extra=None):
        data = {"id": self.id, "type": self.type, "name": self.name}
        if extra is not None:
            data["channel"] = extra.currentData().value
        return data

    def get_extra(self, slot, selection=None):
        index = selection if selection is not None else 0
        extra = qtw.QComboBox()
        extra.addItem("Channel A", Model372.InputChannel.CONTROL)
        for i in range(1, 5):
            extra.addItem(f"Channel {i}", Model372.InputChannel(i))
        extra.setCurrentIndex(index)

        def on_change():
            self.gui_setup.slot_selections[slot]["extra"] = extra.currentIndex()
            self.gui_setup.save_setup_settings()

        extra.activated.connect(on_change)
        return extra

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

        connection_mode_holder = qtw.QWidget()
        connection_mode_holder.setLayout(qtw.QHBoxLayout())
        layout.addWidget(connection_mode_holder)

        usb_holder = qtw.QWidget()
        usb_holder.setLayout(qtw.QVBoxLayout())
        connection_mode_holder.layout().addWidget(usb_holder)
        use_usb = qtw.QCheckBox("use usb")
        use_usb.setChecked(self.use_usb)
        usb_holder.layout().addWidget(use_usb)
        baud_rate = qtw.QLineEdit()
        baud_rate.setValidator(qtg.QIntValidator())
        baud_rate.setText(str(self.baud_rate))
        baud_rate.setEnabled(self.use_usb)
        usb_holder.layout().addWidget(baud_rate)

        ip_holder = qtw.QWidget()
        ip_holder.setLayout(qtw.QVBoxLayout())
        connection_mode_holder.layout().addWidget(ip_holder)
        use_ip = qtw.QCheckBox("use ip")
        use_ip.setChecked(self.use_ip)
        ip_holder.layout().addWidget(use_ip)
        ip_address = qtw.QLineEdit()
        ip_address.setInputMask("000.000.0.00;_")
        ip_address.setText(self.ip)
        ip_address.setEnabled(self.use_ip)
        ip_holder.layout().addWidget(ip_address)

        def connection_mode_change(usb_toggled=False, ip_toggled=False):
            if usb_toggled:
                baud_rate.setEnabled(use_usb.isChecked())
                ip_address.setDisabled(use_usb.isChecked())
                use_ip.setChecked(not use_usb.isChecked())
            elif ip_toggled:
                baud_rate.setDisabled(use_ip.isChecked())
                use_usb.setChecked(not use_ip.isChecked())
                ip_address.setEnabled(use_ip.isChecked())

        use_usb.stateChanged.connect(lambda: connection_mode_change(usb_toggled=True))
        use_ip.stateChanged.connect(lambda: connection_mode_change(ip_toggled=True))

        connection_mode_holder.layout().addStretch()
        form_layout.addRow(connection_mode_holder)

        connection_holder = qtw.QWidget()
        connection_holder.setLayout(qtw.QHBoxLayout())
        form_layout.addRow(connection_holder)
        connection_status = qtw.QLabel("● connecting...")
        connection_holder.layout().addWidget(connection_status)
        connection_status.setStyleSheet("color: orange")
        connection_status.setFont(ds.FONT)
        reconnect_btn = qtw.QPushButton("↻")
        reconnect_btn.setContentsMargins(0, 0, 0, 0)
        reconnect_btn.setFixedSize(25, 25)
        reconnect_btn.hide()
        connection_holder.layout().addWidget(reconnect_btn)
        connection_holder.layout().addStretch()
        self.connection_status = connection_status
        self.reconnect_btn = reconnect_btn

        # Channel Settings
        tabs = qtw.QTabWidget()
        layout.addWidget(tabs)
        tabs.hide()
        self.tabs = tabs

        self.channel_forms = []
        for ch in range(5):
            channel_holder = qtw.QWidget()
            form_layout = qtw.QFormLayout()
            channel_holder.setLayout(form_layout)
            tabs.addTab(channel_holder, f"Ch_{'A' if ch == 0 else ch}")
            channel_form = {"channel": "A" if ch == 0 else ch}

            readings = qtw.QLabel("[...]")
            readings.setContentsMargins(0, 0, 0, 10)
            form_layout.addRow(readings)
            channel_form["readings"] = readings

            excitation_frequency = qtw.QComboBox()
            for item in Model372.InputFrequency:
                excitation_frequency.addItem(range_text_converter(item.name), item)
                channel_form["excitation_frequency"] = excitation_frequency

            if ch != 0:  # is not Control Channel
                form_layout.addRow("Excitation Frequency ", excitation_frequency)

                def on_change_frequency(index):
                    for i in range(1, 5):
                        self.channel_forms[i]["excitation_frequency"].setCurrentIndex(index)

                excitation_frequency.currentIndexChanged.connect(on_change_frequency)

                excitation_mode = qtw.QComboBox()
                excitation_mode.addItem("voltage", Model372.SensorExcitationMode.VOLTAGE)
                excitation_mode.addItem("current", Model372.SensorExcitationMode.CURRENT)
                form_layout.addRow("Excitation Mode ", excitation_mode)
                channel_form["excitation_mode"] = excitation_mode
            else:
                form_layout.addRow("Excitation Frequency ", excitation_frequency)

            excitation_range = qtw.QComboBox()
            for x in (Model372.MeasurementInputVoltageRange if ch != 0 else Model372.ControlInputCurrentRange):
                excitation_range.addItem(range_text_converter(x.name), x)
            form_layout.addRow("Excitation Range ", excitation_range)
            channel_form["excitation_range"] = excitation_range

            auto_range = qtw.QCheckBox()
            auto_range.setStyleSheet("QCheckBox::indicator { width:20px; height: 20px;}")
            form_layout.addRow("Auto Range ", auto_range)
            channel_form["auto_range"] = auto_range

            if ch != 0:
                resistance_range = qtw.QComboBox()
                for x in Model372.MeasurementInputResistance:
                    resistance_range.addItem(range_text_converter(x.name), x)
                resistance_range.setCurrentIndex(9)  # MeasurementInputResistance.RANGE_63_POINT_2_KIL_OHMS
                form_layout.addRow("Resistance Range ", resistance_range)
                channel_form["resistance_range"] = resistance_range

                def on_excitation_mode_changed(value=0, _excitation_range=None):
                    if _excitation_range is None:
                        return

                    _excitation_range.clear()
                    if value == Model372.SensorExcitationMode.CURRENT:
                        for x in Model372.MeasurementInputCurrentRange:
                            _excitation_range.addItem(range_text_converter(x.name), x)
                        _excitation_range.setCurrentIndex(16)  # MeasurementInputCurrentRange.RANGE_100_MICRO_AMPS
                    else:  # voltage TODO: sensible default value
                        for x in Model372.MeasurementInputVoltageRange:
                            _excitation_range.addItem(range_text_converter(x.name), x)
                        _excitation_range.setCurrentIndex(0)

                excitation_mode.currentIndexChanged.connect(
                    lambda x, y=excitation_range: on_excitation_mode_changed(x, y))

            use_filter = qtw.QCheckBox()
            use_filter.setStyleSheet("QCheckBox::indicator { width:20px; height: 20px;}")
            use_filter.setChecked(True)
            form_layout.addRow("use filter ", use_filter)
            channel_form["use_filter"] = use_filter

            settle_time = qtw.QSpinBox()
            settle_time.setRange(1, 200)
            settle_time.setValue(5)
            settle_time.setSuffix("s")
            settle_time.setButtonSymbols(qtw.QAbstractSpinBox.ButtonSymbols.NoButtons)
            form_layout.addRow("settle time (1-200s) ", settle_time)
            channel_form["settle_time"] = settle_time

            window = qtw.QSpinBox()
            window.setRange(1, 80)
            window.setValue(10)
            window.setSuffix("%")
            window.setButtonSymbols(qtw.QAbstractSpinBox.ButtonSymbols.NoButtons)
            form_layout.addRow("window (1-80%) ", window)
            channel_form["window"] = window

            def use_filter_changed(is_checked, _settle_time, _window):
                _settle_time.setEnabled(is_checked)
                _window.setEnabled(is_checked)

            use_filter.stateChanged.connect(lambda a, b=settle_time, c=window: use_filter_changed(a, b, c))

            self.channel_forms.append(channel_form)

        def tab_changed(x):
            if x > 0:
                self.lakeshore.set_scanner_position(Model372.InputChannel(x))

        self.tabs.currentChanged.connect(tab_changed)

        def connect_lakeshore():
            self.lakeshore = LakeshoreDevice.get_device(self.id)
            self.lakeshore.baud_rate = int(baud_rate.text()) if baud_rate.text().isdigit() else 0
            self.lakeshore.ip_address = ip_address.text()
            self.lakeshore.connect(use_usb.isChecked(), use_ip.isChecked())

        def update_display():
            print("updating display")
            if not self.lakeshore.connected:
                self.connection_status.setText("● Not Connected")
                self.connection_status.setStyleSheet("color: red")
                self.connection_status.setFont(ds.FONT)
                self.reconnect_btn.show()
                return

            self.connection_status.setText("● Connected")
            self.connection_status.setStyleSheet("color: green")
            self.connection_status.setFont(ds.FONT)
            self.tabs.show()
            # self.reconnect_btn.show()

            for ch in range(5):
                settings = self.lakeshore.get_input_setup_parameters(Model372.InputChannel("A" if ch == 0 else ch))
                form = self.channel_forms[ch]
                form["excitation_frequency"].setCurrentIndex(
                    self.lakeshore.get_excitation_frequency(Model372.InputChannel("A" if ch == 0 else 0)).value - 1)
                if ch != 0:
                    form["excitation_mode"].setCurrentIndex(settings.mode.value)
                    form["resistance_range"].setCurrentIndex(settings.resistance_range.value - 1)
                form["excitation_range"].setCurrentIndex(settings.excitation_range.value - 1)
                form["auto_range"].setChecked(settings.auto_range.value)
                filter_settings = self.lakeshore.get_filter(Model372.InputChannel("A" if ch == 0 else ch))
                form["use_filter"].setChecked(filter_settings["state"])
                form["settle_time"].setValue(filter_settings["settle_time"])
                form["window"].setValue(filter_settings["window"])

            self.reading_timer = QTimer()

            def update_readings():
                for ch in range(len(self.channel_forms)):
                    reading = self.lakeshore.get_readings(Model372.InputChannel("A" if ch == 0 else ch))
                    formatted = "[" + ", ".join([f"{k[:3]}: {v:.2f}" for k, v in reading.items()]) + "]"
                    try:
                        self.channel_forms[ch]["readings"].setText(formatted)
                    except RuntimeError:
                        print("runtime err in edit window")
                        self.reading_timer.stop()
                        return

            self.reading_timer.timeout.connect(update_readings)
            self.reading_timer.start(1000)

        t = GuiThread(target=connect_lakeshore)
        t.start()
        t.finished.connect(update_display)

        def reconnect():
            self.connection_status.setText("● connecting...")
            self.connection_status.setStyleSheet("color: orange")
            self.connection_status.setFont(ds.FONT)
            self.reconnect_btn.hide()
            t = Thread(daemon=True, target=update_display)
            t.start()

        self.reconnect_btn.clicked.connect(reconnect)

        # Bottom Buttons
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
            self.use_usb = use_usb.isChecked()
            self.baud_rate = baud_rate.text()
            self.use_ip = use_ip.isChecked()
            self.ip = ip_address.text()
            self.gui_setup.update_slots()
            self.gui_setup.save_setup_settings()
            # dlg.close()

            if self.lakeshore is not None and self.lakeshore.connected:
                self.lakeshore.set_excitation_frequency(Model372.InputChannel.CONTROL,
                                                        self.channel_forms[0]["excitation_frequency"].currentData())
                self.lakeshore.set_excitation_frequency(Model372.InputChannel(0),
                                                        self.channel_forms[1]["excitation_frequency"].currentData())
                for ch in range(5):
                    form = self.channel_forms[ch]
                    if ch == 0:
                        settings = Model372InputSetupSettings(mode=Model372.SensorExcitationMode.CURRENT,
                                                              excitation_range=form["excitation_range"].currentData(),
                                                              auto_range=Model372.AutoRangeMode(
                                                                  form["auto_range"].isChecked()),
                                                              current_source_shunted=False,
                                                              units=Model372.InputSensorUnits.OHMS)
                        self.lakeshore.configure(Model372.InputChannel("A"), settings)
                    else:
                        settings = Model372InputSetupSettings(mode=form["excitation_mode"].currentData(),
                                                              excitation_range=form["excitation_range"].currentData(),
                                                              auto_range=Model372.AutoRangeMode(
                                                                  form["auto_range"].isChecked()),
                                                              current_source_shunted=False,
                                                              units=Model372.InputSensorUnits.OHMS,
                                                              resistance_range=form["resistance_range"].currentData())
                        self.lakeshore.configure(Model372.InputChannel(ch), settings)

                    self.lakeshore.set_filter(input_channel=Model372.InputChannel("A" if ch == 0 else ch),
                                              state=form["use_filter"].isChecked(),
                                              settle_time=form["settle_time"].value(),
                                              window=form["window"].value())

        apply_btn.clicked.connect(apply_changes)

        dlg.exec()
        try:
            self.reading_timer.stop()
        except AttributeError:
            pass
