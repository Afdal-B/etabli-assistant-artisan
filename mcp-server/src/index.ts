import { existsSync } from "node:fs";
import { join } from "node:path";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { Agenda, ecrireAgenda, genererCreneaux, lundiDeLaSemaine } from "./agenda.js";
import { chargerCatalogue } from "./catalogue.js";
import { DATA_DIR } from "./config.js";
import { RegistreDevis } from "./devis.js";
import { creerAppHttp } from "./http.js";
import { genererPdfWeasyprint } from "./pdf.js";
import { creerServeur, type Dependances } from "./server.js";

const cheminAgenda = join(DATA_DIR, "agenda.sqlite");
if (!existsSync(cheminAgenda)) {
  ecrireAgenda(cheminAgenda, genererCreneaux(lundiDeLaSemaine(new Date())));
  console.error(`Agenda absent : nouvel agenda généré dans ${cheminAgenda}`);
}

const { artisan, prestations } = chargerCatalogue(join(DATA_DIR, "catalogue.json"));
const deps: Dependances = {
  catalogue: prestations,
  artisan,
  agenda: new Agenda(cheminAgenda),
  registre: new RegistreDevis(join(DATA_DIR, "devis")),
  genererPdf: genererPdfWeasyprint,
  maintenant: () => new Date(),
};

if (process.argv.includes("--stdio")) {
  await creerServeur(deps).connect(new StdioServerTransport());
} else {
  creerAppHttp(deps).listen(3001, () => console.error("Serveur MCP : http://localhost:3001/mcp"));
}
