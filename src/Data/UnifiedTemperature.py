import numpy as np

from src.Devices.MeasurementDevice import MeasurementDevice
from src.ExtraClasses import DeviceInfo


class UnifiedTemperature(MeasurementDevice):
    KEYS = ["temperature"]
    UNITS = ["K"]
    DEFAULT_PLOT_KEYS = [True]

    def __init__(self, priority_list):
        super().__init__({"name": "UT"})
        self.priority_list = [(i, f"{i}-{key}") for i, key in priority_list]
        self.progress = 0
        self.info = DeviceInfo(name="UT", version=0)
        self.hide_preview = True

        self.keys = UnifiedTemperature.KEYS
        self.units = UnifiedTemperature.UNITS
        self.logging_keys = ["unified_temp"]
        self.default_plot_keys = UnifiedTemperature.DEFAULT_PLOT_KEYS

    # starts the logging and writing process
    def start_logging(self, datahub, logging_id: int, start_time):
        self.datahub = datahub
        self.datahub.add_subscriber(self)
        self.logging_id = logging_id
        self.is_logging = True

    # stops the logging and writing process
    def stop_logging(self):
        self.is_logging = False
        self.datahub.remove_subscriber(self)

    # checks and propagates new information when notified by datahub
    def update(self, logging_id):
        if logging_id == self.logging_id or self.progress >= len(self.datahub.dfs[0]):
            return

        row = self.datahub.dfs[0].iloc[self.progress]
        for id, key in self.priority_list:
            if self.datahub.logging_progress[id] > self.progress:
                if not np.isnan(row[key]):
                    self.progress += 1
                    self.datahub.update_df(list(row[["timestamp", "timedelta", key]]), self.logging_id)
                    return
            else:
                return

        self.progress += 1
        self.datahub.update_df(list(row[["timestamp", "timedelta"]]) + [np.nan], self.logging_id)
