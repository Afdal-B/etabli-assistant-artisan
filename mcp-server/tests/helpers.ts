import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { Agenda, ecrireAgenda, genererCreneaux } from "../src/agenda.js";
import { chargerCatalogue } from "../src/catalogue.js";
import { RegistreDevis } from "../src/devis.js";
import type { Dependances } from "../src/server.js";

export const donnees = chargerCatalogue(
  join(import.meta.dirname, "..", "..", "data", "catalogue.json"),
);

export function dependancesDeTest(): Dependances {
  const dossier = mkdtempSync(join(tmpdir(), "mcp-test-"));
  const cheminAgenda = join(dossier, "agenda.sqlite");
  ecrireAgenda(cheminAgenda, genererCreneaux("2025-12-08"));
  return {
    catalogue: donnees.prestations,
    artisan: donnees.artisan,
    agenda: new Agenda(cheminAgenda),
    registre: new RegistreDevis(join(dossier, "devis")),
    genererPdf: async (html, chemin) => writeFileSync(chemin, html),
    maintenant: () => new Date(2025, 11, 9),
  };
}
