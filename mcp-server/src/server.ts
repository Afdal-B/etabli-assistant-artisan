import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import type { CallToolResult } from "@modelcontextprotocol/sdk/types.js";
import { z } from "zod";
import type { Agenda } from "./agenda.js";
import { type Artisan, chercherPrestations, obtenirPrix, type Prestation } from "./catalogue.js";
import { calculerDevis, type Devis, type RegistreDevis } from "./devis.js";
import { htmlDevis } from "./pdf.js";

export interface Dependances {
  catalogue: Prestation[];
  artisan: Artisan;
  agenda: Agenda;
  registre: RegistreDevis;
  genererPdf: (html: string, cheminPdf: string) => Promise<void>;
  maintenant: () => Date;
}

const date = z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Format attendu : AAAA-MM-JJ");

export function creerServeur(deps: Dependances): McpServer {
  const serveur = new McpServer({ name: "plomberie-durand", version: "1.0.0" });

  serveur.registerTool(
    "chercher_prestations",
    {
      description:
        "Recherche par mots-clés dans le catalogue (ex. « fuite évier », « débouchage WC »). " +
        "Renvoie au plus 5 prestations : code, libellé, unité, prix HT, taux de TVA. " +
        "Liste vide : la prestation n'est probablement pas proposée.",
      inputSchema: { requete: z.string().min(1) },
    },
    async ({ requete }) => ok(chercherPrestations(deps.catalogue, requete)),
  );

  serveur.registerTool(
    "obtenir_prix",
    {
      description: "Renvoie la prestation du catalogue qui a exactement ce code.",
      inputSchema: { code_prestation: z.string().min(1).describe("ex. FUI-03") },
    },
    async ({ code_prestation }) => {
      const prestation = obtenirPrix(deps.catalogue, code_prestation);
      return prestation ? ok(prestation) : erreur(`Code inconnu : ${code_prestation}.`);
    },
  );

  serveur.registerTool(
    "creneaux_libres",
    {
      description: "Liste les créneaux de visite libres (2 h) entre deux dates incluses.",
      inputSchema: { du: date, au: date },
    },
    async ({ du, au }) => ok(deps.agenda.creneauxLibres(du, au)),
  );

  serveur.registerTool(
    "reserver_creneau",
    {
      description: "Réserve un créneau libre pour un client. Échoue si le créneau est déjà pris.",
      inputSchema: { id: z.number().int(), client: z.string().min(1) },
    },
    async ({ id, client }) => {
      try {
        return ok(deps.agenda.reserverCreneau(id, client));
      } catch (e) {
        return erreur(message(e));
      }
    },
  );

  serveur.registerTool(
    "creer_devis",
    {
      description:
        "Crée un devis et son PDF à partir de codes du catalogue et de quantités. Les prix " +
        "viennent toujours du catalogue. Un code inconnu fait échouer la création.",
      inputSchema: {
        client: z.object({ nom: z.string().min(1), email: z.string().optional() }),
        lignes: z.array(z.object({ code: z.string(), quantite: z.number().positive() })).min(1),
      },
    },
    async ({ client, lignes }) => {
      const quand = deps.maintenant();
      let devis: Devis;
      try {
        devis = calculerDevis(deps.catalogue, client, lignes, deps.registre.prochainId(quand), quand);
      } catch (e) {
        return erreur(message(e));
      }
      try {
        const chemin = deps.registre.cheminPdf(devis.id);
        await deps.genererPdf(htmlDevis(devis, deps.artisan), chemin);
        devis.chemin_pdf = chemin;
      } catch (e) {
        devis.avertissement_pdf = `PDF non généré : ${message(e)}`;
      }
      deps.registre.enregistrer(devis);
      return ok(devis);
    },
  );

  return serveur;
}

function ok(donnees: unknown): CallToolResult {
  return { content: [{ type: "text", text: JSON.stringify(donnees) }] };
}

function erreur(texte: string): CallToolResult {
  return { content: [{ type: "text", text: texte }], isError: true };
}

const message = (e: unknown) => (e instanceof Error ? e.message : String(e));
