// --- Outils communs à toutes les pages ---

const PAYS = {
    China: "Chine",
    France: "France",
    Germany: "Allemagne",
    Turkey: "Turquie",
    USA: "États-Unis"
};

const TRANSPORTS = {
    air: "Transport aérien",
    sea: "Transport maritime",
    rail: "Transport ferroviaire",
    road: "Transport routier"
};

// Appelle le serveur et renvoie sa réponse, ou une erreur avec un message lisible.
async function appeler(url, options) {
    let response;

    try {
        response = await fetch(url, options);
    } catch {
        throw new Error("Le site ne répond pas. Vérifiez votre connexion.");
    }

    if (response.status === 204) return null;

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : "Le service a rencontré un problème. Réessayez."
        );
    }

    return data;
}

function creer(balise, classe, texte = "") {
    const element = document.createElement(balise);
    element.className = classe;
    element.textContent = texte;
    return element;
}

function nombre(valeur, decimales = 3) {
    return Number(valeur).toLocaleString("fr-FR", {
        maximumFractionDigits: decimales
    });
}

function euros(valeur) {
    return Number(valeur).toLocaleString("fr-FR", {
        style: "currency",
        currency: "EUR"
    });
}

// Bloque le bouton pendant l'envoi : deux clics rapides ne font qu'une demande.
function surEnvoi(form, action) {
    form.addEventListener("submit", async event => {
        event.preventDefault();

        const bouton = form.querySelector("button[type=submit]");
        bouton.disabled = true;

        try {
            await action();
        } finally {
            bouton.disabled = false;
        }
    });
}


// --- Calculateur ---

const packingForm = document.getElementById("packing-form");

if (packingForm) {
    const champ = id => document.getElementById(id);
    const message = champ("packing-message");

    async function chercherCartons(dimensions, poids) {
        const data = await appeler("/api/suggestions?" + new URLSearchParams({
            ...dimensions,
            poids_marchandise_kg: poids
        }));

        champ("cartons-liste").replaceChildren(
            ...data.cartons_suggeres.map((carton, index) => creer(
                "div",
                index === 0 ? "carton carton-conseille" : "carton",
                `${carton.box_name} : ${euros(carton.price_eur)}` +
                (index === 0 ? ", le moins cher" : "")
            ))
        );

        if (data.cartons_suggeres.length === 0) {
            champ("cartons-liste").textContent =
                "Aucun carton du catalogue ne convient : objet trop grand ou trop lourd.";
        }

        champ("cartons").hidden = false;
    }

    surEnvoi(packingForm, async () => {
        const dimensions = {
            longueur_cm: champ("longueur").value,
            largeur_cm: champ("largeur").value,
            hauteur_cm: champ("hauteur").value
        };

        message.hidden = true;
        champ("cartons").hidden = true;

        try {
            const data = await appeler("/api/volume?" + new URLSearchParams(dimensions));

            champ("volume").textContent = nombre(data.volume);
            champ("volume-m3").textContent = nombre(data.volume_m3, 9);
            champ("poids-volumetrique").textContent = nombre(data.poids_volumetrique_kg);

            if (champ("poids").value) {
                await chercherCartons(dimensions, champ("poids").value);
            }
        } catch (error) {
            message.textContent = error.message;
            message.hidden = false;
        }
    });
}


// --- Catalogue ---

const catalogForm = document.getElementById("catalog-form");

if (catalogForm) {
    const results = document.getElementById("catalog-results");
    const count = document.getElementById("catalog-count");

    function carteCarton(box) {
        const card = creer("article", "card");

        card.append(
            creer("div", "box-size", box.box_name),
            creer("div", "box-details", `${box.length_cm} × ${box.width_cm} × ${box.height_cm} cm`),
            creer("div", "box-details", `Poids à vide : ${nombre(box.empty_weight_kg)} kg`),
            creer("div", "box-details", `Charge maximale : ${nombre(box.max_load_kg)} kg`),
            creer("div", "box-details",
                box.material === "Single wall" ? "Simple cannelure" : "Double cannelure"),
            creer("p", "box-price", euros(box.price_eur))
        );

        return card;
    }

    async function loadCatalog() {
        const params = new URLSearchParams();
        const prix = document.getElementById("prix-max").value;
        const poids = document.getElementById("poids-min").value;

        if (prix) params.set("prix_max_eur", prix);
        if (poids) params.set("poids_marchandise_kg", poids);

        results.textContent = "Chargement...";

        try {
            const boxes = await appeler(`/api/boxes?${params}`);

            count.textContent = `${boxes.length} emballage(s) disponible(s)`;

            if (boxes.length === 0) {
                results.textContent = "Aucun emballage ne correspond à vos critères.";
            } else {
                results.replaceChildren(...boxes.map(carteCarton));
            }
        } catch (error) {
            count.textContent = "Emballages disponibles";
            results.textContent = error.message;
        }
    }

    surEnvoi(catalogForm, loadCatalog);
    catalogForm.addEventListener("reset", () => setTimeout(loadCatalog, 0));
    loadCatalog();
}


