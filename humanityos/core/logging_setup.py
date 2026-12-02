from __future__ import annotations


import logging
from logging.handlers import RotatingFileHandler


from humanityos.core.paths import ensure_data_directory




def configure_logging() -> logging.Logger:
   logger = logging.getLogger("humanityos")
   logger.setLevel(logging.INFO)
   if not logger.handlers:
       log_directory = ensure_data_directory() / "logs"
       log_directory.mkdir(parents=True, exist_ok=True)
       handler = RotatingFileHandler(
           log_directory / "humanityos.log",
           maxBytes=1_000_000,
           backupCount=3,
           encoding="utf-8",
       )
       handler.setFormatter(
           logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
       )
       logger.addHandler(handler)
   return logger

