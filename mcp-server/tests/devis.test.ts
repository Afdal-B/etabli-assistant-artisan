import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { calculerDevis, RegistreDevis } from "../src/devis.js";
import { donnees } from "./helpers.js";

const catalogue = donnees.prestations;
const client = { nom: "Mme Leroy", email: "leroy@example.com" };
const date = new Date(2025, 11, 9);

describe("calculerDevis", () => {
  it("reprend les prix du catalogue et calcule HT, TVA et TTC", () => {
    const devis = calculerDevis(
      catalogue,
      client,
      [
        { code: "DEP-Z1", quantite: 1 },
        { code: "FUI-05", quantite: 2 },
        { code: "FOU-01", quantite: 2 },
      ],
      "D-2025-0001",
      date,
    );
    expect(devis.lignes.map((l) => l.total_ht)).toEqual([35, 90, 24]);
    expect(devis.total_ht).toBe(149);
    expect(devis.tva).toEqual([
      { taux: 10, montant: 12.5 },
      { taux: 20, montant: 4.8 },
    ]);
    expect(devis.total_ttc).toBe(166.3);
  });

  it("est valable 30 jours", () => {
    const devis = calculerDevis(catalogue, client, [{ code: "DIAG-01", quantite: 1 }], "D", date);
    expect(devis.date).toBe("2025-12-09");
    expect(devis.valable_jusqu_au).toBe("2026-01-08");
  });

  it("arrondit au centime les quantités décimales", () => {
    const devis = calculerDevis(catalogue, client, [{ code: "SAN-08", quantite: 2.5 }], "D", date);
    expect(devis.total_ht).toBe(45);
    expect(devis.total_ttc).toBe(49.5);
  });

  it("refuse tout code absent du catalogue", () => {
    expect(() =>
      calculerDevis(
        catalogue,
        client,
        [
          { code: "FUI-03", quantite: 1 },
          { code: "PAC-01", quantite: 1 },
        ],
        "D",
        date,
      ),
    ).toThrow("Codes absents du catalogue : PAC-01");
  });

  it("refuse un devis vide", () => {
    expect(() => calculerDevis(catalogue, client, [], "D", date)).toThrow();
  });
});

describe("RegistreDevis", () => {
  it("numérote les devis à la suite et les enregistre en JSON", () => {
    const dossier = mkdtempSync(join(tmpdir(), "devis-"));
    const registre = new RegistreDevis(dossier);
    const id1 = registre.prochainId(date);
    expect(id1).toBe("D-2025-0001");
    registre.enregistrer(calculerDevis(catalogue, client, [{ code: "DIAG-01", quantite: 1 }], id1, date));
    expect(registre.prochainId(date)).toBe("D-2025-0002");
    const relu = JSON.parse(readFileSync(join(dossier, "D-2025-0001.json"), "utf-8"));
    expect(relu.total_ht).toBe(60);
  });
});
