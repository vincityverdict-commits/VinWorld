from __future__ import annotations


import os
from pathlib import Path




def data_directory() -> Path:
   root = os.environ.get("LOCALAPPDATA")
   if root:
       return Path(root) / "HUMANITYOS"
   return Path.home() / ".humanityos"




def ensure_data_directory() -> Path:
   path = data_directory()
   path.mkdir(parents=True, exist_ok=True)
   return path




def ensure_library_directory(profile_id: int) -> Path:
   if profile_id < 1:
       raise ValueError("A valid HUMANITYOS profile is required.")
   path = ensure_data_directory() / "Library" / "Profiles" / str(profile_id) / "Files"
   path.mkdir(parents=True, exist_ok=True)
   return path

