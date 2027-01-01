"""Classement des offres par le Recommendation Service."""


def offre(transport, prix, delai):
    return {"transport": transport, "fret_estime_eur": prix, "delai_max_jours": delai}


def chine_france():
    """Carton M avec 4 kg : l'exemple du rapport."""
    return [offre("sea", 27.70, 50), offre("rail", 33.50, 25), offre("air", 44.75, 12)]


def classer(service, offres, preference):
    offres, justification = service.classer(offres, service.Preference(preference))
    return [o["transport"] for o in offres], justification


def test_trois_strategies(recommendation):
    assert classer(recommendation, chine_france(), "Economique")[0][0] == "sea"
    assert classer(recommendation, chine_france(), "Express")[0][0] == "air"
    assert classer(recommendation, chine_france(), "Equilibre")[0][0] == "rail"


def test_scores_du_rapport(recommendation):
    offres, _ = recommendation.classer(chine_france(), recommendation.Preference.equilibre)
    assert {o["transport"]: o["score"] for o in offres} == {"rail": 65.89, "sea": 50, "air": 50}


def test_egalite_a_deux_offres(recommendation):
    """Les deux offres ont 50/100 : c'est la proportion gagnée qui décide."""
    ordre, justification = classer(
        recommendation, [offre("sea", 33.30, 40), offre("air", 58.25, 10)], "Equilibre"
    )
    assert ordre == ["air", "sea"]
    assert justification == (
        "Scores à égalité : délai divisé par 4 pour un prix multiplié par 1,7."
    )

    # Quand l'avion devient hors de prix, le bateau repasse devant.
    ordre, justification = classer(
        recommendation, [offre("sea", 93.36, 40), offre("air", 452, 10)], "Equilibre"
    )
    assert ordre == ["sea", "air"]
    assert justification == (
        "Scores à égalité : prix divisé par 4,8 pour un délai multiplié par 4."
    )


def test_une_seule_offre(recommendation):
    offres, justification = recommendation.classer(
        [offre("road", 15, 5)], recommendation.Preference.equilibre
    )
    assert offres[0]["score"] == 100
    assert justification == "Meilleur compromis entre prix et délai."


def test_deux_offres_identiques(recommendation):
    ordre, justification = classer(
        recommendation, [offre("sea", 20, 5), offre("air", 20, 5)], "Equilibre"
    )
    assert len(ordre) == 2
    assert justification == "Meilleur compromis entre prix et délai."
