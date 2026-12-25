"""Crop Consultancy v5: carry existing values into the new fields.

Idempotent: every step only fills what is still empty, so a second run changes nothing.

* Pump discharge: the old ``discharge_lpm`` (typed in LPM) becomes ``discharge`` + unit LPM.
  ``discharge_lpm`` is now calculated from those two.
* Drip filtration: words in the old free-text ``filtration`` tick the new filter checks.
  The text itself is kept (it is now "Other filtration notes").
* Prescription timing: a free-text timing that is not Morning / Evening / Mid-day moves into
  the row's remarks, so no information is lost when the field becomes a Select.
* Spray precautions: records that existed before v5 get the four v5 default ticks
  (pH, mixing sequence, clean water, same-day mixing), exactly as a new record does.
* Counters used by the dashboard cards are filled.
* Farm Agronomist role and its ERPNext read grants: from the idempotent install setup.
"""

import frappe
from frappe.query_builder.functions import IfNull

from farm_advisory.setup.install import setup

FILTER_WORDS = {
	"filter_sand": ("sand",),
	"filter_screen": ("screen",),
	"filter_disc": ("disc", "disk"),
	"filter_hydrocyclone": ("hydro", "cyclone"),
}
TIMINGS = {
	"morning": "Morning",
	"evening": "Evening",
	"mid-day": "Mid-day",
	"midday": "Mid-day",
	"noon": "Mid-day",
}
DEFAULT_PRECAUTIONS = ("prec_ph", "prec_seq", "prec_water", "prec_qty")
ALL_PRECAUTIONS = (*DEFAULT_PRECAUTIONS, "prec_ppe", "prec_phi", "prec_wind")


def execute():
	setup()
	if not frappe.db.table_exists("Crop Consultation"):
		return
	migrate_pumps()
	migrate_filters()
	migrate_timing()
	migrate_precautions()
	fill_counters()


def migrate_pumps():
	frappe.db.sql(
		"""update `tabCrop Consultation Pump`
		set discharge = discharge_lpm, discharge_unit = 'LPM'
		where ifnull(discharge, 0) = 0 and ifnull(discharge_lpm, 0) > 0"""
	)


def migrate_filters():
	for name, text in frappe.db.sql(
		"""select name, filtration from `tabCrop Consultation` where ifnull(filtration, '') != ''"""
	):
		low = text.lower()
		values = {f: 1 for f, words in FILTER_WORDS.items() if any(w in low for w in words)}
		if values:
			frappe.db.set_value("Crop Consultation", name, values, update_modified=False)


def migrate_timing():
	for name, timing, remarks in frappe.db.sql(
		"""select name, timing, remarks from `tabCrop Consultation Prescription`
		where binary ifnull(timing, '') not in ('', 'Morning', 'Evening', 'Mid-day')"""
		# binary: the column collation is case-insensitive, and "evening" must still become "Evening"
	):
		mapped = TIMINGS.get(timing.strip().lower())
		values = {"timing": mapped or ""}
		if not mapped:
			values["remarks"] = " · ".join(x for x in (remarks, f"Timing: {timing}") if x)
		frappe.db.set_value("Crop Consultation Prescription", name, values, update_modified=False)


def migrate_precautions():
	# A patch runs once per site, at the migrate that adds these columns, so every record that
	# has no precaution set at that moment was saved before v5.
	cc = frappe.qb.DocType("Crop Consultation")
	query = frappe.qb.update(cc)
	for f in DEFAULT_PRECAUTIONS:
		query = query.set(cc[f], 1)
	for f in ALL_PRECAUTIONS:
		query = query.where(IfNull(cc[f], 0) == 0)
	query.run()


def fill_counters():
	frappe.db.sql(
		"""update `tabCrop Consultation` cc
		set crop_block_count = (select count(*) from `tabCrop Consultation Block` b
			where b.parent = cc.name and b.parenttype = 'Crop Consultation')"""
	)
