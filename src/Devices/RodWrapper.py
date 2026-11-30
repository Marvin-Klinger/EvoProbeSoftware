from src.ExtraClasses import MeasurementDeviceType as mdType, DeviceInfo, CalibrationFactory
from src.Devices.MeasurementDevice import MeasurementDevice
from src.Devices.QDInstrumentAPI import BridgeChannel, BridgeConfig, CalibrationMode, DriveMode
from src.Devices.QDInstrumentDevice import QDInstrumentDevice
import src.DefaultSettings as ds


class RodWrapper(MeasurementDevice):
    KEYS = ["current", "resistance", "temperature"]
    UNITS = ["A", "Ω", "K"]
    CALIBRATION_MAPPING = {"resistance": "temperature"}
    DEFAULT_PLOT_KEYS = [False, False, False]

    def __init__(self, data, settings=None):
        super().__init__({"name": "Rod"})
        self.qd_instrument = QDInstrumentDevice.get_device()
        self.info = DeviceInfo(name="Rod", version=0)

        # Thermometer
        self.bridge_channel = None

        for channel_data in data.get("channels", []):
            match channel_data.get("type", "").lower():
                case "cryopump":
                    pass
                case "thermometer":
                    self.setup_thermometer(channel_data)
                case "heater":
                    pass
                case "short circuit test":  # questionable naming here
                    pass

    def setup_thermometer(self, data):
        self.bridge_channel = BridgeChannel(data["channel"])
        self.calibration = CalibrationFactory.create_function(data.get("calibration", None))
        key_bool_map = [True, True, self.calibration is not None]
        self.keys = [key for key, use in zip(RodWrapper.KEYS, key_bool_map) if use]
        self.units = [unit for unit, use in zip(RodWrapper.UNITS, key_bool_map) if use]
        self.logging_keys = [f"{key[:3]}_{self.bridge_channel}" for key in self.keys]
        self.default_plot_keys = [state for state, use in zip(RodWrapper.DEFAULT_PLOT_KEYS, key_bool_map) if use]
        self.calibration_mapping = RodWrapper.CALIBRATION_MAPPING

    # gets raw readings from device
    def get_readings(self):
        return self.qd_instrument.get_channel_readings(self.bridge_channel)

    # configures physical device
    def configure(self, settings: BridgeConfig):
        self.qd_instrument.set_bridge_config(self.bridge_channel, settings)

    # establishes connection to the physical device
    def connect(self):
        self.qd_instrument.connect()
        self.connected = self.qd_instrument.connected

    # starts routines necessary for measuring data
    def start_reading(self):
        pass

    # stops routines necessary for measuring data
    def stop_reading(self):
        pass

