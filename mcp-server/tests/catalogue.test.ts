import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { chercherPrestations, obtenirPrix } from "../src/catalogue.js";
import { donnees } from "./helpers.js";

const catalogue = donnees.prestations;
const codes = (requete: string) => chercherPrestations(catalogue, requete).map((p) => p.code);

describe("catalogue", () => {
  it("a des codes uniques, des prix positifs et une TVA de 10 % ou 20 %", () => {
    expect(new Set(catalogue.map((p) => p.code)).size).toBe(catalogue.length);
    for (const p of catalogue) {
      expect(p.prix_ht, p.code).toBeGreaterThan(0);
      expect([10, 20], p.code).toContain(p.tva);
    }
  });

  it("annonce les mêmes frais que les documents de l'artisan", () => {
    const zone = readFileSync(
      join(import.meta.dirname, "..", "..", "data", "docs", "zone-intervention.md"),
      "utf-8",
    );
    for (const code of ["DEP-Z1", "DEP-Z2", "URG-MAJ"]) {
      const prix = obtenirPrix(catalogue, code)?.prix_ht.toFixed(2).replace(".", ",");
      expect(zone).toContain(`${prix} € HT`);
    }
  });
});

describe("chercherPrestations", () => {
  it("trouve les prestations malgré accents, majuscules et pluriels", () => {
    expect(codes("Débouchage WC")[0]).toBe("DEB-02");
    expect(codes("fuites")).toContain("FUI-01");
    expect(codes("RADIATEURS")).toContain("CHF-05");
  });

  it("classe d'abord la prestation qui partage le plus de mots", () => {
    expect(codes("remplacement groupe de sécurité chauffe-eau")[0]).toBe("CEA-02");
  });

  it("renvoie au plus 5 résultats", () => {
    expect(codes("pose").length).toBe(5);
  });

  it("renvoie une liste vide pour une prestation absente du catalogue", () => {
    expect(codes("pompe à chaleur")).toEqual([]);
    expect(codes("adoucisseur")).toEqual([]);
  });
});

describe("obtenirPrix", () => {
  it("renvoie la prestation exacte, code insensible à la casse", () => {
    expect(obtenirPrix(catalogue, "fui-03")?.prix_ht).toBe(90);
    expect(obtenirPrix(catalogue, "XXX-99")).toBeUndefined();
  });
});
