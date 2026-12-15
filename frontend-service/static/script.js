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
