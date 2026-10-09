import { readFileSync } from "node:fs";

export interface Prestation {
  code: string;
  categorie: string;
  libelle: string;
  unite: string;
  prix_ht: number;
  tva: number;
}

export interface Artisan {
  nom: string;
  metier: string;
  adresse: string;
  siret: string;
  telephone: string;
  email: string;
}

export function chargerCatalogue(chemin: string): { artisan: Artisan; prestations: Prestation[] } {
  return JSON.parse(readFileSync(chemin, "utf-8"));
}

export function obtenirPrix(catalogue: Prestation[], code: string): Prestation | undefined {
  return catalogue.find((p) => p.code === code.trim().toUpperCase());
}

const MOTS_VIDES = new Set([
  "au", "aux", "avec", "dans", "de", "des", "du", "en", "et", "la", "le", "les",
  "ma", "mes", "mon", "par", "pour", "sous", "sur", "un", "une",
]);

function racines(texte: string): Set<string> {
  const mots = texte
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .split(/[^a-z0-9]+/)
    .filter((m) => m.length > 1 && !MOTS_VIDES.has(m));
  return new Set(mots.map((m) => m.slice(0, 5)));
}

export function chercherPrestations(catalogue: Prestation[], requete: string): Prestation[] {
  const recherches = racines(requete);
  return catalogue
    .map((prestation) => {
      const mots = racines(`${prestation.libelle} ${prestation.categorie}`);
      return { prestation, score: [...recherches].filter((m) => mots.has(m)).length };
    })
    .filter((r) => r.score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, 5)
    .map((r) => r.prestation);
}
