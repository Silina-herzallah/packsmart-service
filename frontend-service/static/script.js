const packingForm = document.getElementById("packing-form");

if (packingForm) {
    packingForm.addEventListener("submit", async (event) => {
        event.preventDefault();

        const params = new URLSearchParams({
            longueur_cm: document.getElementById("longueur").value,
            largeur_cm: document.getElementById("largeur").value,
            hauteur_cm: document.getElementById("hauteur").value
        });

        try {
            const response = await fetch(`/api/volume?${params}`);

            if (!response.ok) {
                throw new Error("Service indisponible");
            }

            const data = await response.json();
            const volume = Number(data.volume);

            if (!Number.isFinite(volume)) {
                throw new Error("Réponse invalide");
            }

            document.getElementById("volume").textContent =
                volume.toLocaleString("fr-FR");

            document.getElementById("volume-m3").textContent =
                (volume / 1000000).toLocaleString("fr-FR", {
                    maximumFractionDigits: 9
                });

            document.getElementById("poids-volumetrique").textContent =
                (volume / 6000).toLocaleString("fr-FR", {
                    maximumFractionDigits: 3
                });

        } catch (error) {
            alert("Impossible de calculer le volume. Vérifiez la connexion au Packing Service.");
        }
    });
}

const catalogForm = document.getElementById("catalog-form");

if (catalogForm) {

    async function loadCatalog() {
        const params = new URLSearchParams();

        const prix = document.getElementById("prix-max").value;
        const poids = document.getElementById("poids-min").value;

        if (prix) params.set("prix_max_eur", prix);
        if (poids) params.set("poids_marchandise_kg", poids);

        const results = document.getElementById("catalog-results");
        const count = document.getElementById("catalog-count");

        results.textContent = "Chargement...";

        try {
            const response = await fetch(`/api/boxes?${params}`);

            if (!response.ok) {
                throw new Error("Catalogue indisponible");
            }

            const boxes = await response.json();

            count.textContent =
                `${boxes.length} emballage(s) disponible(s)`;

            results.replaceChildren();

            if (boxes.length === 0) {
                results.textContent =
                    "Aucun emballage ne correspond à vos critères.";
                return;
            }

            boxes.forEach(box => {
                const card = document.createElement("article");
                card.className = "card";

                const details = [
                    `${box.length_cm} × ${box.width_cm} × ${box.height_cm} cm`,
                    `Poids à vide : ${box.empty_weight_kg} kg`,
                    `Charge maximale : ${box.max_load_kg} kg`,
                    box.material === "Single wall"
                        ? "Simple cannelure"
                        : "Double cannelure"
                ];

                const size = document.createElement("div");
                size.className = "box-size";
                size.textContent = box.box_name;
                card.appendChild(size);

                details.forEach(detail => {
                    const line = document.createElement("div");
                    line.className = "box-details";
                    line.textContent = detail;
                    card.appendChild(line);
                });

                const price = document.createElement("p");
                price.className = "box-price";
                price.textContent = Number(box.price_eur)
                    .toLocaleString("fr-FR", {
                        style: "currency",
                        currency: "EUR"
                    });

                card.appendChild(price);
                results.appendChild(card);
            });

        } catch (error) {
            results.textContent =
                "Impossible de charger le catalogue.";
        }
    }

    catalogForm.addEventListener("submit", event => {
        event.preventDefault();
        loadCatalog();
    });

    catalogForm.addEventListener("reset", () => {
        setTimeout(loadCatalog, 0);
    });

    loadCatalog();
}

const shippingForm = document.getElementById("shipping-form");

