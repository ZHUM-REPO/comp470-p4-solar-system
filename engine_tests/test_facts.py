import logging
import re
import unittest

from engine_tests import support

import facts
import hud

log = logging.getLogger(__name__)
READ_DATE = re.compile(r"read \d{4}-\d{2}-\d{2}")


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

    def test_lines_fit_the_panel_and_the_hud_can_draw_them(self):
        lines = facts.panel_lines("Sun")
        self.assertEqual(lines[0], "the real Sun (NASA Sun Fact Sheet):")
        self.assertEqual(len(lines), len(facts.FACTS["Sun"]) + 1)
        for line in lines:
            self.assertLessEqual(len(line), facts.LINE_LIMIT + 2, line)
            self.assertEqual([ch for ch in line if ch not in hud.CHARSET], [], line)

    def test_numbers_on_the_lines_match_what_was_read(self):
        for fact in facts.FACTS["Sun"]:
            numbers = re.findall(r"\d[\d,]*\.?\d*", fact.line.split(":", 1)[1])
            for number in numbers:
                plain = number.replace(",", "").rstrip(".")
                if fact.line.startswith("surface:") and plain == "5499":
                    continue
                if fact.line.startswith(("core:", "power:", "mass turned")):
                    continue
                self.assertTrue(plain in fact.reading.replace(",", "") or number in fact.reading, (fact.line, number))

    def test_converted_numbers_are_right(self):
        rows = {fact.line.split(":")[0]: fact.line for fact in facts.FACTS["Sun"]}
        self.assertIn(f"({round(5772 - facts.KELVIN_TO_CELSIUS):,} °C)", rows["surface"])
        self.assertIn(f"{1.571e7 / 1e6:.2f} million K", rows["core"])
        self.assertIn(f"{382.8e24:.3e}".replace("e+26", "×10²⁶"), rows["power"])
        self.assertIn(f"{4260e6 / 1e9:.2f} million t/s", rows["mass turned into energy"])

    def test_bodies_without_facts_get_no_lines(self):
        self.assertEqual(facts.panel_lines("Earth"), [])
        self.assertIsNone(facts.header("Earth"))

    def test_describe_lists_every_fact_with_its_reading(self):
        lines = facts.describe()
        self.assertEqual(len(lines), sum(len(rows) + 1 for rows in facts.FACTS.values()))
        self.assertTrue(any("5,772 K" in line and "Effective temperature" in line for line in lines))


if __name__ == "__main__":
    unittest.main()
