"""Crop Consultancy v5 upgrade (client reference Agrismart_Crop_Consultancy_v5_Final.html).

Phase 1: schema, role and data migration. Later phases add their tests here.
"""

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from farm_advisory.patches.v1_2 import crop_consultancy_v5 as patch
from farm_advisory.tests.test_crop_consultation import CC, _consultation
from farm_advisory.tests.test_integration import _customer
from farm_advisory.utils import measure

# The tests use made-up private file paths. Frappe's attach hook would try to attach each one,
# fail (no file on disk) and write an Error Log row that outlives the test's rollback.
_ATTACH_HOOK = None


def setUpModule():
	global _ATTACH_HOOK
	from unittest.mock import patch

	_ATTACH_HOOK = patch("frappe.core.doctype.file.utils.attach_files_to_document")
	_ATTACH_HOOK.start()


def tearDownModule():
	if _ATTACH_HOOK:
		_ATTACH_HOOK.stop()


AGRONOMIST_USER = "fa-agronomist@example.com"
V5_TABS = [
	"Visit & Farmer",
	"Farm & Crops",
	"Water & Assets",
	"Soil & Water Tests",
	"Diagnosis & Photos",
	"Prescription",
	"Spray Schedule",
	"Satellite & Tools",
]


def _user(email, *roles):
	if not frappe.db.exists("User", email):
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": r} for r in roles],
			}
		).insert(ignore_permissions=True)
	return email


class TestFlowUnits(UnitTestCase):
	def test_discharge_to_lpm(self):
		self.assertAlmostEqual(measure.to_lpm(3.5, "LPS"), 210)
		self.assertAlmostEqual(measure.to_lpm(150, "LPM"), 150)
		self.assertAlmostEqual(measure.to_lpm(600, "LPH"), 10)
		self.assertAlmostEqual(measure.to_lpm(40, None), 40)  # old rows had no unit: LPM
		self.assertEqual(measure.to_lpm(None, "LPS"), 0)


class TestDefaultLanguage(IntegrationTestCase):
	def test_english_is_the_default_language(self):
		from farm_advisory.utils.i18n import lang_key

		for dt in ("Crop Consultation", "Spray Schedule"):
			self.assertEqual(frappe.get_meta(dt).get_field("report_language").default, "English")
		self.assertEqual(
			frappe.get_meta("Farm Advisory Settings").get_field("default_report_language").default, "English"
		)
		self.assertEqual(frappe.new_doc("Crop Consultation").report_language, "English")
		self.assertEqual(lang_key(None), "en")
		self.assertEqual(lang_key("English + Marathi"), "both")


