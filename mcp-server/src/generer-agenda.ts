import { join } from "node:path";
import { parseArgs } from "node:util";
import { ecrireAgenda, genererCreneaux, lundiDeLaSemaine } from "./agenda.js";
import { DATA_DIR } from "./config.js";

const { values } = parseArgs({ options: { debut: { type: "string" } } });
const debut = values.debut ?? lundiDeLaSemaine(new Date());
const chemin = join(DATA_DIR, "agenda.sqlite");
const creneaux = genererCreneaux(debut);
ecrireAgenda(chemin, creneaux);
const libres = creneaux.filter((c) => c.client === null).length;
console.log(`Agenda écrit dans ${chemin} : ${creneaux.length} créneaux dès le ${debut}, ${libres} libres.`);
