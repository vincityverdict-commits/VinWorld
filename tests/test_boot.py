from __future__ import annotations


import unittest
from unittest.mock import patch


from humanityos.apps.browser import address_url
from humanityos.apps.calculator import calculate
from humanityos.apps.unit_converter import convert_value
from humanityos.apps.games import merge_2048_line, move_2048_board
from humanityos.apps.tor_browser import (
   configure_tor_webengine,
   is_loopback_socks_available,
   tor_address_url,
)




class CalculatorTests(unittest.TestCase):
   def test_evaluates_only_basic_arithmetic(self):
       self.assertEqual(calculate("(2 + 3) * 4"), 20)
       self.assertEqual(calculate("-6 / 2"), -3)
       with self.assertRaises(ValueError):
           calculate("__import__('os').system('whoami')")
       with self.assertRaises(ValueError):
           calculate("(-1) ** 0.5")


   def test_rejects_large_input_and_exponent(self):
       with self.assertRaises(ValueError):
           calculate("1" * 161)
       with self.assertRaises(ValueError):
           calculate("2 ** 101")




class BrowserAddressTests(unittest.TestCase):
   def test_accepts_web_addresses_and_searches_queries(self):
       self.assertEqual(address_url("example.com").toString(), "https://example.com")
       self.assertEqual(
           address_url("cats and dogs").toString(),
           "https://www.google.com/search?q=cats+and+dogs",
       )


   def test_rejects_non_web_schemes_and_embedded_credentials(self):
       for value in ("file:///C:/Windows", "javascript://alert(1)", "https://user:pass@example.com"):
           with self.subTest(value=value), self.assertRaises(ValueError):
               address_url(value)




class UnitConverterTests(unittest.TestCase):
   def test_converts_measurements_and_temperature(self):
       self.assertAlmostEqual(convert_value(5, "Length", "Kilometers", "Meters"), 5000)
       self.assertAlmostEqual(convert_value(32, "Temperature", "Fahrenheit", "Celsius"), 0)
       self.assertAlmostEqual(convert_value(1, "Weight", "Kilograms", "Pounds"), 2.20462262, places=6)


   def test_rejects_non_finite_results(self):
       with self.assertRaises(ValueError):
           convert_value(float("nan"), "Length", "Meters", "Feet")




class GameLogicTests(unittest.TestCase):
   def test_2048_merges_each_tile_once_and_moves_in_all_directions(self):
       self.assertEqual(merge_2048_line([2, 2, 2, 2]), [4, 4, 0, 0])
       board = [
           [2, 2, 0, 0],
           [0, 0, 0, 0],
           [0, 0, 0, 0],
           [0, 0, 0, 0],
       ]
       moved, changed = move_2048_board(board, "left")
       self.assertTrue(changed)
       self.assertEqual(moved[0], [4, 0, 0, 0])
       moved, changed = move_2048_board(board, "down")
       self.assertTrue(changed)
       self.assertEqual([row[0] for row in moved], [0, 0, 0, 2])
       with self.assertRaises(ValueError):
           move_2048_board(board, "diagonal")




class TorBrowserTests(unittest.TestCase):
   def test_onion_urls_are_accepted_but_invalid_schemes_are_rejected(self):
       onion = "a" * 56 + ".onion"
       self.assertEqual(tor_address_url(onion).host(), onion)
       with self.assertRaises(ValueError):
           tor_address_url("a" * 16 + ".onion")
       for value in ("file:///C:/Windows", "javascript:alert(1)", "https://user:pass@example.com"):
           with self.subTest(value=value), self.assertRaises(ValueError):
               tor_address_url(value)


   def test_proxy_is_loopback_only_and_tor_engine_is_fail_closed(self):
       self.assertFalse(is_loopback_socks_available(0))
       with patch.dict("os.environ", {}, clear=False):
           configure_tor_webengine(9050)
           import os


           flags = os.environ["QTWEBENGINE_CHROMIUM_FLAGS"]
       self.assertIn("socks5://127.0.0.1:9050", flags)
       self.assertIn("--proxy-bypass-list=<-loopback>", flags)
       self.assertIn("--disable-webrtc", flags)




if __name__ == "__main__":
   unittest.main()
