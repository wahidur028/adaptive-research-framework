"""Budget units offered by the page and validation shared with the ledger."""

UNITS = {
    "runs": "Runs",
    "experiments": "Experiments",
    "minutes": "Elapsed minutes",
    "hours": "Elapsed hours",
    "cpu-minutes": "CPU-minutes",
    "cpu-hours": "CPU-hours",
    "gpu-minutes": "GPU-minutes",
    "gpu-hours": "GPU-hours",
}
FIX_UNIT = "Choose a valid unit in Study settings before starting a run."
CHOOSE_UNIT = "Please choose a unit, such as Runs or CPU-minutes."


def valid_unit(unit: object) -> bool:
    if not isinstance(unit, str):
        return False
    label = unit.strip()
    return label.isprintable() and any(character.isalpha() for character in label)


def options(saved: str, committed: int) -> dict[str, str]:
    saved = saved.strip()
    if valid_unit(saved):
        label = UNITS.get(saved.casefold(), saved)
        if committed:
            return {saved: label}
        return {saved: label, **{unit: name for unit, name in UNITS.items() if unit != saved.casefold()}}
    return UNITS.copy()
