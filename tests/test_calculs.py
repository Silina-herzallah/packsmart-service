"""Calculs du Packing Service et du Shipping Service."""
import pytest


def test_volume_et_poids_volumetrique(packing):
    resultat = packing.calcul_volume(30, 20, 4)

    assert resultat["volume"] == 2400
    assert resultat["volume_m3"] == 0.0024
    assert resultat["poids_volumetrique_kg"] == pytest.approx(0.4)


@pytest.mark.parametrize("objet, rentre", [
    ((30, 25, 20), True),       # exactement la taille du carton
    ((20, 30, 25), True),       # le même objet, tourné
    ((31, 10, 10), False),      # trop long, même si le volume est plus petit
])
def test_objet_dans_un_carton_m(packing, objet, rentre):
    assert packing.objet_rentre(objet, (30, 25, 20)) is rentre


@pytest.mark.parametrize("mode, poids, volume, attendu", [
    ("air", 4.25, 0.015, 4.25),     # le poids réel l'emporte
    ("air", 1, 0.06, 10),           # le volume l'emporte : 60 000 cm³ / 6000
    ("sea", 4.25, 0.015, 0.015),    # le bateau se paie au m³
    ("rail", 4.25, 0.015, 4.5),
    ("road", 4.25, 0.015, 4.995),
])
def test_poids_taxable(shipping, mode, poids, volume, attendu):
    assert shipping.calcul_poids_taxable(mode, poids, volume) == pytest.approx(attendu)


def test_mode_inconnu(shipping):
    with pytest.raises(ValueError):
        shipping.calcul_poids_taxable("fusée", 1, 1)


def test_cout(shipping):
    assert shipping.calcul_cout(4.25, 7, 15) == 44.75
