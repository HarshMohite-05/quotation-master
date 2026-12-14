import pytest
from services.text_formatting import format_quantity_units, format_volume_units


@pytest.mark.parametrize(('source', 'expected'), [
    ('25 m2', '25 m²'), ('25m3/day', '25m³/day'),
    ('m3/hr and cm2 and mm3', 'm³/hr and cm² and mm³'),
    ('ltr3 and L3', 'ltr³ and L³'), ('m^3/day and x^2', 'm³/day and x²'),
    ('s^-1 and x^10', 's⁻¹ and x¹⁰'), ('m² and m³/day', 'm² and m³/day'),
    ('Pump AB-120, M3, modelm3, m30 and 123', 'Pump AB-120, M3, modelm3, m30 and 123'),
])
def test_manual_superscript_formatting(source, expected):
    assert format_volume_units(source) == expected


@pytest.mark.parametrize(('source', 'expected'), [
    ('1 Lots', '1 Lot'), ('2 lots', '2 Lot'), ('Lots', 'Lot'), ('1 Lot', '1 Lot'),
    ('lots of sludge', 'lots of sludge'), ('Slots and Pilots', 'Slots and Pilots'),
])
def test_quantity_unit_is_always_lot(source, expected):
    assert format_quantity_units(source) == expected
