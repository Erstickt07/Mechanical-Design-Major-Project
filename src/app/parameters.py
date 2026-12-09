"""Parameter registry that links the input form to the validated data model.

The form is a flat mapping from dotted paths such as ``gear_pair.module_mm``
to plain Python values.  The model stays the only place where the rules live:
:func:`collect_errors` builds the dataclasses from the form values and reports
every ``ValidationError`` with the path of the field that caused it, so the
form can mark the field instead of only showing a general message.

This module is free of Qt so the mapping can be tested without a display.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from src.core import StrengthOptions
from src.data import (
    FATIGUE_LIMIT_DATABASE,
    GearDesignInput,
    GearMaterial,
    GearPairParameters,
    OperatingConditions,
    ValidationError,
    application_factor,
    default_design_input,
    fatigue_limits,
    material_strength_data,
)
from src.data.tables import (
    APPLICATION_FACTORS,
    MATERIAL_STRENGTH_TABLE,
    MAX_PRECISION_GRADE,
    MIN_PRECISION_GRADE,
    SUPPORT_ARRANGEMENTS,
    canonical_support,
)
from src.data.validation import integer, positive

__all__ = [
    "FIELD_SPECS",
    "FieldError",
    "FieldSpec",
    "FormValidationError",
    "SECTIONS",
    "build_design",
    "collect_errors",
    "design_values",
    "material_choices",
    "HEAT_TREATMENTS",
]

#: Heat treatments offered for a gear material.  The choice is recorded with
#: the material; the strength check reads the hardness, not the treatment.
HEAT_TREATMENTS: tuple[str, ...] = (
    "退火",
    "正火",
    "调质",
    "淬火",
    "表面淬火",
    "渗碳淬火",
    "氮化",
    "碳氮共渗",
)


def material_choices() -> tuple[tuple[str, str], ...]:
    """Return the ``(label, name)`` choices of a material field.

    The named materials of table 10-1 come first, then every category of
    appendix A.7 whose hardness is given in HBW: the form asks for HBS, so
    the case-hardened and nitrided categories (HV1) are not offered.
    """
    named = tuple(
        (
            f"{row.name} ({row.heat_treatment}, {row.hardness_hbs:g} HBS)",
            row.name,
        )
        for row in MATERIAL_STRENGTH_TABLE
    )
    categories = tuple(
        (
            f"{key} ({category.hardness_min:g}–{category.hardness_max:g} HBW)",
            key,
        )
        for key, category in FATIGUE_LIMIT_DATABASE.items()
        if category.unit == "HBW"
    )
    return named + categories

#: Human-readable labels of the load conditions of table 10-2.
LOAD_CONDITION_LABELS: dict[str, str] = {
    "uniform": "Uniform",
    "light_impact": "Light impact",
    "moderate_impact": "Moderate impact",
    "heavy_impact": "Heavy impact",
}

#: Shaft support arrangements of table 10-4.
SUPPORT_LABELS: dict[str, str] = {
    "symmetric": "Symmetric",
    "non_symmetric": "Non-symmetric",
    "cantilever": "Cantilever",
}


@dataclass(frozen=True, slots=True)
class FieldSpec:
    """One editable parameter of the form."""

    #: Dotted path, also the ``objectName`` of its editor widget.
    path: str
    label: str
    section: str
    kind: type
    #: ``(label, value)`` choices; ``None`` for a free-text field.
    choices: tuple[tuple[str, object], ...] | None = None


def _pair(path: str, label: str, kind: type = float) -> FieldSpec:
    return FieldSpec(f"gear_pair.{path}", label, "Gear pair", kind)


def _operating(path: str, label: str, kind: type = float) -> FieldSpec:
    return FieldSpec(f"operating_conditions.{path}", label, "Operating conditions", kind)


def _material(gear: str, path: str, label: str, kind: type, choices=None) -> FieldSpec:
    return FieldSpec(
        f"{gear}_material.{path}",
        label,
        f"{gear.capitalize()} material",
        kind,
        choices=tuple(choices) if choices is not None else None,
    )


def _option(path: str, label: str, kind: type, choices=None) -> FieldSpec:
    return FieldSpec(
        f"options.{path}",
        label,
        "Strength check",
        kind,
        choices=tuple(choices) if choices is not None else None,
    )


#: Sections in display order.
SECTIONS: tuple[str, ...] = (
    "Gear pair",
    "Operating conditions",
    "Pinion material",
    "Wheel material",
    "Strength check",
)

#: Every field of the form, in display order.
FIELD_SPECS: tuple[FieldSpec, ...] = (
    _pair("module_mm", "Module m (mm)"),
    _pair("pinion_teeth", "Pinion teeth z₁", int),
    _pair("wheel_teeth", "Wheel teeth z₂", int),
    _pair("pressure_angle_deg", "Pressure angle α (°)"),
    _pair("pinion_profile_shift", "Pinion profile shift x₁"),
    _pair("wheel_profile_shift", "Wheel profile shift x₂"),
    _pair("pinion_face_width_mm", "Pinion face width b₁ (mm)"),
    _pair("wheel_face_width_mm", "Wheel face width b₂ (mm)"),
    _pair("addendum_coefficient", "Addendum coefficient hₐ*"),
    _pair("clearance_coefficient", "Clearance coefficient c*"),
    _operating("power_kw", "Power P (kW)"),
    _operating("pinion_speed_rpm", "Pinion speed n₁ (r/min)"),
    _operating("life_years", "Design life (years)"),
    _operating("working_days_per_year", "Working days per year", int),
    _operating("hours_per_day", "Hours per day"),
    _material("pinion", "name", "Name", str, material_choices()),
    _material(
        "pinion",
        "heat_treatment",
        "Heat treatment",
        str,
        [(treatment, treatment) for treatment in HEAT_TREATMENTS],
    ),
    _material("pinion", "hardness_hbs", "Hardness (HBS)", float),
    _material("wheel", "name", "Name", str, material_choices()),
    _material(
        "wheel",
        "heat_treatment",
        "Heat treatment",
        str,
        [(treatment, treatment) for treatment in HEAT_TREATMENTS],
    ),
    _material("wheel", "hardness_hbs", "Hardness (HBS)", float),
    _option("precision_grade", "Precision grade", int),
    _option(
        "load_condition",
        "Load condition",
        str,
        [(LOAD_CONDITION_LABELS[key], key) for key in APPLICATION_FACTORS],
    ),
    _option("speed_increasing", "Speed-increasing drive (K_A × 1.1)", bool),
    _option(
        "support",
        "Shaft support",
        str,
        [(SUPPORT_LABELS[key], key) for key in SUPPORT_ARRANGEMENTS],
    ),
    _option("contact_safety_factor", "Safety factor S_H", float),
    _option("bending_safety_factor", "Safety factor S_F", float),
    _option("elastic_coefficient", "Elastic coefficient Z_E (MPa^½)", float),
)

PATHS: tuple[str, ...] = tuple(spec.path for spec in FIELD_SPECS)

# ``StrengthOptions`` fields that the form does not edit: fatigue-limit
# overrides would silently bypass the appendix A.7 database.
UNEXPOSED_OPTION_FIELDS: tuple[str, ...] = (
    "contact_fatigue_limits_mpa",
    "bending_fatigue_limits_mpa",
)


@dataclass(frozen=True, slots=True)
class FieldError:
    """A model rule that the value of one form field violates."""

    #: Path of the field, or ``None`` when the rule cannot be attributed.
    path: str | None
    #: Field name reported by the data model.
    field: str
    message: str

    @property
    def label(self) -> str:
        """Label of the offending field, or the model field name."""
        for spec in FIELD_SPECS:
            if spec.path == self.path:
                return spec.label
        return self.field

    def __str__(self) -> str:
        return f"{self.label}: {self.message}"


class FormValidationError(ValueError):
    """Raised by :func:`build_design`; carries every error of the form."""

    def __init__(self, errors: tuple[FieldError, ...]) -> None:
        self.errors = errors
        super().__init__("; ".join(str(error) for error in errors))


def _field_names(dataclass_type: type) -> tuple[str, ...]:
    return tuple(dataclass_type.__dataclass_fields__)


def design_values(
    design: GearDesignInput,
    options: StrengthOptions | None = None,
) -> dict[str, object]:
    """Flatten *design* and *options* into the values of the form."""
    options = StrengthOptions() if options is None else options
    parts = {
        "gear_pair": design.gear_pair,
        "operating_conditions": design.operating_conditions,
        "pinion_material": design.pinion_material,
        "wheel_material": design.wheel_material,
        "options": options,
    }
    values: dict[str, object] = {}
    for spec in FIELD_SPECS:
        prefix, name = spec.path.split(".", 1)
        value = getattr(parts[prefix], name)
        if name == "support":
            # The form offers the canonical keys; ``StrengthOptions`` also
            # accepts the alias ``"asymmetric"`` that its default uses.
            value = canonical_support(str(value))
        values[spec.path] = value
    return values


#: Values of the assignment, used to fill in a field that failed validation
#: while the remaining fields are checked.
ASSIGNMENT_VALUES: dict[str, object] = design_values(default_design_input())


def path_for_field(field: str) -> str | None:
    """Return the form path of a model *field*, or ``None`` if it is ambiguous.

    Material and pair fields share names (``name`` is not unique), so only a
    unique match is attributed to a field of the form.
    """
    if field in PATHS:
        return field
    matches = [path for path in PATHS if path.rsplit(".", 1)[-1] == field]
    return matches[0] if len(matches) == 1 else None


def _parse(spec: FieldSpec, raw: object) -> object:
    """Convert the text of one editor to the plain value the model expects."""
    if spec.kind not in (float, int) or not isinstance(raw, str):
        return raw
    text = raw.strip()
    if not text:
        raise ValidationError(spec.path, "must not be empty")
    try:
        number = float(text)
    except ValueError:
        raise ValidationError(spec.path, f"must be a number; got {text!r}") from None
    if spec.kind is int:
        if number.is_integer():
            return int(number)
        raise ValidationError(spec.path, f"must be a whole number; got {text!r}")
    return number


def _check_hardness_range(name: str, hardness: float) -> None:
    """Reject a hardness outside the recommended range of the material.

    The database extrapolates its lines beyond that range; a value far
    outside is more likely a wrong number than a deliberate extrapolation.
    """
    row = material_strength_data(name, hardness)
    category = FATIGUE_LIMIT_DATABASE[row.material_key]
    if not category.hardness_min <= hardness <= category.hardness_max:
        raise ValidationError(
            "hardness_hbs",
            f"{hardness:g} HBS is outside the recommended range "
            f"{category.hardness_min:g}–{category.hardness_max:g} {category.unit} "
            f"of {name}",
        )


def _build_once(values: Mapping[str, object]) -> tuple[GearDesignInput, StrengthOptions]:
    parsed = {spec.path: _parse(spec, values[spec.path]) for spec in FIELD_SPECS}

    def part(prefix: str, dataclass_type: type) -> type:
        return dataclass_type(
            **{name: parsed[f"{prefix}.{name}"] for name in _field_names(dataclass_type)}
        )

    pair = part("gear_pair", GearPairParameters)
    operating = part("operating_conditions", OperatingConditions)

    def material(gear: str) -> GearMaterial:
        prefix = f"{gear}_material"
        name = parsed[f"{prefix}.name"]
        hardness = parsed[f"{prefix}.hardness_hbs"]
        try:
            # The strength check reads the limits from appendix A.7; keep the
            # material record consistent with the values that check will use.
            contact_limit, bending_limit = fatigue_limits(str(name), float(hardness))
            _check_hardness_range(str(name), float(hardness))
        except ValidationError as exc:
            # The lookup names the material ``"material"``; the form field is the name.
            field = "name" if exc.field == "material" else exc.field
            raise ValidationError(f"{prefix}.{field}", exc.message) from None
        return GearMaterial(
            name=name,
            heat_treatment=parsed[f"{prefix}.heat_treatment"],
            hardness_hbs=hardness,
            contact_fatigue_limit_mpa=contact_limit,
            bending_fatigue_limit_mpa=bending_limit,
        )

    design = GearDesignInput(
        gear_pair=pair,
        operating_conditions=operating,
        pinion_material=material("pinion"),
        wheel_material=material("wheel"),
    )
    options = StrengthOptions(
        **{name: parsed[f"options.{name}"] for name in _field_names(StrengthOptions)
           if name not in UNEXPOSED_OPTION_FIELDS}
    )
    # ``StrengthOptions`` itself is not validated; check its free choices here
    # so a wrong value is reported before the calculation starts.
    integer(
        "precision_grade",
        options.precision_grade,
        minimum=MIN_PRECISION_GRADE,
        maximum=MAX_PRECISION_GRADE,
    )
    application_factor(options.load_condition)
    # The form offers the canonical keys; ``StrengthOptions`` also accepts
    # the alias ``"asymmetric"`` that its default uses.
    options = replace(options, support=canonical_support(options.support))
    positive("contact_safety_factor", options.contact_safety_factor)
    positive("bending_safety_factor", options.bending_safety_factor)
    positive("elastic_coefficient", options.elastic_coefficient)

    return design, options


def collect_errors(values: Mapping[str, object]) -> tuple[FieldError, ...]:
    """Return every rule of the data model that *values* violate.

    The model reports one error per construction, so an invalid field is
    temporarily replaced by its assignment value and the rest of the form is
    checked again.  A rule that cannot be attributed to a field ends the
    search, because replacing a value would not make it go away.
    """
    work = dict(values)
    errors: list[FieldError] = []
    replaced: set[str] = set()
    for _ in FIELD_SPECS:
        try:
            _build_once(work)
        except ValidationError as exc:
            path = path_for_field(exc.field)
            errors.append(FieldError(path, exc.field, exc.message))
            if path is None or path in replaced or path not in ASSIGNMENT_VALUES:
                break
            replaced.add(path)
            work[path] = ASSIGNMENT_VALUES[path]
        else:
            break
    return tuple(errors)


def build_design(values: Mapping[str, object]) -> tuple[GearDesignInput, StrengthOptions]:
    """Build the design input and the check options from *values*.

    Raises :class:`FormValidationError` listing every invalid field.
    """
    errors = collect_errors(values)
    if errors:
        raise FormValidationError(errors)
    return _build_once(values)
