from __future__ import annotations


import sys


from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox


from humanityos.core.database import Database
from humanityos.core.logging_setup import configure_logging
from humanityos.ui.boot import BootScreen
from humanityos.ui.desktop import HumanityDesktop
from humanityos.ui.login import LoginDialog
from humanityos.ui.theme import register_system_fonts




def main() -> int:
   tor_browser_mode = "--tor-browser" in sys.argv
   tor_port = 9050
   tor_start_error = ""
   if tor_browser_mode:
       try:
           if "--tor-socks-port" in sys.argv:
               port_index = sys.argv.index("--tor-socks-port") + 1
               tor_port = int(sys.argv[port_index])
           if not 1 <= tor_port <= 65535:
               raise ValueError
       except (ValueError, IndexError):
           tor_start_error = "The local Tor SOCKS port must be a number from 1 to 65535."
       try:
           from humanityos.apps.tor_browser import (
               configure_tor_webengine,
               create_tor_browser_window,
           )
       except ImportError as error:
           tor_start_error = f"The Tor browser dependencies could not be loaded: {error}"
       if not tor_start_error:
           configure_tor_webengine(tor_port)
   QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
   app = QApplication([sys.argv[0]])
   app.setApplicationName("HUMANITYOS")
   app.setApplicationVersion("1.0.0")
   app.setOrganizationName("HUMANITYOS")
   register_system_fonts()
   try:
       logger = configure_logging()
       if tor_browser_mode:
           if tor_start_error:
               QMessageBox.critical(None, "Cannot start Tor Browser", tor_start_error)
               return 1
           from humanityos.apps.tor_browser import create_tor_browser_window


           logger.info("Starting isolated HUMANITYOS Tor Browser on local SOCKS port %s", tor_port)
           browser = create_tor_browser_window(tor_port)
           browser.show()
           return app.exec()
       logger.info("Starting HUMANITYOS")
       database = Database()
       boot = BootScreen()
       boot.start()
       login = LoginDialog(database)
       if login.exec() != QDialog.DialogCode.Accepted or login.profile is None:
           return 0
       desktop = HumanityDesktop(database, login.profile)
       desktop.showMaximized()
       result = app.exec()
       logger.info("HUMANITYOS exited with code %s", result)
       return result
   except (OSError, RuntimeError, ValueError) as error:
       import logging


       logging.getLogger("humanityos").exception("HUMANITYOS failed to start")
       QMessageBox.critical(None, "HUMANITYOS could not start", str(error))
       return 1




if __name__ == "__main__":
   raise SystemExit(main())