// --- Simulation et recommandation ---

// Ne propose que les trajets qui ont au moins une offre.
async function remplirTrajets(results) {
    const depart = document.getElementById("depart");
    const destination = document.getElementById("destination");

    const options = pays => [...new Set(pays)].map(p => new Option(PAYS[p] || p, p));

    try {
        const trajets = await appeler("/api/trajets");

        const remplirDestinations = () => destination.replaceChildren(...options(
            trajets.filter(t => t.depart === depart.value).map(t => t.destination)
        ));

        depart.replaceChildren(...options(trajets.map(t => t.depart)));
        depart.addEventListener("change", remplirDestinations);
        remplirDestinations();
    } catch (error) {
        results.replaceChildren(creer("p", "message", error.message));
    }
}

function lireExpedition() {
    const valeur = id => document.getElementById(id).value;

    return {
        depart: valeur("depart"),
        destination: valeur("destination"),
        taille: valeur("taille"),
        poids_marchandise_kg: valeur("poids"),
        incoterm: valeur("incoterm")
    };
}

// Affiche une offre, avec un bouton pour l'enregistrer comme expédition.
function carteOffre(offre, demande, { rang = 0, recommandee = false } = {}) {
    const card = creer("article", "card transport-card");
    const info = creer("div", "");
    const droite = creer("div", "transport-choix");
    const choisir = creer("button", "secondary-button choisir", "Choisir cette offre");

    if (recommandee) {
        card.classList.add("best-offer");
        info.append(creer("div", "recommendation-badge", "OFFRE RECOMMANDÉE"));
    }

    info.append(
        creer("h3", "", (rang ? `${rang}. ` : "") + (TRANSPORTS[offre.transport] || offre.transport)),
        creer("p", "", `${offre.delai_min_jours} à ${offre.delai_max_jours} jours`)
    );

    if (offre.score !== undefined) {
        info.append(creer("p", "", `Score équilibré : ${nombre(offre.score)}/100`));
    }

    choisir.type = "button";
    choisir.addEventListener("click", async () => {
        const boutons = document.querySelectorAll(".choisir");
        boutons.forEach(b => b.disabled = true);

        try {
            const expedition = await appeler("/api/expeditions", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ ...demande, transport: offre.transport })
            });

            const lien = creer("a", "link", "Voir le suivi →");
            lien.href = "/tracking";

            boutons.forEach(b => b !== choisir && b.remove());
            choisir.replaceWith(
                creer("p", "confirmation", `Expédition n° ${expedition.numero} enregistrée`),
                lien
            );
        } catch (error) {
            boutons.forEach(b => b.disabled = false);
            choisir.textContent = "Réessayer";
            droite.querySelector(".message")?.remove();
            droite.append(creer("p", "message", error.message));
        }
    });

    droite.append(creer("div", "transport-price", euros(offre.fret_estime_eur)), choisir);
    card.append(info, droite);
    return card;
}

function resume(data) {
    return creer("p", "shipping-summary",
        `Carton ${data.carton.box_name} | ` +
        `Poids total : ${nombre(data.poids_total_kg)} kg | ` +
        `Fret payé par : ${data.fret_paye_par}`);
}

const shippingForm = document.getElementById("shipping-form");

if (shippingForm) {
    const results = document.getElementById("shipping-results");
    remplirTrajets(results);

    surEnvoi(shippingForm, async () => {
        const demande = lireExpedition();
        results.textContent = "Simulation en cours...";

        try {
            const data = await appeler("/api/simulation?" + new URLSearchParams(demande));

            results.replaceChildren(
                creer("h2", "", "Résultats de la simulation"),
                resume(data),
                ...data.offres_transport.map(offre => carteOffre(offre, demande)),
                creer("p", "shipping-note", data.note)
            );
        } catch (error) {
            results.replaceChildren(creer("p", "message", error.message));
        }
    });
}

const recommendationForm = document.getElementById("recommendation-form");

if (recommendationForm) {
    const results = document.getElementById("recommendation-results");
    remplirTrajets(results);

    surEnvoi(recommendationForm, async () => {
        const demande = lireExpedition();
        results.textContent = "Analyse des offres en cours...";

        try {
            const data = await appeler("/api/recommendation?" + new URLSearchParams({
                ...demande,
                preference: document.getElementById("preference").value
            }));

            results.replaceChildren(
                creer("h2", "", "Classement des offres"),
                creer("p", "justification", data.justification),
                resume(data),
                ...data.offres_classees.map((offre, index) => carteOffre(
                    offre, demande, { rang: index + 1, recommandee: index === 0 }
                )),
                creer("p", "shipping-note", data.note)
            );
        } catch (error) {
            results.replaceChildren(creer("p", "message", error.message));
        }
    });
}


