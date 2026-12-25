# Copyright (c) 2026, Uday Dange and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt, formatdate, getdate, now_datetime, today

from farm_advisory.utils import consultation_workflow as workflow
from farm_advisory.utils.consultation_calc import apply_consultation_calculation
from farm_advisory.utils.farmer import FarmerMixin
from farm_advisory.utils.i18n import lang_key

# land documents on the form; photo / video files are checked row by row
DOCUMENT_FIELDS = (
	"farm_map",
	"seven_twelve",
	"eight_a",
	"soil_test_report",
	"water_test_report",
	"other_document",
)
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".gif")
VIDEO_EXT = (".mp4", ".webm", ".mov", ".m4v", ".3gp", ".mkv")
PH_FIELDS = (
	("soil_t_ph", "Soil pH (lab)"),
	("water_ph", "Water pH"),
	("soil_ph", "Soil pH (satellite estimate)"),
)
PERCENT_FIELDS = (("soil_t_oc", "Organic carbon"), ("soil_t_caco3", "Free lime (CaCO₃)"))


class CropConsultation(FarmerMixin, Document):
	def get_lang(self):
		return lang_key(self.report_language)

	def validate(self):
		self.set_farmer_fields()
		self.validate_blocks()
		self.validate_coordinates()
		self.validate_ranges()
		self.validate_media()
		self.validate_private_files()
		# before the recalculation: the lock compares what was submitted, not derived values
		workflow.validate(self)
		apply_consultation_calculation(self)
		self.validate_status()

	def validate_blocks(self):
		for b in self.get("crop_blocks") or []:
			if b.variety:
				crop = frappe.db.get_value("Farm Crop Variety", b.variety, "crop")
				if crop and crop != b.crop:
					frappe.throw(
						_("Crop block {0}: variety {1} belongs to {2}, not {3}.").format(
							b.idx, b.variety, crop, b.crop
						)
					)
		visit = getdate(self.visit_date or today())
		for b in self.get("crop_blocks") or []:
			if (
				b.crop_stage == "Planned (not yet planted)"
				and b.plantation_date
				and getdate(b.plantation_date) <= visit
			):
				frappe.throw(
					_(
						"Crop block {0} is marked Planned (not yet planted), but its planting date {1} "
						"is not after the visit date. Change the crop stage or the planting date."
					).format(b.idx, formatdate(b.plantation_date)),
					title=_("Planting Date Not in the Future"),
				)
		n = len(self.get("crop_blocks") or [])
		for p in self.get("problems") or []:
			if cint(p.block_no) > n:
				frappe.throw(
					_("Diagnosis case {0}: crop block {1} does not exist.").format(p.idx, p.block_no),
					title=_("Unknown Crop Block"),
				)

	def validate_coordinates(self):
		if not (-90 <= flt(self.latitude) <= 90 and -180 <= flt(self.longitude) <= 180):
			frappe.throw(_("Latitude must be between -90 and 90 and longitude between -180 and 180."))

	def validate_ranges(self):
		for r in self.get("ndvi_readings") or []:
			if not -1 <= flt(r.ndvi) <= 1:
				frappe.throw(_("NDVI row {0}: NDVI must be between -1 and 1.").format(r.idx))
		for field, label in PH_FIELDS:
			if not 0 <= flt(self.get(field)) <= 14:
				frappe.throw(_("{0} must be between 0 and 14.").format(_(label)))
		for field, label in PERCENT_FIELDS:
			if not 0 <= flt(self.get(field)) <= 100:
				frappe.throw(_("{0} must be between 0 and 100%.").format(_(label)))
		for b in self.get("crop_blocks") or []:
			if flt(b.get("age_value")) < 0:
				frappe.throw(_("Crop block {0}: plant age cannot be negative.").format(b.idx))
		for p in self.get("problems") or []:
			if flt(p.affected_pct) > 100:
				frappe.throw(_("Diagnosis case {0}: affected area cannot exceed 100%.").format(p.idx))

	def validate_media(self):
		"""Each row is one photo or one video, optionally evidence for one diagnosis case."""
		cases = len(self.get("problems") or [])
		before = None if self.is_new() else self.get_doc_before_save()
		saved = {r.name for r in (before.get("photos") or [])} if before else set()
		for m in self.get("photos") or []:
			m.media_type = m.media_type or "Photo"
			if m.media_type == "Photo":
				if not m.image:
					frappe.throw(
						_("Photos & Video row {0}: attach the photo.").format(m.idx), title=_("Photo Missing")
					)
				if m.video:
					frappe.throw(
						_(
							"Photos & Video row {0}: a photo row cannot also hold a video. Add the video as its own row."
						).format(m.idx)
					)
				_check_ext(m.idx, m.image, IMAGE_EXT, _("a photo"))
			else:
				if not m.video:
					frappe.throw(
						_("Photos & Video row {0}: attach the video.").format(m.idx), title=_("Video Missing")
					)
				if m.image:
					frappe.throw(
						_(
							"Photos & Video row {0}: a video row cannot also hold a photo. Add the photo as its own row."
						).format(m.idx)
					)
				_check_ext(m.idx, m.video, VIDEO_EXT, _("a video"))
			if not 0 <= cint(m.case_no) <= cases:
				frappe.throw(
					_("Photos & Video row {0}: diagnosis case {1} does not exist.").format(m.idx, m.case_no),
					title=_("Unknown Diagnosis Case"),
				)
			# only new rows: a saved row must stay as stored (an approved record is locked)
			if not m.captured_on and m.name not in saved:
				m.captured_on = now_datetime()

	def validate_private_files(self):
		"""Farm documents, photos and videos are personal data: only private files are accepted.

		Frappe uploads are private unless the uploader ticks "public"; a public file (or an
		outside link) is refused rather than moved, because Frappe shares one File between
		every document that uploaded the same content.
		"""
		found = [(_(self.meta.get_label(f)), self.get(f)) for f in DOCUMENT_FIELDS]
		for m in self.get("photos") or []:
			found += [
				(_("Photos & Video row {0}").format(m.idx), m.image),
				(_("Photos & Video row {0}").format(m.idx), m.video),
			]
		for label, url in found:
			if url and not url.startswith("/private/files/"):
				frappe.throw(
					_(
						'{0}: farm documents, photos and videos must be uploaded as private files. Remove it and upload it again without ticking "Public".'
					).format(label),
					title=_("Private File Required"),
				)

	# ── prescription workflow (Draft → Agronomist Approved → Issued to Farmer) ──────────
	@frappe.whitelist()
	def approve_prescription(self):
		apply_consultation_calculation(self)  # evidence and test counts as they are now
		workflow.approve(self)

	@frappe.whitelist()
	def issue_prescription(self):
		workflow.issue(self)

	@frappe.whitelist()
	def revert_to_draft(self, reason: str | None = None):
		workflow.revert(self, reason)

	@frappe.whitelist()
	def get_approval_gaps(self):
		apply_consultation_calculation(self)
		return [frappe._(en) for en, _mr in workflow.approval_gaps(self)]

	def validate_status(self):
		if self.status in ("Agronomist Approved", "Issued to Farmer") and not (self.agronomist or "").strip():
			frappe.throw(
				_("Enter the approving agronomist before setting the status to {0}.").format(_(self.status)),
				title=_("Agronomist Required"),
			)


@frappe.whitelist()
def make_spray_schedule(source_name: str, target_doc: str | dict | None = None):
	"""For ``frappe.model.open_mapped_doc``: a new Spray Schedule filled in from this visit."""
	args = frappe.flags.args or {}
	return workflow.make_spray_schedule(source_name, cint(args.get("block_no")) or 1)


def _check_ext(idx, url, allowed, kind):
	if not (url or "").lower().split("?")[0].endswith(allowed):
		frappe.throw(
			_("Photos & Video row {0}: {1} is not {2} ({3}).").format(
				idx, url.rsplit("/", 1)[-1], kind, ", ".join(allowed)
			),
			title=_("Wrong File Type"),
		)
