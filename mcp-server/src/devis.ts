import { mkdirSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { obtenirPrix, type Prestation } from "./catalogue.js";

export interface LigneDevis {
  code: string;
  libelle: string;
  unite: string;
  quantite: number;
  prix_unitaire_ht: number;
  tva: number;
  total_ht: number;
}

export interface Devis {
  id: string;
  date: string;
  valable_jusqu_au: string;
  client: { nom: string; email?: string };
  lignes: LigneDevis[];
  total_ht: number;
  tva: { taux: number; montant: number }[];
  total_ttc: number;
  chemin_pdf: string | null;
  avertissement_pdf?: string;
}

const VALIDITE_JOURS = 30;

const centimes = (euros: number) => Math.round(euros * 100);
const somme = (nombres: number[]) => nombres.reduce((a, b) => a + b, 0);

export function calculerDevis(
  catalogue: Prestation[],
  client: Devis["client"],
  demandes: { code: string; quantite: number }[],
  id: string,
  date: Date,
): Devis {
  if (demandes.length === 0) throw new Error("Un devis doit contenir au moins une ligne.");
  const inconnus = demandes.filter((d) => !obtenirPrix(catalogue, d.code)).map((d) => d.code);
  if (inconnus.length > 0) {
    throw new Error(`Codes absents du catalogue : ${inconnus.join(", ")}. Aucun devis créé.`);
  }

  const lignes = demandes.map(({ code, quantite }): LigneDevis => {
    const p = obtenirPrix(catalogue, code) as Prestation;
    return {
      code: p.code,
      libelle: p.libelle,
      unite: p.unite,
      quantite,
      prix_unitaire_ht: p.prix_ht,
      tva: p.tva,
      total_ht: Math.round(centimes(p.prix_ht) * quantite) / 100,
    };
  });

  const taux = [...new Set(lignes.map((l) => l.tva))].sort((a, b) => a - b);
  const tva = taux.map((t) => {
    const ht = somme(lignes.filter((l) => l.tva === t).map((l) => centimes(l.total_ht)));
    return { taux: t, montant: Math.round((ht * t) / 100) / 100 };
  });
  const totalHt = somme(lignes.map((l) => centimes(l.total_ht)));
  const totalTva = somme(tva.map((t) => centimes(t.montant)));

  const validite = new Date(date);
  validite.setDate(validite.getDate() + VALIDITE_JOURS);

  return {
    id,
    date: jour(date),
    valable_jusqu_au: jour(validite),
    client,
    lignes,
    total_ht: totalHt / 100,
    tva,
    total_ttc: (totalHt + totalTva) / 100,
    chemin_pdf: null,
  };
}

export class RegistreDevis {
  constructor(private readonly dossier: string) {
    mkdirSync(dossier, { recursive: true });
  }

  prochainId(date: Date): string {
    const prefixe = `D-${date.getFullYear()}-`;
    const existants = readdirSync(this.dossier).filter(
      (f) => f.startsWith(prefixe) && f.endsWith(".json"),
    );
    return `${prefixe}${String(existants.length + 1).padStart(4, "0")}`;
  }

  cheminPdf(id: string): string {
    return join(this.dossier, `${id}.pdf`);
  }

  enregistrer(devis: Devis): void {
    writeFileSync(join(this.dossier, `${devis.id}.json`), JSON.stringify(devis, null, 2));
  }
}

function jour(date: Date): string {
  const deux = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${deux(date.getMonth() + 1)}-${deux(date.getDate())}`;
}