// --- Suivi ---

const tracking = document.getElementById("tracking");

if (tracking) {
    const champ = id => document.getElementById(id);
    const message = champ("tracking-message");
    const MAX_AFFICHEES = 50;
    const annulations = new Set();

    const jour = new Intl.DateTimeFormat("fr-FR", {
        day: "numeric", month: "long", year: "numeric"
    });

    function arrivee(expedition) {
        const date = jours => {
            const d = new Date(expedition.creee_le);
            d.setDate(d.getDate() + jours);
            return d;
        };

        return jour.formatRange(
            date(expedition.delai_min_jours),
            date(expedition.delai_max_jours)
        );
    }

    function ligneTransport(t) {
        const ligne = creer("div", "repartition");
        const barre = creer("div", "barre");
        const rempli = creer("div", "barre-remplie");

        rempli.style.width = `${t.part_pct}%`;
        barre.append(rempli);
        ligne.append(
            creer("span", "", TRANSPORTS[t.transport] || t.transport),
            barre,
            creer("span", "repartition-valeur",
                `${t.nombre} (${t.part_pct} %), ${euros(t.fret_moyen_eur)} en moyenne`)
        );

        return ligne;
    }

    async function annuler(numero) {
        if (!confirm(`Annuler l'expédition n° ${numero} ?`)) return;

        // Le suivi se met à jour par un événement : en attendant, le bouton reste bloqué.
        annulations.add(numero);

        try {
            await appeler(`/api/expeditions/${numero}`, { method: "DELETE" });
            setTimeout(actualiser, 500);
        } catch (error) {
            annulations.delete(numero);
            alert(error.message);
        }
        actualiser();
    }

    function carteExpedition(e) {
        const card = creer("article", "card transport-card");
        const info = creer("div", "");
        const droite = creer("div", "transport-choix");

        info.append(
            creer("h3", "", `N° ${e.numero} : ${PAYS[e.depart] || e.depart} → ${PAYS[e.destination] || e.destination}`),
            creer("p", "", `${TRANSPORTS[e.transport] || e.transport}, carton ${e.taille}, ${nombre(e.poids_total_kg)} kg`),
            creer("p", "", e.annulee ? "Annulée" : `Arrivée prévue : ${arrivee(e)}`)
        );

        droite.append(creer("div", "transport-price", euros(e.fret_eur)));

        if (e.annulee) {
            card.classList.add("annulee");
        } else {
            const bouton = creer("button", "secondary-button", "Annuler");
            bouton.type = "button";
            bouton.disabled = annulations.has(e.numero);
            bouton.addEventListener("click", () => annuler(e.numero));
            droite.append(bouton);
        }

        card.append(info, droite);
        return card;
    }

    let dernier = "";

    async function actualiser() {
        try {
            const data = await appeler("/api/suivi");
            const { statistiques: stats, expeditions } = data;

            message.hidden = expeditions.length > 0;
            message.textContent =
                "Aucune expédition pour l'instant. Simulez un transport, puis choisissez une offre.";
            tracking.hidden = expeditions.length === 0;

            // Rien de neuf : on ne redessine pas, pour ne pas gêner un clic.
            const etat = JSON.stringify([data, [...annulations]]);
            if (etat === dernier) return;
            dernier = etat;

            champ("stat-nombre").textContent = nombre(stats.nombre);
            champ("stat-fret").textContent = euros(stats.fret_total_eur);
            champ("stat-delai").textContent = `${stats.delai_moyen_jours} jours`;

            champ("tracking-transports").replaceChildren(
                ...stats.par_transport.map(ligneTransport)
            );
            if (stats.par_transport.length === 0) {
                champ("tracking-transports").textContent = "Toutes les expéditions ont été annulées.";
            }

            champ("tracking-liste").replaceChildren(
                ...expeditions.slice(0, MAX_AFFICHEES).map(carteExpedition)
            );
            if (expeditions.length > MAX_AFFICHEES) {
                champ("tracking-liste").append(creer("p", "shipping-note",
                    `Les ${MAX_AFFICHEES} plus récentes sont affichées, sur ${expeditions.length}.`));
            }
        } catch (error) {
            message.textContent = error.message;
            message.hidden = false;
        }
    }

    actualiser();
    setInterval(() => document.hidden || actualiser(), 3000);
}


// --- Menu ---

const menuToggle = document.getElementById("menu-toggle");
const sidebar = document.getElementById("sidebar");
const menuOverlay = document.getElementById("menu-overlay");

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

menuOverlay.addEventListener("click", () => toggleMenu(false));

document.addEventListener("keydown", event => {
    if (event.key === "Escape") toggleMenu(false);
});
