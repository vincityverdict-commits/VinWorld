from __future__ import annotations


import tempfile
import unittest
from pathlib import Path


from humanityos.apps.library import available_destination, copy_into_library




class LibraryImportTests(unittest.TestCase):
   def test_copies_files_without_overwriting_existing_library_items(self):
       with tempfile.TemporaryDirectory() as temporary_directory:
           root = Path(temporary_directory)
           source = root / "source.txt"
           source.write_text("original", encoding="utf-8")
           library = root / "library"
           library.mkdir()
           (library / "source.txt").write_text("existing", encoding="utf-8")
           imported = copy_into_library(source, library)
           self.assertEqual(imported.name, "source (2).txt")
           self.assertEqual(imported.read_text(encoding="utf-8"), "original")
           self.assertEqual(source.read_text(encoding="utf-8"), "original")
           self.assertEqual(available_destination(library, "source.txt").name, "source (3).txt")


   def test_copies_folders_and_prevents_recursive_library_imports(self):
       with tempfile.TemporaryDirectory() as temporary_directory:
           root = Path(temporary_directory)
           source = root / "Documents"
           source.mkdir()
           (source / "notes.txt").write_text("notes", encoding="utf-8")
           library = root / "library"
           library.mkdir()
           imported = copy_into_library(source, library)
           self.assertEqual((imported / "notes.txt").read_text(encoding="utf-8"), "notes")
           with self.assertRaises(ValueError):
               copy_into_library(root, root / "Library" / "Profiles" / "1" / "Files")




if __name__ == "__main__":
   unittest.main()
