from __future__ import annotations


import json
from datetime import date, timedelta


import psutil
from PySide6.QtCore import QUrl, QUrlQuery, Qt, QTimer
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QDialog, QFrame, QGridLayout, QLabel, QPushButton, QVBoxLayout


from humanityos.core.paths import data_directory
from humanityos.ui.theme import stylesheet




class DesktopWidgets(QDialog):
   def __init__(self, desktop):
       super().__init__(desktop, Qt.WindowType.Popup)
       self.desktop = desktop
       self.setWindowTitle("Widgets")
       self.setMinimumWidth(390)
       self.setStyleSheet(stylesheet(desktop.preferences["theme"], desktop.preferences["accent"]))
       layout = QVBoxLayout(self)
       heading = QLabel("Your widgets")
       heading.setStyleSheet("font-size:17pt;font-weight:650;")
       layout.addWidget(heading)
       metrics = QFrame()
       metrics.setObjectName("card")
       grid = QGridLayout(metrics)
       grid.addWidget(QLabel("Battery"), 0, 0)
       self.battery = QLabel("Checking…")
       grid.addWidget(self.battery, 0, 1)
       grid.addWidget(QLabel("Storage"), 1, 0)
       self.storage = QLabel("Checking…")
       grid.addWidget(self.storage, 1, 1)
       grid.addWidget(QLabel("Network"), 2, 0)
       self.network = QLabel("Checking…")
       grid.addWidget(self.network, 2, 1)
       layout.addWidget(metrics)
       upcoming_title = QLabel("Upcoming events · next 7 days")
       upcoming_title.setStyleSheet("font-weight:600;")
       layout.addWidget(upcoming_title)
       self.events = QLabel()
       self.events.setWordWrap(True)
       self.events.setObjectName("secondaryText")
       layout.addWidget(self.events)
       weather_title = QLabel("Weather")
       weather_title.setStyleSheet("font-weight:600;")
       layout.addWidget(weather_title)
       self.weather = QLabel()
       self.weather.setWordWrap(True)
       self.weather.setObjectName("secondaryText")
       layout.addWidget(self.weather)
       self.weather_action = QPushButton("Refresh weather")
       self.weather_action.clicked.connect(self.refresh_weather)
       layout.addWidget(self.weather_action)
       privacy = QLabel(
           "Weather is optional. When configured, only the city name is sent to Open-Meteo "
           "for a forecast; HUMANITYOS does not request precise location."
       )
       privacy.setWordWrap(True)
       privacy.setObjectName("secondaryText")
       layout.addWidget(privacy)
       self.network_manager = QNetworkAccessManager(self)
       self.refresh_timer = QTimer(self)
       self.refresh_timer.timeout.connect(self.refresh_metrics)
       self.refresh_timer.start(30_000)
       self.refresh_metrics()
       self.refresh_events()
       self.refresh_weather()


   def refresh_metrics(self) -> None:
       try:
           battery = psutil.sensors_battery()
           self.battery.setText(
               f"{battery.percent:.0f}%" + (" · charging" if battery.power_plugged else "")
               if battery
               else "Not available on this device"
           )
           root = data_directory().anchor or str(data_directory())
           disk = psutil.disk_usage(root)
           self.storage.setText(
               f"{disk.free / 1024**3:.1f} GB free of {disk.total / 1024**3:.1f} GB"
           )
           traffic = psutil.net_io_counters()
           self.network.setText(
               f"↓ {traffic.bytes_recv / 1024**2:.0f} MB  ·  "
               f"↑ {traffic.bytes_sent / 1024**2:.0f} MB"
               if traffic
               else "Not available"
           )
       except (OSError, psutil.Error) as error:
           self.battery.setText("Metrics unavailable")
           self.storage.setText(str(error))
           self.network.setText("Metrics unavailable")


   def refresh_events(self) -> None:
       today = date.today()
       end = today + timedelta(days=7)
       with self.desktop.database.connect() as connection:
           rows = connection.execute(
               """SELECT title, event_date FROM calendar_events
               WHERE profile_id = ? AND event_date BETWEEN ? AND ?
               ORDER BY event_date, title LIMIT 8""",
               (self.desktop.profile.profile_id, today.isoformat(), end.isoformat()),
           ).fetchall()
       self.events.setText(
           "\n".join(f"{row['event_date']} · {row['title']}" for row in rows)
           if rows
           else "No events scheduled this week."
       )


   def refresh_weather(self) -> None:
       city = self.desktop.preferences.get("weather_city", "").strip()
       if not city:
           self.weather.setText("Off · add a city in System Settings to enable.")
           self.weather_action.setEnabled(False)
           return
       self.weather_action.setEnabled(False)
       self.weather.setText(f"Looking up weather for {city}…")
       url = QUrl("https://geocoding-api.open-meteo.com/v1/search")
       query = QUrlQuery()
       query.addQueryItem("name", city)
       query.addQueryItem("count", "1")
       query.addQueryItem("language", "en")
       query.addQueryItem("format", "json")
       url.setQuery(query)
       request = QNetworkRequest(url)
       request.setTransferTimeout(10_000)
       reply = self.network_manager.get(request)
       reply.finished.connect(lambda: self._geocoding_finished(reply, city))


   def _geocoding_finished(self, reply: QNetworkReply, city: str) -> None:
       self.weather_action.setEnabled(True)
       if reply.error() != QNetworkReply.NetworkError.NoError:
           self.weather.setText(f"Weather unavailable: {reply.errorString()}")
           reply.deleteLater()
           return
       try:
           data = json.loads(bytes(reply.readAll()).decode("utf-8"))
           if not isinstance(data, dict):
               raise ValueError("Unexpected geocoding response.")
           places = data.get("results") or []
           if not places:
               self.weather.setText(f"No forecast location found for “{city}”.")
               reply.deleteLater()
               return
           place = places[0]
           if not isinstance(place, dict):
               raise ValueError("Unexpected geocoding result.")
           self._request_forecast(
               float(place["latitude"]),
               float(place["longitude"]),
               str(place.get("name", city)),
           )
       except (KeyError, TypeError, ValueError, UnicodeError) as error:
           self.weather.setText(f"Weather response could not be read: {error}")
       finally:
           reply.deleteLater()


   def _request_forecast(self, latitude: float, longitude: float, city: str) -> None:
       url = QUrl("https://api.open-meteo.com/v1/forecast")
       query = QUrlQuery()
       query.addQueryItem("latitude", str(latitude))
       query.addQueryItem("longitude", str(longitude))
       query.addQueryItem("current", "temperature_2m,apparent_temperature,weather_code")
       query.addQueryItem("timezone", "auto")
       url.setQuery(query)
       request = QNetworkRequest(url)
       request.setTransferTimeout(10_000)
       reply = self.network_manager.get(request)
       reply.finished.connect(lambda: self._forecast_finished(reply, city))


   def _forecast_finished(self, reply: QNetworkReply, city: str) -> None:
       self.weather_action.setEnabled(True)
       if reply.error() != QNetworkReply.NetworkError.NoError:
           self.weather.setText(f"Weather unavailable: {reply.errorString()}")
           reply.deleteLater()
           return
       try:
           data = json.loads(bytes(reply.readAll()).decode("utf-8"))
           if not isinstance(data, dict) or not isinstance(data.get("current"), dict):
               raise ValueError("Unexpected forecast response.")
           current = data["current"]
           self.weather.setText(
               f"{city} · {current['temperature_2m']}°C"
               f" · feels like {current['apparent_temperature']}°C"
               f" · {self._weather_description(int(current['weather_code']))}"
           )
       except (KeyError, TypeError, ValueError, UnicodeError) as error:
           self.weather.setText(f"Weather response could not be read: {error}")
       finally:
           reply.deleteLater()


   @staticmethod
   def _weather_description(code: int) -> str:
       if code == 0:
           return "Clear"
       if code in {1, 2, 3}:
           return "Partly cloudy"
       if code in {45, 48}:
           return "Fog"
       if code in {51, 53, 55, 56, 57}:
           return "Drizzle"
       if code in {61, 63, 65, 66, 67, 80, 81, 82}:
           return "Rain"
       if code in {71, 73, 75, 77, 85, 86}:
           return "Snow"
       if code in {95, 96, 99}:
           return "Thunderstorm"
       return "Conditions unavailable"
