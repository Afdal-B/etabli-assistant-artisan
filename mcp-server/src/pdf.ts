import { execFile } from "node:child_process";
import { writeFileSync } from "node:fs";
import { promisify } from "node:util";
import type { Artisan } from "./catalogue.js";
import type { Devis } from "./devis.js";

const SEUIL_ACOMPTE_TTC = 500;
const TAUX_ACOMPTE = 0.3;

export async function genererPdfWeasyprint(html: string, cheminPdf: string): Promise<void> {
  const cheminHtml = cheminPdf.replace(/\.pdf$/, ".html");
  writeFileSync(cheminHtml, html);
  await promisify(execFile)("weasyprint", [cheminHtml, cheminPdf], { timeout: 60_000 });
}

const euros = (n: number) =>
  new Intl.NumberFormat("fr-FR", { style: "currency", currency: "EUR" }).format(n);
const nombre = (n: number) => new Intl.NumberFormat("fr-FR").format(n);
const dateFr = (iso: string) => iso.split("-").reverse().join("/");

function echapper(texte: string): string {
  return texte
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function htmlDevis(devis: Devis, artisan: Artisan): string {
  const lignes = devis.lignes
    .map(
      (l) => `
        <tr>
          <td class="code">${echapper(l.code)}</td>
          <td>${echapper(l.libelle)}</td>
          <td class="n">${nombre(l.quantite)} ${echapper(l.unite)}</td>
          <td class="n">${euros(l.prix_unitaire_ht)}</td>
          <td class="n">${l.tva} %</td>
          <td class="n">${euros(l.total_ht)}</td>
        </tr>`,
    )
    .join("");

  const tva = devis.tva
    .map((t) => `<tr><td>TVA ${t.taux} %</td><td class="n">${euros(t.montant)}</td></tr>`)
    .join("");

  const acompte =
    devis.total_ttc >= SEUIL_ACOMPTE_TTC
      ? `Acompte de 30 % à la signature : <strong>${euros(
          Math.round(devis.total_ttc * TAUX_ACOMPTE * 100) / 100,
        )}</strong>. Solde à la fin de l'intervention.`
      : `Aucun acompte (devis inférieur à ${euros(SEUIL_ACOMPTE_TTC)} TTC) : paiement à la fin de l'intervention.`;

  const client = devis.client;
  return `<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<title>Devis ${echapper(devis.id)}</title>
<style>
  @page { size: A4; margin: 18mm 16mm; }
  body { font-family: "DejaVu Sans", Arial, sans-serif; font-size: 9.5pt; color: #222; }
  header { display: flex; justify-content: space-between; margin-bottom: 10mm; }
  h1 { font-size: 16pt; margin: 0 0 2mm; color: #1d4e89; white-space: nowrap; }
  .artisan strong { font-size: 12pt; }
  .bloc { border: 1px solid #ccc; padding: 3mm 4mm; border-radius: 2mm; }
  .client { width: 45%; margin-left: auto; margin-bottom: 8mm; }
  table { width: 100%; border-collapse: collapse; }
  .lignes th { background: #1d4e89; color: white; text-align: left; padding: 2mm; }
  .lignes td { border-bottom: 1px solid #ddd; padding: 2mm; vertical-align: top; }
  .n, .code { text-align: right; white-space: nowrap; }
  .code { text-align: left; }
  .totaux { width: 45%; margin: 6mm 0 0 auto; }
  .totaux td { padding: 1.2mm 2mm; }
  .totaux .ttc td { font-weight: bold; font-size: 11pt; border-top: 2px solid #1d4e89; }
  .conditions { margin-top: 8mm; font-size: 8.5pt; line-height: 1.5; }
  .signature { margin-top: 8mm; height: 28mm; width: 45%; margin-left: auto; }
  footer { margin-top: 8mm; font-size: 7.5pt; color: #666; text-align: center; }
</style>
</head>
<body>
  <header>
    <div class="artisan">
      <strong>${echapper(artisan.nom)}</strong><br>
      ${echapper(artisan.metier)}<br>
      ${echapper(artisan.adresse)}<br>
      Tél. ${echapper(artisan.telephone)} · ${echapper(artisan.email)}<br>
      SIRET ${echapper(artisan.siret)}
    </div>
    <div>
      <h1>Devis n° ${echapper(devis.id)}</h1>
      Date : ${dateFr(devis.date)}<br>
      Valable jusqu'au : ${dateFr(devis.valable_jusqu_au)} (30 jours)
    </div>
  </header>

  <div class="bloc client">
    <strong>Client</strong><br>
    ${echapper(client.nom)}<br>
    ${client.email ? echapper(client.email) : ""}
  </div>

  <table class="lignes">
    <thead>
      <tr><th>Code</th><th>Désignation</th><th class="n">Quantité</th>
          <th class="n">Prix unit. HT</th><th class="n">TVA</th><th class="n">Total HT</th></tr>
    </thead>
    <tbody>${lignes}
    </tbody>
  </table>

  <table class="totaux">
    <tr><td>Total HT</td><td class="n">${euros(devis.total_ht)}</td></tr>
    ${tva}
    <tr class="ttc"><td>Total TTC</td><td class="n">${euros(devis.total_ttc)}</td></tr>
  </table>

  <div class="conditions">
    <strong>Conditions</strong><br>
    Devis gratuit, valable 30 jours à compter de sa date d'émission.<br>
    ${acompte}<br>
    Paiement par virement, chèque ou carte bancaire.<br>
    TVA à 10 % : travaux dans un logement achevé depuis plus de 2 ans, attesté par le client
    en signant ce devis. Fournitures vendues seules : TVA à 20 %.
  </div>

  <div class="bloc signature">
    Date et signature du client,<br>précédées de la mention « Bon pour accord »
  </div>

  <footer>
    ${echapper(artisan.nom)} — assurance responsabilité civile professionnelle et
    assurance décennale : attestation fournie sur demande.
  </footer>
</body>
</html>`;
}
