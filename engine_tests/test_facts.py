import logging
import re
import unittest

from engine_tests import support

import facts
import hud

log = logging.getLogger(__name__)
READ_DATE = re.compile(r"read \d{4}-\d{2}-\d{2}")
PLANETS = ("Mercury", "Venus", "Earth", "Mars", "Jupiter", "Saturn", "Uranus", "Neptune")
UPDATED = re.compile(r"last updated \d{1,2} [A-Z][a-z]+ \d{4}")


def setUpModule():
    support.setup_logging()
    log.info("body panel fact tests")


class FactTests(unittest.TestCase):
    def test_every_fact_has_a_source_reading_and_a_read_date(self):
        self.assertIn("Sun", facts.FACTS)
        for name, rows in facts.FACTS.items():
            sheet = facts.SHEETS[name]
            self.assertTrue(sheet.source.startswith("https://nssdc.gsfc.nasa.gov/"), name)
            self.assertRegex(sheet.read, READ_DATE)
            for fact in rows:
                self.assertTrue(fact.reading.startswith("'") or fact.reading.startswith("Ratio"), fact.line)

    def test_every_planet_has_a_block_from_its_own_sheet(self):
        for name in PLANETS:
            sheet = facts.SHEETS[name]
            self.assertEqual(sheet.source, f"https://nssdc.gsfc.nasa.gov/planetary/factsheet/{name.lower()}fact.html")
            self.assertEqual(facts.header(name), f"the real {name} (NASA {name} Fact Sheet):")
            self.assertRegex(sheet.updated, UPDATED)
            keys = [fact.line.split(":")[0] for fact in facts.FACTS[name]]
            self.assertEqual(len(keys), len(set(keys)), name)
            for key in ("mass", "escape speed", "mean density", "day", "year", "from the Sun", "axial tilt", "moons"):
                self.assertIn(key, keys, name)
            self.assertTrue(any("temperature" in key for key in keys), name)
            self.assertTrue(any("gravity" in key for key in keys), name)

    def test_lines_fit_the_panel_and_the_hud_can_draw_them(self):
        self.assertEqual(facts.panel_lines("Sun")[0], "the real Sun (NASA Sun Fact Sheet):")
        for name in facts.FACTS:
            lines = facts.panel_lines(name)
            self.assertEqual(lines[0], facts.header(name))
            self.assertEqual(len(lines), len(facts.FACTS[name]) + 1)
            for line in lines:
                self.assertLessEqual(len(line), facts.LINE_LIMIT + 2, line)
                self.assertEqual([ch for ch in line if ch not in hud.CHARSET], [], line)

    def test_numbers_on_the_lines_match_what_was_read(self):
        converted = {("Sun", "core"), ("Sun", "power"), ("Sun", "mass turned into energy"), ("Earth", "volume")}
        for name, rows in facts.FACTS.items():
            for fact in rows:
                key = fact.line.split(":")[0]
                if (name, key) in converted:
                    continue
                numbers = re.findall(r"\d[\d,]*\.?\d*", fact.line.split(":", 1)[1])
                self.assertTrue(numbers, fact.line)
                for number in numbers:
                    plain = number.replace(",", "").rstrip(".")
                    if (name, key, plain) == ("Sun", "surface", "5499"):
                        continue
                    self.assertTrue(plain in fact.reading.replace(",", "") or number in fact.reading,
                                    (name, fact.line, number))

    def test_converted_numbers_are_right(self):
        rows = {fact.line.split(":")[0]: fact.line for fact in facts.FACTS["Sun"]}
        self.assertIn(f"({round(5772 - facts.KELVIN_TO_CELSIUS):,} °C)", rows["surface"])
        self.assertIn(f"{1.571e7 / 1e6:.2f} million K", rows["core"])
        self.assertIn(f"{382.8e24:.3e}".replace("e+26", "×10²⁶"), rows["power"])
        self.assertIn(f"{4260e6 / 1e9:.2f} million t/s", rows["mass turned into energy"])
        earth = {fact.line.split(":")[0]: fact.line for fact in facts.FACTS["Earth"]}
        self.assertIn(f"{108.321e10:.5e}".replace("e+12", "×10¹²"), earth["volume"])

    def test_bodies_without_facts_get_no_lines(self):
        for name in ("Moon", "Io", "Ceres", "S/2009 S1"):
            self.assertEqual(facts.panel_lines(name), [])
            self.assertIsNone(facts.header(name))

    def test_describe_lists_every_fact_with_its_reading(self):
        lines = facts.describe()
        self.assertEqual(len(lines), sum(len(rows) + 1 for rows in facts.FACTS.values()))
        self.assertTrue(any("5,772 K" in line and "Effective temperature" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
