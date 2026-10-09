import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { calculerDevis } from "../src/devis.js";
import { genererPdfWeasyprint, htmlDevis } from "../src/pdf.js";
import { donnees } from "./helpers.js";

const { artisan, prestations: catalogue } = donnees;
const date = new Date(2025, 11, 10);
const sansEspaces = (texte: string) => texte.replace(/\s/g, " ");

const petitDevis = calculerDevis(
  catalogue,
  { nom: "Mme Leroy", email: "leroy@example.com" },
  [
    { code: "DEP-Z1", quantite: 1 },
    { code: "FUI-04", quantite: 1 },
  ],
  "D-2025-0007",
  date,
);

describe("htmlDevis", () => {
  const html = sansEspaces(htmlDevis(petitDevis, artisan));

  it("contient les mentions du devis : numéro, date, validité, artisan, client", () => {
    expect(html).toContain("Devis n° D-2025-0007");
    expect(html).toContain("Date : 10/12/2025");
    expect(html).toContain("Valable jusqu'au : 09/01/2026 (30 jours)");
    expect(html).toContain("SIRET");
    expect(html).toContain("Mme Leroy");
    expect(html).toContain("Bon pour accord");
  });

  it("affiche les lignes et les totaux HT, TVA et TTC au format français", () => {
    expect(html).toContain("Remplacement de siphon d'évier ou de lavabo");
    expect(html).toContain("120,00 €");
    expect(html).toContain("TVA 10 %");
    expect(html).toContain("12,00 €");
    expect(html).toContain("132,00 €");
  });

  it("n'exige pas d'acompte sous 500 € TTC, mais 30 % au-delà", () => {
    expect(html).toContain("Aucun acompte");
    const gros = calculerDevis(catalogue, { nom: "M. Roy" }, [{ code: "CHF-02", quantite: 1 }], "D", date);
    expect(sansEspaces(htmlDevis(gros, artisan))).toContain("Acompte de 30 % à la signature : <strong>194,70 €");
  });

  it("échappe le HTML venu du client", () => {
    const piege = calculerDevis(
      catalogue,
      { nom: "<script>alert(1)</script>" },
      [{ code: "DIAG-01", quantite: 1 }],
      "D",
      date,
    );
    const rendu = htmlDevis(piege, artisan);
    expect(rendu).not.toContain("<script>");
    expect(rendu).toContain("&lt;script&gt;");
  });
});

const weasyprintPresent = spawnSync("weasyprint", ["--version"]).status === 0;

describe.skipIf(!weasyprintPresent)("genererPdfWeasyprint (nécessite WeasyPrint)", () => {
  it("produit un vrai fichier PDF", async () => {
    const pdf = join(mkdtempSync(join(tmpdir(), "pdf-")), "D-2025-0007.pdf");
    await genererPdfWeasyprint(htmlDevis(petitDevis, artisan), pdf);
    expect(readFileSync(pdf).subarray(0, 5).toString()).toBe("%PDF-");
  });
});
