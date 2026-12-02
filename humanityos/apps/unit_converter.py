from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QVBoxLayout, QWidget


UNITS = {
    "Length": {"Meters": 1.0, "Kilometers": 1000.0, "Miles": 1609.344, "Feet": 0.3048},
    "Weight": {"Kilograms": 1.0, "Grams": 0.001, "Pounds": 0.45359237, "Ounces": 0.028349523125},
    "Volume": {"Liters": 1.0, "Milliliters": 0.001, "US gallons": 3.785411784, "Cups": 0.2365882365},
    "Temperature": {"Celsius": 1.0, "Fahrenheit": 1.0, "Kelvin": 1.0},
    "Time": {"Seconds": 1.0, "Minutes": 60.0, "Hours": 3600.0, "Days": 86400.0},
}


def convert_value(value: float, category: str, source: str, target: str) -> float:
    if category == "Temperature":
        celsius = {
            "Celsius": value,
            "Fahrenheit": (value - 32) * 5 / 9,
            "Kelvin": value - 273.15,
        }[source]
        result = {
            "Celsius": celsius,
            "Fahrenheit": celsius * 9 / 5 + 32,
            "Kelvin": celsius + 273.15,
        }[target]
    else:
        units = UNITS[category]
        result = value * units[source] / units[target]
    if not -1e100 < result < 1e100:
        raise ValueError("The converted value is out of range.")
    return result


class UnitConverterApp(QWidget):
    def __init__(self, _desktop):
        super().__init__()
        layout = QVBoxLayout(self)
        heading = QLabel("Unit Converter")
        heading.setStyleSheet("font-size:19pt;font-weight:650;")
        layout.addWidget(heading)
        form = QFormLayout()
        self.category = QComboBox()
        self.category.addItems(UNITS)
        self.value = QDoubleSpinBox()
        self.value.setRange(-1e12, 1e12)
        self.value.setDecimals(6)
        self.source = QComboBox()
        self.target = QComboBox()
        form.addRow("Convert", self.category)
        form.addRow("Value", self.value)
        form.addRow("From", self.source)
        form.addRow("To", self.target)
        layout.addLayout(form)
        self.result = QLabel()
        self.result.setStyleSheet("font-size:22pt;font-weight:600;")
        layout.addWidget(self.result)
        layout.addStretch(1)
        self.category.currentTextChanged.connect(self.update_units)
        self.value.valueChanged.connect(self.update_result)
        self.source.currentTextChanged.connect(self.update_result)
        self.target.currentTextChanged.connect(self.update_result)
        self.update_units(self.category.currentText())

    def update_units(self, category: str) -> None:
        units = list(UNITS[category])
        self.source.blockSignals(True)
        self.target.blockSignals(True)
        self.source.clear()
        self.target.clear()
        self.source.addItems(units)
        self.target.addItems(units)
        self.target.setCurrentIndex(1 if len(units) > 1 else 0)
        self.source.blockSignals(False)
        self.target.blockSignals(False)
        self.update_result()

    def update_result(self, *_args) -> None:
        if not self.source.currentText() or not self.target.currentText():
            return
        result = convert_value(
            self.value.value(),
            self.category.currentText(),
            self.source.currentText(),
            self.target.currentText(),
        )
        self.result.setText(f"{result:,.6g} {self.target.currentText()}")