if (shippingForm) {
    shippingForm.addEventListener("submit", async event => {
        event.preventDefault();

        const results = document.getElementById("shipping-results");

        const params = new URLSearchParams({
            depart: document.getElementById("depart").value,
            destination: document.getElementById("destination").value,
            taille: document.getElementById("taille").value,
            poids_marchandise_kg: document.getElementById("poids").value,
            incoterm: document.getElementById("incoterm").value
        });

        const modes = {
            air: "Transport aérien",
            sea: "Transport maritime",
            rail: "Transport ferroviaire",
            road: "Transport routier"
        };

        results.textContent = "Simulation en cours...";

        try {
            const response = await fetch(`/api/simulation?${params}`);
            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "Vérifiez les informations saisies."
                );
            }

            results.replaceChildren();

            const heading = document.createElement("h2");
            heading.textContent = "Résultats de la simulation";
            results.appendChild(heading);

            const summary = document.createElement("p");
            summary.className = "shipping-summary";
            summary.textContent =
                `Carton ${data.carton.box_name} | ` +
                `Poids total : ${data.poids_total_kg} kg | ` +
                `Volume : ${data.volume_m3} m³`;
            results.appendChild(summary);

            const offers = data.offres_transport || [];

            if (offers.length === 0) {
                const empty = document.createElement("p");
                empty.textContent = "Aucune offre disponible pour ce trajet.";
                results.appendChild(empty);
            }

            offers.forEach(offer => {
                const card = document.createElement("article");
                card.className = "card transport-card";

                const info = document.createElement("div");

                const title = document.createElement("h3");
                title.textContent =
                    modes[offer.transport] || offer.transport;

                const delay = document.createElement("p");
                delay.textContent =
                    `${offer.delai_min_jours} à ${offer.delai_max_jours} jours`;

                info.append(title, delay);

                const price = document.createElement("div");
                price.className = "transport-price";
                price.textContent = Number(offer.fret_estime_eur)
                    .toLocaleString("fr-FR", {
                        style: "currency",
                        currency: "EUR"
                    });

                card.append(info, price);
                results.appendChild(card);
            });

            const note = document.createElement("p");
            note.className = "shipping-note";
            note.textContent = data.note || "";
            results.appendChild(note);

        } catch (error) {
            results.textContent = error.message;
        }
    });
}

const recommendationForm =
    document.getElementById("recommendation-form");

if (recommendationForm) {

    recommendationForm.addEventListener("submit", async event => {
        event.preventDefault();

        const results =
            document.getElementById("recommendation-results");

        const params = new URLSearchParams({
            depart: document.getElementById("depart").value,
            destination: document.getElementById("destination").value,
            taille: document.getElementById("taille").value,
            poids_marchandise_kg: document.getElementById("poids").value,
            incoterm: document.getElementById("incoterm").value,
            preference: document.getElementById("preference").value
        });

        const modes = {
            air: "Transport aérien",
            sea: "Transport maritime",
            rail: "Transport ferroviaire",
            road: "Transport routier"
        };

        results.textContent = "Analyse des offres en cours...";

        try {
            const response = await fetch(`/api/recommendation?${params}`);
            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    typeof data.detail === "string"
                        ? data.detail
                        : "Recommandation impossible."
                );
            }

            results.replaceChildren();

            if (!data.meilleure_offre) {
                results.textContent = "Aucune offre disponible pour ce trajet.";
                return;
            }

            const heading = document.createElement("h2");
            heading.textContent = "Classement des offres";
            results.appendChild(heading);

            const justification = document.createElement("p");
            justification.className = "shipping-summary";
            justification.textContent = data.justification;
            results.appendChild(justification);

            data.offres_classees.forEach((offer, index) => {
                const card = document.createElement("article");
                card.className = "card transport-card";

                if (index === 0) {
                    card.classList.add("best-offer");
                }

                const info = document.createElement("div");

                if (index === 0) {
                    const badge = document.createElement("div");
                    badge.className = "recommendation-badge";
                    badge.textContent = "OFFRE RECOMMANDÉE";
                    info.appendChild(badge);
                }

                const title = document.createElement("h3");
                title.textContent =
                    `${index + 1}. ${modes[offer.transport] || offer.transport}`;

                const delay = document.createElement("p");
                delay.textContent =
                    `${offer.delai_min_jours} à ${offer.delai_max_jours} jours`;

                const score = document.createElement("p");
                score.textContent = `Score : ${offer.score}/100`;

                info.append(title, delay, score);

                const price = document.createElement("div");
                price.className = "transport-price";
                price.textContent = Number(offer.fret_estime_eur)
                    .toLocaleString("fr-FR", {
                        style: "currency",
                        currency: "EUR"
                    });

                card.append(info, price);
                results.appendChild(card);
            });

            const note = document.createElement("p");
            note.className = "shipping-note";
            note.textContent = data.note || "";
            results.appendChild(note);

        } catch (error) {
            results.textContent = error.message;
        }
    });
}

const menuToggle = document.getElementById("menu-toggle");
const sidebar = document.getElementById("sidebar");
const menuOverlay = document.getElementById("menu-overlay");

if (menuToggle && sidebar && menuOverlay) {

    function toggleMenu(open) {
        sidebar.classList.toggle("open", open);
        menuOverlay.classList.toggle("open", open);
        sidebar.inert = !open;
        menuToggle.textContent = open ? "×" : "☰";
        menuToggle.setAttribute("aria-expanded", String(open));
        menuToggle.setAttribute(
            "aria-label",
            open ? "Fermer le menu" : "Ouvrir le menu"
        );
    }

    menuToggle.addEventListener("click", () => {
        toggleMenu(!sidebar.classList.contains("open"));
    });

    menuOverlay.addEventListener("click", () => {
        toggleMenu(false);
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") toggleMenu(false);
    });
}