class TestV5Schema(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def test_tabs_follow_the_v5_workflow(self):
		meta = frappe.get_meta(CC)
		self.assertEqual([f.label for f in meta.fields if f.fieldtype == "Tab Break"], V5_TABS)

	def test_existing_fields_are_kept(self):
		meta = frappe.get_meta(CC)
		for f in (
			"water_ph",
			"water_ec",
			"water_tds",
			"water_bicarbonate",
			"water_chloride",
			"water_sodium",
			"filtration",
			"soil_n",
			"soil_ph",
			"satyukt_farm_id",
			"ndvi_readings",
			"spray_decision",
			"irr_block_no",
			"irr_status",
			"agronomist",
			"reference_id",
			"status",
			"next_visit",
		):
			self.assertTrue(meta.has_field(f), f)
		self.assertTrue(frappe.get_meta("Crop Consultation Pump").has_field("discharge_lpm"))
		self.assertTrue(frappe.get_meta("Crop Consultation Photo").has_field("image"))

	def test_new_record_gets_the_v5_precaution_defaults(self):
		doc = _consultation(self.customer).insert()
		self.assertEqual([doc.get(f) for f in patch.ALL_PRECAUTIONS], [1, 1, 1, 1, 0, 0, 0])

	def test_pump_discharge_units_and_counters(self):
		doc = _consultation(
			self.customer,
			pumps=[
				{"pump_hp": "7.5 HP", "discharge": 3.5, "discharge_unit": "LPS"},
				{"pump_hp": "5 HP", "discharge": 600, "discharge_unit": "LPH"},
			],
		).insert()
		self.assertEqual([round(p.discharge_lpm, 6) for p in doc.pumps], [210, 10])
		self.assertEqual(doc.crop_block_count, 2)
		self.assertFalse(doc.meta.has_field("spray_plan"))  # sprays are planned in Spray Schedule

	def test_timing_only_takes_the_v5_choices(self):
		doc = _consultation(self.customer)
		doc.prescription_items[0].timing = "after rain"
		self.assertRaises(frappe.ValidationError, doc.insert)
		doc.prescription_items[0].timing = "Evening"
		doc.insert()
		self.assertEqual(doc.prescription_items[0].timing, "Evening")

	def test_photo_rows_take_video_and_case_link(self):
		doc = _consultation(
			self.customer,
			photos=[
				{
					"media_type": "Video",
					"video": "/private/files/leaf.webm",
					"case_no": 1,
					"plant_part": "Leaf",
				}
			],
		).insert()
		row = doc.photos[0]
		self.assertEqual((row.media_type, row.case_no, row.include_in_print), ("Video", 1, 1))


class TestFarmAgronomistRole(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()
		_user(AGRONOMIST_USER, "Farm Agronomist")

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_role_reaches_what_a_consultation_links_to(self):
		frappe.set_user(AGRONOMIST_USER)
		for doctype, right in (
			(CC, "read"),
			(CC, "write"),
			(CC, "create"),
			(CC, "print"),
			("Farm Crop", "read"),
			("Farm Village", "read"),
			("Spray Product", "read"),
			("Farm Advisory Settings", "read"),
			("Customer", "read"),
			("Address", "read"),
			("Branch", "read"),
			("Spray Schedule", "create"),
		):
			self.assertTrue(frappe.has_permission(doctype, right), f"{doctype} {right}")
		for doctype, right in (
			(CC, "delete"),
			("Farm Crop", "create"),
			("Farm Crop", "write"),
			("Customer", "write"),
			("Customer", "create"),
			("Basal Dose Recommendation", "read"),
		):
			self.assertFalse(frappe.has_permission(doctype, right), f"{doctype} {right}")

	def test_agronomist_sees_the_app(self):
		from farm_advisory.utils.permissions import has_app_permission

		frappe.set_user(AGRONOMIST_USER)
		self.assertTrue(has_app_permission())


class TestV5DataPatch(IntegrationTestCase):
	"""The patch is run on records that look like they were saved before v5."""

	def setUp(self):
		frappe.set_user("Administrator")
		doc = _consultation(
			_customer(),
			filtration="Sand + disc filter",
			pumps=[{"pump_hp": "5 HP"}],
		)
		doc.prescription_items[0].timing = "Morning"
		doc.append(
			"prescription_items", {"product": "Calcium nitrate", "timing": "Evening", "remarks": "Drip"}
		)
		doc.append("prescription_items", {"product": "Neem based bio-input"})
		doc.insert()
		self.name = doc.name
		# make the rows look pre-v5: free-text timing, discharge typed only in LPM, no precautions
		frappe.db.set_value(
			"Crop Consultation Pump", doc.pumps[0].name, {"discharge": 0, "discharge_lpm": 150}
		)
		rows = doc.prescription_items
		frappe.db.set_value("Crop Consultation Prescription", rows[1].name, "timing", "evening")
		frappe.db.set_value("Crop Consultation Prescription", rows[2].name, "timing", "after rain")
		frappe.db.set_value(CC, doc.name, {f: 0 for f in patch.ALL_PRECAUTIONS})

	def _run(self):
		# not patch.execute(): its install setup commits, which would keep test records
		patch.migrate_pumps()
		patch.migrate_filters()
		patch.migrate_timing()
		patch.migrate_precautions()
		patch.fill_counters()

	def _state(self):
		doc = frappe.get_doc(CC, self.name)
		return {
			"pump": [(p.discharge, p.discharge_unit, p.discharge_lpm) for p in doc.pumps],
			"filters": [
				doc.filter_sand,
				doc.filter_screen,
				doc.filter_disc,
				doc.filter_hydrocyclone,
				doc.filtration,
			],
			"timing": [(p.timing or "", p.remarks or "") for p in doc.prescription_items],
			"prec": [doc.get(f) for f in patch.ALL_PRECAUTIONS],
			"counters": doc.crop_block_count,
		}

	def test_old_values_are_carried_over_and_a_rerun_changes_nothing(self):
		self._run()
		first = self._state()
		self.assertEqual(first["pump"], [(150, "LPM", 150)])
		self.assertEqual(first["filters"], [1, 0, 1, 0, "Sand + disc filter"])  # text kept
		self.assertEqual(
			first["timing"],
			[("Morning", ""), ("Evening", "Drip"), ("", "Timing: after rain")],  # nothing lost
		)
		self.assertEqual(first["prec"], [1, 1, 1, 1, 0, 0, 0])
		self.assertEqual(first["counters"], 2)
		self._run()
		self.assertEqual(self._state(), first)

	def test_precautions_someone_set_are_not_overwritten(self):
		frappe.db.set_value(CC, self.name, "prec_ppe", 1)
		self._run()
		self.assertEqual(self._state()["prec"], [0, 0, 0, 0, 1, 0, 0])


# =========================================================================== #
# Phase 2: engine
# =========================================================================== #
from farm_advisory import api
from farm_advisory.utils import consultation_calc as cc
from farm_advisory.utils import test_ranges as tr

# the v5 "Load demo data" record; expected results are v5's own (scratchpad parity check)
V5_SOIL = {
	"soil_t_ph": 8.2,
	"soil_t_ec": 0.6,
	"soil_t_oc": 0.42,
	"soil_t_n": 250,
	"soil_t_p": 18,
	"soil_t_k": 320,
	"soil_t_zn": 0.5,
	"soil_t_fe": 3.8,
	"soil_t_caco3": 12,
}
V5_WATER = {
	"water_ph": 7.9,
	"water_ec": 1.1,
	"water_tds": 700,
	"water_sar": 2.4,
	"water_rsc": 1.8,
	"water_bicarbonate": 320,
	"water_iron": 0.4,
	"water_hardness": 260,
}


class _Doc(dict):
	def get(self, k, d=None):
		return dict.get(self, k, d)


def _ref(group, key):
	return next(r for r in (tr.SOIL if group == "soil" else tr.WATER) if r["k"] == key)


class TestTestRanges(UnitTestCase):
	def tone(self, group, key, v):
		ev = tr.rate(_ref(group, key), v)
		return ev and (ev["en"], ev["tone"])

	def test_band_edges_follow_value_below_upper(self):
		for group, key, v, want in (
			("soil", "ph", 5.99, ("Low – acidic", "warn")),
			("soil", "ph", 6.0, ("Normal", "ok")),
			("soil", "ph", 8.0, ("Normal", "ok")),
			("soil", "ph", 8.01, ("High – moderately alkaline", "warn")),
			("soil", "ph", 8.51, ("Very high – strongly alkaline", "bad")),
			("soil", "ec", 1.0, ("Moderate – germination affected", "warn")),
			("soil", "ec", 2.0, ("High – sensitive crops affected", "bad")),
			("soil", "oc", 0.5, ("Moderate", "warn")),
			("soil", "oc", 0.75, ("High (good)", "ok")),
			("soil", "zn", 0.6, ("Sufficient", "ok")),
			("water", "ec", 4.0, ("Marginally saline", "warn")),
			("water", "ec", 4.01, ("Saline", "bad")),
			("water", "tds", 2560, ("Marginal", "warn")),
			("water", "hco3", 500, ("Slight to moderate restriction", "warn")),
			("water", "hco3", 501, ("Severe restriction", "bad")),
			("water", "hard", 75, ("Moderate", "ok")),
			("water", "hard", 150, ("Hard – scaling risk", "warn")),
			("water", "fe", 1.51, ("Severe clogging risk", "bad")),
		):
			self.assertEqual(self.tone(group, key, v), want, f"{group} {key} {v}")

	def test_not_tested_and_negative_rsc(self):
		self.assertIsNone(tr.rate(_ref("soil", "ph"), None))
		self.assertIsNone(tr.value(_Doc(soil_t_ph=0), "soil_t_ph"))  # blank Float
		self.assertEqual(tr.value(_Doc(water_rsc=-1.2), "water_rsc"), -1.2)
		self.assertEqual(self.tone("water", "rsc", -1.2), ("Good", "ok"))

	def test_v5_demo_record(self):
		doc = _Doc(**V5_SOIL, **V5_WATER)
		self.assertEqual(tr.counts(doc), {"ok": 7, "warn": 5, "bad": 5})
		self.assertEqual(
			[en.split(":")[0] for en, _ in tr.advice(doc)],
			[
				"Alkaline / calcareous soil",
				"Bicarbonate / RSC elevated",
				"Iron / hardness",
				"Low organic carbon",
				"N is low",
			],
		)
		self.assertTrue(all(mr for _, mr in tr.advice(doc)))  # every line has Marathi

	def test_html_is_escaped_and_bilingual(self):
		doc = _Doc(**V5_SOIL)
		html = tr.table_html(doc, "soil", "mr")
		self.assertIn("मातीचा pH", html)
		self.assertIn("fa-cc-chip bad", html)
		self.assertIn("ICAR", html)
		self.assertIn("No values entered", tr.summary_html(_Doc(), "en"))


class TestBlockV5(UnitTestCase):
	def _block(self, **kw):
		b = frappe._dict(
			{
				"area": 3,
				"area_unit": "Acre",
				"row_spacing": 4.5,
				"plant_spacing": 2,
				"spacing_unit": "Metre",
				**kw,
			}
		)
		cc.block_calc(b, "2026-11-10")
		return b

	def test_plants_per_acre_and_exact_total(self):
		b = self._block()
		self.assertEqual(b.plants_per_acre, 450)  # 4046.856 / 9 = 449.65
		self.assertEqual(b.plant_count, 1349)  # D3: exact, not 450 × 3 = 1350
		self.assertEqual(
			self._block(row_spacing=12, plant_spacing=9, spacing_unit="Feet").plants_per_acre, 403
		)
		self.assertEqual(self._block(row_spacing=0).plants_per_acre, 0)

	def test_plant_age_entered_directly(self):
		b = self._block(
			age_mode="Enter directly", age_value=5, age_unit="Years", plantation_date="2026-01-01"
		)
		self.assertEqual(b.plant_age, "5 Years")  # the planting date is ignored
		self.assertEqual(
			self._block(age_mode="Enter directly", age_value=18, age_unit="Months").plant_age, "18 Months"
		)
		self.assertEqual(self._block(age_mode="Enter directly").plant_age, "")
		self.assertIn("days", self._block(plantation_date="2026-01-01").plant_age)

	def test_future_planting_is_planned(self):
		b = self._block(plantation_date="2026-12-25")  # visit 10-11-2026
		self.assertEqual(b.crop_stage, cc.PLANNED)
		self.assertEqual(b.plant_age, "Not planted yet – planting in 45 days (on 25-12-2026)")
		self.assertEqual(b.plant_count, 1349)  # planned plants still counted for the nursery order
		self.assertEqual(
			self._block(plantation_date="2026-11-11").plant_age,
			"Not planted yet – planting in 1 day (on 11-11-2026)",
		)
		# a typed stage is kept; no date yet
		b = self._block(crop_stage=cc.PLANNED, age_mode="Enter directly", age_value=2, age_unit="Years")
		self.assertEqual((b.age_mode, b.plant_age), ("From planting date", "Not planted yet"))
		# a planted crop is unchanged
		b = self._block(crop_stage="Flowering", plantation_date="2026-01-01")
		self.assertEqual(b.crop_stage, "Flowering")
		self.assertNotIn("Not planted", b.plant_age)


PHOTO = "/private/files/leaf.jpg"
VIDEO = "/private/files/leaf.webm"


class TestConsultationV5Engine(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def test_planned_block_saves_and_rejects_past_date(self):
		block = {
			"crop": "Pomegranate",
			"plantation_date": "2027-01-15",
			"area": 1,
			"area_unit": "Acre",
			"row_spacing": 12,
			"plant_spacing": 9,
			"spacing_unit": "Feet",
		}
		doc = _consultation(self.customer, crop_blocks=[block]).insert()
		b = doc.crop_blocks[0]
		self.assertEqual(b.crop_stage, cc.PLANNED)
		self.assertIn("planting in 66 days", b.plant_age)
		self.assertEqual(b.plant_count, 403)
		bad = _consultation(
			self.customer, crop_blocks=[dict(block, crop_stage=cc.PLANNED, plantation_date="2026-11-01")]
		)
		with self.assertRaisesRegex(frappe.ValidationError, "not after the visit date"):
			bad.insert()

	def test_save_rates_tests_and_counts_evidence(self):
		doc = _consultation(
			self.customer,
			**V5_SOIL,
			**V5_WATER,
			photos=[
				{"media_type": "Photo", "image": PHOTO, "case_no": 1},
				{"media_type": "Video", "video": VIDEO, "case_no": 1},
				{"media_type": "Photo", "image": PHOTO},
			],
		).insert()
		self.assertEqual((doc.tests_normal, doc.tests_watch, doc.tests_action), (7, 5, 5))
		self.assertEqual(doc.problems[0].evidence_count, 2)
		self.assertTrue(all(m.captured_on for m in doc.photos))
		self.assertEqual(doc.crop_blocks[0].plants_per_acre, 403)
		card = next(c for c in cc.advisory_cards(doc, "en") if "test findings" in c["title"])
		self.assertEqual(card["level"], "bad")

	def test_preview_shows_test_panels(self):
		doc = _consultation(self.customer, **V5_SOIL)
		out = api.preview_crop_consultation(
			frappe.as_json({**doc.as_dict(convert_dates_to_str=True), "__islocal": 1})
		)
		self.assertEqual(out["parent"]["tests_action"], 5)
		for panel in ("soil_test_html", "water_test_html", "test_summary", "rx_tests_html", "obs_checklist"):
			self.assertIn(panel, out["panels"])
		self.assertIn("fa-cc-chip bad", out["panels"]["soil_test_html"])
		self.assertIn("Low organic carbon", out["panels"]["test_summary"])
		row = next(iter(out["crop_blocks"].values()), None)
		if row:  # rows have names only once saved
			self.assertIn("plants_per_acre", row)

	def test_media_rows_are_checked(self):
		for photos, msg in (
			([{"media_type": "Photo"}], "attach the photo"),
			([{"media_type": "Video"}], "attach the video"),
			([{"media_type": "Photo", "image": PHOTO, "video": VIDEO}], "cannot also hold a video"),
			([{"media_type": "Video", "video": PHOTO}], "is not a video"),
			([{"media_type": "Photo", "image": VIDEO}], "is not a photo"),
			([{"media_type": "Photo", "image": PHOTO, "case_no": 3}], "does not exist"),
		):
			with self.assertRaisesRegex(frappe.ValidationError, msg):
				_consultation(self.customer, photos=photos).insert()

	def test_only_private_files_are_accepted(self):
		for kw in (
			{"photos": [{"media_type": "Photo", "image": "/files/leaf.jpg"}]},
			{"photos": [{"media_type": "Video", "video": "https://example.com/v.mp4"}]},
			{"seven_twelve": "/files/7-12.pdf"},
		):
			with self.assertRaisesRegex(frappe.ValidationError, "private"):
				_consultation(self.customer, **kw).insert()
		_consultation(self.customer, seven_twelve="/private/files/7-12.pdf").insert()

	def test_lab_value_ranges(self):
		for kw in ({"soil_t_ph": 15}, {"water_ph": 14.5}, {"soil_t_oc": 120}):
			self.assertRaises(frappe.ValidationError, _consultation(self.customer, **kw).insert)
		_consultation(self.customer, water_rsc=-1.5).insert()  # RSC may be negative


# =========================================================================== #
# Phase 3: prescription workflow
# =========================================================================== #
from farm_advisory.agrismart_crop_consultancy.doctype.crop_consultation import (
	crop_consultation as cc_module,
)
from farm_advisory.utils import consultation_workflow as wf

ADVISOR_USER = "fa-advisor@example.com"


def _ready(customer, **kw):
	"""A consultation that passes the approval gate (a soil test is the evidence)."""
	return _consultation(customer, soil_t_ph=7.4, **kw)


class TestPrescriptionWorkflow(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()
		_user(AGRONOMIST_USER, "Farm Agronomist")
		_user(ADVISOR_USER, "Farm Advisor")

	def tearDown(self):
		frappe.set_user("Administrator")

	def _as(self, user, fn, *a):
		frappe.set_user(user)
		try:
			return fn(*a)
		finally:
			frappe.set_user("Administrator")

	def test_status_cannot_be_typed_or_imported(self):
		self.assertRaisesRegex(
			frappe.ValidationError, "only through", _ready(self.customer, status="Agronomist Approved").insert
		)
		doc = _ready(self.customer, approved_by="Administrator", approved_on="2026-11-10 10:00:00").insert()
		self.assertFalse(doc.approved_by or doc.approved_on)  # never taken from a request
		doc.status = "Issued to Farmer"
		self.assertRaisesRegex(frappe.ValidationError, "only through", doc.save)

	def test_advisor_cannot_approve_but_agronomist_can(self):
		doc = self._as(ADVISOR_USER, lambda: _ready(self.customer).insert())
		self.assertRaises(
			frappe.PermissionError, self._as, ADVISOR_USER, frappe.get_doc(CC, doc.name).approve_prescription
		)
		self._as(AGRONOMIST_USER, frappe.get_doc(CC, doc.name).approve_prescription)
		doc.reload()
		self.assertEqual((doc.status, doc.approved_by), ("Agronomist Approved", AGRONOMIST_USER))
		self.assertTrue(doc.approved_on)
		self.assertEqual(doc.agronomist, frappe.utils.get_fullname(AGRONOMIST_USER))
		comments = frappe.get_all(
			"Comment", {"reference_name": doc.name, "comment_type": "Info"}, pluck="content"
		)
		self.assertTrue(any("approved by" in c for c in comments))

	def test_self_approval_is_allowed_and_recorded(self):
		doc = self._as(AGRONOMIST_USER, lambda: _ready(self.customer).insert())
		self._as(AGRONOMIST_USER, frappe.get_doc(CC, doc.name).approve_prescription)
		doc.reload()
		self.assertEqual((doc.owner, doc.approved_by), (AGRONOMIST_USER, AGRONOMIST_USER))

	def test_approval_gate_lists_what_is_missing(self):
		doc = _consultation(
			self.customer, mobile_no="", prescription_items=[]
		).insert()  # no test, no linked photo
		gaps = [en for en, _mr in wf.approval_gaps(doc)]
		self.assertEqual(len(gaps), 3)
		self.assertTrue(gaps[0].startswith("Farmer"))
		self.assertTrue(gaps[1].startswith("Evidence"))
		self.assertTrue(gaps[2].startswith("At least one product"))
		self.assertRaisesRegex(frappe.ValidationError, "Complete these", doc.approve_prescription)
		self.assertEqual(frappe.db.get_value(CC, doc.name, "status"), "Draft")
		# a linked photo is evidence too; a note is enough instead of a product
		doc = _consultation(
			self.customer,
			prescription_items=[],
			agronomic_notes="Stabilise irrigation; no spray needed.",
			photos=[{"media_type": "Photo", "image": PHOTO, "case_no": 1}],
		).insert()
		self.assertEqual(doc.get_approval_gaps(), [])
		doc.approve_prescription()

	def test_issue_and_revert(self):
		doc = _ready(self.customer).insert()
		self.assertRaisesRegex(frappe.ValidationError, "approved prescription", doc.issue_prescription)
		doc.approve_prescription()
		doc.issue_prescription()
		doc.reload()
		self.assertEqual(doc.status, "Issued to Farmer")
		self.assertTrue(doc.issued_by and doc.issued_on)
		self.assertRaisesRegex(frappe.ValidationError, "reason", doc.revert_to_draft, "  ")
		self.assertRaises(
			frappe.PermissionError, self._as, ADVISOR_USER, frappe.get_doc(CC, doc.name).revert_to_draft, "x"
		)
		doc.revert_to_draft("Farmer reported new symptoms")
		doc.reload()
		self.assertEqual(doc.status, "Draft")
		self.assertFalse(doc.approved_by or doc.approved_on or doc.issued_by or doc.issued_on)
		comments = frappe.get_all(
			"Comment", {"reference_name": doc.name, "comment_type": "Info"}, pluck="content"
		)
		self.assertTrue(any("new symptoms" in c for c in comments))
		doc.prescription_items[0].dose = 2  # editable again
		doc.save()

	def test_approved_record_is_locked_except_open_fields(self):
		doc = _ready(self.customer).insert()
		doc.approve_prescription()
		for change in (
			lambda d: setattr(d.prescription_items[0], "dose", 5),
			lambda d: d.append("problems", {"problem_type": "Weed"}),
			lambda d: setattr(d, "soil_t_ph", 8.4),
		):
			d = frappe.get_doc(CC, doc.name)
			change(d)
			self.assertRaisesRegex(frappe.ValidationError, "locked", d.save)
		d = frappe.get_doc(CC, doc.name)
		d.next_visit = "2026-11-20"
		d.append("followups", {"followup_date": "2026-11-13", "action_done": "Yes", "result": "Improved"})
		d.save()  # all open after approval
		self.assertEqual(d.status, "Agronomist Approved")

	def test_approved_photo_without_capture_time_still_saves(self):
		# a visit saved before v5 has photo rows with no capture time
		doc = _ready(self.customer, photos=[{"media_type": "Photo", "image": PHOTO, "case_no": 1}]).insert()
		doc.approve_prescription()
		frappe.db.set_value("Crop Consultation Photo", doc.photos[0].name, "captured_on", None)
		d = frappe.get_doc(CC, doc.name)
		d.append("followups", {"followup_date": "2026-11-13", "action_done": "Yes", "result": "Improved"})
		d.save()  # the save must not fill the time in and trip the lock
		self.assertIsNone(frappe.db.get_value("Crop Consultation Photo", doc.photos[0].name, "captured_on"))
		# the review patch gives such rows their upload time
		from farm_advisory.patches.v1_2 import review_fixes

		review_fixes.execute()
		self.assertTrue(frappe.db.get_value("Crop Consultation Photo", doc.photos[0].name, "captured_on"))

	def test_actions_read_status_from_the_database(self):
		doc = _ready(self.customer).insert()
		d = frappe.get_doc(CC, doc.name)
		d.status = "Agronomist Approved"  # as if sent in the request body
		d.approved_by = ADVISOR_USER
		self.assertRaisesRegex(frappe.ValidationError, "approved prescription", d.issue_prescription)
		self.assertEqual(frappe.db.get_value(CC, doc.name, "status"), "Draft")
		d = frappe.get_doc(CC, doc.name)
		d.status = "Issued to Farmer"
		self.assertRaisesRegex(frappe.ValidationError, "already a Draft", d.revert_to_draft, "x")
		d = frappe.get_doc(CC, doc.name)
		d.approved_by = ADVISOR_USER
		self._as(AGRONOMIST_USER, d.approve_prescription)
		self.assertEqual(frappe.db.get_value(CC, doc.name, "approved_by"), AGRONOMIST_USER)
		d = frappe.get_doc(CC, doc.name)
		d.status = "Draft"  # a stale form must not be able to approve twice
		self.assertRaisesRegex(frappe.ValidationError, "Only a Draft", d.approve_prescription)

	def test_duplicate_of_an_approved_visit_is_a_draft(self):
		doc = _ready(self.customer).insert()
		doc.approve_prescription()
		doc.issue_prescription()
		# as the desk Duplicate does (it honours no_copy)
		copy = frappe.copy_doc(frappe.get_doc(CC, doc.name), ignore_no_copy=False).insert()
		self.assertEqual(copy.status, "Draft")
		self.assertFalse(copy.approved_by or copy.approved_on or copy.issued_by or copy.issued_on)

	def test_spray_plan_table_is_removed(self):
		self.assertFalse(frappe.db.exists("DocType", "Crop Consultation Spray Plan"))
		self.assertFalse(frappe.db.table_exists("Crop Consultation Spray Plan"))

	def test_detailed_spray_schedule_is_prefilled_for_a_block(self):
		doc = _ready(self.customer, branch=None).insert()
		frappe.flags.args = frappe._dict(block_no=2)
		try:
			ss = cc_module.make_spray_schedule(doc.name)
		finally:
			frappe.flags.args = None
		self.assertEqual(ss.doctype, "Spray Schedule")
		self.assertTrue(ss.is_new())
		self.assertEqual(
			(ss.customer, ss.crop, ss.area, ss.area_unit, ss.crop_consultation),
			(self.customer, "Mango", 40, "Guntha", doc.name),
		)
		ss.insert()
		self.assertEqual(ss.farmer_name, "Ramesh Patil")
		self.assertEqual(frappe.db.get_value("Spray Schedule", ss.name, "crop_consultation"), doc.name)

	def test_schedule_spray_carries_products_found_in_the_master(self):
		for name, category in (("FA Test Boron", "Fungicides"), ("FA Test Neem", "Biopesticides")):
			if not frappe.db.exists("Spray Product", name):
				frappe.get_doc({"doctype": "Spray Product", "product_name": name, "category": category,
					"default_dose_unit": "ml / L", "is_active": 1}).insert()  # fmt: skip
		doc = _ready(
			self.customer,
			next_visit="2026-11-17",
			prescription_items=[
				{
					"product": "FA Test Boron",
					"dose": 1.5,
					"dose_unit": "gm",
					"per": "1 L water",
					"method": "Spray",
				},
				{"product": "fa test neem", "dose": 200, "dose_unit": "ml", "per": "acre", "method": "Spray"},
				{"product": "Unknown tonic", "dose": 2, "dose_unit": "ml", "per": "1 L", "method": "Spray"},
			],
		).insert()
		frappe.flags.args = frappe._dict(block_no=1)
		frappe.local.message_log = []
		try:
			ss = cc_module.make_spray_schedule(doc.name)
		finally:
			frappe.flags.args = None
		self.assertEqual([(s.spray_no, str(s.spray_date)) for s in ss.sprays], [(1, "2026-11-17")])
		got = [(p.product, p.category, p.dose, p.dose_unit) for p in ss.products]
		self.assertEqual(
			got,
			[
				("FA Test Boron", "Fungicides", 1.5, "gm / L"),  # per litre: dose carried
				("FA Test Neem", "Biopesticides", None, "ml / L"),  # per acre: dose set in Spray Schedule
			],
		)
		self.assertIn("Unknown tonic", str(frappe.local.message_log))  # told what to pick by hand
		ss.insert()  # a valid Spray Schedule
		self.assertEqual(len(ss.products), 2)

	def test_spray_schedules_of_the_farmer_are_listed(self):
		doc = _ready(self.customer).insert()
		frappe.flags.args = frappe._dict(block_no=1)
		try:
			ss = cc_module.make_spray_schedule(doc.name)
		finally:
			frappe.flags.args = None
		ss.append("sprays", {"spray_date": "2099-01-05"})
		ss.insert()
		other = frappe.copy_doc(ss)
		other.crop_consultation = None
		other.insert()
		res = api.get_consultation_spray_schedules(doc.name)
		self.assertTrue(res["allowed"] and res["can_create"])
		mine = {r.name: r for r in res["rows"]}
		self.assertTrue({ss.name, other.name} <= set(mine))
		self.assertEqual(mine[ss.name].crop_consultation, doc.name)
		self.assertEqual(str(mine[ss.name].next_spray), "2099-01-05")
		from farm_advisory.utils import consultation_outputs as outputs

		self.assertEqual(
			[r["name"] for r in outputs.linked_spray_rows(doc, "en")], [ss.name]
		)  # print: this visit only
		frappe.set_user(ADVISOR_USER)
		try:
			self.assertTrue(api.get_consultation_spray_schedules(doc.name)["allowed"])
		finally:
			frappe.set_user("Administrator")


# --------------------------------------------------------------------------- #
# Phase 4: data behind the form's test-entry table and result chips
# --------------------------------------------------------------------------- #
class TestV5FormData(IntegrationTestCase):
	def test_reference_lists_every_test_row_in_each_language(self):
		en, mr, both = tr.reference("en"), tr.reference("mr"), tr.reference("both")
		self.assertEqual(len(en), len(tr.SOIL) + len(tr.WATER))
		self.assertEqual({r["field"] for r in en}, {r["field"] for r in tr.SOIL + tr.WATER})
		ph = next(r for r in en if r["field"] == "soil_t_ph")
		self.assertEqual(ph["group"], "soil")
		self.assertIn("6.0–8.0 normal", ph["normal"])
		self.assertIn("मातीचा pH", next(r for r in mr if r["field"] == "soil_t_ph")["label"])
		self.assertIn(" / ", next(r for r in both if r["field"] == "soil_t_ph")["label"])

	def test_results_give_a_chip_only_for_entered_values(self):
		doc = _Doc(soil_t_ph=8.2, soil_t_oc=0.42, water_rsc=-1.5, soil_t_zn=0)
		res = tr.results(doc, "en")
		self.assertEqual(res["soil_t_ph"], {"label": "High – moderately alkaline", "tone": "warn"})
		self.assertEqual(res["soil_t_oc"]["tone"], "bad")
		self.assertIn("water_rsc", res)  # a negative RSC is a real reading
		self.assertNotIn("soil_t_zn", res)  # 0 = not tested
		self.assertEqual(tr.results(doc, "mr")["soil_t_ph"]["label"], "जास्त – मध्यम आम्लारी")

	def test_get_test_reference_needs_read_permission(self):
		from farm_advisory.api import get_test_reference

		_user("fa-noaccess@example.com")
		_user(AGRONOMIST_USER, "Farm Agronomist")
		frappe.set_user("fa-noaccess@example.com")
		try:
			self.assertRaises(frappe.PermissionError, get_test_reference, "en")
			frappe.set_user(AGRONOMIST_USER)
			self.assertTrue(get_test_reference("xx"))  # unknown language falls back to both
		finally:
			frappe.set_user("Administrator")


# --------------------------------------------------------------------------- #
# Phase 5: prints, WhatsApp text, reports, dashboard, demo data
# --------------------------------------------------------------------------- #
import json
from unittest.mock import patch as mock_patch

from farm_advisory.utils import consultation_outputs as outputs
from farm_advisory.utils import report as report_ctx
from farm_advisory.utils import share

V5_TESTS = dict(
	soil_t_ph=8.2, soil_t_ec=0.6, soil_t_oc=0.42, soil_t_n=250, soil_t_p=18, soil_t_k=320, soil_t_zn=0.5,
	soil_t_fe=3.8, soil_t_caco3=12, water_ph=7.9, water_ec=1.1, water_tds=700, water_sar=2.4, water_rsc=1.8,
	water_bicarbonate=320, water_iron=0.4, water_hardness=260,
)  # fmt: skip


class TestV5Outputs(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def doc(self, **kw):
		return _consultation(self.customer, **{**V5_TESTS, **kw}).insert()

	def test_precautions_follow_ticks_and_order(self):
		d = self.doc(prec_ph=0, prec_ppe=1, report_language="English")
		lines = outputs.precautions(d, "en")
		self.assertEqual(len(lines), 4)  # seq, water, qty + ppe
		self.assertTrue(lines[0].startswith("Follow the correct mixing sequence"))
		self.assertTrue(lines[-1].startswith("Wear protective clothing"))
		self.assertTrue(outputs.precautions(d, "mr")[-1].startswith("संरक्षक कपडे"))

	def test_findings(self):
		d = self.doc()
		self.assertEqual(len(outputs.test_findings(d, "en")), 17)
		flagged = outputs.test_findings(d, "en", only_flagged=True)
		self.assertEqual(len(flagged), 10)  # 5 watch + 5 action
		self.assertNotIn("ok", {x["tone"] for x in flagged})

	def test_prescription_whatsapp_has_v5_lines(self):
		d = self.doc(report_language="English")
		text = share.consultation_whatsapp_text(d)
		self.assertIn(f"Farm ID: {d.name}", text)
		self.assertIn("Spacing: 12 × 9 Feet · 403 plants/acre · total 403", text)
		self.assertIn("Plant age:", text)
		self.assertIn("*Test findings:*", text)
		self.assertIn("• Soil Organic carbon 0.42: Low (deficit)", text)
		self.assertNotIn(
			"Soil EC", text.split("*Test findings:*")[1].split("*Action")[0]
		)  # normal values left out
		self.assertIn("*Spray precautions:*\n• Adjust spray-water pH", text)

	def test_main_print_has_tests_precautions_spray_and_signoff(self):
		d = _consultation(self.customer, **{**V5_TESTS, "report_language": "English"}).insert()
		d.approve_prescription()
		html = frappe.get_print(CC, d.name, "Crop Consultation Report")
		for text in ("Soil &amp; water test findings", "Low (deficit)", "Spray precautions", "Adjust spray-water pH",
				"Plants / acre", "Approved by", d.name):  # fmt: skip
			self.assertIn(text, html)
		self.assertNotIn("DRAFT", html)

	def test_photo_sheet_embeds_only_this_records_ticked_photos(self):
		d = self.doc(
			report_language="English",
			photos=[
				{
					"media_type": "Photo",
					"image": "/private/files/p5-own.png",
					"plant_part": "Leaf",
					"case_no": 1,
				},
				{"media_type": "Photo", "image": "/private/files/p5-skip.png", "include_in_print": 0},
				{
					"media_type": "Photo",
					"image": "/private/files/p5-other.png",
				},  # File belongs to another record
				{"media_type": "Video", "video": "/private/files/p5.webm"},
			],
		)
		for url, owner in (("/private/files/p5-own.png", d.name), ("/private/files/p5-skip.png", d.name),
				("/private/files/p5-other.png", "CCV-OTHER")):  # fmt: skip
			frappe.get_doc(
				{
					"doctype": "File",
					"file_name": url.rsplit("/", 1)[1],
					"file_url": url,
					"is_private": 1,
					"attached_to_doctype": CC,
					"attached_to_name": owner,
				}
			).db_insert()  # rows only; rolled back with the test
		with mock_patch("frappe.core.doctype.file.file.File.get_content", return_value=b"\x89PNGfake"):
			photos = outputs.photo_sheet(d, "en")
			html = frappe.get_print(CC, d.name, "Crop Consultation Photo Sheet")
		self.assertEqual(len(photos), 1)
		self.assertTrue(photos[0]["src"].startswith("data:image/png;base64,"))
		self.assertEqual((photos[0]["tag"], photos[0]["case"]), ("Leaf", 1))
		self.assertEqual(html.count("data:image/png;base64,"), 1)
		empty = frappe.get_print(
			CC, self.doc(report_language="English").name, "Crop Consultation Photo Sheet"
		)
		self.assertIn("No photos selected for print.", empty)


class TestV5Reports(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()
		self.d = _consultation(
			self.customer,
			**V5_TESTS,
			photos=[{"media_type": "Photo", "image": PHOTO, "case_no": 1}],
		).insert()
		self.f = {"from_date": "2026-11-01", "to_date": "2026-11-30", "customer": self.customer}

	def run_report(self, name, **kw):
		"""Rows of this test's visit only (other test visits share the customer)."""
		mod = name.lower().replace(" ", "_")
		fn = frappe.get_attr(f"farm_advisory.agrismart_crop_consultancy.report.{mod}.{mod}.execute")
		cols, rows = fn({**self.f, **kw})
		return cols, [r for r in rows if r["consultation"] == self.d.name]

	def test_diagnosis_case_register(self):
		_, rows = self.run_report("Diagnosis Case Register")
		self.assertEqual(len(rows), 1)
		r = rows[0]
		self.assertEqual((r["case_no"], r["crop"], r["evidence_count"]), (1, "Pomegranate", 1))
		_, none = self.run_report("Diagnosis Case Register", without_evidence=1)
		self.assertEqual(none, [])

	def test_soil_and_water_findings(self):
		_, rows = self.run_report("Soil and Water Test Findings")
		self.assertEqual(len(rows), 17)
		self.assertEqual(sum(r["tone"] == "Action" for r in rows), 5)
		_, water = self.run_report("Soil and Water Test Findings", test_group="Water", rating="Watch")
		self.assertTrue(water and all(r["test_group"] == "Water" and r["tone"] == "Watch" for r in water))

	def test_reports_respect_read_permission(self):
		_user("fa-noaccess@example.com")
		frappe.set_user("fa-noaccess@example.com")
		try:
			for name in ("Diagnosis Case Register", "Soil and Water Test Findings"):
				try:
					_, rows = self.run_report(name)
				except frappe.PermissionError:
					rows = []
				self.assertEqual(rows, [], name)
		finally:
			frappe.set_user("Administrator")


class TestV5DashboardAndDemo(IntegrationTestCase):
	def test_number_cards_sum_the_visit_counters(self):
		for name, field in (
			("Consultation Crop Blocks", "crop_block_count"),
			("Consultation Diagnosis Cases", "problem_count"),
		):
			card = frappe.get_doc("Number Card", name)
			self.assertEqual(
				(card.document_type, card.function, card.aggregate_function_based_on), (CC, "Sum", field)
			)
		card = frappe.get_doc("Number Card", "Visit Spray Schedules")
		self.assertEqual((card.document_type, card.function), ("Spray Schedule", "Count"))
		self.assertIn("crop_consultation", card.filters_json)
		for doctype, name in (("Print Format", "Crop Consultation Spray Sheet"), ("Report", "Spray Plan Register"),
				("Number Card", "Consultation Sprays Planned")):  # fmt: skip
			self.assertFalse(frappe.db.exists(doctype, name), name)  # retired with the built-in spray plan

	def test_workspace_has_v5_header_and_reports(self):
		ws = frappe.get_doc("Workspace", "Farm Advisory")
		self.assertIn("New Farm Visit", [s.label for s in ws.shortcuts])
		self.assertEqual(next(s for s in ws.shortcuts if s.label == "New Farm Visit").doc_view, "New")
		self.assertIn("OBSERVE → TEST → PRESCRIBE", json.dumps(json.loads(ws.content), ensure_ascii=False))
		links = {l.link_to for l in ws.links}
		self.assertTrue({"Diagnosis Case Register", "Soil and Water Test Findings"} <= links)
		self.assertNotIn("Spray Plan Register", links)

	def test_demo_data_fills_a_form_without_saving_anything(self):
		before = frappe.db.count(CC)
		demo = api.get_demo_consultation()
		self.assertEqual(frappe.db.count(CC), before)  # nothing written
		self.assertEqual(demo["parent"]["first_name"], "Rajesh")
		doc = frappe.get_doc({"doctype": CC, "customer": _customer(), **demo["parent"], **demo["tables"]})
		doc.insert()  # the demo values pass validation once a customer is chosen
		self.assertEqual((doc.tests_normal, doc.tests_watch, doc.tests_action), (7, 5, 5))
		self.assertEqual((doc.crop_blocks[0].plants_per_acre, doc.crop_blocks[0].plant_count), (450, 1349))
		self.assertEqual(round(doc.pumps[0].discharge_lpm), 210)
		_user("fa-noaccess@example.com")
		frappe.set_user("fa-noaccess@example.com")
		try:
			self.assertRaises(frappe.PermissionError, api.get_demo_consultation)
		finally:
			frappe.set_user("Administrator")


class TestFarmerDetailsFetch(IntegrationTestCase):
	"""Choosing a customer fills every farmer detail the system knows."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.village = frappe.db.get_value("Customer", _customer(), "fa_village")
		bare = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": f"FA Fetch {frappe.generate_hash(length=6)} Farmer",
				"customer_type": "Individual",
			}
		)
		self.customer = bare.insert(ignore_permissions=True).name

	def _contact(self, mobile, email):
		contact = frappe.get_doc(
			{
				"doctype": "Contact",
				"first_name": "FA Fetch",
				"phone_nos": [{"phone": mobile, "is_primary_mobile_no": 1}],
				"email_ids": [{"email_id": email, "is_primary": 1}],
				"links": [{"link_doctype": "Customer", "link_name": self.customer}],
			}
		).insert(ignore_permissions=True)
		return contact.name

	def test_mobile_and_email_come_from_the_contact(self):
		from farm_advisory.utils.farmer import get_farmer_details

		self._contact("+91 98765 00123", "fetch.farmer@example.com")
		d = get_farmer_details(self.customer)
		self.assertEqual(d["first_name"], "FA")
		self.assertEqual(d["mobile_no"], "9876500123")
		self.assertEqual(d["email_id"], "fetch.farmer@example.com")
		self.assertNotIn("_filled_from", d)

	def test_blank_details_come_from_the_last_visit(self):
		from farm_advisory.utils.farmer import get_farmer_details

		visit = _consultation(
			self.customer, village=self.village, landmark="Near the temple", pin_code="413736"
		).insert()
		d = get_farmer_details(self.customer, "Crop Consultation")
		self.assertEqual(d["landmark"], "Near the temple")
		self.assertEqual(d["village"], self.village)
		self.assertEqual(d["pin_code"], "413736")
		self.assertEqual(d["mobile_no"], visit.mobile_no)
		# the Customer's own name still wins over the visit's
		self.assertEqual(d["first_name"], "FA")
		self.assertEqual(d["_filled_from"], f"Crop Consultation {visit.name}")
		self.assertIn(self.village, d["address_display"])

		# the record being edited is not its own source
		d = get_farmer_details(self.customer, "Crop Consultation", visit.name)
		self.assertNotIn("landmark", d)
		self.assertNotIn("_filled_from", d)

	def test_customer_fields_win_over_the_last_visit(self):
		from farm_advisory.utils.farmer import get_farmer_details

		customer = _customer()
		_consultation(customer, mobile_no="9000000001", landmark="Old well").insert()
		d = get_farmer_details(customer, "Crop Consultation")
		self.assertEqual(d["mobile_no"], frappe.db.get_value("Customer", customer, "mobile_no"))
		self.assertEqual(d["landmark"], "Old well")


class TestFinancialYearUnits(UnitTestCase):
	def test_financial_year_runs_april_to_march(self):
		from farm_advisory.utils.naming import financial_year, fy_short

		self.assertEqual(fy_short("2026-12-24"), "26-27")
		self.assertEqual(fy_short("2027-03-31"), "26-27")
		self.assertEqual(fy_short("2027-04-01"), "27-28")
		self.assertEqual(fy_short("2099-05-01"), "99-00")
		self.assertEqual(financial_year(frappe._dict(visit_date="2026-04-01")), "26-27")
		self.assertEqual(financial_year(frappe._dict(posting_date="2026-03-31")), "25-26")


class TestFinancialYearSeries(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def test_all_three_records_use_the_financial_year_series(self):
		from farm_advisory.utils.naming import SERIES

		for doctype, series in SERIES.items():
			field = frappe.get_meta(doctype).get_field("naming_series")
			self.assertEqual((field.options, field.default), (series, series), doctype)
		self.assertIn(
			"farm_advisory.utils.naming.financial_year",
			frappe.get_hooks("naming_series_variables").get("FYS", []),
		)

	def test_consultation_is_numbered_by_its_visit_date(self):
		doc = _consultation(self.customer, visit_date="2027-04-02").insert()
		self.assertTrue(doc.name.startswith("CCV-27-28-"), doc.name)
		doc = _consultation(self.customer, visit_date="2027-03-30").insert()
		self.assertTrue(doc.name.startswith("CCV-26-27-"), doc.name)

	def test_patch_moves_only_the_old_default_series(self):
		from farm_advisory.patches.v1_2 import financial_year_series

		def setter(doctype):
			return frappe.db.get_value(
				"Property Setter",
				{"doc_type": doctype, "field_name": "naming_series", "property": "options"},
				["name", "value"],
				as_dict=True,
			)

		# put the site settings back whatever happens
		saved = frappe.get_all(
			"Property Setter",
			filters={
				"field_name": "naming_series",
				"doc_type": ["in", ["Spray Schedule", "Basal Dose Recommendation"]],
			},
			fields=["name", "value"],
		)

		def restore():
			for row in saved:
				frappe.db.set_value("Property Setter", row.name, "value", row.value, update_modified=False)
			for dt in ("Spray Schedule", "Basal Dose Recommendation"):
				frappe.clear_cache(doctype=dt)

		self.addCleanup(restore)
		frappe.make_property_setter(
			{"doctype": "Spray Schedule", "fieldname": "naming_series", "property": "options",
			 "value": "SPS-.YYYY.-", "property_type": "Text"},
			validate_fields_for_doctype=False,
		)  # fmt: skip
		frappe.make_property_setter(
			{"doctype": "Basal Dose Recommendation", "fieldname": "naming_series", "property": "options",
			 "value": "AGRI-BD-.####", "property_type": "Text"},
			validate_fields_for_doctype=False,
		)  # fmt: skip
		financial_year_series.execute()
		self.assertEqual(setter("Spray Schedule").value, "SPS-.FYS.-")
		self.assertEqual(setter("Basal Dose Recommendation").value, "AGRI-BD-.####")


class TestSprayPrintHeader(IntegrationTestCase):
	"""Spray Schedule print: number and date top right, company address, farmer block, both signatures."""

	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def test_header_farmer_and_signatures(self):
		from farm_advisory.tests.test_integration import _spray

		branch = frappe.db.get_value(
			"Branch", {"fa_address": ["is", "set"]}, ["name", "fa_address"], as_dict=True
		)
		doc = _spray(self.customer, report_language="English", posting_date="2026-12-21",
			branch=branch.name if branch else None).insert()  # fmt: skip
		self.assertEqual(doc.recommended_by, "Administrator")
		html = frappe.get_print("Spray Schedule", doc.name, "Spray Schedule Report", doc=doc)
		head = html[html.index('class="hd"') : html.index('class="ttl"')]
		self.assertIn(doc.name, head)
		self.assertIn("21-12-2026", head)
		if branch:
			self.assertIn(frappe.utils.escape_html(branch.fa_address.splitlines()[0].strip()), head)
		farmer = html[html.index("Farmer details") : html.index("plot details")]
		for text in (
			"Farmer name",
			"Ramesh Patil",
			"Mobile",
			"Address",
			"Recommended by",
			doc.recommended_by_name,
		):
			self.assertIn(text, farmer)
		self.assertNotIn("WhatsApp", farmer)
		self.assertIn("Farmer signature", html)
		self.assertIn("Recommended by – signature", html)
		self.assertNotIn("Authorised signatory", html)

		doc.report_language = "Marathi"
		html = frappe.get_print("Spray Schedule", doc.name, "Spray Schedule Report", doc=doc)
		for text in ("क्रमांक", "शिफारस करणारे", "शिफारस करणाऱ्याची सही"):
			self.assertIn(text, html)


from farm_advisory.utils.farmer import farmer_category_by_r, get_farmer_details


class TestFarmerCategoryRule(UnitTestCase):
	def test_client_rule_in_r(self):
		# client rule (Agrismart Drip Design): Small up to 100 R, Marginal 101–200 R, Large above 200 R
		self.assertEqual(farmer_category_by_r(0), "")
		self.assertEqual(farmer_category_by_r(1), "Small")
		self.assertEqual(farmer_category_by_r(100), "Small")
		self.assertEqual(farmer_category_by_r(100.5), "Marginal")
		self.assertEqual(farmer_category_by_r(200), "Marginal")
		self.assertEqual(farmer_category_by_r(201), "Large")


class TestFarmerCategory(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.customer = _customer()

	def test_worked_out_from_total_area_in_any_unit(self):
		cases = [
			(2, "Acre", "Small"),
			(3, "Acre", "Marginal"),
			(5, "Acre", "Large"),
			(40, "Guntha", "Small"),
			(1.5, "Hectare", "Marginal"),
			(2.5, "Hectare", "Large"),
		]
		for area, unit, expected in cases:
			doc = _consultation(
				self.customer, total_area=area, farm_area_unit=unit, irrigated_area=area, non_irrigated_area=0
			)
			doc.insert()
			self.assertEqual(doc.farmer_category, expected, (area, unit, doc.land_r))
		self.assertAlmostEqual(doc.land_r, 250, places=6)  # 2.5 ha = 250 R

	def test_manual_category_is_kept(self):
		doc = _consultation(
			self.customer, total_area=5, farmer_category="Small", farmer_category_manual=1
		).insert()
		self.assertEqual(doc.farmer_category, "Small")
		doc.farmer_category_manual = 0
		doc.save()
		self.assertEqual(doc.farmer_category, "Large")

	def test_spray_schedule_and_basal_take_the_latest_consultation(self):
		_consultation(
			self.customer, total_area=3, irrigated_area=3, non_irrigated_area=0
		).insert()  # 1.21 ha → Marginal
		self.assertEqual(get_farmer_details(self.customer, "Spray Schedule")["farmer_category"], "Marginal")
		self.assertNotIn("farmer_category", get_farmer_details(self.customer, "Crop Consultation"))
		sps = frappe.get_doc(
			{
				"doctype": "Spray Schedule",
				"customer": self.customer,
				"first_name": "Ramesh",
				"mobile_no": "9876543210",
			}
		)
		sps.set_print_defaults()
		self.assertEqual(sps.farmer_category, "Marginal")

	def test_prints_whatsapp_and_register_show_it(self):
		doc = _consultation(self.customer, total_area=5, report_language="English + Marathi").insert()
		ctx = report_ctx.fa_consultation_context(doc)
		self.assertIn("Large / बहुभूधारक", [k["value"] for k in ctx.farmer])
		self.assertIn("Large / बहुभूधारक", share.consultation_whatsapp_text(doc))
		from farm_advisory.agrismart_crop_consultancy.report.crop_consultation_register import (
			crop_consultation_register as reg,
		)

		cols, data = reg.execute({"customer": self.customer, "farmer_category": "Large"})
		self.assertIn("farmer_category", [c["fieldname"] for c in cols])
		self.assertIn(doc.name, [r.name for r in data])
