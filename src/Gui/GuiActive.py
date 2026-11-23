import time
import sys

from PyQt5 import QtWidgets as qtw
from PyQt5 import QtGui as qtg
from PyQt5.QtCore import Qt

import src.DefaultSettings as ds


class GuiActive(qtw.QWidget):

    def __init__(self, main_window, controller):
        super().__init__()
        self.main_window = main_window
        self.controller = controller
        self.datahub = self.controller.datahub if controller else None
        self.graph = self.datahub.graph if self.datahub else None

        self.setLayout(qtw.QVBoxLayout())
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.setFont(ds.FONT)
        self.tabs = qtw.QTabWidget()
        self.layout().addWidget(self.tabs)

        self.load_sequence_tab()
        self.load_graph_tab()
        self.load_device_tab()

        self.tabs.setCurrentIndex(1)

    def load_sequence_tab(self):
        tab = qtw.QWidget()
        self.tabs.addTab(tab, "Sequence")

    def load_graph_tab(self):
        tab = qtw.QWidget()
        layout = qtw.QHBoxLayout()
        tab.setLayout(layout)

        # Settings
        settings_holder = qtw.QWidget()
        settings_layout = qtw.QVBoxLayout()
        settings_holder.setLayout(settings_layout)
        layout.addWidget(settings_holder)

        settings_layout.addWidget(qtw.QLabel("Select X-Axis"))
        x_axis_select = qtw.QComboBox()
        for c in self.graph.x_axis_list:
            x_axis_select.addItem(c, c)
        x_axis_select.setCurrentIndex(self.graph.x_axis_list.index(self.graph.x_axis))
        settings_layout.addWidget(x_axis_select)
        x_axis_select.currentIndexChanged.connect(lambda i: self.graph.change_x_axis(x_axis_select.currentData()))
        settings_layout.addSpacing(10)

        settings_layout.addWidget(qtw.QLabel("Lines"))
        visibility_holder = qtw.QWidget()
        visibility_layout = qtw.QHBoxLayout()
        visibility_layout.setContentsMargins(0, 0, 0, 0)
        visibility_holder.setLayout(visibility_layout)
        settings_layout.addWidget(visibility_holder)
        show_btn = qtw.QPushButton("Show All")
        visibility_layout.addWidget(show_btn)
        show_btn.clicked.connect(self.graph.show_graphs)
        hide_btn = qtw.QPushButton("Hide All")
        visibility_layout.addWidget(hide_btn)
        hide_btn.clicked.connect(self.graph.hide_graphs)
        settings_layout.addSpacing(10)

        settings_layout.addWidget(qtw.QLabel("Legend"))
        legend_holder = qtw.QWidget()
        legend_layout = qtw.QHBoxLayout()
        legend_layout.setContentsMargins(0, 0, 0, 0)
        legend_holder.setLayout(legend_layout)
        settings_layout.addWidget(legend_holder)
        show_btn = qtw.QPushButton("Show Legend")
        legend_layout.addWidget(show_btn)
        show_btn.clicked.connect(lambda: self.graph.set_legend_visibility(True))
        hide_btn = qtw.QPushButton("Hide Legend")
        legend_layout.addWidget(hide_btn)
        hide_btn.clicked.connect(lambda: self.graph.set_legend_visibility(False))
        settings_layout.addSpacing(10)

        settings_layout.addWidget(qtw.QLabel("Graph"))
        graph_holder = qtw.QWidget()
        graph_layout = qtw.QHBoxLayout()
        graph_layout.setContentsMargins(0, 0, 0, 0)
        graph_holder.setLayout(graph_layout)
        settings_layout.addWidget(graph_holder)
        graph_layout.addWidget(qtw.QLabel("start from timedelta ="))
        start_point = qtw.QLineEdit("0")
        graph_layout.addWidget(start_point)
        start_point.setFont(ds.FONT)
        start_point.setValidator(qtg.QIntValidator())
        start_point.textEdited.connect(lambda: start_point.setStyleSheet("color: grey"))
        start_point.editingFinished.connect(
            lambda: start_point.setText(str(self.graph.set_start_from(start_point.text())))
        )
        start_point.editingFinished.connect(lambda: start_point.setStyleSheet("color: black"))
        start_from_now_btn = qtw.QPushButton("start from now")
        settings_layout.addWidget(start_from_now_btn)
        start_from_now_btn.clicked.connect(lambda: start_point.setText(str(
            self.graph.set_start_from(int(time.monotonic()-self.datahub.start_time))
        )))
        settings_layout.addSpacing(10)

        settings_layout.addStretch()
        settings_holder.setFixedWidth(settings_holder.sizeHint().width())

        # Graph
        layout.addWidget(self.graph)

        self.tabs.addTab(tab, "Graph")

    def load_device_tab(self):
        tab = qtw.QWidget()
        layout = qtw.QHBoxLayout()
        tab.setLayout(layout)

        sub_tab = qtw.QTabWidget()
        layout.addWidget(sub_tab)

        for device in self.controller.devices:
            settings, name = device.get_settings_tab()
            sub_tab.addTab(settings, name)

        self.tabs.addTab(tab, "Devices")


# if __name__ == "__main__":
#     app = qtw.QApplication(sys.argv)
#     main_window = qtw.QMainWindow()
#     a = GuiActive(None, None)
#     main_window.setCentralWidget(a)
#     main_window.show()
#     app.exec_()
