import { existsSync } from "node:fs";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { InMemoryTransport } from "@modelcontextprotocol/sdk/inMemory.js";
import type { CallToolResult } from "@modelcontextprotocol/sdk/types.js";
import { beforeEach, describe, expect, it } from "vitest";
import { creerServeur } from "../src/server.js";
import { dependancesDeTest } from "./helpers.js";

let client: Client;

beforeEach(async () => {
  const [cote_client, cote_serveur] = InMemoryTransport.createLinkedPair();
  await creerServeur(dependancesDeTest()).connect(cote_serveur);
  client = new Client({ name: "test", version: "0.0.0" });
  await client.connect(cote_client);
});

async function appeler(nom: string, args: Record<string, unknown>) {
  const resultat = (await client.callTool({ name: nom, arguments: args })) as CallToolResult;
  const texte = resultat.content[0].type === "text" ? resultat.content[0].text : "";
  return { erreur: resultat.isError === true, texte, json: () => JSON.parse(texte) };
}

describe("serveur MCP", () => {
  it("expose exactement les 5 outils prévus", async () => {
    const { tools } = await client.listTools();
    expect(tools.map((t) => t.name).sort()).toEqual([
      "chercher_prestations",
      "creer_devis",
      "creneaux_libres",
      "obtenir_prix",
      "reserver_creneau",
    ]);
  });

  it("chercher_prestations renvoie des prestations du catalogue", async () => {
    const r = await appeler("chercher_prestations", { requete: "fuite sous l'évier" });
    expect(r.erreur).toBe(false);
    expect(r.json().length).toBeGreaterThan(0);
  });

  it("obtenir_prix renvoie le prix, ou une erreur pour un code inconnu", async () => {
    expect((await appeler("obtenir_prix", { code_prestation: "DEB-02" })).json().prix_ht).toBe(130);
    const inconnu = await appeler("obtenir_prix", { code_prestation: "XXX-1" });
    expect(inconnu.erreur).toBe(true);
  });

  it("creneaux_libres puis reserver_creneau : un créneau réservé n'est plus libre", async () => {
    const libres = (
      await appeler("creneaux_libres", { du: "2025-12-08", au: "2025-12-12" })
    ).json();
    expect(libres.length).toBeGreaterThan(0);
    const id = libres[0].id;

    const reservation = await appeler("reserver_creneau", { id, client: "Mme Leroy" });
    expect(reservation.json().client).toBe("Mme Leroy");

    const apres = (await appeler("creneaux_libres", { du: "2025-12-08", au: "2025-12-12" })).json();
    expect(apres.map((c: { id: number }) => c.id)).not.toContain(id);

    const double = await appeler("reserver_creneau", { id, client: "M. Autre" });
    expect(double.erreur).toBe(true);
    expect(double.texte).toContain("déjà réservé");
  });

  it("creneaux_libres rejette une date mal formée", async () => {
    const r = await appeler("creneaux_libres", { du: "lundi", au: "2025-12-12" });
    expect(r.erreur).toBe(true);
  });

  it("creer_devis calcule le devis à partir du catalogue", async () => {
    const r = await appeler("creer_devis", {
      client: { nom: "Mme Leroy" },
      lignes: [
        { code: "DEP-Z1", quantite: 1 },
        { code: "DEB-01", quantite: 1 },
      ],
    });
    const devis = r.json();
    expect(devis.id).toBe("D-2025-0001");
    expect(devis.total_ht).toBe(145);
    expect(devis.total_ttc).toBe(159.5);
  });

  it("creer_devis génère le PDF et renvoie son chemin", async () => {
    const r = await appeler("creer_devis", {
      client: { nom: "Mme Leroy" },
      lignes: [{ code: "DEB-01", quantite: 1 }],
    });
    const devis = r.json();
    expect(devis.chemin_pdf).toMatch(/D-2025-0001\.pdf$/);
    expect(existsSync(devis.chemin_pdf)).toBe(true);
    expect(devis.avertissement_pdf).toBeUndefined();
  });

  it("creer_devis crée quand même le devis si le PDF échoue, avec un avertissement", async () => {
    const [cote_client, cote_serveur] = InMemoryTransport.createLinkedPair();
    const deps = dependancesDeTest();
    deps.genererPdf = async () => {
      throw new Error("spawn weasyprint ENOENT");
    };
    await creerServeur(deps).connect(cote_serveur);
    client = new Client({ name: "test", version: "0.0.0" });
    await client.connect(cote_client);

    const r = await appeler("creer_devis", {
      client: { nom: "Mme Leroy" },
      lignes: [{ code: "DEB-01", quantite: 1 }],
    });
    expect(r.erreur).toBe(false);
    expect(r.json().chemin_pdf).toBeNull();
    expect(r.json().avertissement_pdf).toContain("weasyprint ENOENT");
  });

  it("numérote les devis à la suite malgré les fichiers PDF et HTML", async () => {
    const args = { client: { nom: "A" }, lignes: [{ code: "DEB-01", quantite: 1 }] };
    expect((await appeler("creer_devis", args)).json().id).toBe("D-2025-0001");
    expect((await appeler("creer_devis", args)).json().id).toBe("D-2025-0002");
  });

  it("creer_devis n'accepte pas de prix fourni par l'appelant", async () => {
    const r = await appeler("creer_devis", {
      client: { nom: "Mme Leroy" },
      lignes: [{ code: "DEB-01", quantite: 1, prix_ht: 1 }],
    });
    expect(r.json().total_ht).toBe(110);
  });

  it("creer_devis refuse un code absent du catalogue", async () => {
    const r = await appeler("creer_devis", {
      client: { nom: "Mme Leroy" },
      lignes: [{ code: "PAC-01", quantite: 1 }],
    });
    expect(r.erreur).toBe(true);
    expect(r.texte).toContain("PAC-01");
  });
});
